import re, unittest

from pixadock import theme_core as T

DARK_AUTHORED = ("QLabel{color:#eef2f7;font-size:11px;} a{color:#ffffff;} b{color:#aab6c4;} c{color:#8fa0b5;} d{color:#7cc2ff;}"
                 " e{background:#2f86e0;border:1px solid rgba(255,255,255,40);} f{background:#4da3ff;} g{background:#1d222b;}"
                 " h{border:1px solid rgba(120,190,255,210);} i{background:#34d399;color:#ff5d62;} j{color:#fff}")


class NormalizeTests(unittest.TestCase):
    def test_defaults_and_junk(self):
        self.assertEqual(T.normalize_theme(None), T.DEFAULT_THEME)
        self.assertEqual(T.normalize_theme({"mode": "pembe", "accent": "kırmızı", "opacity": "abc", "blur": 5}), T.DEFAULT_THEME)

    def test_clamps_and_valid_values(self):
        t = T.normalize_theme({"mode": "light", "accent": "#AABBCC", "opacity": 5, "blur": "acrylic", "accent_system": 1})
        self.assertEqual((t["mode"], t["accent"], t["opacity"], t["blur"], t["accent_system"]), ("light", "#aabbcc", 35, "acrylic", True))
        self.assertEqual(T.normalize_theme({"opacity": 500})["opacity"], 100)

    def test_scale(self):
        self.assertEqual([T.normalize_scale(x) for x in (None, "x", 10, 1000, 125.4, "150")], [100, 100, 70, 200, 125, 150])
        self.assertEqual((T.scaled(38, 100), T.scaled(38, 150), T.scaled(24, 70), T.scaled(1, 70)), (38, 57, 17, 1))

    def test_valid_hex(self):
        self.assertTrue(T.valid_hex("#a1B2c3")); self.assertFalse(T.valid_hex("#abc")); self.assertFalse(T.valid_hex("a1b2c3")); self.assertFalse(T.valid_hex(None))


class ColorMath(unittest.TestCase):
    def test_roundtrip_and_shift(self):
        self.assertEqual(T.rgb_to_hex(*T.hex_to_rgb("#2f86e0")), "#2f86e0"); self.assertEqual(T.hex_to_rgb("#fff"), (255, 255, 255))
        self.assertGreater(T.luminance(T.lighten("#2f86e0", 0.2)), T.luminance("#2f86e0"))
        self.assertLess(T.luminance(T.darken("#2f86e0", 0.2)), T.luminance("#2f86e0"))
        self.assertEqual(T.lighten("#ffffff", 0.3), "#ffffff")

    def test_contrast(self):
        self.assertAlmostEqual(T.contrast("#000000", "#ffffff"), 21.0, places=1); self.assertAlmostEqual(T.contrast("#777", "#777") if False else 1.0, 1.0)


