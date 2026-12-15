import unittest,tempfile,zipfile,json,hashlib
from pathlib import Path
from unified_director.staff_import import import_bundle
class StaffImportTests(unittest.TestCase):
    def test_registration(self):
        roster=[{"id":"D01-W01","department":1,"role":"scriptwriter","identity":None}]
        portrait=b"fixture"
        record={**roster[0],"identity":{"name":"Test worker","portrait":"portraits/D01-W01.jpeg","portrait_sha256":hashlib.sha256(portrait).hexdigest()}}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bundle.zip"
            for data in (portrait,b"tampered"):
                with zipfile.ZipFile(p,"w") as z:
                    z.writestr("staff_identities.json",json.dumps([record]))
                    z.writestr(record["identity"]["portrait"],data)
                if data==portrait:
                    result=import_bundle(p,roster)[0]
                    self.assertFalse(result["operational"])
                    self.assertEqual(result["permissions"],[])
                    self.assertEqual(result["tools"],[])
                else:
                    with self.assertRaises(ValueError):import_bundle(p,roster)
