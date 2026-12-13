import os, shutil, tempfile, unittest
from unittest import mock

from pixadock import lnk, shortcuts as S, winapi

from .helpers import build_lnk


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d, True)
        self.store = os.path.join(self.d, "store")                      # uygulamanın kendi klasörü (DATA_DIR/shortcuts yerine)
        self.desktop = os.path.join(self.d, "Desktop"); os.makedirs(self.desktop)
        self.app_dir = os.path.join(self.d, "Program Files", "MyApp"); os.makedirs(self.app_dir)
        self.exe = os.path.join(self.app_dir, "myapp.exe")
        with open(self.exe, "wb") as f: f.write(b"MZ")

    def make_lnk(self, name="MyApp.lnk", **kw):
        p = os.path.join(self.desktop, name)
        with open(p, "wb") as f: f.write(build_lnk(**kw))
        return p


class ParserExtras(Base):
    def test_args_and_cwd(self):
        p = self.make_lnk(base=self.exe, args="--profile Work --flag", work=self.app_dir)
        r = lnk.parse_lnk(p)
        self.assertEqual((r["target"], r["args"], r["cwd"]), (self.exe, "--profile Work --flag", self.app_dir))

    def test_env_block_target_when_no_linkinfo(self):
        p = self.make_lnk(base=None, env_target=self.exe)
        self.assertEqual(lnk.parse_lnk(p)["target"], self.exe)

    def test_no_args_gives_empty_strings(self):
        r = lnk.parse_lnk(self.make_lnk(base=self.exe))
        self.assertEqual((r["args"], r["cwd"]), ("", ""))


class ResolveTests(Base):
    def test_record_points_to_exe_not_to_shortcut(self):
        p = self.make_lnk(base=self.exe, args="--x", work=self.app_dir)
        res = S.resolve_shortcut(p, self.store)
        self.assertEqual((res["path"], res["kind"], res["args"], res["cwd"], res["copied"]), (self.exe, "file", "--x", self.app_dir, False))
        os.remove(p)                                                       # masaüstünden kısayolu sil
        self.assertTrue(os.path.exists(res["path"]))                       # kayıt hâlâ çalışır durumda
        self.assertFalse(os.path.exists(self.store))                       # gereksiz kopya oluşturulmadı

    def test_directory_target(self):
        res = S.resolve_shortcut(self.make_lnk("Klasör.lnk", base=self.app_dir), self.store)
        self.assertEqual((res["path"], res["kind"]), (self.app_dir, "dir"))

    def test_custom_icon_exe_is_referenced_in_place(self):
        dll = os.path.join(self.app_dir, "icons.dll")
        with open(dll, "wb") as f: f.write(b"x")
        res = S.resolve_shortcut(self.make_lnk(base=self.exe, icon=dll, icon_index=4), self.store)
        self.assertEqual((res["icon_path"], res["icon_index"]), (dll, 4))

    def test_standalone_ico_is_copied_so_it_survives_desktop_cleanup(self):
        ico = os.path.join(self.desktop, "kendi.ico")
        with open(ico, "wb") as f: f.write(b"ICO-DATA")
        p = self.make_lnk(base=self.exe, icon=ico)
        res = S.resolve_shortcut(p, self.store)
        self.assertNotEqual(res["icon_path"], ico); self.assertTrue(res["icon_path"].startswith(self.store))
        os.remove(p); os.remove(ico)                                       # masaüstü temizlendi
        with open(res["icon_path"], "rb") as f: self.assertEqual(f.read(), b"ICO-DATA")

    def test_missing_icon_file_is_ignored(self):
        res = S.resolve_shortcut(self.make_lnk(base=self.exe, icon=os.path.join(self.d, "yok.ico")), self.store)
        self.assertNotIn("icon_path", res)

    def test_unresolvable_target_copies_the_shortcut(self):
        p = self.make_lnk("Store App.lnk", base=None)                      # Mağaza uygulaması: hedef yolu yok
        res = S.resolve_shortcut(p, self.store)
        self.assertTrue(res["copied"] and res["path"].startswith(self.store))
        with open(p, "rb") as f: original = f.read()
        os.remove(p)                                                       # masaüstünden silindi
        with open(res["path"], "rb") as f: self.assertEqual(f.read(), original)   # kopya duruyor

    def test_missing_target_file_also_falls_back_to_copy(self):
        p = self.make_lnk(base=os.path.join(self.app_dir, "silinmis.exe"))
        self.assertTrue(S.resolve_shortcut(p, self.store)["copied"])

    def test_copy_is_idempotent_and_does_not_overwrite_different_content(self):
        p = self.make_lnk("A.lnk", base=None)
        first = S.resolve_shortcut(p, self.store)["path"]
        self.assertEqual(S.resolve_shortcut(p, self.store)["path"], first)             # aynı dosya -> aynı kopya
        other = os.path.join(self.d, "baska"); os.makedirs(other)
        q = os.path.join(other, "A.lnk")
        with open(q, "wb") as f: f.write(build_lnk(base=None, args="farkli"))
        second = S.resolve_shortcut(q, self.store)["path"]
        self.assertNotEqual(second, first); self.assertTrue(os.path.exists(first) and os.path.exists(second))

    def test_non_shortcuts_return_none(self):
        self.assertIsNone(S.resolve_shortcut(self.exe, self.store))
        self.assertIsNone(S.resolve_shortcut(os.path.join(self.desktop, "yok.lnk"), self.store))
        self.assertIsNone(S.resolve_shortcut("", self.store))

    def test_item_fields(self):
        self.assertEqual(S.item_fields({"args": "", "cwd": "", "icon_path": ""}), {})
        self.assertEqual(S.item_fields({"args": "-a", "cwd": "C:\\x", "icon_path": "i.dll", "icon_index": 0}),
                         {"args": "-a", "cwd": "C:\\x", "icon_path": "i.dll", "icon_index": 0})


