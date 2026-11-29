"""Closed data-only contract for the existing Captions composition endpoint."""
import math
import re

STYLES={'clean_bottom','karaoke_word','bold_pop','hard_shadow','neon_glow','lyric_serif'}
FONTS={'Arial','Georgia','Impact','Courier New'}
def number(value,low,high):
    return type(value) in (int,float) and math.isfinite(value) and low<=value<=high

def valid_caption_composition(body):
    if not isinstance(body,dict) or set(body)-{'cues','style','lang','texts','images','videos','letterbox','header'}:
        return False
    # Only text captions: no arbitrary path, overlay media or custom logo access.
    if any(body.get(key,[])!=[] for key in ('texts','images','videos')):
        return False
    if not isinstance(body.get('style','karaoke_word'),str) or body.get('style','karaoke_word') not in STYLES or not isinstance(body.get('lang','und'),str) or not re.fullmatch(r'[A-Za-z-]{2,20}',body.get('lang','und')):
        return False
    if body.get('letterbox',{'enabled':False})!={'enabled':False}:return False
    header=body.get('header',{})
    if (not isinstance(header,dict) or set(header)-{'title_enabled','title','logo_source'} or
        type(header.get('title_enabled',False)) is not bool or
        not isinstance(header.get('title',''),str) or len(header.get('title',''))>500 or
        header.get('logo_source','none')!='none'):return False
    cues=body.get('cues',[])
    if not isinstance(cues,list) or len(cues)>2000:return False
    for cue in cues:
        if not isinstance(cue,dict) or set(cue)-{'lines','start','end','words','style_override'}:return False
        if not number(cue.get('start'),0,86400) or not number(cue.get('end'),0,86400) or cue['end']<=cue['start']:return False
        lines=cue.get('lines')
        if not isinstance(lines,list) or not 1<=len(lines)<=8 or any(not isinstance(line,str) or len(line)>2000 for line in lines):return False
        words=cue.get('words',[])
        if not isinstance(words,list) or len(words)>500:return False
        for word in words:
            if (not isinstance(word,dict) or set(word)-{'text','word','start','end','start_sec','end_sec'} or
                not isinstance(word.get('text',word.get('word','')),str) or
                len(word.get('text',word.get('word','')))>500):return False
            a=word.get('start',word.get('start_sec'));b=word.get('end',word.get('end_sec'))
            if not number(a,cue['start'],cue['end']) or not number(b,a,cue['end']) or b<=a:return False
        style=cue.get('style_override',{})
        if not isinstance(style,dict) or set(style)-{'horizontal','vertical','size','font','color','glow_color','animation_in','animation_out','fun_effect'}:return False
        for key in ('horizontal','vertical'):
            if key in style and not number(style[key],0,100):return False
        if 'size' in style and not number(style['size'],1,500):return False
        if 'font' in style and (not isinstance(style['font'],str) or style['font'] not in FONTS):return False
        for key in ('color','glow_color'):
            if key in style and (not isinstance(style[key],str) or not re.fullmatch(r'#[a-fA-F0-9]{6}',style[key])):return False
        for key in ('animation_in','animation_out'):
            if key in style and (not isinstance(style[key],str) or style[key] not in {'none','fade'}):return False
        if 'fun_effect' in style and (not isinstance(style['fun_effect'],str) or style['fun_effect'] not in {'none','pop','bounce','pulse','shake','fly_left','drop'}):return False
    return True
