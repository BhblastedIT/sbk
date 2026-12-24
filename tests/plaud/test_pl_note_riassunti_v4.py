""








from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from tools.plaud import pl_note_owner as N
from tools.plaud import pl_riassunti as R
from tools.plaud import pl_v4

DATI = Path(__file__).resolve().parent / "dati_plaud_v4"
CON = "of_1a1a1a1a000000000000000000000011"
VUOTA = "f_2b2b2b2b000000000000000000000012"
SEME = "of_3c3c3c3c000000000000000000000013"
SENZA = "of_4d4d4d4d000000000000000000000014"
DETTAGLI = {
    CON: "note-dettaglio-con-note.json",
    VUOTA: "note-dettaglio-memo-vuoto.json",
    SENZA: "note-dettaglio-senza-note.json",
    SEME: "note-dettaglio-senza-note.json",
}


def _testo(nome: str) -> str:
    return (DATI / nome).read_text(encoding="utf-8")


class _Risposta(io.BytesIO):
    headers: dict = {}

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        return False


class FintaPlaud:
    ""

    def __init__(self, elenco: dict | None = None):
        self.elenco = elenco or json.loads(_testo("note-elenco.json"))
        self.api: list[str] = []
        self.contenuti: list[str] = []

    def __call__(self, req, timeout=60):
        url = req.full_url
        if url.startswith(pl_v4.API_BASE):
            path = url[len(pl_v4.API_BASE) :]
            self.api.append(path)
            assert req.get_method() == "GET"
            if path.startswith(pl_v4.ELENCO):
                return _Risposta(json.dumps(self.elenco).encode())
            fid = path.rsplit("/", 1)[-1]
            if fid in DETTAGLI:
                return _Risposta(_testo(DETTAGLI[fid]).encode())
            return _Risposta(json.dumps({"status": -1800311, "msg": "file not found"}).encode())
        self.contenuti.append(url)
        nome = url.split("?")[0].rsplit("/", 2)
        if nome[-2:] == ["note", "mark_memo.json"]:
            return _Risposta(_testo("note-mark-memo.json").encode())
        if nome[-2:] == ["vuota", "mark_memo.json"]:
            return _Risposta(b"[]")
        if nome[-1] == "summary.md":
            return _Risposta(_testo("note-summary.md").encode())
        if nome[-1] == "outline.json":
            return _Risposta(_testo("note-outline.json").encode())
        raise AssertionError(f"contenuto non atteso: {url[:70]}")


def _client(finta: FintaPlaud) -> N.Plaud:
    return N.Plaud(token="finto", opener=finta, pausa=0)


@pytest.fixture
def dati(tmp_path, monkeypatch):
    ""
    note, riassunti = tmp_path / "note-owner", tmp_path / "riassunti"
    riassunti.mkdir()
    (riassunti / f"{pl_v4.id32(SEME)}.json").write_text(
        json.dumps({"id": pl_v4.id32(SEME), "letto": "2026-12-15T12:34:00", "version": 1796000000,
                    "titolo": "Riunione senza note", "riassunto": "", "scaletta": []}),
        encoding="utf-8",
    )
    monkeypatch.setattr(N, "OUT", note)
    monkeypatch.setattr(N, "RIASSUNTI", riassunti)
    monkeypatch.setattr(R, "OUT", riassunti)

    monkeypatch.setattr(N, "MIGRAZIONE", "2026-12-18T17:28:00")
    return note, riassunti





