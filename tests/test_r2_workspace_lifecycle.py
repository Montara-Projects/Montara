import json,uuid,hashlib
from pathlib import Path
import pytest
from test_r2_file_transport import S3
from urano.r2_private_s3 import PrivateR2S3Storage,R2StorageConfigurationError

class MultiS3(S3):
 def __init__(self):super().__init__();self.uploads={};self.metadata={}
 def create_multipart_upload(self,**kw):
  token=uuid.uuid4().hex;self.uploads[token]={'parts':{},'meta':kw['Metadata']};return {'UploadId':token}
 def list_parts(self,**kw):return {'Parts':[{'PartNumber':n,'ETag':str(n)}for n in self.uploads[kw['UploadId']]['parts']]}
 def upload_part(self,**kw):
  n=kw['PartNumber'];self.uploads[kw['UploadId']]['parts'][n]=kw['Body'];return {'ETag':str(n)}
 def complete_multipart_upload(self,**kw):
  u=self.uploads[kw['UploadId']];self.objects[kw['Key']]=b''.join(u['parts'][n]for n in sorted(u['parts']));self.metadata[kw['Key']]=u['meta']
 def head_object(self,**kw):return {'ContentLength':len(self.objects[kw['Key']]),'Metadata':self.metadata[kw['Key']]}

def setup(root,client=None,workspace=None):
 root.mkdir(mode=0o700);return PrivateR2S3Storage(client or MultiS3(),'private-bucket').bind_workspace(root,workspace or str(uuid.uuid4()))

def test_reopen_restores_referenced_uploads_outputs_and_keeps_edits(tmp_path):
 root=tmp_path/'owner';storage=setup(root);project=root/'Projects/edit.zuckervid';project.mkdir(parents=True)
 upload=root/'Uploads'/('a'*32)/'camera.mp4';upload.parent.mkdir(parents=True);upload.write_bytes(b'original')
 output=project/'render.mp4';output.write_bytes(b'final-captioned')
 metadata=project/'project.json';metadata.write_text(json.dumps({'inputs':{'videos':[{'path':str(upload)}]},'cuts':[{'camera':'a','start':3,'zoom':1.5}],'captions':[{'text':'keep','start':1}]}));before=metadata.read_bytes()
 report=storage.checkpoint_workspace(idle=lambda:True);assert report['files']==2 and not upload.exists()and not output.exists()
 assert metadata.read_bytes()==before
 # Cold storage instance, same existing Owner mapping, no in-memory catalogue.
 cold=PrivateR2S3Storage(storage._client,'private-bucket').bind_workspace(root,str(uuid.UUID(hex=storage._workspace)))
 assert cold.hydrate_workspace([project])['files']==2
 assert upload.read_bytes()==b'original'and output.read_bytes()==b'final-captioned'and metadata.read_bytes()==before

def test_busy_or_failed_remote_copy_never_removes_local_media(tmp_path):
 root=tmp_path/'owner';s=setup(root);p=root/'Music/master.mp3';p.parent.mkdir();p.write_bytes(b'master')
 with pytest.raises(R2StorageConfigurationError):s.checkpoint_workspace(idle=lambda:False)
 assert p.exists()
 s._client.get_object=lambda **kw:(_ for _ in ()).throw(ConnectionError('unavailable'))
 with pytest.raises(ConnectionError):s.checkpoint_workspace(idle=lambda:True)
 assert p.read_bytes()==b'master'

def test_catalogue_cannot_be_rebound_to_another_owner(tmp_path):
 root=tmp_path/'owner';s=setup(root);p=root/'Mastering/result.mp3';p.parent.mkdir();p.write_bytes(b'output');s.checkpoint_workspace(idle=lambda:True)
 with pytest.raises(R2StorageConfigurationError):PrivateR2S3Storage(s._client,'private-bucket').bind_workspace(root,str(uuid.uuid4()))
 with pytest.raises(R2StorageConfigurationError):s.hydrate_workspace([tmp_path/'other/secret.mp4'])

def test_no_symlinks_or_metadata_deleted(tmp_path):
 root=tmp_path/'owner';s=setup(root);(root/'Uploads').mkdir();other=tmp_path/'outside.mp4';other.write_bytes(b'protected');(root/'Uploads/link.mp4').symlink_to(other)
 assert s.checkpoint_workspace(idle=lambda:True)['files']==0
 assert other.read_bytes()==b'protected'
 with pytest.raises(R2StorageConfigurationError):s.hydrate_workspace([root/'Uploads/link.mp4'])


def test_path_checks_do_not_cache_ancestor_proofs_and_propagate_permissions(tmp_path,monkeypatch):
 import os
 root=tmp_path/'owner';s=setup(root);directory=root/'Cache';directory.mkdir()
 assert s._media_path('Cache/missing.wav')==directory/'missing.wav'
 directory.rename(root/'prior-cache');directory.symlink_to(tmp_path,target_is_directory=True)
 with pytest.raises(R2StorageConfigurationError,match='linked'):s._media_path('Cache/missing.wav')
 directory.unlink();directory.mkdir()
 real=os.lstat
 def denied(path,*args,**kwargs):
  if os.fspath(path)==str(directory):raise PermissionError('private path')
  return real(path,*args,**kwargs)
 monkeypatch.setattr(os,'lstat',denied)
 with pytest.raises(PermissionError):s._media_path('Cache/missing.wav')

def test_hydration_precedes_existing_workspace_guard(tmp_path):
 from flask import Flask,send_file
 from urano.native_owner_workspace_gate import NativeOwnerWorkspaceGate
 root=tmp_path/'owner';s=setup(root);upload=root/'Uploads'/('b'*32);upload.mkdir(parents=True);audio=upload/'master.mp3';audio.write_bytes(b'media')
 (upload/'upload.json').write_text(json.dumps({'name':'master.mp3','complete':True}))
 s.checkpoint_workspace(idle=lambda:True)
 app=Flask(__name__)
 @app.get('/montara/audio')
 def play():return send_file(audio)
 app.wsgi_app=NativeOwnerWorkspaceGate(app.wsgi_app,data_root=root,private_media=s)
 response=app.test_client().get('/montara/audio',query_string={'path':str(audio)})
 assert response.status_code==200 and response.data==b'media'
 response.close()

