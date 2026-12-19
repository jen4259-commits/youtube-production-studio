import json
from pathlib import Path
from netflix_studio_engine.plugins import plugin_cloud_5tb_tier as tier

def test_remote_pull(monkeypatch,tmp_path):
    monkeypatch.setenv('CRUSH3D_VAULT_REMOTE','gdrive5tb:JiNXd_Studio_5TB')
    monkeypatch.setattr(tier,'resolve_cloud_5tb_root',lambda:None)
    monkeypatch.setattr(tier.shutil,'which',lambda name:'/usr/bin/rclone')
    def copy(args,**kw):
        assert args[:3]==['rclone','copy','gdrive5tb:JiNXd_Studio_5TB/Case_Exhibits/EP-01']
        Path(args[3],'exhibit.txt').write_text('source')
    monkeypatch.setattr(tier.subprocess,'run',copy)
    receipt=tier.pull_episode_for_production('EP-01',tmp_path)
    assert receipt['transport']=='rclone_read_only'
    assert receipt['files_pulled']==1
    assert receipt['publication_approved'] is False
    assert json.loads((tmp_path/'EP-01'/'EPHEMERAL_PULL_RECEIPT.json').read_text())==receipt
