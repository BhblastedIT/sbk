#!/usr/bin/env python3
""
































from __future__ import annotations

import gzip
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

try:
    from tools.plaud.pl_write_base import (
        RenameOp,
        bersagli_rinomina,
        etichette_piu_frequenti,
        nuovo_nome,
        slot_di,
        tutta_per_riga,
    )
    from tools.plaud.pl_wt_auth import (
        TokenKind,
        decode_jwt_header,
        decode_jwt_payload,
        select_token,
        strip_bearer_prefix,
    )
except ImportError:  # pragma: no cover
    from pl_write_base import (  # type: ignore[no-redef]
        RenameOp,
        bersagli_rinomina,
        etichette_piu_frequenti,
        nuovo_nome,
        slot_di,
        tutta_per_riga,
    )
    from pl_wt_auth import (  # type: ignore[no-redef]
        TokenKind,
        decode_jwt_header,
        decode_jwt_payload,
        select_token,
        strip_bearer_prefix,
    )

_WRAPPER = Path(__file__).resolve().parent / "electron-decrypt"


_ENVELOPE = {
    "app-platform": "web",
    "edit-from": "web",
    "app-language": "en",
    "accept": "application/json, text/plain, */*",
}


class WriteError(RuntimeError):
    pass


class RigheNonValide(WriteError):
    ""










STATI_VERSIONE_NUOVA = (-1800907, -1800908)

VERSIONE, RETE, SERVIZIO = "versione", "rete", "servizio"


RIGA_PLAUD_FERMO = "plaud non risponde:"

USCITA_PLAUD_FERMO = 75


class PlaudNonRisponde(WriteError):
    ""


    def __init__(self, tipo: str, dettaglio: str):
        super().__init__(f"Plaud is not answering ({tipo}): {dettaglio}")
        self.tipo = tipo
        self.dettaglio = dettaglio


def plaud_fermo_risposta(risposta: Any) -> tuple[str, str] | None:
    ""

    if isinstance(risposta, dict) and risposta.get("status") in STATI_VERSIONE_NUOVA:
        return VERSIONE, f"status {risposta.get('status')}: {str(risposta.get('msg') or '')[:120]}"
    return None



_RETE_DI_REQUESTS = (
    "ConnectionError",
    "Timeout",
    "ConnectTimeout",
    "ReadTimeout",
    "ChunkedEncodingError",
)


def plaud_fermo(e: BaseException | None) -> tuple[str, str] | None:
    ""




    import subprocess

    visti = 0
    while e is not None and visti < 8:
        visti += 1
        if isinstance(e, PlaudNonRisponde):
            return e.tipo, e.dettaglio


        if isinstance(e, subprocess.TimeoutExpired):
            cmd = e.cmd if isinstance(e.cmd, list | tuple) else str(e.cmd or "").split()
            if Path(str((cmd or [""])[0])).name != "curl":
                return None
        if isinstance(e, urllib.error.HTTPError):
            if e.code >= 500 or e.code == 429:
                return SERVIZIO, f"HTTP {e.code}"
            return None
        if isinstance(
            e, urllib.error.URLError | TimeoutError | ConnectionError | subprocess.TimeoutExpired
        ):
            return RETE, f"{type(e).__name__}: {str(e)[:120]}"
        if type(e).__module__.startswith("requests") and type(e).__name__ in _RETE_DI_REQUESTS:
            return RETE, f"{type(e).__name__}: {str(e)[:120]}"
        e = e.__cause__
    return None


def riga_plaud_fermo(tipo: str, dettaglio: str) -> str:
    ""
    return f"{RIGA_PLAUD_FERMO} {tipo} · {' '.join(str(dettaglio).split())[:200]}"


def tipo_plaud_fermo(testo: str) -> str | None:
    ""
    for r in (testo or "").splitlines():
        r = r.strip()
        if r.lower().startswith(RIGA_PLAUD_FERMO):
            tipo = r[len(RIGA_PLAUD_FERMO) :].strip().split(" ", 1)[0]
            return tipo if tipo in (VERSIONE, RETE, SERVIZIO) else None
    return None







# Region comes from the decrypted store (apiDomain); this is only a neutral
# fallback for open-source defaults, not a regional endpoint.
_DEFAULT_API = "https://api.plaud.ai"


def load_store() -> dict[str, Any]:
    ""
    electron = _WRAPPER / "node_modules" / ".bin" / "electron"
    if not electron.exists():
        raise WriteError(f"electron wrapper missing in {_WRAPPER}")
    r = subprocess.run(
        [str(electron), "main.js"], cwd=str(_WRAPPER), capture_output=True, text=True, timeout=60
    )
    if r.returncode != 0:
        raise WriteError(f"decrypt failed: {r.stderr[:200]}")
    return json.loads(r.stdout)


def is_real_wt(wt: str | None) -> bool:
    ""


    if not wt:
        return False
    t = strip_bearer_prefix(wt)
    if t.count(".") != 2:
        return False
    typ = str(decode_jwt_header(t).get("typ", "")).upper()
    if typ == "WT":
        return True

    p = decode_jwt_payload(t)
    return bool(p) and any(p.get(k) for k in ("workspace_id", "ws", "wid"))