def test_persisted_render_and_real_processing_lock_protect_local_files(tmp_path):
 import fcntl
 root=tmp_path/'owner';s=setup(root);folder=root/'Sessions'/('c'*12);folder.mkdir(parents=True);p=folder/'source.wav';p.write_bytes(b'pending')
 record=folder/'session.json';record.write_text(json.dumps({'status':'rendering'}))
 with pytest.raises(R2StorageConfigurationError):s.checkpoint_workspace(idle=lambda:True)
 record.write_text(json.dumps({'status':'done'}))
 with (folder/'worker.lock').open('a')as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  with pytest.raises(R2StorageConfigurationError):s.checkpoint_workspace(idle=lambda:True)
 assert p.read_bytes()==b'pending'


def test_stage_normalized_cache_references_are_valid_owner_media(tmp_path):
 root=tmp_path/'owner';s=setup(root)
 project=root/'Projects'/'stage.zuckervid';project.mkdir(parents=True)
 normalized=root/'Cache'/'normalized'/'camera.mp4';normalized.parent.mkdir(parents=True);normalized.write_bytes(b'normalized-camera')
 metadata=project/'project.json';metadata.write_text(json.dumps({'inputs':{'videos':[{'normalized':{'path':str(normalized)},'reel_framing':{'source_path':str(normalized)}}]}}));before=metadata.read_bytes()
 # Real Stage metadata used to reject this before the GET status reached Engine.
 assert s.hydrate_workspace([project])=={'files':0,'bytes':0}
 receipt=s.archive_workspace_media(normalized)
 assert receipt['size']==len(b'normalized-camera') and metadata.read_bytes()==before
 with pytest.raises(R2StorageConfigurationError):s.hydrate_workspace([root/'Credentials'/'secret.json'])


def test_normalized_cache_symlinks_still_fail_closed(tmp_path):
 root=tmp_path/'owner';s=setup(root);outside=tmp_path/'outside';outside.mkdir()
 (root/'Cache').symlink_to(outside,target_is_directory=True)
 with pytest.raises(R2StorageConfigurationError):s.hydrate_workspace([root/'Cache'/'camera.mp4'])


def test_audio_project_and_music_library_restore_their_own_media(tmp_path):
 root=tmp_path/'owner';s=setup(root)
 source=root/'Uploads'/('a'*32)/'track.wav';source.parent.mkdir(parents=True);source.write_bytes(b'original-track')
 mixed=root/'Mixer'/('b'*12)/'mix.mp3';mixed.parent.mkdir(parents=True);mixed.write_bytes(b'mixed-result')
 music=root/'library'/('c'*64+'.mp3');music.parent.mkdir();music.write_bytes(b'library-result')
 project=root/'AudioProjects'/('d'*32+'.json');project.parent.mkdir();project.write_text(json.dumps({'sources':[str(source)],'master_path':str(mixed),'controls':{'track.wav':{'pan':-.25}}}));before=project.read_bytes()
 assert s.checkpoint_workspace(idle=lambda:True)['files']==3
 assert not source.exists() and not mixed.exists() and not music.exists()
 assert s.hydrate_workspace([project])['files']==2
 assert source.read_bytes()==b'original-track' and mixed.read_bytes()==b'mixed-result' and project.read_bytes()==before
 assert s.hydrate_workspace([root/'library'])['files']==1 and music.read_bytes()==b'library-result'


def test_unknown_audio_project_reaches_native_not_found_handler(tmp_path):
 root=tmp_path/'owner';s=setup(root)
 assert s.hydrate_workspace([root/'AudioProjects'/('a'*32+'.json')])=={'files':0,'bytes':0}
 with pytest.raises(R2StorageConfigurationError):s.hydrate_workspace([root/'AudioProjects'/'..'/'private.json'])


def test_mixer_internal_upload_alias_is_hydrated_but_never_an_external_link(tmp_path):
 root=tmp_path/'owner';s=setup(root)
 upload=root/'Uploads'/('a'*32)/'track.wav';upload.parent.mkdir(parents=True);upload.write_bytes(b'original')
 (upload.parent/'upload.json').write_text(json.dumps({'name':'track.wav','complete':True}))
 job=root/'Mixer'/('b'*12);(job/'tracks').mkdir(parents=True)
 link=job/'tracks'/'track.wav';link.symlink_to(upload)
 (job/'plan.json').write_text(json.dumps({'tracks':[{'path':str(link)}]}))
 s.checkpoint_workspace(idle=lambda:True)
 assert not upload.exists() and link.is_symlink()
 assert s.hydrate_workspace([job])['files']==1 and link.read_bytes()==b'original'
 assert s.hydrate_workspace([s.referenced_media_path(str(link.relative_to(root)))])['files']==0
 with pytest.raises(R2StorageConfigurationError):s._media_path(str(link.relative_to(root)))
 link.unlink();foreign=tmp_path/'other-owner.wav';foreign.write_bytes(b'protected');link.symlink_to(foreign)
 with pytest.raises(R2StorageConfigurationError):s.hydrate_workspace([job])
 assert foreign.read_bytes()==b'protected'


def test_broker_archive_uses_verified_mixer_alias_target(tmp_path):
 from types import SimpleNamespace
 from urano.private_broker_service import DemoBroker
 root=tmp_path/'owner';s=setup(root)
 source=root/'Uploads'/('a'*32)/'track.wav';source.parent.mkdir(parents=True);source.write_bytes(b'registered')
 (source.parent/'upload.json').write_text(json.dumps({'name':'track.wav','complete':True}))
 link=root/'Mixer'/('b'*12)/'tracks'/'track.wav';link.parent.mkdir(parents=True);link.symlink_to(source)
 broker=DemoBroker.__new__(DemoBroker);broker.editor_connect_owner=lambda *a:SimpleNamespace(close=lambda:None);broker.owner_media=lambda *a,**kw:s
 assert broker.media_owner('owner',str(uuid.uuid4()),1,'archive',[str(link)])=={'ok':True,'files':1}
 assert str(source.relative_to(root)) in s._catalogue()['files'] and str(link.relative_to(root)) not in s._catalogue()['files']
 (source.parent/'upload.json').write_text(json.dumps({'name':'track.wav','complete':False}))
 with pytest.raises(RuntimeError,match='Private cloud media unavailable'):broker.media_owner('owner',str(uuid.uuid4()),1,'archive',[str(link)])


