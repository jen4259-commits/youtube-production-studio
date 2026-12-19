import studio_runner as runner

def test_status_survives_missing_voice_registry(monkeypatch,tmp_path):
    def missing():
        raise FileNotFoundError('missing registry')
    monkeypatch.setattr(runner,'cast',missing)
    monkeypatch.setattr(runner,'SHARED',tmp_path)
    monkeypatch.setattr(runner,'available',lambda url:False)
    monkeypatch.setattr(runner,'cloud_tier_status',lambda **kw:{})
    result=runner.status()
    assert result['approved_voices']=={}
    assert result['voice_preflight_error']=='missing registry'
    assert result['publication_approved'] is False
