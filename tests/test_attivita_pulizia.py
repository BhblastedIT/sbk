""







import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[1]
SB = RADICE / "tools" / "secondbrain"


@pytest.fixture
def att(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_ATTIVITA_DIR", str(tmp_path / "attivita"))
    monkeypatch.setenv("SB_COSE_DIR", str(tmp_path / "cose"))
    monkeypatch.setenv("SB_COSE_ADESSO", "2026-12-21T10:00:00")

    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    monkeypatch.delenv("SB_ATTIVITA_DA", raising=False)
    monkeypatch.syspath_prepend(str(SB))
    for m in ("sb_attivita", "sb_cose"):
        monkeypatch.delitem(sys.modules, m, raising=False)
    return importlib.import_module("sb_attivita")


def _righe(att) -> list[dict]:
    return [json.loads(r) for r in (att.CARTELLA / "eventi.jsonl").read_text().splitlines() if r]


def test_nuova_col_segno_nasce_nella_pulizia(att):
    r = att.esegui(["nuova", "Chiave finta da cambiare", "priorita=1", "pulizia=chiave"])
    assert r["ok"]
    t = att._carica()[r["id"]]
    assert (t["pulizia"], t["priorita"]) == ("chiave", 1)
    assert _righe(att)[-1]["campi"]["pulizia"] == "chiave"

    r2 = att.esegui(["nuova", "Senza segno", "pulizia=togli"])
    assert att._carica()[r2["id"]]["pulizia"] is None
    assert "pulizia" not in _righe(att)[-1]["campi"]
    r3 = att.esegui(["nuova", "Anche questa senza", "priorita=2"])
    assert att._carica()[r3["id"]]["pulizia"] is None


def test_nuova_con_un_segno_che_non_c_e_si_rifiuta(att):
    r = att.esegui(["nuova", "Cosa finta", "pulizia=boh"])
    assert r["ok"] is False and r["errore"] == att.TESTI["errore_pulizia"]
    assert not (att.CARTELLA / "eventi.jsonl").exists()


def test_il_verbo_mette_e_toglie_il_segno_e_l_annulla_lo_rimette(att):
    a = att.esegui(["nuova", "Chiave finta uno"])["id"]
    b = att.esegui(["nuova", "Chiave finta due"])["id"]
    r = att.esegui(["pulizia", f"{a},{b}", "chiave"])
    assert r["ok"] and r["messaggio"] == att.TESTI["esito_pulizia_chiave_tante"].format(n=2)
    assert len(r["eventi"]) == 2 and r["gruppo"]
    assert {att._carica()[x]["pulizia"] for x in (a, b)} == {"chiave"}

    righe = len(_righe(att))
    r = att.esegui(["pulizia", a, "chiave"])
    assert r["messaggio"] == att.TESTI["esito_niente"] and len(_righe(att)) == righe

    u = att.esegui(["annulla", *att.esegui(["pulizia", f"{a},{b}", "spazio"])["eventi"]])
    assert u["ok"]
    assert {att._carica()[x]["pulizia"] for x in (a, b)} == {"chiave"}

    r = att.esegui(["pulizia", a, "togli"])
    assert r["messaggio"] == att.TESTI["esito_pulizia_tolta"]
    assert r["annulla"] == ["pulizia", a, "chiave"]
    assert att._carica()[a]["pulizia"] is None
    assert att.esegui(r["annulla"])["ok"] and att._carica()[a]["pulizia"] == "chiave"


def test_un_segno_che_non_c_e_si_rifiuta_e_non_scrive(att):
    a = att.esegui(["nuova", "Cosa finta"])["id"]
    righe = len(_righe(att))
    for valore in ("boh", "", "chiavi"):
        r = att.esegui(["pulizia", a, valore])
        assert r["ok"] is False and r["errore"] == att.TESTI["errore_pulizia"], valore
    assert len(_righe(att)) == righe
    assert att.esegui(["pulizia", "nonce", "chiave"])["sparita"] is True


def test_il_segno_non_sposta_la_task(att):
    ""
    a = att.esegui(["nuova", "Chiave finta", "Lavoro"])["id"]
    prima = att._carica()[a]
    att.esegui(["pulizia", a, "chiave"])
    dopo = att._carica()[a]
    assert (dopo["area"], dopo["progetto"], dopo["stato"]) == (
        prima["area"],
        prima["progetto"],
        prima["stato"],
    )
    assert _righe(att)[-1]["campi"] == {"pulizia": "chiave"}


def test_un_segno_storto_scritto_a_mano_non_vale(att):
    a = att.esegui(["nuova", "Cosa finta"])["id"]
    riga = {
        "t": "2026-12-21T10:00:00",
        "id": a,
        "tipo": "cambia",
        "campi": {"pulizia": "tutto", "priorita": 0},
    }
    with open(att.CARTELLA / "eventi.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(riga) + "\n")
    t = att._carica()[a]
    assert t["pulizia"] is None and t["priorita"] == 0


def test_la_storia_dice_il_segno(att):
    a = att.esegui(["nuova", "Cosa finta"])["id"]
    att.esegui(["pulizia", a, "spazio"])
    att.esegui(["pulizia", a, "togli"])
    cambi = [c["cosa"] for c in att.commenti(a)["cambi"]]
    assert att.TESTI["storia_pulizia"].format(valore=att.TESTI["pulizia_spazio"]) in cambi
    assert att.TESTI["storia_pulizia_tolta"] in cambi


def test_task_della_pulizia_legge_aperte_e_chiuse_recenti(att, monkeypatch):
    k = att.esegui(["nuova", "Chiave finta", "priorita=0", "pulizia=chiave"])["id"]
    s = att.esegui(["nuova", "Cartella finta", "pulizia=spazio"])["id"]
    att.esegui(["nuova", "Senza segno"])
    e = att.esegui(["nuova", "Eliminata", "pulizia=chiave"])["id"]
    att.esegui(["elimina", e])
    vecchia = att.esegui(["nuova", "Chiusa da tanto", "pulizia=chiave"])["id"]
    att.esegui(["fatta", vecchia])
    monkeypatch.setenv("SB_COSE_ADESSO", "2026-12-30T10:00:00")
    recente = att.esegui(["nuova", "Chiusa da poco", "pulizia=spazio"])["id"]
    att.esegui(["fatta", recente])
    dal = att._adesso_ms() - 3 * 86_400_000
    r = att.task_della_pulizia(dal)
    assert sorted(v["id"] for v in r["aperte"]) == sorted([k, s])
    assert [v["id"] for v in r["chiuse"]] == [recente]
    v = next(x for x in r["aperte"] if x["id"] == k)
    assert (v["pulizia"], v["priorita"], v["priorita_nome"], v["stato"]["tipo"]) == (
        "chiave",
        0,
        "P0",
        "da_fare",
    )
    assert isinstance(v["creata_ms"], int) and r["chiuse"][0]["chiusa_ms"] >= dal
    assert att.task_della_pulizia(None)["chiuse"] == []
    assert att.task_della_pulizia() == {"aperte": r["aperte"], "chiuse": []}


def test_task_della_pulizia_con_il_file_che_non_si_legge_solleva(att):
    att.CARTELLA.mkdir(parents=True)
    (att.CARTELLA / "eventi.jsonl").mkdir()
    with pytest.raises(att.Errore):
        att.task_della_pulizia(0)


def test_task_della_pulizia_senza_file_e_vuota(att):
    assert att.task_della_pulizia(0) == {"aperte": [], "chiuse": []}


@pytest.mark.parametrize(
    ("lingua", "attesa"),
    [
        ("it", "Ora sta in Pulizia, fra quelle da pulire."),
        ("en", "It's now in Cleanup, among the ones to clean up."),
    ],
)
def test_il_verbo_dal_lanciatore_nelle_due_lingue(tmp_path, lingua, attesa):
    ""
    ambiente = {
        **os.environ,
        "SB_ATTIVITA_DIR": str(tmp_path / "attivita"),
        "SB_COSE_DIR": str(tmp_path / "cose"),
        "SB_COSE_ADESSO": "2026-12-21T10:00:00",
        "SB_LINGUA": lingua,
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    ambiente.pop("CLAUDE_CODE_SESSION_ID", None)
    ambiente.pop("SB_ATTIVITA_DA", None)

    def motore(*argomenti):
        r = subprocess.run(
            [sys.executable, str(SB / "sb-motore.py"), "cose", *argomenti],
            cwd=RADICE,
            env=ambiente,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert r.returncode == 0, r.stderr[-2000:]
        return json.loads(r.stdout.strip().splitlines()[-1])

    tid = motore("nuova", "Cosa finta", "pulizia=togli")["id"]
    r = motore("pulizia", tid, "spazio")
    assert r["ok"] and r["messaggio"] == attesa
