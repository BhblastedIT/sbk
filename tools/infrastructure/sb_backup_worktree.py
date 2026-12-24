""




































































from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import stat as stat_mod
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path




_MOTORE = str(Path(__file__).resolve().parent.parent / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_forma import calendario  # noqa: E402
from sb_lingua import F  # noqa: E402


SEGRETI = re.compile(
    r"(^|/)(\.env(\.[^/]*)?|[^/]*\.(pem|key|p12|pfx)|credentials|secrets|\.npmrc|\.netrc)(/|$)",
    re.I,
)

SEGRETI_IN_PIU = re.compile(
    r"(^|/)(id_(rsa|dsa|ecdsa|ed25519)|[^/]*token[^/]*\.json|[^/]*service[-_]?account[^/]*\.json"
    r"|(credentials?|secrets?)\.[^/]+|\.pgpass|\.git-credentials|[^/]*\.(keystore|jks|ovpn|kdbx))$",
    re.I,
)







def aria_di_segreto(rel: str) -> bool:
    ""
    rel = rel.rstrip("/")
    return bool(SEGRETI.search(rel) or SEGRETI_IN_PIU.search(rel))



TETTO_FILE = 50 * 1024**2

TETTO_ALBERO = 200 * 1024**2

TETTO_GIRO = 2 * 1024**3

GIORNI_FERMO = 30

TEMPO_GIT_S = 120
SPENTO = "SB_BACKUP_SENZA_WORKTREE"
PREFISSO = "repo-worktree"


INDICE = "worktree-indice.json"

_LEGANO = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_PREFIX",
    "GIT_COMMON_DIR",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_NAMESPACE",
)


def _env() -> dict:
    env = {k: v for k, v in os.environ.items() if k not in _LEGANO}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", LC_ALL="C")
    return env


def _git(cwd: Path, *a: str, stdout=subprocess.PIPE) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(cwd), *a],
        stdout=stdout,
        stderr=subprocess.PIPE,
        env=_env(),
        timeout=TEMPO_GIT_S,
        check=False,
    )


def impronta(percorso: str, cifre: int = 12) -> str:
    ""

    return hashlib.sha256(percorso.encode("utf-8", "surrogateescape")).hexdigest()[:cifre]


def _impronta_libera(percorso: str, prese: set) -> str | None:
    ""

    for cifre in range(16, 65, 4):
        h = impronta(percorso, cifre)
        if h not in prese:
            return h
    return None


def alberi(repo: Path) -> list[dict]:
    ""
    pr = _git(repo, "worktree", "list", "--porcelain", "-z")
    if pr.returncode != 0:
        raise OSError("git worktree list: " + pr.stderr.decode(errors="replace").strip()[-200:])
    out: list[dict] = []
    voce: dict = {}
    for campo in pr.stdout.decode(errors="surrogateescape").split("\0"):
        if not campo:
            if voce:
                out.append(voce)
                voce = {}
            continue
        chiave, _, valore = campo.partition(" ")
        if chiave == "worktree":
            voce = {"percorso": valore, "head": "", "ramo": "", "nudo": False, "potabile": False}
        elif chiave == "HEAD":
            voce["head"] = valore
        elif chiave == "branch":
            voce["ramo"] = valore
        elif chiave == "bare":
            voce["nudo"] = True
        elif chiave == "prunable":
            voce["potabile"] = True
    if voce:
        out.append(voce)
    for i, v in enumerate(out):
        v["principale"] = i == 0
    return out


def _conti_vuoti() -> dict:
    return {
        "alberi": 0,
        "letti": 0,
        "con_lavoro": 0,
        "patch": 0,
        "byte_patch": 0,
        "patch_oltre_il_tetto": 0,
        "non_tracciati": 0,
        "byte": 0,
        "segreti_fuori": 0,
        "oltre_il_tetto": 0,
        "non_file_fuori": 0,
        "cartelle_fuori": 0,
        "non_letti": 0,
        "mancanti": 0,
        "fermi": 0,
        "impronte_doppie": 0,
    }


def raccogli(repo: Path, cartella_tmp: Path | None) -> tuple[list[tuple[str, Path]], dict]:
    ""







    conti = _conti_vuoti()
    if os.environ.get(SPENTO) == "1":
        return [], {"spento": True}
    try:
        elenco = alberi(repo)
    except (OSError, subprocess.SubprocessError) as e:
        conti["errore"] = type(e).__name__
        return [], conti
    letti: list[tuple[dict, Path, dict]] = []
    principale = os.path.realpath(str(repo))
    adesso = time.time()
    for v in elenco:
        if v["principale"] or v["nudo"] or os.path.realpath(v["percorso"]) == principale:
            continue
        conti["alberi"] += 1
        wt = Path(v["percorso"])
        if v["potabile"] or not wt.is_dir():
            conti["mancanti"] += 1
            continue
        try:
            lettura = _leggi_albero(wt)
        except (OSError, subprocess.SubprocessError):
            conti["non_letti"] += 1
            continue
        if adesso - lettura["ultimo"] > GIORNI_FERMO * 86400:
            conti["fermi"] += 1
        letti.append((v, wt, lettura))
    letti.sort(key=lambda x: -x[2]["ultimo"])
    out: list[tuple[str, Path]] = []
    indice: dict[str, dict] = {}
    visti: set[str] = set()
    giro = 0
    for v, wt, lettura in letti:
        h = impronta(v["percorso"])
        if h in visti:



            conti["impronte_doppie"] += 1
            h = _impronta_libera(v["percorso"], visti)
            if h is None:
                conti["non_letti"] += (
                    1
                )
                continue
        visti.add(h)
        try:
            presi, conti_albero, giro = _un_albero(wt, h, cartella_tmp, giro, lettura)
        except (OSError, subprocess.SubprocessError):
            conti["non_letti"] += 1
            continue
        conti["letti"] += 1
        for k, n in conti_albero.items():
            conti[k] += n
        if presi:
            conti["con_lavoro"] += 1
            out += presi



            indice[h] = {
                "percorso": v["percorso"],
                "ramo": v["ramo"],
                "head": v["head"],
                "byte_patch": conti_albero["byte_patch"],
                "non_tracciati": conti_albero["non_tracciati"],
                "fuori_dai_tetti": conti_albero["oltre_il_tetto"]
                + conti_albero["patch_oltre_il_tetto"],
            }
    if indice and cartella_tmp is not None:
        (cartella_tmp / INDICE).write_text(
            json.dumps(indice, ensure_ascii=False, indent=1, sort_keys=True)
        )
        out.append((f"{PREFISSO}/{INDICE}", cartella_tmp / INDICE))
    return out, conti