def get_auth(store: dict[str, Any] | None = None) -> tuple[str, str]:
    ""







    if store is None:
        try:
            from tools.plaud import pl_auth_refresh
        except ImportError:  # pragma: no cover
            import pl_auth_refresh  # type: ignore[no-redef]
        fresh = pl_auth_refresh.load_saved_wt()
        if is_real_wt(fresh):
            try:
                api = (load_store().get("apiDomain") or _DEFAULT_API).rstrip("/")
            except Exception:
                api = _DEFAULT_API
            return strip_bearer_prefix(fresh), api
    store = store or load_store()
    wt = select_token(store, TokenKind.WT)
    if not is_real_wt(wt):
        raise WriteError(
            "Invalid WT in the store (Plaud desktop app logged out / placeholder token). "
            "A one-time desktop login is needed for bootstrap, then the refresh is headless."
        )
    api = store.get("apiDomain") or _DEFAULT_API
    return strip_bearer_prefix(wt), api.rstrip("/")


def _request_id() -> str:

    import secrets

    alphabet = "0123456789abcdefghijklmnopqrstuvwxyz"
    return "".join(secrets.choice(alphabet) for _ in range(11))


def _http(method: str, api_base: str, path: str, wt: str, body: dict | None = None) -> Any:
    url = f"{api_base}{path}"
    headers = dict(_ENVELOPE)
    headers["Authorization"] = f"Bearer {wt}"
    headers["x-request-id"] = _request_id()
    headers["User-Agent"] = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        raise WriteError(f"HTTP {e.code} su {method} {path}: {e.read()[:200]!r}") from e
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"_raw": raw[:500].decode("utf-8", "replace")}







def _fetch_s3(url: str, attempts: int = 3, timeout: int = 120) -> bytes:
    ""

    last: Exception | None = None
    for i in range(attempts):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"}
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                gz = resp.headers.get("Content-Encoding") == "gzip"
            if raw[:2] == b"\x1f\x8b" or gz:
                raw = gzip.decompress(raw)
            return raw
        except (TimeoutError, urllib.error.URLError, OSError) as e:  # noqa: PERF203
            last = e
    raise WriteError(f"S3 fetch failed after {attempts} attempts: {last}") from last


def read_segments(file_id: str, wt: str, api_base: str) -> list[dict[str, Any]]:
    ""
    detail = _http("GET", api_base, f"/file/detail/{file_id}", wt)


    if fermo := plaud_fermo_risposta(detail):
        raise PlaudNonRisponde(*fermo)
    content_list = (detail.get("data") or detail).get("content_list") or detail.get(
        "content_list", []
    )
    link = None
    for item in content_list:
        if item.get("data_type") == "transaction":
            link = item.get("data_link")
            break
    if not link:
        raise WriteError("no data_link transaction in the detail (file not transcribed?)")
    segs = json.loads(_fetch_s3(link))
    if not isinstance(segs, list):
        segs = segs.get("segments") or segs.get("trans_result") or []
    return segs


def build_patch_body(segments: list[dict], rename_ops: list[RenameOp]) -> tuple[dict, int]:
    ""




    bersagli = bersagli_rinomina(segments, rename_ops)
    out: list[dict] = []
    changed = 0
    for seg in segments:
        riga = dict(seg)
        nuovo = nuovo_nome(seg, bersagli)
        if nuovo is not None:
            riga["speaker"] = nuovo
            changed += 1
        if not seg.get("original_speaker") and slot_di(seg) is not None:
            riga["original_speaker"] = slot_di(seg)
        out.append(riga)
    return {"trans_result": out, "support_mul_summ": True}, changed









POLISH_SOURCE_TYPE = "transaction_polish"


def read_source_segments(
    file_id: str, wt: str, api_base: str, data_type: str
) -> tuple[list[dict[str, Any]], str]:
    ""



    detail = _http("GET", api_base, f"/file/detail/{file_id}", wt)
    content_list = (detail.get("data") or detail).get("content_list") or []
    item = next((it for it in content_list if it.get("data_type") == data_type), None)
    if not item:
        return [], ""
    data_id = item.get("data_id", "")
    if not item.get("data_link"):
        return [], data_id
    segs = json.loads(_fetch_s3(item["data_link"]))
    if not isinstance(segs, list):
        segs = segs.get("segments") or segs.get("trans_result") or []
    return segs, data_id


def build_polish_segments(
    segments: list[dict], rename_ops: list[RenameOp]
) -> tuple[list[dict], int]:
    ""






    bersagli = bersagli_rinomina(segments, rename_ops, sovrapposizione=True)
    out: list[dict] = []
    changed = 0
    for seg in segments:
        nuovo = nuovo_nome(seg, bersagli, sovrapposizione=True)
        if nuovo is not None:
            out.append({**seg, "speaker": nuovo})
            changed += 1
        else:
            out.append(seg)
    return out, changed


