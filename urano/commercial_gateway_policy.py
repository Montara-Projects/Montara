"""First server-side entitlement checks on *validated* native RPCs.

Not an activation switch. Full quota reservation, existing-project export
certification and worker render constraints must be integrated before enabling
this policy for real accounts.
"""
import math,re
from pathlib import PurePosixPath
from urano.commercial_catalog import PLANS
class Denied(ValueError):
    def __init__(self,message,status=403):
        super().__init__(message);self.status=status

def check_plan_request(plan_id,method,path,kind,value,length):
    if plan_id not in PLANS:raise Denied('Verified account plan unavailable',503)
    plan=PLANS[plan_id];features=plan.features
    if kind=='upload-init':
        size=value.get('size')
        if type(size) is not int or not 0<size<=plan.cloud_file_bytes:
            raise Denied('File exceeds your plan upload limit.',413)
        if value.get('video_preview') or value.get('original'):
            if 'companion' not in features:raise Denied('Companion is included in paid plans.')
    if kind in ('upload-direct','logo-upload','audio-import','photo-import'):
        if type(length) is not int or not 0<length<=plan.cloud_file_bytes:
            raise Denied('Upload exceeds your plan file limit.',413)
    if kind in ('native-recipe','native-master','native-source') and 'companion' not in features:
        raise Denied('Free videos render online. Companion is included in paid plans.')
    if method not in ('POST','PUT','PATCH'):return
    if kind=='branding' and plan_id=='free' and value.get('mode')!='montara':
        raise Denied('Custom branding is included in paid plans.')
    if kind=='logo-upload' and plan_id=='free':raise Denied('Custom branding is included in paid plans.')
    if (path.startswith('/api/v1/captions/') or path.startswith('/api/v1/show/captions/')) and 'captions' not in features:
        raise Denied('Captions are included in paid plans.')
    if kind in ('shot-patch','timeline-patch') and 'manual_zoom' not in features:
        raise Denied('Manual editing is included in paid plans.')
    if kind=='shot-patch' and 'camera_motion_edit' not in features and (
        value.get('edit_component')=='movement' or value.get('stabilization') or value.get('motion_keyframes')):
        raise Denied('Advanced movement is included in Plus and Premium.')
    if path=='/montara/push/packs' or re.fullmatch(r'/montara/push/packs/[a-f0-9]{32}(?:/reels/[1-4])?',path):
        if plan_id=='free':
            if value.get('format','9:16') not in ('9:16','16:9') or value.get('length',30)!=30:
                raise Denied('Free includes 30-second horizontal or vertical reels.')
            if set(value)&{'framing','caption_style','captions','use_detected_captions'} or value.get('captions_on'):
                raise Denied('Manual editing and captions are included in paid plans.')
    if path in ('/api/v1/wizard/start','/api/v1/wizard/draft','/api/v1/wizard/prepare'):
        if value.get('platform') in ('show','story','podcast'):raise Denied('This product is under construction.')
        if value.get('platform')=='youtube' and value.get('trim_end_sec') is not None:
            start=value.get('trim_start_sec',0)
            end=value['trim_end_sec']
            if any(type(t) not in (int,float) or not math.isfinite(t) for t in (start,end)) or not 0<=start<end:
                raise Denied('Invalid Stage time range.',400)
            if end-start>plan.max_stage_seconds:
                raise Denied('Stage duration exceeds your plan.')
        if value.get('platform')=='reel':
            duration=value.get('reel_duration_sec',30)
            if type(duration) not in (int,float) or not 0<duration<=plan.max_reel_seconds:
                raise Denied('Reel duration exceeds your plan.')
            if plan_id=='free' and (duration!=30 or value.get('reel_aspect','9:16') not in ('9:16','16:9')):
                raise Denied('Free includes 30-second horizontal or vertical reels.')


# Explicit input references only. An arbitrary project_id or JSON field is
# never interpreted as a media path for quota accounting.
PROJECT_SELECT = frozenset(('/api/v1/wizard/draft','/api/v1/wizard/prepare',
    '/api/v1/wizard/start','/montara/push/packs','/montara/push/photo-stories'))
def selected_project_sources(path, value):
    if path not in PROJECT_SELECT:return []
    result=[]
    for key in ('master','songs','audio','source'):
        item=value.get(key)
        if item:
            if not isinstance(item,str):raise Denied('Invalid project media selection.',400)
            result.append(item)
    for key in ('videos','audio_paths','photos'):
        items=value.get(key,[])
        if items is None:continue
        if not isinstance(items,list) or any(not isinstance(item,str) or not item for item in items):
            raise Denied('Invalid project media selection.',400)
        result.extend(items)
    for item in result:
        p=PurePosixPath(item)
        if not p.is_absolute() or '..' in p.parts or not item.startswith('/var/lib/') or len(item)>512:
            raise Denied('Invalid Owner media selection.',400)
    result=list(dict.fromkeys(result))
    if len(result)>32:raise Denied('Select at most 32 cloud inputs per request.',413)
    return result

def is_render_start(method,path):
    return method=='POST' and (path in ('/api/v1/wizard/review/render','/api/v1/wizard/compose','/api/v1/show/review/render') or bool(re.fullmatch(r'/montara/push/packs/[a-f0-9]{32}/export',path)))
