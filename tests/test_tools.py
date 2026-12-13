"""Sistem göstergesi, tam ekran algılama, zamanlayıcı, hesap makinesi ve ekran görüntüsü yardımcıları (Qt'siz)."""
import os, tempfile, unittest

from pixadock import calc, fullscreen, screenshot, sysmon, timers


class Clock:
    def __init__(self, t=1000.0): self.t = t
    def __call__(self): return self.t
    def add(self, s): self.t += s


class SysMon(unittest.TestCase):
    def test_cpu_percent(self):
        self.assertAlmostEqual(sysmon.cpu_percent((100, 300, 100), (150, 400, 200)), 75.0)   # 50 boşta / 200 toplam
        self.assertIsNone(sysmon.cpu_percent(None, (1, 2, 3)))
        self.assertIsNone(sysmon.cpu_percent((1, 2, 3), (1, 2, 3)))
        self.assertEqual(sysmon.cpu_percent((0, 0, 0), (500, 400, 100)), 0.0)                 # sınırlandırılır

    def test_counter_wrap_and_rate(self):
        self.assertEqual(sysmon.counter_delta(2 ** 32 - 10, 5), 15)
        self.assertEqual(sysmon.rate(1000, 3048, 2.0), 1024.0)
        self.assertEqual(sysmon.rate(1, 2, 0), 0.0)
        self.assertEqual(sysmon.sum_octets([(6, 10, 20), (24, 999, 999), (71, 5, 5)]), (15, 25))

    def test_formatting(self):
        self.assertEqual(sysmon.fmt_rate(0, "tr"), "0 KB/s")
        self.assertEqual(sysmon.fmt_rate(820 * 1024, "en"), "820 KB/s")
        self.assertEqual(sysmon.fmt_rate(1.45 * 1024 * 1024, "tr"), "1,4 MB/s")
        self.assertEqual(sysmon.fmt_rate(1.45 * 1024 * 1024, "en"), "1.4 MB/s")
        self.assertEqual(sysmon.fmt_gb(8 * 1024 ** 3, "tr"), "8,0 GB")
        self.assertEqual(sysmon.level_color(85), "#ff5d62"); self.assertEqual(sysmon.level_color(10), "#34d399")

    def test_sampler_with_fake_readers(self):
        clock = Clock(); cpu = iter([(0, 0, 0), (50, 150, 50)]); net = iter([(1000, 500), (1000 + 2048, 500 + 1024)])
        s = sysmon.SysSampler(cpu=lambda: next(cpu), mem=lambda: (40, 4 * 1024 ** 3, 16 * 1024 ** 3), net=lambda: next(net), clock=clock)
        first = s.sample()
        self.assertIsNone(first["cpu"]); self.assertEqual(first["mem"], 40); self.assertEqual(first["down"], 0.0)
        clock.add(2.0); second = s.sample()
        self.assertAlmostEqual(second["cpu"], 75.0); self.assertEqual(second["down"], 1024.0); self.assertEqual(second["up"], 512.0)
        self.assertEqual(list(s.hist["cpu"]), [75.0]); self.assertEqual(len(s.hist["mem"]), 2); self.assertTrue(s.available())

    def test_sampler_off_windows_is_harmless(self):
        s = sysmon.SysSampler(cpu=lambda: None, mem=lambda: None, net=lambda: None)
        self.assertEqual(s.sample()["cpu"], None); self.assertFalse(s.available())


class FullScreen(unittest.TestCase):
    MON = (0, 0, 1920, 1080)

    def test_covers(self):
        self.assertTrue(fullscreen.covers((0, 0, 1920, 1080), self.MON))
        self.assertTrue(fullscreen.covers((-8, -8, 1928, 1088), self.MON))           # kenarlıklar taşabilir
        self.assertFalse(fullscreen.covers((0, 0, 1920, 1040), self.MON))            # görev çubuğu alanı açık
        self.assertFalse(fullscreen.covers(None, self.MON))

    def test_decide(self):
        d = fullscreen.decide
        self.assertTrue(d(0, "UnityWndClass", False, (0, 0, 1920, 1080), self.MON))
        self.assertFalse(d(0, "Progman", False, (0, 0, 1920, 1080), self.MON))         # masaüstü
        self.assertFalse(d(0, "WorkerW", False, (0, 0, 1920, 1080), self.MON))
        self.assertFalse(d(3, "Game", True, (0, 0, 1920, 1080), self.MON))             # kendi penceremiz
        self.assertTrue(d(3, "Game", False, (0, 0, 800, 600), self.MON))               # Direct3D tam ekran
        self.assertTrue(d(4, "PPTFrameClass", False, (0, 0, 800, 600), self.MON))      # sunum modu
        self.assertFalse(d(0, "Chrome_WidgetWin_1", False, (-8, -8, 1928, 1088), self.MON, framed_maximized=True))
        self.assertTrue(d(0, "Chrome_WidgetWin_1", False, (0, 0, 1920, 1080), self.MON, framed_maximized=False))

    def test_off_windows(self):
        if os.name != "nt": self.assertIsNone(fullscreen.fullscreen_monitor()); self.assertIsNone(fullscreen.monitor_of(1))


