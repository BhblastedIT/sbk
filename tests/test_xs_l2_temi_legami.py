""








from __future__ import annotations

import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

ROOT = Path(__file__).resolve().parents[1]
CS = ROOT / "tools" / "cross-source"
for _p in (ROOT / "tools", CS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import episode_schema as ES  # noqa: E402
import xs_temi_schema as TS  # noqa: E402


def _carica(nome: str, file: str):
    spec = importlib.util.spec_from_file_location(nome, CS / file)
    m = importlib.util.module_from_spec(spec)
    sys.modules[nome] = m
    spec.loader.exec_module(m)
    return m


CONV = "c:plaud:b2000000000000000000000000000001"
CATT = "plaud:b2000000000000000000000000000001"
REC = "2026-12-10 Riunione di prova"
EP = ES.episode_id_for("plaud", REC)

CONV2 = "c:plaud:b2000000000000000000000000000002"
CATT2A = "plaud:b2000000000000000000000000000002"
CATT2B = "tactiq:riunione-di-prova-due"
REC2A = "2026-12-11 Seconda riunione"
REC2B = "riunione-di-prova-due.json"
EP2A = ES.episode_id_for("plaud", REC2A)
EP2B = ES.episode_id_for("tactiq", REC2B)


FRASI = [
    "Apriamo con il bilancio del trimestre e i margini del negozio.",
    "Il fornitore chiede una penale piu' alta sul contratto di consegna.",
    "Dobbiamo chiudere il contratto con il fornitore entro venerdi.",
    "Passiamo al magazzino nuovo, servono tre preventivi per gli scaffali.",
    "Una cosa privata sugli esami del medico della settimana scorsa.",
    "Pausa caffe, niente di importante da segnare qui.",
    "Ultima cosa, la fiera di primavera e lo stand nel padiglione nord.",
]


def battute(cattura: str = CATT, voci: tuple[str, ...] = ("Speaker 1", "Speaker 2")) -> list[dict]:
    return [
        {
            "voce": voci[i % len(voci)],
            "nome": "",
            "tu": False,
            "testo": f,
            "cattura": cattura,
            "segnata": False,
            "da_s": float(i * 60),
            "a_s": float(i * 60 + 60),
        }
        for i, f in enumerate(FRASI)
    ]


def tema(tid, ordine, titolo, intervalli, *, tipo="lavoro", delicato=False, voci=()):
    return {
        "tema_id": tid,
        "ordine": ordine,
        "titolo": titolo,
        "tipo": tipo,
        "delicato": delicato,
        "intervalli": intervalli,
        "riassunto": "" if delicato else f"Si parla di {titolo.lower()}.",
        "chi_ne_parla": [] if delicato else [{"voce": v, "peso": 0.5} for v in voci],
        "confidenza": 0.8,
    }


def file_temi(conv=CONV, catture=(CATT,), episodi=(EP,), temi=None, voci=None, **kw) -> dict:
    d = {
        "conversazione": conv,
        "catture": list(catture),
        "episodi_kb": list(episodi),
        "data": "2026-12-10",
        "durata_s": 420.0,
        "fonte_testo": "plaud",
        "unita_confini": "secondi",
        "impronta_testo": "imp-" + conv[-4:],
        "versione_prompt": 1,
        "modello": "finto",
        "letto_il": "2026-12-18T10:00:00+0100",
        "strada": "intera",
        "copertura": 0.9,
        "con_te": True,
        "temi": temi
        if temi is not None
        else [
            tema("tm_bilancio", 1, "Bilancio del trimestre", [[0, 59]], voci=("Speaker 1",)),
            tema(
                "tm_fornitore",
                2,
                "Contratto col fornitore",
                [[60, 179]],
                voci=("Speaker 1", "Speaker 2"),
            ),
            tema("tm_magazzino", 3, "Magazzino nuovo", [[180, 239]], voci=("Speaker 2",)),
            tema(
                "tm_privato", 4, "Questione privata", [[240, 299]], tipo="personale", delicato=True
            ),
            tema("tm_fiera", 5, "Fiera di primavera", [[360, 420]], voci=("Speaker 1",)),
        ],
        **kw,
    }
    if voci is not None:
        d["voci"] = voci
    return d


def fatto(fid, context, *, st="plaud", sid=REC, cat="operational") -> dict:
    return {
        "fact_id": fid,
        "source_type": st,
        "source_id": sid,
        "category": cat,
        "subject": "Persona Uno",
        "context": context,
    }


class Radice:
    def __init__(self, base: Path):
        self.base = base
        self.testi: dict[str, dict] = {}
        self.letture: list[str] = []

    def p(self, rel: str) -> Path:
        return self.base / rel

    def indice(self, conversazioni: list[dict], voci: list[tuple]) -> None:
        p = self.p("audio/indice/indice.sqlite")
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.exists():
            p.unlink()
        con = sqlite3.connect(p)
        con.executescript(
            """
            CREATE TABLE conversazioni (id TEXT PRIMARY KEY, principale TEXT, catture TEXT, episodi_kb TEXT);
            CREATE TABLE catture (id TEXT PRIMARY KEY, fonte TEXT, conversazione TEXT);
            CREATE TABLE voci (cattura_id TEXT, voce TEXT, minuti REAL, nome TEXT, persona_id TEXT, grado TEXT,
                PRIMARY KEY (cattura_id, voce));
            """
        )
        for c in conversazioni:
            con.execute(
                "INSERT INTO conversazioni VALUES (?,?,?,?)",
                (c["id"], c["catture"][0], json.dumps(c["catture"]), json.dumps(c["episodi"])),
            )
        for v in voci:
            con.execute(
                "INSERT INTO voci VALUES (?,?,?,?,?,?)", (v[0], v[1], 10.0, v[2], v[3], v[4])
            )
        con.commit()
        con.close()

    def temi(self, d: dict) -> Path:
        return TS.scrivi_file(d)[0]

    def fatti(self, righe: list[dict]) -> None:
        p = self.p("l3/nlp/deep-facts.parquet")
        p.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.Table.from_pylist(righe), p)

    def episodio(self, eid: str, st: str, rec: str, **kw) -> Path:
        p = self.p(f"knowledge/episodes/2026/{eid}.json")
        p.parent.mkdir(parents=True, exist_ok=True)
        d = {
            "episode_id": eid,
            "episode_type": ES.EPISODE_SOURCE_TYPES[st],
            "source_type": st,
            "record_id": rec,
            "source_file": "deep-facts.parquet",
            "title": rec,
            "occurred_at": "2026-12-10",
            "ingested_at": "2026-12-10T10:00:00+00:00",
            "participants": [],
            "subjects": ["Persona Uno", "Società A"],
            "referenced_entity_ids": [],
            "n_facts": 3,
            **kw,
        }
        p.write_text(json.dumps(d, indent=1, ensure_ascii=False))
        return p

    def leggi_testo(self, cid: str) -> dict:
        self.letture.append(cid)
        return self.testi.get(cid) or {"ok": False, "battute": []}

    def fotografia(self) -> dict[str, bytes]:
        return {
            str(p.relative_to(self.base)): p.read_bytes()
            for p in sorted(self.base.rglob("*"))
            if p.is_file() and p.suffix != ".sqlite"
        }