def test_saved_mix_playback_requires_own_project_reference(tmp_path):
 from urano.native_owner_workspace_gate import verified_private_media,UntrustedNativeWorkspace
 root=tmp_path/'owner';root.mkdir();mixed=root/'Mixer'/('a'*12)/'mix.mp3';mixed.parent.mkdir(parents=True);mixed.write_bytes(b'mix')
 with pytest.raises(UntrustedNativeWorkspace):verified_private_media(root,str(mixed))
 records=root/'AudioProjects';records.mkdir();key='b'*32;(records/(key+'.json')).write_text(json.dumps({'kind':'audio','id':key,'master_path':str(mixed)}))
 assert verified_private_media(root,str(mixed))==mixed
 foreign=tmp_path/'other.mp3';foreign.write_bytes(b'private')
 with pytest.raises(UntrustedNativeWorkspace):verified_private_media(root,str(foreign))


def test_eviction_restores_exact_media_mtime_and_review_identity(tmp_path):
 import os
 root=tmp_path/'owner';s=setup(root);project=root/'Projects'/'push.zuckervid';project.mkdir(parents=True)
 source=root/'Cache'/'normalized'/'camera.mp4';source.parent.mkdir(parents=True);source.write_bytes(b'normalized-source')
 preview=project/'cache'/'review.mp4';preview.parent.mkdir();preview.write_bytes(b'preview')
 timestamp=1731000000123456789
 os.utime(source,ns=(timestamp,timestamp));os.utime(preview,ns=(timestamp+17,timestamp+17))
 record=project/'project.json';record.write_text(json.dumps({'inputs':{'videos':[{'normalized':{'path':str(source)}}]},'cuts':[{'start':1,'duration':3,'zoom':1.2}]}));before=record.read_bytes()
 identity=lambda p:(p.stat().st_size,p.stat().st_mtime_ns)
 expected={str(p.relative_to(root)):identity(p)for p in (source,preview)}
 s.checkpoint_workspace(idle=lambda:True)
 assert all(not(root/r).exists()for r in expected)
 assert s.hydrate_workspace([project])['files']==2
 assert {r:identity(root/r)for r in expected}==expected and record.read_bytes()==before


def test_archive_captures_timestamp_and_rejects_corrupt_timestamp(tmp_path):
 import os
 root=tmp_path/'owner';s=setup(root);source=root/'library'/'audio.mp3';source.parent.mkdir();source.write_bytes(b'audio')
 os.utime(source,ns=(1000000000000000000,1000000000000000007))
 receipt=s.archive_workspace_media(source)
 assert receipt['mtime_ns']==1000000000000000007
 assert s.archive_workspace_media(source)==receipt
 data=s._catalogue();data['files']['library/audio.mp3']['mtime_ns']=True;s._save_catalogue(data)
 with pytest.raises(R2StorageConfigurationError,match='timestamp'):s._catalogue()


def test_root_hydration_restores_private_owner_permissions_before_app_boot(tmp_path,monkeypatch):
 root=tmp_path/'owner';s=setup(root);video=root/'Uploads'/('a'*32)/'camera.mp4';video.parent.mkdir(parents=True);video.write_bytes(b'camera')
 s.checkpoint_workspace(idle=lambda:True)
 # Same DynamicUser UID can be reused: systemd does not recursively chown
 # a StateDirectory whose top-level UID already matches. Root must do it.
 calls=[];monkeypatch.setattr('os.geteuid',lambda:0);monkeypatch.setattr('os.chown',lambda p,u,g,**kw:calls.append((Path(p),u,g)))
 s.hydrate_workspace([video]);owner=root.stat()
 assert (video,owner.st_uid,owner.st_gid)in calls
 assert (video.parent,owner.st_uid,owner.st_gid)in calls


def test_broker_hydration_does_not_reown_unrelated_catalogue_entries(tmp_path,monkeypatch):
 from types import SimpleNamespace
 from urano.private_broker_service import DemoBroker
 root=tmp_path/'owner';store=setup(root)
 warm=root/'library'/'prior.mp3';warm.parent.mkdir();warm.write_bytes(b'keep prior result')
 store.archive_workspace_media(warm)
 cold=root/'Uploads'/('a'*32)/'source.wav';cold.parent.mkdir(parents=True);cold.write_bytes(b'restore this source')
 store.archive_workspace_media(cold);cold.unlink()
 # Model a real non-root DynamicUser in either Mac or root-run Linux QA.
 # Only stat identity and chown syscalls are observed; the actual storage
 # adapter still downloads/checksums the object and restores permissions.
 original_stat=Path.stat;owner_stat=original_stat(root)
 class OwnerStat:
  st_uid=12345;st_gid=12345
  def __getattr__(self,name):return getattr(owner_stat,name)
 def stat(path,*args,**kwargs):
  if path in (root,Path('/run/synthetic-worker')):return OwnerStat()
  return original_stat(path,*args,**kwargs)
 monkeypatch.setattr(Path,'stat',stat)
 monkeypatch.setattr('os.geteuid',lambda:0)
 calls=[];monkeypatch.setattr('os.chown',lambda p,u,g,**kw:calls.append((Path(p),u,g)))
 closed=[];broker=DemoBroker.__new__(DemoBroker)
 broker.editor_connect_owner=lambda *a:SimpleNamespace(close=lambda:closed.append(True))
 broker.owner_media=lambda *a,**kw:store
 broker.ledger=SimpleNamespace(target_for_trusted=lambda _: 'synthetic-worker',unverified_for_owner=lambda _:[object()])
 result=broker.media_owner('owner',str(uuid.uuid4()),1,'hydrate',[str(cold)])
 assert result==dict(ok=True,files=1,bytes=len(b'restore this source'))
 assert cold.read_bytes()==b'restore this source' and warm.read_bytes()==b'keep prior result'
 assert (cold,12345,12345)in calls and (cold.parent,12345,12345)in calls
 assert all(path!=warm and not warm.is_relative_to(path) for path,_,_ in calls)
 assert closed==[True]


