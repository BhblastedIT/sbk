""





import importlib
import json
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[1]


@pytest.fixture
def mondo(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_ATTIVITA_DIR", str(tmp_path / "attivita"))
    monkeypatch.setenv("SB_COSE_DIR", str(tmp_path / "cose"))
    monkeypatch.setenv("SB_COSE_ADESSO", "2009-11-14T10:00:00")
    monkeypatch.syspath_prepend(str(RADICE / "tools/secondbrain"))
    for k, v in {
        "SB_CALENDARI_DIR": tmp_path / "calendari",
        "SB_CALENDARI_MARCHE": tmp_path / "calendari" / "last-runs.json",
        "SB_CALENDARI_CASELLE": tmp_path / "calendari" / "accounts.json",
        "SB_CALENDARI_SCARICO": tmp_path / "non-esiste.py",
    }.items():
        monkeypatch.setenv(k, str(v))
    monkeypatch.setenv("SB_CALENDARI_PROPRI", "titolare@example.com")
    monkeypatch.setenv("SB_CALENDARI_SINCRONO", "1")
    monkeypatch.setenv("SB_FINTO_LEASE", "1")
    monkeypatch.setenv("SB_ATTIVITA_DA", "promemoria")
    for m in ("sb_attivita", "sb_cose", "sb_attivita_calendario", "sb_promemoria"):
        sys.modules.pop(m, None)
    A = importlib.import_module("sb_attivita")
    P = importlib.import_module("sb_promemoria")
    return A, P, Telefono()


class Telefono:
    ""

    def __init__(self):
        self.lista = []
        self.n = 0

    def leggi(self):
        return [dict(r) for r in self.lista]

    def esegui(self, ops):
        risultati = []
        for op in ops:
            if op["op"] == "togli":
                self.lista = [r for r in self.lista if r["id"] != op["id"]]
                risultati.append({"op": "togli", "chiave": op["chiave"], "esito": "ok"})
                continue
            r = next((x for x in self.lista if op["id"] and x["id"] == op["id"]), None)
            if r is None:
                self.n += 1
                r = {"id": f"r{self.n}", "est": f"e{self.n}"}
                self.lista.append(r)
            for k in ("url", "titolo", "note", "priorita", "scadenza", "fatto"):
                r[k] = op[k]
            risultati.append({"op": "metti", "chiave": op["chiave"], "id": r["id"], "est": r["est"], "esito": "ok",
                              **{k: op[k] for k in ("titolo", "note", "priorita", "scadenza", "fatto")}})
        return risultati


def giro(P, tel):
    letti = tel.leggi()
    P.allinea_letti(letti)
    pianificato = P.piano(letti)
    P.registra(tel.esegui(pianificato["ops"]))
    return pianificato


def task(A, titolo, **campi):
    return A.crea({"titolo": titolo, **campi}, da="app")


def per_url(P, tel, tid):
    return next(r for r in tel.lista if r.get("url") == P.URL + tid)


def test_le_aperte_vanno_sul_telefono_e_le_chiuse_di_prima_no(mondo):
    A, P, tel = mondo
    a = task(A, "Chiamare il commercialista", priorita=0, scadenza="2009-11-21", area="Ufficio")
    b = task(A, "Rinnovare il dominio", priorita=3)
    c = task(A, "Già fatta prima", priorita=1)
    A.esegui(["fatta", c])
    giro(P, tel)
    assert len(tel.lista) == 2
    ra, rb = per_url(P, tel, a), per_url(P, tel, b)
    assert (
        ra["titolo"] == "P0 · Chiamare il commercialista"
        and ra["priorita"] == 1
        and ra["scadenza"] == "2009-11-21"
    )
    assert ra["note"].startswith("Ufficio · ") and not ra["fatto"]
    assert (
        rb["titolo"] == "P3 · Rinnovare il dominio"
        and rb["priorita"] == 9
        and rb["scadenza"] is None
    )


def test_una_priorita_arrotondata_da_icloud_non_fa_riscrivere(mondo):
    A, P, tel = mondo
    t = task(A, "Urgente", priorita=1)
    giro(P, tel)
    assert per_url(P, tel, t)["priorita"] == 1
    per_url(P, tel, t)["priorita"] = 3
    assert giro(P, tel)["ops"] == []
    per_url(P, tel, t)["priorita"] = 5
    giro(P, tel)
    assert per_url(P, tel, t)["priorita"] == 1


def test_il_secondo_giro_non_scrive_niente(mondo):
    A, P, tel = mondo
    task(A, "Una", priorita=2)
    giro(P, tel)
    assert giro(P, tel) == {"ops": [], "gesti": []}


def test_spuntata_sul_telefono_diventa_fatta_e_tolta_la_spunta_si_riapre(mondo):
    A, P, tel = mondo
    t = task(A, "Pagare la fattura", priorita=1)
    giro(P, tel)
    per_url(P, tel, t)["fatto"] = True
    g = giro(P, tel)
    assert g["gesti"] == [{"gesto": "fatta", "task": t}]
    imp = A._imp()
    assert A._chiuso(imp, A._carica()[t]["stato"])
    assert giro(P, tel)["ops"] == []
    per_url(P, tel, t)["fatto"] = False
    g = giro(P, tel)
    assert g["gesti"] == [{"gesto": "riapri", "task": t}]
    assert not A._chiuso(A._imp(), A._carica()[t]["stato"])


def test_chiusa_sul_mac_si_spunta_sul_telefono(mondo):
    A, P, tel = mondo
    t = task(A, "Mandare il preventivo")
    giro(P, tel)
    A.esegui(["fatta", t])
    g = giro(P, tel)
    assert g["gesti"] == []
    assert per_url(P, tel, t)["fatto"] is True


def test_se_cambia_anche_sul_mac_vince_il_mac(mondo):
    A, P, tel = mondo
    t = task(A, "Firmare il contratto")
    giro(P, tel)
    A.esegui(["fatta", t])
    A.esegui(["riapri", t])
    A.esegui(["fatta", t])
    per_url(P, tel, t)["fatto"] = (
        True
    )
    g = giro(P, tel)
    assert g["gesti"] == []
    assert A._chiuso(A._imp(), A._carica()[t]["stato"])


def test_il_titolo_cambiato_sul_telefono_torna_come_nel_motore(mondo):
    A, P, tel = mondo
    t = task(A, "Prenotare il volo", priorita=1)
    giro(P, tel)
    per_url(P, tel, t)["titolo"] = "volo"
    giro(P, tel)
    assert per_url(P, tel, t)["titolo"] == "P1 · Prenotare il volo"
    assert A._carica()[t]["titolo"] == "Prenotare il volo"


def test_un_promemoria_nuovo_diventa_una_task(mondo):
    A, P, tel = mondo
    tel.lista.append({"id": "n1", "est": "x1", "url": None, "titolo": "P0 · Chiamare Nomespm", "note": "",
                      "priorita": 0, "scadenza": "2009-11-22", "fatto": False})
    tel.lista.append({"id": "n2", "est": "x2", "url": None, "titolo": "Comprare il esempio", "note": "",
                      "priorita": 0, "scadenza": None, "fatto": False})
    g = giro(P, tel)
    assert [x["gesto"] for x in g["gesti"]] == ["nuova", "nuova"]
    nuove = {t["titolo"]: t for t in A._carica().values()}
    assert (
        nuove["Chiamare Nomespm"]["priorita"] == 0
        and nuove["Chiamare Nomespm"]["scadenza"] == "2009-11-22"
    )
    assert nuove["Comprare il esempio"]["priorita"] == 2
    r1 = next(r for r in tel.lista if r["id"] == "n1")
    assert (
        r1["url"] == P.URL + nuove["Chiamare Nomespm"]["id"]
        and r1["titolo"] == "P0 · Chiamare Nomespm"
    )
    assert len(tel.lista) == 2
    assert giro(P, tel)["ops"] == []


def test_una_spuntata_nuova_sul_telefono_non_diventa_task(mondo):
    A, P, tel = mondo
    tel.lista.append({"id": "n1", "est": "x1", "url": None, "titolo": "vecchia", "note": "", "priorita": 0,
                      "scadenza": None, "fatto": True})
    g = giro(P, tel)
    assert g["gesti"] == [] and A._carica() == {}


def test_cancellato_sul_telefono_torna(mondo):
    A, P, tel = mondo
    t = task(A, "Rispondere a Nomedue")
    giro(P, tel)
    tel.lista = []
    giro(P, tel)
    assert per_url(P, tel, t)["titolo"] == "P2 · Rispondere a Nomedue"
    assert len(tel.lista) == 1


def test_eliminata_nel_motore_sparisce_dal_telefono(mondo):
    A, P, tel = mondo
    t = task(A, "Da togliere")
    task(A, "Da tenere")
    giro(P, tel)
    A.esegui(["elimina", t])
    giro(P, tel)
    assert [r["titolo"] for r in tel.lista] == ["P2 · Da tenere"]


def test_le_note_dicono_area_stato_stima_e_la_descrizione_accorciata(mondo):
    A, P, tel = mondo
    t = task(A, "Preparare il deck", area="Ufficio", stima=90, descrizione="x" * 900)
    giro(P, tel)
    note = per_url(P, tel, t)["note"]
    prima, descr = note.split("\n\n", 1)
    assert prima.startswith("Ufficio · ") and len(prima.split(" · ")) == 3
    assert len(descr) == P.NOTE_MAX and descr.endswith("…")


def test_la_prova_non_scrive_niente(mondo):
    A, P, tel = mondo
    task(A, "Una")
    tel.lista.append({"id": "n1", "est": "x1", "url": None, "titolo": "Nuova dal telefono", "note": "",
                      "priorita": 0, "scadenza": None, "fatto": False})
    prima = len(A._carica())
    g = P.piano(tel.leggi(), scrivi=False)
    assert len(A._carica()) == prima and g["gesti"][0]["gesto"] == "nuova"
    assert not P._file_stato().exists()


def test_il_programma_risponde_in_json(mondo, tmp_path):
    A, P, tel = mondo
    import os
    import subprocess

    task(A, "Una dal motore")
    r = subprocess.run(
        [sys.executable, "-I", str(RADICE / "tools/secondbrain/sb_promemoria.py"), "prova"],
        input="[]",
        capture_output=True,
        text=True,
        env={**os.environ},
    )
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert d["ops"][0]["titolo"] == "P2 · Una dal motore"
