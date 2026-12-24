""









from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CS = ROOT / "tools" / "cross-source"
if str(CS) not in sys.path:
    sys.path.insert(0, str(CS))

import xs_temi_schema as TS  # noqa: E402


@pytest.fixture
def radice(tmp_path, monkeypatch):
    monkeypatch.setenv("SBK_DATA_ROOT", str(tmp_path))
    monkeypatch.setenv("SBK_DATA", str(tmp_path))
    return tmp_path


def _battute(nomi: tuple[str, str] = ("", "")) -> list[dict]:
    return [
        {
            "voce": "Speaker 1",
            "nome": nomi[0],
            "da_s": 0.0,
            "testo": "Apriamo il punto sul cantiere.",
        },
        {
            "voce": "Speaker 2",
            "nome": nomi[1],
            "da_s": 65.0,
            "testo": "Il preventivo arriva domani.",
        },
        {"voce": "Speaker 1", "nome": nomi[0], "da_s": 130.0, "testo": "Allora chiudiamo così."},
    ]


def test_nome_del_file():
    assert TS.nome_file("c:plaud:abc") == "c_plaud_abc.json"
    assert "/" not in TS.nome_file("c:gdrive:prova-account/meet-notes/Riunione 1.md")
    lungo = TS.nome_file("c:gdrive:" + "x" * 400)
    assert len(lungo.encode("utf-8")) <= TS.NOME_MASSIMO + len(".json")
    assert lungo != TS.nome_file("c:gdrive:" + "x" * 401)


def test_righe_con_etichette_e_impronta_senza_nomi():
    senza = _battute()
    con = _battute(("Persona Uno", "Persona Due"))
    righe = TS.righe_con_etichette(con)
    assert righe[0] == "[00:00] Speaker 1: Apriamo il punto sul cantiere."
    assert righe[1].startswith("[01:05] Speaker 2:")
    assert "Persona" not in "\n".join(righe)
    assert TS.impronta_testo(senza) == TS.impronta_testo(con)
    cambiato = _battute()
    cambiato[1]["testo"] = "Il preventivo arriva lunedì."
    assert TS.impronta_testo(cambiato) != TS.impronta_testo(senza)


def test_senza_tempi_numero_di_battuta_e_senza_voce():
    b = [{"voce": "", "testo": "prima riga"}, {"voce": "", "testo": "seconda riga"}]
    assert TS.unita_delle_battute(b) == "battute"
    assert TS.righe_con_etichette(b) == ["[#1] prima riga", "[#2] seconda riga"]


def test_piu_catture_voci_distinte():
    b = [
        {"voce": "Speaker 1", "cattura": "plaud:a", "da_s": 0.0, "testo": "uno"},
        {"voce": "Speaker 1", "cattura": "tactiq:b", "da_s": 5.0, "testo": "due"},
    ]
    assert TS.etichette(b) == ["Speaker 1 (1)", "Speaker 1 (2)"]


def test_secondi_da_ora():
    assert TS.secondi_da_ora("04:05") == 245
    assert TS.secondi_da_ora("1:02:03") == 3723
    assert TS.secondi_da_ora("[#12]") == 12
    assert TS.secondi_da_ora(30) == 30
    assert TS.secondi_da_ora("dopo") is None


def test_normalizza_tiene_la_forma_e_lascia_le_chiavi_sconosciute():
    t = TS.normalizza_tema(
        {
            "titolo": "Preventivo del cantiere",
            "tipo": "boh",
            "intervalli": [["02:00", "01:00"], [100, 200], ["x", 3]],
            "chiave_nuova": 1,
            "impegni": [
                {"chi": "Speaker 2", "che_cosa": "mandare il preventivo", "minuto_s": "01:05"}
            ],
            "confidenza": 3,
        }
    )
    assert "chiave_nuova" not in t
    assert t["tipo"] == "lavoro"
    assert t["intervalli"] == [[60.0, 200.0]]
    assert t["impegni"][0]["minuto_s"] == 65.0
    assert t["impegni"][0]["confidenza"] == "media"
    assert t["confidenza"] == 1.0
    f = TS.normalizza_file({"conversazione": "c:plaud:a", "temi": [t], "altro": True})
    assert list(f) == list(TS.CHIAVI_FILE)
    assert json.loads(TS.testo_json(f)) == f


