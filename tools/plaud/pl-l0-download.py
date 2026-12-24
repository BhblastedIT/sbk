#!/usr/bin/env python3
"""Plaud download: the transcripts of your Plaud recordings, through the Plaud desktop app session; keeps an index,
a version ledger and the duplicates aside, and can ask Plaud to transcribe the recordings that have no transcript yet
(--transcribe).
"""

import argparse
import json
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
from sbk_config import PLAUD_API_BASE, PLAUD_DIR, mark_last_run, safe_write_json

try:
    from tools.plaud import pl_v4
except ImportError:
    from plaud import pl_v4  # type: ignore[no-redef]

OUTPUT_DIR = PLAUD_DIR  # Created when the script runs, not at import, so --help writes nothing.
INDEX_PATH = OUTPUT_DIR / "_file_index.json"



VERSION_LEDGER_PATH = OUTPUT_DIR / "_version_ledger.json"



COVERAGE_PATH = OUTPUT_DIR / "_coverage.json"


DOPPIONI_DIR = OUTPUT_DIR / "_doppioni"



PAGINA_ELENCO = pl_v4.PAGINA

FALLITA_SU_PLAUD = pl_v4.FALLITA_SU_PLAUD


COPIE_PRIMA = "_copie-prima"


CODA_TRASCRIZIONI_PATH = OUTPUT_DIR / "_trascrizioni.json"
COPIE_DETTAGLI_DIR = OUTPUT_DIR / "_copie-dettagli"

# Region host of your Plaud account: sbk.config.json plaud.api_base or env SBK_PLAUD_API_BASE
# (default the EU host https://api-euc1.plaud.ai).
API_BASE = PLAUD_API_BASE


USER_AGENT_BROWSER = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/138.0.0.0 Safari/537.36"
)
ELECTRON_WRAPPER_DIR = Path(__file__).resolve().parent / "electron-decrypt"


_DIRECT_TOKEN = None



PLAUD_PORTACHIAVI = ("Plaud Safe Storage", "Plaud Key")

SECURITY = "/usr/bin/security"
TEMPO_PORTACHIAVI_S = 10

SECURITY_VOCE_ASSENTE = 44


