"""Closed, reviewed JM product contracts; never a generic Engine relay."""
import math,re
from urllib.parse import parse_qs,urlsplit,urlencode
from urano.native_owner_stage_http import NativeStageTarget
ID=r'[a-f0-9]{32}'; JOB=r'[a-f0-9]{12}'; TRACK=r'[a-f0-9]{64}'
def product_target(method,path,query=''):
 if not all(isinstance(v,str)for v in (method,path,query)) or len(query)>8192:return None
 def result(kind='json'):return NativeStageTarget(path+('?' + query if query else ''),kind)
 if query:
  try:q=parse_qs(query,keep_blank_values=True,strict_parsing=True,max_num_fields=2)
  except ValueError:return None
  if any(len(v)!=1 for v in q.values()):return None
  if method=='GET' and path=='/api/v1/show/source' and set(q)=={'path'} and q['path'][0].startswith('/') and len(q['path'][0])<=1800:return result('review-media')
  if method=='GET' and path=='/montara/music/credits' and set(q)=={'format','project_id'} and q['format']==['json'] and q['project_id'][0].startswith('/') and len(q['project_id'][0])<=1800:return result()
  return None
 if path=='/montara/master' and method=='POST':return result('registered-source')
 if re.fullmatch('/montara/master/'+JOB,path) and method in ('GET','DELETE'):return result()
 if re.fullmatch('/montara/master/'+JOB+'/result',path) and method=='GET':return result('mix-media')
 if re.fullmatch('/montara/mix/'+JOB+'/reference',path) and method=='POST':return result('audio-import')
 if path in ('/montara/music','/montara/music/link','/montara/music/more') and method=='GET':return result()
 if path=='/montara/music/import' and method=='POST':return result('audio-import')
 if path in ('/montara/music/link','/montara/music/more') and method=='POST':return result('product-write')
 if re.fullmatch('/montara/music/file/'+TRACK,path) and method=='GET':return result('mix-media')
 if re.fullmatch('/montara/music/place/'+TRACK,path) and method=='POST':return result('product-write')
 if path=='/montara/push/photo-stories/upload' and method=='POST':return result('photo-import')
 if path=='/montara/push/packs' and method=='POST':return result('registered-source')
 if path=='/montara/push/packs/latest' and method=='GET':return result()
 if re.fullmatch('/montara/push/packs/'+ID,path):
  return result('product-write'if method=='PATCH'else'json') if method in ('GET','PATCH')else None
 if re.fullmatch('/montara/push/packs/'+ID+'/reels/[1-4]',path) and method=='PATCH':return result('product-write')
 if re.fullmatch('/montara/push/packs/'+ID+'/export',path) and method=='POST':return result('product-write')
 if re.fullmatch('/montara/push/packs/'+ID+'/(media|reels/[1-4]/file)',path) and method=='GET':return result('render-media')
 if re.fullmatch(r'/api/v1/show/(review|audio/tracks)/[A-Za-z0-9_-]{1,80}',path) and method=='PATCH':return result('product-write')
 if path=='/api/v1/show/scenes' and method=='GET':return result('session-json')
 if path in ('/api/v1/show/captions/enabled','/api/v1/show/captions/style') and method=='POST':return result('product-write')
 if path not in ('/api/v1/show/captions/enabled','/api/v1/show/captions/style') and re.fullmatch(r'/api/v1/show/captions/[A-Za-z0-9_-]{1,80}',path) and method=='PATCH':return result('product-write')
 return None

