"""An immutable release has no .git; both plan and reuse must use its pin."""
import json
from pathlib import Path
import full_session
from mixer_adapter import session as engine
from test_local_mix import session
from test_full_session import client as make_client

PIN="f15ff91c1b80fc5f157099dcd9451d958d553ae6"

def test_manifest_mixer_pin_shared_by_plan_and_receipt(tmp_path,monkeypatch):
    root=tmp_path/"bundle"
    (root/"mixer").mkdir(parents=True)
    (root/"montara-jm-bundle.json").write_text(json.dumps({
        "schema":1,"editor_commit":"a"*40,"engine_commit":"b"*40,
        "mixer_commit":PIN,"private_proxy_limit_mib":2048,
        "patched_resumable_sha256":"c"*64}))
    source=Path(__file__).resolve().parents[1]
    for name in ('companion/local_mix.py','mixer_adapter/single_song.py','mixer_adapter/extract.py','mixer_adapter/render_progress.py','track_types.py'):
        target=root/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((source/name).read_bytes())
    monkeypatch.setattr(full_session,"ROOT",root)
    monkeypatch.setattr(engine,"__file__",str(root/"mixer_adapter"/"session.py"))
    data_root,work,data,song=session(tmp_path)
    client=make_client(tmp_path)
    plan=client.get('/montara/session/abcdefabcdef/local-plan?song=1&start=2&end=11')
    assert plan.status_code==200
    assert plan.json["mixer"]==PIN
    assert plan.json["adapter"]==engine.mixer_adapter_revision(root)
    receipt_dir=work/"local_results";receipt_dir.mkdir()
    master=work/"master.mp3";master.write_bytes(b"synthetic-result-fixture")
    item={"window":[2,11],"path":str(master),"mixer":PIN,
          "adapter":plan.json["adapter"],"mix_signature":engine.local_mix_signature(data,data["settings"]["per_song"]["1"])}
    receipt=receipt_dir/"2.000-11.000.json";receipt.write_text(json.dumps(item))
    assert engine.local_results(work,data)
    item["adapter"]="0"*64;receipt.write_text(json.dumps(item))
    assert not engine.local_results(work,data)
    item["adapter"]=plan.json["adapter"]
    item["mixer"]="0"*40;receipt.write_text(json.dumps(item))
    assert not engine.local_results(work,data)

def test_invalid_manifest_fails_closed(tmp_path):
    root=tmp_path/"bundle";root.mkdir()
    (root/"mixer").mkdir()
    manifest=root/"montara-jm-bundle.json"
    for content in ("{}",'{"schema":1,"mixer_commit":"invalid"}', "not json"):
        manifest.write_text(content)
        assert engine.deployed_mixer_revision(root)==""
    manifest.unlink()
    assert engine.deployed_mixer_revision(root)==""

def test_wrong_local_revision_does_not_move_upload(tmp_path,monkeypatch):
    data_root,work,data,song=session(tmp_path)
    monkeypatch.setattr(full_session,"deployed_mixer_revision",lambda root:PIN)
    client=make_client(tmp_path)
    upload=data_root/"Uploads"/("d"*32);upload.mkdir(parents=True)
    source=upload/"Song.mp3";source.write_bytes(b"fixture")
    (upload/"upload.json").write_text(json.dumps({"complete":True,"name":source.name}))
    result=client.post('/montara/session/abcdefabcdef/local-result',json={
        "song":1,"window":[2,11],"upload_id":"d"*32,"mixer":"0"*40})
    assert result.status_code==409 and source.is_file()
    assert not (work/"local_results").exists()

def test_parent_git_is_not_a_mixer_revision(tmp_path):
    import subprocess
    subprocess.run(["git","init","-q",str(tmp_path)],check=True)
    (tmp_path/"mixer").mkdir()
    subprocess.run(["git","-C",str(tmp_path),"-c","user.name=QA","-c","user.email=qa@example.invalid","commit","--allow-empty","-qm","parent"],check=True)
    assert engine.deployed_mixer_revision(tmp_path)==""


def test_reviewed_baseline_receipt_requires_pinned_adapter_and_exact_settings(tmp_path,monkeypatch):
    import subprocess
    root=tmp_path/"bundle"; (root/"mixer").mkdir(parents=True)
    (root/"montara-jm-bundle.json").write_text(json.dumps({
        "schema":1,"editor_commit":"a"*40,"engine_commit":"b"*40,
        "mixer_commit":PIN,"private_proxy_limit_mib":2048,
        "patched_resumable_sha256":"c"*64}))
    source=Path(__file__).resolve().parents[1]
    for name in ('companion/local_mix.py','mixer_adapter/single_song.py','mixer_adapter/extract.py','mixer_adapter/render_progress.py','track_types.py'):
        target=root/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((source/name).read_bytes())
    monkeypatch.setattr(full_session,"ROOT",root)
    monkeypatch.setattr(engine,"__file__",str(root/"mixer_adapter"/"session.py"))
    data_root,work,data,song=session(tmp_path)
    c=make_client(tmp_path)
    settings={"base_gains":{"Kick.wav":-11.0,"Keys.wav":5.0,"Sax.wav":-7.0},"faders":{"Keys.wav":-3.0},"pans":{"Keys.wav":-.6,"Sax.wav":.7}}
    saved=c.post('/montara/session/abcdefabcdef/save-mix',json={"song":1,"window":[2,11],"mix":settings})
    assert saved.status_code==200
    plan=c.get('/montara/session/abcdefabcdef/local-plan?song=1&start=2&end=11').json
    assert plan['base_gains']==settings['base_gains'] and plan['pans']==settings['pans']
    upload=data_root/"Uploads"/("d"*32);upload.mkdir(parents=True)
    master=upload/"Song.mp3"
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=d=9',str(master)],check=True)
    (upload/"upload.json").write_text(json.dumps({"complete":True,"name":master.name}))
    body={"song":1,"window":[2,11],"upload_id":"d"*32,"mixer":PIN,"adapter":plan["adapter"],"mix":settings}
    endpoint='/montara/session/abcdefabcdef/local-result'
    assert c.post(endpoint,json={**body,"adapter":"0"*64}).status_code==409
    assert c.post(endpoint,json={**body,"mix":{**settings,"base_gains":{"Kick.wav":0.0}}}).status_code==409
    assert c.post(endpoint,json={**body,"mix":{**settings,"pans":{"Keys.wav":0.0}}}).status_code==409
    assert master.is_file()
    result=c.post(endpoint,json=body)
    assert result.status_code==200,result.json
    latest=engine.read(work)
    assert latest["results"][0]["local"] is True
    assert engine.local_results(work,latest)
    assert not (work/"songs").exists()
    assert not engine.received_originals(work)
