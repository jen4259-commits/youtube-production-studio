import unittest
from types import SimpleNamespace
from unittest.mock import patch, Mock
import muckrock_sdk

class SDKTests(unittest.TestCase):
    def test_public_search_only(self):
        client=Mock()
        client.requests.list.return_value=[SimpleNamespace(id=1,title="Case",embargo_status="public"),SimpleNamespace(id=2,title="Private",embargo_status="embargo")]
        with patch("research.reserve_muckrock_read"):
            rows=muckrock_sdk._rows(client,"requests",{"search":"bodycam","embargo_status":"public"},2)
        self.assertEqual([r["id"] for r in rows],[1])
        client.requests.list.assert_called_once_with(search="bodycam",embargo_status="public",page_size=2)
        with self.assertRaises(ValueError):
            muckrock_sdk._rows(client,"requests",{"search":"bodycam"},2)
        with self.assertRaises(ValueError):
            muckrock_sdk._rows(client,"users",{},2)

    def test_response_and_file_reads_are_bounded(self):
        client=Mock()
        client.communications.list.return_value=[SimpleNamespace(id=3,foia=1,response=True,files=[4])]
        client.files.list.return_value=[SimpleNamespace(id=4,ffile="https://cdn.muckrock.com/a.pdf")]
        with patch("research.reserve_muckrock_read"):
            rows=muckrock_sdk._rows(client,"communications",{"foia":"1","response":"true"},10)
            files=muckrock_sdk._rows(client,"files",{"communication":"3"},10)
        self.assertEqual(rows[0]["files"],[4])
        self.assertEqual(files[0]["id"],4)
        client.communications.list.assert_called_once_with(foia="1",response=True,page_size=10)
        with self.assertRaises(ValueError):
            muckrock_sdk._rows(client,"files",{},10)

if __name__=="__main__":unittest.main()
