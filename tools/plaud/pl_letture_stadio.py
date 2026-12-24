#!/usr/bin/env python3
""











































from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import re
import shutil
import sys
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
for _p in (REPO, REPO / "tools", REPO / "tools" / "cross-source"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from tools.plaud import pl_letture as L  # noqa: E402
from tools.plaud.regole.nomi import norm  # noqa: E402


STADIO = "plaud_letture"

MASSIMO_PER_GIRO = 50



TETTO_TRASCRIZIONE = 400_000

PERCHE_ESCLUSA = "unreadable for the automatic reader after 2 attempts"

ISTRUZIONI = Path(__file__).resolve().parent / "istruzioni-lettori-stadio.md"


LUCCHETTO = ".lucchetto-letture-stadio"

RIGA_CONTO = "letture di Plaud: {n} in coda, {m} in questo giro"


def _esecutore():
    import xs_abbonamento

    return xs_abbonamento





def cartella_lotti() -> Path:
    return L.dati() / "plaud" / "lotti"


def _registrati() -> set[str]:
    return {
        str(x.get("nome"))
        for x in L.leggi_json(L.quadro() / "lotti.json", []) or []
        if isinstance(x, dict)
    }


def chiuso(lotto: Path) -> bool:
    ""
    s = L.leggi_json(lotto / "giro.json", {}) or {}
    return ((s.get("passi") or {}).get("chiudi") or {}).get("stato") == "fatto"


def lotti_aperti() -> list[Path]:
    ""



    from tools.plaud import pl_giro

    return [
        p
        for p in pl_giro.lotti_della_catena()
        if any((p / "pacchetti").glob("*.md")) and not chiuso(p)
    ]


@dataclass
class Voce:
    ""

    stem: str
    pacchetto: Path
    id: str


def coda(lotto: Path) -> tuple[list[Voce], int, int]:
    ""
    escluse = {e["lettura"] for e in L.correzioni(lotto).get("escluse") or []}
    out, lette, pacchetti = [], 0, 0
    for p in sorted((lotto / "pacchetti").glob("*.md")):
        pacchetti += 1
        if (lotto / "letture" / f"{p.stem}.json").exists():
            lette += 1
            continue
        if p.stem in escluse:
            continue
        out.append(Voce(p.stem, p, L.leggi_pacchetto(p)["id"]))
    return out, lette, pacchetti





def trascrizione(txt: Path, tabella: dict[str, list[str]], cieca: bool = False) -> str:
    ""





    doppie = cieca or any(len(sl) > 1 for sl in tabella.values())
    segs = L.leggi_json(txt.with_name(txt.name[: -len(".txt")] + ".json"), None) if doppie else None
    if cieca and (
        not isinstance(segs, list)
        or not segs
        or any(isinstance(x, dict) and not x.get("original_speaker") for x in segs)
    ):
        raise L.Fermo(
            f"{txt.stem}: without the segments with Plaud's slot the blind reading is not done"
        )
    if isinstance(segs, list) and segs:
        righe = []
        for s in sorted(
            (x for x in segs if isinstance(x, dict)), key=lambda x: x.get("start_time") or 0
        ):
            slot = s.get("original_speaker") or s.get("speaker") or "?"
            ms = s.get("start_time")
            ora = (
                f"({int(ms) // 60000:02d}:{int(ms) // 1000 % 60:02d}) "
                if isinstance(ms, int | float)
                else ""
            )
            righe.append(f"[{slot}] {ora}{(s.get('content') or '').strip()}")
        return "\n".join(righe) + "\n"
    return txt.read_text(encoding="utf-8", errors="replace")


_RX_TRASCRIZIONE = re.compile(r"^Trascrizione: .*$", re.M)
_RX_DOPPIE = re.compile(r"\(più voci con la stessa etichetta[^)]*\)")
_RX_NOTE_A_MANO = re.compile(r"^## Note a mano \(da .*?, com'erano\)$", re.M)


def pacchetto_senza_percorsi(testo: str) -> str:
    ""
    testo = _RX_TRASCRIZIONE.sub("Trascrizione: intera qui sotto, in questo messaggio", testo)
    return _RX_DOPPIE.sub(
        "(più voci con la stessa etichetta: nella trascrizione qui sotto ogni riga porta già lo slot giusto)",
        testo,
    )


def persone_del_lotto(lotto: Path, scrivi: bool = True) -> str:
    ""


    p = lotto / L.FILE_PERSONE
    if not p.exists():
        if not scrivi:
            return ""
        L.persone(lotto)
    return _RX_NOTE_A_MANO.sub("## Note a mano", p.read_text(encoding="utf-8"))


class Lunga(Exception):
    ""


def messaggio(lotto: Path, v: Voce, raw: dict[str, Path], persone: str, cieca: bool = False) -> str:
    ""

    txt = raw.get(v.id)
    if txt is None:
        raise L.Fermo(f"{v.stem}: the transcript is missing")
    if txt.stat().st_size > TETTO_TRASCRIZIONE * 4:
        raise Lunga(v.stem)
    testo = trascrizione(txt, L.leggi_pacchetto(v.pacchetto)["tabella"], cieca)
    if len(testo) > TETTO_TRASCRIZIONE:
        raise Lunga(v.stem)
    righe = testo.count("\n") + (not testo.endswith("\n"))
    return (
        "# People already recognised\n\n"
        + persone.strip()
        + "\n\n# The recording package\n\n"
        + pacchetto_senza_percorsi(v.pacchetto.read_text(encoding="utf-8")).strip()
        + f"\n\n# La trascrizione intera ({righe} righe)\n\n"
        + testo.strip()
        + "\n"
    )


def chi_e_il_proprietario() -> str:
    ""

    righe = L.MODELLO_ISTRUZIONI.read_text(encoding="utf-8").splitlines()
    try:
        k = righe.index("Come si lavora:")
    except ValueError:
        return "Il proprietario del registratore: quasi sempre è una voce, ma non sempre."
    out: list[str] = []
    for r in righe[k + 1 :]:
        if out and not r.startswith("  "):
            break
        out.append(r.strip())
    testo = " ".join(out).lstrip("- ").strip()
    return testo.replace("{{PROPRIETARIO}}", L._NOME_PROPRIETARIO)


def istruzioni() -> str:
    s = ISTRUZIONI.read_text(encoding="utf-8")
    for k, x in {
        "{{PROPRIETARIO}}": L._NOME_PROPRIETARIO,
        "{{CHI_E}}": chi_e_il_proprietario(),
    }.items():
        s = s.replace(k, x)
    resto = re.findall(r"\{\{\w+\}\}", s)
    if resto:
        raise L.Fermo(f"placeholders not filled in the stage instructions: {resto}")
    return s


@dataclass
class Richiesta:
    custom_id: str
    system: str
    user: str





_RX_OGGETTO = re.compile(r"\{.*\}", re.S)


def oggetti_della_risposta(testo: str) -> list[dict]:
    ""


    testo = (testo or "").strip()
    out: list[dict] = []
    for prova in (testo, *(m.group(0) for m in [_RX_OGGETTO.search(testo)] if m)):
        try:
            d = json.loads(prova)
        except ValueError:
            continue
        if isinstance(d, dict):
            out.append(d)
    dec = json.JSONDecoder()
    for k, c in enumerate(testo):
        if c != "{":
            continue
        try:
            d, _fine = dec.raw_decode(testo, k)
        except ValueError:
            continue
        if isinstance(d, dict) and d not in out:
            out.append(d)
    return out


def leggi_risposta(testo: str) -> dict | None:
    ""
    oggetti = oggetti_della_risposta(testo)
    return oggetti[0] if oggetti else None


def controlla(d: dict, pac: dict) -> list[str]:
    ""



    return L.controlla_lettura(d, pac)


def segna_esclusa(lotto: Path, stem: str, blocco: dict) -> bool:
    ""

    try:
        c = L.correzioni(lotto)
    except L.Fermo:
        return False
    escluse = c.setdefault("escluse", [])
    if not any(e.get("lettura") == stem for e in escluse):
        escluse.append(
            {
                "lettura": stem,
                "perche": PERCHE_ESCLUSA,
                "quando": dt.date.today().isoformat(),
                "stadio": STADIO,
                "motivo": str((blocco or {}).get("motivo") or "")[:200],
            }
        )
        L.scrivi_json(lotto / "correzioni.json", c)
    return True





def cartella_tentativi(lotto: Path) -> Path:
    ""

    impronta = hashlib.sha256(str(lotto.resolve()).encode("utf-8")).hexdigest()[:8]
    return L.dati() / "plaud" / ".tentativi-letture" / f"{lotto.name}-{impronta}"


@contextlib.contextmanager
def lucchetto():
    ""
    p = L.dati() / "plaud" / LUCCHETTO
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a+") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def _scrivi_conto_lavoro(fatti: int, davanti: int, da_riprendere: int) -> None:
    ""

    try:
        import conto_lavoro

        conto_lavoro.scrivi(
            conto_lavoro.Conto(
                unita="documento", fatti=fatti, davanti=davanti, da_riprendere=da_riprendere
            )
        )
    except Exception as e:  # noqa: BLE001
        print(f"work count not written ({type(e).__name__})", file=sys.stderr)


def _scrivi_conto_a_secco(
    percorso: Path, pacchetti: int, lette: int, in_coda: int, nel_giro: int, caratteri: int
) -> None:
    ""
    import xs_pavimento

    xs_pavimento.scrivi_conto(
        percorso,
        stadio=STADIO,
        pavimento={},
        fonti=[
            {
                "fonte": "plaud",
                "documenti": pacchetti,
                "letti": lette,
                "da_leggere": in_coda,
                "richieste": nel_giro,
                "caratteri_ingresso": caratteri,
            }
        ],
    )


def giro(
    *,
    abbonamento: bool,
    a_secco: bool = False,
    lotto: Path | None = None,
    massimo: int = MASSIMO_PER_GIRO,
    tempo_massimo_s: float | None = None,
    conto_json: Path | None = None,
    esecutore=None,
    uscita=print,
    cieca: bool = False,
) -> int:
    ""


    avvio = time.monotonic()
    massimo = max(1, min(int(massimo), MASSIMO_PER_GIRO))
    altri = 0
    if lotto is None:
        aperti = lotti_aperti()
        lotto, altri = (aperti[0], len(aperti) - 1) if aperti else (None, 0)
    if lotto is None and not L.quadro().is_dir():

        uscita(
            RIGA_CONTO.format(n=0, m=0)
            + " (nothing to do: there is no Plaud overview folder)"
        )
        if conto_json is not None:
            _scrivi_conto_a_secco(conto_json, 0, 0, 0, 0, 0)
        return 0
    if lotto is None and (a_secco or not abbonamento):
        return _conto_del_lotto_nuovo(massimo, conto_json, uscita)
    if lotto is None:
        uscita(RIGA_CONTO.format(n=0, m=0) + " (nessun lotto aperto)")
        if conto_json is not None:
            _scrivi_conto_a_secco(conto_json, 0, 0, 0, 0, 0)
        if not a_secco:
            _scrivi_conto_lavoro(0, 0, 0)
        return 0
    try:
        voci, lette, pacchetti = coda(lotto)
    except L.Fermo as e:
        print(f"Plaud readings: {e}", file=sys.stderr)
        return 1
    scelti = voci[:massimo]
    uscita(
        RIGA_CONTO.format(n=len(voci), m=len(scelti))
        + f" (batch {lotto.name}: {pacchetti} packages, {lette} readings already written"
        + (f"; altri lotti aperti {altri}" if altri else "")
        + ")"
    )
    if not scelti:
        if conto_json is not None:
            _scrivi_conto_a_secco(conto_json, pacchetti, lette, 0, 0, 0)
        if not a_secco:
            _scrivi_conto_lavoro(0, pacchetti, 0)
        return 0
    if a_secco or not abbonamento:
        if conto_json is not None:
            caratteri = _caratteri(lotto, scelti)
            _scrivi_conto_a_secco(conto_json, pacchetti, lette, len(voci), len(scelti), caratteri)
        for v in scelti:
            uscita(f"  {v.stem}")
        if not abbonamento and not a_secco:
            uscita("without --abbonamento the model is not called: --abbonamento for the real run")
        return 0
    ex = esecutore or _esecutore()
    with lucchetto() as preso:
        if not preso:
            print(
                "Plaud readings: lock held by another instance, did not run", file=sys.stderr
            )
            return 75
        return _giro_con_lucchetto(
            ex, lotto, voci, scelti, pacchetti, avvio, tempo_massimo_s, uscita, cieca
        )




RIGA_LOTTO_NUOVO = " (nessun lotto aperto: almeno {n} nel lotto nuovo che il giro di Plaud apre in questo run, al più {m})"


def _conto_del_lotto_nuovo(massimo: int, conto_json: Path | None, uscita) -> int:
    ""



    from tools.plaud import pl_giro

    try:
        ids = [r[0] for r in pl_giro.scegli(massimo)][:massimo]
    except L.Fermo as e:
        print(f"Plaud readings: the new batch can't be counted ({e})", file=sys.stderr)
        ids = []
    uscita(
        RIGA_CONTO.format(n=len(ids), m=len(ids)) + RIGA_LOTTO_NUOVO.format(n=len(ids), m=massimo)
    )
    if conto_json is not None:
        raw = L.trascrizioni()
        sistema = len(istruzioni()) if ids else 0
        caratteri = 0
        for i in ids:
            with contextlib.suppress(OSError):
                caratteri += (
                    sistema + min(raw[i].stat().st_size, TETTO_TRASCRIZIONE) if i in raw else 0
                )
        _scrivi_conto_a_secco(conto_json, len(ids), 0, len(ids), len(ids), caratteri)
        d = L.leggi_json(conto_json, {}) or {}
        d.update(almeno=True, perche_almeno="lotto_nuovo")
        L.scrivi_json(conto_json, d)
    return 0


def _caratteri(lotto: Path, scelti: list[Voce]) -> int:
    ""
    raw = L.trascrizioni()
    persone = persone_del_lotto(lotto, scrivi=False)
    sistema = len(istruzioni())
    tot = 0
    for v in scelti:
        with contextlib.suppress(L.Fermo, Lunga, OSError):
            tot += sistema + len(messaggio(lotto, v, raw, persone))
    return tot


def _giro_con_lucchetto(
    ex, lotto, voci, scelti, pacchetti, avvio, tempo_massimo_s, uscita, cieca=False
) -> int:
    sistema = istruzioni()
    persone = persone_del_lotto(lotto)
    raw = L.trascrizioni()
    per_stem = {v.stem: v for v in scelti}
    lunghe: list[str] = []
    senza: list[str] = []
    gia: list[str] = []
    scritte: list[str] = []
    (lotto / "letture").mkdir(parents=True, exist_ok=True)

    def richieste():
        ""
        for v in scelti:
            try:
                testo = messaggio(lotto, v, raw, persone, cieca)
            except Lunga:
                lunghe.append(v.stem)
                continue
            except (L.Fermo, OSError):
                senza.append(v.stem)
                continue
            yield Richiesta(custom_id=v.stem, system=sistema, user=testo)

    def scrivi(cid: str, risposta) -> bool:
        v = per_stem[cid]
        f = lotto / "letture" / f"{cid}.json"
        if f.exists():

            gia.append(cid)
            return True
        pac = L.leggi_pacchetto(v.pacchetto)

        d = next(
            (
                x
                for x in oggetti_della_risposta(getattr(risposta, "testo", ""))
                if not controlla(x, pac)
            ),
            None,
        )
        if d is None:
            return False
        d = {**d, "_lettore_automatico": {"stadio": STADIO, **_per_il_file(risposta)}}
        L.scrivi_json(f, d)
        scritte.append(cid)
        return True

    extra = {"tempo_massimo_s": tempo_massimo_s} if tempo_massimo_s else {}
    try:
        esito = ex.esegui(
            richieste(),
            scrivi,
            stadio=STADIO,
            modello=ex.MODELLO,
            inizio=avvio,
            gruppo=lambda _cid: "plaud",
            tentativi=ex.Tentativi(cartella_tentativi(lotto), STADIO),
            segna_illeggibile=lambda cid, blocco: segna_esclusa(lotto, cid, blocco),
            **extra,
        )
    except ex.NonSiParte as e:
        print(f"the subscription executor does not start: {e}", file=sys.stderr)
        return 2
    with contextlib.suppress(Exception):
        ex.scrivi_misure(STADIO, [esito], avvio=avvio)
    restano = len(voci) - len(scritte) - len(gia) - esito.illeggibili
    _scrivi_conto_lavoro(len(scritte), pacchetti, max(0, restano))
    uscita(
        f"Plaud readings: {len(scritte)} written out of {len(scelti)} in the run, {esito.illeggibili} excluded after "
        f"{ex.MAX_TENTATIVI} answers that don't pass, {len(gia)} already written by hand in the meantime; {esito.riassunto()}"
    )
    if lunghe:
        uscita(
            f"Plaud readings: {len(lunghe)} transcripts over {TETTO_TRASCRIZIONE} characters remain to be read "
            f"the current way: {' '.join(lunghe)}"
        )
    if senza:
        uscita(f"letture di Plaud: {len(senza)} senza trascrizione leggibile: {' '.join(senza)}")
    if esito.fermato:
        print(esito.riga_di_fermo(), file=sys.stderr)
        return esito.uscita or 75
    return 0


def _per_il_file(risposta) -> dict:
    f = getattr(risposta, "per_il_file", None)
    try:
        return f() if callable(f) else {}
    except Exception:  # noqa: BLE001
        return {}





def copia_del_lotto(originale: Path, copia: Path) -> Path:
    ""

    originale, copia = originale.resolve(), copia.resolve()
    if copia == originale or originale in copia.parents or copia in originale.parents:
        raise L.Fermo("the copy must be outside the closed batch, and the batch outside the copy")
    dest = copia / originale.name
    if dest.exists() and any(dest.iterdir()):
        raise L.Fermo(f"the copy folder is not empty: {dest}")
    if not any((originale / "pacchetti").glob("*.md")):
        raise L.Fermo(f"there are no packages in the batch: {originale}")
    (dest / "letture").mkdir(parents=True, exist_ok=True)
    shutil.copytree(originale / "pacchetti", dest / "pacchetti", dirs_exist_ok=True)
    for nome in ("ids.txt", L.FILE_PERSONE):
        if (originale / nome).exists():
            shutil.copy2(originale / nome, dest / nome)
    return dest


def _chiave(v: dict, pool: list[str]) -> tuple:
    ""
    v = {"certezza": "incerto", "fondo": False, "mista": False, **v}
    if v.get("certezza") not in L.CERTEZZE:
        v["certezza"] = "incerto"
    if pool:
        t, n, dom, _c = L.normalizza_voce(v, L.nome_in(str(v.get("chi") or ""), pool))
        return t, n or dom
    t = "fondo" if v["fondo"] else "misto" if v["mista"] else "voce"
    return t, norm(str(v.get("chi") or "").split("(")[0].split(",")[0])


def _con_nome(chiave: tuple) -> bool:
    ""
    tipo, nome = chiave
    return bool(nome) and tipo in ("owner", "persona", "misto", "voce")


def _letture(cartella: Path, riparazioni: list[dict]) -> dict[str, dict]:
    out = {}
    for f in sorted((cartella / "letture").glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(d, dict) and isinstance(d.get("voci"), list):
            d, _ = L._con_riparazioni(f.stem, d, riparazioni)
            out[f.stem] = {v.get("slot"): v for v in d["voci"] if isinstance(v, dict)}
    return out




CHIAVI_CONFRONTO = (
    "registrazioni_con_lettura", "registrazioni_rilette", "registrazioni_senza_rilettura", "voci_comuni",
    "voci_in_meno", "voci_in_piu", "stesso_tipo_e_nome", "tipo_o_nome_diverso", "nome_in_tutte_e_due",
    "nome_uguale", "nome_diverso", "nome_solo_prima", "nome_solo_ora", "stessa_certezza", "certezza_diversa",
    "stesso_fondo", "stessa_mista", "letture_nuove_senza_originale", "nomi_del_kb_usati",
    "voci_con_nome_nel_testo_di_oggi", "nome_uguale_con_nome_nel_testo_di_oggi",
)


def slot_con_nome_oggi(copia: Path, raw: dict[str, Path] | None = None) -> dict[str, set[str]]:
    ""


    raw = L.trascrizioni() if raw is None else raw
    out: dict[str, set[str]] = {}
    for p in sorted((copia / "pacchetti").glob("*.md")):
        try:
            txt = raw.get(L.leggi_pacchetto(p)["id"])
        except (L.Fermo, KeyError, OSError):
            continue
        segs = (
            L.leggi_json(txt.with_name(txt.name[: -len(".txt")] + ".json"), None) if txt else None
        )
        out[p.stem] = {
            str(s.get("original_speaker"))
            for s in segs or []
            if isinstance(s, dict)
            and s.get("original_speaker")
            and s.get("speaker")
            and s.get("speaker") != s.get("original_speaker")
        }
    return out


def confronto(originale: Path, copia: Path) -> dict:
    ""

    try:
        rip = L.correzioni(originale).get("riparazioni") or []
    except L.Fermo:
        rip = []
    prima, dopo = _letture(originale, rip), _letture(copia, [])
    try:
        pool = L.pool_nomi()
    except Exception:  # noqa: BLE001 without the name index the “chi” is compared
        pool = []
    try:
        con_nome_oggi = slot_con_nome_oggi(copia)
    except Exception:  # noqa: BLE001 without the transcripts the count stays at zero
        con_nome_oggi = {}
    c: Counter = Counter(dict.fromkeys(CHIAVI_CONFRONTO, 0))
    c["registrazioni_con_lettura"] = len(prima)
    for stem, vp in prima.items():
        vd = dopo.get(stem)
        if vd is None:
            c["registrazioni_senza_rilettura"] += 1
            continue
        c["registrazioni_rilette"] += 1
        for s in set(vp) | set(vd):
            if s not in vd:
                c["voci_in_meno"] += 1
                continue
            if s not in vp:
                c["voci_in_piu"] += 1
                continue
            c["voci_comuni"] += 1
            oggi = s in con_nome_oggi.get(stem, set())
            c["voci_con_nome_nel_testo_di_oggi"] += oggi
            a, b = _chiave(vp[s], pool), _chiave(vd[s], pool)
            c["stesso_tipo_e_nome" if a == b else "tipo_o_nome_diverso"] += 1
            ha, hb = _con_nome(a), _con_nome(b)
            if ha and hb:
                c["nome_in_tutte_e_due"] += 1
                c["nome_uguale" if a[1] == b[1] else "nome_diverso"] += 1
                c["nome_uguale_con_nome_nel_testo_di_oggi"] += oggi and a[1] == b[1]
            elif ha:
                c["nome_solo_prima"] += 1
            elif hb:
                c["nome_solo_ora"] += 1
            stessa = vp[s].get("certezza") == vd[s].get("certezza")
            c["stessa_certezza" if stessa else "certezza_diversa"] += 1
            c["stesso_fondo"] += vp[s].get("fondo") == vd[s].get("fondo")
            c["stessa_mista"] += vp[s].get("mista") == vd[s].get("mista")
    c["letture_nuove_senza_originale"] = len(set(dopo) - set(prima))
    c["nomi_del_kb_usati"] = len(pool)
    return dict(sorted(c.items()))


def confronta(
    originale: Path,
    copia: Path,
    *,
    abbonamento: bool,
    a_secco: bool = False,
    tempo_massimo_s: float | None = None,
    conto_json: Path | None = None,
    esecutore=None,
    uscita=print,
) -> int:
    ""
    originale = originale.expanduser().resolve()
    if a_secco:
        voci = sorted((originale / "pacchetti").glob("*.md"))
        uscita(
            f"comparison: {len(voci)} recordings to reread in a copy, nothing copied in a dry run"
        )
        return 0
    dest = copia_del_lotto(originale, copia.expanduser())
    rc = giro(
        abbonamento=abbonamento,
        lotto=dest,
        tempo_massimo_s=tempo_massimo_s,
        esecutore=esecutore,
        uscita=uscita,
        cieca=True,
    )
    c = confronto(originale, dest)
    uscita("confronto: " + json.dumps(c, ensure_ascii=False))
    if conto_json is not None:
        L.scrivi_json(
            conto_json, {"stadio": STADIO, "lotto": originale.name, "uscita": rc, "conti": c}
        )
    return rc





def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="pl_letture_stadio.py",
        description="The blind readings of a Plaud batch using the subscriptions, without tools (stage plaud_letture).",
    )
    ap.add_argument(
        "--abbonamento",
        action="store_true",
        help="calls the model using the subscriptions (the chain always passes it); without it, it only shows the plan",
    )
    ap.add_argument(
        "--dry-run", action="store_true", help="the queue and the count, with no calls and no writes"
    )
    ap.add_argument(
        "--lotto", type=Path, help="a batch folder (without it, the open batch in plaud/lotti)"
    )
    ap.add_argument(
        "--massimo",
        type=int,
        default=MASSIMO_PER_GIRO,
        help=f"recordings per run, at most {MASSIMO_PER_GIRO}",
    )
    ap.add_argument(
        "--tempo-massimo",
        type=float,
        default=None,
        help="after these seconds it launches no new calls and stops cleanly (75), the next run picks up",
    )
    ap.add_argument(
        "--json",
        type=Path,
        help="writes the count (dry run: the estimate count schema) to this file",
    )
    ap.add_argument(
        "--confronta", type=Path, help="a closed batch to reread in a copy and compare"
    )
    ap.add_argument(
        "--copia",
        type=Path,
        help="with --confronta: the folder where the copy is made (empty or new)",
    )
    a = ap.parse_args(argv)
    try:
        if a.confronta is not None:
            if a.copia is None:
                ap.error("--confronta needs --copia FOLDER")
            return confronta(
                a.confronta,
                a.copia,
                abbonamento=a.abbonamento,
                a_secco=a.dry_run,
                tempo_massimo_s=a.tempo_massimo,
                conto_json=a.json,
            )
        lotto = a.lotto.expanduser().resolve() if a.lotto else None
        if lotto is not None and not (lotto / "pacchetti").is_dir():
            raise L.Fermo(f"there is no packages folder in {lotto}")
        return giro(
            abbonamento=a.abbonamento,
            a_secco=a.dry_run,
            lotto=lotto,
            massimo=a.massimo,
            tempo_massimo_s=a.tempo_massimo,
            conto_json=a.json,
        )
    except L.Fermo as e:
        print(f"Plaud readings, stopped: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