@pytest.fixture
def S(tmp_path, monkeypatch):
    monkeypatch.setenv("SBK_DATA", str(tmp_path))
    monkeypatch.setenv("SBK_DATA_ROOT", str(tmp_path))
    m = _carica("xs_l2_temi_legami_prova", "xs-l2-temi-legami.py")
    r = Radice(tmp_path)
    monkeypatch.setattr(m.ST, "LEGGI_TESTO", r.leggi_testo)
    m.radice = r
    return m


def _base(S, *, voci_indice=None, fatti=None):
    ""
    r = S.radice
    r.indice(
        [{"id": CONV, "catture": [CATT], "episodi": [EP]}],
        voci_indice
        if voci_indice is not None
        else [
            (CATT, "Speaker 1", "Persona Uno", "person_uno", "letto_sicuro"),
            (CATT, "Speaker 2", "Persona Due", "person_due", "letto_forse"),
        ],
    )
    r.temi(file_temi())
    r.testi[CONV] = {"ok": True, "battute": battute(), "fonte": "plaud"}
    r.episodio(EP, "plaud", REC)
    r.fatti(
        fatti
        if fatti is not None
        else [
            fatto("f_dentro", "il fornitore chiede una penale piu alta sul contratto"),
            fatto("f_assente", "una frase che nessuno ha mai detto in questa riunione di prova"),
            fatto("f_delicato", "Una cosa privata sugli ESAMI del medico"),
            fatto("f_fuori", "Pausa caffè, niente di importante da segnare qui"),
            fatto("f_altro_doc", "il fornitore chiede una penale", sid="un altro documento"),
        ]
    )


