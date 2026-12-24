""

































































from __future__ import annotations

import contextlib
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sb_backup_worktree as wt  # noqa: E402




_MOTORE = str(Path(__file__).resolve().parent.parent / "secondbrain")
if _MOTORE not in sys.path:
    sys.path.append(_MOTORE)
from sb_lingua import F  # noqa: E402

PREFISSO = "repo-progetti"
INDICE = "progetti-indice.json"
SPENTO = "SB_BACKUP_SENZA_PROGETTI"
CARTELLA_WORKTREES = ".worktrees"


TETTO_GIRO = 2 * 1024**3

TEMPO_BUNDLE_S = 1800

MAI = ("refs/salvati/", "refs/original/", "refs/stash")

COPIA_DI_BUILD = re.compile(r"^\.next-")

FUORI_DAL_BUNDLE = "fuori-dal-bundle.txt"



TAG_DI_VERSIONE = re.compile(r"^(?:[a-z]+-)*v?\d+(?:\.\d+)+(?:[-.+][0-9A-Za-z.]+)*$")

COMANDI = F(
    "Comandi per rimettere i repo (DOVE e' una cartella vuota dove rimetterli; le righe con # sono commenti):",
    "Commands to restore the repos (DOVE is an empty folder to restore them into; lines starting with # are comments):",
)


def trova_repo(base: Path, escludi: frozenset[str] = frozenset()) -> list[Path]:
    ""

    out: list[Path] = []

    def voci(p: Path) -> list[str]:
        try:
            return sorted(os.listdir(p))
        except OSError:
            return []

    def e_repo(p: Path) -> bool:
        return not p.is_symlink() and (p / ".git").is_dir()

    for a in voci(base):
        pa = base / a
        if pa.is_symlink() or not pa.is_dir():
            continue
        if a == CARTELLA_WORKTREES:
            for r in voci(pa):
                pr = pa / r

                if r in escludi or r.startswith(".") or pr.is_symlink() or not pr.is_dir():
                    continue
                out += [pr / c for c in voci(pr) if e_repo(pr / c)]
            continue
        if a.startswith(".") or a in escludi:
            continue
        if e_repo(pa):
            out.append(pa)
            continue
        out += [pa / b for b in voci(pa) if not b.startswith(".") and e_repo(pa / b)]
    return out


def wt_dentro(p: Path, base: Path) -> bool:
    ""
    try:
        Path(os.path.realpath(p)).relative_to(os.path.realpath(base))
        return True
    except ValueError:
        return False


def _testo(repo: Path, *a: str) -> str:
    pr = wt._git(repo, *a)
    if pr.returncode != 0:
        raise OSError("git " + a[0])
    return pr.stdout.decode(errors="surrogateescape")


def _git_stdin(repo: Path, righe: list[str], *a: str) -> subprocess.CompletedProcess:
    ""
    return subprocess.run(
        ["git", "-C", str(repo), *a],
        input=("\n".join(righe) + "\n").encode(errors="surrogateescape"),
        capture_output=True,
        env=wt._env(),
        timeout=wt.TEMPO_GIT_S * 5,
        check=False,
    )


def senza_credenziali(url: str) -> str:
    ""
    try:
        s = urlsplit(url)
    except ValueError:
        return ""
    if s.scheme and s.hostname:
        host = s.hostname + (f":{s.port}" if s.port else "")
        return urlunsplit((s.scheme, host, s.path, "", ""))

    return url.split("@", 1)[-1] if "@" in url.split(":", 1)[0] else url


def _ramo_di_base(repo: Path, refs: set[str], remoto: str) -> str | None:
    ""

    pr = wt._git(repo, "symbolic-ref", "-q", f"refs/remotes/{remoto}/HEAD")
    candidati = [pr.stdout.decode(errors="replace").strip()] if pr.returncode == 0 else []
    candidati += [f"refs/remotes/{remoto}/main", f"refs/remotes/{remoto}/master"]
    for c in candidati:
        if c and c in refs:
            return c
    return None


def tag_di_base(repo: Path, tag: list[str]) -> tuple[list[str], list[str]]:
    ""


    pr = wt._git(repo, "config", "user.email")
    io = pr.stdout.decode(errors="replace").strip().lower() if pr.returncode == 0 else ""
    chi: dict[str, set[str]] = {}
    formato = "%(refname)%00%(taggeremail)%00%(*authoremail)%00%(*committeremail)%00%(authoremail)%00%(committeremail)"
    for riga in _testo(repo, "for-each-ref", f"--format={formato}", "refs/tags").split("\n"):
        nome, *email = riga.split("\0")
        if nome:
            chi[nome] = {e.strip().strip("<>").lower() for e in email if e.strip()}
    base: list[str] = []
    positivi: list[str] = []
    for t in tag:
        nostro = bool(io) and io in chi.get(t, set())
        di_versione = TAG_DI_VERSIONE.match(t[len("refs/tags/") :]) is not None
        (base if di_versione and not nostro else positivi).append(t)
    return base, positivi


