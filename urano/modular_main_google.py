"""Dedicated Google OAuth web-client provisioning for MAIN, not JM credentials.
This module configures the existing Core provider; it does not expose a server."""
import json
import os
from pathlib import Path
import re
import stat
import tempfile

from montara_core.application.identity import OIDCSettings
from montara_core.adapters.oidc import OIDCProvider,read_client_secret

ORIGIN="https://montara.media"
CALLBACK=ORIGIN+"/auth/callback"
ID=re.compile(r"[A-Za-z0-9_-]{10,240}\.apps\.googleusercontent\.com")
AUTH="https://accounts.google.com/o/oauth2/v2/auth"
TOKEN="https://oauth2.googleapis.com/token"
JWKS="https://www.googleapis.com/oauth2/v3/certs"

def validate_download(document):
    if not isinstance(document,dict) or set(document)!={"web"} or not isinstance(document["web"],dict):
        raise ValueError("Google OAuth web application credential required")
    web=document["web"]
    client=web.get("client_id");secret=web.get("client_secret")
    if not isinstance(client,str) or not ID.fullmatch(client) or not isinstance(secret,str) or not 1<=len(secret)<=4096 or any(ord(c)<33 or ord(c)>126 for c in secret):
        raise ValueError("invalid Google client")
    if web.get("token_uri")!=TOKEN or web.get("auth_uri") not in (AUTH,"https://accounts.google.com/o/oauth2/auth"):
        raise ValueError("unexpected OAuth provider")
    if web.get("redirect_uris")!=[CALLBACK]:raise ValueError("dedicated MAIN exact redirect URI required")
    return client,secret

def _private_dir(root):
    root=Path(root)
    if not root.is_absolute() or root.resolve()!=root or not root.is_dir():raise ValueError("private canonical directory required")
    st=root.stat()
    if st.st_uid!=os.getuid() or st.st_mode&0o077:raise ValueError("private directory permissions required")
    return root

def provision(root,download):
    root=_private_dir(root);target=root/"google"
    if target.exists() or target.is_symlink():raise ValueError("existing Google configuration preserved")
    path=Path(download)
    if not path.is_file() or path.is_symlink() or path.stat().st_size>65536:raise ValueError("invalid Google credential download")
    client,secret=validate_download(json.loads(path.read_text()))
    with tempfile.TemporaryDirectory(prefix=".google-",dir=root) as temp:
        stage=Path(temp)/"config";stage.mkdir(mode=0o700)
        for name,value in (("client-id",client),("client-secret",secret)):
            fd=os.open(stage/name,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            with os.fdopen(fd,"w") as output:output.write(value+"\n");output.flush();os.fsync(output.fileno())
        # Do not overwrite an existing configuration even on repeated provisioning.
        if target.exists() or target.is_symlink():raise ValueError("existing Google configuration preserved")
        os.rename(stage,target)
    return target

def _read_id(path):
    if path.is_symlink():raise ValueError("invalid client-id file")
    st=path.stat()
    if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077 or st.st_size>4096:raise ValueError("invalid client-id permissions")
    value=path.read_text().strip()
    if not ID.fullmatch(value):raise ValueError("invalid Google client id")
    return value

def google_provider(root):
    root=_private_dir(root)
    settings=OIDCSettings("https://accounts.google.com",AUTH,TOKEN,JWKS,_read_id(root/"client-id"),root/"client-secret",ORIGIN)
    return OIDCProvider(settings,read_client_secret(settings.client_secret_file))
