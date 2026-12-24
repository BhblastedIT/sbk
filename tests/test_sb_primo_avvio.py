""






from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parent.parent
TOOLS = RADICE / "tools"
MOTORE = TOOLS / "secondbrain"
for p in (str(TOOLS), str(MOTORE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import dati_propri  # noqa: E402
import primo_avvio  # noqa: E402
import sb_primo_avvio as V  # noqa: E402

RISPOSTE = {
    "nome_intero": "Alex Demo",
    "soprannome": "Lex",
    "alias": ["Alessandro Demo"],
    "caselle": {"lavoro": "alex@example.com", "casa": "alex.demo@example.org"},
    "principale": "lavoro",
    "altre_caselle": ["alex.old@example.net"],
    "domini": ["example.com"],
}
PEZZI = ("alex", "demo", "lex", "example")


@pytest.fixture
def propri(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    cartella = tmp_path / "propri"
    cartella.mkdir()
    monkeypatch.setenv("SBK_PRIVATE_DIR", str(cartella))
    monkeypatch.delenv("SB_LINGUA", raising=False)
    dati_propri.dimentica()
    yield cartella
    dati_propri.dimentica()


def _file(tmp_path: Path, risposte: dict) -> str:
    p = tmp_path / "risposte.json"
    p.write_text(json.dumps(risposte), encoding="utf-8")
    return str(p)


def _senza_valori(out: dict) -> None:
    ""
    testo = json.dumps({k: v for k, v in out.items() if k != "domande"}, ensure_ascii=False).lower()
    for pezzo in PEZZI:
        assert pezzo not in testo, pezzo


def test_stato_vuoto_dice_che_manca(propri):
    out = V.esegui("stato")
    assert out["ok"] and out["completo"] is False and out["scrive"] is True
    per_id = {d["id"]: d for d in out["domande"]}
    assert per_id["nome_intero"]["stato"] == "manca" and per_id["nome_intero"]["obbligatoria"]
    assert {d["forma"] for d in out["domande"]} >= {"testo", "caselle", "voce-di-caselle"}

    assert primo_avvio.controlla(propri) == 1


def test_a_secco_non_scrive_e_salva_scrive(propri, tmp_path):
    da = _file(tmp_path, RISPOSTE)
    piano = V.esegui("a-secco", da)
    assert piano["ok"] and piano["scritto"] is False and piano["da_scrivere"] > 0
    assert list(propri.iterdir()) == []
    _senza_valori(piano)
    salvato = V.esegui("salva", da)
    assert salvato["ok"] and salvato["scritto"] and salvato["file_scritti"] == piano["da_scrivere"]
    assert salvato["completo"] is True
    _senza_valori(salvato)
    assert V.esegui("stato")["completo"] is True

    di_nuovo = V.esegui("a-secco", da)
    assert di_nuovo["da_scrivere"] == 0 and di_nuovo["diverse"] == 0


def test_errori_accanto_alla_domanda(propri, tmp_path):
    out = V.esegui(
        "a-secco",
        _file(tmp_path, {"caselle": {"lavoro": "non-un-indirizzo"}, "principale": "altra"}),
    )
    assert out["ok"] is False
    domande = {e["domanda"] for e in out["errori"]}
    assert "caselle" in domande and "nome_intero" in domande

    for e in out["errori"]:
        assert "nome_intero" not in e["frase"] and "«caselle»" not in e["frase"], e
        assert e["dettaglio"]
    assert list(propri.iterdir()) == []


def test_principale_che_non_e_una_casella(propri, tmp_path):
    out = V.esegui("a-secco", _file(tmp_path, dict(RISPOSTE, principale="altra")))
    assert [e["domanda"] for e in out["errori"]] == ["principale"]
    assert out["errori"][0]["frase"] != out["errori"][0]["dettaglio"]


def test_diverse_restano_e_sostituisci_le_cambia(propri, tmp_path):
    assert V.esegui("salva", _file(tmp_path, RISPOSTE))["ok"]
    altre = dict(RISPOSTE, nome_intero="Alex Altro")
    piano = V.esegui("salva", _file(tmp_path, altre))
    assert piano["ok"] and piano["diverse"] > 0
    con = V.esegui("salva", _file(tmp_path, altre), sostituisci=True)
    assert con["ok"] and con["diverse"] == 0
    assert any(f["sostituite"] for f in con["file"])


def test_file_mancante_e_gesto_senza_file(propri, tmp_path):
    assert V.esegui("salva", str(tmp_path / "non-c-e.json"))["ok"] is False
    assert "fermo" in V.esegui("a-secco", None)


def test_scrittura_negata_diventa_fermo(propri, tmp_path, monkeypatch):
    monkeypatch.setattr(primo_avvio, "_scrittura_negata", lambda cartella: "negata per prova")
    assert V.esegui("stato")["scrive"] is False
    out = V.esegui("salva", _file(tmp_path, RISPOSTE))
    assert out == {"ok": False, "fermo": "negata per prova"}
    assert list(propri.iterdir()) == []


def test_verbo_dal_motore(propri):
    ""
    r = subprocess.run(
        [sys.executable, str(MOTORE / "sb-app.py"), "primo-avvio", "stato"],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-500:]
    out = json.loads(r.stdout)
    assert out["ok"] and out["completo"] is False


def test_rifare_scrive_solo_quello_che_cambia(propri, tmp_path):
    ""

    assert V.esegui("salva", _file(tmp_path, RISPOSTE))["ok"]
    assert primo_avvio.domande_gia_date(propri) >= {"nome_intero", "caselle"}
    solo_domini = V.esegui("a-secco", _file(tmp_path, {"domini": ["example.net"]}))
    assert solo_domini["ok"], solo_domini
    assert solo_domini["diverse"] > 0 and solo_domini["da_scrivere"] == 0
    stato = {d["id"]: d["stato"] for d in V.esegui("stato")["domande"]}
    assert stato["nome_intero"] == "fatta" and stato["caselle"] == "fatta"
    sola_principale = V.esegui("a-secco", _file(tmp_path, {"principale": "casa"}))
    assert [e["domanda"] for e in sola_principale["errori"]] == ["principale"]

    vuota = tmp_path / "vuota"
    vuota.mkdir()
    assert primo_avvio.domande_gia_date(vuota) == set()


def test_caselle_testo_neutro_e_formato_solo_a_riga_di_comando(propri, monkeypatch, capsys):
    ""

    import primo_avvio_domande as R

    caselle = next(d for d in R.DOMANDE if d.id == "caselle")
    assert "=" not in caselle.testo
    stato = {d["id"]: d["testo"] for d in V.esegui("stato")["domande"]}
    assert "=" not in stato["caselle"]
    righe = iter(["Alex Demo", "", "", "", "", "lavoro=alex@example.com", "", "", ""])
    chieste: list[str] = []

    def finto_input(prompt: str = "") -> str:
        chieste.append(prompt)
        return next(righe)

    monkeypatch.setattr("builtins.input", finto_input)
    risposte = primo_avvio.chiedi()
    assert risposte["caselle"] == {"lavoro": "alex@example.com"}
    domanda_caselle = next(p for p in chieste if "=" in p)
    assert domanda_caselle.startswith("  ")
    assert caselle.testo in capsys.readouterr().out
