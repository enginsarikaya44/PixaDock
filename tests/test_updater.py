import hashlib, http.server, json, os, shutil, tempfile, threading, unittest

from pixadock import updater as U

PAYLOAD = b"MZ" + os.urandom(300_000)
SHA = hashlib.sha256(PAYLOAD).hexdigest()


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _send(self, code, body, ctype="application/json", extra=None):
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        base = f"http://127.0.0.1:{self.server.server_port}"
        if self.path == "/latest.json":
            self._send(200, json.dumps({"version": "v2.0.0", "url": base + "/files/TaskbarDock-Setup.exe", "notes": "Yenilikler",
                                        "page": base + "/notes", "sha256": SHA, "size": len(PAYLOAD)}).encode())
        elif self.path == "/badsha.json":
            self._send(200, json.dumps({"version": "2.0.0", "url": base + "/files/TaskbarDock-Setup.exe", "sha256": "0" * 64}).encode())
        elif self.path == "/nosha.json":
            self._send(200, json.dumps({"version": "2.0.0", "url": base + "/files/TaskbarDock-Setup.exe"}).encode())
        elif self.path == "/evilhost.json":
            self._send(200, json.dumps({"version": "2.0.0", "url": "http://evil.example.com/Setup.exe"}).encode())
        elif self.path == "/redirect.json":
            self._send(200, json.dumps({"version": "2.0.0", "url": base + "/redir"}).encode())
        elif self.path == "/redir":
            self._send(302, b"", "text/plain", {"Location": "https://evil.example.com/x.exe"})
        elif self.path == "/gh.json":
            self._send(200, json.dumps({"tag_name": "v3.1.0", "body": "notlar", "html_url": base + "/rel", "draft": False, "prerelease": False,
                "assets": [{"name": "source.zip", "browser_download_url": base + "/x.zip", "size": 1},
                           {"name": "TaskbarDock-Setup.exe", "browser_download_url": base + "/files/TaskbarDock-Setup.exe",
                            "size": len(PAYLOAD), "digest": "sha256:" + SHA.upper()}]}).encode())
        elif self.path == "/pre.json":
            self._send(200, json.dumps({"tag_name": "v9.0.0", "prerelease": True}).encode())
        elif self.path == "/files/TaskbarDock-Setup.exe":
            self._send(200, PAYLOAD, "application/octet-stream")
        elif self.path == "/notjson":
            self._send(200, b"<html>hello</html>", "text/html")
        else:
            self._send(404, b"yok", "text/plain")


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.srv.server_port}"
        U.ALLOW_LOCAL_HTTP = True

    @classmethod
    def tearDownClass(cls):
        U.ALLOW_LOCAL_HTTP = False; cls.srv.shutdown(); cls.srv.server_close()

    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.tmp, True)


class VersionTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(U.parse_version("v1.2.3"), (1, 2, 3))
        self.assertEqual(U.parse_version("1.10-beta+7"), (1, 10))
        self.assertEqual(U.parse_version("abc"), (0,))

    def test_is_newer(self):
        self.assertTrue(U.is_newer("1.10.0", "1.9.9"))      # sayısal karşılaştırma (metin değil)
        self.assertTrue(U.is_newer("2", "1.9"))
        self.assertFalse(U.is_newer("1.0.0", "1.0"))
        self.assertFalse(U.is_newer("1.0", "1.0.1"))
        self.assertFalse(U.is_newer("v1.2.0", "1.2.0"))

    def test_source_url(self):
        self.assertEqual(U.source_url("ali/taskbar-dock"), "https://api.github.com/repos/ali/taskbar-dock/releases/latest")
        self.assertEqual(U.source_url("https://x.example/latest.json"), "https://x.example/latest.json")
        self.assertIsNone(U.source_url("  ")); self.assertIsNone(U.source_url(None))

    def test_policy(self):
        self.assertFalse(U.should_auto_check({}, default_source=""))                      # kaynak yok
        self.assertTrue(U.should_auto_check({"update_source": "a/b"}, now=1_000_000))
        self.assertFalse(U.should_auto_check({"update_source": "a/b", "update_last_check": 999_000}, now=1_000_000))   # 24 sa dolmadı
        self.assertTrue(U.should_auto_check({"update_source": "a/b", "update_last_check": 1_000_000 - 25 * 3600}, now=1_000_000))
        self.assertFalse(U.should_auto_check({"update_source": "a/b", "update_auto": False}, now=1_000_000))
        self.assertTrue(U.should_auto_check({}, default_source="a/b", now=1_000_000))
        info = U.UpdateInfo(version="9.9.9")
        self.assertTrue(U.should_offer(info, {}, local="1.0.0"))
        self.assertFalse(U.should_offer(info, {"update_skip": "9.9.9"}, local="1.0.0"))
        self.assertTrue(U.should_offer(info, {"update_skip": "9.9.9"}, local="1.0.0", manual=True))   # elle denetimde atlanan da gösterilir
        self.assertFalse(U.should_offer(U.UpdateInfo(version="1.0.0"), {}, local="1.0.0"))

    def test_installer_command(self):
        self.assertEqual(U.installer_command("C:/x/Setup.exe")[0], "C:/x/Setup.exe")
        self.assertIn("/SILENT", U.installer_command("a.exe"))


