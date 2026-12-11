import unittest
from crushd_show_direction import direction_for_scene, episode_direction_audit

class ShowDirectionTests(unittest.TestCase):
    def test_three_host_handoffs_and_unbound_cues(self):
        turns=[{"speaker":r,"text":"Test"} for r in ("karma","anon","justice")]
        d=direction_for_scene("host_exchange",turns,{"hud_title":"RECORD","focus":"Highlighted passage","breakin":"evidence","sfx":"glass_tick"},["https://example.org"])
        self.assertFalse(d["issues"])
        self.assertEqual(d["turns"][2]["responds_to_turn"],2)
        self.assertIsNone(d["pointer"]["coordinates"])
        self.assertIsNone(d["breakin"]["asset_id"])
        self.assertTrue(d["sound"]["protect_source_audio"])
        audit=episode_direction_audit([{"section_type":"host_exchange","dialogue":turns,"direction":d}])
        self.assertFalse(audit["issues"])
        self.assertFalse(audit["render_cues_bound"])
        self.assertFalse(audit["release_approved"])

    def test_missing_host_is_flagged(self):
        turns=[{"speaker":"karma","text":"Test"}]
        d=direction_for_scene("host_exchange",turns,{},[])
        self.assertTrue(d["issues"])
        self.assertTrue(episode_direction_audit([{"section_type":"host_exchange","dialogue":turns,"direction":d}])["issues"])

    def test_unverified_sting_and_injected_coordinates_ignored(self):
        d=direction_for_scene("case_breakdown",[],{"breakin":"unknown","sfx":"update_sting","coordinates":[1,2]},[])
        self.assertEqual(d["sound"]["kind"],"none")
        self.assertEqual(d["breakin"]["kind"],"none")
        self.assertIsNone(d["pointer"]["coordinates"])

if __name__=="__main__": unittest.main()
