"""Eski adlı (TaskbarDock) veri klasörünün PixaDock'a taşınması."""
import json, os, shutil, tempfile, unittest

from pixadock import paths as P


class Migration(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d, True)
        self.old = os.path.join(self.d, "AppData", "TaskbarDock"); self.new = os.path.join(self.d, "AppData", "PixaDock")
        os.makedirs(os.path.join(self.old, "shortcuts", "icons"))
        with open(os.path.join(self.old, "shortcuts", "Store.lnk"), "wb") as f: f.write(b"LNK")
        cfg = {"custom": [{"name": "Mağaza", "path": os.path.join(self.old, "shortcuts", "Store.lnk")},
                          {"name": "Uygulama", "path": "C:\\Apps\\a.exe", "icon_path": os.path.join(self.old, "shortcuts", "icons", "a.ico")}],
               "other": os.path.join(self.d, "AppData", "TaskbarDockExtra", "x"), "scale": 120}
        with open(os.path.join(self.old, "taskbar_config.json"), "w", encoding="utf-8") as f: json.dump(cfg, f)

    def test_copies_folder_and_rewrites_paths(self):
        self.assertTrue(P.migrate_data_dir(self.new, self.old))
        with open(os.path.join(self.new, "shortcuts", "Store.lnk"), "rb") as f: self.assertEqual(f.read(), b"LNK")
        with open(os.path.join(self.new, "pixadock_config.json"), encoding="utf-8") as f: cfg = json.load(f)
        self.assertEqual(cfg["custom"][0]["path"], os.path.join(self.new, "shortcuts", "Store.lnk"))
        self.assertEqual(cfg["custom"][1]["icon_path"], os.path.join(self.new, "shortcuts", "icons", "a.ico"))
        self.assertEqual(cfg["custom"][1]["path"], "C:\\Apps\\a.exe")                       # ilgisiz yol aynen kalır
        self.assertTrue(cfg["other"].endswith(os.path.join("TaskbarDockExtra", "x")))         # yalnızca klasör sınırında değişir
        self.assertEqual(cfg["scale"], 120)
        self.assertTrue(os.path.isdir(self.old))                                              # eski klasör yedek olarak kalır

    def test_does_not_overwrite_existing_new_folder(self):
        os.makedirs(self.new)
        with open(os.path.join(self.new, "pixadock_config.json"), "w") as f: f.write('{"scale": 90}')
        self.assertFalse(P.migrate_data_dir(self.new, self.old))
        with open(os.path.join(self.new, "pixadock_config.json")) as f: self.assertEqual(json.load(f), {"scale": 90})

    def test_missing_old_folder_is_noop(self):
        self.assertFalse(P.migrate_data_dir(self.new, os.path.join(self.d, "yok")))
        self.assertFalse(os.path.exists(self.new))

    def test_config_rename_for_source_runs(self):
        P.migrate_config_name(self.old)
        with open(os.path.join(self.old, "pixadock_config.json"), encoding="utf-8") as f: self.assertEqual(json.load(f)["scale"], 120)
        with open(os.path.join(self.old, "pixadock_config.json"), "w") as f: f.write('{"scale": 1}')
        P.migrate_config_name(self.old)                                                       # var olan yenisinin üzerine yazmaz
        with open(os.path.join(self.old, "pixadock_config.json")) as f: self.assertEqual(json.load(f), {"scale": 1})


if __name__ == "__main__":
    unittest.main()
