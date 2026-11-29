from flask import Flask,send_file
import music_shelf

def test_music_preview_omits_empty_range_and_preserves_valid_partial(tmp_path,monkeypatch):
    track=tmp_path/'track.mp3';track.write_bytes(b'a'*128)
    engine=Flask('range-engine')
    engine.add_url_rule('/api/v1/music/file/<id>','audio',lambda id:send_file(track,conditional=True))
    app=Flask('shelf');monkeypatch.setattr(music_shelf,'engine_client',lambda app:engine.test_client())
    music_shelf.register_music_shelf(app,tmp_path/'data',tmp_path/'fixtures');c=app.test_client()
    assert c.get('/montara/music/file/'+'a'*64).status_code==200
    r=c.get('/montara/music/file/'+'a'*64,headers={'Range':'bytes=0-63'})
    assert r.status_code==206 and r.data==b'a'*64
    assert r.headers['Content-Range']=='bytes 0-63/128'
