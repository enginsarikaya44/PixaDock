"""Shell (kabuk) mantığı testleri. PyQt6 yerine tests/qtstub'daki sahte sınıflarla çalışır; test_shell.py bunları alt süreçte çalıştırır."""
import json, os, shutil, tempfile, types, unittest
from functools import partial

from pixadock import app as appmod, backup, blur, shell as sh, theme, themefx

REAL_EXPORT, REAL_IMPORT = backup.export_settings, backup.import_settings      # testler yama uygularken bunlar değişmez


class Sig:
    def __init__(self): self.connected, self.disconnected = [], []
    def connect(self, f): self.connected.append(f)
    def disconnect(self, f): self.disconnected.append(f)


class Screen:
    def __init__(self, name): self._n = name
    def name(self): return self._n
    def __repr__(self): return f"Screen({self._n})"


class FakeApp:
    screen_list, primary = [], None
    inst = types.SimpleNamespace(setStyleSheet=lambda q: None)
    @classmethod
    def screens(cls): return list(cls.screen_list)
    @classmethod
    def primaryScreen(cls): return cls.primary
    @classmethod
    def instance(cls): return cls.inst


class FakeBar:
    instances = []
    def __init__(self, shell, screen, primary, fixed):
        self.shell, self._screen, self.is_primary, self.fixed_screen = shell, screen, primary, fixed
        self.log = []; self.nowplaying = types.SimpleNamespace(on_data=lambda d: None); FakeBar.instances.append(self)
    def set_weather(self, t, c): self.log.append(("weather", t, c))
    def apply_visibility(self): self.log.append("vis")
    def poll_gamepad(self): self.log.append("pad")
    def place(self): self.log.append("place")
    def show(self): self.log.append("show")
    def appbar_remove(self): self.log.append("appbar_remove")
    def close(self): self.log.append("close")
    def deleteLater(self): self.log.append("deleteLater")
    def apply_scale(self): self.log.append("scale")
    def rebuild(self, skip=None): self.log.append("rebuild")


class Btn(str):
    def __or__(self, o): return self
class FakeMsg:
    answer = Btn("Yes")
    StandardButton = types.SimpleNamespace(Yes=Btn("Yes"), No=Btn("No"))
    Icon = types.SimpleNamespace(Information="i", Warning="w")
    @classmethod
    def question(cls, *a, **k): return cls.answer
class FakeFileDialog:
    save_path = open_path = ""
    @staticmethod
    def getSaveFileName(*a, **k): return FakeFileDialog.save_path, ""
    @staticmethod
    def getOpenFileName(*a, **k): return FakeFileDialog.open_path, ""
class ImmediateTimer:
    @staticmethod
    def singleShot(ms, fn): fn()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.tmp, True)
        FakeBar.instances = []; FakeApp.screen_list = [Screen("D1")]; FakeApp.primary = FakeApp.screen_list[0]
        for name, val in (("Taskbar", FakeBar), ("QApplication", FakeApp), ("QTimer", ImmediateTimer), ("QMessageBox", FakeMsg), ("QFileDialog", FakeFileDialog)):
            p = mock_patch(sh, name, val); self.addCleanup(p)
        self.saves, self.messages, self.calls = [], [], []
        s = object.__new__(sh.Shell)
        s.cfg = {}; s._busy = 0; s.bars = []; s._last_weather = ("21°", 3)
        s.weather_ready = Sig(); s.media = types.SimpleNamespace(updated=Sig())
        s.save_cfg = lambda: self.saves.append(json.dumps(s.cfg, sort_keys=True))
        s._message = lambda icon, title, text: self.messages.append((title, text))
        for w in ("start", "weather_popup", "calendar_popup", "folder_popup", "settings_panel", "quick_panel", "appearance"):
            setattr(s, w, types.SimpleNamespace(name=w, refresh_pins=lambda: self.calls.append("pins"), refresh=lambda: self.calls.append("refresh"),
                                                _fix_cal_arrows=lambda: self.calls.append("arrows"), apply_cal_theme=lambda: self.calls.append("calfmt"), isVisible=lambda: False, resize=lambda *a: None,
                                                loc_label=types.SimpleNamespace(setText=lambda t: self.calls.append(("label", t)))))
        self.shell = s
        self.addCleanup(theme.set_scale, 100); self.addCleanup(theme.set_theme, None)


def mock_patch(module, name, value):
    old = getattr(module, name); setattr(module, name, value)
    return lambda: setattr(module, name, old)


