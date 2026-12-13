import json, os, shutil, tempfile, unittest, zipfile

from pixadock import backup as B


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d, True)
        def mk(*p):
            path = os.path.join(self.d, *p); os.makedirs(path, exist_ok=True); return path
        self.mk = mk
        # "eski bilgisayar"
        self.old_home, self.old_store = mk("old", "Users", "ali"), mk("old", "Users", "ali", "AppData", "TaskbarDock", "shortcuts")
        self.old_usage = os.path.join(self.old_home, "usage.json")
        self.old_tokens = [("SHORTCUTS", self.old_store), ("USERPROFILE", self.old_home)]
        # "yeni bilgisayar"
        self.new_home, self.new_store = mk("new", "Users", "veli"), mk("new", "Users", "veli", "AppData", "TaskbarDock", "shortcuts")
        self.new_usage = os.path.join(self.new_home, "usage.json")
        self.new_tokens = [("SHORTCUTS", self.new_store), ("USERPROFILE", self.new_home)]
        self.data = mk("new", "data")

    def cfg(self):
        return {"custom": [{"id": "custom:aaaa", "name": "Not Defteri", "path": os.path.join(self.old_home, "Apps", "notes.exe"), "kind": "file", "args": "--x", "icon_path": os.path.join(self.old_store, "icons", "a.ico"), "icon_index": 0},
                           {"id": "custom:bbbb", "name": "Mağaza", "path": os.path.join(self.old_store, "Store.lnk"), "kind": "file"}],
                "order": {"apps": ["app:win", "custom:aaaa"], "ctrl": ["quick"]}, "hidden": ["w:clock"], "pinned": [{"name": "Hesap", "launch": "calc.exe", "icon": "calc.exe"}],
                "theme": {"mode": "light", "accent": "#e5484d", "opacity": 80, "blur": "acrylic"}, "scale": 125, "multi_monitor": True,
                "weather_loc": {"name": "Ankara", "lat": 39.9, "lon": 32.8}, "update_source": "ali/taskbar", "x": 100, "y": 200, "bars": {"DISPLAY2": {"x": 1}}, "update_last_check": 123.0}

    def populate_old(self):
        os.makedirs(os.path.join(self.old_store, "icons"), exist_ok=True)
        with open(os.path.join(self.old_store, "Store.lnk"), "wb") as f: f.write(b"LNKDATA")
        with open(os.path.join(self.old_store, "icons", "a.ico"), "wb") as f: f.write(b"ICO")
        with open(self.old_usage, "w", encoding="utf-8") as f: json.dump({"Claude": [["5h", 50, "1 h"]]}, f)


class RoundTrip(Base):
    def test_full_roundtrip_to_another_machine(self):
        self.populate_old(); bundle = os.path.join(self.d, "out.zip")
        s = B.export_settings(self.cfg(), bundle, usage_file=self.old_usage, store_dir=self.old_store, tokens=self.old_tokens)
        self.assertEqual((s["shortcuts"], s["usage"]), (2, True))
        current = {"x": 5, "y": 6, "custom": [{"id": "custom:zzzz", "name": "Eski", "path": "C:\\eski", "kind": "dir"}], "dock": "top", "update_last_check": 9.0}
        new, rep = B.import_settings(bundle, current, usage_file=self.new_usage, store_dir=self.new_store, data_dir=self.data, tokens=self.new_tokens)
        # yollar yeni bilgisayara uyarlandı
        self.assertEqual(new["custom"][0]["path"], os.path.join(self.new_home, "Apps", "notes.exe"))
        self.assertEqual(new["custom"][0]["icon_path"], os.path.join(self.new_store, "icons", "a.ico"))
        self.assertEqual(new["custom"][1]["path"], os.path.join(self.new_store, "Store.lnk"))
        # kısayol kopyaları ve kullanım dosyası geldi
        with open(os.path.join(self.new_store, "Store.lnk"), "rb") as f: self.assertEqual(f.read(), b"LNKDATA")
        with open(os.path.join(self.new_store, "icons", "a.ico"), "rb") as f: self.assertEqual(f.read(), b"ICO")
        with open(self.new_usage, encoding="utf-8") as f: self.assertEqual(json.load(f)["Claude"][0][1], 50)
        # diğer ayarlar
        self.assertEqual((new["scale"], new["multi_monitor"], new["theme"]["mode"], new["theme"]["blur"], new["weather_loc"]["name"]), (125, True, "light", "acrylic", "Ankara"))
        self.assertEqual((new["order"], new["hidden"], new["update_source"]), ({"apps": ["app:win", "custom:aaaa"], "ctrl": ["quick"]}, ["w:clock"], "ali/taskbar"))
        # konum bilgisi pakette yok -> bu bilgisayarınki korunur; pakette olmayan "dock" silinir (tam kopya)
        self.assertEqual((new["x"], new["y"], new["update_last_check"]), (5, 6, 9.0)); self.assertNotIn("dock", new); self.assertNotIn("bars", new)
        self.assertEqual((rep["shortcuts"], rep["usage"], rep["settings"]), (2, True, len(new) - 3))
        self.assertTrue(os.path.exists(rep["backup"]))                                   # mevcut ayarların yedeği alındı
        with open(rep["backup"], encoding="utf-8") as f: self.assertEqual(json.load(f)["custom"][0]["name"], "Eski")
        self.assertIn("Not Defteri", rep["missing"]); self.assertNotIn("Mağaza", rep["missing"])    # hedefi olmayan uyarı listesinde
        self.assertNotIn("Hesap", rep["missing"])                                          # PATH'ten çözülen "calc.exe" kontrol edilmez

    def test_export_has_no_machine_specific_keys_or_absolute_user_paths(self):
        self.populate_old(); bundle = os.path.join(self.d, "o.zip")
        B.export_settings(self.cfg(), bundle, usage_file=self.old_usage, store_dir=self.old_store, tokens=self.old_tokens)
        with zipfile.ZipFile(bundle) as z: m = json.loads(z.read("manifest.json"))
        s = m["settings"]
        for k in ("x", "y", "bars", "update_last_check"): self.assertNotIn(k, s)
        raw = json.dumps(s); self.assertNotIn(self.old_home, raw); self.assertIn("{USERPROFILE}", raw); self.assertIn("{SHORTCUTS}", raw)
        self.assertEqual((m["app"], m["format"]), ("PixaDock", B.FORMAT))

    def test_export_without_usage_or_shortcuts(self):
        bundle = os.path.join(self.d, "o.zip")
        s = B.export_settings({"scale": 90}, bundle, usage_file=os.path.join(self.d, "yok.json"), store_dir=os.path.join(self.d, "yok"), tokens=[])
        self.assertEqual(s, {"settings": 1, "shortcuts": 0, "usage": False})
        new, rep = B.import_settings(bundle, {}, usage_file=self.new_usage, store_dir=self.new_store, data_dir=self.data, tokens=[])
        self.assertEqual((new, rep["usage"], rep["shortcuts"]), ({"scale": 90}, False, 0))