class Timers(unittest.TestCase):
    def test_formatting(self):
        self.assertEqual(timers.fmt_clock(0), "0:00"); self.assertEqual(timers.fmt_clock(245), "4:05")
        self.assertEqual(timers.fmt_clock(59.2), "1:00"); self.assertEqual(timers.fmt_clock(3723), "1:02:03")
        self.assertEqual(timers.fmt_clock(-3), "0:00")
        self.assertEqual(timers.fmt_stopwatch(7.43), "0:07.4"); self.assertEqual(timers.fmt_stopwatch(3723.9), "1:02:03")
        self.assertEqual(timers.short_badge(25 * 60), "25"); self.assertEqual(timers.short_badge(61), "2"); self.assertEqual(timers.short_badge(45), "45s")

    def test_parse_minutes(self):
        p = timers.parse_minutes
        self.assertEqual(p("25"), 1500); self.assertEqual(p("1:30"), 90); self.assertEqual(p("1,5"), 90); self.assertEqual(p(" 2.5 "), 150)
        for bad in ("", "abc", "0", "-3", "1:75", "1:2:3", str(24 * 60 + 1)): self.assertIsNone(p(bad), bad)

    def test_countdown_run_pause_finish(self):
        c = Clock(); t = timers.TimerModel(clock=c); t.set_duration(60)
        self.assertFalse(t.active()); t.start(); c.add(20)
        self.assertEqual(t.display(), "0:40"); self.assertAlmostEqual(t.progress(), 1 / 3)
        t.pause(); c.add(100); self.assertEqual(t.display(), "0:40"); self.assertTrue(t.active())
        t.start(); c.add(39); self.assertIsNone(t.tick()); c.add(1.5)
        self.assertEqual(t.tick(), "done"); self.assertTrue(t.finished); self.assertFalse(t.running)
        self.assertIsNone(t.tick())                                                 # bir kez bildirilir
        t.dismiss(); self.assertFalse(t.active()); self.assertEqual(t.display(), "1:00")

    def test_start_after_finish_restarts(self):
        c = Clock(); t = timers.TimerModel(clock=c); t.set_duration(10); t.start(); c.add(11); t.tick()
        t.start(); self.assertTrue(t.running); self.assertEqual(t.display(), "0:10")

    def test_pomodoro_cycle(self):
        c = Clock(); t = timers.TimerModel(clock=c, pomodoro={"work": 2, "short": 1, "long": 3, "rounds": 2})
        t.set_mode("pomodoro"); self.assertEqual((t.phase, t.round, t.duration), ("work", 1, 120))
        t.start(); c.add(121); self.assertEqual(t.tick(), "phase"); self.assertEqual((t.phase, t.running), ("short", True))
        c.add(61); t.tick(); self.assertEqual((t.phase, t.round), ("work", 2))
        c.add(121); t.tick(); self.assertEqual(t.phase, "long")                    # son turdan sonra uzun mola
        c.add(181); t.tick(); self.assertEqual((t.phase, t.round), ("work", 1))
        t.skip_phase(); self.assertEqual(t.phase, "short"); self.assertTrue(t.running)
        t.reset_pomodoro(); self.assertEqual((t.phase, t.round, t.running), ("work", 1, False))

    def test_stopwatch(self):
        c = Clock(); t = timers.TimerModel(clock=c); t.set_mode("stopwatch"); t.start(); c.add(65.25)
        self.assertEqual(t.display(), "1:05.2"); self.assertIsNone(t.progress()); self.assertIsNone(t.tick())
        t.toggle(); self.assertFalse(t.running); t.reset(); self.assertEqual(t.display(), "0:00.0")

    def test_mode_switch_resets_and_pomodoro_settings_are_clamped(self):
        c = Clock(); t = timers.TimerModel(clock=c); t.set_duration(30); t.start(); c.add(5)
        t.set_mode("stopwatch"); self.assertFalse(t.active())
        self.assertEqual(timers.normalize_pomodoro({"work": 0, "short": "x", "rounds": 99}),
                         {"work": 1, "short": 5, "long": 15, "rounds": 12})


class Calculator(unittest.TestCase):
    def test_basic_and_locale(self):
        self.assertEqual(calc.calculate("2+3×4", "tr"), ("14", None))
        self.assertEqual(calc.calculate("7÷2", "tr"), ("3,5", None))
        self.assertEqual(calc.calculate("7/2", "en"), ("3.5", None))
        self.assertEqual(calc.calculate("1,5*2", "tr"), ("3", None))
        self.assertEqual(calc.calculate("(2+3)^2", "en"), ("25", None))
        self.assertEqual(calc.calculate("200*15%", "en"), ("30", None))
        self.assertEqual(calc.calculate("−4+1", "en"), ("-3", None))
        self.assertEqual(calc.calculate("0.1+0.2", "en"), ("0.3", None))
        self.assertEqual(calc.calculate("√16+sqrt(9)", "en"), ("7", None))
        self.assertEqual(calc.calculate("sin(30)", "en"), ("0.5", None))

    def test_errors(self):
        for expr, code in (("", "empty"), ("1/0", "div_zero"), ("2^5000", "too_big"), ("sqrt(-1)", "domain"),
                           ("__import__('os')", "syntax"), ("1+", "syntax"), ("abs(1, 2)", "syntax"), ("[1]", "syntax")):
            self.assertEqual(calc.calculate(expr, "en"), (None, code), expr)

    def test_large_and_small_numbers(self):
        self.assertEqual(calc.calculate("10^20", "en")[0], "1.000000e+20")
        self.assertEqual(calc.calculate("1/3", "tr")[0], "0,3333333333")
        self.assertEqual(calc.calculate("1/10^12", "en")[0], "1e-12")


class Screenshot(unittest.TestCase):
    def test_names(self):
        self.assertTrue(screenshot.shot_filename(0).startswith("PixaDock-")); self.assertTrue(screenshot.shot_filename().endswith(".png"))
        with tempfile.TemporaryDirectory() as d:
            p1 = screenshot.unique_path(d, "a.png"); open(p1, "w").close()
            self.assertEqual(os.path.basename(screenshot.unique_path(d, "a.png")), "a-2.png")
        self.assertTrue(screenshot.shots_dir().endswith("Screenshots"))


if __name__ == "__main__":
    unittest.main()