def valid_product_body(path,body):
 if not isinstance(body,dict):return False
 keys=set(body)
 if path=='/montara/master':return keys=={'tracks'} and isinstance(body['tracks'],list) and len(body['tracks'])==1 and isinstance(body['tracks'][0],str)
 if path=='/montara/push/packs':return keys<={'source','length','format','mix_vertical_ratio'} and isinstance(body.get('source'),str)
 if path=='/montara/music/more':return not body
 if path=='/montara/music/link':
  if keys!={'url'} or not isinstance(body['url'],str) or len(body['url'])>2048:return False
  try:u=urlsplit(body['url']);return u.scheme=='https' and u.hostname in {'youtube.com','www.youtube.com','m.youtube.com','music.youtube.com','youtu.be'} and not u.username and not u.password and u.port in (None,443)
  except ValueError:return False
 if '/music/place/'in path:return {'project_id','scene_id'}<=keys and keys<={'project_id','scene_id','volume','start','at','duration','under_voice','text'} and isinstance(body['project_id'],str) and body['project_id'].startswith('/') and isinstance(body['scene_id'],str)
 if path.endswith('/export'):return keys=={'ids'} and isinstance(body['ids'],list) and 1<=len(body['ids'])<=4 and all(v in ('1','2','3','4')for v in body['ids'])
 if '/push/packs/'in path:
  allowed={'revision','format','mix_vertical_ratio'} if '/reels/'not in path else {'revision','start','end','selected','captions_on','caption_style','captions','framing','use_detected_captions'}
  return keys<=allowed and type(body.get('revision'))is int and body['revision']>=0
 if re.fullmatch(r'/api/v1/show/(review|audio/tracks)/[A-Za-z0-9_-]{1,80}',path):
  if not isinstance(body.get('project_id'),str) or not body['project_id'].startswith('/') or len(body['project_id'])>1800:return False
  if '/audio/tracks/'in path:
   return keys<={'project_id','volume','mode','under_voice'} and type(body.get('volume'))in (int,float) and math.isfinite(body['volume']) and 0<=body['volume']<=2 and body.get('mode','mix')in ('mix','own','mute','silent') and type(body.get('under_voice',True))is bool
  numbers={'at','duration','start','zoom','rotate','brightness','saturation','hue','intensity','speed','stretch','stretch_x'}
  strings={'text','font','colour','status'};booleans={'clip_audio','bold','italic'}
  if not keys<={'project_id'}|numbers|strings|booleans:return False
  if any(type(v)not in (int,float) or not math.isfinite(v) or abs(v)>86400 for k,v in body.items()if k in numbers):return False
  if any(not isinstance(v,str) or len(v)>500 for k,v in body.items()if k in strings):return False
  return all(type(v)is bool for k,v in body.items()if k in booleans)
 if path=='/api/v1/show/captions/enabled':return keys=={'project_id','enabled'} and isinstance(body['project_id'],str) and body['project_id'].startswith('/') and type(body['enabled'])is bool
 if path.startswith('/api/v1/show/captions/'):
  return keys=={'project_id','revision','changes'} and isinstance(body['project_id'],str) and body['project_id'].startswith('/') and type(body['revision'])is int and isinstance(body['changes'],dict)
 return False

def registered_upload(body,path):
 source=body['tracks'][0] if path=='/montara/master'else body['source']
 m=re.fullmatch(r'/[^\x00\r\n]+/Uploads/('+ID+r')/[^/\\\x00-\x1f\x7f]{1,255}',source)
 return (m[1],source)if m and '..'not in source.split('/')else None

def completed_source_matches(source,document):
 if not isinstance(document,dict):return False
 return any(isinstance(item,dict) and item.get('path')==source for kind in ('songs','master','videos')for item in (document.get(kind)if isinstance(document.get(kind),list)else []))


PHOTO_IMPORT_MAX_BYTES = 80 * 1024 * 1024
PHOTO_IMPORT_MAX_COUNT = 80

def valid_photo_story_upload(files, form):
    from pathlib import Path

    if set(files.keys()) != {"photos", "audio"}:
        return False

    photos = files.getlist("photos")
    audio = files.getlist("audio")

    if not 1 <= len(photos) <= PHOTO_IMPORT_MAX_COUNT:
        return False

    if len(audio) != 1:
        return False

    allowed = {
        "photo_speed", "duration", "length", "format",
        "conversation_loop", "conversation_anchor", "voice_loop", "voice_end", "beat_sync", "music_loop"
    }

    if not set(form.keys()) <= allowed:
        return False

    if any(len(form.getlist(k)) != 1 for k in form):
        return False

    if any(len(str(v)) > 128 for v in form.values()):
        return False

    import math
    if form.get("photo_speed", "normal") not in {"fast", "normal", "slow"}:
        return False
    if any(form.get(k, "false") not in {"true","false"} for k in ("conversation_loop","voice_loop","beat_sync","music_loop")):
        return False
    if form.get("format", "9:16") not in {"9:16","16:9","mix","mix_vertical_horizontal"}:
        return False
    for k in ("duration","length","conversation_anchor","voice_end"):
        if k in form and form[k] != "":
            try:
                v=float(form[k])
                if not math.isfinite(v) or v < 0: return False
            except ValueError: return False
    def valid_file(item, suffixes, max_bytes):
        name = item.filename or ""
        if not name or len(name) > 255:
            return False
        if "/" in name or chr(92) in name:
            return False
        if any(ord(c) < 32 for c in name):
            return False
        if Path(name).suffix.lower() not in suffixes:
            return False
        try:
            item.stream.seek(0, 2)
            size=item.stream.tell()
            item.stream.seek(0)
        except (OSError, ValueError, AttributeError):
            return False
        return 0 < size <= max_bytes

    if not all(
        valid_file(f, {".jpg", ".jpeg", ".png", ".webp"}, 10*1024**2)
        for f in photos
    ):
        return False

    return valid_file(
        audio[0],
        {".wav", ".mp3", ".m4a", ".aac",
         ".flac", ".ogg"}, 40*1024**2
    )
