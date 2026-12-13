"""Çeviri tutarlılığı: koddaki her tr() anahtarının İngilizce karşılığı var, yer tutucular ve kenar boşlukları eşleşiyor."""
import ast, glob, json, os, re, shutil, tempfile, unittest

from pixadock import i18n
from pixadock.i18n_en import EN

PKG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pixadock")
PH = re.compile(r"(?<!\{)\{(\d+)[^{}]*\}(?!\})")


def code_keys():
    keys = {}
    for f in sorted(glob.glob(os.path.join(PKG, "*.py"))):
        for n in ast.walk(ast.parse(open(f, encoding="utf-8").read())):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "tr" and n.args:
                a = n.args[0]
                assert isinstance(a, ast.Constant) and isinstance(a.value, str), f"{os.path.basename(f)}:{n.lineno} tr() sabit metin almalı"
                keys.setdefault(a.value, os.path.basename(f))
    return keys


class Coverage(unittest.TestCase):
    def test_every_key_is_translated(self):
        missing = {k: f for k, f in code_keys().items() if k not in EN}
        self.assertEqual(missing, {}, "çevirisi eksik anahtarlar")

    def test_no_unused_translations(self):
        self.assertEqual(sorted(set(EN) - set(code_keys())), [])

    def test_placeholders_and_edges_match(self):
        for k, v in EN.items():
            base = k.split("||", 1)[0]
            self.assertEqual(sorted(PH.findall(base)), sorted(PH.findall(v)), k)
            for edge in (" ", "\n", ", ", "\n\n"):
                self.assertEqual(base.startswith(edge), v.startswith(edge), f"baştaki boşluk farklı: {k!r}")
                self.assertEqual(base.endswith(edge), v.endswith(edge), f"sondaki boşluk farklı: {k!r}")
            self.assertTrue(v.strip(), k)
            base.format(*range(10)); v.format(*range(10))                                    # .format() ile kırılmaz

    def test_ambiguous_words_are_disambiguated(self):
        self.assertEqual((EN["Kapat"], EN["Kapat||güç"]), ("Close", "Shut down"))
        self.assertEqual({EN["Açık||tema"], EN["Açık||durum"], EN["Açık||hava"]}, {"Light", "On", "Clear"})

    def test_no_turkish_letters_in_english(self):
        bad = {k: v for k, v in EN.items() if re.search(r"[çğıöşüÇĞİÖŞÜ]", v)}
        self.assertEqual(bad, {})


class Behaviour(unittest.TestCase):
    def setUp(self):
        self.addCleanup(i18n.set_language, i18n.DEFAULT_LANGUAGE)

    def test_default_is_turkish_and_context_is_hidden(self):
        i18n.set_language("tr")
        self.assertEqual((i18n.tr("Çıkış"), i18n.tr("Kapat||güç"), i18n.tr("Açık||tema")), ("Çıkış", "Kapat", "Açık"))

    def test_english(self):
        i18n.set_language("en")
        self.assertEqual((i18n.tr("Çıkış"), i18n.tr("Kapat||güç"), i18n.tr("{0} öğe").format(3)), ("Exit", "Shut down", "3 items"))
        self.assertEqual(i18n.tr("Sözlükte olmayan metin"), "Sözlükte olmayan metin")             # eksik çeviri bozmaz
        self.assertEqual(i18n.tr("Yok||bilinmeyen"), "Yok")

    def test_percent_follows_language(self):
        i18n.set_language("tr"); self.assertEqual(i18n.pct(45), "%45")
        i18n.set_language("en"); self.assertEqual(i18n.pct(45), "45%")

    def test_invalid_codes_fall_back(self):
        self.assertEqual(i18n.set_language("de"), "tr"); self.assertEqual(i18n.set_language(None), "tr"); self.assertEqual(i18n.lang(), "tr")

    def test_language_is_read_from_config_file(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True); p = os.path.join(d, "c.json"); old = i18n.CONFIG_FILE
        self.addCleanup(setattr, i18n, "CONFIG_FILE", old); i18n.CONFIG_FILE = p
        for content, want in (('{"language": "en"}', "en"), ('{"language": "xx"}', "tr"), ("bozuk", "tr"), ("[1]", "tr")):
            with open(p, "w", encoding="utf-8") as f: f.write(content)
            self.assertEqual(i18n._load(), want, content)
        os.remove(p); self.assertEqual(i18n._load(), "tr")


if __name__ == "__main__":
    unittest.main()