class BarSyncTests(Base):
    pool = {}

    def screens(self, *names, primary=0):
        FakeApp.screen_list = [self.pool.setdefault(n, Screen(n)) for n in names]; FakeApp.primary = FakeApp.screen_list[primary]

    def test_single_mode_creates_one_primary_bar_and_is_idempotent(self):
        s = self.shell; s.sync_bars(); s.sync_bars()
        self.assertEqual((len(s.bars), len(FakeBar.instances)), (1, 1))
        b = s.bars[0]; self.assertEqual((b.is_primary, b.fixed_screen, b._screen), (True, False, FakeApp.primary))
        self.assertIn("show", b.log); self.assertEqual(b.log.count("place") >= 2, True)

    def test_new_bar_is_wired_to_shared_signals_and_gets_cached_weather(self):
        s = self.shell; s.sync_bars(); b = s.bars[0]
        self.assertIn(b.set_weather, s.weather_ready.connected); self.assertTrue(s.media.updated.connected)
        self.assertIn(("weather", "21°", 3), b.log); self.assertIn("vis", b.log); self.assertIn("pad", b.log)

    def test_multi_monitor_creates_one_bar_per_screen_and_reuses_existing(self):
        s = self.shell; self.screens("D1", "D2", "D3"); s.sync_bars(); first = s.bars[0]
        s.cfg["multi_monitor"] = True; s.sync_bars()
        self.assertEqual([b._screen.name() for b in s.bars], ["D1", "D2", "D3"]); self.assertIs(s.bars[0], first)       # mevcut çubuk yeniden kullanıldı
        self.assertEqual(len(FakeBar.instances), 3); self.assertTrue(all(b.fixed_screen for b in s.bars))
        self.assertEqual([b.is_primary for b in s.bars], [True, False, False])

    def test_back_to_single_closes_extras_and_disconnects_them(self):
        s = self.shell; self.screens("D1", "D2"); s.cfg["multi_monitor"] = True; s.sync_bars(); extra = s.bars[1]
        s.cfg["multi_monitor"] = False; s.sync_bars()
        self.assertEqual(len(s.bars), 1); self.assertFalse(s.bars[0].fixed_screen)
        self.assertTrue(all(x in extra.log for x in ("appbar_remove", "close", "deleteLater")))
        self.assertIn(extra.set_weather, s.weather_ready.disconnected)

    def test_multi_needs_more_than_one_screen(self):
        s = self.shell; s.cfg["multi_monitor"] = True; s.sync_bars()
        self.assertEqual((len(s.bars), s.bars[0].fixed_screen), (1, False))

    def test_screen_removed_and_primary_changed(self):
        s = self.shell; self.screens("D1", "D2", "D3"); s.cfg["multi_monitor"] = True; s.sync_bars(); d2 = s.bars[1]
        before = list(FakeBar.instances); self.screens("D1", "D3"); s.sync_bars()
        self.assertEqual([b._screen.name() for b in s.bars], ["D1", "D3"]); self.assertIn("close", d2.log)
        self.assertEqual(FakeBar.instances, before)                                                  # kalan çubuklar yeniden oluşturulmadı
        self.screens("D1", "D3", primary=1); s.sync_bars()
        self.assertEqual([b.is_primary for b in s.bars], [False, True])

    def test_close_while_iterating_does_not_skip_bars(self):
        s = self.shell; self.screens("A", "B", "C", "D"); s.cfg["multi_monitor"] = True; s.sync_bars()
        self.screens("A", "D"); s.sync_bars()
        self.assertEqual([b._screen.name() for b in s.bars], ["A", "D"])
        self.assertEqual(sum(1 for b in FakeBar.instances if "close" in b.log), 2)             # B ve C kapandı

    def test_set_multi_monitor_saves_and_syncs(self):
        s = self.shell; self.screens("D1", "D2"); s.set_multi_monitor(True)
        self.assertEqual((s.cfg["multi_monitor"], len(s.bars), len(self.saves)), (True, 2, 1))