def write_polish(file_id: str, source_id: str, segments: list[dict], wt: str, api_base: str) -> Any:
    ""

    body = {
        "file_id": file_id,
        "source_id": source_id,
        "source_type": POLISH_SOURCE_TYPE,
        "source_content": json.dumps(segments, ensure_ascii=False),
    }
    return _http("POST", api_base, "/ai/update_source_info", wt, body)




Prima = Callable[[dict[str, Any]], Any]








CHIAVI_CHE_PLAUD_PUO_PERDERE = frozenset({"segment_uid", "embeddingKey"})


def confronta_dopo_scrittura(mandato: list[dict], riletto: list[dict], nome: str) -> list[str]:
    ""




    if len(mandato) != len(riletto):
        return [f"{nome}: righe mandate {len(mandato)}, rilette {len(riletto)}"]
    problemi: list[str] = []
    for i, (m, r) in enumerate(zip(mandato, riletto, strict=True)):
        if not isinstance(r, dict):
            problemi.append(f"{nome} line {i}: the read-back is not an object")
            continue
        if m.get("speaker") != r.get("speaker"):
            problemi.append(f"{nome} line {i}: speaker different from the one sent")
    for chiave, n in chiavi_perse(mandato, riletto).items():
        if chiave not in CHIAVI_CHE_PLAUD_PUO_PERDERE:
            problemi.append(f"{nome}: Plaud non ridà {chiave} ({n} righe)")
    return problemi


def chiavi_perse(mandato: list[dict], riletto: list[dict]) -> dict[str, int]:
    ""


    out: Counter = Counter()
    for m, r in zip(mandato, riletto, strict=False):
        if isinstance(m, dict) and isinstance(r, dict):
            out.update(set(m) - set(r))
    return dict(sorted(out.items()))


def avvisi_della_rilettura(mandato: list[dict], riletto: list[dict]) -> dict[str, int]:
    ""
    return {
        k: n for k, n in chiavi_perse(mandato, riletto).items() if k in CHIAVI_CHE_PLAUD_PUO_PERDERE
    }




RILETTURE = 3

PAUSA_RILETTURA = 2.0


def _rileggi(file_id: str, wt: str, api: str, fonte: str) -> list[dict]:
    if fonte == "grezzo":
        return read_segments(file_id, wt, api)
    return read_source_segments(file_id, wt, api, POLISH_SOURCE_TYPE)[0]


def _verifica_dopo(
    file_id: str, wt: str, api: str, grezzo: list[dict] | None, rifinito: list[dict] | None
) -> dict[str, dict[str, int]]:
    ""



    avvisi: dict[str, dict[str, int]] = {}
    for fonte, mandato in (("grezzo", grezzo), ("rifinito", rifinito)):
        if mandato is None:
            continue
        problemi: list[str] = []


        causa: WriteError | None = None
        for giro in range(RILETTURE):
            if giro:
                time.sleep(PAUSA_RILETTURA)
            try:
                riletto = _rileggi(file_id, wt, api, fonte)
            except WriteError as e:
                problemi = [f"{fonte}: read-back failed ({str(e)[:80]})"]
                causa = e
                continue
            causa = None
            problemi = confronta_dopo_scrittura(mandato, riletto, fonte)
            if not problemi:
                perse = avvisi_della_rilettura(mandato, riletto)
                if perse:
                    avvisi[fonte] = perse
                break
        if problemi:
            raise WriteError(
                f"verifica dopo la scrittura ({RILETTURE} riletture): {len(problemi)} problemi: "
                + "; ".join(problemi[:5])
            ) from causa
    return avvisi


def avvisi_in_parole(avvisi: dict[str, dict[str, int]]) -> str:
    ""
    return "; ".join(
        f"{fonte}: Plaud non ridà " + ", ".join(f"{k} ({n} righe)" for k, n in chiavi.items())
        for fonte, chiavi in avvisi.items()
    )


