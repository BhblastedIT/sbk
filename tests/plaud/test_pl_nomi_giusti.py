""

from __future__ import annotations

import json

from tools.plaud import pl_nomi_giusti as N


def test_corregge_solo_le_storpiature_viste_a_parola_intera():
    v = {"Zintar": "Zentar", "Tizzo": "Tizio"}
    assert (
        N.correggi("Colloquio: progetti Zintar e zintar, gruppo Tizzo", v)
        == "Colloquio: progetti Zentar e Zentar, gruppo Tizio"
    )

    assert N.correggi("video su Zintarata", v) == "video su Zintarata"


def test_la_forma_giusta_deve_stare_nel_kb(tmp_path):
    (tmp_path / "a.json").write_text(json.dumps({"canonical_name": "Fintavia Holding"}))
    (tmp_path / "b.json").write_text(json.dumps({"canonical_name": "Esempiodelta (involved)"}))
    kb = N.nomi_kb(tmp_path)
    assert kb == {"fintavia holding", "esempiodelta"}
    fuori = N.documento(
        kb, {"Fintavvia": "Fintavia", "Esempiodeta": "Esempiodelta", "Zintar": "Zentar"}
    )["fuori_kb"]
    assert "Fintavia" not in fuori and "Esempiodelta" not in fuori and "Zentar" in fuori


def test_i_candidati_sono_vicini_a_un_nome_della_casa():
    c = N.candidati(
        ["Riunione Zeantar e Zintar, video e Visione"], {"Zeantar": "Zentar", "Zintar": "Zentar"}
    )
    assert ("Zeantar", "Zentar", 1) not in c
    assert all(w not in ("Zintar", "video") for w, _, _ in c)

    assert N.CASA == ("Zentar",)
    assert N.candidati(["Riunione Zentor"], {}) == [("Zentor", "Zentar", 1)]


def test_le_storpiature_stanno_nel_kb_con_la_scheda(tmp_path, monkeypatch):
    ""
    import pytest

    from tools import knowledge_aliases as KA

    monkeypatch.setattr(KA, "ALIASES_PATH", tmp_path / "aliases.json")
    org = tmp_path / "org"
    org.mkdir()
    (org / "organization_1.json").write_text(json.dumps({"canonical_name": "Zentar"}))
    (org / "person_2.json").write_text(json.dumps({"canonical_name": "Zentar"}))
    assert N.aggiungi("Zimtar", "Zentar", "titolo del 26/11", org) == "organization_1"
    KA.add(
        "esempio", "Persona Uno", "person_x", "Titolare"
    )
    assert N.varianti() == {"Zimtar": "Zentar"}
    assert N.correggi("Revisione ZIMTAR e zimtar", N.varianti()) == "Revisione Zentar e Zentar"
    with pytest.raises(SystemExit):
        N.aggiungi("Pippon", "Pippo", "", org)
