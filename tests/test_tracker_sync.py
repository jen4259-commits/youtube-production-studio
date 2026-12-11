import unittest
from unittest.mock import MagicMock
from tracker_sync import sync_private_status,HEADER,TAB

class TrackerSyncTests(unittest.TestCase):
    def test_private_status_only(self):
        snapshot={"schema":1,"visibility":"private","episodes":[{"episode_id":f"EP-{i:02d}",
            "state":"unconfirmed","private_path":"/secret"} for i in range(1,201)]}
        drive=MagicMock()
        drive.permissions().list().execute.return_value={"permissions":[{"type":"user"}]}
        sheets=MagicMock()
        service=sheets.spreadsheets()
        service.get().execute.return_value={"sheets":[{"properties":{"title":"Original cases"}}]}
        values=[HEADER]+[[f"EP-{i:02d}","unconfirmed","unconfirmed","unconfirmed",0,False,"",False] for i in range(1,201)]
        service.values().get().execute.return_value={"values":values}
        service.values().update.reset_mock()
        result=sync_private_status(sheets,drive,snapshot)
        self.assertEqual(result["episodes"],200)
        self.assertEqual(service.values().update.call_args.kwargs["range"],f"'{TAB}'!A1:H201")
        self.assertEqual(service.values().update.call_args.kwargs["body"]["values"],values)
        drive.permissions().list().execute.return_value={"permissions":[{"type":"anyone"}]}
        service.values().update.reset_mock()
        with self.assertRaises(ValueError):
            sync_private_status(sheets,drive,snapshot)
        self.assertEqual(service.values().update.call_count,0)
