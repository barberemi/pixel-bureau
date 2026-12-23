"""Fabrique l'appli Android du Bureau de poche (android/, une coquille autour de poche/), avec les seuls outils du SDK.

  python3 tools/apk.py               # dist/bureau-de-poche.apk, signé
  python3 tools/apk.py installer     # puis l'installe sur le téléphone branché (débogage USB)
  python3 tools/apk.py publier       # puis le publie sur GitHub Releases (tag appli-<code>), d'où le téléphone se met à jour

La version vient de poche/apk.json : l'appli compare la sienne à celle-là et propose « Mettre à jour ». Monter « code » dès que
android/ change ; un changement de poche/ seul n'a pas besoin d'un nouvel APK.
La clé de signature est créée la première fois dans ~/.config/pixel-bureau/, jamais dans le dépôt : à sauvegarder, Android
refuse une mise à jour signée par une autre. L'icône montre le boss de l'installation : publier la rend visible de tous.
Outils : ANDROID_HOME (sinon ~/Library/Android/sdk) et JAVA_HOME (sinon le Java d'Android Studio).
"""
import json, os, re, secrets, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path
from urllib.parse import urlsplit
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import apk_icone  # noqa: E402

APP = "https://barberemi.github.io/pixel-bureau/poche/"  # sans réglage poche.app
KEYS = Path.home() / ".config" / "pixel-bureau"
OUT = ROOT / "dist" / "bureau-de-poche.apk"


def version():
    v = json.loads((ROOT / "poche" / "apk.json").read_text())
    if not (isinstance(v["code"], int) and v["code"] > 0 and re.fullmatch(r"[0-9.]+", v["nom"])):
        raise SystemExit("poche/apk.json : code entier et nom en chiffres attendus")
    return v


def strings(app, url, code):
    """Les réglages de l'APK (res/values/reglages.xml) : l'adresse de l'appli et le début de celle des versions."""
    u, end = urlsplit(app), f"{code}/bureau-de-poche.apk"
    if u.scheme != "https" or not u.path.endswith("/"):
        raise SystemExit("poche.app : une adresse https finie par « / » attendue")
    if not (url.startswith("https://github.com/") and url.endswith("/appli-" + end)):
        raise SystemExit(f"poche/apk.json : url attendue …/releases/download/appli-{end}")
    vals = {"app": app, "hote": u.netloc, "chemin": u.path, "versions": url[:-len(end)]}
    return "<resources>" + "".join(f'<string name="{k}" translatable="false">{escape(v)}</string>' for k, v in vals.items()) + "</resources>"


def newest(folder):
    """La version stable la plus récente d'un dossier du SDK (build-tools/36.1.0, platforms/android-36)."""
    found = [(tuple(map(int, m.group(1).split("."))), d) for d in folder.glob("*") if (m := re.fullmatch(r"(?:android-)?([\d.]+)", d.name))]
    if not found:
        raise SystemExit(f"SDK Android incomplet : rien dans {folder}")
    return max(found)[1]


def tools():
    sdk = Path(os.environ.get("ANDROID_HOME") or Path.home() / "Library/Android/sdk")
    java = Path(os.environ.get("JAVA_HOME") or "/Applications/Android Studio.app/Contents/jbr/Contents/Home")
    if not (java / "bin/javac").exists():
        raise SystemExit("Java introuvable : installe Android Studio, ou règle JAVA_HOME")
    return sdk, newest(sdk / "build-tools"), newest(sdk / "platforms") / "android.jar", java


