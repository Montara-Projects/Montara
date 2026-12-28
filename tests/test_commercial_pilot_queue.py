from urano.commercial_pilot_queue import PilotQueue

def test_priority_and_real_admission(tmp_path):
    now=[1000.]
    q=PilotQueue(tmp_path/"q.sqlite",clock=lambda:now[0])
    low=q.submit("free","free","push","p")
    middle=q.submit("plus","plus","push","p")
    high=q.submit("studio","pro","push","p")
    assert not q.claim(low)
    assert q.claim(high)
    now[0]+=90
    assert not q.claim(middle)
    q.finish(high,1)
    assert not q.claim(low)
    assert q.claim(middle)
    q.finish(middle,1)
    assert q.claim(low)
    q.finish(low,1)
    assert q.snapshot("free")["counts"]=={"push":1}

def test_cancel_and_trial_exclusive(tmp_path):
    import pytest
    now=[1000.]
    q=PilotQueue(tmp_path/"q.sqlite",clock=lambda:now[0])
    j=q.submit("free","free","push","p")
    assert q.cancel("free")
    assert not q.claim(j)
    k=q.submit("free","free","push","p",2)
    now[0]+=60
    assert q.claim(k)
    q.finish(k,2)
    with pytest.raises(ValueError):q.submit("free","free","stage","s")
    with pytest.raises(ValueError):q.submit("free","free","push","p")
    assert q.snapshot("free")["counts"]=={"push":2}
