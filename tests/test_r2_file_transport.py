"""Bounded multipart, interrupted recovery, integrity and scratch cleanup."""
import hashlib,io,json
from pathlib import Path
import pytest
from flask import Flask
from urano.r2_private_s3 import PrivateR2S3Storage,R2StorageConfigurationError
from resumable_upload import register_resumable_upload
KEY='pilot/amehc/'+'a'*32
class S3:
 def __init__(self):self.parts={};self.objects={};self.calls=[];self.fail=False
 def create_multipart_upload(self,**kw):self.meta=kw['Metadata'];return {'UploadId':'upload'}
 def list_parts(self,**kw):return {'Parts':[{'PartNumber':n,'ETag':str(n)}for n in self.parts]}
 def upload_part(self,**kw):
  if self.fail and kw['PartNumber']==2:raise ConnectionError('interrupted')
  n=kw['PartNumber'];self.calls.append(n);self.parts[n]=kw['Body'];return {'ETag':str(n)}
 def complete_multipart_upload(self,**kw):self.objects[kw['Key']]=b''.join(self.parts[n]for n in sorted(self.parts))
 def head_object(self,**kw):return {'ContentLength':len(self.objects[kw['Key']]),'Metadata':self.meta}
 def get_object(self,**kw):return {'Body':io.BytesIO(self.objects[kw['Key']])}
 def delete_object(self,**kw):self.objects.pop(kw['Key'],None)

def test_resume_skips_verified_remote_part_and_idempotent_finish(tmp_path):
 source=tmp_path/'original';source.write_bytes(b'a'*(5*1024**2)+b'b'*100)
 c=S3();s=PrivateR2S3Storage(c,'private-bucket');c.fail=True
 with pytest.raises(ConnectionError):s.put_file(KEY,source,tmp_path/'journal',part_bytes=5*1024**2)
 assert c.calls==[1];c.fail=False
 r=s.put_file(KEY,source,tmp_path/'journal',part_bytes=5*1024**2)
 assert c.calls==[1,2]
 assert s.put_file(KEY,source,tmp_path/'journal',part_bytes=5*1024**2)==r
 assert c.calls==[1,2] and source.read_bytes()==c.objects[KEY]
 assert (tmp_path/'journal').stat().st_mode&0o777==0o600
 with pytest.raises(R2StorageConfigurationError):
  source.write_bytes(b'changed');s.put_file(KEY,source,tmp_path/'journal',part_bytes=5*1024**2)

def test_download_integrity_no_overwrite_and_error_cleanup(tmp_path):
 source=tmp_path/'source';source.write_bytes(b'media');c=S3();s=PrivateR2S3Storage(c,'private-bucket')
 r=s.put_file(KEY,source,tmp_path/'journal');dest=tmp_path/'download'
 s.download_file(KEY,dest,sha256=r['sha256'],size=r['size']);assert dest.read_bytes()==b'media'
 with pytest.raises(R2StorageConfigurationError):s.download_file(KEY,dest,sha256=r['sha256'],size=r['size'])
 with pytest.raises(RuntimeError):
  with s.processing_file(KEY,sha256=r['sha256'],size=r['size'],scratch=tmp_path)as p:
   assert p.read_bytes()==b'media';raise RuntimeError()
 assert not p.exists()
 c.objects[KEY]=b'wrong'
 with pytest.raises(R2StorageConfigurationError):s.download_file(KEY,tmp_path/'bad',sha256=r['sha256'],size=r['size'])
 assert not (tmp_path/'bad').exists() and not list(tmp_path.glob('.r2-download-*'))

@pytest.mark.parametrize('key',['../secret','pilot/other/'+'a'*32,'pilot/amehc/../x'])
def test_reject_nonopaque_keys(key):
 with pytest.raises(R2StorageConfigurationError):PrivateR2S3Storage(S3(),'private-bucket').put_file(key,'missing','journal')

def test_r2_failure_never_reports_local_success(tmp_path):
 app=Flask(__name__);app.config.update(MONTARA_STORAGE_BACKEND='r2',MONTARA_R2_OWNER_SCOPE='amehc');called=[]
 class Unavailable:
  def put_file(self,*args):raise ConnectionError('R2 unavailable')
 app.extensions['montara_r2_storage']=Unavailable()
 register_resumable_upload(app,tmp_path,lambda p:called.append(p)or{})
 c=app.test_client();raw=b'video';fp=hashlib.sha256(raw+raw).hexdigest()
 u=c.post('/montara/uploads',json={'name':'test.mp4','size':len(raw),'fingerprint':fp}).json['id'];url='/montara/uploads/'+u
 c.put(url,data=raw,headers={'Upload-Offset':'0'})
 assert c.post(url+'/finish',json={}).status_code==503 and not called
 assert c.get(url).json['complete'] is False
 assert (tmp_path/'Uploads'/u/'test.mp4').read_bytes()==raw # explicit retry, not successful fallback

def test_explicit_cancel_aborts_only_unfinished_upload(tmp_path):
 c=S3();c.abort_multipart_upload=lambda **kw:c.parts.clear()
 s=PrivateR2S3Storage(c,'private-bucket');source=tmp_path/'source';source.write_bytes(b'a'*(5*1024**2)+b'b')
 c.fail=True
 with pytest.raises(ConnectionError):s.put_file(KEY,source,tmp_path/'journal',part_bytes=5*1024**2)
 s.abort_upload(KEY,tmp_path/'journal');s.abort_upload(KEY,tmp_path/'journal')
 assert not c.parts and json.loads((tmp_path/'journal').read_text())['aborted']
 with pytest.raises(R2StorageConfigurationError):s.put_file(KEY,source,tmp_path/'journal',part_bytes=5*1024**2)
 assert source.exists()


def test_missing_credentials_reject_admission_before_writing(tmp_path):
 app=Flask(__name__);app.config['MONTARA_STORAGE_BACKEND']='r2'
 register_resumable_upload(app,tmp_path,lambda p:{})
 raw=b'data';fp=hashlib.sha256(raw+raw).hexdigest()
 r=app.test_client().post('/montara/uploads',json={'name':'test.mp4','size':4,'fingerprint':fp})
 assert r.status_code==503 and not list(tmp_path.glob('Uploads/*/upload.json'))

def test_explicit_jurisdiction_uses_correct_endpoint():
 from urano.r2_private_s3 import build_private_r2_s3_client
 a='a'*32
 c=build_private_r2_s3_client(account_id=a,access_key_id='test',secret_access_key='test',jurisdiction='eu')
 assert c.meta.endpoint_url=='https://'+a+'.eu.r2.cloudflarestorage.com'
 with pytest.raises(R2StorageConfigurationError):
  build_private_r2_s3_client(account_id=a,access_key_id='test',secret_access_key='test',jurisdiction='unknown')

def test_unknown_mode_is_not_a_local_fallback(tmp_path):
 app=Flask(__name__);app.config['MONTARA_STORAGE_BACKEND']='R2-typo'
 with pytest.raises(ValueError):register_resumable_upload(app,tmp_path,lambda p:{})
