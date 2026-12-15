import unittest
from unittest.mock import Mock
from .provider_router import ProviderRouter

class RouterTest(unittest.TestCase):
    def test_authorized(self):
        cloud=Mock(return_value={"state":"PROPOSAL","text":"Review","provider":"cloudflare"})
        local=Mock()
        router=ProviderRouter({"cloudflare":cloud,"lightning":local},lambda p:p=="cloudflare")
        self.assertEqual(router.propose("cloudflare",{},"test")["text"],"Review")
        with self.assertRaises(PermissionError):
            router.propose("lightning",{},"test")
        local.assert_not_called()
    def test_no_fallback(self):
        cloud=Mock(side_effect=TimeoutError)
        lightning=Mock()
        router=ProviderRouter({"cloudflare":cloud,"lightning":lightning},lambda p:True)
        with self.assertRaises(TimeoutError):
            router.propose("cloudflare",{},"test")
        lightning.assert_not_called()
    def test_wrong_provider(self):
        router=ProviderRouter({"cloudflare":lambda w,t:{"state":"PROPOSAL","text":"Review","provider":"lightning"}},lambda p:True)
        with self.assertRaises(ValueError):
            router.propose("cloudflare",{},"test")