class CheckTests(Base):
    def test_custom_manifest(self):
        i = U.check_latest(self.base + "/latest.json")
        self.assertEqual((i.version, i.sha256, i.source_host), ("2.0.0", SHA, "127.0.0.1"))
        self.assertTrue(i.url.endswith("TaskbarDock-Setup.exe") and i.name == "TaskbarDock-Setup.exe")

    def test_github_format(self):
        i = U.check_latest(self.base + "/gh.json")
        self.assertEqual(i.version, "3.1.0"); self.assertEqual(i.sha256, SHA)            # digest büyük harf olsa da küçültülür
        self.assertEqual(i.name, "TaskbarDock-Setup.exe")                                # source.zip değil .exe seçilir

    def test_errors_are_friendly(self):
        for path, frag in (("/yok.json", "404"), ("/notjson", "JSON"), ("/pre.json", "kararlı")):
            with self.assertRaises(U.UpdateError) as c: U.check_latest(self.base + path)
            self.assertIn(frag, str(c.exception))
        with self.assertRaises(U.UpdateError): U.check_latest("")
        U.ALLOW_LOCAL_HTTP = False
        try:
            with self.assertRaises(U.UpdateError) as c: U.check_latest(self.base + "/latest.json")
            self.assertIn("https", str(c.exception))                                     # düz http reddedilir
        finally:
            U.ALLOW_LOCAL_HTTP = True
        with self.assertRaises(U.UpdateError) as c: U.check_latest("http://127.0.0.1:1/latest.json")   # kapalı port
        self.assertTrue(str(c.exception))

    def test_unrecognized_manifest(self):
        with self.assertRaises(U.UpdateError): U.parse_release({"foo": 1})
        with self.assertRaises(U.UpdateError): U.parse_release([1, 2])


class DownloadTests(Base):
    def test_success_with_progress_and_sha(self):
        info = U.check_latest(self.base + "/latest.json"); seen = []
        path, verified = U.download(info, progress=lambda d, t: seen.append((d, t)), dest_dir=self.tmp)
        self.assertTrue(verified)
        with open(path, "rb") as f: self.assertEqual(f.read(), PAYLOAD)
        self.assertEqual(seen[-1][0], len(PAYLOAD)); self.assertEqual(seen[-1][1], len(PAYLOAD))
        self.assertFalse(os.path.exists(path + ".part"))

    def test_sha_mismatch_deletes_file(self):
        info = U.check_latest(self.base + "/badsha.json")
        with self.assertRaises(U.UpdateError) as c: U.download(info, dest_dir=self.tmp)
        self.assertIn("SHA-256", str(c.exception))
        leftovers = [f for _, _, fs in os.walk(self.tmp) for f in fs]
        self.assertEqual(leftovers, [])

    def test_without_sha_is_unverified(self):
        info = U.check_latest(self.base + "/nosha.json")
        path, verified = U.download(info, dest_dir=self.tmp)
        self.assertFalse(verified); self.assertTrue(os.path.getsize(path) == len(PAYLOAD))

    def test_cancel(self):
        info = U.check_latest(self.base + "/latest.json")
        with self.assertRaises(U.UpdateError) as c: U.download(info, cancel=lambda: True, dest_dir=self.tmp)
        self.assertIn("iptal", str(c.exception))
        self.assertEqual([f for _, _, fs in os.walk(self.tmp) for f in fs], [])

    def test_untrusted_host_and_redirect_blocked(self):
        with self.assertRaises(U.UpdateError) as c: U.download(U.check_latest(self.base + "/evilhost.json"), dest_dir=self.tmp)
        self.assertIn("güvenilir", str(c.exception))
        with self.assertRaises(U.UpdateError) as c: U.download(U.check_latest(self.base + "/redirect.json"), dest_dir=self.tmp)
        self.assertIn("yönlendirme", str(c.exception))

    def test_size_limit(self):
        old = U.MAX_DOWNLOAD; U.MAX_DOWNLOAD = 1000
        try:
            with self.assertRaises(U.UpdateError) as c: U.download(U.check_latest(self.base + "/latest.json"), dest_dir=self.tmp)
            self.assertIn("büyük", str(c.exception))
        finally:
            U.MAX_DOWNLOAD = old

    def test_no_installer_url(self):
        with self.assertRaises(U.UpdateError): U.download(U.UpdateInfo(version="2.0.0"), dest_dir=self.tmp)

    def test_filename_is_sanitized(self):
        info = U.check_latest(self.base + "/latest.json"); info.name = "../../evil name?.exe"
        path, _ = U.download(info, dest_dir=self.tmp)
        self.assertTrue(os.path.realpath(path).startswith(os.path.realpath(self.tmp)))   # klasör dışına çıkamaz
        self.assertNotIn("..", os.path.basename(path))


class HostTests(unittest.TestCase):
    def test_host_ok(self):
        for h in ("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com", "x.github.com"):
            self.assertTrue(U._host_ok(h, ""), h)
        for h in ("evil.com", "github.com.evil.com", "notgithub.com", "", None):
            self.assertFalse(U._host_ok(h, ""), h)
        self.assertTrue(U._host_ok("updates.example.com", "updates.example.com"))


if __name__ == "__main__":
    unittest.main()
