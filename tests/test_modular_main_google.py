from urllib.parse import urlsplit,parse_qs
import json
import pytest
from urano.modular_main_google import provision,validate_download,google_provider,AUTH,TOKEN,CALLBACK

def example():
    return {"web":{"client_id":"fake-test-client-123.apps.googleusercontent.com","client_secret":"test-only-not-real","auth_uri":AUTH,"token_uri":TOKEN,"redirect_uris":[CALLBACK]}}

def test_exact_main_google_config(tmp_path):
    root=tmp_path/"private";root.mkdir(mode=0o700);download=tmp_path/"client.json";download.write_text(json.dumps(example()))
    target=provision(root,download)
    assert (target/"client-secret").stat().st_mode&0o077==0
    provider=google_provider(target)
    url=provider.authorization_url("state","nonce","challenge")
    assert urlsplit(url).hostname=="accounts.google.com"
    q=parse_qs(urlsplit(url).query)
    assert q["redirect_uri"]==[CALLBACK] and q["code_challenge_method"]==["S256"]
    with pytest.raises(ValueError):provision(root,download)
    bad=example();bad["web"]["redirect_uris"]=["https://old.example/auth/callback"]
    with pytest.raises(ValueError):validate_download(bad)
    bad=example();bad["web"]["token_uri"]="https://evil.example/token"
    with pytest.raises(ValueError):validate_download(bad)