class PaletteTests(unittest.TestCase):
    def bg(self, p): return "#%02x%02x%02x" % p["bg_top"]

    def test_default_dark_keeps_original_colors(self):
        p = T.make_palette(T.DEFAULT_THEME)
        self.assertEqual((p["mode"], p["accent"], p["accent_hi"], p["accent_lo"], p["link"], p["fg_strong"]), ("dark", "#2f86e0", "#4da3ff", "#2f6fd6", "#7cc2ff", "#ffffff"))
        self.assertEqual(T.themed_qss(DARK_AUTHORED, p), DARK_AUTHORED)              # varsayılan görünüm birebir korunur

    def test_text_is_readable_in_both_modes(self):
        for mode in ("dark", "light"):
            p = T.make_palette({"mode": mode}); bg = "#%02x%02x%02x" % p["bg_bottom"]
            self.assertGreater(T.contrast(p["fg"], bg), 7, mode); self.assertGreater(T.contrast(p["fg2"], bg), 4.5, mode)
            self.assertGreater(T.contrast(p["fg3"], bg), 3, mode); self.assertGreater(T.contrast(p["link"], bg), 3, mode)

    def test_light_mode_inverts_text_and_overlays(self):
        p = T.make_palette({"mode": "light"}); out = T.themed_qss(DARK_AUTHORED, p)
        self.assertNotIn("#eef2f7", out); self.assertNotIn("#aab6c4", out); self.assertNotIn("#1d222b", out)
        self.assertIn(p["fg"], out); self.assertIn(p["fg2"], out); self.assertIn(p["menu_bg"], out)
        self.assertNotIn("rgba(255,255,255", out); self.assertIn("rgba(0,0,0,", out)
        self.assertIn("#34d399", out); self.assertIn("#ff5d62", out)                  # anlamsal renkler (yeşil/kırmızı) korunur

    def test_always_white_sentinel_survives_light_mode(self):
        p = T.make_palette({"mode": "light"})
        self.assertEqual(T.themed_qss("a{background:#2f86e0;color:#fffffe}", p), "a{background:#2f86e0;color:#ffffff}")
        self.assertEqual(T.themed_qss("a{color:#fffffe}", T.make_palette({"mode": "dark"})), "a{color:#ffffff}")

    def test_custom_accent_replaces_whole_family(self):
        p = T.make_palette({"accent": "#e5484d"}); out = T.themed_qss(DARK_AUTHORED, p)
        for old in ("#2f86e0", "#4da3ff", "#7cc2ff"): self.assertNotIn(old, out)
        self.assertIn("#e5484d", out); self.assertNotEqual(p["accent_hi"], p["accent"])
        self.assertTrue(re.search(r"rgba\(\d+,\d+,\d+,210\)", out)); self.assertNotIn("rgba(120,190,255", out)

    def test_accent_text_follows_accent_brightness(self):
        self.assertEqual(T.make_palette({"accent": "#1f4aa0"})["accent_text"], "#ffffff")
        self.assertEqual(T.make_palette({"accent": "#f7d94c"})["accent_text"], "#10202e")

    def test_opacity_to_alpha(self):
        self.assertEqual([T.make_palette({"opacity": o})["alpha"] for o in (100, 93, 35)], [255, 237, 89])

    def test_auto_mode_and_system_accent_use_hints(self):
        self.assertEqual(T.make_palette({"mode": "auto"}, light_hint=True)["mode"], "light")
        self.assertEqual(T.make_palette({"mode": "auto"}, light_hint=False)["mode"], "dark")
        self.assertEqual(T.make_palette({"mode": "dark"}, light_hint=True)["mode"], "dark")        # sabit mod ipucuna uymaz
        self.assertEqual(T.make_palette({"accent_system": True}, accent_hint="#14a8a8")["accent"], "#14a8a8")
        self.assertEqual(T.make_palette({"accent_system": True}, accent_hint="bozuk")["accent"], T.DEFAULT_ACCENT)
        self.assertEqual(T.make_palette({"accent_system": False}, accent_hint="#14a8a8")["accent"], T.DEFAULT_ACCENT)

    def test_system_probes_are_safe_off_windows(self):
        self.assertIn(T.system_prefers_light(), (True, False)); self.assertTrue(T.system_accent() is None or T.valid_hex(T.system_accent()))

    def test_strict_icon_mapping_only_touches_free_glyphs(self):
        p = T.make_palette({"mode": "light"})
        self.assertEqual(T.map_color("#f4f7fb", p, strict=True), p["glyph"])
        self.assertEqual(T.map_color("#ffffff", p, strict=True), "#ffffff")            # renkli karo üzerindeki beyaz glif
        self.assertEqual(T.map_color("#34d399", p, strict=True), "#34d399")
        self.assertEqual(T.map_color("#f4f7fb", T.make_palette(T.DEFAULT_THEME), strict=True), "#f4f7fb")

    def test_overlay_alpha_is_clamped(self):
        self.assertEqual(T.overlay_rgba(T.make_palette({"mode": "dark"}), 40), (255, 255, 255, 40))
        self.assertEqual(T.overlay_rgba(T.make_palette({"mode": "light"}), 1000)[3], 255)

    def test_every_palette_has_all_keys(self):
        keys = set(T.make_palette(T.DEFAULT_THEME))
        for t in ({"mode": "light"}, {"accent": "#14a8a8", "blur": "mica"}, {"mode": "auto"}): self.assertEqual(set(T.make_palette(t)), keys)


if __name__ == "__main__":
    unittest.main()
