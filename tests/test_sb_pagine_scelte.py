""







from __future__ import annotations

import json
import os
import unicodedata

import pytest
from sb_pagine_finte import DATI, carica, per_id, riga, scrivi_registro


@pytest.fixture
def m(tmp_path, monkeypatch):
    m = carica(tmp_path, monkeypatch)
    scrivi_registro(
        m,
        [
            riga(
                "a",
                "Prima pagina",
                "2026-12-01T10:00:00Z",
                principale=f"{DATI}/work/acme/prezzi/a.html",
            ),
            riga(
                "b",
                "Seconda pagina",
                "2026-11-30T10:00:00Z",
                principale=f"{DATI}/work/acme/prezzi/b.html",
            ),
        ],
    )
    return m


def _storia(m):
    with open(m.SCELTE_STORIA, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def test_le_scelte_stanno_nella_cartella_della_prova(m, tmp_path):
    assert m.SCELTE.startswith(str(tmp_path)) and m.SCELTE_STORIA.startswith(str(tmp_path))
    assert not m.SCELTE.startswith(os.path.expanduser("~/.sbk-data"))


def test_fissa_e_sfissa(m):
    out = m.esegui(["fissa", "a"])
    assert out["esito"] == {"ok": True, "gesto": "fissa", "id": "a", "frase": ""}
    assert per_id(out)["a"]["fissata"] is True
    assert len(out["pagine"]) == 2
    out = m.esegui(["sfissa", "a"])
    assert per_id(out)["a"]["fissata"] is False
    assert [r["gesto"] for r in _storia(m)] == ["fissa", "sfissa"]


def test_nascondi_e_mostra_e_il_conto(m):
    out = m.esegui(["nascondi", "b"])
    assert per_id(out)["b"]["nascosta"] is True and out["nascoste"] == 1
    out = m.esegui(["mostra", "b"])
    assert per_id(out)["b"]["nascosta"] is False and out["nascoste"] == 0


def test_vince_l_ultimo_fra_fissare_e_nascondere(m):
    m.esegui(["nascondi", "a"])
    p = per_id(m.esegui(["fissa", "a"]))["a"]
    assert p["fissata"] is True and p["nascosta"] is False
    p = per_id(m.esegui(["nascondi", "a"]))["a"]
    assert p["fissata"] is False and p["nascosta"] is True


def test_tag_composti_e_uguali_a_meno_delle_maiuscole(m):
    scomposto = unicodedata.normalize("NFD", "  Caffè ")
    out = m.esegui(["tag", "a", scomposto])
    assert per_id(out)["a"]["tag"] == ["Caffè"]
    out = m.esegui(["tag", "b", "CAFFÈ"])
    assert per_id(out)["b"]["tag"] == ["Caffè"]
    assert out["tag_noti"] == [{"nome": "Caffè", "pagine": 2}]
    out = m.esegui(["togli-tag", "a", "caffè"])
    assert per_id(out)["a"]["tag"] == [] and out["tag_noti"] == [{"nome": "Caffè", "pagine": 1}]


def test_un_tag_che_non_va_non_scrive(m):
    for nome in ("", "   ", "x" * 41, "due\nrighe"):
        out = m.esegui(["tag", "a", nome])
        assert out["esito"]["ok"] is False and out["esito"]["frase"] == m.TESTI["tag_non_valido"]
    assert not os.path.exists(m.SCELTE)


def test_una_pagina_che_non_c_e_o_un_verbo_sconosciuto(m):
    out = m.esegui(["fissa", "non-esiste"])
    assert out["esito"]["ok"] is False and out["esito"]["frase"] == m.TESTI["pagina_sparita"]
    out = m.esegui(["cancella", "a"])
    assert out["esito"]["ok"] is False
    assert not os.path.exists(m.SCELTE)


def test_un_gesto_che_non_cambia_niente_non_scrive_la_storia(m):
    m.esegui(["fissa", "a"])
    out = m.esegui(["sfissa", "b"])
    assert out["esito"]["ok"] is True
    assert len(_storia(m)) == 1


def test_il_file_rotto_si_rinomina_e_si_rifa_dalla_storia(m):
    m.esegui(["fissa", "a"])
    m.esegui(["tag", "b", "Cliente"])
    with open(m.SCELTE, "w", encoding="utf-8") as fh:
        fh.write("{ rotto")
    s = per_id(m.stato())
    assert s["a"]["fissata"] is True and s["b"]["tag"] == ["Cliente"]
    rotti = [f for f in os.listdir(m.SCELTE_DIR) if f.startswith("scelte.json.rotto-")]
    assert len(rotti) == 1
    with open(os.path.join(m.SCELTE_DIR, rotti[0]), encoding="utf-8") as fh:
        assert fh.read() == "{ rotto"
    with open(m.SCELTE, encoding="utf-8") as fh:
        assert json.load(fh)["pagine"]["a"]["fissata"] is True


def test_uno_schema_piu_nuovo_si_legge_e_non_si_scrive(m):
    os.makedirs(m.SCELTE_DIR, exist_ok=True)
    with open(m.SCELTE, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "schema": 99,
                "pagine": {"a": {"fissata": True, "fissata_il": "2026-12-01T00:00:00Z"}},
            },
            fh,
        )
    out = m.esegui(["nascondi", "a"])
    assert out["esito"]["ok"] is False and out["esito"]["frase"] == m.TESTI["scelte_nuove"]
    assert per_id(out)["a"]["fissata"] is True