class TransientTests(Base):
    def test_classification(self):
        desk = self.make_lnk()
        self.assertTrue(S.is_transient_shortcut(desk, self.store))
        sm = os.path.join(self.d, "ProgramData", "Microsoft", "Windows", "Start Menu", "Programs"); os.makedirs(sm)
        inst = os.path.join(sm, "Yükleyici.lnk")
        with open(inst, "wb") as f: f.write(build_lnk(base=self.exe))
        self.assertFalse(S.is_transient_shortcut(inst, self.store))                    # yükleyicinin yönettiği Başlat kısayolu
        copy = S.resolve_shortcut(self.make_lnk("B.lnk", base=None), self.store)["path"]
        self.assertFalse(S.is_transient_shortcut(copy, self.store))                    # uygulamanın kendi kopyası
        self.assertFalse(S.is_transient_shortcut(self.exe, self.store))                # .lnk değil
        self.assertFalse(S.is_transient_shortcut(os.path.join(self.d, "yok.lnk"), self.store))


class EntryAndMigrationTests(Base):
    def test_start_entry_from_shortcut(self):
        e = S.entry_for_path(self.make_lnk("Harika Uygulama.lnk", base=self.exe, args="-q", work=self.app_dir), self.store)
        self.assertEqual((e["name"], e["launch"], e["icon"], e["args"], e["cwd"]), ("Harika Uygulama", self.exe, self.exe, "-q", self.app_dir))

    def test_start_entry_for_folder_file_and_custom_icon(self):
        self.assertEqual(S.entry_for_path(self.app_dir, self.store)["kind"], "folder")
        self.assertEqual(S.entry_for_path(self.exe, self.store), {"name": "myapp", "launch": self.exe, "icon": self.exe})
        dll = os.path.join(self.app_dir, "i.dll")
        with open(dll, "wb") as f: f.write(b"x")
        e = S.entry_for_path(self.make_lnk(base=self.exe, icon=dll, icon_index=2), self.store)
        self.assertEqual((e["icon_loc"], e["icon_index"]), (dll, 2))

    def test_migrate_dock_item(self):
        p = self.make_lnk(base=self.exe, args="--a", work=self.app_dir)
        item = {"id": "custom:1", "name": "MyApp", "path": p, "kind": "file"}      # eski sürüm: kayıt .lnk yoluna bağlıydı
        self.assertTrue(S.migrate_item(item, self.store))
        self.assertEqual((item["path"], item["args"], item["name"]), (self.exe, "--a", "MyApp"))
        os.remove(p)
        self.assertFalse(S.migrate_item(item, self.store))                         # ikinci kez dokunulmaz
        self.assertTrue(os.path.exists(item["path"]))

    def test_migrate_leaves_installer_and_plain_items_alone(self):
        item = {"id": "custom:2", "name": "x", "path": self.exe, "kind": "file"}
        self.assertFalse(S.migrate_item(item, self.store)); self.assertEqual(item["path"], self.exe)
        self.assertFalse(S.migrate_item({"path": os.path.join(self.d, "yok.lnk")}, self.store))

    def test_migrate_start_pin_keeps_name_and_aumid(self):
        p = self.make_lnk(base=self.exe, args="-z")
        pin = {"name": "Adım", "launch": p, "icon": p, "aumid": "X!App"}
        self.assertTrue(S.migrate_pin(pin, self.store))
        self.assertEqual((pin["name"], pin["launch"], pin["icon"], pin["args"], pin["aumid"]), ("Adım", self.exe, self.exe, "-z", "X!App"))
        folder_lnk = self.make_lnk("F.lnk", base=self.app_dir)
        pin2 = {"name": "Klasör", "launch": folder_lnk, "icon": folder_lnk}
        S.migrate_pin(pin2, self.store); self.assertEqual((pin2["kind"], "icon" in pin2), ("folder", False))


class LaunchTests(unittest.TestCase):
    def test_exe_gets_its_own_folder_as_cwd(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True)
        exe = os.path.join(d, "a.exe")
        with open(exe, "wb") as f: f.write(b"MZ")
        with mock.patch.object(os, "startfile", create=True) as sf:
            winapi.launch_target(exe)
            sf.assert_called_once_with(exe, "open", "", d)
            sf.reset_mock(); winapi.launch_target(exe, "--x", "C:\\elle")
            sf.assert_called_once_with(exe, "open", "--x", "C:\\elle")

    def test_plain_document_uses_simple_open(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True)
        doc = os.path.join(d, "not.txt")
        with open(doc, "w") as f: f.write("x")
        with mock.patch.object(os, "startfile", create=True) as sf:
            winapi.launch_target(doc); sf.assert_called_once_with(doc)

    def test_old_python_falls_back_to_popen(self):
        with mock.patch.object(os, "startfile", create=True, side_effect=TypeError), mock.patch.object(winapi.subprocess, "Popen") as po:
            winapi.launch_target("C:\\x\\y.exe", "-a", "C:\\x")
            self.assertTrue(po.called); self.assertIn("-a", po.call_args[0][0])

    def test_failure_falls_back_to_open_path(self):
        with mock.patch.object(os, "startfile", create=True, side_effect=OSError), mock.patch.object(winapi, "open_path") as op:
            winapi.launch_target("C:\\yok\\a.exe", "-a"); op.assert_called_once_with("C:\\yok\\a.exe")


if __name__ == "__main__":
    unittest.main()