def test_tema_delicato_svuotato():
    t = TS.normalizza_tema(
        {
            "titolo": "Questione personale",
            "tipo": "lavoro",
            "delicato": True,
            "intervalli": [[0, 60]],
            "riassunto": "da non tenere",
            "impegni": [{"che_cosa": "x"}],
            "entita": [{"nome": "Società A"}],
            "chi_ne_parla": [{"voce": "Speaker 1"}],
        }
    )
    assert t["delicato"] is True and t["tipo"] == "personale"
    assert (
        t["riassunto"] == ""
        and t["impegni"] == []
        and t["entita"] == []
        and t["chi_ne_parla"] == []
    )
    assert t["titolo"] == "Questione personale" and t["intervalli"] == [[0.0, 60.0]]


def _tema(titolo, intervalli, impegni=()):
    return TS.normalizza_tema(
        {"titolo": titolo, "intervalli": intervalli, "impegni": [{"che_cosa": x} for x in impegni]}
    )


def test_conserva_id_erede_superato_e_impegni():
    prima = TS.conserva_id(
        "c:plaud:a",
        "imp1",
        [
            _tema("Bilancio", [[0, 600]], ["chiudere il bilancio"]),
            _tema("Fiera", [[600, 1200]]),
            _tema("Varie", [[1200, 1300]]),
        ],
        None,
    )
    ids = {t["titolo"]: t["tema_id"] for t in prima}
    assert all(i.startswith("tm_") for i in ids.values()) and len(set(ids.values())) == 3
    im_prima = prima[0]["impegni"][0]["impegno_id"]
    assert im_prima.startswith("im_")

    dopo = TS.conserva_id(
        "c:plaud:a",
        "imp2",
        [
            _tema(
                "Bilancio annuale", [[30, 620]], ["Chiudere il bilancio!", "pagare il fornitore"]
            ),
            _tema("Stand", [[620, 1000]]),
            _tema("Logistica", [[1000, 1200]]),
        ],
        prima,
    )
    per = {t["titolo"]: t for t in dopo}
    assert per["Bilancio annuale"]["tema_id"] == ids["Bilancio"]
    assert per["Stand"]["tema_id"] == ids["Fiera"]
    assert per["Logistica"]["tema_id"] not in ids.values()
    assert per["Varie"]["superato_da"] == TS.NESSUNO
    imp = {x["che_cosa"]: x["impegno_id"] for x in per["Bilancio annuale"]["impegni"]}
    assert imp["Chiudere il bilancio!"] == im_prima
    assert imp["pagare il fornitore"] != im_prima

    terza = TS.conserva_id(
        "c:plaud:a",
        "imp3",
        [TS.normalizza_tema(t) for t in dopo if not t.get("superato_da")],
        dopo,
    )
    assert {t["tema_id"] for t in terza} == {t["tema_id"] for t in dopo}


def test_superato_da_erede_piu_vicino():

    prima = TS.conserva_id("c:x", "i1", [_tema("Corto", [[0, 100]])], None)
    dopo = TS.conserva_id(
        "c:x", "i2", [_tema("Altro", [[80, 300]]), _tema("Lontano", [[500, 900]])], prima
    )
    vecchio = [t for t in dopo if t["superato_da"]][0]
    altro = [t for t in dopo if t["titolo"] == "Altro"][0]
    assert altro["tema_id"] != prima[0]["tema_id"]
    assert vecchio["tema_id"] == prima[0]["tema_id"]
    assert vecchio["superato_da"] == altro["tema_id"]