def _gira(S, *args) -> int:
    return S.main(list(args))


def _fatti(S) -> dict[str, dict]:
    t = pq.read_table(S.radice.p("l3/nlp/facts-by-theme.parquet")).to_pylist()
    return {r["fact_id"]: r for r in t}


def _ep(S, eid=EP) -> dict:
    return json.loads(S.radice.p(f"knowledge/episodes/2026/{eid}.json").read_text())





def test_fatto_trovato_e_non_trovato(S):
    _base(S)
    assert _gira(S, "--apply") == 0
    f = _fatti(S)
    assert set(f) == {
        "f_dentro",
        "f_assente",
        "f_delicato",
        "f_fuori",
    }
    assert f["f_dentro"]["esito"] == "tema" and f["f_dentro"]["tema_id"] == "tm_fornitore"
    assert (
        f["f_dentro"]["titolo"] == "Contratto col fornitore" and f["f_dentro"]["posizione"] == 60.0
    )
    assert f["f_dentro"]["trovato"] is True and f["f_dentro"]["episode_id"] == EP
    assert f["f_assente"]["esito"] == "non_trovato" and f["f_assente"]["tema_id"] == ""
    assert f["f_assente"]["trovato"] is False and f["f_assente"]["posizione"] is None

    assert f["f_fuori"]["esito"] == "fuori_dai_temi" and f["f_fuori"]["posizione"] == 300.0


def test_citazione_ritrovata_da_un_pezzo(S):
    _base(
        S,
        fatti=[
            fatto(
                "f_pezzo",
                "Speaker 2: passiamo al magazzino nuovo, servono tre preventivi per gli scaffali [parafrasi]",
            ),
            fatto("f_corto", "il fornitore"),
        ],
    )
    _gira(S, "--apply")
    f = _fatti(S)
    assert f["f_pezzo"]["esito"] == "tema" and f["f_pezzo"]["tema_id"] == "tm_magazzino"

    assert f["f_corto"]["esito"] == "non_trovato"


def test_tema_delicato_non_esce(S):
    _base(S)
    _gira(S, "--apply")
    f = _fatti(S)
    assert f["f_delicato"]["esito"] == "tema_escluso"
    assert f["f_delicato"]["tema_id"] == "" and f["f_delicato"]["titolo"] == ""
    ep = _ep(S)
    assert "tm_privato" not in json.dumps(ep) and "Questione privata" not in json.dumps(ep)
    assert [t["tema_id"] for t in ep["temi"]] == [
        "tm_bilancio",
        "tm_fornitore",
        "tm_magazzino",
        "tm_fiera",
    ]
    ix = pq.read_table(S.radice.p("l3/nlp/facts-by-theme.parquet")).to_pylist()
    assert all(r["tema_id"] != "tm_privato" for r in ix)


def test_tema_personale_non_delicato_e_strada_corta_non_escono(S):
    r = S.radice
    _base(S)
    d = file_temi(
        temi=[
            tema("tm_cena", 1, "Pausa per la cena", [[0, 120]], tipo="personale"),
            tema("tm_lavoro", 2, "Bilancio e fornitore", [[121, 420]], voci=("Speaker 1",)),
        ]
    )
    r.temi(d)
    _gira(S, "--apply")
    assert [t["tema_id"] for t in _ep(S)["temi"]] == ["tm_lavoro"]
    corta = file_temi(
        temi=[tema("tm_tutta", 1, "Riunione di prova", [[0, 420]], voci=("Speaker 1",))],
        strada="corta",
    )
    r.temi(corta)
    _gira(S, "--apply")
    assert "temi" not in _ep(S)
    assert {x["esito"] for x in _fatti(S).values()} <= {"tema_escluso", "non_trovato"}





def test_episodio_che_esisteva_gia(S):
    _base(S)
    prima = _ep(S)
    _gira(S, "--apply")
    dopo = _ep(S)
    assert dopo["temi"][0] == {"tema_id": "tm_bilancio", "titolo": "Bilancio del trimestre"}

    assert dopo["subjects"] == prima["subjects"] == ["Persona Uno", "Società A"]
    assert {k: v for k, v in dopo.items() if k != "temi"} == prima