def test_missing_selected_primary_source_blocks_close_before_any_eviction(tmp_path):
 root=tmp_path/'owner';s=setup(root);project=root/'Projects/edit.zuckervid';project.mkdir(parents=True)
 missing=root/'WizardUploads/master.mp3'
 (project/'project.json').write_text(json.dumps({'inputs':{'master':{'path':str(missing)}}}))
 (root/'config.json').write_text(json.dumps({'last_project_path':str(project)}))
 preview=project/'preview.mp4';preview.write_bytes(b'keep-only-copy')
 with pytest.raises(R2StorageConfigurationError,match='saved primary media unavailable'):
  s.checkpoint_workspace(idle=lambda:True)
 assert preview.read_bytes()==b'keep-only-copy' and not s._catalogue()['files']
 with pytest.raises(R2StorageConfigurationError,match='saved primary media unavailable'):
  s.hydrate_workspace([project])


def test_dictionary_key_camera_reference_restores_cold_from_real_catalogue(tmp_path):
 root=tmp_path/'owner';s=setup(root);project=root/'Projects/edit.zuckervid';project.mkdir(parents=True)
 camera=root/'Cache/camera.mp4';camera.parent.mkdir();camera.write_bytes(b'camera')
 metadata=project/'project.json';metadata.write_text(json.dumps({'settings':{'camera_roles':{str(camera):'handheld'}}}))
 before=metadata.read_bytes();s.checkpoint_workspace(idle=lambda:True)
 assert not camera.exists();assert s.hydrate_workspace([project])['files']==1
 assert camera.read_bytes()==b'camera' and metadata.read_bytes()==before


def test_unrelated_legacy_project_does_not_prevent_selected_project_checkpoint(tmp_path):
 root=tmp_path/'owner';s=setup(root);project=root/'Projects/selected.zuckervid';project.mkdir(parents=True)
 camera=root/'Uploads'/('a'*32)/'camera.mp4';camera.parent.mkdir(parents=True);camera.write_bytes(b'camera')
 (project/'project.json').write_text(json.dumps({'inputs':{'videos':[{'path':str(camera)}]}}))
 (root/'config.json').write_text(json.dumps({'last_project_path':str(project)}))
 old=root/'Projects/legacy.zuckervid';old.mkdir();(old/'project.json').write_text(json.dumps({'inputs':{'master':{'path':str(root/'WizardUploads/lost.mp3')}}}))
 s.checkpoint_workspace(idle=lambda:True);assert not camera.exists()
 assert s.hydrate_workspace([project])['files']==1


def test_hydration_deduplicates_references_without_losing_dict_keys(tmp_path):
 root=tmp_path/'owner';s=setup(root);project=root/'Projects/edit.zuckervid';project.mkdir(parents=True)
 media=root/'Uploads'/('b'*32)/'camera.mp4';media.parent.mkdir(parents=True);media.write_bytes(b'original')
 (project/'project.json').write_text(json.dumps({'inputs':{'videos':[{'path':str(media)}]},'signal':[0.1]*10000,'references':[{str(media):[str(media)]}]*100}))
 calls=[];resolve=s.referenced_media_path
 def counted(value):calls.append(value);return resolve(value)
 s.referenced_media_path=counted
 assert s.hydrate_workspace([project])=={'files':0,'bytes':0}
 # One graph lookup plus the independent primary-source safety check.
 assert calls==[str(media.relative_to(root))]*2


def test_hydration_ignores_only_engine_temporary_segment_metadata(tmp_path):
 root=tmp_path/'owner';s=setup(root);project=root/'Projects/edit.zuckervid';project.mkdir(parents=True)
 (project/'project.json').write_text('{}');scratch=project/'exports/.render-abc-segments';scratch.mkdir(parents=True)
 (scratch/'partial.json').write_text('unfinished temporary JSON')
 assert s.hydrate_workspace([project])=={'files':0,'bytes':0}
 (project/'real.json').write_text('broken saved metadata')
 with pytest.raises(json.JSONDecodeError):s.hydrate_workspace([project])


def test_warm_hydration_reuses_only_unchanged_metadata_references(tmp_path,monkeypatch):
 import urano.r2_private_s3 as module
 root=tmp_path/'owner';s=setup(root);project=root/'Projects/cache.zuckervid';project.mkdir(parents=True)
 upload=root/'Uploads/camera.mp4';upload.parent.mkdir();upload.write_bytes(b'camera')
 second=root/'Uploads/second.mp4';second.write_bytes(b'second')
 metadata=project/'project.json';metadata.write_text(json.dumps({'camera':str(upload),'waveform':[0.1]*10000}))
 reads=[];original=Path.read_text
 def read(path,*a,**kw):
  if path==metadata:reads.append(path)
  return original(path,*a,**kw)
 monkeypatch.setattr(Path,'read_text',read)
 s.hydrate_workspace([project]);first=len(reads)
 hits=module._cached_metadata_references.cache_info().hits
 s.hydrate_workspace([project])
 # The independent primary-source safety check still reads project.json.
 # The expensive recursive reference scan is the read avoided here.
 assert first==2 and len(reads)==3
 assert module._cached_metadata_references.cache_info().hits==hits+1
 metadata.write_text(json.dumps({'camera':str(second)}))
 s.hydrate_workspace([project]);assert len(reads)==5
 # Namespace is part of the key, so references cannot leak to another Owner.
 assert module._cached_metadata_references(metadata,str(tmp_path/'foreign')+'/',module._metadata_stamp(metadata))==()
 assert module._cached_metadata_references.cache_info().maxsize==128