def test_unita_diverse_non_ereditano():
    prima = TS.conserva_id("c:x", "i1", [_tema("A", [[0, 10]])], None)
    dopo = TS.conserva_id("c:x", "i2", [_tema("A", [[0, 10]])], prima, stessa_unita=False)
    assert dopo[0]["tema_id"] != prima[0]["tema_id"]
    assert dopo[1]["superato_da"] == TS.NESSUNO


def test_riassunto_senza_intervalli_eredita_per_titolo():
    prima = TS.conserva_id("c:x", "i1", [_tema("Contratto", [])], None)
    dopo = TS.conserva_id("c:x", "i2", [_tema("contratto", [])], prima)
    assert dopo[0]["tema_id"] == prima[0]["tema_id"]


def test_scrivi_deposito_e_tabella(radice):
    d = {
        "conversazione": "c:plaud:a",
        "data": "2026-12-01",
        "temi": TS.conserva_id(
            "c:plaud:a",
            "i",
            [
                dict(_tema("Bilancio", [[0, 60]]), ordine=1),
                TS.normalizza_tema(
                    {"ordine": 2, "titolo": "Personale", "delicato": True, "intervalli": [[60, 90]]}
                ),
            ],
            None,
        ),
    }
    p, cambiato = TS.scrivi_file(d)
    assert cambiato and p.name == "c_plaud_a.json"
    _p2, di_nuovo = TS.scrivi_file(d)
    assert di_nuovo is False
    assert not (radice / TS.DEPOSITO).exists()
    d2 = dict(d, data="2026-12-02")
    TS.scrivi_file(d2)
    copie = list((radice / TS.DEPOSITO / "c_plaud_a").glob("*.json"))
    assert len(copie) == 1 and json.loads(copie[0].read_text())["data"] == "2026-12-01"
    assert TS.leggi_file("c:plaud:a")["data"] == "2026-12-02"

    d3 = TS.leggi_file("c:plaud:a")
    d3["temi"].append(dict(_tema("Vecchio", [[0, 5]]), tema_id="tm_vecchio", superato_da="nessuno"))
    TS.scrivi_file(d3)
    tabella, righe = TS.appiattisci()
    assert righe == 2
    import pyarrow.parquet as pq

    t = pq.read_table(tabella).to_pylist()
    assert [r["titolo"] for r in t] == ["Bilancio", "Personale"]
    delicato = t[1]
    assert (
        delicato["delicato"] is True and delicato["riassunto"] == "" and delicato["impegni"] == "[]"
    )
    assert list(t[0]) == list(TS.COLONNE_TABELLA)





def test_togli_intervalli_corti():
    ""
    assert TS.togli_intervalli_corti([[0.0, 600.0], [700.0, 700.0], [800.0, 830.0]], 60) == [
        [0.0, 600.0]
    ]
    assert TS.togli_intervalli_corti([[10.0, 40.0], [90.0, 120.0]], 60) == [
        [10.0, 40.0],
        [90.0, 120.0],
    ]
    assert TS.togli_intervalli_corti([[50.0, 50.0]], 60) == []


def test_impegno_fuori_dal_tema_e_il_suo_segno():
    assert TS.minuto_nel_tema(120, [[0.0, 600.0]]) is True
    assert TS.minuto_nel_tema(605, [[0.0, 600.0]], 10) is True
    assert TS.minuto_nel_tema(900, [[0.0, 600.0]], 10) is False
    assert TS.minuto_nel_tema(None, [[0.0, 600.0]]) is True
    assert TS.minuto_nel_tema(900, []) is True

    con = TS.normalizza_impegno({"che_cosa": "mandare il file", "fuori_dal_tema": True})
    senza = TS.normalizza_impegno({"che_cosa": "mandare il file"})
    assert con["fuori_dal_tema"] is True and "fuori_dal_tema" not in senza