def test_episodio_che_non_ce_non_si_crea(S, capsys):
    r = S.radice
    r.indice([{"id": CONV, "catture": [CATT], "episodi": [EP]}], [])
    r.temi(file_temi())
    _gira(S, "--apply", "--json")
    assert not r.p("knowledge/episodes").exists()
    conti = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert conti["episodi_assenti"] == 1


def test_conversazione_con_due_catture_e_due_episodi(S):
    r = S.radice

    b = battute(CATT2A, ("Speaker 1",))[:4] + battute(CATT2B, ("Speaker 1",))[4:]
    voci = TS.voci_delle_etichette(b)
    assert voci == [
        {"etichetta": "Speaker 1 (1)", "cattura": CATT2A, "voce": "Speaker 1"},
        {"etichetta": "Speaker 1 (2)", "cattura": CATT2B, "voce": "Speaker 1"},
    ]
    r.indice(
        [{"id": CONV2, "catture": [CATT2A, CATT2B], "episodi": [EP2A, EP2B]}],
        [
            (CATT2A, "Speaker 1", "Persona Uno", "person_uno", "da_te"),
            (CATT2B, "Speaker 1", "Persona Tre", "person_tre", "piattaforma"),
        ],
    )
    r.temi(
        file_temi(
            conv=CONV2,
            catture=(CATT2A, CATT2B),
            episodi=(EP2A, EP2B),
            voci=voci,
            temi=[
                tema("tm_a", 1, "Bilancio e fornitore", [[0, 239]], voci=("Speaker 1 (1)",)),
                tema("tm_b", 2, "Fiera di primavera", [[240, 420]], voci=("Speaker 1 (2)",)),
            ],
        )
    )
    r.testi[CONV2] = {"ok": True, "battute": b, "fonte": "plaud"}
    r.episodio(EP2A, "plaud", REC2A)
    r.episodio(EP2B, "tactiq", REC2B)
    r.fatti(
        [
            fatto("f_a", "servono tre preventivi per gli scaffali", sid=REC2A),
            fatto(
                "f_b",
                "la fiera di primavera e lo stand nel padiglione nord",
                st="tactiq",
                sid=REC2B,
            ),
        ]
    )
    _gira(S, "--apply")
    for eid in (EP2A, EP2B):
        assert [t["tema_id"] for t in _ep(S, eid)["temi"]] == ["tm_a", "tm_b"]
    f = _fatti(S)
    assert f["f_a"]["tema_id"] == "tm_a" and f["f_b"]["tema_id"] == "tm_b"
    d = TS.leggi_file(CONV2)
    assert d["temi"][0]["chi_ne_parla"][0]["nome"] == "Persona Uno"
    assert d["temi"][1]["chi_ne_parla"][0]["nome"] == "Persona Tre"
    assert d["temi"][1]["chi_ne_parla"][0]["persona_id"] == "person_tre"





def test_nomi_solo_sicuri_e_impronta_uguale(S):
    _base(S)
    prima = TS.leggi_file(CONV)
    _gira(S, "--apply")
    d = TS.leggi_file(CONV)
    assert d["impronta_testo"] == prima["impronta_testo"]
    per_voce = {p["voce"]: p for t in d["temi"] for p in t["chi_ne_parla"]}
    assert per_voce["Speaker 1"]["nome"] == "Persona Uno"
    assert per_voce["Speaker 1"]["persona_id"] == "person_uno"

    assert per_voce["Speaker 2"]["nome"] == "" and per_voce["Speaker 2"]["persona_id"] == ""

    assert list(S.radice.p("l3/temi-deposito").rglob("*.json"))

    t = pq.read_table(S.radice.p(TS.TABELLA)).to_pylist()
    assert any("Persona Uno" in r["chi_ne_parla"] for r in t)


def test_nome_non_piu_sicuro_esce(S):
    _base(S)
    _gira(S, "--apply")
    S.radice.indice(
        [{"id": CONV, "catture": [CATT], "episodi": [EP]}],
        [(CATT, "Speaker 1", "Persona Uno", "person_uno", "ipotesi")],
    )
    _gira(S, "--apply")
    d = TS.leggi_file(CONV)
    assert all(p["nome"] == "" for t in d["temi"] for p in t["chi_ne_parla"])


