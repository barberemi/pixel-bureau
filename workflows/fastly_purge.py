"""Purger le cache Fastly d'un service en soft purge, par surrogate key ou par URL. Jamais --all ; une clé globale est
acceptée, et marque tout le site périmé.

  python3 -c <ce script> <service> <key|url> <valeur>

Services purgeables : la liste fastly.services de la config du script (_CFG, plus bas), de la forme
  {"services": ["www.exemple.test", "fr.exemple.test", …]}
Chaque entrée est à la fois le nom du service Fastly et son domaine : aucun id de service n'est gardé, le CLI fastly le
retrouve par son nom (--service-name). Le jeton est celui du profil par défaut du CLI, jamais dans la config.
key : une surrogate key, telle que le site la pose (celle d'un article, d'une rubrique… ; une clé globale marque tout
le site périmé) ; url : un chemin qui commence par « / », ou une adresse du même domaine, avec ou sans « https:// ».
Garde-fous : --soft toujours (les objets sont marqués périmés, pas supprimés) ; jamais --all ; service du réglage
seulement ; une adresse d'un autre domaine est refusée, jamais recollée au service ; en mode key, une valeur qui ressemble
à une URL (schéma, « / » en tête, domaine suivi d'un chemin, domaine d'un service) est refusée : purgée comme clé, elle ne
toucherait aucune page et le run dirait « faite ».
Codes de sortie (signaux exit_N de Kronn) : 2 service hors réglage, 3 type ou valeur refusés, 4 purge refusée par Fastly,
CLI fastly introuvable ou sans réponse.
"""
import re, shutil, subprocess, sys
from urllib.parse import quote, unquote, urlsplit
from _cfg import CFG

KEY_OK = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,255}")  # une seule surrogate key, sans espace
DOMAINE_CHEMIN = re.compile(r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+/")  # « fr.exemple.test/x » : un domaine suivi d'un chemin


def fail(code, msg):
    print(msg)
    sys.exit(code)


def services(cfg):
    """Les services du réglage fastly (noms = domaines)."""
    return [s for s in ((cfg.get("fastly") or {}).get("services") or []) if isinstance(s, str) and s.strip()]


def url_comme_cle(value, domaines):
    """Vrai quand une valeur saisie comme clé est une URL : un schéma (« https:// »), un chemin (« / » en tête), un domaine
    suivi d'un chemin, ou un domaine des services (« fr.exemple.test », même suivi d'un port)."""
    return bool(re.match(r"[A-Za-z][A-Za-z0-9+.-]*://", value) or value.startswith("/") or DOMAINE_CHEMIN.match(value)
                or re.split(r"[/:]", value)[0].lower() in {d.lower() for d in domaines})  # « www.exemple.test:443 » aussi


def target(service, kind, value):
    """(option du CLI, valeur) à purger, ou None si la valeur est refusée."""
    if kind == "key":
        return ("--key", value) if KEY_OK.fullmatch(value) else None
    if kind == "url":
        if re.search(r"\s", value) or not value:
            return None
        # un chemin (« /… ») est celui du service ; le reste est une adresse, lue telle quelle : « fr.exemple.test/x »
        # demandé sur www n'est pas recollé en « /fr.exemple.test/x » (une purge « faite » qui ne purge rien), il est refusé
        chemin = value.startswith("/") and not value.startswith("//")
        try:  # une adresse mal formée (crochet non fermé, hôte invalide) : refusée comme les autres, pas une trace Python
            # le chemin d'abord : « /r?u=https://x » est un chemin du service, même avec « :// » dans sa requête
            # « :// » ne compte qu'en tête : « exemple.test/r?u=https://x » est une adresse sans schéma, pas un schéma inconnu
            schema = re.match(r"[A-Za-z][A-Za-z0-9+.-]*://", value)
            u = urlsplit("https://" + service + value if chemin else value if schema else "https://" + value.lstrip("/"))
            host, port = u.hostname, u.port  # u.port lève aussi ValueError (« :abc »)
        except ValueError:
            return None
        if u.scheme not in ("http", "https") or host != service:
            return None
        # ce qui serait effacé en silence est refusé : un port, des identifiants même vides (« :@ »), et un chemin qui
        # remonte (« /../x ») : l'adresse purgée est celle qu'on lit, pas une autre
        if port is not None or "@" in u.netloc or any(unquote(seg) in (".", "..") for seg in u.path.split("/")):
            return None
        # encodée comme le navigateur l'envoie (« /été » -> « /%C3%A9t%C3%A9 ») : c'est cette adresse que le cache garde ;
        # ce qui l'est déjà (« % ») est laissé tel quel
        sur = "%/:@!$&'()*+,;=-._~"
        return "--url", f"https://{service}{quote(u.path or '/', safe=sur)}" + (f"?{quote(u.query, safe=sur + '?')}" if u.query else "")
    return None


def main(service, kind, value):
    if service not in services(CFG):
        fail(2, f"{service or '(aucun service)'} : hors du réglage fastly, rien n'est purgé.")
    if kind == "key" and url_comme_cle(value, services(CFG)):
        fail(3, f"« {value} » ressemble à une URL : purgée comme clé, elle ne toucherait aucune page. Choisir « URL ou chemin ».")
    t = target(service, kind, value)
    if not t:
        fail(3, f"{kind or '(aucun type)'} « {value} » refusé : une surrogate key, ou un chemin ou une URL de {service}.")
    cli = shutil.which("fastly")
    if not cli:
        fail(4, "CLI fastly introuvable : rien n'est purgé.")
    args = [cli, "purge", "--service-name", service, t[0], t[1], "--soft", "--non-interactive"]  # écrit en dur : jamais --all
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        fail(4, f"Le CLI fastly ne répond pas (60 s) : la purge de {t[1]} sur {service} n'est pas confirmée.")
    except OSError as e:  # un binaire fastly qui ne se lance pas : le code 4 et sa raison, pas une trace Python
        fail(4, f"Le CLI fastly ne se lance pas ({e}) : rien n'est purgé.")
    out = (r.stdout + r.stderr).strip()
    if r.returncode:
        fail(4, f"Fastly refuse la purge de {t[1]} sur {service} : {out[:300]}")
    print(f"Soft purge de {'la clé' if kind == 'key' else 'l’URL'} {t[1]} sur {service} : faite.\n{out[:500]}")


if __name__ == "__main__":
    a = (sys.argv[1:] + ["", "", ""])[:3]
    main(a[0].strip(), a[1].strip(), a[2].strip())