def test_le_note_si_scrivono_nella_forma_di_prima_con_l_id_di_32(dati):
    note, _ = dati
    finta = FintaPlaud()
    r = N.aggiorna(p=_client(finta))
    assert r == {
        "registrazioni_con_note": 1,
        "lette_ora": 1,
        "invariate": 0,
        "tenute_senza_memo": 0,
    }
    d = json.loads((note / f"{pl_v4.id32(CON)}.json").read_text())
    assert sorted(d) == ["id", "letto", "note", "titolo", "version"]
    assert d["id"] == "1a1a1a1a000000000000000000000011" and d["titolo"] == "Riunione con note"

    assert d["version"] == 1797000000
    assert [n["ms"] for n in d["note"]] == [58320, 340620, 4542128]
    for n in d["note"]:
        assert sorted(n) == ["minuto", "ms", "plaud_dice", "scritta_da_owner", "testo", "tipo"]
    nota = d["note"][2]
    assert nota["tipo"] == "nota" and nota["testo"] == "qui parla la persona finta"
    assert nota["scritta_da_owner"] is True and nota["minuto"] == "1:15:42"

    assert d["note"][0]["tipo"] == "segno" and d["note"][0]["testo"] == ""
    assert d["note"][0]["plaud_dice"] == "Frase finta che Plaud scrive sul punto"


def test_il_testo_fisso_di_plaud_non_diventa_plaud_dice(dati):
    ""

    note, _ = dati
    N.aggiorna(p=_client(FintaPlaud()))
    d = json.loads((note / f"{pl_v4.id32(CON)}.json").read_text())
    segno = next(n for n in d["note"] if n["ms"] == 340620)
    assert segno["tipo"] == "segno" and segno["testo"] == "" and segno["plaud_dice"] == ""
    assert (
        N.note_da(
            [
                {
                    "timestamp": 1,
                    "mark_type": 4,
                    "mark_content": "Highlighted. Available after transcription.",
                }
            ],
            [{"timestamp": 1, "title": "Highlighted"}],
        )[0]["plaud_dice"]
        == ""
    )


def test_senza_mark_memo_un_file_di_note_resta_com_e(dati, monkeypatch):
    ""
    note, _ = dati
    note.mkdir()
    vecchio = {"id": pl_v4.id32(CON), "letto": "2026-11-26T20:40:00", "version": 1, "titolo": "Riunione con note",
               "note": [{"ms": 9, "minuto": "0:00", "tipo": "nota", "testo": "nota finta", "scritta_da_owner": True,
                         "plaud_dice": ""}]}
    dest = note / f"{pl_v4.id32(CON)}.json"
    dest.write_text(json.dumps(vecchio))
    prima = dest.read_bytes()
    monkeypatch.setitem(DETTAGLI, CON, "note-dettaglio-senza-note.json")
    r = N.aggiorna(p=_client(FintaPlaud()))
    assert dest.read_bytes() == prima
    assert r["tenute_senza_memo"] == 1 and r["lette_ora"] == 0 and r["registrazioni_con_note"] == 1
    assert pl_v4.id32(CON) not in json.loads((note / N.CONTROLLATE).read_text())


def test_un_contenuto_che_non_si_legge_non_riscrive_e_non_segna(dati, monkeypatch):
    ""

    note, _ = dati
    finta = FintaPlaud()
    vero = finta.__call__

    def rotto(req, timeout=60):
        if "note/mark_memo.json" in req.full_url:
            return _Risposta(b"<html>non JSON</html>")
        return vero(req, timeout)

    r = N.aggiorna(p=N.Plaud(token="finto", opener=rotto, pausa=0))
    assert r["lette_ora"] == 0 and not (note / f"{pl_v4.id32(CON)}.json").exists()
    assert pl_v4.id32(CON) not in json.loads((note / N.CONTROLLATE).read_text())


def test_il_memo_vuoto_dell_app_e_chi_non_ha_note_non_fanno_file_e_il_seme_evita_il_dettaglio(
    dati,
):
    note, _ = dati
    finta = FintaPlaud()
    N.aggiorna(p=_client(finta))
    assert sorted(p.name for p in note.glob("*.json")) == [
        "1a1a1a1a000000000000000000000011.json",
        N.CONTROLLATE,
    ]
    controllate = json.loads((note / N.CONTROLLATE).read_text())
    assert controllate == {
        "2b2b2b2b000000000000000000000012": 1797100000,
        "3c3c3c3c000000000000000000000013": 1796000000,
        "4d4d4d4d000000000000000000000014": 1797200000,
    }

    assert not any(SEME in p for p in finta.api)
    assert {p.rsplit("/", 1)[-1] for p in finta.api if "/detail/" in p} == {CON, VUOTA, SENZA}