def test_senza_indice_i_nomi_restano(S):
    _base(S)
    _gira(S, "--apply")
    S.radice.p("audio/indice/indice.sqlite").unlink()
    _gira(S, "--apply")
    d = TS.leggi_file(CONV)
    assert any(p["nome"] == "Persona Uno" for t in d["temi"] for p in t["chi_ne_parla"])
    assert _ep(S)["temi"]


def test_piu_catture_senza_mappa_non_tocca_i_nomi(S):
    r = S.radice
    r.indice(
        [{"id": CONV2, "catture": [CATT2A, CATT2B], "episodi": []}],
        [(CATT2A, "Speaker 1", "Persona Uno", "person_uno", "da_te")],
    )
    r.temi(
        file_temi(
            conv=CONV2,
            catture=(CATT2A, CATT2B),
            episodi=(),
            temi=[tema("tm_a", 1, "Bilancio", [[0, 100]], voci=("Speaker 1 (1)",))],
        )
    )
    prima = TS.leggi_file(CONV2)
    _gira(S, "--apply")
    assert TS.leggi_file(CONV2) == prima


def test_mappa_delle_voci_di_un_file_con_una_cattura():
    d = TS.normalizza_file(file_temi())
    assert d["voci"] == []
    assert TS.mappa_delle_voci(d) == {
        "Speaker 1": (CATT, "Speaker 1"),
        "Speaker 2": (CATT, "Speaker 2"),
    }
    assert TS.mappa_delle_voci(TS.normalizza_file(file_temi(catture=(CATT2A, CATT2B)))) is None


def test_lo_stadio_dei_temi_scrive_la_mappa_senza_cambiare_l_impronta(tmp_path, monkeypatch):
    monkeypatch.setenv("SBK_DATA", str(tmp_path))
    monkeypatch.setenv("SBK_DATA_ROOT", str(tmp_path))
    st = _carica("xs_l3_temi_riunioni_prova_legami", "xs-l3-temi-riunioni.py")
    b = battute(CATT2A, ("Speaker 1",))[:4] + battute(CATT2B, ("Speaker 2",))[4:]
    conv = st.Conversazione(id=CONV2, principale=CATT2A, catture=[CATT2A, CATT2B])
    lav = st.Lavoro(
        conv=conv,
        strada="intera",
        battute=b,
        impronta=TS.impronta_testo(b),
        unita="secondi",
        righe=TS.righe_con_etichette(b),
    )
    d = st.file_dei_temi(lav, [tema("", 1, "Bilancio", [[0, 100]])], [], "finto", None)
    assert [x["etichetta"] for x in d["voci"]] == ["Speaker 1 (1)", "Speaker 2 (2)"]
    assert d["impronta_testo"] == TS.impronta_testo(b)

    senza = dict(d, voci=[])
    TS.scrivi_file(senza)
    assert st.aggiorna_le_voci(lav) is True
    dopo = TS.leggi_file(CONV2)
    assert dopo["voci"] == d["voci"] and dopo["temi"] == TS.normalizza_file(senza)["temi"]
    assert st.aggiorna_le_voci(lav) is False





def test_due_giri_uguali(S):
    _base(S)
    _gira(S, "--apply")
    prima = S.radice.fotografia()
    letture = len(S.radice.letture)
    _gira(S, "--apply")
    assert S.radice.fotografia() == prima

    assert len(S.radice.letture) == letture


def test_senza_apply_niente_scritto(S, capsys):
    _base(S)
    prima = S.radice.fotografia()
    assert _gira(S) == 0
    assert _gira(S, "--dry-run", "--apply") == 0
    assert S.radice.fotografia() == prima
    out = capsys.readouterr().out
    assert "a secco" in out and "1 fatti legati a un tema su 4" in out


def test_nessun_file_dei_temi(S, capsys):
    assert _gira(S, "--apply") == 0
    assert "niente da legare" in capsys.readouterr().out
    assert not S.radice.p("l3/nlp/facts-by-theme.parquet").exists()


def test_tema_superato_non_esce(S):
    _base(S)
    d = file_temi()
    d["temi"][0]["superato_da"] = "tm_fornitore"
    S.radice.temi(d)
    _gira(S, "--apply")
    assert "tm_bilancio" not in [t["tema_id"] for t in _ep(S)["temi"]]


