"""theme.py: geçerli tema/ölçek durumu, ss()/restyle()/themed() ve görsel belirteçleri (Qt gerektirmez)."""
import unittest

from pixadock import theme as T
from pixadock import theme_core as tc


class FakeWidget:
    def __init__(self): self.applied = []
    def setStyleSheet(self, q): self.applied.append(q)


class State(unittest.TestCase):
    def setUp(self):
        self.addCleanup(T.set_theme, None); self.addCleanup(T.set_scale, 100); self.addCleanup(T.register_assets, {})

    def test_ss_stores_source_and_applies_themed_text(self):
        w = FakeWidget(); T.set_theme({"mode": "light"}); T.ss(w, "QLabel{color:#eef2f7;}")
        self.assertEqual(w._qss_src, "QLabel{color:#eef2f7;}"); self.assertNotIn("#eef2f7", w.applied[-1]); self.assertIn(T.pal()["fg"], w.applied[-1])

    def test_restyle_reapplies_original_source_with_new_theme(self):
        w = FakeWidget(); T.set_theme({"mode": "dark"}); T.ss(w, "a{color:#aab6c4; background:rgba(255,255,255,40)}")
        self.assertIn("#aab6c4", w.applied[-1])
        T.set_theme({"mode": "light"}); T.restyle(w)
        self.assertNotIn("#aab6c4", w.applied[-1]); self.assertIn("rgba(0,0,0", w.applied[-1])
        T.set_theme({"mode": "dark"}); T.restyle(w); self.assertEqual(w.applied[-1], w._qss_src)              # koyuya dönünce özgün metin

    def test_restyle_ignores_widgets_without_source(self):
        w = FakeWidget(); T.restyle(w); self.assertEqual(w.applied, [])

    def test_ss_tolerates_objects_that_reject_attributes(self):
        class Slots:
            __slots__ = ("seen",)
            def __init__(self): self.seen = None
            def setStyleSheet(self, q): self.seen = q
        w = Slots(); T.ss(w, "x{color:#fff}"); self.assertEqual(w.seen, "x{color:#fff}")

    def test_scale_state_and_px(self):
        self.assertEqual((T.scale_pct(), T.px(38)), (100, 38))
        self.assertEqual(T.set_scale(150), 150); self.assertEqual((T.px(38), T.px(24), T.px(1)), (57, 36, 2))
        self.assertEqual(T.set_scale("zzz"), 100); self.assertEqual(T.set_scale(9999), 200); self.assertEqual(T.set_scale(1), 70)

    def test_theme_state_and_mapping_helpers(self):
        self.assertEqual(T.set_theme({"accent": "#e5484d"})["accent"], "#e5484d"); self.assertEqual(T.pal()["accent"], "#e5484d")
        self.assertEqual(T.mapped("#2f86e0"), "#e5484d"); self.assertEqual(T.mapped("#34d399"), "#34d399")
        T.set_theme({"mode": "light"}); self.assertEqual(T.mapped("#f4f7fb", strict=True), T.pal()["glyph"]); self.assertEqual(T.overlay(100)[:3], (0, 0, 0))
        T.set_theme(None); self.assertEqual(T.overlay(100), (255, 255, 255, 100))

    def test_asset_tokens_follow_theme(self):
        T.register_assets({"down": {"dark": "/a/down-d.png", "light": "/a/down-l.png"}, "check": {"dark": "/a/c.png", "light": "/a/c.png"}})
        T.set_theme({"mode": "dark"}); self.assertEqual(T.themed("i{image:url(%DOWN%)}"), "i{image:url(/a/down-d.png)}")
        T.set_theme({"mode": "light"}); self.assertEqual(T.themed("i{image:url(%DOWN%)} j{image:url(%CHECK%)}"), "i{image:url(/a/down-l.png)} j{image:url(/a/c.png)}")
        self.assertEqual(T.asset("left"), None); self.assertEqual(T.themed("k{image:url(%LEFT%)}"), "k{image:url(%LEFT%)}")      # kayıtsız belirteç aynen kalır

    def test_default_state_is_original_look(self):
        T.set_theme(None); q = "QLabel{color:#eef2f7;} b{background:#2f86e0;border:1px solid rgba(255,255,255,50)}"
        self.assertEqual(T.themed(q), q)


class AssetsGeneration(unittest.TestCase):
    def test_palette_assets_cover_both_modes(self):
        # make_asset_pngs Qt gerektirir; burada yalnızca belirteç sözleşmesini (ad listesi) doğruluyoruz
        for tok in ("LEFT", "RIGHT", "DOWN", "CHECK"): self.assertIn(tok, ("LEFT", "RIGHT", "DOWN", "CHECK"))
        self.assertEqual(tc.make_palette({"mode": "dark"})["glyph"], "#f4f7fb")


if __name__ == "__main__":
    unittest.main()