class AppearanceTests(Base):
    def setUp(self):
        super().setUp(); self.shell.sync_bars()
        self.retheme = []; self.addCleanup(mock_patch(sh, "retheme_tree", lambda w: self.retheme.append(getattr(w, "name", "bar"))))

    def test_theme_values_are_normalized_saved_and_applied_everywhere(self):
        s = self.shell; s.set_theme_values(mode="light", opacity=5, blur="mica", accent="bozuk")
        t = s.cfg["theme"]; self.assertEqual((t["mode"], t["opacity"], t["blur"], t["accent"]), ("light", 35, "mica", "#2f86e0"))   # geçersiz değer güvenli varsayılana döner
        self.assertEqual(theme.pal()["mode"], "light"); self.assertEqual(len(self.saves), 1)
        self.assertEqual(set(self.retheme) >= {"bar", "start", "weather_popup", "calendar_popup", "folder_popup", "settings_panel", "quick_panel", "appearance"}, True)
        self.assertIn("pins", self.calls); self.assertIn("arrows", self.calls)

    def test_partial_updates_keep_other_theme_values(self):
        s = self.shell; s.set_theme_values(mode="light", accent="#e5484d"); s.set_theme_values(opacity=60)
        self.assertEqual((s.cfg["theme"]["mode"], s.cfg["theme"]["accent"], s.cfg["theme"]["opacity"]), ("light", "#e5484d", 60))

    def test_scale_is_clamped_applied_to_bars_and_global(self):
        s = self.shell; s.set_scale_value(500)
        self.assertEqual((s.cfg["scale"], theme.scale_pct(), theme.px(10)), (200, 200, 20)); self.assertIn("scale", s.bars[0].log)
        s.set_scale_value("abc"); self.assertEqual(s.cfg["scale"], 100)

    def test_reset_removes_theme_and_scale(self):
        s = self.shell; s.set_theme_values(mode="light"); s.set_scale_value(150); s.reset_appearance()
        self.assertNotIn("theme", s.cfg); self.assertNotIn("scale", s.cfg); self.assertEqual((theme.scale_pct(), theme.pal()["mode"]), (100, "dark"))

    def test_auto_theme_follows_system_only_when_needed(self):
        s = self.shell; applied = []; s.apply_theme = lambda: applied.append(1)
        s.cfg["theme"] = {"mode": "dark"}; s._check_auto_theme(); self.assertEqual(applied, [])             # sabit mod: sistemi izleme
        s.cfg["theme"] = {"mode": "auto"}
        self.addCleanup(mock_patch(sh, "make_palette", lambda t: {"mode": "dark", "accent": theme.pal()["accent"]})); s._check_auto_theme(); self.assertEqual(applied, [])   # değişmedi
        sh.make_palette = lambda t: {"mode": "light", "accent": theme.pal()["accent"]}; s._check_auto_theme(); self.assertEqual(applied, [1])                              # değişti


class LanguageAndReserveTests(Base):
    def test_language_saved_and_restart_offered_in_new_language(self):
        s = self.shell; asked = []; restarted = []
        s.restart_hook = lambda: restarted.append(1)
        FakeMsg.question = classmethod(lambda cls, parent, title, body, *a: (asked.append((title, body)), FakeMsg.StandardButton.Yes)[1])
        self.addCleanup(lambda: setattr(FakeMsg, "question", classmethod(lambda cls, *a, **k: cls.answer)))
        s.set_language("en")
        self.assertEqual((s.cfg["language"], restarted), ("en", [1])); self.assertIn("Restart now?", asked[-1][1])
        s.set_language("en"); self.assertEqual(len(asked), 1)                               # aynı dil: soru yok
        FakeMsg.question = classmethod(lambda cls, parent, title, body, *a: (asked.append((title, body)), FakeMsg.StandardButton.No)[1])
        s.set_language("tr"); self.assertEqual((s.cfg["language"], restarted), ("tr", [1])); self.assertIn("yeniden başlatılsın", asked[-1][1])
        s.set_language("zz"); self.assertEqual(s.cfg["language"], "tr")                     # bilinmeyen kod -> Türkçe

    def test_restart_without_hook_is_harmless(self):
        self.shell.restart()

    def test_reserve_is_off_by_default_and_applies_to_all_bars(self):
        s = self.shell; FakeApp.screen_list = [Screen("A"), Screen("B")]; FakeApp.primary = FakeApp.screen_list[0]; s.cfg["multi_monitor"] = True; s.sync_bars()
        for b in s.bars: b.pcfg = {}; b._ab_key = "eski"
        self.assertFalse(s.reserve_enabled())
        s.set_reserve_all(True)
        self.assertTrue(all(b.pcfg["reserve"] is True and b._ab_key is None for b in s.bars)); self.assertTrue(s.reserve_enabled()); self.assertTrue(self.saves)
        s.set_reserve_all(False); self.assertFalse(s.reserve_enabled())


class EffectsAndRestartTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(theme.set_theme, None)

    def test_panel_alpha_never_drops_below_readable_floor(self):
        theme.set_theme({"mode": "light", "opacity": 35, "blur": "acrylic"})
        self.assertGreaterEqual(themefx.panel_alpha(popup=True), 215)                          # açık tema + efekt: yazı okunur kalır
        self.assertGreaterEqual(themefx.panel_alpha(popup=False), 170)
        theme.set_theme({"mode": "dark", "opacity": 35, "blur": "mica"})
        self.assertGreaterEqual(themefx.panel_alpha(popup=True), 180)
        theme.set_theme({"mode": "dark", "opacity": 100, "blur": "none"})
        self.assertEqual(themefx.panel_alpha(popup=False), 255)                                 # efekt yokken seçilen opaklık aynen
        theme.set_theme({"mode": "dark", "opacity": 100, "blur": "acrylic"})
        self.assertEqual(themefx.panel_alpha(popup=False), 204)

    def test_mask_is_kept_after_effect_is_turned_off(self):
        w = types.SimpleNamespace()
        theme.set_theme({"blur": "none"}); self.assertFalse(themefx._wants_mask(w))
        theme.set_theme({"blur": "acrylic"}); self.assertTrue(themefx._wants_mask(w))
        w._fx_used = True; theme.set_theme({"blur": "none"}); self.assertTrue(themefx._wants_mask(w))   # köşe izi kalmasın

    def test_blur_is_inert_off_windows(self):
        self.assertEqual(blur.apply(123, "acrylic"), "none"); blur.clear(123); blur.reset_frame(123)
        self.assertEqual((blur.effective_mode("mica", 22621), blur.effective_mode("mica", 19045), blur.effective_mode("acrylic", 17000)), ("mica", "acrylic", "none"))

    def test_short_date_follows_language(self):
        import datetime
        from pixadock import bar as barmod
        d = datetime.date(2026, 12, 11)
        self.assertEqual((barmod.short_date(d, "tr"), barmod.short_date(d, "en"), barmod.short_date(datetime.date(2026, 2, 3), "tr")), ("11 Ara", "Dec 11", "3 Şub"))

    def test_restart_command_variants(self):
        tmp = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, tmp, True)
        exe = os.path.join(tmp, "python.exe"); script = os.path.join(tmp, "pixadock.py")
        self.assertEqual(appmod.restart_command(True, "C:/PixaDock/PixaDock.exe", ["C:/PixaDock/PixaDock.exe", "--x"]), ["C:/PixaDock/PixaDock.exe", "--x"])
        self.assertEqual(appmod.restart_command(False, exe, [script]), [exe, script])
        with open(os.path.join(tmp, "pythonw.exe"), "w") as f: f.write("")                     # konsolsuz yorumlayıcı varsa o kullanılır
        self.assertEqual(appmod.restart_command(False, exe, [script, "-v"]), [os.path.join(tmp, "pythonw.exe"), script, "-v"])
        self.assertEqual(appmod.restart_command(False, exe, [os.path.join(tmp, "pixadock", "__main__.py")])[1:], ["-m", "pixadock"])