def test_lanciato_come_processo(S, tmp_path):
    import os
    import subprocess

    _base(S)

    S.radice.p("l3/nlp/deep-facts.parquet").unlink()
    env = {k: v for k, v in os.environ.items() if k not in ("SBK_DATA", "SBK_DATA_ROOT")}
    env.update(SBK_DATA=str(tmp_path), SBK_DATA_ROOT=str(tmp_path))
    p = subprocess.run(
        [sys.executable, str(CS / "xs-l2-temi-legami.py")],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert p.returncode == 0, p.stderr
    assert "a secco" in p.stdout





def test_episodio_senza_temi_resta_uguale_ai_byte():
    ep = ES.make_episode("plaud", REC, title="x")
    d = ES.episode_to_dict(ep)
    assert "temi" not in d
    assert ES.dict_to_episode(d).temi == []
    ep.temi = [
        {"tema_id": "tm_a", "titolo": "Bilancio"},
        {"tema_id": "tm_a", "titolo": "doppio"},
        {"x": 1},
    ]
    d = ES.episode_to_dict(ep)
    assert d["temi"] == [{"tema_id": "tm_a", "titolo": "Bilancio"}]
    assert ES.dict_to_episode(d).temi == d["temi"]


def test_l2_episodi_due_volte_non_perde_i_temi(tmp_path, monkeypatch):
    M = _carica("xs_l2_episodes_prova_temi", "xs-l2-episodes.py")
    ep_dir = tmp_path / "episodes"
    monkeypatch.setattr(M, "EPISODES_DIR", ep_dir)
    monkeypatch.setattr(M, "_pretendi_una_rete", lambda: None)
    righe = [
        {
            "fact_id": f"f{i}",
            "source_type": st,
            "source_id": sid,
            "source_title": "",
            "source_date": "2026-12-10",
            "speaker": "Persona Uno",
            "subject": f"soggetto {i}",
        }
        for i, (st, sid) in enumerate([("plaud", REC), ("tactiq", REC2B), ("email", "thread-1")])
    ]
    pq.write_table(pa.Table.from_pylist(righe), tmp_path / "deep-facts.parquet")

    def giro():
        r = M.build_episodes_from_parquets([tmp_path / "deep-facts.parquet"])
        M.write_all(r["episodes"], {}, apply=True)

    giro()
    temi = [{"tema_id": "tm_a", "titolo": "Bilancio del trimestre"}]
    for eid in (EP, EP2B):
        p = ep_dir / "2026" / f"{eid}.json"
        d = json.loads(p.read_text())
        d["temi"] = temi
        p.write_text(json.dumps(d))
    giro()
    giro()
    for eid in (EP, EP2B):
        assert json.loads((ep_dir / "2026" / f"{eid}.json").read_text())["temi"] == temi
    ep_email = ES.episode_id_for("email", "thread-1")
    assert "temi" not in json.loads((ep_dir / "2026" / f"{ep_email}.json").read_text())


def test_indice_dei_temi_trova_un_titolo(tmp_path, monkeypatch):
    K = _carica("xs_l3_knows_query_prova_temi", "xs-l3-knows-query.py")
    ep_dir = tmp_path / "episodes"
    (ep_dir / "2026").mkdir(parents=True)
    (ep_dir / "2026" / f"{EP}.json").write_text(
        json.dumps(
            {
                "episode_id": EP,
                "source_type": "plaud",
                "subjects": ["Persona Uno"],
                "temi": [{"tema_id": "tm_fiera", "titolo": "Fiera di primavera"}],
            }
        )
    )
    monkeypatch.setattr(K, "EPISODES_DIR", ep_dir)
    monkeypatch.setattr(K, "SUBJECT_INDEX", tmp_path / "subject_index.parquet")
    monkeypatch.setattr(K, "KNOWS_PARQUET", tmp_path / "knows.parquet")

    monkeypatch.setattr(K, "_pid_to_name", lambda: {})
    K._episode_index.cache_clear()
    K._load_subject_index.cache_clear()
    assert K.build_subject_index() == 2
    idx = {
        r["subject_lower"]: r["episode_ids"]
        for r in pq.read_table(tmp_path / "subject_index.parquet").to_pylist()
    }
    assert idx == {"persona uno": [EP], "fiera di primavera": [EP]}
    K._load_subject_index.cache_clear()
    assert K.who_knows_subject("fiera")["n_episodes"] == 1
