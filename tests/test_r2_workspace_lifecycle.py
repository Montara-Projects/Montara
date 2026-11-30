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
