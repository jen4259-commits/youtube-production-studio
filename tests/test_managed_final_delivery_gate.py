import json, tempfile, unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from types import SimpleNamespace
from diamond_editorial_integrity import template
from youtube_delivery import require_managed_editorial_review
from delivery_tools import sha256

class ManagedFinalGateTests(unittest.TestCase):
    def test_missing_stale_changed_and_exact_review(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); master=root/"master.mp4";master.write_bytes(b"fixture")
            p=SimpleNamespace(root=root,case_info={"managed_newsroom":True,"episode":"EP-204"})
            with self.assertRaisesRegex(ValueError,"review missing"):
                require_managed_editorial_review(p,master)
            review=template();digest=sha256(master)
            review.update(case_id="EP-204",render_sha256=digest,case_status_as_of=datetime.now(timezone.utc).isoformat())
            for row in review["checks"].values():
                row.update(status="passed",reviewer="synthetic fixture",rationale="fixture",source_refs=["fixture"])
            review["producer_approval"]={"approved":True,"reviewer":"fixture","render_sha256":digest}
            def save(): (root/"editorial_review.json").write_text(json.dumps(review))
            save();require_managed_editorial_review(p,master)
            review["case_status_as_of"]=(datetime.now(timezone.utc)-timedelta(days=2)).isoformat();save()
            with self.assertRaisesRegex(ValueError,"24 hours"):require_managed_editorial_review(p,master)
            review["case_status_as_of"]=datetime.now(timezone.utc).isoformat();review["case_id"]="EP-205";save()
            with self.assertRaisesRegex(ValueError,"different episode"):require_managed_editorial_review(p,master)
            review["case_id"]="EP-204";save();master.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"exact render"):require_managed_editorial_review(p,master)
    def test_held_and_legacy(self):
        p=SimpleNamespace(case_info={"managed_newsroom":True,"publication_hold":True})
        with self.assertRaisesRegex(ValueError,"held"):require_managed_editorial_review(p,None)
        p.case_info={}
        require_managed_editorial_review(p,None)