def _cartella_git(wt: Path) -> Path | None:
    ""
    try:
        riga = (wt / ".git").read_text(encoding="utf-8", errors="surrogateescape").strip()
    except OSError:
        return None
    if not riga.startswith("gitdir:"):
        return None
    g = Path(riga[len("gitdir:") :].strip())
    return g if g.is_absolute() else (wt / g)


def _leggi_albero(wt: Path) -> dict:
    ""


    pr = _git(wt, "diff-index", "--name-only", "--no-renames", "-z", "HEAD")
    if pr.returncode != 0:
        raise OSError("git diff-index --name-only")
    cambiati = [n for n in pr.stdout.decode(errors="surrogateescape").split("\0") if n]
    pr = _git(wt, "ls-files", "--others", "--exclude-standard", "-z")
    if pr.returncode != 0:
        raise OSError("git ls-files")
    non_tracciati: list[tuple[str, os.stat_result | None]] = []
    ultimo = 0.0
    for rel in pr.stdout.decode(errors="surrogateescape").split("\0"):
        if not rel:
            continue
        try:
            s = (wt / rel).lstat()
        except OSError:
            s = None
        non_tracciati.append((rel, s))
        if s is not None:
            ultimo = max(ultimo, s.st_mtime)
    for rel in cambiati:
        try:
            ultimo = max(ultimo, (wt / rel).lstat().st_mtime)
        except OSError:
            pass
    g = _cartella_git(wt)
    for p in (g / "index", g / "logs" / "HEAD") if g is not None else ():
        try:
            ultimo = max(ultimo, p.stat().st_mtime)
        except OSError:
            pass
    return {"cambiati": cambiati, "non_tracciati": non_tracciati, "ultimo": ultimo}