class Sanitize(unittest.TestCase):
    def test_junk_is_cleaned_not_trusted(self):
        c, skipped = B.sanitize({"scale": 9999, "theme": {"mode": "x", "accent": "red", "opacity": "?"}, "multi_monitor": 1, "dock": "left",
                                 "weather_loc": {"lat": 99, "lon": 0}, "start_size": [1, 99999], "update_source": "http://evil/x", "hidden": ["a", 5, None],
                                 "custom": [{"name": "x"}, "str", {"id": "custom:1", "name": "ok", "path": "C:\\a", "kind": "zzz", "icon_index": "7"}, {"id": "custom:1", "name": "dup", "path": "C:\\b"}],
                                 "pinned": [{"name": "p"}, {"name": "ok", "launch": "calc.exe", "evil": "x"}], "order": {"apps": ["a", 1], "bogus": ["x"]}, "unknown": 1})
        self.assertEqual((c["scale"], c["theme"]["mode"], c["theme"]["accent"], c["multi_monitor"]), (200, "dark", "#2f86e0", True))
        for k in ("dock", "weather_loc", "update_source"): self.assertIn(k, skipped); self.assertNotIn(k, c)
        self.assertEqual(c["start_size"], [300, 3000]) if "start_size" in c else None
        self.assertEqual(c["hidden"], ["a"]); self.assertEqual(c["order"], {"apps": ["a"]}); self.assertNotIn("unknown", c)
        self.assertEqual([i["name"] for i in c["custom"]], ["ok", "dup"]); self.assertEqual(c["custom"][0]["kind"], "file"); self.assertEqual(c["custom"][0]["icon_index"], 7)
        self.assertEqual(len({i["id"] for i in c["custom"]}), 2)                    # yinelenen kimlik yenilendi
        self.assertEqual(c["pinned"], [{"name": "ok", "launch": "calc.exe"}])

    def test_sources(self):
        for ok in ("", "ali/depo", "https://x.example/latest.json"): self.assertIn("update_source", B.sanitize({"update_source": ok})[0])
        for bad in ("http://x", "javascript:1", "a/b/c", "x" * 400, 5): self.assertNotIn("update_source", B.sanitize({"update_source": bad})[0])

    def test_tokens_roundtrip_and_boundaries(self):
        toks = [("USERPROFILE", "/home/ali")]
        out = B.tokenize({"a": "/home/ali/x.exe", "b": "/home/alice/x.exe", "c": ["/home/ali"], "n": 3}, toks)
        self.assertEqual(out, {"a": "{USERPROFILE}/x.exe", "b": "/home/alice/x.exe", "c": ["{USERPROFILE}"], "n": 3})   # "/home/alice" ayrı klasör
        self.assertEqual(B.detokenize(out, [("USERPROFILE", "/home/veli")])["a"], os.path.join("/home/veli", "x.exe"))
        self.assertEqual(B.detokenize({"z": "{BILINMEYEN}/x"}, toks), {"z": "{BILINMEYEN}/x"})


