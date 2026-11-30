"""Courrier, #30 (python3 -m unittest tests/test_mail.py) : le cron « courrier » (workflows/mail_snapshot.py) lancé
comme dans Kronn, avec un faux osascript (appli Mail), un faux security (trousseau) et un faux serveur IMAP local."""
import json, os, shutil, socketserver, subprocess, sys, tempfile, threading, unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURE = json.loads(Path(os.path.join(ROOT, "tests", "fixtures", "bureau.config.json")).read_text())
LIMIT = 100 * 1024
FS, RS = "\x1f", "\x1e"
NOW = datetime.now()


def isot(hours_ago):
    return (NOW - timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%S")


def mac_line(mid, sender, subject, hours_ago, to="pam@dundermifflin.example,", robot="", flagged="false"):
    return FS.join(["MSG", "<" + mid + ">", sender, subject, isot(hours_ago), flagged, to, robot])


MAC_OUT = RS.join([FS.join(["UNREAD", "23"]),
                   mac_line("a1@x", "Jan Levinson <jan@dundermifflin.example>", "Budget du trimestre", 1),
                   mac_line("a2@x", "David Wallace <david@dundermifflin.example>", "Ma visite de jeudi", 3, to="tous@dundermifflin.example,"),
                   mac_line("a3@x", "Jira <jira@dm.atlassian.net>", "[DM-7089] Nouveau commentaire", 2),
                   mac_line("a4@x", "Staples <news@staples.example>", "Promo ramettes", 5, robot="1"),
                   mac_line("a5@x", "Inconnu <bob@vance.example>", "Réfrigération", 6, flagged="true"),
                   FS.join(["MINE", "pam@dundermifflin.example,"])])


class FakeImap(socketserver.StreamRequestHandler):
    """Juste ce que lit imaplib : accueil, CAPABILITY, LOGIN, SELECT (lecture seule), UID SEARCH, UID FETCH, LOGOUT."""
    MAILS = {}  # uid -> (en-têtes bruts, drapeaux)
    SEEN = []  # commandes reçues
    FLAGS_AFTER = False  # drapeaux après les en-têtes (les deux ordres existent selon le serveur)

    def send(self, s):
        self.wfile.write(s.encode() if isinstance(s, str) else s)

    def handle(self):
        self.send("* OK fake\r\n")
        while True:
            line = self.rfile.readline().decode().strip()
            if not line:
                return
            tag, cmd, *rest = line.split(" ", 2)
            arg = rest[0] if rest else ""
            FakeImap.SEEN.append(cmd.upper() + " " + arg)
            c = cmd.upper()
            if c == "CAPABILITY":
                self.send("* CAPABILITY IMAP4rev1\r\n" + tag + " OK done\r\n")
            elif c == "LOGIN":
                ok = arg.split(" ")[1].strip('"') == "mdp-application"
                self.send(tag + (" OK done\r\n" if ok else " NO mauvais mot de passe\r\n"))
            elif c in ("SELECT", "EXAMINE"):
                self.send("* 5 EXISTS\r\n" + tag + (" OK [READ-ONLY] done\r\n" if c == "EXAMINE" else " OK [READ-WRITE] done\r\n"))
            elif c == "UID" and arg.upper().startswith("SEARCH"):
                self.send("* SEARCH " + " ".join(sorted(FakeImap.MAILS)) + "\r\n" + tag + " OK done\r\n")
            elif c == "UID" and arg.upper().startswith("FETCH"):
                out = b""  # un ensemble d'uid (« 11,12,13 ») : une réponse par mail, les drapeaux avant ou après les en-têtes
                for n, uid in enumerate(arg.split(" ")[1].split(","), 1):
                    hdr, flags = FakeImap.MAILS[uid]
                    body = hdr.encode()
                    before, after = ("", f" FLAGS ({flags})") if FakeImap.FLAGS_AFTER else (f"FLAGS ({flags}) ", "")
                    out += f"* {n} FETCH (UID {uid} {before}BODY[HEADER.FIELDS (FROM)] {{{len(body)}}}\r\n".encode() + body + (after + ")\r\n").encode()
                self.send(out + (tag + " OK done\r\n").encode())
            elif c == "LOGOUT":
                self.send("* BYE\r\n" + tag + " OK done\r\n")
                return
            else:
                self.send(tag + " BAD\r\n")


def raw(frm, subject, hours_ago, to="pam.perso@gmail.example", extra=""):
    d = (NOW - timedelta(hours=hours_ago)).astimezone().strftime("%a, %d %b %Y %H:%M:%S %z")
    return f"From: {frm}\r\nTo: {to}\r\nSubject: {subject}\r\nDate: {d}\r\nMessage-ID: <{abs(hash(subject))}@x>\r\n{extra}\r\n"


class MailSnapshotTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        self.tool("osascript", f"import sys\nfrom pathlib import Path\nsys.stdin.read()\nsys.stdout.write(Path({os.path.join(self.tmp, 'mac.txt')!r}).read_text())")
        self.tool("security", "import sys\na = sys.argv[1:]\nprint('mdp-application') if a[a.index('-s') + 1] == 'pixel-bureau-perso' else sys.exit(44)")
        with open(os.path.join(self.tmp, "mac.txt"), "w") as fh:
            fh.write(MAC_OUT)
        self.srv = None

    def tearDown(self):
        if self.srv:
            self.srv.shutdown()
            self.srv.server_close()
        shutil.rmtree(self.tmp)

    def tool(self, name, body):
        path = os.path.join(self.bin, name)
        with open(path, "w") as fh:
            fh.write(f"#!{sys.executable}\n{body}\n")
        os.chmod(path, 0o755)

    def imap_server(self, mails):
        FakeImap.MAILS, FakeImap.SEEN, FakeImap.FLAGS_AFTER = mails, [], False
        self.srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), FakeImap)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return self.srv.server_address[1]

    def fake_kronn(self, rules=None):
        """Page avec son dataset mail_rules (ou sans), et les lancements de workflow reçus."""
        calls = self.kronn_calls = []

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def reply(self, obj):
                body = json.dumps({"success": True, "data": obj}).encode()
                self.send_response(200); self.send_header("content-type", "application/json"); self.end_headers(); self.wfile.write(body)

            def do_GET(self):
                self.reply({"datasets": [{"name": "mail_rules", "current": json.dumps(rules)}] if rules else []})

            def do_POST(self):
                calls.append((self.path, json.loads(self.rfile.read(int(self.headers["content-length"])))))
                self.reply({"run_id": "r1"})
        self.ksrv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.ksrv.serve_forever, daemon=True).start()
        self.addCleanup(self.ksrv.server_close)  # après shutdown (nettoyages en ordre inverse)
        self.addCleanup(self.ksrv.shutdown)
        return f"http://127.0.0.1:{self.ksrv.server_address[1]}/api"

    def run_mail(self, mail, args=(), stdin="", api=None, actions=None):
        cfg = dict(FIXTURE, mail=mail, kronn=dict(FIXTURE["kronn"], api=api or "http://127.0.0.1:9/api"))  # jamais le vrai Kronn
        if actions is not None:
            cfg["actions"] = actions
        path = os.path.join(self.tmp, "bureau.config.json")
        with open(path, "w") as fh:
            json.dump(cfg, fh)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "mail_snapshot.py"), *args], input=stdin, capture_output=True, text=True,
                           env={"BUREAU_CONFIG": path, "HOME": self.tmp, "PATH": self.bin}, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertLess(len(r.stdout.encode()), LIMIT)
        return json.loads(r.stdout), r.stderr

    def test_mac_mail_rules_robots_and_unknown(self):
        out, _ = self.run_mail({"accounts": [{"id": "pro", "label": "Pro", "provider": "mac-mail", "account": "Dunder"}],
                                "ignore": ["atlassian.net"], "keep": ["@dundermifflin.example"]})
        self.assertTrue(out["sorted"])
        a = out["accounts"][0]
        self.assertTrue(a["ok"])
        self.assertEqual(a["unread"], 23)
        self.assertEqual([m["name"] for m in a["useful"]], ["Jan Levinson", "David Wallace", "Inconnu"])  # plus récents d'abord
        self.assertEqual(a["useful_n"], 3)
        self.assertEqual(dict(a["ignored"]), {"Jira": 1, "Staples": 1})  # règle ignore (sous-domaine) et en-tête de robot
        self.assertEqual(a["unknown"], 2)  # Staples et bob@vance : aucune règle
        jan, david, bob = a["useful"]
        self.assertTrue(jan["direct"])
        self.assertFalse(david["direct"])  # adressé à une liste : en copie
        self.assertTrue(bob["flagged"])
        self.assertEqual(jan["open"], "message://%3Ca1%40x%3E")
        self.assertNotIn("body", json.dumps(out))

    def test_without_rules_not_sorted_and_count_only_hides_names(self):
        out, _ = self.run_mail({"accounts": [{"id": "pro", "provider": "mac-mail", "account": "Dunder", "show": "count"}]})
        self.assertFalse(out["sorted"])
        a = out["accounts"][0]
        self.assertEqual(a["useful_n"], 4)  # tout sauf le robot
        dump = json.dumps(a)
        for word in ("Jan", "Budget", "dundermifflin", "Staples"):
            self.assertNotIn(word, dump)

    def test_imap_with_keychain_secret_read_only(self):
        port = self.imap_server({
            "11": (raw("Marie <marie@exemple.example>", "Ce week-end ?", 2), ""),
            "12": (raw("Banque <info@banque.example>", "=?utf-8?q?Relev=C3=A9_d=27octobre?=", 1, extra="List-Unsubscribe: <x>\r\n"), ""),
            "13": (raw("Vieux <old@exemple.example>", "Trop ancien", 24 * 40), "\\Flagged"),
        })
        out, _ = self.run_mail({"accounts": [{"id": "perso", "label": "Perso", "provider": "imap", "host": "127.0.0.1", "port": port,
                                              "ssl": False, "user": "pam.perso@gmail.example", "secret": "keychain:pixel-bureau-perso",
                                              "only": "category:primary"}]})
        a = out["accounts"][0]
        self.assertTrue(a["ok"], a.get("error"))
        self.assertEqual(a["unread"], 3)
        self.assertEqual([m["subject"] for m in a["useful"]], ["Ce week-end ?"])  # robot écarté, trop ancien écarté
        self.assertEqual(a["ignored"], [["Banque", 1]])
        self.assertTrue(any(s.startswith("EXAMINE") for s in FakeImap.SEEN))  # lecture seule
        self.assertTrue(any("X-GM-RAW" in s and "category:primary" in s for s in FakeImap.SEEN))
        self.assertTrue(all("BODY.PEEK" in s for s in FakeImap.SEEN if s.startswith("UID FETCH")))  # jamais marqué lu

    def test_imap_reads_all_headers_in_one_request(self):
        """Un seul UID FETCH pour tous les mails (un par un : 200 allers-retours, le relevé dépassait le délai du cron),
        et les drapeaux sont lus qu'ils précèdent ou suivent les en-têtes."""
        mails = {str(20 + i): (raw(f"Ami {i} <ami{i}@exemple.example>", f"Objet {i}", i + 1), "\\Flagged" if i == 2 else "") for i in range(5)}
        acc = {"id": "perso", "provider": "imap", "host": "127.0.0.1", "ssl": False, "user": "pam.perso@gmail.example",
               "secret": "keychain:pixel-bureau-perso"}
        for after in (False, True):
            port = self.imap_server(mails)
            FakeImap.FLAGS_AFTER = after
            out, _ = self.run_mail({"accounts": [{**acc, "port": port}]})
            a = out["accounts"][0]
            self.assertTrue(a["ok"], a.get("error"))
            self.assertEqual([m["subject"] for m in a["useful"]], [f"Objet {i}" for i in range(5)])
            self.assertEqual([m["flagged"] for m in a["useful"]], [False, False, True, False, False], f"drapeaux après : {after}")
            fetches = [s for s in FakeImap.SEEN if s.startswith("UID FETCH")]
            self.assertEqual(len(fetches), 1, fetches)
            self.assertIn("20,21,22,23,24", fetches[0])
            self.srv.shutdown()
            self.srv.server_close()

    def test_imap_without_unread_mail_fetches_nothing(self):
        port = self.imap_server({})
        out, _ = self.run_mail({"accounts": [{"id": "perso", "provider": "imap", "host": "127.0.0.1", "port": port, "ssl": False,
                                              "user": "pam.perso@gmail.example", "secret": "keychain:pixel-bureau-perso"}]})
        self.assertTrue(out["accounts"][0]["ok"], out["accounts"][0].get("error"))
        self.assertEqual(out["accounts"][0]["unread"], 0)
        self.assertFalse([s for s in FakeImap.SEEN if s.startswith("UID FETCH")])

    def test_failing_account_keeps_its_place_and_says_why(self):
        port = self.imap_server({})
        out, err = self.run_mail({"accounts": [
            {"id": "pro", "provider": "mac-mail", "account": "Dunder"},
            {"id": "perso", "provider": "imap", "host": "127.0.0.1", "port": port, "ssl": False, "user": "x", "secret": "keychain:autre"}]})
        pro, perso = out["accounts"]
        self.assertTrue(pro["ok"])
        self.assertFalse(perso["ok"])
        self.assertIn("trousseau", perso["error"])
        self.assertIn("courrier : perso", err)

    def test_imap_checks_the_certificate_and_never_sends_a_password_in_clear_off_the_machine(self):
        """La fonction imap() seule (le script, importé, se lancerait) : certificat vérifié, STARTTLS hors de la machine."""
        import ast, ssl
        src = Path(os.path.join(ROOT, "workflows", "mail_snapshot.py")).read_text()
        keep = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "imap"
                or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "LOCAL_HOSTS"]
        seen = []

        class Stop(Exception):
            pass

        class Plain:
            def __init__(self, host, port, timeout=None):
                seen.append(("plain", host))

            def starttls(self, ssl_context=None):
                seen.append(("starttls", ssl_context.verify_mode == ssl.CERT_REQUIRED))
                raise Stop()

            def login(self, *a):
                raise Stop()

        def tls(host, port, timeout=None, ssl_context=None):
            seen.append(("ssl", ssl_context.verify_mode == ssl.CERT_REQUIRED, ssl_context.check_hostname))
            raise Stop()

        ns = {"ssl": ssl, "imaplib": type("M", (), {"IMAP4": Plain, "IMAP4_SSL": staticmethod(tls)}), "secret": lambda *a: "x"}
        exec(compile(ast.Module(body=keep, type_ignores=[]), "mail_snapshot.py", "exec"), ns)
        for acc in ({"host": "imap.example", "ssl": True}, {"host": "imap.example", "ssl": False}, {"host": "127.0.0.1", "ssl": False}):
            with self.assertRaises(Stop):
                ns["imap"](acc)
        self.assertEqual(seen[0], ("ssl", True, True), "certificat et nom d'hôte vérifiés")
        self.assertEqual(seen[1:3], [("plain", "imap.example"), ("starttls", True)], "hors de la machine : STARTTLS, jamais en clair")
        self.assertEqual(seen[3:], [("plain", "127.0.0.1")], "passerelle locale : en clair permis")

    def test_applescript_names_distinct_ignoring_case(self):
        """AppleScript ignore la casse : une liste « rs » écrasait le séparateur « RS » (tous les mails en un seul)."""
        import re
        src = Path(os.path.join(ROOT, "workflows", "mail_snapshot.py")).read_text(encoding="utf-8")
        names = set(re.findall(r"\bset (\w+) to", src.split("APPLESCRIPT = r")[1].split("\n\n\n")[0]))
        low = {}
        for n in names:
            self.assertNotIn(n.lower(), low, f"{n} et {low.get(n.lower())}")
            low[n.lower()] = n

    def test_page_rules_win_over_config_and_the_postman_asks_once_a_week(self):
        """Règles validées (dataset mail_rules) avant celles de la config ; sans règles, le workflow « règles du courrier »
        est lancé, une seule fois (puis au plus une fois par semaine, ou s'il y a au moins 10 expéditeurs inconnus)."""
        acc = {"accounts": [{"id": "pro", "provider": "mac-mail", "account": "Dunder"}]}
        api = self.fake_kronn(rules={"keep": [], "ignore": ["dundermifflin.example"]})
        out, _ = self.run_mail({**acc, "keep": ["dundermifflin.example"]}, api=api, actions={"mail_rules": "wf-regles"})
        self.assertTrue(out["sorted"])
        self.assertEqual([m["name"] for m in out["accounts"][0]["useful"]], ["Jira", "Inconnu"])  # Jan et David : ignorés par la page
        self.assertEqual(self.kronn_calls, [])  # trié, 3 inconnus : pas de visite
        self.ksrv.shutdown()
        api = self.fake_kronn(rules=None)
        out, err = self.run_mail(acc, api=api, actions={"mail_rules": "wf-regles"})
        self.assertFalse(out["sorted"])
        self.assertEqual(self.kronn_calls, [("/api/mcp/workflow-trigger", {"workflow_id": "wf-regles"})])
        self.assertIn("le facteur vient proposer des règles", err)
        self.run_mail(acc, api=api, actions={"mail_rules": "wf-regles"})
        self.assertEqual(len(self.kronn_calls), 1)  # déjà demandé cette semaine

    def test_senders_summary_and_merge(self):
        """Résumé des expéditeurs (lus compris, jamais d'objet) ; fusion : ajoutées, sans doublon, une règle « garder »
        retire la même en « ignorer » ; le texte du gate dit combien de mails chaque règle couvre."""
        out, _ = self.run_mail({"accounts": [{"id": "pro", "label": "Pro", "provider": "mac-mail", "account": "Dunder"}],
                                "ignore": ["staples.example"]}, args=("senders",))
        snd = {x["addr"]: x for x in out["accounts"][0]["senders"]}
        self.assertEqual(snd["jira@dm.atlassian.net"]["n"], 1)
        self.assertEqual(snd["news@staples.example"]["robot"], 1)
        self.assertNotIn("Budget", json.dumps(out))
        self.assertEqual(out["rules"]["ignore"], ["staples.example"])
        prop = {"keep": ["dundermifflin.example"], "ignore": ["atlassian.net", "staples.example", "dundermifflin.example"], "why": "Les notifications Jira."}
        r = subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "mail_snapshot.py"), "merge"], capture_output=True, text=True,
                           input=json.dumps({"proposal": prop, "summary": out}),
                           env={"BUREAU_CONFIG": os.path.join(self.tmp, "bureau.config.json"), "HOME": self.tmp, "PATH": self.bin}, timeout=60)
        rules = json.loads(r.stdout)
        self.assertEqual(rules["keep"], [])  # « garder » puis « ignorer » le même domaine : la dernière proposition gagne
        self.assertEqual(rules["ignore"], ["staples.example", "atlassian.net", "dundermifflin.example"])
        self.assertIn("atlassian.net (1)", r.stderr)
        self.assertIn("Pourquoi : Les notifications Jira.", r.stderr)

    def test_terminal_command_launches_the_rules_workflow(self):
        api = self.fake_kronn()
        cfg = dict(FIXTURE, kronn=dict(FIXTURE["kronn"], api=api), actions={"mail_rules": "wf-regles"})
        path = os.path.join(self.tmp, "cfg.json")
        with open(path, "w") as fh:
            json.dump(cfg, fh)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "mail.py"), "rules"], capture_output=True, text=True,
                           env={"BUREAU_CONFIG": path, "PATH": os.environ.get("PATH", "")}, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.kronn_calls, [("/api/mcp/workflow-trigger", {"workflow_id": "wf-regles"})])

    def test_messenger_rule_takes_the_mail_out_of_the_box(self):
        """Porteur (mail.messengers) : le mail qui correspond (objet) passe avant le tri et les règles, hors du compteur, avec
        son porteur et sa bulle. Il repart quand le mail est lu dans la messagerie : la page n'a rien pour le marquer lu."""
        out, _ = self.run_mail({"accounts": [{"id": "pro", "provider": "mac-mail", "account": "Dunder"}], "ignore": ["staples.example"],
                                "messengers": [{"id": "promo", "match": {"subject_contains": ["promo"]}, "carrier": "g_porteur", "bubble": "📰 Promo"}]})
        a = out["accounts"][0]
        self.assertEqual([(m["subject"], m["carrier"], m["bubble"]) for m in a["carried"]], [("Promo ramettes", "g_porteur", "📰 Promo")])
        self.assertNotIn("Staples", dict(a["ignored"]))  # pris par le porteur avant la règle ignore
        self.assertNotIn("read_rows", out)

    def test_unreadable_page_rules_warn(self):
        """#8 : règles validées de la page illisibles (Kronn injoignable) : tri avec celles de la config, et un avertissement
        dans le dataset (panneau Fraîcheur) en plus de stderr ; règles lues : aucun avertissement."""
        acc = {"accounts": [{"id": "pro", "provider": "mac-mail", "account": "Dunder"}], "keep": ["dundermifflin.example"]}
        out, err = self.run_mail(acc)  # http://127.0.0.1:9 : personne
        self.assertTrue(out["sorted"])
        self.assertEqual(len(out["warnings"]), 1)
        self.assertIn("règles validées illisibles, tri fait avec celles de la config", out["warnings"][0])
        self.assertIn("courrier : règles de la page illisibles", err)
        out, _ = self.run_mail(acc, api=self.fake_kronn(rules={"keep": [], "ignore": ["atlassian.net"]}))
        self.assertEqual(out["warnings"], [])

    def test_no_accounts_empty(self):
        out, _ = self.run_mail({})
        self.assertEqual(out["accounts"], [])


if __name__ == "__main__":
    unittest.main()
