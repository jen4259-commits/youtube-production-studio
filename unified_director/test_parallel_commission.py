import tempfile,unittest,threading,time
from pathlib import Path
from .parallel_commission import run
from .provider_router import ProviderRouter

class ParallelCommissionTest(unittest.TestCase):
    def test_full_roster(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"staff.db"
            roster={str(i):{"id":i} for i in range(60)}
            lock=threading.Lock()
            active=peak=0
            def ask(w,t):
                nonlocal active,peak
                with lock:
                    active+=1
                    peak=max(peak,active)
                time.sleep(.01)
                with lock: active-=1
                return {"state":"PROPOSAL","text":"Review","provider":"mock"}
            router=ProviderRouter({"mock":ask},lambda p:True)
            result=run(path,roster,router,"mock")
            self.assertEqual(len(set(result["completed"])),60)
            self.assertEqual(result["failures"],[])
            self.assertLessEqual(peak,4)
            self.assertGreater(peak,1)
            self.assertEqual(run(path,roster,router,"mock")["completed"],[])
    def test_stop_on_failure(self):
        with tempfile.TemporaryDirectory() as d:
            def ask(w,t): raise PermissionError("Quota")
            router=ProviderRouter({"mock":ask},lambda p:True)
            result=run(Path(d)/"staff.db",{str(i):{} for i in range(60)},router,"mock")
            self.assertEqual(result["completed"],[])
            self.assertEqual(len(result["failures"]),4)