def leggi_repo(repo: Path) -> dict:
    ""

    ids: dict[str, str] = {}
    for riga in _testo(repo, "for-each-ref", "--format=%(objectname) %(refname)").split("\n"):
        oid, _, nome = riga.partition(" ")
        if nome:
            ids[nome] = oid
    refs = list(ids)
    remoti = {}
    for nome in [x for x in _testo(repo, "remote").split("\n") if x]:
        pr = wt._git(repo, "remote", "get-url", nome)
        remoti[nome] = (
            senza_credenziali(pr.stdout.decode(errors="replace").strip())
            if pr.returncode == 0
            else ""
        )
    configurati = tuple(f"refs/remotes/{r}/" for r in remoti)
    tag = [r for r in refs if r.startswith("refs/tags/")]

    dentro = [r for r in refs if not r.startswith(MAI) and not r.startswith(configurati)]
    head = wt._git(repo, "rev-parse", "--verify", "-q", "HEAD").returncode == 0
    args = dentro + (["HEAD"] if head else [])
    insieme = set(refs)
    ancore: dict[str, str] = {}
    for r in sorted(remoti):
        a = _ramo_di_base(repo, insieme, r)
        if a:
            ancore[r] = a

    coperti = dentro + (["HEAD"] if head else [])
    if ancore:
        modo = "differenziale"
        coperti += list(ancore.values())
        args = args + ["--not", *ancore.values()]
    elif remoti and tag:
        modo = "sopra-i-tag"

        base, _positivi = tag_di_base(repo, tag)
        fuori = set(base)
        args = [r for r in args if r not in fuori] + (["--not", *base] if base else [])
    else:
        modo = "intero"
    ramo = wt._git(repo, "symbolic-ref", "-q", "HEAD")
    return {
        "remoti": remoti,
        "ancore": {r: a[len(f"refs/remotes/{r}/") :] for r, a in ancore.items()},
        "modo": modo,
        "argomenti": args,
        "coperti": coperti,
        "riferimenti": len(dentro),
        "salvati_fuori": sum(1 for r in refs if r.startswith(("refs/salvati/", "refs/original/"))),
        "ramo": ramo.stdout.decode(errors="replace").strip() if ramo.returncode == 0 else "",
        "head": _testo(repo, "rev-parse", "HEAD").strip() if head else "",

        "voluti": {r: ids[r] for r in dentro},
    }


def conta_commit(repo: Path, args: list[str]) -> int:
    ""
    if not [a for a in args if not a.startswith("--")]:
        return 0
    pr = wt._git(repo, "rev-list", "--count", *args)
    if pr.returncode != 0:
        raise OSError("git rev-list --count")
    return int(pr.stdout.decode().strip() or 0)