def verifica_voce_plaud(popen=subprocess.Popen, tempo: float = TEMPO_PORTACHIAVI_S) -> None:
    ""








    servizio, conto = PLAUD_PORTACHIAVI
    voce = f"'{servizio} / {conto}'"
    try:
        p = popen(
            [SECURITY, "find-generic-password", "-s", servizio, "-a", conto, "-w"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )
    except OSError as e:
        raise RuntimeError(f"Keychain entry {voce}: security does not start ({e})") from e
    try:
        uscita = p.wait(timeout=tempo)
    except subprocess.TimeoutExpired as e:

        raise RuntimeError(
            f"Keychain entry {voce} does not answer after {tempo:g} s (Keychain locked, or a window waiting for "
            "someone at the Mac). The security process is left to finish on its own, it is not killed."
        ) from e
    if uscita == SECURITY_VOCE_ASSENTE:
        raise RuntimeError(
            f"Keychain entry {voce} not found. "
            "Launch Plaud.app desktop at least once to generate it."
        )
    if uscita != 0:
        raise RuntimeError(
            f"Keychain entry {voce} cannot be read (security exited with {uscita}): Keychain locked or "
            "permission denied."
        )


def get_token_direct():
    ""











    try:
        from tools.plaud import pl_auth_refresh as _par
        from tools.plaud.pl_wt_auth import TokenKind, decode_jwt_payload, select_token

        def _exp(tok):
            try:
                return decode_jwt_payload(tok).get("exp", 0)
            except Exception:  # noqa: BLE001
                return 0

        wt = _par.load_saved_wt()
        store_wt = None
        try:
            store_wt = select_token(_par.load_store_py(), TokenKind.WT)

        except Exception:  # noqa: BLE001
            pass
        if store_wt and _exp(store_wt) > _exp(wt or ""):
            wt = store_wt
            _par.save_wt({"WT": store_wt})
        if not wt:
            store = _par.load_store_py()
            ctx = _par.build_context(store)
            result = _par.refresh_wt(ctx)
            _par.save_wt(result["found"])
            wt = result["found"]["WT"]
        if wt:
            return f"Bearer {wt}"

    except Exception as e:  # noqa: BLE001
        print(f"  pl_auth_refresh unavailable ({e}); Electron wrapper fallback...")

    enc_path = Path.home() / "Library/Application Support/Plaud/encryption.json"
    if not enc_path.exists():
        raise RuntimeError(
            f"encryption.json not found in {enc_path}. "
            "Install Plaud.app desktop and log in at least once."
        )


    verifica_voce_plaud()


    if not ELECTRON_WRAPPER_DIR.exists():
        raise RuntimeError(f"Electron wrapper not found in {ELECTRON_WRAPPER_DIR}")

    electron_bin = ELECTRON_WRAPPER_DIR / "node_modules" / ".bin" / "electron"
    if not electron_bin.exists():

        if not shutil.which("npm"):
            raise RuntimeError("npm not installed. Install Node.js to use --direct.")
        print(f"  Electron not installed. Installing in {ELECTRON_WRAPPER_DIR}...")
        subprocess.run(
            # Pin the exact version declared in electron-decrypt/package.json instead of
            # letting a bare name resolve electron@latest (supply-chain: avoid a silent jump).
            ["npm", "install", "electron@42.2.0", "--no-audit", "--no-fund"],
            cwd=ELECTRON_WRAPPER_DIR,
            check=True,
            timeout=300,
        )
        if not electron_bin.exists():
            raise RuntimeError("npm install electron failed")
        print("  Electron installed.")


    result = subprocess.run(
        [str(electron_bin), "main.js"],
        cwd=str(ELECTRON_WRAPPER_DIR),
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Electron wrapper fail: {result.stderr[:300]}")

    decrypted = json.loads(result.stdout)
    auth_token = decrypted.get("authToken", "")
    if not auth_token or auth_token.startswith("ERR:"):
        raise RuntimeError(f"authToken decryption fail: {auth_token}")
    return auth_token


def api_get_direct(path, timeout=30):
    ""
    return json.loads(_api_get_bytes(path, timeout))


def _api_get_bytes(path, timeout=30):
    ""
    if not _DIRECT_TOKEN:
        raise RuntimeError("Token direct not initialized")
    req = urllib.request.Request(
        f"{API_BASE}{path}",
        headers={
            "Authorization": _DIRECT_TOKEN,
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw_bytes = resp.read()
    if raw_bytes[:2] == b"\x1f\x8b" or resp.headers.get("Content-Encoding") == "gzip":
        import gzip as _gzip

        raw_bytes = _gzip.decompress(raw_bytes)
    return raw_bytes


def _api_post_direct(path, corpo, intestazioni, timeout=30):
    ""
    from tools.plaud.pl_trascrizioni import ErroreHttp

    req = urllib.request.Request(
        f"{API_BASE}{path}",
        data=json.dumps(corpo).encode("utf-8"),
        method="POST",
        headers={
            **intestazioni,
            "Authorization": _DIRECT_TOKEN,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": USER_AGENT_BROWSER,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raise ErroreHttp(e.code, str(e.reason)) from e
    except urllib.error.URLError as e:
        raise ErroreHttp(0, str(e.reason)) from e


def _versione_app_plaud() -> str:
    ""
    import plistlib

    with open("/Applications/Plaud.app/Contents/Info.plist", "rb") as fp:
        return plistlib.load(fp)["CFBundleShortVersionString"]


class _ClientePlaud:
    ""

    def __init__(self):
        from tools.plaud import pl_auth_refresh as _par
        from tools.plaud.pl_exec_http import make_request_id

        self.device = _par.build_context(_par.load_store_py())["device_uuid"]
        self.versione = _versione_app_plaud()
        self._request_id = make_request_id

    def dettaglio(self, file_id):
        from tools.plaud.pl_trascrizioni import ErroreHttp

        try:
            grezzo = _api_get_bytes(f"/file/detail/{file_id}")
        except urllib.error.HTTPError as e:
            raise ErroreHttp(e.code, str(e.reason)) from e
        dati = json.loads(grezzo)
        return (dati.get("data") or dati), grezzo

    def richiesta(self, file_id, corpo):
        from tools.plaud.pl_trascrizioni import intestazioni_app

        return _api_post_direct(
            f"/ai/transsumm/{file_id}",
            corpo,
            intestazioni_app(self.versione, self.device, self._request_id()),
        )


def _rinnova_wt_forzato() -> str:
    ""
    from tools.plaud import pl_auth_refresh as _par

    result = _par.refresh_wt(_par.build_context(_par.load_store_py()))
    _par.save_wt(result["found"])
    print(f"  WT renewed (via {result.get('via')})")
    return f"Bearer {result['found']['WT']}"


def fetch_file_list_direct():
    ""










    def rinnova():
        global _DIRECT_TOKEN
        print("  the server says -419 (workspace token expired): renewing the WT and retrying")
        _DIRECT_TOKEN = _rinnova_wt_forzato()

    try:
        voci = pl_v4.elenco(_v4_get, pagina=PAGINA_ELENCO, rinnova=rinnova)
    except pl_v4.ElencoRifiutato as e:

        raise RuntimeError(
            f"lista file Plaud rifiutata dal server: status={e.status} msg={e.msg!r}"
        ) from e
    except pl_v4.ErroreV4 as e:
        raise RuntimeError(f"elenco Plaud: {e}") from e
    files = []
    for v in voci:
        fid = pl_v4.id32(v["file_id"])
        _V4_ID[fid] = v["file_id"]
        _V4_TRASCRITTA[fid] = pl_v4.trascritta(v)
        files.append(
            {
                "id": fid,
                "fn": v.get("name"),
                "dur": v.get("duration_ms"),
                "st": v.get("created_at_show_ms"),
                "tr": pl_v4.trascritta(v),
                "sc": None,


                "vms": v.get("version_ms"),
                "et": None,
                "ver": None,
                "trash": False,
                "v4": v["file_id"],
                "tv4": v.get("file_transcription_status"),
            }
        )
    return {"total": len(files), "files": files, "api": API_4_0}



API_4_0 = "plaud-4.0"



TRASCRIZIONI_PORTATE = False


_V4_ID: dict = {}
_V4_TRASCRITTA: dict = {}

_SCENE_LETTE: dict = {}


def _v4_get(path, timeout=60):
    ""
    try:
        return api_get_direct(path, timeout=timeout)
    except urllib.error.HTTPError as e:
        if e.code == 401:
            return {"status": pl_v4.TOKEN_SCADUTO, "msg": "http 401"}
        raise



_RINNOVI_NEL_GIRO = []


def _v4_get_rinnovando(path, timeout=60):
    ""
    global _DIRECT_TOKEN
    d = _v4_get(path, timeout)
    if d.get("status") == pl_v4.TOKEN_SCADUTO and not _RINNOVI_NEL_GIRO:
        _RINNOVI_NEL_GIRO.append(path)
        print("  WT expired during the run: I renew it and try again")
        _DIRECT_TOKEN = _rinnova_wt_forzato()
        d = _v4_get(path, timeout)
    return d


def _scarica_contenuto(url):
    ""
    return pl_v4.scarica_url(url, timeout=30)


def fetch_transcript_direct(file_id):
    ""











    try:
        if file_id not in _V4_ID:

            _V4_ID.update(pl_v4.mappa_id_v4(pl_v4.leggi_indice(INDEX_PATH)))
        dati = pl_v4.dettaglio(_v4_get_rinnovando, pl_v4.id_v4(file_id, _V4_ID))
        scena = pl_v4.scena_vecchia((dati.get("meta") or {}).get("scene_source"))
        if scena is not None:
            _SCENE_LETTE[file_id] = scena
        return pl_v4.trascrizione(
            dati,
            scarica=_scarica_contenuto,
            trascritta_in_elenco=_V4_TRASCRITTA.get(file_id, True),
        )
    except urllib.error.HTTPError as e:
        return {"_error": f"http_{e.code}"}
    except Exception as e:  # noqa: BLE001
        return {"_error": str(e)[:80]}


def format_transcript(trans_data):
    ""
    if not trans_data or isinstance(trans_data, str):
        return trans_data or ""

    if isinstance(trans_data, dict):
        if "_error" in trans_data:
            return f"[ERROR: {trans_data['_error']}]"
        if "_raw" in trans_data:
            return trans_data["_raw"]

    lines = []
    segments = trans_data if isinstance(trans_data, list) else []
    if isinstance(trans_data, dict):
        segments = trans_data.get("segments", trans_data.get("results", trans_data.get("data", [])))

    if isinstance(segments, list):
        for seg in segments:
            if isinstance(seg, dict):
                speaker = seg.get("speaker", seg.get("speaker_label", seg.get("spk", "")))
                text = seg.get("text", seg.get("transcript", seg.get("content", "")))
                if isinstance(text, str) and text.strip():
                    if speaker:
                        lines.append(f"[{speaker}] {text.strip()}")
                    else:
                        lines.append(text.strip())
            elif isinstance(seg, str):
                lines.append(seg)

    if not lines and isinstance(trans_data, dict):
        return json.dumps(trans_data, ensure_ascii=False, indent=2)

    return "\n".join(lines)


def _load_version_ledger():
    ""
    if VERSION_LEDGER_PATH.exists():
        try:
            with open(VERSION_LEDGER_PATH) as fp:
                data = json.load(fp)
            if isinstance(data, dict):
                return data
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def _remote_version_key(f_info):
    ""



    vms = f_info.get("version_ms")
    if vms is not None:
        return ("version_ms", vms)
    et = f_info.get("edit_time")
    if et is not None:
        return ("edit_time", et)
    return None


def _oggi() -> str:
    ""
    return datetime.now().date().isoformat()



PIU_VECCHIO_DELLA_VERSIONE = "file_piu_vecchio_della_versione"







MARGINE_DATA_FILE_S = 60


VERSIONE_PLAUSIBILE_DAL_S = 1_420_070_400


def _versione_in_secondi(val, adesso=None):
    ""






    if isinstance(val, bool) or not isinstance(val, int | float):
        return None
    secondi = val / 1000 if val > 1e11 else float(val)
    if secondi < VERSIONE_PLAUSIBILE_DAL_S:
        return None
    if adesso is not None and secondi > adesso + MARGINE_DATA_FILE_S:
        return None
    return secondi


def _file_piu_vecchio(remote_key, data_file, adesso=None):
    ""

    if remote_key is None or data_file is None:
        return False
    secondi = _versione_in_secondi(remote_key[1], adesso)
    return secondi is not None and secondi > data_file + MARGINE_DATA_FILE_S


def _data_sul_disco(out_name):
    ""







    try:
        return (OUTPUT_DIR / f"{out_name}.txt").stat().st_mtime
    except OSError:
        return None


def _needs_download(
    file_id, remote_key, ledger, file_exists, force_ids, oggi=None, data_file=None, adesso=None
):
    ""
























    if file_id in force_ids:
        return True, "forced"
    if not file_exists:
        rec = ledger.get(file_id)
        if isinstance(rec, dict) and rec.get("fallita_su_plaud") and remote_key is not None:
            kind, val = remote_key
            prev = rec.get(kind)
            if prev is not None and not val > prev:
                if oggi is not None and rec.get("richiesta_il") != oggi:
                    return True, "fallita_del_giorno"
                return False, "fallita_invariata"
        return True, "new"
    if remote_key is None:
        return False, "legacy_exists"
    piu_vecchio = _file_piu_vecchio(remote_key, data_file, adesso)
    rec = ledger.get(file_id)
    if not isinstance(rec, dict):
        if piu_vecchio:
            return True, PIU_VECCHIO_DELLA_VERSIONE
        return False, "backfill_new_record"
    kind, val = remote_key
    prev = rec.get(kind)
    if prev is None:
        if piu_vecchio:
            return True, PIU_VECCHIO_DELLA_VERSIONE
        return False, "backfill_missing_kind"
    if val > prev:
        return True, "version_newer"
    if piu_vecchio and not rec.get("fallita_su_plaud"):
        return True, PIU_VECCHIO_DELLA_VERSIONE
    return False, "unchanged"


def _ledger_record(f_info, out_name):
    ""
    return {
        "version_ms": f_info.get("version_ms"),
        "edit_time": f_info.get("edit_time"),
        "version": f_info.get("version"),
        "out_name": out_name,
    }


def _ledger_fallita(f_info, task_status, prima, oggi=None):
    ""



    rec = _ledger_record(f_info, (prima or {}).get("out_name") if isinstance(prima, dict) else None)
    rec["fallita_su_plaud"] = True
    rec["task_status"] = task_status
    rec["richiesta_il"] = oggi or _oggi()
    return rec


def _id_dal_txt(path):
    ""
    try:
        with open(path, encoding="utf-8", errors="replace") as fp:
            for _ in range(6):
                riga = fp.readline()
                if riga.startswith("# ID:"):
                    return riga[5:].strip() or None
    except OSError:
        return None
    return None


def file_per_id(ledger):
    ""







    per_id = {}
    for txt in sorted(OUTPUT_DIR.glob("*.txt")):
        if txt.name.startswith(("_", ".")):
            continue
        fid = _id_dal_txt(txt)
        if fid:
            per_id.setdefault(fid, []).append(txt.stem)


    rivendicati = {n.casefold() for nomi in per_id.values() for n in nomi}
    for fid, rec in ledger.items():
        nome = rec.get("out_name") if isinstance(rec, dict) else None
        if nome and nome.casefold() not in rivendicati and (OUTPUT_DIR / f"{nome}.json").exists():
            per_id.setdefault(fid, []).append(nome)
            rivendicati.add(nome.casefold())
    return per_id


def metti_da_parte_doppioni(per_id, ledger):
    ""





    spostati = 0
    for fid, nomi in per_id.items():
        if len(nomi) < 2:
            continue
        rec = ledger.get(fid)
        dal_registro = rec.get("out_name") if isinstance(rec, dict) else None
        if dal_registro in nomi:
            tenuto = dal_registro
        else:
            tenuto = max(nomi, key=lambda n: (OUTPUT_DIR / f"{n}.txt").stat().st_mtime)
        DOPPIONI_DIR.mkdir(exist_ok=True)
        for nome in nomi:
            if nome == tenuto:
                continue
            for est in (".json", ".txt"):
                sorgente = OUTPUT_DIR / f"{nome}{est}"
                if sorgente.exists():
                    sorgente.rename(DOPPIONI_DIR / sorgente.name)
                    spostati += 1
            with open(DOPPIONI_DIR / "_spostati.jsonl", "a", encoding="utf-8") as fp:
                riga = {
                    "id": fid,
                    "spostato": nome,
                    "tenuto": tenuto,
                    "il": datetime.now().isoformat(),
                }
                fp.write(json.dumps(riga, ensure_ascii=False) + "\n")
        per_id[fid] = [tenuto]
    return spostati


def doppioni_in_tutto():
    ""
    registro = DOPPIONI_DIR / "_spostati.jsonl"
    if not registro.exists():
        return 0
    return sum(1 for riga in registro.read_text(encoding="utf-8").splitlines() if riga.strip())


def nome_nuovo(date, filename, file_id, occupati):
    ""

    safe_name = "".join(c if c.isalnum() or c in " -_." else "_" for c in filename or "")[:100]
    nome = f"{date}_{safe_name}"

    return f"{nome}__{file_id}" if nome.casefold() in {o.casefold() for o in occupati} else nome


def _copie_prima_dir():
    ""
    return OUTPUT_DIR / COPIE_PRIMA


def _copia_prima(out_name, nuovo, file_id):
    ""







    sorgente = OUTPUT_DIR / f"{out_name}.json"
    if not sorgente.exists():
        return False
    try:
        if json.loads(sorgente.read_text(encoding="utf-8")) == nuovo:
            return False
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        pass
    cartella = _copie_prima_dir() / _oggi()
    cartella.mkdir(parents=True, exist_ok=True)
    nome = out_name
    if (cartella / f"{nome}.json").exists():
        nome = f"{out_name}__{datetime.now():%H%M%S}"
    for est in (".json", ".txt"):
        da = OUTPUT_DIR / f"{out_name}{est}"
        if da.exists():
            shutil.copy2(da, cartella / f"{nome}{est}")
    with open(_copie_prima_dir() / "_copie.jsonl", "a", encoding="utf-8") as fp:
        riga = {
            "id": file_id,
            "file": out_name,
            "copia": f"{cartella.name}/{nome}",
            "il": datetime.now().isoformat(timespec="seconds"),
        }
        fp.write(json.dumps(riga, ensure_ascii=False) + "\n")
    return True



_COPIE_NEL_GIRO = []


def _scarica_e_salva(f_info, out_name):
    ""



    file_id = f_info["id"]
    trans = fetch_transcript_direct(file_id)
    if not trans or (isinstance(trans, dict) and "_error" in trans):
        return (trans.get("_error", "unknown") if isinstance(trans, dict) else "empty"), None
    if _copia_prima(out_name, trans, file_id):
        _COPIE_NEL_GIRO.append(file_id)
    safe_write_json(OUTPUT_DIR / f"{out_name}.json", trans)
    text = format_transcript(trans)
    with open(OUTPUT_DIR / f"{out_name}.txt", "w") as fp:
        fp.write(f"# {f_info['filename']}\n")
        fp.write(f"# Date: {f_info['date']}\n")
        fp.write(f"# Duration: {f_info['duration_sec']:.0f}s\n")
        fp.write(f"# ID: {file_id}\n\n")
        fp.write(text)
    return None, text


def _indice_di_prima():
    ""
    return {
        str(x["id"]): x
        for x in pl_v4.leggi_indice(INDEX_PATH)
        if isinstance(x, dict) and x.get("id")
    }


def _indice(files, prima=None, ledger=None):
    ""













    prima = prima or {}
    ledger = ledger or {}
    index = []
    for f in files:
        start_ts = f["st"] / 1000 if f["st"] else 0
        date_str = datetime.fromtimestamp(start_ts).strftime("%Y-%m-%d") if start_ts else "unknown"
        p = prima.get(f["id"]) or {}
        rec = ledger.get(f["id"])
        fallita = isinstance(rec, dict) and bool(rec.get("fallita_su_plaud"))
        titolo = f["fn"]
        if isinstance(p.get("filename"), str) and p["filename"].strip() == (titolo or "").strip():
            titolo = p["filename"]
        voce = {
            "id": f["id"],
            "filename": titolo,
            "date": date_str,



            "st": f.get("st"),
            "duration_sec": f["dur"] / 1000,
            "has_transcript": bool(f["tr"]) or fallita,
            "scene": f["sc"] if f.get("sc") is not None else p.get("scene"),
            "version_ms": f.get("vms"),
            "edit_time": f.get("et") if f.get("et") is not None else p.get("edit_time"),
            "version": f.get("ver") if f.get("ver") is not None else p.get("version"),
            "is_trash": f.get("trash"),
        }
        if f.get("v4"):
            voce["file_id_v4"] = f["v4"]
            voce["trascrizione_v4"] = f.get("tv4")
        index.append(voce)
    return index


def _scene_nell_indice(index):
    ""



    messe = lette = 0
    for voce in index:
        if voce.get("scene") is not None:
            continue
        if voce["id"] not in _SCENE_LETTE and voce.get("file_id_v4"):
            try:
                dati = pl_v4.dettaglio(_v4_get_rinnovando, voce["file_id_v4"])
            except Exception as e:  # noqa: BLE001 - the scene misses one run, the download does not stop
                print(f"  scene of {voce['id'][:8]} not read: {str(e)[:80]}")
                continue
            lette += 1
            scena = pl_v4.scena_vecchia((dati.get("meta") or {}).get("scene_source"))
            if scena is not None:
                _SCENE_LETTE[voce["id"]] = scena
        if voce["id"] in _SCENE_LETTE:
            voce["scene"] = _SCENE_LETTE[voce["id"]]
            messe += 1
    return messe, lette


def _impostazioni_plaud():
    ""
    import impostazioni_pipeline

    return impostazioni_pipeline.leggi()["plaud"]


def _chiedi_trascrizioni(index, prova, solo):
    ""
    from tools.plaud import pl_trascrizioni

    imp = _impostazioni_plaud()
    cliente = None if prova else _ClientePlaud()
    return pl_trascrizioni.gestisci(
        cliente,
        index,
        CODA_TRASCRIZIONI_PATH,
        COPIE_DETTAGLI_DIR,
        minuti_giorno=imp["minuti_giorno"],
        soglia_s=imp["soglia_secondi"],
        solo=set(solo) if solo else None,
        prova=prova,
    )


def main(
    no_early_stop=False,
    re_download=None,
    trascrivi=False,
    prova_trascrizioni=False,
    solo_trascrizioni=None,
):
    global _DIRECT_TOKEN
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    force_ids = set(re_download or [])
    _COPIE_NEL_GIRO.clear()
    _RINNOVI_NEL_GIRO.clear()
    _SCENE_LETTE.clear()

    print("=" * 60)
    print("PLAUD TRANSCRIPT DOWNLOADER, Plaud 4.0 (/file-app/v4)")
    if no_early_stop:
        print("MODE: --no-early-stop (scan all missing files, no early-stop)")
    print("=" * 60)
    print(f"Output: {OUTPUT_DIR}")
    print()

    print("Token: WT from the store of the Mac app or renewed by pl_auth_refresh...")
    _DIRECT_TOKEN = get_token_direct()
    print("  Token OK")
    print()


    print("Downloading file list (Plaud 4.0)...")
    data = fetch_file_list_direct()
    files = data["files"]
    print(f"  {len(files)} files found")


    ledger = _load_version_ledger()
    prima = _indice_di_prima()


    tolte_da_plaud = pl_v4.controlla_mancanti(
        _v4_get_rinnovando,
        {f["id"] for f in files},
        prima,
        pl_v4.mappa_id_v4(list(prima.values())),
    )
    if tolte_da_plaud:
        print(
            f"  {len(tolte_da_plaud)} recordings of the previous index deleted or in the trash on Plaud"
        )
    index = _indice(files, prima, ledger)



    trascrizioni = None
    pronte_ids: set = set()
    if (
        (trascrivi or solo_trascrizioni)
        and not prova_trascrizioni
        and data.get("api") == API_4_0
        and not TRASCRIZIONI_PORTATE
    ):
        print(
            "  transcription requests skipped: on 4.0 they are not ported yet (tasks/trans-sum)"
        )
        trascrizioni = {
            "saltate": "Plaud 4.0 list: the transcription requests still use the old API and are skipped, "
            "with no calls, until they are ported to /file-app/v4/tasks/trans-sum",
            "pronte": [],
        }
    elif trascrivi or prova_trascrizioni or solo_trascrizioni:
        try:
            trascrizioni = _chiedi_trascrizioni(index, prova_trascrizioni, solo_trascrizioni)
        except Exception as e:  # noqa: BLE001
            if prova_trascrizioni:
                raise


            print(
                f"  ⚠️ transcription requests stopped, the download continues: {type(e).__name__}: {e}"
            )
            trascrizioni = {"errore": f"{type(e).__name__}: {e}", "pronte": []}
        if prova_trascrizioni:
            print(
                f"  Test: {trascrizioni['candidati']} to request from Plaud, "
                f"{trascrizioni['minuti_candidati']} minutes. No call, nothing downloaded."
            )
            return
        if trascrizioni["pronte"]:


            pronte_ids.update(trascrizioni["pronte"])
            print(f"  {len(trascrizioni['pronte'])} transcriptions ready: reading the list again")
            data = fetch_file_list_direct()
            files = data["files"]
            index = _indice(files, prima, ledger)

    safe_write_json(INDEX_PATH, index)

    with_trans = sum(1 for f in index if f["has_transcript"])
    total_duration = sum(f["duration_sec"] for f in index)
    print(f"  With transcript: {with_trans}/{len(index)}")
    print(f"  Total duration: {total_duration / 3600:.1f} hours")
    print()


    print("=" * 60)
    print(f"DOWNLOADING {with_trans} TRANSCRIPTS")
    print("=" * 60)
    print()

    downloaded = 0
    skipped = 0
    errors = 0
    error_list = []
    consecutive_existing = 0
    ledger_dirty = False

    oggi = _oggi()

    refreshed = 0
    nuove = 0
    fermato_presto = False
    da_riprovare = []
    fallite_su_plaud = []

    nomi = file_per_id(ledger)
    spostati = metti_da_parte_doppioni(nomi, ledger)
    if spostati:
        print(f"  Duplicates set aside in {DOPPIONI_DIR.name}/: {spostati} files")
    occupati = {p.stem for p in OUTPUT_DIR.glob("*.json")} | {
        p.stem for p in OUTPUT_DIR.glob("*.txt")
    }

    def _registra_riuscita(f_info, out_name, remote_key, text):
        nonlocal downloaded, nuove, ledger_dirty
        downloaded += 1
        nuove += 1
        if remote_key is not None:
            ledger[f_info["id"]] = _ledger_record(f_info, out_name)
            ledger_dirty = True
        print(f"OK ({len(text) / 1024:.1f}KB)")

    for i, f_info in enumerate(index):
        file_id = f_info["id"]

        if not f_info["has_transcript"]:
            skipped += 1
            continue


        out_name = (nomi.get(file_id) or [None])[0] or nome_nuovo(
            f_info["date"], f_info["filename"], file_id, occupati
        )
        occupati.add(out_name)
        out_txt = OUTPUT_DIR / f"{out_name}.txt"

        file_exists = out_txt.exists() and out_txt.stat().st_size > 100
        remote_key = _remote_version_key(f_info)
        need, reason = _needs_download(
            file_id,
            remote_key,
            ledger,
            file_exists,
            force_ids,
            oggi=oggi,

            data_file=_data_sul_disco(out_name) if file_exists else None,
            adesso=time.time(),
        )
        if reason == "fallita_invariata" and file_id in pronte_ids:
            need, reason = True, "new"

        if not need and reason == "fallita_invariata":

            fallite_su_plaud.append(
                {
                    "id": file_id,
                    "task_status": ledger[file_id].get("task_status"),
                    "durata_s": f_info["duration_sec"],
                    "richiesta_in_questo_giro": False,
                }
            )
            continue
        if not need:


            if reason.startswith("backfill") and remote_key is not None:
                ledger[file_id] = _ledger_record(f_info, out_name)
                ledger_dirty = True
            downloaded += 1


            if remote_key is None:
                consecutive_existing += 1
                if not no_early_stop and consecutive_existing >= 10:
                    remaining = len(index) - i - 1
                    print(
                        f"  Early stop: 10 consecutive existing files found, skipping {remaining} remaining files"
                    )
                    fermato_presto = True
                    break
            if (i + 1) % 50 == 0:
                print(f"  [{i + 1}/{len(index)}] ... ({downloaded} present/updated)")
            continue

        consecutive_existing = 0
        riscarico = reason in ("version_newer", "forced", PIU_VECCHIO_DELLA_VERSIONE)
        if riscarico:
            refreshed += 1
        tag = f"RE-DOWNLOAD ({reason}) " if riscarico else ""

        print(f"  [{i + 1}/{len(index)}] {tag}{out_name[:60]}...", end=" ", flush=True)
        try:
            motivo, text = _scarica_e_salva(f_info, out_name)

        except Exception as e:  # noqa: BLE001
            motivo, text = str(e)[:80], None
            if "timeout" in str(e).lower():
                print("  Pausing 5s for timeout...")
                time.sleep(5)
        if motivo is None:
            _registra_riuscita(f_info, out_name, remote_key, text)
        elif motivo.startswith(FALLITA_SU_PLAUD):
            print(f"FAILED ON PLAUD (task_status {motivo[len(FALLITA_SU_PLAUD) :]})")
            stato = int(motivo[len(FALLITA_SU_PLAUD) :])

            prima_stato = (ledger.get(file_id) or {}).get("task_status")
            if stato == pl_v4.SENZA_CODICE_V4 and isinstance(prima_stato, int):
                stato = prima_stato
            fallite_su_plaud.append(
                {
                    "id": file_id,
                    "task_status": stato,
                    "durata_s": f_info["duration_sec"],
                    "richiesta_in_questo_giro": True,
                }
            )

            if remote_key is not None:
                ledger[file_id] = _ledger_fallita(f_info, stato, ledger.get(file_id), oggi)
                ledger_dirty = True
        else:


            print(f"ERROR ({motivo}), will retry at the end")
            da_riprovare.append((i, f_info, out_name, remote_key))


        time.sleep(0.3)

    if da_riprovare:
        print(f"\nRetrying {len(da_riprovare)} failed transcriptions...")
        time.sleep(5)
    for i, f_info, out_name, remote_key in da_riprovare:
        print(f"  [{i + 1}/{len(index)}] again {out_name[:60]}...", end=" ", flush=True)
        try:
            motivo, text = _scarica_e_salva(f_info, out_name)
        except Exception as e:  # noqa: BLE001
            motivo, text = str(e)[:80], None
        if motivo is None:
            _registra_riuscita(f_info, out_name, remote_key, text)
        else:
            errors += 1
            print(f"ERR: {motivo}")
            error_list.append({"id": f_info["id"], "name": f_info["filename"], "error": motivo})
        time.sleep(0.3)


    scene_messe, scene_lette = _scene_nell_indice(index)
    if scene_messe:
        safe_write_json(INDEX_PATH, index)


    if error_list:
        safe_write_json(OUTPUT_DIR / "_errors.json", error_list)


    if ledger_dirty:
        safe_write_json(VERSION_LEDGER_PATH, ledger)


    safe_write_json(
        COVERAGE_PATH,
        {
            "generato": datetime.now().isoformat(timespec="seconds"),
            "nell_elenco": len(index),

            "totale_dichiarato": None,
            "api": data.get("api"),
            "con_trascrizione": with_trans,
            "senza_trascrizione": len(index) - with_trans,
            "sul_disco_aggiornate": downloaded,
            "scaricate_in_questo_giro": nuove,
            "riscaricate": refreshed,
            "in_errore": len(error_list),
            "errori": error_list,
            "fallite_su_plaud": len(fallite_su_plaud),

            "fallite_su_plaud_richieste": sum(
                1 for f in fallite_su_plaud if f.get("richiesta_in_questo_giro")
            ),
            "fallite_su_plaud_elenco": fallite_su_plaud,
            "doppioni_messi_da_parte": spostati,
            "doppioni_messi_da_parte_in_tutto": doppioni_in_tutto(),
            "giro_completo": not fermato_presto,

            "copie_prima_di_riscrivere": len(_COPIE_NEL_GIRO),

            "tolte_da_plaud": tolte_da_plaud,

            "scene_messe": scene_messe,
            "scene_lette_dal_dettaglio": scene_lette,
            "trascrizioni_chieste": trascrizioni,
        },
    )

    print()
    print("=" * 60)
    print("FINAL RESULT")
    print(f"  Downloaded: {downloaded}")
    print(
        f"  Refreshed:  {refreshed}  (remote version moved ahead / file older than the version / forced)"
    )
    print(f"  Skipped:    {skipped}  (no transcription on Plaud)")
    print(f"  Errors:     {errors}")
    richieste = sum(1 for f in fallite_su_plaud if f.get("richiesta_in_questo_giro"))
    print(
        f"  Failed on Plaud: {len(fallite_su_plaud)}  (the transcription is not on Plaud, see the receipt; "
        f"requested in this run {richieste}, the others at the same version as when they failed)"
    )
    print(f"  Output:     {OUTPUT_DIR}")
    print("=" * 60)



    if errors:
        print(f"plaud: {errors} files in error — run NOT complete, exit 1", flush=True)
        sys.exit(1)
    mark_last_run("plaud")


from pipeline_decorator import pipeline_step


def _parse_args():
    p = argparse.ArgumentParser(description="Plaud transcript downloader (Plaud 4.0)")


    p.add_argument(
        "--direct",
        action="store_true",
        help="Accepted and without effect: the download always uses the 4.0 API with the Mac app tokens",
    )
    p.add_argument(
        "--no-early-stop",
        action="store_true",
        help="Do not stop at 10 consecutive already-existing files, scan everything",
    )
    p.add_argument(
        "--transcribe",
        action=argparse.BooleanOptionalAction,
        default=None,
        dest="trascrivi",
        help=(
            "Ask Plaud for the missing transcriptions (default: the pipeline setting "
            "plaud.transcribe)"
        ),
    )
    p.add_argument(
        "--dry-transcriptions",
        action="store_true",
        dest="prova_trascrizioni",
        help=(
            "Say how many transcriptions it would request and how many minutes, without "
            "calling Plaud and without downloading"
        ),
    )
    p.add_argument(
        "--only-transcriptions",
        nargs="+",
        metavar="FILE_ID",
        default=None,
        dest="solo_trascrizioni",
        help="Ask for the transcription of only these file_id (for tests)",
    )
    # Older Italian names, kept as hidden aliases so existing scripts keep working.
    p.add_argument(
        "--trascrivi",
        action=argparse.BooleanOptionalAction,
        default=None,
        dest="trascrivi",
        help=argparse.SUPPRESS,
    )
    p.add_argument(
        "--prova-trascrizioni",
        action="store_true",
        dest="prova_trascrizioni",
        help=argparse.SUPPRESS,
    )
    p.add_argument(
        "--solo-trascrizioni",
        nargs="+",
        metavar="FILE_ID",
        default=None,
        dest="solo_trascrizioni",
        help=argparse.SUPPRESS,
    )
    p.add_argument(
        "--re-download",
        nargs="+",
        metavar="FILE_ID",
        default=None,
        help="Force the re-download of one or more file_id (e.g. after a speaker correction on Plaud)",
    )
    return p.parse_args()


@pipeline_step(name="l0-plaud-download", source="plaud", stage="l0", mark_run=False)
def run():
    args = _parse_args()
    trascrivi = args.trascrivi if args.trascrivi is not None else _impostazioni_plaud()["trascrivi"]
    main(
        no_early_stop=args.no_early_stop,
        re_download=args.re_download,
        trascrivi=trascrivi,
        prova_trascrizioni=args.prova_trascrizioni,
        solo_trascrizioni=args.solo_trascrizioni,
    )


if __name__ == "__main__":
    run()