def test_il_secondo_giro_non_chiede_dettagli_e_non_riscrive(dati):
    note, _ = dati
    N.aggiorna(p=_client(FintaPlaud()))
    prima = {p.name: p.stat().st_mtime_ns for p in note.iterdir()}
    finta = FintaPlaud()
    r = N.aggiorna(p=_client(finta))
    assert r == {
        "registrazioni_con_note": 1,
        "lette_ora": 0,
        "invariate": 1,
        "tenute_senza_memo": 0,
    }
    assert [p for p in finta.api if "/detail/" in p] == [] and finta.contenuti == []
    assert {p.name: p.stat().st_mtime_ns for p in note.iterdir()} == prima


def test_il_seme_prende_solo_i_riassunti_letti_prima_della_migrazione(dati):
    note, riassunti = dati
    p = riassunti / f"{pl_v4.id32(SEME)}.json"
    d = json.loads(p.read_text())
    d["letto"] = "2026-12-19T03:10:00"
    p.write_text(json.dumps(d))
    assert N.seme_controllate() == {}
    finta = FintaPlaud()
    N.aggiorna(p=_client(finta))
    assert any(p.endswith(SEME) for p in finta.api), "senza seme il dettaglio si chiede"


def test_senza_l_ora_della_migrazione_nei_dati_propri_nessun_riassunto_fa_da_seme(
    dati, monkeypatch
):
    ""
    monkeypatch.setattr(N, "MIGRAZIONE", "")
    assert N.seme_controllate() == {}
    monkeypatch.setattr(N, "MIGRAZIONE", "2026-12-18T17:28:00")
    assert N.seme_controllate() != {}


def test_una_nota_cambiata_riscrive_il_file_e_tiene_il_testo_di_plaud_di_prima(dati):
    ""

    note, _ = dati
    note.mkdir()
    vecchio = {"id": pl_v4.id32(CON), "letto": "2026-11-26T20:40:00", "version": 1, "titolo": "Riunione con note",
               "note": [{"ms": 4542128, "minuto": "1:15:42", "tipo": "nota", "testo": "qui parla la persona finta",
                         "scritta_da_owner": True, "plaud_dice": "Il riassunto finto che Plaud aveva scritto"},
                        {"ms": 340620, "minuto": "5:40", "tipo": "segno", "testo": "", "scritta_da_owner": False,
                         "plaud_dice": "Altro riassunto finto di Plaud"}]}
    (note / f"{pl_v4.id32(CON)}.json").write_text(json.dumps(vecchio))
    r = N.aggiorna(p=_client(FintaPlaud()))
    assert r["lette_ora"] == 1
    d = json.loads((note / f"{pl_v4.id32(CON)}.json").read_text())
    per_ms = {n["ms"]: n for n in d["note"]}
    assert per_ms[4542128]["plaud_dice"] == "Il riassunto finto che Plaud aveva scritto"
    assert per_ms[340620]["plaud_dice"] == "Altro riassunto finto di Plaud"

    assert per_ms[58320]["plaud_dice"] == "Frase finta che Plaud scrive sul punto"
    assert d["version"] == 1797000000


def test_una_registrazione_tolta_fra_elenco_e_dettaglio_si_salta(dati, monkeypatch):
    ""
    note, riassunti = dati
    monkeypatch.delitem(DETTAGLI, VUOTA)
    r = N.aggiorna(p=_client(FintaPlaud()))
    assert r["lette_ora"] == 1
    assert pl_v4.id32(VUOTA) not in json.loads((note / N.CONTROLLATE).read_text())
    r = R.aggiorna(p=_client(FintaPlaud()))
    assert r["lette_ora"] == 1 and not (riassunti / f"{pl_v4.id32(VUOTA)}.json").exists()


def test_un_altro_rifiuto_del_dettaglio_ferma_il_giro(dati, monkeypatch):
    finta = FintaPlaud()
    vero = finta.__call__

    def rifiuta(req, timeout=60):
        if req.full_url.endswith(CON):
            return _Risposta(json.dumps({"status": -1, "msg": "errore finto"}).encode())
        return vero(req, timeout)

    with pytest.raises(pl_v4.ErroreV4, match="status=-1"):
        N.aggiorna(p=N.Plaud(token="finto", opener=rifiuta, pausa=0))


