"""Appli Android du Bureau de poche (tools/apk.py, tools/apk_icone.py) : ce qui se vérifie sans SDK Android."""
import json, os, re, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import apk, apk_icone, poche_icone  # noqa: E402

RED = (200, 30, 30, 255)


def sheet():
    rows = [[(0, 0, 0, 0)] * 64 for _ in range(192)]
    for y in range(136, 188):
        rows[y][20:44] = [RED] * 24
    return poche_icone.encode(rows)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class Icon(unittest.TestCase):
    def test_background_fills_the_whole_canvas(self):
        """Ni blanc ni transparence autour : Android découpe le rond dans un fond plein."""
        w, h, rows = poche_icone.decode(apk_icone.layers(sheet())["icone_fond"])
        self.assertEqual((w, h), (432, 432))
        self.assertTrue(all(p[3] == 255 for r in rows for p in r))

    def test_boss_centered_and_dropped_without_a_sheet(self):
        _, _, rows = poche_icone.decode(apk_icone.layers(sheet())["icone_boss"])
        xs = [x for r in rows for x, p in enumerate(r) if p == RED]
        self.assertLessEqual(abs((min(xs) + max(xs)) / 2 - 216), apk_icone.SCALE)
        for bad in (None, b"pas un png"):
            _, _, rows = poche_icone.decode(apk_icone.layers(bad)["icone_boss"])
            self.assertFalse(any(p[3] for r in rows for p in r))


class Apk(unittest.TestCase):
    def test_settings_come_from_the_config_and_the_version(self):
        v = apk.version()
        xml = apk.strings("https://exemple.test/bureau/poche/", v["url"], v["code"])
        self.assertIn(">https://exemple.test/bureau/poche/<", xml)
        self.assertIn(">exemple.test<", xml)
        self.assertRegex(xml, r'name="versions"[^>]*>https://github\.com/[^<]+/releases/download/appli-<')

    def test_refuses_http_and_a_url_of_another_version(self):
        v = apk.version()
        for app, url in (("http://exemple.test/poche/", v["url"]), (apk.APP, v["url"].replace("appli-", "appli-9")), (apk.APP, "https://ailleurs.test/a.apk")):
            with self.assertRaises(SystemExit):
                apk.strings(app, url, v["code"])

    def test_newest_reads_versions_as_numbers(self):
        import pathlib, tempfile
        with tempfile.TemporaryDirectory() as t:
            for n in ("android-9", "android-36", "android-36.1", "android-Beta"):
                os.mkdir(os.path.join(t, n))
            self.assertEqual(apk.newest(pathlib.Path(t)).name, "android-36.1")

    def test_page_and_app_agree_on_the_bridge(self):
        js, src = read("poche", "app.js"), read("android", "src", "io", "github", "barberemi", "bureau", "Pont.java")
        for m in set(re.findall(r"NATIVE\.(\w+)\(", js)):
            self.assertRegex(src, r"@JavascriptInterface public \w+ " + m + r"\(")
        for cb in set(re.findall(r'"(bureau\w+)"', src)):
            self.assertIn("window." + cb + "=", js)

    def test_only_the_launcher_activity_is_open_to_other_apps(self):
        manifest = read("android", "AndroidManifest.xml")
        self.assertEqual(manifest.count('android:exported="true"'), 1)
        self.assertIn('usesCleartextTraffic="false"', manifest)

    def test_no_signing_key_in_the_repo(self):
        self.assertNotIn(ROOT, str(apk.KEYS))
        self.assertEqual([f for _, _, fs in os.walk(os.path.join(ROOT, "android")) for f in fs if f.endswith((".p12", ".jks", ".keystore"))], [])


if __name__ == "__main__":
    unittest.main()