def test_session_save_controls_does_not_hydrate_cold_media(tmp_path):
 from flask import Flask
 from full_session import register_full_session
 from urano.native_owner_workspace_gate import NativeOwnerWorkspaceGate
 root=tmp_path/'owner';s=setup(root);folder=root/'Sessions'/('c'*12);folder.mkdir(parents=True)
 source=root/'Uploads'/('a'*32)/'source.wav';source.parent.mkdir(parents=True);source.write_bytes(b'cold audio')
 ref=root/'Uploads'/('b'*32)/'ref.wav';ref.parent.mkdir(parents=True);ref.write_bytes(b'reference audio')
 record=folder/'session.json'
 record.write_text(json.dumps({'id':'c'*12,'status':'ready','duration':2,'songs':[{'id':1,'start':0,'end':2,'name':'S'}],'tracks':[{'file':'source.wav','path':str(source)}]}))
 s.checkpoint_workspace(idle=lambda:True)
 assert not source.exists() and not ref.exists()
 app=Flask(__name__);register_full_session(app,root,root)
 app.wsgi_app=NativeOwnerWorkspaceGate(app.wsgi_app,data_root=root,private_media=s)
 c=app.test_client()
 url='/montara/session/'+('c'*12)+'/save-mix'
 body={'song':1,'window':[0,2],'mix':{'pans':{'source.wav':.4}}}
 reply=c.post(url,json=body)
 assert reply.status_code==200 and reply.json['saved_song_mixes']['1']['pans']=={'source.wav':.4}
 assert not source.exists() and not ref.exists()
 assert c.post(url,json={**body,'window':[0,1]}).status_code==409
 # Explicit reference still follows normal recovery/validation.
 reply=c.post(url,json={**body,'mix':{**body['mix'],'reference':str(ref)}})
 assert reply.status_code==200 and source.exists() and ref.exists()


def test_mixer_status_keeps_cold_audio_cold_but_track_recovers_it(tmp_path):
 from flask import Flask, jsonify, send_file
 from urano.native_owner_workspace_gate import NativeOwnerWorkspaceGate
 root=tmp_path/'owner';s=setup(root)
 source=root/'Uploads'/('a'*32)/'source.wav';source.parent.mkdir(parents=True);source.write_bytes(b'archived track')
 (source.parent/'upload.json').write_text(json.dumps({'name':source.name,'complete':True}))
 work=root/'Mixer'/('c'*12);work.mkdir(parents=True)
 (work/'tracks').mkdir();(work/'tracks'/source.name).symlink_to(source)
 (work/'mix.json').write_text(json.dumps({'source':str(source)}))
 s.checkpoint_workspace(idle=lambda:True)
 assert not source.exists()
 app=Flask(__name__)
 @app.get('/montara/mix/'+('c'*12))
 def status():return jsonify(status='ready',reference=None,plan={'tracks':[]})
 @app.get('/montara/mix/'+('c'*12)+'/track/source.wav')
 def track():return send_file(source)
 app.wsgi_app=NativeOwnerWorkspaceGate(app.wsgi_app,data_root=root,private_media=s)
 client=app.test_client()
 assert client.get('/montara/mix/'+('c'*12)).json['status']=='ready'
 assert not source.exists()
 reply=client.get('/montara/mix/'+('c'*12)+'/track/source.wav')
 assert reply.status_code==200 and reply.data==b'archived track'
 assert source.exists()


def test_music_track_recovery_does_not_require_unrelated_active_video(tmp_path):
 from flask import Flask,send_file,jsonify
 from urano.native_owner_workspace_gate import NativeOwnerWorkspaceGate
 root=tmp_path/'owner';s=setup(root)
 work=root/'Mixer'/('c'*12);work.mkdir(parents=True)
 source=work/'tracks'/'source.wav';source.parent.mkdir();source.write_bytes(b'cold private track')
 s.checkpoint_workspace(idle=lambda:True)
 video=root/'Projects'/'unrelated.zuckervid';video.mkdir(parents=True)
 record=video/'project.json';record.write_text(json.dumps({'inputs':{'master':{'path':str(root/'WizardUploads'/'missing.mp3')}}}))
 before=record.read_bytes();app=Flask(__name__)
 @app.get('/montara/mix/'+('c'*12)+'/track/source.wav')
 def track():return send_file(source)
 @app.get('/api/v1/wizard/status')
 def stage():return jsonify(ok=True)
 app.wsgi_app=NativeOwnerWorkspaceGate(app.wsgi_app,data_root=root,private_media=s,current_project=lambda:video)
 client=app.test_client();reply=client.get('/montara/mix/'+('c'*12)+'/track/source.wav')
 assert reply.status_code==200 and reply.data==b'cold private track';reply.close()
 assert record.read_bytes()==before
 # The video path still requires its missing primary source. This exception
 # is scoped to independent Music jobs, never a global recovery bypass.
 reply=client.get('/api/v1/wizard/status');assert reply.status_code==503;reply.close()


def test_exact_mixer_track_recovers_one_registered_alias_and_rejects_foreign_target(tmp_path):
 from flask import Flask,send_file
 from urano.native_owner_workspace_gate import NativeOwnerWorkspaceGate
 root=tmp_path/'owner';s=setup(root);files=[]
 for token,name in [('a','source.wav'),('b','unrequested.wav')]:
  p=root/'Uploads'/(token*32)/name;p.parent.mkdir(parents=True);p.write_bytes(name.encode())
  (p.parent/'upload.json').write_text(json.dumps({'name':name,'complete':True}));files.append(p)
 work=root/'Mixer'/('c'*12);(work/'tracks').mkdir(parents=True)
 for p in files:(work/'tracks'/p.name).symlink_to(p)
 (work/'mix.json').write_text(json.dumps({'tracks':[str(p)for p in files]}))
 s.checkpoint_workspace(idle=lambda:True)
 app=Flask(__name__)
 @app.get('/montara/mix/'+('c'*12)+'/track/source.wav')
 def track():return send_file(files[0])
 app.wsgi_app=NativeOwnerWorkspaceGate(app.wsgi_app,data_root=root,private_media=s)
 c=app.test_client();reply=c.get('/montara/mix/'+('c'*12)+'/track/source.wav')
 assert reply.status_code==200 and reply.data==b'source.wav';reply.close()
 assert files[0].exists()and not files[1].exists()
 alias=work/'tracks'/'source.wav';alias.unlink();outside=tmp_path/'foreign.wav';outside.write_bytes(b'private foreign audio');alias.symlink_to(outside)
 reply=c.get('/montara/mix/'+('c'*12)+'/track/source.wav')
 assert reply.status_code==503 and b'private foreign audio'not in reply.data;reply.close()
 assert outside.read_bytes()==b'private foreign audio'