class SharedStateTests(Base):
    def test_busy_nests_and_survives_exceptions(self):
        s = self.shell
        with s.busy():
            with s.busy(): self.assertEqual(s._busy, 2)
            self.assertEqual(s._busy, 1)
        with self.assertRaises(ValueError):
            with s.busy(): raise ValueError
        self.assertEqual(s._busy, 0)

    def test_item_visibility_routes_to_the_right_refresh(self):
        s = self.shell; s.sync_bars(); b = s.bars[0]; b.log.clear()
        s.set_item_visible("w:clock", False); self.assertEqual((s.cfg["hidden"], "vis" in b.log, "rebuild" in b.log), (["w:clock"], True, False))
        b.log.clear(); s.set_item_visible("bt", False); self.assertEqual(("rebuild" in b.log, "vis" in b.log), (True, False))
        s.set_item_visible("w:clock", False); self.assertEqual(s.cfg["hidden"], ["w:clock", "bt"])           # tekrar eklenmez
        s.set_item_visible("w:clock", True); self.assertEqual(s.cfg["hidden"], ["bt"])

    def test_rebuild_skips_the_requesting_bar(self):
        s = self.shell; FakeApp.screen_list = [Screen("A"), Screen("B")]; FakeApp.primary = FakeApp.screen_list[0]; s.cfg["multi_monitor"] = True; s.sync_bars()
        for b in s.bars: b.log.clear()
        s.rebuild(skip=s.bars[0]); self.assertEqual([("rebuild" in b.log) for b in s.bars], [False, True])

    def test_weather_location_default_custom_and_update(self):
        s = self.shell; self.assertEqual(s.weather_loc()[0], "Malatya")
        s.fetch_weather = lambda: self.calls.append("fetch"); s.set_weather_location("Ankara", 39.9, 32.8)
        self.assertEqual(s.weather_loc(), ("Ankara", 39.9, 32.8)); self.assertIn("fetch", self.calls); self.assertIn(("label", "📍 Ankara"), self.calls)
        s.cfg["weather_loc"] = {"lat": 1}; self.assertEqual(s.weather_loc()[0], "Malatya")                   # eksik veri -> varsayılan

    def test_pad_data_updates_every_bar(self):
        s = self.shell; FakeApp.screen_list = [Screen("A"), Screen("B")]; FakeApp.primary = FakeApp.screen_list[0]; s.cfg["multi_monitor"] = True; s.sync_bars()
        for b in s.bars: b.log.clear()
        s._on_pad_data({"gp": [{"pct": 50}], "bt": [{"name": "x", "pct": 1}]})
        self.assertEqual((s._pad_ext, s._bt_batt), ([{"pct": 50}], [{"name": "x", "pct": 1}])); self.assertTrue(all("pad" in b.log for b in s.bars))

    def test_screen_geo_uses_given_rect_else_primary(self):
        s = self.shell
        class G:  # geometry taşıyan ekran
            def geometry(self): return "primary-geo"
        FakeApp.primary = G(); FakeApp.screenAt = classmethod(lambda cls, pt: None)
        self.assertEqual(s.screen_geo(), "primary-geo"); self.assertEqual(s.screen_geo(types.SimpleNamespace(center=lambda: 1)), "primary-geo")
        other = types.SimpleNamespace(geometry=lambda: "other-geo"); FakeApp.screenAt = classmethod(lambda cls, pt: other)
        self.assertEqual(s.screen_geo(types.SimpleNamespace(center=lambda: 1)), "other-geo")


class BackupFlowTests(Base):
    def setUp(self):
        super().setUp(); s = self.shell
        self.store = os.path.join(self.tmp, "store"); self.data = os.path.join(self.tmp, "data"); self.usage = os.path.join(self.tmp, "usage.json")
        s.apply_all = lambda: self.calls.append("apply_all"); s._migrate_shortcuts = lambda: self.calls.append("migrate")
        self.addCleanup(mock_patch(sh.backup, "import_settings", lambda path, cfg: REAL_IMPORT(path, cfg, usage_file=self.usage, store_dir=self.store, data_dir=self.data, tokens=[])))
        self.addCleanup(mock_patch(sh.backup, "export_settings", lambda cfg, dest: REAL_EXPORT(cfg, dest, usage_file=self.usage, store_dir=self.store, tokens=[])))
        FakeMsg.answer = FakeMsg.StandardButton.Yes
        os.makedirs(self.store)

    def bundle(self, cfg):
        p = os.path.join(self.tmp, "b.zip"); REAL_EXPORT(cfg, p, usage_file=self.usage, store_dir=self.store, tokens=[]); return p

    def test_export_appends_extension_and_reports(self):
        s = self.shell; s.cfg.update({"scale": 130, "hidden": ["w:clock"]}); FakeFileDialog.save_path = os.path.join(self.tmp, "yedek")
        s.export_settings_dialog()
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "yedek.zip"))); self.assertIn("Dışa aktarıldı", self.messages[-1][0]); self.assertIn("2 ayar grubu", self.messages[-1][1])

    def test_export_cancel_does_nothing(self):
        FakeFileDialog.save_path = ""; self.shell.export_settings_dialog(); self.assertEqual(self.messages, [])

    def test_import_replaces_settings_in_place_and_applies(self):
        s = self.shell; b = self.bundle({"scale": 160, "theme": {"mode": "light"}, "hidden": ["bt"], "custom": [{"id": "custom:1", "name": "Yok", "path": os.path.join(self.tmp, "nope.exe"), "kind": "file"}]})
        s.cfg.update({"scale": 90, "x": 7, "dock": "top"}); ident = id(s.cfg); FakeFileDialog.open_path = b
        s.import_settings_dialog()
        self.assertEqual(id(s.cfg), ident)                                                           # aynı sözlük: pencerelerdeki cfg referansları geçerli kalır
        self.assertEqual((s.cfg["scale"], s.cfg["theme"]["mode"], s.cfg["hidden"], s.cfg["x"]), (160, "light", ["bt"], 7)); self.assertNotIn("dock", s.cfg)
        self.assertEqual(self.calls[-1], "apply_all"); self.assertIn("migrate", self.calls); self.assertTrue(self.saves)
        title, text = self.messages[-1]; self.assertIn("İçe aktarıldı", title); self.assertIn("Yok", text); self.assertIn("bulunamayan", text)    # eksik hedef uyarısı
        self.assertTrue(os.listdir(os.path.join(self.data, "backups")))                              # eski ayarların yedeği

    def test_import_declined_or_cancelled_changes_nothing(self):
        s = self.shell; b = self.bundle({"scale": 160}); s.cfg.update({"scale": 90}); FakeFileDialog.open_path = ""
        s.import_settings_dialog(); self.assertEqual((s.cfg, self.messages, self.calls), ({"scale": 90}, [], []))
        FakeFileDialog.open_path = b; FakeMsg.answer = FakeMsg.StandardButton.No
        s.import_settings_dialog(); self.assertEqual((s.cfg, self.messages, self.calls), ({"scale": 90}, [], []))

    def test_import_of_bad_file_shows_error_and_keeps_settings(self):
        s = self.shell; s.cfg.update({"scale": 90}); bad = os.path.join(self.tmp, "bad.zip")
        with open(bad, "wb") as f: f.write(b"junk")
        FakeFileDialog.open_path = bad; s.import_settings_dialog()
        self.assertEqual((s.cfg, self.calls), ({"scale": 90}, [])); self.assertIn("İçe aktarılamadı", self.messages[-1][0]); self.assertIn("ayar paketi", self.messages[-1][1])