def _scrivi_e_verifica(
    file_id: str,
    wt: str,
    api: str,
    raw_segs: list[dict],
    raw_body: dict | None,
    pol_segs: list[dict],
    pol_id: str,
    pol_new: list[dict] | None,
    prima: Prima | None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ""



    fonti = (["raw"] if raw_body is not None else []) + (
        ["polish"] if (pol_new is not None and pol_id) else []
    )
    if not fonti:
        raise WriteError("abort-zero-match: nothing to write (polished without an id), not writing")
    copia_grezzo = _backup_segments(file_id, raw_segs, fonte="raw") if raw_segs else None
    copia_rifinito = _backup_segments(file_id, pol_segs, fonte="polish") if pol_segs else None
    info = {"fonti": fonti, "copia_grezzo": copia_grezzo, "copia_rifinito": copia_rifinito}
    if extra:
        info.update(extra)
    if prima is not None:
        prima(info)
    resp_raw = _http("PATCH", api, f"/file/{file_id}", wt, raw_body) if "raw" in fonti else None
    resp_pol = write_polish(file_id, pol_id, pol_new, wt, api) if "polish" in fonti else None
    avvisi = _verifica_dopo(
        file_id,
        wt,
        api,
        raw_body["trans_result"] if "raw" in fonti else None,
        pol_new if "polish" in fonti else None,
    )
    if avvisi:
        print(f"  Avviso: {avvisi_in_parole(avvisi)}")
    return {
        "dry_run": False,
        "fonti": fonti,
        "copia_grezzo": copia_grezzo,
        "copia_rifinito": copia_rifinito,
        "raw_resp": str(resp_raw)[:80],
        "polish_resp": str(resp_pol)[:80],
        "avvisi": avvisi,
    }


def do_apply_both(
    file_id: str, rename_ops: list[RenameOp], apply: bool, *, prima: Prima | None = None
) -> dict[str, Any]:
    ""









    wt, api = get_auth()
    raw_segs = read_segments(file_id, wt, api)
    tutte = len(rename_ops)
    rename_ops = [op for op in rename_ops if not tutta_per_riga(raw_segs, op)]
    lasciate = tutte - len(rename_ops)
    raw_body, raw_changed = build_patch_body(raw_segs, rename_ops)
    pol_segs, pol_id = read_source_segments(file_id, wt, api, POLISH_SOURCE_TYPE)
    pol_new, pol_changed = build_polish_segments(pol_segs, rename_ops)
    if raw_changed == 0 and pol_changed == 0:
        raise WriteError(
            "abort-zero-match: no segment matches (raw+polish), not writing"
            + (f" ({lasciate} voci tutte scritte per riga, lasciate)" if lasciate else "")
        )
    fonti = (["raw"] if raw_changed else []) + (["polish"] if (pol_changed and pol_id) else [])
    if not apply:
        print(
            f"DRY-RUN: raw {raw_changed} segments, polish {pol_changed} segments. "
            "No write. Use --apply to write."
        )
        return {
            "dry_run": True,
            "raw_changed": raw_changed,
            "polish_changed": pol_changed,
            "fonti": fonti,
        }
    esito = _scrivi_e_verifica(
        file_id,
        wt,
        api,
        raw_segs,
        raw_body if raw_changed else None,
        pol_segs,
        pol_id,
        pol_new if pol_changed else None,
        prima,
    )
    print(f"APPLY both: raw={raw_changed} polish={pol_changed}")
    return {**esito, "raw_changed": raw_changed, "polish_changed": pol_changed}







def _slot_generico(slot: Any) -> bool:
    ""
    parti = str(slot).split(" ")
    return len(parti) == 2 and parti[0] == "Speaker" and parti[1].isdigit()


def _chiave_riga(slot: Any, start: Any, end: Any) -> str:
    ""


    detto = slot if _slot_generico(slot) else "una voce con un nome"
    return f"({detto}, {start}, {end})"


def build_row_patch(segments: list[dict], righe: list[dict]) -> tuple[dict, list[dict]]:
    ""










    per_chiave: dict[tuple, list[int]] = {}
    for i, seg in enumerate(segments):
        if isinstance(seg, dict):
            per_chiave.setdefault(
                (slot_di(seg), seg.get("start_time"), seg.get("end_time")), []
            ).append(i)
    problemi: list[str] = []
    scelte: dict[int, dict] = {}
    for r in righe:
        chiave = (r.get("slot"), r.get("start_time"), r.get("end_time"))
        detta = _chiave_riga(*chiave)
        if "speaker_ora" not in r or r.get("speaker_ora") is None:
            problemi.append(f"line {detta} without speaker_ora")
            continue
        if not isinstance(r.get("nome"), str) or not r["nome"].strip():
            problemi.append(f"line {detta} without a name to write")
            continue
        candidati = per_chiave.get(chiave, [])
        uid = r.get("segment_uid")
        if uid is not None:
            candidati = [i for i in candidati if segments[i].get("segment_uid") == uid]
        if not candidati:
            problemi.append(f"line {detta} missing from the raw")
            continue
        if len(candidati) > 1:
            problemi.append(f"line {detta} twice in the raw ({len(candidati)} lines)")
            continue
        i = candidati[0]
        if i in scelte:
            problemi.append(f"line {detta} twice in the plan")
            continue
        if segments[i].get("speaker") != r["speaker_ora"]:
            problemi.append(f"line {detta}: speaker in the raw different from the expected one")
            continue
        scelte[i] = r
    if problemi:
        raise RigheNonValide(
            f"line-by-line plan not valid, no writing: {len(problemi)} problems: "
            + "; ".join(problemi[:5])
        )
    out: list[dict] = []
    cambi: list[dict] = []
    for i, seg in enumerate(segments):
        riga = dict(seg) if isinstance(seg, dict) else seg
        r = scelte.get(i)
        if r is not None and r["nome"] != seg.get("speaker"):
            riga["speaker"] = r["nome"]
            if not seg.get("original_speaker") and slot_di(seg) is not None:
                riga["original_speaker"] = slot_di(seg)
            cambi.append(
                {
                    "indice": i,
                    "slot": slot_di(seg),
                    "start_time": seg.get("start_time"),
                    "end_time": seg.get("end_time"),
                    "segment_uid": seg.get("segment_uid"),
                    "prima": seg.get("speaker"),
                    "dopo": r["nome"],
                }
            )
        out.append(riga)
    return {"trans_result": out, "support_mul_summ": True}, cambi


def _numero(x: Any) -> float | None:
    return float(x) if isinstance(x, int | float) and not isinstance(x, bool) else None


def _unione(intervalli: list[tuple[float, float]], s: float, e: float) -> float:
    ""
    tagliati = sorted((max(a, s), min(b, e)) for a, b in intervalli if min(b, e) > max(a, s))
    tot, fin = 0.0, s
    for a, b in tagliati:
        if b > fin:
            tot += b - max(a, fin)
            fin = b
    return tot


def build_polish_rows(
    segments: list[dict], cambi: list[dict], grezzo: list[dict] | None = None
) -> tuple[list[dict], int]:
    ""








    sotto: list[tuple[float, float, Any]] = []
    for g in grezzo or []:
        if isinstance(g, dict):
            gs, ge = _numero(g.get("start_time")), _numero(g.get("end_time"))
            if gs is not None and ge is not None:
                sotto.append((gs, ge, g.get("speaker")))
    out: list[dict] = []
    changed = 0
    for seg in segments:
        if not isinstance(seg, dict):
            out.append(seg)
            continue
        s, e = _numero(seg.get("start_time")), _numero(seg.get("end_time"))
        if s is None or e is None or e <= s:
            out.append(seg)
            continue
        per_nome: dict[str, list[tuple[float, float]]] = {}
        for c in cambi:
            cs, ce = _numero(c.get("start_time")), _numero(c.get("end_time"))
            if cs is None or ce is None or min(e, ce) <= max(s, cs):
                continue
            if seg.get("speaker") != c.get("prima"):
                continue
            if seg.get("original_speaker") and seg.get("original_speaker") != c.get("slot"):
                continue
            per_nome.setdefault(c["dopo"], []).append((cs, ce))
        nome = next(iter(per_nome)) if len(per_nome) == 1 else None
        if nome is not None and nome != seg.get("speaker"):
            if grezzo is not None:
                sicuro = all(sp == nome for gs, ge, sp in sotto if min(e, ge) > max(s, gs))
            else:
                sicuro = _unione(per_nome[nome], s, e) >= e - s
            if sicuro:
                out.append({**seg, "speaker": nome})
                changed += 1
                continue
        out.append(seg)
    return out, changed


def do_relabel_rows(
    file_id: str, righe: list[dict], apply: bool, *, prima: Prima | None = None
) -> dict[str, Any]:
    ""




    wt, api = get_auth()
    raw_segs = read_segments(file_id, wt, api)
    raw_body, cambi = build_row_patch(raw_segs, righe)
    pol_segs, pol_id = read_source_segments(file_id, wt, api, POLISH_SOURCE_TYPE)
    pol_new, pol_changed = build_polish_rows(pol_segs, cambi, raw_body["trans_result"])
    if not cambi:
        raise WriteError("abort-zero-match: no line of the plan changes, not writing")
    fonti = ["raw"] + (["polish"] if (pol_changed and pol_id) else [])
    if not apply:
        print(
            f"DRY-RUN lines: raw {len(cambi)} lines, polish {pol_changed} lines. No writing."
        )
        return {
            "dry_run": True,
            "raw_changed": len(cambi),
            "polish_changed": pol_changed,
            "fonti": fonti,
            "cambi": cambi,
        }
    esito = _scrivi_e_verifica(
        file_id,
        wt,
        api,
        raw_segs,
        raw_body,
        pol_segs,
        pol_id,
        pol_new if pol_changed else None,
        prima,
        {"cambi": cambi},
    )
    print(f"APPLY lines: raw={len(cambi)} polish={pol_changed}")
    return {**esito, "raw_changed": len(cambi), "polish_changed": pol_changed, "cambi": cambi}


def parse_rename_arg(arg: str) -> RenameOp:
    ""
    if "=" not in arg:
        raise WriteError(f"rename format expected 'Speaker N=Name', got {arg!r}")
    sid, name = arg.split("=", 1)
    return RenameOp(speaker_id=sid.strip(), new_name=name.strip())







def current_labels(segments: list[dict]) -> dict[str, str]:
    ""

    return {slot: sp for slot, sp in etichette_piu_frequenti(segments).items() if slot}


def do_diff(file_id: str, rename_ops: list[RenameOp]) -> None:
    wt, api = get_auth()
    segs = read_segments(file_id, wt, api)
    _body, changed = build_patch_body(segs, rename_ops)
    labels = current_labels(segs)
    print(f"File {file_id}: {len(segs)} segments. Current speakers: {labels}")
    for op in rename_ops:
        cur = labels.get(op.speaker_id, "(absent)")
        print(f"  {op.speaker_id}: '{cur}' -> '{op.new_name}'")
    print(f"Segments that would change: {changed}")
    if changed == 0:
        print("ABORT: zero segments match (no original_speaker corresponds).")


def do_apply(file_id: str, rename_ops: list[RenameOp], apply: bool) -> dict[str, Any]:
    wt, api = get_auth()
    segs = read_segments(file_id, wt, api)
    body, changed = build_patch_body(segs, rename_ops)
    if changed == 0:
        raise WriteError("abort-zero-match: no segment matches, not writing")
    if not apply:
        print(
            f"DRY-RUN: {changed} segments would change. No write. Use --apply to write."
        )
        return {"dry_run": True, "changed": changed}

    _backup_segments(file_id, segs)
    print(f"APPLY: PATCH /file/{file_id} ({changed} segments)...")
    resp = _http("PATCH", api, f"/file/{file_id}", wt, body)
    print(f"  PATCH ok. Response: {str(resp)[:120]}")
    return {"dry_run": False, "changed": changed, "response": resp}


def _backup_segments(file_id: str, segments: list[dict], fonte: str = "raw") -> str:
    ""



    try:
        from tools.plaud import pl_backup
    except ImportError:  # pragma: no cover
        import pl_backup  # type: ignore[no-redef]

    raw = json.dumps(segments, ensure_ascii=False).encode("utf-8")
    res = pl_backup.backup_transcript(
        file_id,
        lambda _id: raw,
        backup_dir=pl_backup.DEFAULT_BACKUP_DIR,
        ledger_path=pl_backup.DEFAULT_LEDGER_PATH,
        meta={"fonte": fonte},
    )
    print(f"  Backup {fonte}: {res.sha256_pre[:12]}... ({res.byte_len} byte)")
    return str(res.backup_path)


def do_roundtrip(file_id: str, speaker_id: str, apply: bool) -> None:
    ""


    wt, api = get_auth()
    segs = read_segments(file_id, wt, api)
    labels = current_labels(segs)
    original = labels.get(speaker_id)
    if original is None:
        raise WriteError(f"{speaker_id} not present in the file. Speakers: {labels}")
    sentinel = "__ROUNDTRIP_TEST__"
    print(f"Round-trip on {file_id}: {speaker_id} '{original}' -> '{sentinel}' -> '{original}'")
    if not apply:
        print("DRY-RUN: no write. Use --apply to run the real round-trip.")
        return

    do_apply(file_id, [RenameOp(speaker_id=speaker_id, new_name=sentinel)], apply=True)

    segs_b = read_segments(file_id, wt, api)
    lab_b = current_labels(segs_b).get(speaker_id)
    print(f"  Check after write: {speaker_id} = '{lab_b}' (expected '{sentinel}')")
    ok_b = lab_b == sentinel

    emb_before = sum(1 for s in segs if s.get("embeddingKey"))
    emb_after = sum(1 for s in segs_b if s.get("embeddingKey"))
    print(
        f"  embeddingKey: before {emb_before}, after {emb_after} (preserved: {emb_before == emb_after})"
    )

    do_apply(file_id, [RenameOp(speaker_id=speaker_id, new_name=original)], apply=True)
    segs_a = read_segments(file_id, wt, api)
    lab_a = current_labels(segs_a).get(speaker_id)
    ok_a = lab_a == original
    print(f"  Check after revert: {speaker_id} = '{lab_a}' (expected '{original}')")
    print(
        f"ROUND-TRIP RESULT: write={'OK' if ok_b else 'FAIL'} revert={'OK' if ok_a else 'FAIL'} "
        f"net-zero={'OK' if ok_a else 'WARNING'}"
    )


def _leggi_copia(percorso: str | None) -> list[dict] | None:
    if not percorso:
        return None
    try:
        from tools.plaud.pl_backup import iter_segments
    except ImportError:  # pragma: no cover
        from pl_backup import iter_segments  # type: ignore[no-redef]
    p = Path(percorso)
    if not p.exists():
        raise WriteError(f"copy named in the history not found: {p.name}")
    return iter_segments(json.loads(p.read_text(encoding="utf-8")))


def _righe_diverse(a: list[dict], b: list[dict]) -> int:
    return sum(1 for x, y in zip(a, b, strict=False) if x != y) + abs(len(a) - len(b))




NomeNostro = Callable[[dict, dict], bool]


def _sovrapposte(a: Any, b: Any, s: Any, e: Any) -> bool:
    a, b, s, e = _numero(a), _numero(b), _numero(s), _numero(e)
    return None not in (a, b, s, e) and a < e and b > s  # type: ignore[operator]


def nome_nostro(voce: dict) -> NomeNostro | None:
    ""




    if voce.get("kind") == "rename" and isinstance(voce.get("ops"), dict):
        mappa = {slot: op.get("new") for slot, op in voce["ops"].items() if isinstance(op, dict)}
        return lambda copia, ora: (
            slot_di(copia) in mappa and ora.get("speaker") == mappa[slot_di(copia)]
        )
    per_slot = voce.get("righe_per_slot")
    if isinstance(per_slot, dict):
        scritte = [
            (slot, r.get("start_time"), r.get("end_time"), r.get("dopo"))
            for slot, blocco in per_slot.items()
            if isinstance(blocco, dict)
            for r in blocco.get("righe") or []
            if isinstance(r, dict)
        ]
        return lambda copia, ora: any(
            slot == slot_di(copia)
            and dopo == ora.get("speaker")
            and _sovrapposte(copia.get("start_time"), copia.get("end_time"), s, e)
            for slot, s, e, dopo in scritte
        )
    return None


def _riga_altro_cambiato(copia: Any, ora: Any, nostro: NomeNostro | None = None) -> bool:
    ""




    if not isinstance(copia, dict) or not isinstance(ora, dict):
        return copia != ora
    for k, v in ora.items():
        if k == "speaker" or (k == "original_speaker" and k not in copia):
            continue
        if k not in copia or copia[k] != v:
            return True
    if nostro is not None and copia.get("speaker") != ora.get("speaker"):
        return not nostro(copia, ora)
    return False


def righe_altro_cambiato(copia: list, ora: list, voce: dict | None = None) -> int:
    ""



    nostro = nome_nostro(voce) if voce else None
    return sum(
        1 for x, y in zip(copia, ora, strict=False) if _riga_altro_cambiato(x, y, nostro)
    ) + abs(len(copia) - len(ora))


def rifinito_all_indietro(segments: list, ops: dict[str, Any]) -> tuple[list, int]:
    ""


    mappa = {
        slot: (op["old"], op["new"])
        for slot, op in (ops or {}).items()
        if isinstance(op, dict) and op.get("old") and op.get("new")
    }
    out: list = []
    n = 0
    for seg in segments:
        m = mappa.get(seg.get("original_speaker")) if isinstance(seg, dict) else None
        if m is not None and seg.get("speaker") == m[1]:
            out.append({**seg, "speaker": m[0]})
            n += 1
        else:
            out.append(seg)
    return out, n


def do_ritorna(
    file_id: str,
    applica: bool = False,
    *,
    anche_modifiche: bool = False,
    storia_path: Path | None = None,
    ledger_path: Path | None = None,
) -> dict[str, Any]:
    ""















    try:
        from tools.plaud import pl_backup
        from tools.plaud import pl_write_history as H
    except ImportError:  # pragma: no cover
        import pl_backup  # type: ignore[no-redef]
        import pl_write_history as H  # type: ignore[no-redef]

    storia = H.load_history(storia_path)
    piano = H.piano_ritorno(
        file_id,
        storia,
        pl_backup.read_ledger(ledger_path or pl_backup.DEFAULT_LEDGER_PATH),
    )
    if not piano:
        raise WriteError("no write to undo on this recording in the history")
    voce = next(
        (
            e
            for e in storia
            if isinstance(e, dict)
            and e.get("file_id") == file_id
            and e.get("ts") == piano["voce_ts"]
            and e.get("kind") == piano.get("kind")
        ),
        {},
    )
    toccate = voce.get("sources") or voce.get("fonti")
    torna_grezzo = not toccate or "raw" in toccate
    torna_rifinito = not toccate or "polish" in toccate
    grezzo: list[dict] | None = None
    if torna_grezzo:
        if not piano.get("copia_grezzo"):
            raise WriteError(
                "no copy of the raw for the last write of this recording"
            )
        grezzo = _leggi_copia(piano["copia_grezzo"])
        if not grezzo:
            raise WriteError(
                "the copy of the raw is empty or can't be read as lines: the raw is not put back"
            )
    rifinito = _leggi_copia(piano.get("copia_rifinito")) if torna_rifinito else None
    if not rifinito:
        rifinito = None
    wt, api = get_auth()
    ora_grezzo = read_segments(file_id, wt, api)
    ora_rif, pol_id = read_source_segments(file_id, wt, api, POLISH_SOURCE_TYPE)
    rifinito_non_torna = torna_rifinito and rifinito is None
    pol_new: list[dict] | None = rifinito
    rif_diverse = _righe_diverse(rifinito, ora_rif) if rifinito is not None else 0
    if rifinito_non_torna and voce.get("kind") == "rename" and ora_rif:
        indietro, rif_diverse = rifinito_all_indietro(ora_rif, voce.get("ops") or {})
        pol_new = indietro if rif_diverse else None
    conti = {
        "righe_grezzo_diverse": _righe_diverse(grezzo, ora_grezzo) if grezzo is not None else 0,
        "righe_rifinito_diverse": rif_diverse,
        "rifinito_non_torna": rifinito_non_torna,
        "righe_altro_cambiato": (righe_altro_cambiato(grezzo, ora_grezzo, voce) if grezzo else 0)
        + (righe_altro_cambiato(rifinito, ora_rif, voce) if rifinito else 0),
    }
    frase_rifinito = (
        " The polished version doesn't come back from the copy (there is none): it is renamed back only on the lines that still have the name"
        " written." if rifinito_non_torna else ""
    )
    frase_altro = (
        f" {conti['righe_altro_cambiato']} righe hanno cambiato dopo la scrittura qualcosa che la scrittura non aveva"
        " cambiato (un testo, un tempo, un nome messo a mano): il ritorno le riporterebbe come erano, serve"
        " --anche-modifiche." if conti["righe_altro_cambiato"] else ""
    )
    if not applica:
        print(
            f"DRY RUN: going back to before the write of {piano['voce_ts']}: raw "
            f"{conti['righe_grezzo_diverse']} lines different, polished {conti['righe_rifinito_diverse']}."
            f"{frase_rifinito}{frase_altro} No writing. Use --applica to put the copy back."
        )
        return {"dry_run": True, **piano, **conti}
    if conti["righe_altro_cambiato"] and not anche_modifiche:
        raise WriteError(
            f"ritorno fermo: {conti['righe_altro_cambiato']} righe hanno cambiato dopo la scrittura qualcosa che la "
            "scrittura non aveva cambiato (un testo, un tempo, un nome messo a mano), e la copia le riporterebbe come "
            "erano. Serve --anche-modifiche per rimetterla comunque"
        )
    if grezzo is None and pol_new is None:
        raise WriteError(
            "nothing to put back: the write did not touch anything that can be brought back"
        )
    stato: dict[str, Any] = {}

    def prima(info: dict[str, Any]) -> None:
        e = H.record_ritorno(
            file_id,
            piano["voce_ts"],
            info["fonti"],
            copia_grezzo=info["copia_grezzo"],
            copia_rifinito=info["copia_rifinito"],
            path=storia_path,
        )
        stato["ts"] = e["ts"]

    try:
        esito = _scrivi_e_verifica(
            file_id,
            wt,
            api,
            ora_grezzo,
            {"trans_result": grezzo, "support_mul_summ": True} if grezzo is not None else None,
            ora_rif,
            pol_id,
            pol_new,
            prima,
        )
    except WriteError as e:
        if "ts" in stato:
            H.record_esito(file_id, stato["ts"], "errore", dettaglio=str(e)[:300], path=storia_path)
        raise
    except Exception as e:  # noqa: BLE001 - the network dropping or a broken link after the going-back entry: outcome and move on
        if "ts" in stato:
            H.record_esito(
                file_id,
                stato["ts"],
                "errore",
                dettaglio=f"{type(e).__name__}: {e}"[:300],
                path=storia_path,
            )
        raise
    avviso = avvisi_in_parole(esito.get("avvisi") or {})
    H.record_esito(
        file_id,
        stato["ts"],
        "fatto",
        dettaglio=f"avviso: {avviso}" if avviso else None,
        path=storia_path,
    )
    print(
        f"GOING BACK done: {'+'.join(esito['fonti'])}"
        + (
            " (the polished version had no copy: renamed back)"
            if rifinito_non_torna and pol_new
            else ""
        )
        + (
            " (the polished version had no copy and did not come back)"
            if rifinito_non_torna and not pol_new
            else ""
        )
    )
    return {**esito, **piano, **conti}


def _main() -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Plaud write client (speaker rename)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    pd = sub.add_parser("diff")
    pd.add_argument("file_id")
    pd.add_argument("renames", nargs="+")
    pa = sub.add_parser("apply")
    pa.add_argument("file_id")
    pa.add_argument("renames", nargs="+")
    pa.add_argument("--apply", action="store_true")
    pb = sub.add_parser("apply-both", help="rename on RAW + POLISHED (transcriptions)")
    pb.add_argument("file_id")
    pb.add_argument("renames", nargs="+")
    pb.add_argument("--apply", action="store_true")
    pr = sub.add_parser("roundtrip")
    pr.add_argument("file_id")
    pr.add_argument("speaker_id")
    pr.add_argument("--apply", action="store_true")
    pt = sub.add_parser(
        "ritorna", help="puts back the copy from before the last write (dry run without --applica)"
    )
    pt.add_argument("file_id")
    pt.add_argument("--applica", action="store_true")
    pt.add_argument(
        "--anche-modifiche",
        action="store_true",
        help="rimette la copia anche dove dopo la scrittura e' cambiato altro (un testo, un tempo, un nome messo a mano)",
    )
    args = ap.parse_args()

    if args.cmd == "diff":
        do_diff(args.file_id, [parse_rename_arg(a) for a in args.renames])
    elif args.cmd == "apply":
        do_apply(args.file_id, [parse_rename_arg(a) for a in args.renames], apply=args.apply)
    elif args.cmd == "apply-both":
        do_apply_both(args.file_id, [parse_rename_arg(a) for a in args.renames], apply=args.apply)
    elif args.cmd == "roundtrip":
        do_roundtrip(args.file_id, args.speaker_id, apply=args.apply)
    elif args.cmd == "ritorna":
        do_ritorna(args.file_id, applica=args.applica, anche_modifiche=args.anche_modifiche)
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
