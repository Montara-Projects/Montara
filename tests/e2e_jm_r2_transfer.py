"""Explicit live pilot test. Mutates only fresh opaque test keys; reads originals.
Not pytest-collected. Requires private bucket-scoped credentials and authorized inputs.
Run only against a pilot bucket; failed transfers retain a private recovery journal.
"""
import sys,os,json,tempfile,hashlib,uuid,shutil,time
from pathlib import Path
import argparse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
parser=argparse.ArgumentParser()
parser.add_argument('--credentials',type=Path,required=True)
parser.add_argument('--small',type=Path,required=True)
parser.add_argument('--multipart',type=Path,required=True)
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()
assert args.credentials.stat().st_mode & 0o077 == 0, 'credentials must be private'
assert not args.small.is_symlink() and not args.multipart.is_symlink()
from urano.r2_private_s3 import build_private_r2_s3_client,PrivateR2S3Storage
from flask import Flask
from resumable_upload import register_resumable_upload
config=json.loads(args.credentials.read_text())
client=build_private_r2_s3_client(account_id=config['account_id'],access_key_id=config['access_key_id'],secret_access_key=config['secret_access_key'])
storage=PrivateR2S3Storage(client,config['bucket'])
small=args.small.resolve();insv=args.multipart.resolve();rows=[(p.stat().st_size,str(p)) for p in (small,insv)]
report={};output=args.output.resolve();output.mkdir(mode=0o700)
# Existing Montara resumable route, same handler as LAB-JM. Isolated test
# app: authentication is separately tested against Owner below, not simulated Google.
with tempfile.TemporaryDirectory(prefix='montara-r2-live-')as root:
 root=Path(root);app=Flask(__name__);app.config.update(MONTARA_STORAGE_BACKEND='r2',MONTARA_R2_OWNER_SCOPE='amehc')
 app.extensions['montara_r2_storage']=storage
 register_resumable_upload(app,root,lambda paths:{'videos':[{'path':p}for p in paths]})
 web=app.test_client();raw=small.read_bytes();edge=hashlib.sha256(raw[:65536]+raw[max(0,len(raw)-65536):]).hexdigest()
 r=web.post('/montara/uploads',json={'name':small.name,'size':len(raw),'fingerprint':edge});assert r.status_code==201,r.json
 upload=r.json['id'];r=web.put('/montara/uploads/'+upload,data=raw,headers={'Upload-Offset':'0'});assert r.status_code==200,r.json
 r=web.post('/montara/uploads/'+upload+'/finish',json={});assert r.status_code==200,r.json
 meta=json.loads((root/'Uploads'/upload/'upload.json').read_text());receipt=meta['r2']
 dest=root/'restored';storage.download_file(receipt['key'],dest,sha256=receipt['sha256'],size=receipt['size']);assert dest.read_bytes()==raw
 report['montara_upload_r2']={'pass':True,'bytes':len(raw),'sha256':receipt['sha256']}
 storage.delete(receipt['key'])
 # 90 MB original is read-only; first attempt intentionally interrupted after
 # one successful part. Resume must reuse that part and verify all bytes.
 journal=output/'multipart.json';key='pilot/amehc/'+uuid.uuid4().hex
 class Interrupt:
  def __getattr__(self,n):return getattr(client,n)
  def upload_part(self,**kw):
   if kw['PartNumber']==2:raise ConnectionError('deliberate QA interruption')
   return client.upload_part(**kw)
 try:PrivateR2S3Storage(Interrupt(),config['bucket']).put_file(key,insv,journal)
 except ConnectionError:pass
 else:raise AssertionError('interruption not reached')
 assert len(json.loads(journal.read_text())['parts'])==1
 started=time.monotonic();receipt=storage.put_file(key,insv,journal)
 dest=root/'insv-restored';storage.download_file(key,dest,sha256=receipt['sha256'],size=receipt['size'])
 assert hashlib.sha256(dest.read_bytes()).hexdigest()==receipt['sha256']
 report['multipart_resume']={'pass':True,'bytes':receipt['size'],'sha256':receipt['sha256'],'seconds_resume_download':round(time.monotonic()-started,2)}
 try:
  with storage.processing_file(key,sha256=receipt['sha256'],size=receipt['size'],scratch=root)as work:
   target=work;assert work.is_file();raise RuntimeError('QA processing error')
 except RuntimeError:pass
 assert not target.exists();report['scratch_error_cleanup']=True
 storage.delete(key)
 try:client.head_object(Bucket=config['bucket'],Key=key)
 except client.exceptions.ClientError as e:assert e.response['ResponseMetadata']['HTTPStatusCode']==404
 else:raise AssertionError('test object remains')
 report['test_objects_deleted']=True
 try:client.list_objects_v2(Bucket='montara-media-eu-restricted',MaxKeys=1)
 except client.exceptions.ClientError as e:assert e.response['ResponseMetadata']['HTTPStatusCode']==403
 else:raise AssertionError('token can access another bucket')
 report['other_bucket_denied']=True
report['originals_unchanged']=all(Path(p).stat().st_size==size for size,p in rows if Path(p)in (small,insv))
(output/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