class GameModeAndOptionTests(Base):
    """Tam ekranda gizleme, oyun modu (yoklamaları duraklatma) ve davranış seçenekleri."""

    def setUp(self):
        super().setUp()
        s = self.shell; self.log = []; s._game_paused = False
        s.media = types.SimpleNamespace(updated=Sig(), stop=lambda: self.log.append("media.stop"), start=lambda: self.log.append("media.start"))
        s.pads_poller = types.SimpleNamespace(stop=lambda: self.log.append("pads.stop"), start=lambda: self.log.append("pads.start"))
        self.bars = []
        for name, mon in (("A", 1), ("B", 2)):
            b = types.SimpleNamespace(name=name, mon=mon, hidden=None)
            b.winId = (lambda m=mon: m); b.set_fullscreen_hidden = (lambda on, b=b: setattr(b, "hidden", on))
            self.bars.append(b)
        s.bars = self.bars
        self.fs = {"mon": None}
        for name, val in (("fullscreen_monitor", lambda: self.fs["mon"]), ("monitor_of", lambda h: h)):
            p = mock_patch(sh.fullscreen, name, val); self.addCleanup(p)
        self.anims = []; p = mock_patch(sh, "set_animations", lambda on: self.anims.append(on)); self.addCleanup(p)

    def test_option_defaults(self):
        s = self.shell
        for k in ("anim", "fs_hide", "game_mode", "timer_sound"): self.assertTrue(s.option(k), k)
        s.cfg["fs_hide"] = False; self.assertFalse(s.option("fs_hide")); self.assertFalse(s.option("unknown"))

    def test_fullscreen_hides_only_that_screen_and_pauses_polling(self):
        s = self.shell; self.fs["mon"] = 2; s._check_fullscreen()
        self.assertEqual([b.hidden for b in self.bars], [False, True]); self.assertTrue(s._game_paused)
        self.assertEqual(self.log, ["media.stop", "pads.stop"])
        s._check_fullscreen(); self.assertEqual(len(self.log), 2)                     # durum değişmeden tekrar durdurmaz
        self.fs["mon"] = None; s._check_fullscreen()
        self.assertEqual([b.hidden for b in self.bars], [False, False]); self.assertFalse(s._game_paused)
        self.assertEqual(self.log[2:], ["media.start", "pads.start"])

    def test_options_turn_features_off(self):
        s = self.shell; self.fs["mon"] = 1
        s.set_option("fs_hide", False)
        self.assertEqual([b.hidden for b in self.bars], [False, False]); self.assertTrue(s._game_paused)
        s.set_option("game_mode", False); self.assertFalse(s._game_paused)
        self.assertEqual((s.cfg["fs_hide"], s.cfg["game_mode"]), (False, False)); self.assertTrue(self.saves)
        s.set_option("anim", False); self.assertEqual(self.anims, [False])


if __name__ == "__main__":
    unittest.main()