def test_una_famiglia_prende_le_scelte_di_tutti_i_membri(tmp_path, monkeypatch):
    m = carica(tmp_path, monkeypatch)
    file = f"{DATI}/work/acme/prezzi/stessa.html"
    vecchia = riga("v1", "Listino", "2026-11-20T10:00:00Z", principale=file)
    scrivi_registro(m, [vecchia])
    m.esegui(["tag", "v1", "Cliente"])
    m.esegui(["fissa", "v1"])

    scrivi_registro(m, [vecchia, riga("v2", "Listino", "2026-12-02T10:00:00Z", principale=file)])
    s = per_id(m.stato())
    assert s["v2"]["capofamiglia"] is True
    assert s["v2"]["fissata"] is True and s["v2"]["tag"] == ["Cliente"]

    s = per_id(m.esegui(["sfissa", "v2"]))
    assert s["v2"]["fissata"] is False
    s = per_id(m.esegui(["togli-tag", "v2", "cliente"]))
    assert s["v2"]["tag"] == []


def test_le_scelte_restano_dopo_una_ricostruzione(m, monkeypatch):
    eventi = [
        {
            "tipo": "pubblica",
            "chiave": f"k-{pid}",
            "id": pid,
            "url": f"https://claude.ai/artifact/{pid}",
            "quando": q,
            "sessione": "s1",
            "cwd": None,
            "principale": f"{DATI}/work/acme/prezzi/{pid}.html",
            "files": {},
            "versione": 1,
            "vid": f"{pid}-1",
            "fonte": "hook",
        }
        for pid, q in (("a", "2026-12-01T10:00:00Z"), ("b", "2026-11-30T10:00:00Z"))
    ]
    with open(m.EVENTI, "w", encoding="utf-8") as fh:
        for e in eventi:
            fh.write(json.dumps(e) + "\n")
    m.esegui(["fissa", "a"])
    m.esegui(["nascondi", "b"])
    m.esegui(["tag", "a", "Cliente"])
    prima = per_id(m.stato())
    mtime = os.path.getmtime(m.SCELTE)
    with open(m.SCELTE, encoding="utf-8") as fh:
        contenuto = fh.read()

    class StoriaVuota:
        def account_chiave(self, sid, t):
            return None, "non_noto", "", {}

    monkeypatch.setattr(
        m, "scansiona", lambda tutto=False: ([], {"da_capo": [], "cache": {}, "conti": {}})
    )
    monkeypatch.setattr(m, "Storia", StoriaVuota)
    m.ricostruisci(tutto=True, copie=False)
    dopo = per_id(m.stato())
    for pid in ("a", "b"):
        assert {k: dopo[pid][k] for k in ("fissata", "nascosta", "tag")} == {
            k: prima[pid][k] for k in ("fissata", "nascosta", "tag")
        }
    assert os.path.getmtime(m.SCELTE) == mtime
    with open(m.SCELTE, encoding="utf-8") as fh:
        assert fh.read() == contenuto
    with open(m.REGISTRO, encoding="utf-8") as fh:
        assert "fissata" not in fh.read()
