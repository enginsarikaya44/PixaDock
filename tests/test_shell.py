"""Kabuk testlerini PyQt6 yerine sahte sınıflarla, ayrı bir süreçte çalıştırır (gerçek PyQt6 kurulu olsa bile gölgelenir)."""
import os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class ShellInIsolation(unittest.TestCase):
    def test_shell_cases_with_stub_qt(self):
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([os.path.join(ROOT, "tests", "qtstub"), ROOT]))
        r = subprocess.run([sys.executable, "-W", "error::ResourceWarning", "-m", "unittest", "tests.shell_cases"], cwd=ROOT, env=env,
                           capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        self.assertEqual(r.returncode, 0, "\n" + r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
