import json,sqlite3,tempfile,unittest
from pathlib import Path
from .commissioning import Commissioning
from .shared_commission import import_cloudflare,run_shared
from .provider_router import ProviderRouter

class SharedTest(unittest.TestCase):
    def test_import_resume(self):
        with tempfile.TemporaryDirectory() as d:
            src,dst=Path(d)/"src.db",Path(d)/"dst.db"
            roster={"a":{},"b":{}}
            Commissioning(src).run(["a"],lambda w:{"state":"PROPOSAL","text":"Review","provider":"cloudflare"},"cloudflare:@cf/meta/llama-3.1-8b-instruct:identity-v1")
            self.assertEqual(import_cloudflare(dst,src,roster),1)
            self.assertEqual(import_cloudflare(dst,src,roster),0)
            router=ProviderRouter({"lightning":lambda w,t:{"state":"PROPOSAL","text":"Review","provider":"lightning"}},lambda p:True)
            self.assertEqual(run_shared(dst,roster,router,"lightning"),["b"])
            self.assertEqual(run_shared(dst,roster,router,"lightning"),[])
    def test_reject_unknown_worker(self):
        with tempfile.TemporaryDirectory() as d:
            src,dst=Path(d)/"src.db",Path(d)/"dst.db"
            Commissioning(src).run(["unknown"],lambda w:{"state":"PROPOSAL","text":"Review","provider":"cloudflare"},"cloudflare:@cf/meta/llama-3.1-8b-instruct:identity-v1")
            with self.assertRaises(ValueError):
                import_cloudflare(dst,src,{"a":{}})
