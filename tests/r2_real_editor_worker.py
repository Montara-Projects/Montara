"""Actual Montara app worker for isolated Linux R2 acceptance, not a media fixture.
Requires the reviewed LAB-JM runtime paths; never launch against user state.
"""
import os,sys,json,importlib.util
from pathlib import Path
sys.path[:0]=[str(Path(__file__).parent),"/opt/montara-jm","/opt/montara-engine/site","/opt/montara-engine/engine"]
root=Path(os.environ['STATE_DIRECTORY']).resolve();runtime=Path(os.environ['RUNTIME_DIRECTORY']);workspace=sys.argv[3]
os.environ.update(HOME=str(root),ZUCKER_DATA_ROOT=str(root),NUMBA_CACHE_DIR=str(runtime/'numba'),MPLCONFIGDIR=str(runtime/'mpl'),OPENBLAS_NUM_THREADS='1',NUMBA_NUM_THREADS='2')
import urano;urano.__path__.insert(0,str(Path(__file__).parent/'urano'))
spec=importlib.util.spec_from_file_location('reviewed_jm_runtime','/opt/montara/broker-h4-jmlab-audio-99db0ede/urano/native_owner_systemd_entry.py');entry=importlib.util.module_from_spec(spec);spec.loader.exec_module(entry)
entry.prepare_native_owner_runtime(engine_root=Path('/opt/montara-engine'),jm_root=Path('/opt/montara-jm'),proxy_limit_mib=256)
entry.install_reviewed_main_mix_source_access();entry.install_reviewed_main_song_transition_source()
import app as montara
montara.ENGINE=Path('/opt/montara-engine/engine')
from urano.native_owner_workspace_gate import NativeOwnerWorkspaceGate
from urano.private_jm_wsgi_socket import create_private_jm_wsgi_server
app=montara.create_montara_app(root,samples=False);app.wsgi_app=NativeOwnerWorkspaceGate(app.wsgi_app,data_root=root)
server,_=create_private_jm_wsgi_server(app,runtime)
(runtime/'ready.json').write_text(json.dumps({'ready':True,'uid':os.getuid(),'folder':workspace}))
server.serve_forever()
