""





from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path

import da_riprendere as DR
import pytest


@pytest.fixture(autouse=True)
def cartella_finta(tmp_path, monkeypatch):
    c = tmp_path / "da-riprendere"
    monkeypatch.setenv(DR.VARIABILE, str(c))
    return c


def _v(chiave, tipo="cartella_condivisa", passo="gdrive", **kw):
    return DR.Voce(fonte="gdrive", tipo=tipo, chiave=chiave, passo=passo, **kw)


def test_il_modulo_e_quello_della_copia_e_la_cartella_e_quella_della_prova(cartella_finta):
    print(DR.__file__)
    assert DR.__file__.endswith("tools/da_riprendere.py")
    assert DR.percorso("gdrive") == cartella_finta / "gdrive.json"
    assert ".sbk-data" not in str(DR.percorso("gdrive"))


def test_senza_variabile_la_cartella_e_quella_del_dato(monkeypatch):
    monkeypatch.delenv(DR.VARIABILE)
    import sbk_config

    assert DR.cartella() == sbk_config.DATA_ROOT / "system" / "da-riprendere"


def test_assente_vuol_dire_niente_da_riprendere():
    assert DR.leggi("gdrive") == []
    assert DR.riassunto("gdrive")["voci"] == 0


def test_aggiungi_unisce_e_conta_i_tentativi():
    DR.aggiungi("gdrive", [_v("d1", errore="http_403_userRateLimitExceeded")])
    primo = DR.leggi("gdrive")[0].primo
    DR.aggiungi("gdrive", [_v("d1", errore="http_500"), _v("d2")])
    voci = {v.chiave: v for v in DR.leggi("gdrive")}
    assert voci["d1"].tentativi == 2 and voci["d1"].errore == "http_500"
    assert voci["d1"].primo == primo
    assert voci["d2"].tentativi == 1
    r = DR.riassunto("gdrive")
    assert r["voci"] == 2 and r["per_tipo"] == {"cartella_condivisa": 2} and r["tentativi_max"] == 2


def test_chiudi_toglie_e_ricorda_i_ripresi():
    DR.aggiungi("gdrive", [_v("d1"), _v("d2")])
    assert DR.chiudi("gdrive", [("cartella_condivisa", "d1")], passo="gdrive") == 1
    assert [v.chiave for v in DR.leggi("gdrive")] == ["d2"]
    dati = json.loads(DR.percorso("gdrive").read_text())
    assert [r["chiave"] for r in dati["ripresi"]] == ["d1"]




def test_i_passi_comuni_della_stessa_fonte_restano_separati():
    ""
    DR.aggiungi("email", [DR.Voce("email", "messaggio", "m1", passo="email-allegati")])
    DR.aggiungi("email", [DR.Voce("email", "messaggio", "m1", passo="email")])
    assert len(DR.leggi("email")) == 2
    assert [v.passo for v in DR.leggi("email", passo="email-allegati")] == ["email-allegati"]
    DR.chiudi("email", [("messaggio", "m1")], passo="email")
    assert [v.passo for v in DR.leggi("email")] == ["email-allegati"]


def test_un_file_rotto_si_mette_da_parte_e_non_si_cancella(cartella_finta):
    cartella_finta.mkdir(parents=True)
    (cartella_finta / "gdrive.json").write_text("{rotto")
    assert DR.leggi("gdrive") == []
    rotti = list(cartella_finta.glob("gdrive.json.rotto-*"))
    assert len(rotti) == 1 and rotti[0].read_text() == "{rotto"


def test_la_scrittura_e_atomica_e_non_lascia_temporanei(cartella_finta):
    DR.aggiungi("gdrive", [_v("d1")])
    assert sorted(p.name for p in cartella_finta.iterdir()) == ["gdrive.json"]


def test_il_contesto_non_prende_chiavi_libere():
    with pytest.raises(ValueError):
        DR.aggiungi("gdrive", [_v("d1", contesto={"nome": "Cartella di qualcuno"})])