def peso_oggetti(repo: Path, args: list[str]) -> int:
    ""

    env = wt._env()

    lista = subprocess.Popen(
        ["git", "-C", str(repo), "rev-list", "--objects", "--no-object-names", *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=env,
    )
    try:
        pr = subprocess.run(
            ["git", "-C", str(repo), "cat-file", "--batch-check=%(objectsize:disk)"],
            stdin=lista.stdout,
            capture_output=True,
            env=env,
            timeout=wt.TEMPO_GIT_S * 5,
            check=False,
        )
    finally:
        if lista.stdout is not None:
            lista.stdout.close()
        try:
            lista.wait(timeout=wt.TEMPO_GIT_S)
        except subprocess.TimeoutExpired:
            lista.kill()
            lista.wait()
    tot = 0
    for r in pr.stdout.decode(errors="replace").split("\n"):
        r = r.strip()
        if r.isdigit():
            tot += int(r)
    return tot


def teste_del_bundle(repo: Path, bundle: Path) -> dict[str, str]:
    ""


    pr = wt._git(repo, "bundle", "list-heads", str(bundle))
    if pr.returncode != 0:
        raise OSError("git bundle list-heads")
    out: dict[str, str] = {}
    for riga in pr.stdout.decode(errors="surrogateescape").split("\n"):
        oid, _, nome = riga.strip().partition(" ")
        if nome:
            out[nome] = oid
    return out


def _sotto_bundle(rif: str) -> str:
    ""
    return "refs/bundle/" + rif[len("refs/") :] if rif.startswith("refs/") else "refs/bundle/" + rif


def _bundle(cwd: Path, args: list[str], dest: Path) -> bool:
    pr = subprocess.run(
        ["git", "-C", str(cwd), "bundle", "create", str(dest), *args],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        env=wt._env(),
        timeout=TEMPO_BUNDLE_S,
        check=False,
    )
    return pr.returncode == 0 and dest.is_file()


def _stash_voci(repo: Path) -> list[str]:
    ""
    pr = wt._git(repo, "reflog", "show", "--format=%H", "refs/stash", "--")
    if pr.returncode != 0:
        return []
    return [x for x in pr.stdout.decode().split("\n") if x]


def _patch_stash(repo: Path, voce: str, dest: Path | None) -> tuple[int, int]:
    ""


    pezzi: list[tuple[list[str], list[str]]] = [([], [f"{voce}^1", voce])]
    if wt._git(repo, "rev-parse", "--verify", "-q", f"{voce}^3").returncode == 0:
        pezzi.append((["--root", "--no-commit-id"], [f"{voce}^3"]))
    segreti = 0
    peso = 0
    with contextlib.ExitStack() as pila:
        uscita = pila.enter_context(open(dest, "wb")) if dest is not None else None
        for opz, alberi in pezzi:
            base = ["diff-tree", "-r", "--no-renames", *opz]
            nomi = wt._git(repo, *base, "--name-only", "-z", *alberi)
            if nomi.returncode != 0:
                raise OSError("git diff-tree --name-only")
            fuori = [
                n
                for n in nomi.stdout.decode(errors="surrogateescape").split("\0")
                if n and wt.aria_di_segreto(n)
            ]
            segreti += len(fuori)
            pr = wt._git(
                repo,
                *base,
                "-p",
                "--binary",
                *alberi,
                "--",
                ".",
                *[":(exclude,literal)" + n for n in fuori],
            )
            if pr.returncode != 0:
                raise OSError("git diff-tree")
            peso += len(pr.stdout)
            if uscita is not None:
                uscita.write(pr.stdout)
    return peso, segreti


def _base_scoperta(repo: Path, base: str, coperti: list[str]) -> bool:
    ""
    pr = _git_stdin(repo, [base, *("^" + c for c in coperti)], "rev-list", "-n", "1", "--stdin")
    if pr.returncode != 0:
        raise OSError("git rev-list")
    return bool(pr.stdout.strip())


def _pacco_base(repo: Path, base: str, coperti: list[str], dest: Path | None) -> tuple[int, bool]:
    ""

    lista = _git_stdin(
        repo, [base, *("^" + c for c in coperti)], "rev-list", "--objects", "--stdin"
    )
    if lista.returncode != 0:
        raise OSError("git rev-list --objects")
    ids: list[str] = []
    for riga in lista.stdout.decode(errors="surrogateescape").split("\n"):
        if not riga:
            continue
        oid, _, nome = riga.partition(" ")
        if nome and wt.aria_di_segreto(nome):
            return 0, False
        ids.append(oid)
    pr = _git_stdin(repo, ids, "pack-objects", "--stdout", "-q")
    if pr.returncode != 0:
        raise OSError("git pack-objects")
    if dest is not None:
        dest.write_bytes(pr.stdout)
    return len(pr.stdout), True


def _conti_vuoti() -> dict:
    return {
        "repo": 0,
        "letti": 0,
        "non_letti": 0,
        "senza_remoto": 0,
        "con_bundle": 0,
        "commit": 0,
        "byte_bundle": 0,
        "bundle_non_riusciti": 0,
        "salvati_fuori": 0,
        "stash_patch": 0,
        "byte_stash": 0,
        "stash_pacchi": 0,
        "byte_pacchi": 0,
        "stash_basi_con_segreti": 0,
        "stash_non_letti": 0,
        "alberi": 0,
        "alberi_mancanti": 0,
        "con_lavoro": 0,
        "head_staccate": 0,
        "patch": 0,
        "byte_patch": 0,
        "patch_oltre_il_tetto": 0,
        "non_tracciati": 0,
        "byte": 0,
        "segreti_fuori": 0,
        "oltre_il_tetto": 0,
        "non_file_fuori": 0,
        "cartelle_fuori": 0,
        "dipendenze_fuori": 0,
    }


def _stash(
    repo: Path, h: str, info: dict, cartella_tmp: Path | None, conti: dict, riga: dict
) -> tuple[list[tuple[str, Path]], list[dict]]:
    ""
    out: list[tuple[str, Path]] = []
    voci: list[dict] = []
    try:
        stash = _stash_voci(repo)
    except (OSError, subprocess.SubprocessError):
        stash = []
    for i, s in enumerate(stash, start=1):
        dest = None if cartella_tmp is None else cartella_tmp / f"{PREFISSO}-{h}-stash-{i}.patch"
        try:
            peso, segreti = _patch_stash(repo, s, dest)
            base = _testo(repo, "rev-parse", f"{s}^1").strip()
            scoperta = _base_scoperta(repo, base, info["coperti"])
        except (OSError, subprocess.SubprocessError):
            conti["stash_non_letti"] += 1
            continue
        conti["segreti_fuori"] += segreti
        conti["stash_patch"] += 1
        conti["byte_stash"] += peso
        riga["stash"] += 1
        riga["byte_stash"] += peso
        voce = {"patch": f"stash-{i}.patch", "base": base}
        if dest is not None:
            out.append((f"{PREFISSO}/{h}/stash-{i}.patch", dest))
        if scoperta:
            pacco = (
                None if cartella_tmp is None else cartella_tmp / f"{PREFISSO}-{h}-stash-{i}.pack"
            )
            try:
                byte, scritto = _pacco_base(repo, base, info["coperti"], pacco)
            except (OSError, subprocess.SubprocessError):
                conti["stash_non_letti"] += 1
                voce["base_fuori"] = F(
                    "il pacco della base non si e' potuto scrivere",
                    "the base pack could not be written",
                )
            else:
                if scritto:
                    conti["stash_pacchi"] += 1
                    conti["byte_pacchi"] += byte
                    riga["byte_stash"] += byte
                    voce["pacco"] = f"stash-{i}.pack"
                    if pacco is not None:
                        out.append((f"{PREFISSO}/{h}/stash-{i}.pack", pacco))
                else:
                    conti["stash_basi_con_segreti"] += 1
                    voce["base_fuori"] = F(
                        "un file della base ha un nome da segreto: la patch resta senza la sua base",
                        "a file in the base has a secret-looking name: the patch stays without its base",
                    )
        voci.append(voce)
    return out, voci


def raccogli(
    base: Path,
    cartella_tmp: Path | None,
    *,
    escludi: frozenset[str] = frozenset(),
    escludi_dir: frozenset[str] = frozenset(),
    al_passo=None,
    righe: list[dict] | None = None,
) -> tuple[list[tuple[str, Path]], dict]:
    ""



    conti = _conti_vuoti()
    if os.environ.get(SPENTO) == "1":
        return [], {"spento": True}
    passo = al_passo or (lambda: None)
    out: list[tuple[str, Path]] = []
    indice: dict[str, dict] = {}
    alberi_da_leggere: list[tuple[Path, str, dict]] = []

    ancore_di: dict[str, list[str]] = {}
    for repo in trova_repo(base, escludi):
        passo()
        conti["repo"] += 1
        h = wt.impronta(str(repo))
        try:
            info = leggi_repo(repo)
            n = conta_commit(repo, info["argomenti"])
        except (OSError, ValueError, subprocess.SubprocessError):
            conti["non_letti"] += 1
            continue
        conti["letti"] += 1
        conti["salvati_fuori"] += info["salvati_fuori"]
        if not info["remoti"]:
            conti["senza_remoto"] += 1
        voce = {
            "percorso": str(repo),
            "tipo": "repo",
            "remoti": info["remoti"],
            "ancore": info["ancore"],
            "ramo": info["ramo"],
            "head": info["head"],
            "modo": info["modo"],
            "commit": n,
            "salvati_fuori": info["salvati_fuori"],
        }
        riga = {
            "tipo": "repo",
            "nome": os.path.relpath(repo, base),
            "modo": info["modo"],
            "commit": n,
            "byte": 0,
            "stash": 0,
            "byte_stash": 0,
        }


        teste: dict[str, str] = {}
        if n:
            passo()
            if cartella_tmp is None:
                try:
                    riga["byte"] = peso_oggetti(repo, info["argomenti"])
                except (OSError, subprocess.SubprocessError):
                    riga["byte"] = 0
            else:
                dest = cartella_tmp / f"{PREFISSO}-{h}.bundle"
                try:
                    fatto = _bundle(repo, info["argomenti"], dest)
                    teste = teste_del_bundle(repo, dest) if fatto else {}
                except (OSError, subprocess.SubprocessError):
                    fatto = False
                if fatto:
                    riga["byte"] = dest.stat().st_size
                    out.append((f"{PREFISSO}/{h}/repo.bundle", dest))
                    voce["bundle"] = "repo.bundle"
                    voce["head_nel_bundle"] = "HEAD" in teste
                else:
                    conti["bundle_non_riusciti"] += 1
                    voce["bundle_non_riuscito"] = True
            if riga["byte"]:
                conti["con_bundle"] += 1
                conti["commit"] += n
                conti["byte_bundle"] += riga["byte"]
        if cartella_tmp is not None and not voce.get("bundle_non_riuscito"):
            fuori = {r: i for r, i in info["voluti"].items() if r not in teste}
            if fuori:
                voce["fuori_dal_bundle"] = fuori
                f = cartella_tmp / f"{PREFISSO}-{h}-fuori.txt"
                f.write_text(
                    "".join(f"update {_sotto_bundle(r)} {i}\n" for r, i in sorted(fuori.items()))
                )
                out.append((f"{PREFISSO}/{h}/{FUORI_DAL_BUNDLE}", f))
        passo()
        presi_stash, voci_stash = _stash(repo, h, info, cartella_tmp, conti, riga)
        out += presi_stash
        voce["stash"] = voci_stash
        indice[h] = voce
        if righe is not None:
            righe.append(riga)

        alberi_da_leggere.append((repo, h, {"percorso": str(repo), "principale": True}))
        ancore_di[h] = [f"refs/remotes/{r}/{a}" for r, a in info["ancore"].items()]
        try:
            elenco = wt.alberi(repo)
        except (OSError, subprocess.SubprocessError):
            elenco = []
        principale = os.path.realpath(str(repo))
        for v in elenco:
            if v["principale"] or v["nudo"] or os.path.realpath(v["percorso"]) == principale:
                continue
            conti["alberi"] += 1
            p = Path(v["percorso"])
            if v["potabile"] or not p.is_dir():
                conti["alberi_mancanti"] += 1
                continue
            alberi_da_leggere.append((p, h, v))
    letti: list[tuple[Path, str, dict, dict]] = []
    for p, h_repo, v in alberi_da_leggere:
        passo()
        try:
            lettura = wt._leggi_albero(p)
        except (OSError, subprocess.SubprocessError):
            conti["non_letti"] += 1
            continue
        tieni = []
        for rel, s in lettura["non_tracciati"]:
            parti = rel.rstrip("/").split("/")
            if any(x in escludi_dir or COPIA_DI_BUILD.match(x) for x in parti):
                conti["dipendenze_fuori"] += 1
                continue
            tieni.append((rel, s))
        lettura["non_tracciati"] = tieni
        letti.append((p, h_repo, v, lettura))
    letti.sort(key=lambda x: -x[3]["ultimo"])
    giro = 0
    for p, h_repo, v, lettura in letti:
        passo()
        principale = bool(v.get("principale"))
        h = h_repo if principale else wt.impronta(str(p))
        if not principale and h in indice:
            h = wt._impronta_libera(str(p), set(indice)) or h
        try:
            presi, c, giro = wt._un_albero(
                p, h, cartella_tmp, giro, lettura, prefisso=PREFISSO, tetto_giro=TETTO_GIRO
            )
        except (OSError, subprocess.SubprocessError):
            conti["non_letti"] += 1
            continue
        for k, n in c.items():
            conti[k] = conti.get(k, 0) + n
        if righe is not None and (
            c["byte_patch"] or c["byte"] or c["oltre_il_tetto"] or c["patch_oltre_il_tetto"]
        ):
            righe.append(
                {
                    "tipo": "albero",
                    "nome": os.path.relpath(os.path.realpath(p), os.path.realpath(base))
                    if wt_dentro(p, base)
                    else str(p),
                    "byte_patch": c["byte_patch"],
                    "byte": c["byte"],
                    "oltre": c["oltre_il_tetto"] + c["patch_oltre_il_tetto"],
                }
            )
        voce = indice.get(h) if principale else None
        head_bundle = False
        n_staccata = 0
        head_fallito = False
        if not principale and not v.get("ramo") and v.get("head"):



            args = ["HEAD", "--not", *ancore_di.get(h_repo, []), "--branches", "--tags"]
            try:
                n_staccata = conta_commit(p, args)
            except (OSError, ValueError, subprocess.SubprocessError):
                n_staccata = 0
            if n_staccata:
                conti["head_staccate"] += 1
                if cartella_tmp is not None:
                    dest = cartella_tmp / f"{PREFISSO}-{h}-head.bundle"
                    try:
                        head_bundle = _bundle(p, args, dest)
                    except (OSError, subprocess.SubprocessError):
                        head_bundle = False
                    if head_bundle:
                        presi.append((f"{PREFISSO}/{h}/head.bundle", dest))
                        conti["byte_bundle"] += dest.stat().st_size
                    else:
                        conti["bundle_non_riusciti"] += 1
                        head_fallito = True

                if not head_fallito:
                    conti["commit"] += n_staccata
        if not presi and not principale and not head_fallito:
            continue
        if presi:
            conti["con_lavoro"] += 1
            out += presi
        dati = {
            "byte_patch": c["byte_patch"],
            "non_tracciati": c["non_tracciati"],
            "fuori_dai_tetti": c["oltre_il_tetto"] + c["patch_oltre_il_tetto"],
        }
        if voce is not None:
            voce.update(dati)
        else:
            indice[h] = {
                "percorso": str(p),
                "tipo": "albero",
                "repo": h_repo,
                "ramo": v.get("ramo", ""),
                "head": v.get("head", ""),
                **({"bundle": "head.bundle"} if head_bundle else {}),
                **({"commit": n_staccata} if n_staccata else {}),
                **({"bundle_non_riuscito": True} if head_fallito else {}),
                **dati,
            }
    if indice and cartella_tmp is not None:
        (cartella_tmp / INDICE).write_text(
            json.dumps(indice, ensure_ascii=False, indent=1, sort_keys=True)
        )
        out.append((f"{PREFISSO}/{INDICE}", cartella_tmp / INDICE))
    return out, conti


def leggi(cartella: Path) -> dict:
    ""


    radice = cartella / PREFISSO
    try:
        indice = json.loads((radice / INDICE).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {"errore": type(e).__name__, "voci": []}
    voci = []
    for h, v in sorted(indice.items(), key=lambda kv: kv[1].get("percorso", "")):
        d = radice / h
        stash = [
            {
                **s,
                "patch_presente": (d / str(s.get("patch", ""))).is_file(),
                "pacco_presente": bool(s.get("pacco")) and (d / str(s["pacco"])).is_file(),
            }
            for s in (v.get("stash") or [])
            if isinstance(s, dict)
        ]
        voci.append(
            {
                **v,
                "impronta": h,
                "cartella": str(d),
                "bundle_presente": bool(v.get("bundle")) and (d / v["bundle"]).is_file(),
                "fuori_presente": (d / FUORI_DAL_BUNDLE).is_file(),
                "patch_presente": (d / "non-committato.patch").is_file(),
                "stash": stash,
                "stash_presenti": sum(1 for s in stash if s["patch_presente"]),
                "non_tracciati_presenti": sum(
                    1 for p in (d / "non-tracciati").rglob("*") if p.is_file()
                )
                if (d / "non-tracciati").is_dir()
                else 0,
            }
        )
    return {"voci": voci}


def manca_in(v: dict) -> tuple[bool, int]:
    ""


    manca = (
        (bool(v.get("bundle")) and not v["bundle_presente"])
        or (bool(v.get("fuori_dal_bundle")) and not v["fuori_presente"])
        or any(
            not s["patch_presente"] or bool(s.get("pacco") and not s["pacco_presente"])
            for s in v["stash"]
        )
    )
    senza_bundle = int(v.get("commit") or 0) if not v["bundle_presente"] else 0
    return manca, senza_bundle


def mancanti(lettura: dict) -> tuple[int, int]:
    ""

    voci = commit = 0
    for v in lettura.get("voci") or []:
        manca, senza_bundle = manca_in(v)
        voci += bool(manca or senza_bundle)
        commit += senza_bundle
    return voci, commit


def _nome_rimesso(v: dict) -> str:
    ""

    nome = re.sub(r"[^A-Za-z0-9._-]", "-", Path(str(v.get("percorso") or "repo")).name) or "repo"
    return f"{nome}-{str(v.get('impronta', ''))[:6]}"


def comandi(lettura: dict) -> list[str]:
    ""








    q = shlex.quote
    voci = lettura.get("voci") or []
    per_h = {v["impronta"]: v for v in voci}
    righe: list[str] = []

    def dove(nome: str) -> str:
        return '"$DOVE"/' + q(nome)

    def verifica(r: str, bundle: str, percorso) -> None:
        ""

        manca = F(
            f"MANCA: il bundle di {percorso} chiede i commit elencati qui sopra, i suoi commit non tornano",
            f"MISSING: the bundle for {percorso} needs the commits listed above, so its commits cannot be restored",
        )
        righe.append(f"git -C {r} bundle verify {bundle} >/dev/null || echo {q(manca)}")

    def lavoro(r: str, w: str, head: str, v: dict) -> None:
        cart = Path(v["cartella"])
        nt = cart / "non-tracciati"
        if not (v["patch_presente"] or v["non_tracciati_presenti"]) or not head:
            return
        righe.append(f"git -C {r} worktree add -q --detach {w} {q(head)}")
        if v["patch_presente"]:
            righe.append(f"git -C {w} apply {q(str(cart / 'non-committato.patch'))}")
        if v["non_tracciati_presenti"]:
            righe.append(f"cp -R {q(str(nt))}/. {w}/")

    for v in voci:
        if v.get("tipo") != "repo":
            continue
        cart = Path(v["cartella"])
        nome = _nome_rimesso(v)
        r = dove(nome)
        righe.append(f"# {v.get('percorso')} (modo {v.get('modo')})")
        remoti = {k: u for k, u in (v.get("remoti") or {}).items() if u}
        if v.get("modo") == "intero" or not remoti:
            righe.append(f"git init -q {r}")
        else:
            primo = "origin" if "origin" in remoti else sorted(remoti)[0]
            righe.append(f"git clone -q -o {q(primo)} {q(remoti[primo])} {r}")
            for k in sorted(remoti):
                if k != primo:
                    righe.append(f"git -C {r} remote add {q(k)} {q(remoti[k])}")

                    if k in (v.get("ancore") or {}):
                        righe.append(f"git -C {r} fetch -q {q(k)}")
        if v["bundle_presente"]:
            b = q(str(cart / v["bundle"]))
            verifica(r, b, v.get("percorso"))
            righe.append(f"git -C {r} fetch -q {b} '+refs/*:refs/bundle/*'")
        if v["bundle_presente"] and v.get("head_nel_bundle"):
            righe.append(f"git -C {r} fetch -q {q(str(cart / v['bundle']))} HEAD:refs/bundle/HEAD")
        elif v.get("head") and not v.get("bundle_non_riuscito"):

            righe.append(f"git -C {r} update-ref refs/bundle/HEAD {q(str(v['head']))}")
        if v.get("fuori_presente"):




            f = q(str(cart / FUORI_DAL_BUNDLE))
            righe.append(
                F(
                    f"git -C {r} update-ref --stdin --batch-updates < {f}  # con un git che non conosce "
                    "--batch-updates si lancia la stessa riga senza l'opzione",
                    f"git -C {r} update-ref --stdin --batch-updates < {f}  # with a git that does not know "
                    "--batch-updates, run the same line without the option",
                )
            )
        for s in v["stash"]:
            if not s["patch_presente"] or not s.get("base"):
                continue


            m = re.fullmatch(r"stash-(\d+)\.patch", str(s.get("patch") or ""))
            i = int(m.group(1)) if m else 0
            if s.get("base_fuori") and not s["pacco_presente"]:

                righe.append(
                    F(
                        f"# stash-{i}: la base {s['base'][:12]} non c'e' ({s['base_fuori']}); la patch e' "
                        f"{cart / s['patch']}",
                        f"# stash-{i}: the base {s['base'][:12]} is missing ({s['base_fuori']}); the patch is "
                        f"{cart / s['patch']}",
                    )
                )
                continue
            if s["pacco_presente"]:
                righe.append(f"git -C {r} index-pack --stdin < {q(str(cart / s['pacco']))}")
            w = dove(f"{nome}-stash-{i}")
            righe.append(f"git -C {r} worktree add -q --detach {w} {q(s['base'])}")
            righe.append(f"git -C {w} apply {q(str(cart / s['patch']))}")
        lavoro(r, dove(f"{nome}-lavoro"), str(v.get("head") or ""), v)
    for v in voci:
        if v.get("tipo") != "albero" or v.get("repo") not in per_h:
            continue
        r = dove(_nome_rimesso(per_h[v["repo"]]))
        righe.append(
            F(f"# copia di lavoro {v.get('percorso')}", f"# working copy {v.get('percorso')}")
        )
        if v["bundle_presente"]:
            b = q(str(Path(v["cartella"]) / v["bundle"]))
            verifica(r, b, v.get("percorso"))
            righe.append(f"git -C {r} fetch -q {b} HEAD:refs/bundle/staccata-{v['impronta']}")
        lavoro(r, dove(_nome_rimesso(v)), str(v.get("head") or ""), v)
    return righe


def _base_di_sempre() -> Path:
    ""

    qui = Path(__file__).resolve().parents[2]
    return qui.parents[2] if qui.parent.parent.name == CARTELLA_WORKTREES else qui.parent


def main(argv: list[str] | None = None) -> int:
    ""



    import argparse

    ap = argparse.ArgumentParser(prog="sb_backup_progetti.py", description=main.__doc__)
    ap.add_argument(
        "--conta",
        action="store_true",
        help=F("misura a secco, non copia niente", "dry-run measurement, copies nothing"),
    )
    ap.add_argument(
        "--base",
        default=None,
        help=F(
            "la cartella dei progetti (di base ~/Projects)",
            "the projects folder (default ~/Projects)",
        ),
    )
    ap.add_argument(
        "--escludi",
        action="append",
        default=None,
        help=F("nome di un repo da saltare (ripetibile)", "name of a repo to skip (repeatable)"),
    )
    ap.add_argument(
        "--leggi",
        default=None,
        metavar="CARTELLA",
        help=F(
            "l'indice di un archivio estratto: dove va ogni repo, che pezzi ci sono, i comandi per rimetterli",
            "the index of an extracted archive: where each repo goes, which pieces are there, the commands to restore them",
        ),
    )
    a = ap.parse_args(argv)
    if a.leggi:
        lettura = leggi(Path(a.leggi).resolve())
        if lettura.get("errore"):
            print(
                F(
                    f"indice dei repo dei progetti non letto ({lettura['errore']})",
                    f"project repos index not read ({lettura['errore']})",
                )
            )
            return 1
        mancanti = 0
        for v in lettura["voci"]:
            manca, senza_bundle = manca_in(v)
            if senza_bundle:
                print(
                    F(
                        f"MANCA: {senza_bundle} commit non nel backup ({v['percorso']})",
                        f"MISSING: {senza_bundle} commits not in the backup ({v['percorso']})",
                    )
                )
            mancanti += bool(manca or senza_bundle)
            remoti = ", ".join(f"{k} {u}" for k, u in (v.get("remoti") or {}).items()) or "-"
            print(
                F(
                    f"{v['percorso']} · {v.get('tipo')} · HEAD {str(v.get('head', ''))[:12]} · remoti {remoti} · "
                    f"bundle {'si' if v['bundle_presente'] else 'no'}{' MANCA' if manca else ''} · patch "
                    f"{'si' if v['patch_presente'] else 'no'} · stash {v['stash_presenti']} · non tracciati "
                    f"{v['non_tracciati_presenti']}",
                    f"{v['percorso']} · {v.get('tipo')} · HEAD {str(v.get('head', ''))[:12]} · remotes {remoti} · "
                    f"bundle {'yes' if v['bundle_presente'] else 'no'}{' MISSING' if manca else ''} · patch "
                    f"{'yes' if v['patch_presente'] else 'no'} · stash {v['stash_presenti']} · untracked "
                    f"{v['non_tracciati_presenti']}",
                )
            )
        print(COMANDI)
        for r in comandi(lettura):
            print(r)
        return 1 if mancanti else 0
    if not a.conta:
        ap.print_help()
        return 2
    base = Path(a.base) if a.base else _base_di_sempre()
    qui = Path(__file__).resolve().parents[2]
    repo_qui = qui.parent.name if qui.parent.parent.name == CARTELLA_WORKTREES else qui.name
    escludi = frozenset(a.escludi or [repo_qui])
    try:
        import sb_livelli

        escludi_dir = frozenset(sb_livelli.DIR_ESCLUSE)

    except Exception:  # noqa: BLE001
        escludi_dir = frozenset()
    righe: list[dict] = []
    inizio = time.monotonic()
    _, c = raccogli(base, None, escludi=escludi, escludi_dir=escludi_dir, righe=righe)
    durata = time.monotonic() - inizio
    if c.get("spento"):
        print(F(f"conta: spento ({SPENTO}=1)", f"count: off ({SPENTO}=1)"))
        return 0
    mb = 1024**2
    print(
        F(
            "repo (modo del bundle, commit, peso degli oggetti; voci dello stash e peso di patch e pacchi):",
            "repos (bundle mode, commits, object size; stash entries and size of patches and packs):",
        )
    )
    for r in sorted(
        (r for r in righe if r["tipo"] == "repo"), key=lambda r: -(r["byte"] + r["byte_stash"])
    ):
        if r["commit"] or r["stash"]:
            print(
                f"  {r['nome']:<48} {r['modo']:<13} {r['commit']:>6} commit {r['byte'] / mb:8.1f} MiB"
                + (f" · stash {r['stash']} ({r['byte_stash'] / mb:.1f} MiB)" if r["stash"] else "")
            )
    print(
        F(
            "copie di lavoro con lavoro o con file oltre i tetti (patch, non tracciati presi, file rimasti fuori):",
            "working copies with work or with files over the caps (patch, untracked files taken, files left out):",
        )
    )
    for r in sorted(
        (r for r in righe if r["tipo"] == "albero"), key=lambda r: -(r["byte_patch"] + r["byte"])
    ):
        print(
            F(
                f"  {r['nome']:<70} patch {r['byte_patch'] / mb:7.1f} MiB · non tracciati "
                f"{r['byte'] / mb:7.1f} MiB · fuori {r['oltre']}",
                f"  {r['nome']:<70} patch {r['byte_patch'] / mb:7.1f} MiB · untracked "
                f"{r['byte'] / mb:7.1f} MiB · left out {r['oltre']}",
            )
        )
    print(
        F(
            f"repo {c['repo']} · letti {c['letti']} · non letti {c['non_letti']} · senza remoto {c['senza_remoto']} · "
            f"con bundle {c['con_bundle']} · commit {c['commit']} · oggetti {c['byte_bundle'] / mb:.1f} MiB · "
            f"riferimenti di salvataggio lasciati fuori {c['salvati_fuori']}",
            f"repos {c['repo']} · read {c['letti']} · not read {c['non_letti']} · no remote {c['senza_remoto']} · "
            f"with bundle {c['con_bundle']} · commits {c['commit']} · objects {c['byte_bundle'] / mb:.1f} MiB · "
            f"save refs left out {c['salvati_fuori']}",
        )
    )
    print(
        F(
            f"voci dello stash {c['stash_patch']} ({c['byte_stash'] / mb:.1f} MiB di patch) · pacchi delle basi "
            f"{c['stash_pacchi']} ({c['byte_pacchi'] / mb:.1f} MiB) · basi lasciate fuori per un nome da segreto "
            f"{c['stash_basi_con_segreti']} · voci non lette {c['stash_non_letti']}",
            f"stash entries {c['stash_patch']} ({c['byte_stash'] / mb:.1f} MiB of patches) · base packs "
            f"{c['stash_pacchi']} ({c['byte_pacchi'] / mb:.1f} MiB) · bases left out for a secret-looking name "
            f"{c['stash_basi_con_segreti']} · entries not read {c['stash_non_letti']}",
        )
    )
    print(
        F(
            f"copie di lavoro {c['alberi']} (mancanti {c['alberi_mancanti']}) · alberi con lavoro {c['con_lavoro']} · "
            f"HEAD staccate con commit propri {c['head_staccate']} · patch {c['patch']} ({c['byte_patch'] / mb:.1f} MiB) · "
            f"non tracciati {c['non_tracciati']} ({c['byte'] / mb:.1f} MiB)",
            f"working copies {c['alberi']} (missing {c['alberi_mancanti']}) · trees with work {c['con_lavoro']} · "
            f"detached HEADs with their own commits {c['head_staccate']} · patches {c['patch']} ({c['byte_patch'] / mb:.1f} MiB) · "
            f"untracked {c['non_tracciati']} ({c['byte'] / mb:.1f} MiB)",
        )
    )
    print(
        F(
            f"oltre i tetti {c['oltre_il_tetto']} file e {c['patch_oltre_il_tetto']} patch · con l'aria di segreti "
            f"{c['segreti_fuori']} · dentro cartelle di dipendenze o build {c['dipendenze_fuori']} · repo annidati non "
            f"tracciati {c['cartelle_fuori']} · collegamenti {c['non_file_fuori']}",
            f"over the caps {c['oltre_il_tetto']} files and {c['patch_oltre_il_tetto']} patches · secret-looking "
            f"{c['segreti_fuori']} · inside dependency or build folders {c['dipendenze_fuori']} · nested untracked "
            f"repos {c['cartelle_fuori']} · links {c['non_file_fuori']}",
        )
    )
    print(f"durata {durata:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