def key(java):
    """La clé de signature et son mot de passe, créés une seule fois, lisibles de toi seul."""
    ks, pw = KEYS / "appli-android.p12", KEYS / "appli-android.pass"
    if ks.exists() != pw.exists():
        raise SystemExit(f"clé de signature incomplète dans {KEYS} : remets la sauvegarde (une autre clé obligerait à désinstaller l'appli)")
    if not ks.exists():
        KEYS.mkdir(parents=True, exist_ok=True)
        with os.fdopen(os.open(pw, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
            f.write(secrets.token_urlsafe(24))
        run([java / "bin/keytool", "-genkeypair", "-keystore", ks, "-storetype", "PKCS12", "-storepass:file", pw, "-alias", "bureau",
             "-keyalg", "RSA", "-keysize", "3072", "-validity", "18250", "-dname", "CN=Bureau de poche"])
        ks.chmod(0o600)
        print(f"Clé de signature créée : {ks}\n  et son mot de passe à côté. Sauvegarde les deux fichiers hors de ce Mac.")
    return ks, pw


def run(cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if r.returncode:
        raise SystemExit(f"{Path(str(cmd[0])).name} a échoué :\n{(r.stderr or r.stdout)[-3000:]}")
    return r.stdout


def config():
    f = ROOT / "bureau.config.json"
    return json.loads(f.read_text()) if f.exists() else {}


def build():
    v, cfg = version(), config()
    sdk, bt, jar, java = tools()
    env = {**os.environ, "JAVA_HOME": str(java), "PATH": f"{java / 'bin'}{os.pathsep}{os.environ.get('PATH', '')}"}
    sheet = None
    if cfg:
        import templates
        sheet = templates.boss_sheet(cfg)
    if not sheet:
        print("Pas de planche de boss dans cette installation : icône sans personnage.")
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        shutil.copytree(ROOT / "android" / "res", t / "res")
        (t / "res/values/reglages.xml").write_text(strings((cfg.get("poche") or {}).get("app") or APP, v["url"], v["code"]))
        (t / "res/drawable-xxxhdpi").mkdir()
        for name, png in apk_icone.layers(sheet).items():
            (t / f"res/drawable-xxxhdpi/{name}.png").write_bytes(png)
        run([bt / "aapt2", "compile", "--dir", t / "res", "-o", t / "res.zip"])
        run([bt / "aapt2", "link", "-I", jar, "--manifest", ROOT / "android/AndroidManifest.xml", "--java", t / "gen", "-o", t / "nu.apk",
             "--version-code", v["code"], "--version-name", v["nom"], t / "res.zip"])
        src = [*(ROOT / "android/src").rglob("*.java"), *(t / "gen").rglob("*.java")]
        run([java / "bin/javac", "-source", "11", "-target", "11", "-Xlint:-options", "-encoding", "UTF-8", "-classpath", jar, "-d", t / "classes", *src])
        run([bt / "d8", "--release", "--lib", jar, "--min-api", "26", "--output", t, *(t / "classes").rglob("*.class")], env=env)
        with zipfile.ZipFile(t / "nu.apk", "a", zipfile.ZIP_DEFLATED) as z:
            z.write(t / "classes.dex", "classes.dex")
        run([bt / "zipalign", "-f", "4", t / "nu.apk", t / "aligne.apk"])
        ks, pw = key(java)
        OUT.parent.mkdir(exist_ok=True)
        run([bt / "apksigner", "sign", "--ks", ks, "--ks-pass", f"file:{pw}", "--ks-key-alias", "bureau", "--out", OUT, t / "aligne.apk"], env=env)
    print(f"{OUT} : version {v['nom']} ({v['code']}), {OUT.stat().st_size // 1024} Ko")
    return sdk, v


def main(what):
    if what not in ("fabriquer", "installer", "publier"):
        raise SystemExit(__doc__)
    sdk, v = build()
    if what == "installer":
        print(run([sdk / "platform-tools/adb", "install", "-r", OUT]).strip())
    if what == "publier":  # jamais « latest » : c'est la place des versions du Bureau
        repo = "/".join(v["url"].split("/")[3:5])
        print(run(["gh", "release", "create", f"appli-{v['code']}", OUT, "--repo", repo, "--latest=false",
                   "--title", f"Appli Android {v['nom']}", "--notes", v["quoi"]]).strip())


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "fabriquer")