def test_existing_session_result_waveform_and_logo_leave_unrequested_audio_cold(tmp_path):
 from flask import Flask,send_file,jsonify
 from urano.native_owner_workspace_gate import NativeOwnerWorkspaceGate
 root=tmp_path/'owner';s=setup(root)
 source=root/'Uploads'/('a'*32)/'unrequested.wav';source.parent.mkdir(parents=True);source.write_bytes(b'original')
 work=root/'Sessions'/('c'*12);work.mkdir(parents=True)
 result=work/'exports/mix.mp3';result.parent.mkdir();result.write_bytes(b'finished mix')
 waveform=work/'waveform.json';waveform.write_text(json.dumps({'peaks':[1,2]}))
 (work/'session.json').write_text(json.dumps({'id':'c'*12,'tracks':[{'path':str(source)}],'results':[{'id':2,'path':str(result)}]}))
 s.checkpoint_workspace(idle=lambda:True)
 app=Flask(__name__)
 @app.get('/montara/session/'+('c'*12)+'/result/2')
 def download():return send_file(result)
 @app.get('/montara/session/'+('c'*12)+'/waveform')
 def wave():return jsonify(json.loads(waveform.read_text()))
 @app.get('/montara/logo')
 def logo():return jsonify(has_logo=False)
 app.wsgi_app=NativeOwnerWorkspaceGate(app.wsgi_app,data_root=root,private_media=s,current_project=lambda:work)
 c=app.test_client()
 assert c.get('/montara/session/'+('c'*12)+'/result/2').data==b'finished mix'
 assert not source.exists()
 assert c.get('/montara/session/'+('c'*12)+'/waveform').json=={'peaks':[1,2]}
 assert c.get('/montara/logo').status_code==200 and not source.exists()
 (work/'session.json').write_text(json.dumps({'results':[{'id':2,'path':str(tmp_path/'foreign.mp3')}]}))
 assert c.get('/montara/session/'+('c'*12)+'/result/2').status_code==503


def test_host_read_selection_restores_resources_for_worker_without_r2_client(tmp_path):
 from flask import Flask,send_file
 from urano.native_owner_workspace_gate import NativeOwnerWorkspaceGate
 root=tmp_path/'owner';s=setup(root)
 source=root/'Uploads'/('a'*32)/'Bass.wav';source.parent.mkdir(parents=True);source.write_bytes(b'verified PCM')
 (source.parent/'upload.json').write_text(json.dumps({'name':source.name,'complete':True}))
 work=root/'Mixer'/('c'*12);(work/'tracks').mkdir(parents=True);(work/'tracks/Bass.wav').symlink_to(source)
 cache=root/'Mixer/preview-cache'/('e'*64);light=cache/'preview-light/Bass.webm';light.parent.mkdir(parents=True);light.write_bytes(b'encoded preview')
 (work/'preview-cache.json').write_text(json.dumps({'key':'e'*64}))
 unused=root/'Uploads'/('b'*32)/'Other.wav';unused.parent.mkdir(parents=True);unused.write_bytes(b'unrequested')
 s.checkpoint_workspace(idle=lambda:True)
 app=Flask(__name__)
 @app.get('/montara/mix/'+('c'*12)+'/track/Bass.wav')
 def track():return send_file(light) if light.exists() else ('unavailable',404)
 # This is the actual runtime topology: no storage client in the worker.
 app.wsgi_app=NativeOwnerWorkspaceGate(app.wsgi_app,data_root=root,private_media=None)
 c=app.test_client();target='/montara/mix/'+('c'*12)+'/track/Bass.wav'
 assert c.get(target).status_code==404
 paths=s.read_operation_paths(target);assert paths==[source,light]
 assert s.hydrate_workspace(paths)=={'files':2,'bytes':len(b'verified PCMencoded preview')}
 assert c.get(target).data==b'encoded preview' and not unused.exists()
 for target in ['/etc/passwd','/montara/mix/'+('c'*12)+'/track/%2Fetc%2Fpasswd','/montara/mix/'+('c'*12)+'/track/../Bass.wav']:
  with pytest.raises(R2StorageConfigurationError):s.read_operation_paths(target)
 (work/'preview-cache.json').write_text(json.dumps({'key':'../foreign'}))
 with pytest.raises(R2StorageConfigurationError):s.read_operation_paths('/montara/mix/'+('c'*12)+'/track/Bass.wav')


def test_full_readback_verifies_without_creating_second_disk_copy(tmp_path,monkeypatch):
 import io
 root=tmp_path/'owner';s=setup(root);source=root/'Music/output.mp3';source.parent.mkdir();source.write_bytes(b'finished mix')
 def no_disk_copy(*args,**kwargs):raise AssertionError('Verification must not materialize a second copy')
 monkeypatch.setattr(s,'processing_file',no_disk_copy)
 assert s.archive_workspace_media(source)['sha256']==hashlib.sha256(b'finished mix').hexdigest()
 assert s.checkpoint_workspace(idle=lambda:True)['files']==1 and not source.exists()
 # Correct HEAD metadata cannot authorize eviction if the actual body differs.
 source.write_bytes(b'changed mix');body=io.BytesIO(b'corrupt mix')
 monkeypatch.setattr(s._client,'get_object',lambda **kw:{'Body':body})
 with pytest.raises(R2StorageConfigurationError,match='integrity'):
  s.checkpoint_workspace(idle=lambda:True)
 assert source.read_bytes()==b'changed mix' and body.closed
 assert not list(root.glob('montara-r2-job-*'))