def test_una_fonte_con_la_barra_non_esce_dalla_cartella():
    with pytest.raises(ValueError):
        DR.percorso("../fuori")


def test_le_righe_del_diario_hanno_la_forma_che_l_app_legge(tmp_path):
    esiti = tmp_path / "esiti.tsv"
    conto = tmp_path / "lavoro" / "gdrive.json"
    conto.parent.mkdir()
    conto.write_text(json.dumps({"schema": 1, "unita": "file", "fatti": 3, "davanti": 10}))
    inizio = time.time() - 1
    DR.aggiungi("gdrive", [_v("d1"), _v("d2"), _v("m", tipo="file")])
    DR.aggiungi("gdrive", [_v("d3")])
    DR.chiudi("gdrive", [("cartella_condivisa", "d3")], passo="gdrive")
    fatte = DR.dopo_il_passo(
        esiti,
        "gdrive",
        "gdrive",
        file_conto=conto,
        non_prima_di=inizio,
        ora=lambda: datetime(2026, 12, 3, 1, 2, 3),
    )
    assert fatte == ["lavoro", "da riprendere", "ripresi"]
    righe = [r.split("\t") for r in esiti.read_text().splitlines()]
    assert righe[0][:3] == ["03/12 01:02:03", "gdrive", "lavoro"]
    assert json.loads(righe[0][3])["fatti"] == 3
    assert righe[1] == [
        "03/12 01:02:03",
        "gdrive",
        "da riprendere",
        "2 cartella_condivisa · 1 file",
    ]
    assert righe[2] == ["03/12 01:02:03", "gdrive", "ripresi", "1 cartella_condivisa"]




def test_le_righe_del_diario_di_un_passo_comune_non_portano_nomi_ne_chiavi(tmp_path):
    ""

    esiti = tmp_path / "esiti.tsv"
    DR.aggiungi(
        "email",
        [
            DR.Voce(
                "email",
                "messaggio",
                "id-segreto",
                passo="email",
                contesto={"account": "nomeuno"},
            )
        ],
    )
    DR.dopo_il_passo(esiti, "email", "email")
    testo = esiti.read_text()
    assert "id-segreto" not in testo and "nomeuno" not in testo
    assert "1 messaggio" in testo


def test_un_ripreso_di_un_giro_prima_non_si_ripete(tmp_path):
    esiti = tmp_path / "esiti.tsv"
    DR.aggiungi("gdrive", [_v("d1")])
    DR.chiudi("gdrive", [("cartella_condivisa", "d1")], passo="gdrive")
    dati = json.loads(DR.percorso("gdrive").read_text())
    dati["ripresi"][0]["il"] = "2026-12-01T00:00:00+00:00"
    DR.percorso("gdrive").write_text(json.dumps(dati))
    assert DR.dopo_il_passo(esiti, "gdrive", "gdrive", non_prima_di=time.time() - 60) == []
    assert not esiti.exists()


def test_il_conto_di_un_giro_prima_non_entra(tmp_path):
    esiti = tmp_path / "esiti.tsv"
    conto = tmp_path / "c.json"
    conto.write_text(json.dumps({"schema": 1, "unita": "file", "fatti": 1}))
    vecchio = time.time() - 3600
    os.utime(conto, (vecchio, vecchio))
    assert (
        DR.dopo_il_passo(esiti, "gdrive", "", file_conto=conto, non_prima_di=time.time() - 5) == []
    )


def test_un_errore_di_disco_non_rompe_il_giro(tmp_path):
    assert DR.dopo_il_passo(tmp_path / "manca" / "esiti.tsv", "gdrive", "gdrive") == []
    DR.aggiungi("gdrive", [_v("d1")])
    assert DR.dopo_il_passo(Path(tmp_path / "manca" / "esiti.tsv"), "gdrive", "gdrive") == []
