""






from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

SB = Path(__file__).resolve().parents[1] / "tools" / "secondbrain"
ORA = "2026-03-10T12:00:00+01:00"


@pytest.fixture
def motore(tmp_path, monkeypatch):
    ""
    for k, v in {
        "SB_PROGETTI_DIR": tmp_path / "dato",
        "SB_PROGETTI_ORA": ORA,
        "SB_PROGETTI_SENZA_MODULI": "1",
        "SB_PAGINE_BASE": tmp_path / "pagine",
        "SB_ATTIVITA_DIR": tmp_path / "attivita",
    }.items():
        monkeypatch.setenv(k, str(v))
    monkeypatch.delenv("SB_LINGUA", raising=False)
    (tmp_path / "pagine").mkdir()
    (tmp_path / "pagine" / "registro.jsonl").write_text("", encoding="utf-8")
    monkeypatch.syspath_prepend(str(SB))
    import sb_attivita  # noqa: PLC0415


    monkeypatch.setattr(sb_attivita, "CARTELLA", tmp_path / "attivita")
    SP = importlib.import_module("sb_progetti")
    RI = importlib.import_module("sb_progetti_ricerca_indice")
    RI._INDICE_PRONTO.clear()
    return SP, RI, tmp_path / "dato"


def _registro(SP, cartella: Path) -> str:
    ""

    pid = SP.cmd_nasce("Accordo Zefiro", None, [], "la persona")["id"]
    for campo, testo in (
        ("dove_si_arriva", "Il contratto firmato coi soci"),
        ("decisioni", "Scelto il notaio della citta' vecchia"),
    ):
        SP.cmd_leggi(pid, campo, json.dumps(testo), ["prova"], ORA, "agente")
    f = cartella / "eventi.jsonl"
    righe = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
    for r in righe:
        if r.get("tipo") == "nasce" and r.get("id") == pid:
            r.setdefault("campi", {})["vecchio_id"] = "88"
    f.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in righe), encoding="utf-8")
    return pid


def test_il_perche_dice_il_nome_della_voce_e_mai_la_chiave(motore, monkeypatch):
    ""

    SP, RI, cartella = motore
    pid = _registro(SP, cartella)
    d = RI.indice(rifai=True)
    assert d["nomi_voci"]["it"]["dove_si_arriva"] == "dove si arriva"
    assert d["nomi_voci"]["en"]["dove_si_arriva"] == "where it gets to"

    assert d["nomi_voci"]["en"]["decisioni"] == "decisions"
    for lingua in ("it", "en"):
        for k, nome in d["nomi_voci"][lingua].items():
            assert "_" not in nome, (lingua, k, nome)
            assert not nome.lower().startswith(("il ", "lo ", "la ", "l'", "the ")), (lingua, nome)
    r = RI.cerca("firmato")["risultati"]
    assert r and r[0]["id"] == pid and r[0]["perche"]["campo"] == "campo"
    assert r[0]["perche"]["dove"] == "dove si arriva"
    monkeypatch.setenv("SB_LINGUA", "en")
    assert RI.cerca("notaio")["risultati"][0]["perche"]["dove"] == "decisions"
    assert RI.cerca("firmato")["risultati"][0]["perche"]["dove"] == "where it gets to"


def test_il_numero_di_prima_ha_un_campo_suo(motore):
    ""

    SP, RI, cartella = motore
    pid = _registro(SP, cartella)
    d = RI.indice(rifai=True)
    voci = next(p for p in d["progetti"] if p["id"] == pid)["voci"]
    assert {"f": "numero_prima", "t": "88"} in voci
    assert not [v for v in voci if v["f"] == "codice" and v["t"] == "88"]
    assert d["conti"]["per_campo"].get("numero_prima") == 1
    r = RI.cerca("88")["risultati"]
    assert r[0]["id"] == pid and r[0]["perche"]["campo"] == "numero_prima"
    assert r[0]["perche"]["chiave"] == "perche_numero_prima"


def test_la_firma_cambia_con_le_parole_della_sezione(motore, monkeypatch):
    ""

    SP, RI, cartella = motore
    _registro(SP, cartella)
    prima = RI.firma()
    vero = RI._stat

    def finto(percorso):
        return "cambiato" if percorso.endswith("sb_progetti_parole.py") else vero(percorso)

    monkeypatch.setattr(RI, "_stat", finto)
    assert RI.firma() != prima