def test_small_required_batch_uses_at_most_four_streams_and_joins_before_return(tmp_path,monkeypatch):
 import threading,time
 root=tmp_path/'owner';s=setup(root);folder=root/'Music';folder.mkdir()
 for i in range(5):(folder/(str(i)+'.wav')).write_bytes(bytes([i])*100)
 s.checkpoint_workspace(idle=lambda:True)
 original=s.download_file;lock=threading.Lock();running=peak=0
 def download(*args,**kwargs):
  nonlocal running,peak
  with lock:running+=1;peak=max(peak,running)
  try:time.sleep(.02);return original(*args,**kwargs)
  finally:
   with lock:running-=1
 monkeypatch.setattr(s,'download_file',download)
 assert s.hydrate_workspace([folder])=={'files':5,'bytes':500}
 assert peak==4 and running==0
 assert sorted(p.read_bytes()[0] for p in folder.glob('*.wav'))==list(range(5))


def test_deferred_binding_validates_full_catalogue_once_under_recovery_lock(tmp_path,monkeypatch):
 root=tmp_path/'owner';s=setup(root);workspace=str(uuid.UUID(hex=s._workspace));calls=[];original=s._catalogue
 def checked():
  calls.append(s._workspace_depth)
  return original()
 monkeypatch.setattr(s,'_catalogue',checked)
 s.bind_workspace(root,workspace,validate_catalogue=False)
 assert calls==[]
 assert s.hydrate_workspace([root/'Music'])=={'files':0,'bytes':0}
 assert calls==[1]


def test_deferred_binding_still_rejects_foreign_receipts_before_remote_io(tmp_path,monkeypatch):
 root=tmp_path/'owner';s=setup(root);p=root/'Music/output.mp3';p.parent.mkdir();p.write_bytes(b'keep')
 s.archive_workspace_media(p)
 monkeypatch.setattr(s._client,'get_object',lambda **kw:(_ for _ in ()).throw(AssertionError('No remote read before validation')))
 s.bind_workspace(root,str(uuid.uuid4()),validate_catalogue=False)
 with pytest.raises(R2StorageConfigurationError,match='Owner mismatch'):s.hydrate_workspace([p])
 assert p.read_bytes()==b'keep'

def test_saved_mix_cold_read_recovers_only_matching_revision(tmp_path):
 from mixer_adapter.session import render_signature,audition_folder
 root=tmp_path/'owner';s=setup(root);sid='d'*12
 work=root/'Sessions'/sid;work.mkdir(parents=True)
 song={'id':1,'start':0.,'end':8.}
 doc={'id':sid,'status':'done','songs':[song],'tracks':[{'file':'voice.wav','offset':0.,'duration':8.}],
      'settings':{'per_song':{'1':{'faders':{'voice.wav':-3}}}}}
 signature=render_signature(doc,song)
 folder=audition_folder(work,1,signature);folder.mkdir(parents=True)
 current=folder/'preview-mix.mp3';current.write_bytes(b'current audio'*1000)
 (folder/'status.json').write_text(json.dumps({'signature':signature,'status':'ready','path':str(current)}))
 (work/'session.json').write_text(json.dumps(doc))
 old=work/'old.mp3';old.write_bytes(b'old audio')
 s.checkpoint_workspace(idle=lambda:True)
 assert not current.exists() and not old.exists()
 endpoint='/montara/session/'+sid+'/mix-preview'
 assert s.read_operation_paths(endpoint+'?song=1')==[current]
 assert s.read_operation_paths(endpoint+'/result/1')==[current]
 assert s.hydrate_workspace([current])['files']==1
 assert current.read_bytes()==b'current audio'*1000 and not old.exists()
 doc['settings']['per_song']['1']['faders']['voice.wav']=-7
 (work/'session.json').write_text(json.dumps(doc))
 assert s.read_operation_paths(endpoint+'?song=1')==[]
 with pytest.raises(R2StorageConfigurationError):s.read_operation_paths(endpoint+'?song=1&song=2')

def test_disposable_audition_cache_is_cleaned_only_on_idle_eviction(tmp_path):
 root=tmp_path/'owner';s=setup(root)
 folder=root/'Sessions'/'.audition-dsp-cache';folder.mkdir(parents=True)
 cache=folder/('a'*64+'.npz');cache.write_bytes(b'disposable')
 sentinel=folder/'original.txt';sentinel.write_text('not cache')
 with pytest.raises(R2StorageConfigurationError):s.checkpoint_workspace(idle=lambda:False)
 assert cache.exists()
 s.checkpoint_workspace(idle=lambda:True,evict=False);assert cache.exists()
 s.checkpoint_workspace(idle=lambda:True)
 assert not cache.exists() and sentinel.read_text()=='not cache'

def test_audition_prepare_recovers_sources_not_historical_media(tmp_path):
 from mixer_adapter.session import render_signature,audition_folder
 root=tmp_path/'owner';s=setup(root);sid='e'*12
 work=root/'Sessions'/sid;work.mkdir(parents=True)
 source=work/'tracks'/'voice.wav';source.parent.mkdir();source.write_bytes(b'current source')
 old=work/'old.mp3';old.write_bytes(b'historical audio')
 song={'id':1,'start':0.,'end':8.}
 doc={'id':sid,'status':'done','songs':[song],
      'tracks':[{'file':'voice.wav','offset':0.,'duration':8.,'path':str(source)}],
      'settings':{'per_song':{'1':{'faders':{'voice.wav':-3}}}}}
 (work/'session.json').write_text(json.dumps(doc))
 s.checkpoint_workspace(idle=lambda:True)
 endpoint='/montara/session/'+sid+'/mix-preview'
 assert s.read_operation_paths(endpoint+'?song=1')==[]
 paths=s.read_operation_paths(endpoint+'?prepare=1&song=1');assert paths==[source]
 assert s.hydrate_workspace(paths)['files']==1
 assert source.read_bytes()==b'current source' and not old.exists()
 doc['tracks'][0]['path']=str(tmp_path/'other'/'voice.wav')
 (work/'session.json').write_text(json.dumps(doc))
 with pytest.raises(R2StorageConfigurationError):s.read_operation_paths(endpoint+'?prepare=1&song=1')

