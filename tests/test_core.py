"""Qt gerektirmeyen çekirdek mantık testleri: sysctl, lnk, power."""
import os, struct, tempfile, unittest

from pixadock import lnk, power, sysctl

from .helpers import build_lnk


class RadioTests(unittest.TestCase):
    def test_script_builder(self):
        s = sysctl.radio_script("WiFi", "Off")
        self.assertIn("'WiFi'", s); self.assertIn("RadioState]::Off", s)
        self.assertNotIn("@KIND@", s); self.assertNotIn("@STATE@", s)
        self.assertNotIn("SetStateAsync", sysctl.radio_script())

    def test_parse_output(self):
        self.assertEqual(sysctl.parse_radio_output("uyarı\n{\"wifi\":\"On\",\"bt\":\"Off\",\"wmi\":null}\n"), {"wifi": "On", "bt": "Off", "wmi": None})
        self.assertIsNone(sysctl.parse_radio_output("hata")); self.assertIsNone(sysctl.parse_radio_output(""))
        self.assertIsNone(sysctl.parse_radio_output(None))

    def test_radio_on(self):
        self.assertEqual([sysctl.radio_on(x) for x in ("On", "Off", "Disabled", "Unknown", None)], [True, False, False, None, None])

    def test_guid_layout(self):
        import ctypes, uuid
        g = sysctl.GUID("A95664D2-9614-4F35-A746-DE8DB63617E6")
        self.assertEqual(bytes(g), uuid.UUID("A95664D2-9614-4F35-A746-DE8DB63617E6").bytes_le)
        self.assertEqual(ctypes.sizeof(g), 16)


class LnkTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(__import__("shutil").rmtree, self.d, True)

    def w(self, name, data):
        p = os.path.join(self.d, name)
        with open(p, "wb") as f: f.write(data)
        return p

    def test_target_and_icon(self):
        r = lnk.parse_lnk(self.w("a.lnk", build_lnk(base="C:\\Program Files\\App\\app.exe", icon="%SystemRoot%\\i\\app.ico", icon_index=3)))
        self.assertEqual((r["target"], r["index"]), ("C:\\Program Files\\App\\app.exe", 3)); self.assertTrue(r["icon"].endswith("app.ico"))

    def test_split_base_suffix_and_ansi(self):
        r = lnk.parse_lnk(self.w("b.lnk", build_lnk(base="C:\\Tools\\", suffix="x.exe", unicode=False)))
        self.assertEqual(r["target"], "C:\\Tools\\x.exe"); self.assertIsNone(r["icon"])

    def test_unicode_linkinfo(self):
        r = lnk.parse_lnk(self.w("u.lnk", build_lnk(base="C:\\Üç\\ş.exe".replace("ş", "s"), li_unicode=True, icon="C:\\i.dll", icon_index=-5)))
        self.assertEqual((r["target"], r["index"]), ("C:\\Üç\\s.exe", -5))

    def test_packaged_app_shortcut_has_no_target(self):
        r = lnk.parse_lnk(self.w("c.lnk", build_lnk(base=None)))
        self.assertEqual((r["target"], r["icon"]), (None, None))

    def test_relative_path(self):
        with open(os.path.join(self.d, "t.txt"), "w") as f: f.write("x")
        r = lnk.parse_lnk(self.w("rel.lnk", build_lnk(base=None, idlist=False, rel=".\\t.txt")))
        self.assertTrue(r["target"] and r["target"].endswith("t.txt"))

    def test_corrupt_files(self):
        self.assertIsNone(lnk.parse_lnk(self.w("bad.lnk", b"not a shortcut")))
        self.assertIsNone(lnk.parse_lnk(os.path.join(self.d, "yok.lnk")))
        lnk.parse_lnk(self.w("trunc.lnk", build_lnk(base="C:\\a\\b.exe")[:90]))      # çökmemeli


class PadTests(unittest.TestCase):
    def test_wired_unknown_is_not_claimed_wireless(self):
        p = power.merge_pads([(0, None, "wired")], [], [])
        self.assertEqual(p[0][2:4], (None, "wired")); self.assertIn("Kablolu (veya pil bilgisi verilmiyor)", power.pad_tooltip_lines(p)[0])

    def test_windows_battery_report_wins(self):
        p = power.merge_pads([(0, None, "wired")], [{"name": "Xbox Wireless Controller", "pct": 72, "status": 1}], [])
        self.assertEqual((p[0][1], p[0][2], p[0][3]), (3, 72, "battery")); self.assertIn("%72", power.pad_tooltip_lines(p)[0])

    def test_ble_fallback_filters_non_controllers(self):
        p = power.merge_pads([(0, None, "wired")], [], [{"name": "Xbox Wireless Controller", "pct": 40}, {"name": "Kulaklık", "pct": 90}])
        self.assertEqual((len(p), p[0][2], p[0][1]), (1, 40, 2))

    def test_charging_and_levels(self):
        p = power.merge_pads([(0, None, "unknown")], [{"name": "Pad", "pct": 15, "status": 3}], [])
        self.assertIn("şarj oluyor", power.pad_tooltip_lines(p)[0]); self.assertEqual(p[0][1], 1)
        for pct, lvl in ((5, 0), (35, 1), (36, 2), (70, 2), (71, 3)):
            self.assertEqual(power.merge_pads([], [{"name": "p", "pct": pct}], [])[0][1], lvl, pct)

    def test_xinput_only_and_empty(self):
        self.assertIn("Orta", power.pad_tooltip_lines(power.merge_pads([(0, 2, "battery")], [], []))[0])
        self.assertIn("alınamadı", power.pad_tooltip_lines(power.merge_pads([(0, None, "unknown")], [], []))[0])
        self.assertEqual(power.merge_pads([], [], []), [])
        self.assertEqual(power.merge_pads([], [], [{"name": "DualSense Wireless Controller", "pct": 88}])[0][2], 88)

    def test_garbage_input_does_not_crash(self):
        self.assertEqual(power.merge_pads([], ["x", None, {"pct": "?"}][:2], None), [])


if __name__ == "__main__":
    unittest.main()