def _patch(wt: Path, destinazione: Path | None, fuori: list[str]) -> int:
    ""

    esclusi = [":(exclude,literal)" + n for n in fuori]
    p = subprocess.Popen(
        [
            "git",
            "-C",
            str(wt),
            "diff-index",
            "-p",
            "--binary",
            "--no-renames",
            "HEAD",
            "--",
            ".",
            *esclusi,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=_env(),
    )
    peso = 0
    inizio = time.monotonic()
    try:
        with contextlib.ExitStack() as pila:
            f = pila.enter_context(open(destinazione, "wb")) if destinazione is not None else None
            assert p.stdout is not None
            while True:
                pezzo = p.stdout.read(1 << 20)
                if not pezzo:
                    break
                peso += len(pezzo)
                if f is not None:
                    f.write(pezzo)
                if time.monotonic() - inizio > TEMPO_GIT_S:
                    raise subprocess.TimeoutExpired("git diff", TEMPO_GIT_S)
        if p.wait(timeout=TEMPO_GIT_S) != 0:
            raise OSError("git diff")
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
    return peso


def _un_albero(
    wt: Path,
    h: str,
    cartella_tmp: Path | None,
    giro: int,
    lettura: dict | None = None,
    prefisso: str = PREFISSO,
    tetto_giro: int | None = None,
) -> tuple[list[tuple[str, Path]], dict, int]:
    ""


    tetto_giro = TETTO_GIRO if tetto_giro is None else tetto_giro
    lettura = lettura if lettura is not None else _leggi_albero(wt)
    presi: list[tuple[str, Path]] = []
    c = {
        "patch": 0,
        "byte_patch": 0,
        "patch_oltre_il_tetto": 0,
        "non_tracciati": 0,
        "byte": 0,
        "segreti_fuori": 0,
        "oltre_il_tetto": 0,
        "non_file_fuori": 0,
        "cartelle_fuori": 0,
    }
    fuori = [n for n in lettura["cambiati"] if aria_di_segreto(n)]
    c["segreti_fuori"] += len(fuori)
    nome_patch = f"worktree-{h}.patch" if prefisso == PREFISSO else f"{prefisso}-{h}.patch"
    patch = None if cartella_tmp is None else cartella_tmp / nome_patch
    peso = _patch(wt, patch, fuori) if lettura["cambiati"] else 0
    albero = 0
    if peso and (peso > TETTO_ALBERO or giro + peso > tetto_giro):

        c["patch_oltre_il_tetto"] += 1
        if patch is not None:
            patch.unlink()
    elif not peso:
        if patch is not None and patch.exists():
            patch.unlink()
    else:
        presi.append((f"{prefisso}/{h}/non-committato.patch", patch or Path(os.devnull)))
        c["patch"] += 1
        c["byte_patch"] += peso
        albero += peso
        giro += peso
    for rel, s in lettura["non_tracciati"]:
        if aria_di_segreto(rel):
            c["segreti_fuori"] += 1
            continue
        if s is not None and stat_mod.S_ISDIR(s.st_mode):



            c["cartelle_fuori"] += 1
            continue
        if s is None or not stat_mod.S_ISREG(s.st_mode):


            c["non_file_fuori"] += 1
            continue
        if (
            s.st_size > TETTO_FILE
            or albero + s.st_size > TETTO_ALBERO
            or giro + s.st_size > tetto_giro
        ):
            c["oltre_il_tetto"] += 1
            continue
        albero += s.st_size
        giro += s.st_size
        c["non_tracciati"] += 1
        c["byte"] += s.st_size
        presi.append((f"{prefisso}/{h}/non-tracciati/{rel}", wt / rel))
    return presi, c, giro


def cartella_diari(repo: Path) -> str | None:
    ""
    try:
        pr = _git(repo, "config", "--get", "sbk.diari")
    except (OSError, subprocess.SubprocessError):
        return None
    d = pr.stdout.decode(errors="surrogateescape").strip()
    return os.path.expanduser(d).rstrip(os.sep) if pr.returncode == 0 and d else None


class ContaDiari:
    ""


    def __init__(self, repo: Path) -> None:
        self.cartella = cartella_diari(repo)
        radici = {self.cartella, os.path.realpath(self.cartella)} if self.cartella else set()
        self._prefissi = tuple(r + os.sep for r in radici)
        self.file = 0
        self.byte = 0

    def vedi(self, percorso, byte: int) -> None:
        if self._prefissi and str(percorso).startswith(self._prefissi):
            self.file += 1
            self.byte += byte

    def conti(self) -> dict:
        if not self.cartella:
            return {"non_detta": True}
        return {"file": self.file, "byte": self.byte}


def _manifest_livelli(cartella: Path) -> list[tuple[float, dict]]:
    ""
    out = []
    for m in cartella.glob("sbk-*.manifest.json") if cartella.is_dir() else []:
        try:
            d = json.loads(m.read_text())
        except (OSError, ValueError):
            continue
        if d.get("verificato") is False or "livello" not in d:
            continue
        try:
            dt = datetime.fromisoformat(d["timestamp"])

            t = (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).timestamp()  # noqa: UP017 python 3.9
        except (KeyError, TypeError, ValueError):
            continue
        out.append((t, d))
    return sorted(out, key=lambda x: -x[0])


def _eta(secondi: float) -> str:
    giorni = secondi / 86400
    return (
        F(f"{giorni:.0f} giorni fa", f"{giorni:.0f} days ago")
        if giorni >= 1.5
        else F(f"{secondi / 3600:.0f} ore fa", f"{secondi / 3600:.0f} hours ago")
    )





VOCI_FUORI = (
    ("non_letti", F("alberi non letti", "trees not read")),
    (
        "file_non_letti",
        F("file non entrati nell'archivio", "files that did not get into the archive"),
    ),
    ("patch_oltre_il_tetto", F("patch oltre il tetto", "patches over the cap")),
    ("oltre_il_tetto", F("file oltre il tetto", "files over the cap")),
    (
        "cartelle_fuori",
        F(
            "cartelle non tracciate lasciate fuori intere (repo annidati)",
            "untracked folders left out whole (nested repos)",
        ),
    ),
    (
        "segreti_fuori",
        F("file con l'aria di segreti lasciati fuori", "secret-looking files left out"),
    ),
    (
        "non_file_fuori",
        F("collegamenti o file spariti lasciati fuori", "links or vanished files left out"),
    ),
)

FUORI_ROSSO = (
    "non_letti",
    "file_non_letti",
    "patch_oltre_il_tetto",
    "oltre_il_tetto",
    "cartelle_fuori",
)



FUORI_CHE_DA_SOLO_TACE = ("non_file_fuori",)


def _si_registrati() -> frozenset[str]:
    ""

    try:
        qui = str(Path(__file__).resolve().parent)
        if qui not in sys.path:
            sys.path.insert(0, qui)
        import sb_backup_giudice

        return sb_backup_giudice.si_registrati()
    except Exception:  # noqa: BLE001
        return frozenset()


def _nota_che_ferma(d: dict) -> str:
    ""


    if not isinstance(d, dict):
        return ""
    totali = d.get("totals") if isinstance(d.get("totals"), dict) else {}
    if d.get("verificato") is False:
        return "non_verificata"
    try:
        illeggibili = int(totali.get("unreadable") or 0)
    except (TypeError, ValueError):
        illeggibili = 1
    if illeggibili:
        return "illeggibili"
    if d.get("radici_vuote"):
        return "cartelle"
    return ""


def _attesa_con_nota(
    cartella: Path, manifest: list[tuple[float, dict]], si: frozenset[str]
) -> list[tuple[str, str]]:
    ""

    visti: set[tuple] = set()
    out: list[tuple[str, str]] = []
    for _t, d in manifest:
        k = (d.get("livello"), bool(d.get("per_drive")))
        if k in visti:
            continue
        visti.add(k)
        perche = _nota_che_ferma(d)
        if not perche:
            continue
        for n in d.get("rotazione_in_attesa") or []:
            n = str(n)
            if n and n not in si and (cartella / n).exists():
                out.append((n, perche))
    return sorted(out)


def _in_attesa(cartella: Path, manifest: list[tuple[float, dict]], si: frozenset[str]) -> list[str]:
    ""

    visti: set[tuple] = set()
    nomi: set[str] = set()
    for _t, d in manifest:
        k = (d.get("livello"), bool(d.get("per_drive")))
        if k in visti:
            continue
        visti.add(k)
        for n in d.get("rotazione_in_attesa") or []:
            n = str(n)
            if n and n not in si and (cartella / n).exists():
                nomi.add(n)
    return sorted(nomi)


def _copie_in_piu(
    cartella: Path,
    si: frozenset[str],
    disco: tuple[int, int] | None,
    ora: float | None = None,
    eventi: list[dict] | None = None,
) -> tuple[int, int, bool, int, int, set[str], dict[str, dict]] | None:
    ""





    try:
        qui = str(Path(__file__).resolve().parent)
        if qui not in sys.path:
            sys.path.insert(0, qui)
        import sb_backup_giudice as g

        eventi = g.leggi_eventi() if eventi is None else eventi
        copie = g.leggi_copie(cartella, eventi)
        piu = [
            c
            for v in g.copie_in_piu(copie, g.tenute_dalla_rotazione(copie, si)).values()
            for c in v
        ]
        stretto, serve, libero = g.spazio_per_gli_extra(copie, *g._disco(cartella, None, disco), si)
        adesso = datetime.fromtimestamp(time.time() if ora is None else ora).astimezone()
        giudizio = g.giudica(adesso, copie, eventi, cartella=cartella, si=si, disco=disco)
        a_mano = set(giudizio.get("a_mano") or ())
        unica = dict(giudizio.get("unica") or {})
    except Exception:  # noqa: BLE001
        return None
    return len(piu), sum(c.byte for c in piu), stretto, serve, libero, a_mano, unica



_DEL_TIPO = {
    "l1": F("del necessario", "of the essentials"),
    "l1-drive": F("del necessario per il Drive", "of the essentials for Drive"),
    "l2": F("delle sorgenti", "of the sources"),
    "l3": F("degli extra", "of the extras"),
}


_MESI = calendario("it")["mesi"]
_RE_NOME = re.compile(r"^sbk-(l\d(?:-drive)?)-(?:(\d{4})-(\d{2})-(\d{2}))?")

_PERCHE_NON_BASTA = {
    "illeggibili": F("alcuni file non si leggono", "some files cannot be read"),
    "cartelle": F("alcune cartelle sono rimaste fuori", "some folders were left out"),
    "sparite": F(
        "durante il giro sono sparite delle cartelle", "some folders vanished during the run"
    ),
    "piccola": F(
        "il giro ha letto meno della meta' della vecchia",
        "the run read less than half of the old one",
    ),
    "non_verificata": F("la verifica non e' riuscita", "the check did not pass"),
}


def _tipo_di(livello, drive: bool) -> str:
    return f"l{livello}" + ("-drive" if drive else "")


def _copia_detta(cartella: Path, nome: str, ora: float, tipo: str = "") -> str:
    ""

    return (F("la copia ", "the copy ") + _tipo_e_giorno(cartella, nome, ora, tipo)).strip()


def _tipo_e_giorno(cartella: Path, nome: str, ora: float, tipo: str = "") -> str:
    ""
    giorno: datetime | None = None
    try:
        m = json.loads((cartella / (nome + ".manifest.json")).read_text())
        if "livello" in m:
            tipo = _tipo_di(m["livello"], bool(m.get("per_drive")))
        t = datetime.fromisoformat(str(m["timestamp"]))
        giorno = (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).astimezone()  # noqa: UP017
    except (OSError, ValueError, KeyError, TypeError):
        pass
    r = _RE_NOME.match(nome)
    if r:
        tipo = tipo or r.group(1)
        if giorno is None and r.group(2):
            try:
                giorno = datetime(int(r.group(2)), int(r.group(3)), int(r.group(4)))
            except ValueError:
                giorno = None
    out = _DEL_TIPO.get(tipo, "")
    if giorno is not None:
        anno = f" {giorno.year}" if giorno.year != datetime.fromtimestamp(ora).year else ""
        out += (
            " dell'" if giorno.day in (1, 8, 11) else " del "
        ) + f"{giorno.day} {_MESI[giorno.month - 1]}{anno}"
    return out.strip()


def _incomplete(cartella: Path, voce: dict, ora: float) -> str:
    ""

    gruppi: dict[str, list[str]] = {}
    tipo = ""
    for nome, perche in voce.get("nuove") or []:
        detto = _tipo_e_giorno(cartella, str(nome), ora)
        r = _RE_NOME.match(str(nome))
        tipo = _DEL_TIPO.get(r.group(1), "") if r else tipo
        giorno = detto[len(tipo) :].strip() if tipo and detto.startswith(tipo) else detto
        gruppi.setdefault(str(perche), []).append(giorno)
    parti = []
    for perche, giorni in gruppi.items():
        g = (
            giorni[0]
            if len(giorni) == 1
            else F(
                f"{', '.join(giorni[:-1])} e {giorni[-1]}",
                f"{', '.join(giorni[:-1])} and {giorni[-1]}",
            )
        )
        chi, come = (
            (F("le copie nuove", "the new copies"), F("sono incomplete", "are incomplete"))
            if len(giorni) > 1
            else (F("la copia nuova", "the new copy"), F("e' incompleta", "is incomplete"))
        )
        testo = F(
            f"{chi} {tipo} {g} {come} perche' {_PERCHE_NON_BASTA.get(perche, 'non basta')}",
            f"{chi} {tipo} {g} {come} because {_PERCHE_NON_BASTA.get(perche, 'it is not enough')}",
        )
        parti.append(" ".join(testo.split()))
    return ", ".join(parti)


def _ferme(
    cartella: Path, manifest: list[tuple[float, dict]], si: frozenset[str] = frozenset()
) -> list[tuple[dict, bool]]:
    ""



    per_livello: dict[tuple, list[dict]] = {}
    for _t, d in manifest:
        per_livello.setdefault((d.get("livello"), bool(d.get("per_drive"))), []).append(d)
    out: list[tuple[dict, bool]] = []
    for (livello, drive), lista in sorted(per_livello.items(), key=lambda kv: str(kv[0])):
        f = lista[0].get("rotazione_ferma")
        if not isinstance(f, dict) or not f.get("archivio"):
            continue
        if not (cartella / str(f["archivio"])).exists():
            continue
        prima = lista[1].get("rotazione_ferma") if len(lista) > 1 else None
        voce = {
            "livello": f"L{livello}" + (F(" per il Drive", " for Drive") if drive else ""),
            "tipo": _tipo_di(livello, drive),
            "archivio": str(f["archivio"]),
            "motivo": str(f.get("motivo") or "")[:200],
            "col_si": str(f["archivio"]) in si,
            "anche_col_si": str(f.get("anche_col_si") or "") if str(f["archivio"]) in si else "",


            "nota": _nota_che_ferma(lista[0]) if str(f["archivio"]) in si else "",
        }
        out.append((voce, isinstance(prima, dict) and bool(prima.get("archivio"))))
    return out


def riga_per_sb_now(
    cartella: Path,
    soglia_giorni: float,
    ora: float | None = None,
    si: frozenset[str] | None = None,
    disco: tuple[int, int] | None = None,
    eventi: list[dict] | None = None,
) -> str | None:
    ""





























    ora = time.time() if ora is None else ora
    manifest = _manifest_livelli(cartella)
    l1 = [(tt, d) for tt, d in manifest if d.get("livello") == 1]
    if not l1:
        return None
    t, ultimo = l1[0]
    parti: list[str] = []
    rosso = False

    da_dire = False
    w = ultimo.get("worktree")
    if w is None:
        pass
    elif w.get("spento"):
        parti.append(F(f"worktree: spenti ({SPENTO}=1)", f"worktree: off ({SPENTO}=1)"))
        rosso = True
    elif w.get("errore"):
        parti.append(
            F(
                f"worktree: non ho potuto guardare ({w['errore']})",
                f"worktree: could not check ({w['errore']})",
            )
        )
        rosso = True
    else:
        parti.append(
            F(
                f"worktree: {w.get('con_lavoro', 0)} su {w.get('alberi', 0)} con lavoro non committato copiati",
                f"worktree: {w.get('con_lavoro', 0)} of {w.get('alberi', 0)} with uncommitted work copied",
            )
        )




        fuori = [f"{w[k]} {nome}" for k, nome in VOCI_FUORI if w.get(k)]
        if fuori:
            parti.append(F("fuori: ", "left out: ") + ", ".join(fuori))
            da_dire = da_dire or any(
                w.get(k) for k, _ in VOCI_FUORI if k not in FUORI_CHE_DA_SOLO_TACE
            )
            rosso = rosso or any(w.get(k) for k in FUORI_ROSSO)
    con_diari = [(tt, d) for tt, d in manifest if (d.get("diari") or {}).get("file")]
    if con_diari:
        eta = ora - con_diari[0][0]
        vecchi = eta > soglia_giorni * 86400
        if w is not None or vecchi:
            parti.append(F("diari: ultima copia ", "diaries: last copy ") + _eta(eta))
        rosso = rosso or vecchi
    elif any((d.get("diari") or {}).get("non_detta") for _, d in manifest[:1]):
        parti.append(
            F(
                "diari: la cartella non e' detta (git config sbk.diari)",
                "diaries: the folder is not set (git config sbk.diari)",
            )
        )
        rosso = True
    elif any("diari" in d for _, d in manifest):
        parti.append(
            F("diari: in nessuna copia dei livelli", "diaries: in none of the level copies")
        )
        rosso = True
    elif w is not None:
        parti.append(
            F(
                "diari: le copie dei livelli non li contano ancora",
                "diaries: the level copies do not count them yet",
            )
        )
        da_dire = True


    pr = ultimo.get("progetti")
    if isinstance(pr, dict):
        fuori_pr = [
            f"{pr[k]} {nome}"
            for k, nome in (
                ("bundle_non_riusciti", F("bundle non riusciti", "bundles failed")),
                ("non_letti", F("non letti", "not read")),
                ("stash_non_letti", F("voci dello stash non lette", "stash entries not read")),
                ("file_non_letti", F("file non entrati", "files that did not get in")),
            )
            if pr.get(k)
        ]
        if pr.get("errore"):
            fuori_pr.append(
                F(f"non ho potuto guardare ({pr['errore']})", f"could not check ({pr['errore']})")
            )
        if fuori_pr:
            parti.append(F("repo dei progetti: ", "project repos: ") + ", ".join(fuori_pr))
            rosso = True
    si = _si_registrati() if si is None else si
    attesa = _in_attesa(cartella, manifest, si)


    if attesa:
        dette = [_tipo_e_giorno(cartella, n, ora) for n in attesa]
        parti.append(
            " ".join(
                (
                    F(
                        f"rotazione ferma, la copia {dette[0]} e' di prima delle regole nuove e aspetta il si' per "
                        "toglierla",
                        f"rotation stopped, the copy {dette[0]} predates the new rules and is waiting for your yes to "
                        "remove it",
                    )
                    if len(dette) == 1
                    else F(
                        f"rotazione ferma, le copie {', '.join(dette[:-1])} e {dette[-1]} sono di prima delle "
                        "regole nuove e aspettano il si' per toglierle",
                        f"rotation stopped, the copies {', '.join(dette[:-1])} and {dette[-1]} predate the "
                        "new rules and are waiting for your yes to remove them",
                    )
                ).split()
            )
        )


        for nome, perche in _attesa_con_nota(cartella, manifest, si):
            parti.append(
                F(
                    f"la copia {_tipo_e_giorno(cartella, nome, ora)} col si' si toglie solo dopo una copia nuova completa, perche' nell'ultima copia ",
                    f"the copy {_tipo_e_giorno(cartella, nome, ora)} with your yes goes away only after a complete new copy, because in the last copy ",
                )
                + _PERCHE_NON_BASTA.get(perche, F("c'e' una nota", "there is a note"))
            )
        da_dire = True


    ferme = _ferme(cartella, manifest, si)
    piu = _copie_in_piu(cartella, si, disco, ora, eventi) if (attesa or ferme) else None
    a_mano = piu[5] if piu is not None else set()
    unica = piu[6] if piu is not None else {}
    for voce, due_di_fila in ferme:
        extra = voce["livello"] == "L3"
        detta = _copia_detta(cartella, voce["archivio"], ora, voce["tipo"])
        if voce["anche_col_si"]:

            parti.append(
                F(
                    f"rotazione ferma, {detta} resta anche col si' perche' ",
                    f"rotation stopped, {detta} stays even with your yes because ",
                )
                + (
                    F(
                        "durante la copia nuova sono sparite delle cartelle",
                        "some folders vanished during the new copy",
                    )
                    if voce["anche_col_si"] == "radici_sparite"
                    else F(
                        "la copia nuova legge meno della meta' della vecchia",
                        "the new copy reads less than half of the old one",
                    )
                )
            )
            rosso = True
            continue
        if voce["col_si"] and voce["tipo"] in unica:

            u = unica[voce["tipo"]]
            fare = (
                F("va sistemata la lettura dei file", "the file reading needs fixing")
                if (u.get("nuove") or [["", ""]])[-1][1] == "illeggibili"
                else F("va fatta guardare", "it needs to be looked at")
            )
            parti.append(
                F(
                    f"rotazione ferma, {detta} ha il si' ma lo spazio non basta lo stesso, e resta ",
                    f"rotation stopped, {detta} has your yes but the space is still not enough, and it stays ",
                )
                + (
                    F("perche' e' l'unica completa", "because it is the only complete one")
                    if u.get("unica")
                    else F(
                        "finche' una copia nuova completa non la sostituisce",
                        "until a complete new copy replaces it",
                    )
                )
                + f", {_incomplete(cartella, u, ora)}, {fare}"
            )
            rosso = True
            continue
        if voce["col_si"] and piu is None:

            parti.append(
                F(f"rotazione ferma, {detta} ha il si'", f"rotation stopped, {detta} has your yes")
            )
            da_dire = True
            continue
        if voce["col_si"] and voce["tipo"] in a_mano:

            parti.append(
                F(
                    f"rotazione ferma, {detta} ha il si' ma lo spazio non basta lo stesso, va tolta a mano dalla "
                    f"cartella {cartella.name} dentro {cartella.parent.name}",
                    f"rotation stopped, {detta} has your yes but the space is still not enough, it has to be removed by hand from the "
                    f"{cartella.name} folder inside {cartella.parent.name}",
                )
            )
            rosso = True
            continue
        if voce["col_si"] and voce.get("nota"):

            parti.append(
                F(
                    f"rotazione ferma, {detta} ha il si' ma si toglie solo dopo una copia nuova completa, perche' "
                    "nell'ultima ",
                    f"rotation stopped, {detta} has your yes but goes away only after a complete new copy, because "
                    "in the last one ",
                )
                + _PERCHE_NON_BASTA.get(voce["nota"], F("c'e' una nota", "there is a note"))
            )
            da_dire = True
            continue
        if voce["col_si"]:

            parti.append(
                F(
                    f"rotazione ferma, {detta} si toglie al prossimo giro, il si' c'e'",
                    f"rotation stopped, {detta} goes away at the next run, you already said yes",
                )
            )
            da_dire = True
            continue
        parti.append(
            F(
                f"rotazione ferma, {detta} resta perche' non torna coi conti",
                f"rotation stopped, {detta} stays because it does not add up",
            )
            + (F(", due giri di fila", ", two runs in a row") if due_di_fila else "")
            + (
                F(
                    ", gli extra si rifanno solo fra un mese",
                    ", the extras are redone only in a month",
                )
                if extra
                else ""
            )
        )
        da_dire = True
        rosso = rosso or due_di_fila or extra
    if attesa or ferme:

        if piu is not None:
            n, byte, stretto, serve, libero, _a, _u = piu
            quante = (
                F("una copia in piu'", "one extra copy")
                if n == 1
                else F(f"{n} copie in piu'", f"{n} extra copies")
            )
            parti.append(
                F(
                    f"il backup tiene {quante} ({byte / 1024**3:.0f} GiB)",
                    f"the backup keeps {quante} ({byte / 1024**3:.0f} GiB)",
                )
            )
            if stretto:
                chiede = attesa or any(not v["col_si"] for v, _d in ferme)
                parti.append(
                    F(
                        f"lo spazio non basta per il prossimo giro degli extra ({libero / 1024**3:.0f} GiB liberi, ne "
                        f"servono {serve / 1024**3:.0f}), ",
                        f"the space is not enough for the next run of the extras ({libero / 1024**3:.0f} GiB free, "
                        f"{serve / 1024**3:.0f} needed), ",
                    )
                    + (
                        F(
                            "serve il si' per togliere le copie vecchie",
                            "your yes is needed to remove the old copies",
                        )
                        if chiede
                        else F(
                            "anche contando le copie col si', serve altro spazio",
                            "even counting the copies with your yes, more space is needed",
                        )
                    )
                )
                rosso = True
    if not (rosso or da_dire):
        return None
    return ("🟠 " if rosso else "⚪ ") + f"**Backup L1 {_eta(ora - t)}** — " + " · ".join(parti)


def leggi(cartella: Path) -> dict:
    ""








    radice = cartella if cartella.name == PREFISSO else cartella / PREFISSO
    out: dict = {"alberi": [], "senza_voce": [], "errore": None}
    try:
        indice = json.loads((radice / INDICE).read_text(encoding="utf-8"))
    except FileNotFoundError:
        out["errore"] = F("manca l'indice ", "missing index ") + INDICE
        return out
    except (OSError, ValueError) as e:
        out["errore"] = F(
            f"l'indice non si legge ({type(e).__name__})",
            f"the index cannot be read ({type(e).__name__})",
        )
        return out
    if not isinstance(indice, dict):
        out["errore"] = F(
            "l'indice non ha la forma attesa", "the index does not have the expected shape"
        )
        return out
    for h, voce in sorted(indice.items()):


        voce = voce if isinstance(voce, dict) else {}
        testo = {
            k: voce.get(k) if isinstance(voce.get(k), str) else ""
            for k in ("percorso", "ramo", "head")
        }
        cart = radice / h
        patch = cart / "non-committato.patch"
        nt = cart / "non-tracciati"
        non_tracciati = (
            sorted(str(p.relative_to(nt)) for p in nt.rglob("*") if p.is_file() or p.is_symlink())
            if nt.is_dir()
            else []
        )
        out["alberi"].append(
            {
                "impronta": h,
                "percorso": testo["percorso"],
                "ramo": testo["ramo"],
                "head": testo["head"],
                "patch": patch if patch.is_file() else None,
                "non_tracciati": non_tracciati,
                "completo": patch.is_file() or bool(non_tracciati),

                "impronta_giusta": len(h) >= 12 and impronta(testo["percorso"], len(h)) == h,
                "pezzi_giusti": _pezzi_giusti(voce, patch, non_tracciati),
                "fuori_dai_tetti": _intero(voce.get("fuori_dai_tetti")) or 0,
            }
        )
    if radice.is_dir():
        noti = set(indice)
        out["senza_voce"] = sorted(
            p.name for p in radice.iterdir() if p.is_dir() and p.name not in noti
        )
    return out


def _intero(valore: object) -> int | None:
    ""
    if isinstance(valore, bool) or not isinstance(valore, int) or valore < 0:
        return None
    return valore


def _pezzi_giusti(voce: dict, patch: Path, non_tracciati: list[str]) -> bool:
    ""


    byte = _intero(voce.get("byte_patch"))
    quanti = _intero(voce.get("non_tracciati"))
    if ("byte_patch" in voce and byte is None) or ("non_tracciati" in voce and quanti is None):
        return False
    if byte is not None:
        try:
            trovati = patch.stat().st_size if patch.is_file() else 0
        except OSError:
            return False
        if trovati != byte:
            return False
    return quanti is None or quanti == len(non_tracciati)


def riassunto_lettura(lettura: dict) -> str:
    ""
    if lettura["errore"]:
        return F("worktree nell'archivio: ", "worktrees in the archive: ") + lettura["errore"]
    a = lettura["alberi"]
    return F(
        f"worktree nell'archivio: {len(a)} alberi nell'indice · con patch {sum(1 for x in a if x['patch'])} · "
        f"non tracciati {sum(len(x['non_tracciati']) for x in a)} · incompleti {sum(1 for x in a if not x['completo'])} "
        f"· impronta che non torna {sum(1 for x in a if not x['impronta_giusta'])} · cartelle senza voce "
        f"{len(lettura['senza_voce'])} · pezzi che non tornano {sum(1 for x in a if not x['pezzi_giusti'])} · "
        f"alberi con file fuori dai tetti {sum(1 for x in a if x['fuori_dai_tetti'])}",
        f"worktrees in the archive: {len(a)} trees in the index · with patch {sum(1 for x in a if x['patch'])} · "
        f"untracked {sum(len(x['non_tracciati']) for x in a)} · incomplete {sum(1 for x in a if not x['completo'])} "
        f"· fingerprint that does not match {sum(1 for x in a if not x['impronta_giusta'])} · folders without an entry "
        f"{len(lettura['senza_voce'])} · pieces that do not match {sum(1 for x in a if not x['pezzi_giusti'])} · "
        f"trees with files outside the caps {sum(1 for x in a if x['fuori_dai_tetti'])}",
    )


def lettura_in_ordine(lettura: dict) -> bool:
    ""


    return (
        not lettura["errore"]
        and all(
            x["completo"] and x["impronta_giusta"] and x["pezzi_giusti"] for x in lettura["alberi"]
        )
        and not lettura["senza_voce"]
    )


def _repo_principale() -> Path | None:
    ""
    try:
        pr = _git(
            Path(__file__).resolve().parent,
            "rev-parse",
            "--path-format=absolute",
            "--git-common-dir",
        )
    except (OSError, subprocess.SubprocessError):
        return None
    d = pr.stdout.decode(errors="surrogateescape").strip()
    return Path(d).parent if pr.returncode == 0 and d else None


def main(argv: list[str] | None = None) -> int:
    ""






    import argparse

    ap = argparse.ArgumentParser(prog="sb_backup_worktree.py", description=main.__doc__)
    ap.add_argument(
        "--conta",
        action="store_true",
        help=F("misura a secco, non copia niente", "dry-run measurement, copies nothing"),
    )
    ap.add_argument(
        "--repo",
        default=None,
        help=F(
            "il repo (di base quello di questo file)", "the repo (default the one of this file)"
        ),
    )
    ap.add_argument(
        "--leggi",
        default=None,
        metavar="CARTELLA",
        help=F("l'indice di un archivio estratto", "the index of an extracted archive"),
    )
    ap.add_argument(
        "--percorsi",
        action="store_true",
        help=F("con --leggi: anche percorsi e HEAD", "with --leggi: also paths and HEAD"),
    )
    a = ap.parse_args(argv)
    if a.leggi:
        lettura = leggi(Path(a.leggi))
        print(riassunto_lettura(lettura))
        if a.percorsi:
            for x in lettura["alberi"]:
                print(
                    F(
                        f"  {x['percorso']} · HEAD {x['head'][:12]} · patch {'si' if x['patch'] else 'no'} · "
                        f"non tracciati {len(x['non_tracciati'])}",
                        f"  {x['percorso']} · HEAD {x['head'][:12]} · patch {'yes' if x['patch'] else 'no'} · "
                        f"untracked {len(x['non_tracciati'])}",
                    )
                    + ("" if x["completo"] else F(" · INCOMPLETO", " · INCOMPLETE"))
                    + (
                        ""
                        if x["impronta_giusta"]
                        else F(" · IMPRONTA CHE NON TORNA", " · FINGERPRINT DOES NOT MATCH")
                    )
                    + (
                        ""
                        if x["pezzi_giusti"]
                        else F(" · PEZZI CHE NON TORNANO", " · PIECES DO NOT MATCH")
                    )
                    + (
                        F(
                            f" · {x['fuori_dai_tetti']} fuori dai tetti",
                            f" · {x['fuori_dai_tetti']} outside the caps",
                        )
                        if x["fuori_dai_tetti"]
                        else ""
                    )
                )
            for s in lettura["senza_voce"]:
                print(
                    F(
                        f"  cartella senza voce nell'indice: {s}",
                        f"  folder without an entry in the index: {s}",
                    )
                )
        return 0 if lettura_in_ordine(lettura) else 1
    if not a.conta:
        ap.print_help()
        return 2
    repo = Path(a.repo) if a.repo else _repo_principale()
    if repo is None:
        print(F("non trovo il repo: passa --repo", "repo not found: pass --repo"))
        return 2
    inizio = time.monotonic()
    _, c = raccogli(repo, None)
    durata = time.monotonic() - inizio
    if c.get("errore") or c.get("spento"):
        print(
            F("conta: non ho potuto guardare (", "count: could not check (")
            + (c.get("errore") or SPENTO + "=1")
            + ")"
        )
        return 0
    mb = 1024**2
    print(
        F(
            f"alberi secondari {c['alberi']} · letti {c['letti']} · mancanti {c['mancanti']} · non letti "
            f"{c['non_letti']}",
            f"secondary trees {c['alberi']} · read {c['letti']} · missing {c['mancanti']} · not read "
            f"{c['non_letti']}",
        )
    )
    print(
        F(
            f"con lavoro non committato {c['con_lavoro']} · patch {c['patch']} ({c['byte_patch'] / mb:.1f} MB) · "
            f"non tracciati sotto il tetto {c['non_tracciati']} ({c['byte'] / mb:.1f} MB)",
            f"with uncommitted work {c['con_lavoro']} · patches {c['patch']} ({c['byte_patch'] / mb:.1f} MB) · "
            f"untracked under the cap {c['non_tracciati']} ({c['byte'] / mb:.1f} MB)",
        )
    )
    print(
        F(
            f"oltre i tetti {c['oltre_il_tetto']} file e {c['patch_oltre_il_tetto']} patch · con l'aria di segreti {c['segreti_fuori']} file · "
            f"in tutto {(c['byte_patch'] + c['byte']) / mb:.1f} MB prima della compressione",
            f"over the caps {c['oltre_il_tetto']} files and {c['patch_oltre_il_tetto']} patches · secret-looking {c['segreti_fuori']} files · "
            f"in all {(c['byte_patch'] + c['byte']) / mb:.1f} MB before compression",
        )
    )
    print(
        F(
            f"non tracciati che non sono file (collegamenti) lasciati fuori {c['non_file_fuori']} · cartelle non "
            f"tracciate lasciate fuori intere (repo annidati) {c['cartelle_fuori']} · alberi con "
            f"l'impronta di un altro, entrati con un'impronta piu' lunga {c['impronte_doppie']}",
            f"untracked items that are not files (links) left out {c['non_file_fuori']} · untracked "
            f"folders left out whole (nested repos) {c['cartelle_fuori']} · trees with "
            f"another tree's fingerprint, taken with a longer fingerprint {c['impronte_doppie']}",
        )
    )
    print(
        F(
            f"alberi senza cambi da piu' di {GIORNI_FERMO} giorni {c['fermi']} (si copiano per ultimi)",
            f"trees with no changes for more than {GIORNI_FERMO} days {c['fermi']} (copied last)",
        )
    )
    print(f"durata {durata:.1f} s")
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