def test_review_thumbnail_selection_preserves_exact_owner_and_never_hydrates_whole_project(tmp_path):
 root=tmp_path/'owner';s=setup(root);project=root/'Projects/edit.zuckervid';project.mkdir(parents=True)
 (project/'project.json').write_text('{}')
 (root/'config.json').write_text(json.dumps({'last_project_path':str(project)}))
 name='shot-0001-5da7a78e8dbd5b07894e.jpg'
 thumbnail=project/'cache'/'shot_review'/'assets-v2'/name;thumbnail.parent.mkdir(parents=True);thumbnail.write_bytes(b'jpeg')
 unrelated=project/'cache'/'other.mp4';unrelated.write_bytes(b'video')
 s.checkpoint_workspace(idle=lambda:True)
 target='/api/v1/wizard/review/thumbnail/assets-v2/'+name
 paths=s.read_operation_paths(target);assert paths==[thumbnail]
 assert s.hydrate_workspace(paths)['files']==1
 assert thumbnail.read_bytes()==b'jpeg' and not unrelated.exists()
 (root/'config.json').write_text(json.dumps({'last_project_path':str(tmp_path/'foreign.zuckervid')}))
 with pytest.raises(R2StorageConfigurationError):s.read_operation_paths(target)
 (root/'config.json').write_text(json.dumps({'last_project_path':str(project)}))
 with pytest.raises(R2StorageConfigurationError):s.read_operation_paths('/api/v1/wizard/review/thumbnail/assets-v2/../'+name)

def test_shot_editor_recovers_registered_sources_without_historical_cache(tmp_path):
 root=tmp_path/'owner';s=setup(root);p=root/'Projects/edit.zuckervid';(p/'artifacts').mkdir(parents=True)
 source=root/'Uploads'/('a'*32)/'camera.mp4';source.parent.mkdir(parents=True);source.write_bytes(b'camera')
 (p/'project.json').write_text(json.dumps({'inputs':{'videos':[{'path':str(source)}]}}))
 plan=p/'artifacts/edit_plan.json';plan.write_text(json.dumps({'segments':[{'clip_path':str(source)}]}))
 coverage=p/'artifacts/coverage.json';coverage.write_text('{}')
 unrelated=p/'cache'/'unrelated.mp4';unrelated.parent.mkdir();unrelated.write_bytes(b'old')
 (root/'config.json').write_text(json.dumps({'last_project_path':str(p)}))
 s.checkpoint_workspace(idle=lambda:True)
 for uri in ('/api/v1/edit/shot?index=0','/api/v1/edit/shot/frame?index=0&choice=0&revision='+'a'*20):
  paths=s.read_operation_paths(uri);assert paths==[p/'project.json',plan,coverage]
  s.hydrate_workspace(paths);assert source.read_bytes()==b'camera' and not unrelated.exists()
 with pytest.raises(R2StorageConfigurationError):s.read_operation_paths('/api/v1/edit/shot?index=0&path=/etc/passwd')
 (root/'config.json').write_text(json.dumps({'last_project_path':str(tmp_path/'foreign.zuckervid')}))
 with pytest.raises(R2StorageConfigurationError):s.read_operation_paths('/api/v1/edit/shot?index=0')


@pytest.mark.parametrize('name,size,allowed', [
    ('edit_plan.json', 9 * 1024**2, True),
    ('project.json', 9 * 1024**2, False),
    ('edit_plan.json', 64 * 1024**2 + 1, False),
])
def test_hydration_bounds_large_edit_plan_separately(tmp_path, name, size, allowed):
    root = tmp_path / 'owner'
    storage = setup(root)
    artifacts = root / 'Projects' / 'long.zuckervid' / 'artifacts'
    artifacts.mkdir(parents=True)
    record = artifacts / name
    with record.open('wb') as stream:
        stream.write(b'{"segments": []}')
        stream.write(b' ' * (size - stream.tell()))
    if allowed:
        assert storage.hydrate_workspace([artifacts.parent]) == {'files': 0, 'bytes': 0}
    else:
        with pytest.raises(R2StorageConfigurationError, match='unsafe project metadata'):
            storage.hydrate_workspace([artifacts.parent])


def test_hydration_rejects_linked_edit_plan(tmp_path):
    root = tmp_path / 'owner'
    storage = setup(root)
    artifacts = root / 'Projects' / 'long.zuckervid' / 'artifacts'
    artifacts.mkdir(parents=True)
    target = tmp_path / 'external.json'
    target.write_text('{"segments": []}')
    (artifacts / 'edit_plan.json').symlink_to(target)
    with pytest.raises(R2StorageConfigurationError):
        storage.hydrate_workspace([artifacts.parent])


@pytest.mark.parametrize("name,temporary", [
    ("preview.error.json", True),
    ("saved.json", False),
])
def test_metadata_disappears_during_hydration(tmp_path, monkeypatch, name, temporary):
    root = tmp_path / "owner"
    storage = setup(root)
    project = root / "Projects" / "race.zuckervid"
    project.mkdir(parents=True)
    (project / "project.json").write_text("{}")
    record = project / name
    record.write_text("{}")
    original = Path.stat
    removed = False
    def racing_stat(path, *args, **kwargs):
        nonlocal removed
        if path == record and not removed:
            removed = True
            record.unlink()
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "stat", racing_stat)
    if temporary:
        assert storage.hydrate_workspace([project]) == {"files": 0, "bytes": 0}
    else:
        with pytest.raises(FileNotFoundError):
            storage.hydrate_workspace([project])
    assert removed