class Security(Base):
    def zipfile_with(self, members, manifest=None):
        p = os.path.join(self.d, "evil.zip")
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("manifest.json", json.dumps(manifest if manifest is not None else {"app": "TaskbarDock", "format": 1, "settings": {"scale": 100}}))
            for name, data in members: z.writestr(name, data)
        return p

    def imp(self, p, cfg=None):
        return B.import_settings(p, cfg or {}, usage_file=self.new_usage, store_dir=self.new_store, data_dir=self.data, tokens=self.new_tokens)

    def test_path_traversal_and_absolute_names_rejected(self):
        outside = os.path.join(self.d, "pwned.txt")
        for bad in ("shortcuts/../../pwned.txt", "../pwned.txt", "/etc/pwned", "shortcuts/C:/x", "shortcuts\\..\\x"):
            with self.assertRaises(B.BackupError, msg=bad): self.imp(self.zipfile_with([(bad, b"x")]))
        self.assertFalse(os.path.exists(outside)); self.assertEqual(os.listdir(self.data) if os.path.isdir(self.data) else [], [])   # hiçbir şey değişmedi, yedek bile alınmadı

    def test_not_a_bundle(self):
        junk = os.path.join(self.d, "j.zip")
        with open(junk, "wb") as f: f.write(b"not a zip")
        with self.assertRaises(B.BackupError): self.imp(junk)
        with self.assertRaises(B.BackupError): self.imp(os.path.join(self.d, "yok.zip"))
        nomanifest = os.path.join(self.d, "n.zip")
        with zipfile.ZipFile(nomanifest, "w") as z: z.writestr("x.txt", "1")
        with self.assertRaises(B.BackupError) as c: self.imp(nomanifest)
        self.assertIn("manifest", str(c.exception))

    def test_wrong_app_newer_format_and_bad_manifest(self):
        for mf, frag in (({"app": "Baska", "format": 1, "settings": {}}, "ait değil"), ({"app": "TaskbarDock", "format": 99, "settings": {}}, "daha yeni"),
                         ({"app": "TaskbarDock", "format": 1, "settings": [1]}, "okunamadı"), ({"app": "TaskbarDock", "format": "x", "settings": {}}, "daha yeni"), ([1, 2], "ait değil")):
            with self.assertRaises(B.BackupError) as c: self.imp(self.zipfile_with([], mf))
            self.assertIn(frag, str(c.exception), mf)
        bad = os.path.join(self.d, "b.zip")
        with zipfile.ZipFile(bad, "w") as z: z.writestr("manifest.json", "{bozuk json")
        with self.assertRaises(B.BackupError): self.imp(bad)

    def test_size_limits(self):
        old_total, old_files = B.MAX_TOTAL, B.MAX_FILES
        try:
            B.MAX_TOTAL = 10
            with self.assertRaises(B.BackupError): self.imp(self.zipfile_with([("shortcuts/a.lnk", b"x" * 100)]))
            B.MAX_TOTAL = old_total; B.MAX_FILES = 2
            with self.assertRaises(B.BackupError): self.imp(self.zipfile_with([("shortcuts/a", b"1"), ("shortcuts/b", b"1")]))
        finally:
            B.MAX_TOTAL, B.MAX_FILES = old_total, old_files

    def test_legacy_taskbar_dock_bundles_are_still_accepted(self):
        new, rep = self.imp(self.zipfile_with([], {"app": "TaskbarDock", "format": 1, "settings": {"scale": 130}}))
        self.assertEqual(new["scale"], 130)
        new, rep = self.imp(self.zipfile_with([], {"app": "PixaDock", "format": 1, "settings": {"scale": 140}}))
        self.assertEqual(new["scale"], 140)

    def test_unknown_members_are_ignored(self):
        new, rep = self.imp(self.zipfile_with([("readme.txt", b"x"), ("shortcuts/ok.lnk", b"1"), ("shortcuts/", b"")]))
        self.assertEqual(rep["shortcuts"], 1); self.assertTrue(os.path.exists(os.path.join(self.new_store, "ok.lnk"))); self.assertEqual(new["scale"], 100)


class Backups(Base):
    def test_old_backups_pruned_to_limit_and_never_overwritten(self):
        for i in range(B.KEEP_BACKUPS + 4): B.backup_current({"i": i}, self.data, now=1_700_000_000 + i)
        names = sorted(os.listdir(os.path.join(self.data, "backups")))
        self.assertEqual(len(names), B.KEEP_BACKUPS)
        a = B.backup_current({"v": 1}, self.data, now=1_800_000_000); b = B.backup_current({"v": 2}, self.data, now=1_800_000_000)   # aynı saniye
        self.assertNotEqual(a, b)
        with open(a, encoding="utf-8") as f: self.assertEqual(json.load(f), {"v": 1})


if __name__ == "__main__":
    unittest.main()