def test_le_note_avvolte_in_una_chiave_e_il_titolo_delle_voci():
    voci = json.loads(_testo("note-mark-memo.json"))
    assert N.elenco_da({"mark_memo": voci}) == voci
    assert N.elenco_da({"source_content": voci}) == voci
    assert N.elenco_da({"altro": voci}) == [] and N.elenco_da("testo") == []
    assert N.punti_da(
        [{"timestamp": 9, "title": "Punto finto"}, {"timestamp": 3, "title": " "}]
    ) == [{"timestamp": 9, "title": "Punto finto"}]


def test_la_versione_e_quella_di_prima_in_secondi():
    assert N.versione_di({"version_ms": 1795458372123}) == 1795458372
    assert N.versione_di({"version_ms": None}) is None and N.versione_di({}) is None


def test_un_elenco_rifiutato_ha_il_testo_che_l_app_riconosce(dati):
    import importlib.util
    import sys

    finta = FintaPlaud(elenco={"status": -1800907, "msg": "Account migrated to 4.0"})
    with pytest.raises(RuntimeError) as preso:
        N.aggiorna(p=_client(finta))
    messaggio = f"RuntimeError: {preso.value}"
    assert messaggio.startswith("RuntimeError: lista file Plaud rifiutata dal server: status=")
    percorso = Path(__file__).resolve().parents[2] / "tools/secondbrain/sb_errori.py"
    spec = importlib.util.spec_from_file_location("sb_errori", percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_errori"] = mod
    spec.loader.exec_module(mod)
    for passo in ("plaud-note", "plaud-riassunti"):
        d = mod.diagnosi_errore(passo, ["Traceback (most recent call last):", messaggio], 1)
        assert d["id"] == "plaud-lista-rifiutata" and d["ritenta"] is True


def test_nessuna_chiamata_va_all_api_vecchia(dati):
    finta = FintaPlaud()
    N.aggiorna(p=_client(finta))
    R.aggiorna(p=_client(finta))
    assert finta.api and all(p.startswith("/file-app/v4/") for p in finta.api)





def test_i_riassunti_delle_trascritte_nella_forma_di_prima(dati):
    _, riassunti = dati
    finta = FintaPlaud()
    r = R.aggiorna(p=_client(finta))

    assert r == {"trascritte_su_plaud": 3, "lette_ora": 2, "invariate": 1,
                 "senza_riassunto_ne_scaletta": 0}
    d = json.loads((riassunti / f"{pl_v4.id32(CON)}.json").read_text())
    assert sorted(d) == ["id", "letto", "riassunto", "scaletta", "titolo", "version"]
    assert d["id"] == pl_v4.id32(CON) and d["version"] == 1797000000
    assert d["riassunto"] == _testo("note-summary.md").strip()
    assert d["scaletta"] == [
        {"da_ms": 190060, "a_ms": 343000, "minuto": "3:10", "tema": "Tema finto uno"},
        {"da_ms": 394800, "a_ms": 468340, "minuto": "6:34", "tema": "Tema finto due"},
    ]
    v = json.loads((riassunti / f"{pl_v4.id32(VUOTA)}.json").read_text())
    assert v["scaletta"] == [] and v["riassunto"]
    assert not (riassunti / f"{pl_v4.id32(SENZA)}.json").exists()


def test_i_riassunti_al_secondo_giro_e_col_massimo(dati):
    _, riassunti = dati
    R.aggiorna(massimo=1, p=_client(FintaPlaud()))
    assert len(list(riassunti.glob("*.json"))) == 2
    R.aggiorna(p=_client(FintaPlaud()))
    finta = FintaPlaud()
    r = R.aggiorna(p=_client(finta))
    assert r["lette_ora"] == 0 and r["invariate"] == 3
    assert [p for p in finta.api if "/detail/" in p] == [] and finta.contenuti == []
