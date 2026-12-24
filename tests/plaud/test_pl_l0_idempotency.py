""








import importlib.util
import json
import os
import time
from pathlib import Path

import pytest


_MODULE_PATH = Path(
    os.environ.get(
        "PL_L0_SCRIPT",
        Path(__file__).resolve().parents[2] / "tools" / "plaud" / "pl-l0-download.py",
    )
)


@pytest.fixture(scope="module")
def dl():
    spec = importlib.util.spec_from_file_location("pl_l0_download", _MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module





def test_version_key_prefers_version_ms(dl):
    assert dl._remote_version_key({"version_ms": 5, "edit_time": 9}) == ("version_ms", 5)


def test_version_key_falls_back_to_edit_time(dl):
    assert dl._remote_version_key({"version_ms": None, "edit_time": 100}) == ("edit_time", 100)


def test_version_key_none_when_no_signal(dl):

    assert dl._remote_version_key({}) is None





def test_never_seen_file_is_downloaded(dl):

    assert dl._needs_download("f1", ("version_ms", 5), {}, file_exists=False, force_ids=set()) == (
        True,
        "new",
    )


def test_same_version_is_skipped(dl):

    ledger = {"f1": {"version_ms": 5}}
    assert dl._needs_download(
        "f1", ("version_ms", 5), ledger, file_exists=True, force_ids=set()
    ) == (
        False,
        "unchanged",
    )


def test_newer_version_is_redownloaded(dl):

    ledger = {"f1": {"version_ms": 5}}
    assert dl._needs_download(
        "f1", ("version_ms", 6), ledger, file_exists=True, force_ids=set()
    ) == (
        True,
        "version_newer",
    )


def test_edit_time_newer_is_redownloaded(dl):

    ledger = {"f1": {"edit_time": 100}}
    assert dl._needs_download(
        "f1", ("edit_time", 250), ledger, file_exists=True, force_ids=set()
    ) == (
        True,
        "version_newer",
    )


def test_forced_redownload_overrides_everything(dl):

    ledger = {"f1": {"version_ms": 5}}
    assert dl._needs_download(
        "f1", ("version_ms", 5), ledger, file_exists=True, force_ids={"f1"}
    ) == (
        True,
        "forced",
    )


def test_legacy_mode_skips_existing_without_version(dl):

    assert dl._needs_download("f1", None, {}, file_exists=True, force_ids=set()) == (
        False,
        "legacy_exists",
    )


def test_existing_file_unknown_to_ledger_backfills_not_downloads(dl):


    decision, reason = dl._needs_download(
        "f1", ("version_ms", 5), {}, file_exists=True, force_ids=set()
    )
    assert decision is False
    assert reason.startswith("backfill")


def test_ledger_record_captures_all_signals(dl):
    rec = dl._ledger_record({"version_ms": 5, "edit_time": 100, "version": 3}, "2026-01-01_meeting")
    assert rec["version_ms"] == 5
    assert rec["edit_time"] == 100
    assert rec["out_name"] == "2026-01-01_meeting"









V_MS = 1_765_000_000_000
V_S = V_MS / 1000
ORA_S = V_S + 30 * 86_400
UN_GIORNO = 86_400


def _decidi(dl, ledger, data_file, remote_key=("version_ms", V_MS), **altro):
    return dl._needs_download(
        "f1",
        remote_key,
        ledger,
        altro.pop("file_exists", True),
        altro.pop("force_ids", set()),
        data_file=data_file,
        adesso=altro.pop("adesso", ORA_S),
        **altro,
    )


def test_registro_che_non_conosce_il_file_e_file_piu_vecchio_si_riscarica(dl):
    assert _decidi(dl, {}, V_S - UN_GIORNO) == (True, dl.PIU_VECCHIO_DELLA_VERSIONE)


def test_registro_che_non_conosce_il_file_e_file_piu_recente_resta(dl):
    assert _decidi(dl, {}, V_S + UN_GIORNO) == (False, "backfill_new_record")


def test_registro_alla_stessa_versione_e_file_piu_vecchio_si_riscarica(dl):
    assert _decidi(dl, {"f1": {"version_ms": V_MS}}, V_S - UN_GIORNO) == (
        True,
        dl.PIU_VECCHIO_DELLA_VERSIONE,
    )


def test_registro_alla_stessa_versione_e_file_piu_recente_resta(dl):
    assert _decidi(dl, {"f1": {"version_ms": V_MS}}, V_S + UN_GIORNO) == (False, "unchanged")


def test_registro_senza_il_campo_e_file_piu_vecchio_si_riscarica(dl):
    assert _decidi(dl, {"f1": {"edit_time": V_S}}, V_S - UN_GIORNO) == (
        True,
        dl.PIU_VECCHIO_DELLA_VERSIONE,
    )
    assert _decidi(dl, {"f1": {"edit_time": V_S}}, V_S + UN_GIORNO) == (
        False,
        "backfill_missing_kind",
    )


def test_edit_time_in_secondi_vale_come_version_ms(dl):
    chiave = ("edit_time", int(V_S))
    assert _decidi(dl, {}, V_S - UN_GIORNO, remote_key=chiave) == (
        True,
        dl.PIU_VECCHIO_DELLA_VERSIONE,
    )
    assert _decidi(dl, {}, V_S + UN_GIORNO, remote_key=chiave) == (False, "backfill_new_record")


def test_dopo_il_riscarico_il_file_ha_la_data_di_adesso_e_non_si_riscarica(dl):
    ""
    ledger = {"f1": dl._ledger_record({"version_ms": V_MS, "edit_time": int(V_S)}, "x")}
    assert _decidi(dl, ledger, ORA_S) == (False, "unchanged")


def test_dentro_il_margine_non_e_piu_vecchio(dl):
    ""

    m = dl.MARGINE_DATA_FILE_S
    assert _decidi(dl, {}, V_S - m + 1) == (False, "backfill_new_record")
    assert _decidi(dl, {}, V_S - m - 1) == (True, dl.PIU_VECCHIO_DELLA_VERSIONE)


def test_senza_la_data_del_file_tutto_come_prima(dl):
    assert _decidi(dl, {}, None) == (False, "backfill_new_record")
    assert _decidi(dl, {"f1": {"version_ms": V_MS}}, None) == (False, "unchanged")
    assert _decidi(dl, {"f1": {"edit_time": V_S}}, None) == (False, "backfill_missing_kind")


def test_versione_che_non_e_una_data_tutto_come_prima(dl):
    ""
    assert _decidi(dl, {}, 1.0, remote_key=("version_ms", 5)) == (False, "backfill_new_record")
    assert _decidi(dl, {"f1": {"version_ms": 5}}, 1.0, remote_key=("version_ms", 5)) == (
        False,
        "unchanged",
    )
    assert _decidi(dl, {}, 1.0, remote_key=("version_ms", True)) == (False, "backfill_new_record")
    assert _decidi(dl, {}, 1.0, remote_key=("version_ms", "1765000000000")) == (
        False,
        "backfill_new_record",
    )


def test_versione_nel_futuro_tutto_come_prima(dl):
    ""
    assert _decidi(dl, {}, V_S - UN_GIORNO, adesso=V_S - 3600) == (False, "backfill_new_record")


def test_senza_segnale_di_versione_tutto_come_prima(dl):
    assert _decidi(dl, {}, V_S - UN_GIORNO, remote_key=None) == (False, "legacy_exists")


def test_i_rami_di_prima_restano_con_la_data_del_file(dl):
    vecchio = V_S - UN_GIORNO
    assert _decidi(dl, {"f1": {"version_ms": V_MS - 1}}, vecchio) == (True, "version_newer")
    assert _decidi(dl, {"f1": {"version_ms": V_MS}}, vecchio, force_ids={"f1"}) == (True, "forced")
    assert _decidi(dl, {}, None, file_exists=False) == (True, "new")
    fallita = {"f1": {"version_ms": V_MS, "fallita_su_plaud": True, "richiesta_il": "2026-12-04"}}
    assert _decidi(dl, fallita, None, file_exists=False, oggi="2026-12-04") == (
        False,
        "fallita_invariata",
    )


def test_una_fallita_su_plaud_alla_stessa_versione_non_si_richiede_a_ogni_giro(dl):
    ""

    fallita = {"f1": {"version_ms": V_MS, "fallita_su_plaud": True}}
    assert _decidi(dl, fallita, V_S - UN_GIORNO) == (False, "unchanged")
    assert _decidi(dl, fallita, V_S - UN_GIORNO, remote_key=("version_ms", V_MS + 1)) == (
        True,
        "version_newer",
    )





class _FintaApi:
    ""

    def __init__(self, registrazioni):
        self.registrazioni = registrazioni

    def __call__(self, path, timeout=30):
        assert path.startswith("/file-app/v4/recordings/all?"), path
        voci = [
            {
                "file_id": f"of_{r['id']}",
                "name": r["filename"],
                "duration_ms": r["duration"],
                "created_at_show_ms": r["start_time"],
                "version_ms": r["version_ms"],
                "file_transcription_status": 1 if r.get("is_trans") else None,
            }
            for r in self.registrazioni
        ]
        return {"status": 0, "data": {"items": voci, "next_cursor": None}}


@pytest.fixture
def giro(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("pl_l0_download_data_file", _MODULE_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(mod, "INDEX_PATH", tmp_path / "_file_index.json")
    monkeypatch.setattr(mod, "VERSION_LEDGER_PATH", tmp_path / "_version_ledger.json")
    monkeypatch.setattr(mod, "COVERAGE_PATH", tmp_path / "_coverage.json")
    monkeypatch.setattr(mod, "DOPPIONI_DIR", tmp_path / "_doppioni")
    monkeypatch.setattr(mod, "get_token_direct", lambda: "Bearer finto")
    monkeypatch.setattr(mod.time, "sleep", lambda _s: None)
    monkeypatch.setattr(mod, "mark_last_run", lambda nome: None)
    return mod



TRASCRIZIONE = [{"speaker": "Speaker 1", "content": "testo della registrazione " * 20}]
NOME = "2026-10-15_Registrazione 1"


def _plaud(giro, monkeypatch, versione_ms):
    reg = {
        "id": "r0001",
        "filename": "Registrazione 1",
        "duration": 60_000,
        "start_time": 1_792_065_600_000,
        "is_trans": True,
        "scene": 1,
        "version_ms": versione_ms,
        "edit_time": versione_ms // 1000,
        "version": versione_ms // 1000,
    }
    monkeypatch.setattr(giro, "api_get_direct", _FintaApi([reg]))
    chiamate: list[str] = []

    def trascrizione(file_id):
        chiamate.append(file_id)
        return TRASCRIZIONE

    monkeypatch.setattr(giro, "fetch_transcript_direct", trascrizione)
    return chiamate


def _file_sul_disco(cartella, data_s):
    ""
    js = cartella / f"{NOME}.json"
    js.write_text(json.dumps(TRASCRIZIONE, indent=2, ensure_ascii=False), encoding="utf-8")
    txt = cartella / f"{NOME}.txt"
    txt.write_text("# Registrazione 1\n# Date: x\n# Duration: 60s\n# ID: r0001\n\n" + "x" * 200)
    for p in (js, txt):
        os.utime(p, (data_s, data_s))
    return js, txt


def test_nel_giro_un_file_piu_vecchio_sconosciuto_al_registro_si_riscarica_una_volta(
    giro, monkeypatch, tmp_path
):
    ""


    adesso = time.time()
    versione_ms = int((adesso - UN_GIORNO) * 1000)
    js, _txt = _file_sul_disco(tmp_path, adesso - 10 * UN_GIORNO)
    chiamate = _plaud(giro, monkeypatch, versione_ms)
    giro.main()
    assert chiamate == ["r0001"]
    registro = json.loads((tmp_path / "_version_ledger.json").read_text())
    assert registro["r0001"]["version_ms"] == versione_ms
    ricevuta = json.loads((tmp_path / "_coverage.json").read_text())
    assert ricevuta["riscaricate"] == 1
    assert js.stat().st_mtime < adesso - 9 * UN_GIORNO, "il .json uguale resta con la data di prima"
    chiamate = _plaud(giro, monkeypatch, versione_ms)
    giro.main()
    assert chiamate == [], "al giro dopo non si riscarica: niente giri a vuoto"


def test_nel_giro_un_file_piu_vecchio_col_registro_alla_stessa_versione_si_riscarica_una_volta(
    giro, monkeypatch, tmp_path
):
    adesso = time.time()
    versione_ms = int((adesso - UN_GIORNO) * 1000)
    _file_sul_disco(tmp_path, adesso - 10 * UN_GIORNO)
    (tmp_path / "_version_ledger.json").write_text(
        json.dumps(
            {
                "r0001": {
                    "version_ms": versione_ms,
                    "edit_time": versione_ms // 1000,
                    "out_name": NOME,
                }
            }
        )
    )
    chiamate = _plaud(giro, monkeypatch, versione_ms)
    giro.main()
    assert chiamate == ["r0001"]
    chiamate = _plaud(giro, monkeypatch, versione_ms)
    giro.main()
    assert chiamate == []


def test_nel_giro_un_file_piu_recente_della_versione_non_si_riscarica(giro, monkeypatch, tmp_path):
    adesso = time.time()
    versione_ms = int((adesso - 10 * UN_GIORNO) * 1000)
    _file_sul_disco(tmp_path, adesso - UN_GIORNO)
    chiamate = _plaud(giro, monkeypatch, versione_ms)
    giro.main()
    assert chiamate == []
    registro = json.loads((tmp_path / "_version_ledger.json").read_text())
    assert registro["r0001"]["version_ms"] == versione_ms, (
        "il backfill scrive il registro come prima"
    )


def test_la_data_sul_disco_e_quella_del_txt_anche_se_il_json_e_piu_recente(giro, tmp_path):
    ""

    js, txt = _file_sul_disco(tmp_path, 1_000_000)
    os.utime(txt, (2_000_000, 2_000_000))
    assert giro._data_sul_disco(NOME) == 2_000_000
    os.utime(js, (3_000_000, 3_000_000))
    assert giro._data_sul_disco(NOME) == 2_000_000
    txt.unlink()
    assert giro._data_sul_disco(NOME) is None
    assert giro._data_sul_disco("non-c-e") is None
