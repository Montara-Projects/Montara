import shutil,sys
from pathlib import Path
import pytest
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'companion')]
from local_video import acquire_render_cache,trim_render_cache,segment_workers_for_sources

def test_three_local_workers_only_when_capacity_is_available():
    assert segment_workers_for_sources(['/tmp/source.mp4'],platform='darwin',cpu_count=8,memory_bytes=32*1024**3)==3
    assert segment_workers_for_sources(['/Volumes/USB/source.mp4'],platform='darwin',cpu_count=8,memory_bytes=32*1024**3)==1
    assert segment_workers_for_sources(['/Volumes/USB/source.mp4'],platform='darwin',cpu_count=8,memory_bytes=32*1024**3,flat_parallel=True)==3
    assert segment_workers_for_sources(['/tmp/source.mp4'],platform='darwin',cpu_count=4,memory_bytes=32*1024**3)==2

@pytest.mark.skipif(sys.platform=='win32',reason='POSIX lock')
def test_persistent_cache_is_project_scoped_and_exclusive(tmp_path):
    folder=tmp_path/'project';root=folder/'.montara-renders'/'job';root.mkdir(parents=True)
    key='a'*40;cache=folder/'.montara-render-cache'/key
    actual,lock=acquire_render_cache(root,{'engine':key},cache)
    assert actual==cache and lock
    assert acquire_render_cache(root,{'engine':key},tmp_path/'outside')==(None,None)
    assert acquire_render_cache(root,{'engine':key},cache)==(None,None)
    lock.close()
    second,lock2=acquire_render_cache(root,{'engine':key},cache)
    assert second==cache
    lock2.close()

def test_trim_only_completed_generated_objects(tmp_path):
    cache=tmp_path/'cache';folder=cache/'segments';folder.mkdir(parents=True)
    original=folder/'original.mp4';original.write_bytes(b'original')
    segment=folder/('b'*24+'.mp4');segment.write_bytes(b'segment')
    stamp=segment.with_suffix('.mp4.json');stamp.write_text('{}')
    partial=folder/('c'*24+'.tmp.mp4');partial.write_bytes(b'partial')
    unverified=folder/('d'*24+'.mp4');unverified.write_bytes(b'no stamp')
    assert trim_render_cache(cache,limit=0,reserve=0)==0
    assert not segment.exists() and not stamp.exists()
    assert original.read_bytes()==b'original' and partial.exists() and unverified.exists()
