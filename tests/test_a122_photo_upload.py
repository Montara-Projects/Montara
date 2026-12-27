import io,json,os
from pathlib import Path
import pytest
from urano.first_valid_upload_gate import valid_first_upload
from test_r2_draft_gateway import gateway
from test_r2_workspace_lifecycle import setup

@pytest.mark.parametrize("name",["photo.jpg","photo.jpeg","photo.png","photo.webp"])
def test_photo_admission_size_and_resumable(name):
 direct={"PATH_INFO":"/api/v1/wizard/upload","REQUEST_METHOD":"POST","CONTENT_LENGTH":"123","CONTENT_TYPE":"application/octet-stream","HTTP_X_ZUCKER_FILENAME":name}
 assert valid_first_upload(direct)
 assert not valid_first_upload({**direct,"CONTENT_LENGTH":str(10*1024**2+1)})
 def resumable(size):
  raw=json.dumps({"name":name,"size":size,"fingerprint":"a"*64}).encode()
  return {"PATH_INFO":"/montara/uploads","REQUEST_METHOD":"POST","CONTENT_LENGTH":str(len(raw)),"CONTENT_TYPE":"application/json","wsgi.input":io.BytesIO(raw)}
 assert valid_first_upload(resumable(9*1024**2))
 assert not valid_first_upload(resumable(10*1024**2+1))

def test_verified_photo_archive_on_direct_upload(tmp_path):
 root=os.getenv("MONTARA_A122_REAL_INPUTS")
 if not root:pytest.skip("real media not supplied")
 photo=next(Path(root).glob("photo-*.jpg"))
 destination="/var/lib/private/owner-a/WizardUploads/"+photo.name
 doc={"photos":[{"media_kind":"photo","path":destination}],"ignored":[]}
 client,headers,calls=gateway(tmp_path,doc)
 reply=client.post("/urano/v1/native/rpc/api/v1/wizard/upload",base_url="https://montara.test",headers={**headers,"X-Zucker-Filename":photo.name},data=photo.read_bytes(),content_type="application/octet-stream")
 assert reply.status_code==200,reply.get_data(as_text=True)
 assert ("archive",[destination]) in calls

def test_real_jpg_and_webp_cold_restore(tmp_path):
 from PIL import Image
 root=os.getenv("MONTARA_A122_REAL_INPUTS")
 if not root:pytest.skip("real media not supplied")
 photo=next(Path(root).glob("photo-*.jpg"))
 owner=tmp_path/"owner";storage=setup(owner)
 jpg=owner/"WizardUploads"/photo.name;jpg.parent.mkdir();jpg.write_bytes(photo.read_bytes())
 webp=owner/"Uploads"/("a"*32)/"photo.webp";webp.parent.mkdir(parents=True)
 with Image.open(photo) as source:source.save(webp,"WEBP")
 before={x:x.read_bytes() for x in (jpg,webp)}
 project=owner/"Projects"/"qa.zuckervid";project.mkdir(parents=True)
 (project/"project.json").write_text(json.dumps({"inputs":{"videos":[{"path":str(x),"media_kind":"photo"}for x in before]}}))
 assert storage.checkpoint_workspace(idle=lambda:True)["files"]==2
 assert not any(x.exists() for x in before)
 assert storage.hydrate_workspace([project])["files"]==2
 assert all(x.read_bytes()==b for x,b in before.items())
