""






from __future__ import annotations

import importlib.util
import stat
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _carica():
    spec = importlib.util.spec_from_file_location(
        "sb_istantanee", ROOT / "tools" / "secondbrain" / "sb-istantanee.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sb_istantanee"] = mod
    spec.loader.exec_module(mod)
    return mod


si = _carica()

SORGENTE = """
        let scene = [
            Scena(nome: "1-panoramica") { s in
                s.vaiA(.panoramica)
                s.ispettore = false
            },
            Scena(nome: "5-spesa-chiavi") { s in
                s.vaiA(.spesa)
            },
            Scena(nome: "9-ricerca") { s in
                s.ricerca = "drive"
            },
            Scena(nome: "19-ricerca-dati") { s in
                s.ricerca = "storico completo di Drive"
            },
            Scena(nome: "25-pagine") { s in
                s.sezione = .pagine
            },
        ]
        var fogli: [(String, Foglio)] = [("6-foglio-full-free", .fullRun), ("7-foglio-completa", .completa("x"))]
"""

BINARIO_FINTO = """#!/usr/bin/env python3
import os, sys
from pathlib import Path
out = Path(sys.argv[sys.argv.index("--istantanea") + 1])
out.mkdir(parents=True, exist_ok=True)
if os.environ.get("SB_MISURA") == "1":
    sys.stderr.write("prova-sforo\\t" + os.environ["FINTO_SFORO"] + "\\npanoramica\\t380\\nspesa\\t380\\n"
                     "modelli-riga-l3_extract\\t" + os.environ["FINTO_RIGA"] + "\\nfoglietti\\t540\\n")
    sys.exit(0)
if os.environ.get("FINTO_AMBIENTE"):
    Path(os.environ["FINTO_AMBIENTE"]).open("a").write(os.environ.get("SB_PAGINE_FINTE", "-") + "\\n")
salta = os.environ.get("FINTO_SALTA", "")
for s in os.environ["SB_SCENE"].split(","):
    for a in ("scuro", "chiaro"):
        if f"{s}-{a}" == salta:
            continue
        (out / f"{s}-{a}.png").write_bytes(b"png")
Path(os.environ["FINTO_TRACCIA"]).open("a").write(
    " ".join([os.environ["SB_LARGHEZZA"], os.environ["SB_ISPETTORE"], os.environ["SB_LINGUA"],
              os.environ.get("SB_SELEZIONE", "-"), sys.argv[-2]]) + "\\n")
sys.exit(int(os.environ.get("FINTO_RC", "0")))
"""


def test_le_scene_si_leggono_dal_sorgente_e_i_fogli_a_parte():
    assert si.scene_dal_sorgente(SORGENTE) == [
        "1-panoramica",
        "5-spesa-chiavi",
        "9-ricerca",
        "19-ricerca-dati",
        "25-pagine",
    ]
    assert si.fogli_dal_sorgente(SORGENTE) == ["6-foglio-full-free", "7-foglio-completa"]


def test_due_scene_con_lo_stesso_numero_si_vedono():
    assert si.numeri_doppi(["1-a", "2-b", "6-foglio-x"]) == []
    assert si.numeri_doppi(["1-a", "5-b", "5-c", "42-d", "42-e"]) == ["5", "42"]


def test_nel_banco_vero_nessun_numero_e_doppio():
    sorgente = (si.SORGENTI / "main.swift").read_text()
    nomi = si.scene_dal_sorgente(sorgente) + si.fogli_dal_sorgente(sorgente)
    assert len(nomi) > 30
    assert si.numeri_doppi(nomi) == []


def test_le_sezioni_di_ogni_scena_comprese_vaia_e_ricerca():
    sez = si.sezioni_delle_scene(SORGENTE)
    assert sez["1-panoramica"] == {"panoramica"}
    assert sez["5-spesa-chiavi"] == {"spesa"}
    assert sez["9-ricerca"] == {"ricerca"}
    assert sez["25-pagine"] == {"pagine"}


    vere = si.sezioni_delle_scene((si.SORGENTI / "main.swift").read_text())
    assert vere["17-ricerca-regole"] == {"ricerca"}
    assert si.sezioni_delle_scene('Scena(nome: "1-x") { s in\n    s.ricerca = L.l("a", "b")\n},')[
        "1-x"
    ] == {"ricerca"}


def test_la_copertura_dice_manca_per_una_voce_senza_scena():
    sez = si.sezioni_delle_scene(SORGENTE)
    cop = si.copertura(sez, ["cose", "dati", "pagine"], ["panoramica", "spesa", "regole"])
    assert cop["barra:cose"] == []
    assert cop["barra:dati"] == ["1-panoramica", "5-spesa-chiavi"]
    assert cop["foglietto:regole"] == []
    testo = si.scrivi_copertura(cop)
    assert "barra:cose\tMANCA\n" in testo
    assert "foglietto:spesa\t5-spesa-chiavi\n" in testo


def test_voci_e_foglietti_veri_si_leggono_dai_sorgenti():
    voci = si.voci_della_barra((si.SORGENTI / "Finestra.swift").read_text())
    fogl = si.foglietti_di_data((si.SORGENTI / "Store.swift").read_text())

    assert voci[:2] == ["progetti", "cose"] and "dati" in voci and "pagine" in voci

    di_prima = "static let parti: [[Sezione]] = [\n        [.generale],\n    ]\n"
    assert si.voci_della_barra(di_prima) == ["cose", "generale"]
    assert fogl == ["panoramica", "fonti", "pipeline", "run", "regole", "spesa"]


def test_la_matrice_fa_otto_giri_e_conta_scene_per_due_aspetti():
    giri = si.matrice(["1-a", "5-b"], [1100, 1250], ["0", "1"], ["it", "en"])
    assert len(giri) == 8
    assert {g.cartella for g in giri} == {
        f"{w}-pannello{p}-{lg}" for w in (1100, 1250) for p in "01" for lg in ("it", "en")
    }
    assert si.file_attesi(giri[0]) == [
        "1100-pannello0-it/1-a-scuro.png",
        "1100-pannello0-it/1-a-chiaro.png",
        "1100-pannello0-it/5-b-scuro.png",
        "1100-pannello0-it/5-b-chiaro.png",
    ]
    assert sum(len(si.file_attesi(g)) for g in giri) == 2 * 8 * 2


def test_il_giro_peggiore_ha_la_sua_cartella_e_la_barra_a_280():
    g = si.Giro(1100, "1", "en", ("5-b",), barra=280)
    assert g.cartella == "1100-pannello1-en-barra280"
    env = si.ambiente_del_giro(g, "stadio:l0_download")
    assert env == {
        "SB_SCENE": "5-b",
        "SB_LARGHEZZA": "1100",
        "SB_ISPETTORE": "1",
        "SB_LINGUA": "en",
        "SB_SELEZIONE": "stadio:l0_download",
        "SB_BARRA_LATERALE": "280",
    }
    assert "SB_SELEZIONE" not in si.ambiente_del_giro(
        si.Giro(1100, "0", "it", ("5-b",)), "stadio:l0_download"
    )


def test_senza_scene_scelte_la_ricerca_vera_resta_fuori():
    tutte = si.scene_dal_sorgente(SORGENTE)
    assert "19-ricerca-dati" not in si.scene_scelte(None, tutte)
    assert si.scene_scelte("5,25", tutte) == ["5-spesa-chiavi", "25-pagine"]
    assert si.scene_scelte("19", tutte) == ["19-ricerca-dati"]


def test_la_misura_si_legge_e_salta_le_righe_di_appkit():
    testo = (
        "2026-12-03 SecondBrain[1:2] WARNING: x\npanoramica\t380\nfoglietti\t612\nscena 5-spesa\n"
    )
    assert si.leggi_misure(testo) == {"panoramica": 380, "foglietti": 612}


def test_le_soglie_della_scelta_per_classe():
    assert si.classe("pipeline") == "dettaglio"
    assert si.classe("stadio-l0_download") == "dettaglio"
    assert si.classe("spesa") == "senza"
    assert si.classe("recenti") == "senza"
    assert si.classe("modelli-riga-l3_extract") == "stretta"
    assert si.classe("modelli-stretta-l3_extract") == "stretta"
    assert si.classe("modelli-larga-l3_extract") is None
    assert si.classe("foglietti") == "foglietti"
    assert si.SOGLIE_220 == {"dettaglio": 503, "senza": 824, "stretta": 503, "foglietti": 559}


def test_controlla_e_rosso_sulla_riga_di_oggi_e_verde_sotto_soglia():

    assert si.controlla({"modelli-riga-l3_extract": 762}) == [
        "modelli-riga-l3_extract 762 oltre 503 (stretta)"
    ]
    assert si.controlla({"modelli-riga-l3_extract": 480, "foglietti": 559, "spesa": 824}) == []
    assert si.controlla({"foglietti": 560}) == ["foglietti 560 oltre 559 (foglietti)"]
    assert si.controlla({"fonti": 470}, si.SOGLIE_280) == ["fonti 470 oltre 443 (dettaglio)"]


def test_le_pagine_a_380_sono_cieche():
    assert si.pagine_cieche({"panoramica": 380, "spesa": 380, "foglietti": 380, "fonti": 612}) == [
        "panoramica",
        "spesa",
    ]


@pytest.fixture
def banco(tmp_path, monkeypatch):
    bin_ = tmp_path / "SecondBrain"
    bin_.write_text(BINARIO_FINTO)
    bin_.chmod(bin_.stat().st_mode | stat.S_IEXEC)
    traccia = tmp_path / "traccia.txt"
    monkeypatch.setenv("FINTO_TRACCIA", str(traccia))
    monkeypatch.setenv("FINTO_RIGA", "480")
    monkeypatch.setenv("FINTO_SFORO", "956")
    monkeypatch.setattr(si, "memoria_ferma", lambda: None)
    return bin_, tmp_path / "foto", traccia


def _lancia(bin_, foto, *altro):
    return si.main(["--binario", str(bin_), "--cartella", str(foto), "--scene", "1,5", *altro])


def test_giro_intero_verde_con_tutti_i_file(banco, capsys):
    bin_, foto, traccia = banco
    assert _lancia(bin_, foto, "--soglie") == 0
    righe = traccia.read_text().splitlines()
    assert len(righe) == 8

    assert all(r.endswith(" -radice") for r in righe)
    assert "1250 1 en stadio:l0_download -radice" in righe
    out = capsys.readouterr().out
    assert out.strip().splitlines()[-1] == "8 di 8 giri, 32 di 32 file"
    assert (foto / "copertura.txt").is_file()
    assert "8 di 8 giri" in (foto / "giri.txt").read_text()
    assert (foto / "misure-it.txt").read_text().startswith("prova-sforo\t956\npanoramica\t380")


def test_un_file_che_manca_fa_uscire_1(banco, monkeypatch, capsys):
    bin_, foto, _ = banco
    monkeypatch.setenv("FINTO_SALTA", "5-spesa-chiavi-chiaro")
    assert _lancia(bin_, foto, "--senza-misura") == 1
    assert capsys.readouterr().out.strip().splitlines()[-1] == "8 di 8 giri, 24 di 32 file"
    assert "manca 1100-pannello0-it/5-spesa-chiavi-chiaro.png" in (foto / "giri.txt").read_text()


def test_un_giro_che_esce_1_fa_uscire_1(banco, monkeypatch, capsys):
    bin_, foto, _ = banco
    monkeypatch.setenv("FINTO_RC", "1")
    assert _lancia(bin_, foto, "--senza-misura") == 1
    assert capsys.readouterr().out.strip().splitlines()[-1] == "0 di 8 giri, 32 di 32 file"


def test_una_misura_oltre_ferma_solo_con_soglie(banco, monkeypatch, capsys):
    bin_, foto, _ = banco
    monkeypatch.setenv("FINTO_RIGA", "762")
    assert _lancia(bin_, foto) == 0
    assert _lancia(bin_, foto, "--soglie") == 1
    assert "OLTRE it modelli-riga-l3_extract 762 oltre 503 (stretta)" in capsys.readouterr().out


def test_la_memoria_alta_ferma_prima_del_giro_con_75(banco, monkeypatch):
    bin_, foto, traccia = banco
    monkeypatch.setattr(si, "memoria_ferma", lambda: "G3-cedere")
    assert _lancia(bin_, foto) == 75
    assert not traccia.exists()


def test_la_cartella_delle_foto_non_sta_nel_repo(banco):
    bin_, _, _ = banco
    assert si.main(["--binario", str(bin_), "--cartella", str(ROOT / "tmp-foto")]) == 2
    assert not (ROOT / "tmp-foto").exists()


def test_lo_stato_ha_un_file_per_lingua_e_il_motore_e_quello_della_copia():
    cmd = si.comando(
        Path("/b/SecondBrain"), Path("/f/x"), Path("/s/stato-{lingua}.json"), Path("/copia"), "en"
    )
    assert cmd == [
        "/b/SecondBrain",
        "--istantanea",
        "/f/x",
        "--stato",
        "/s/stato-en.json",
        "-radice",
        "/copia",
    ]
    assert "--stato" not in si.comando(Path("/b"), Path("/f"), None, Path("/c"), "it")


def test_la_misura_cieca_si_vede_dalla_pagina_di_prova():

    assert (
        si.misura_cieca({"prova-sforo": 380})
        == "misura cieca: la pagina di prova larga 900 risponde 380"
    )
    assert si.misura_cieca({}) == "misura cieca: manca la riga prova-sforo"
    assert si.misura_cieca({"prova-sforo": 956}) is None
    assert si.classe("prova-sforo") is None


def test_la_misura_cieca_ferma_con_soglie_e_avvisa_senza(banco, monkeypatch, capsys):
    bin_, foto, _ = banco
    monkeypatch.setenv("FINTO_SFORO", "380")
    assert _lancia(bin_, foto) == 0
    assert "it misura cieca" in capsys.readouterr().out
    assert _lancia(bin_, foto, "--soglie") == 1
    assert (
        "GUASTA it misura cieca: la pagina di prova larga 900 risponde 380"
        in capsys.readouterr().out
    )


def test_l_ambiente_del_banco_viene_dal_file_dello_stato(tmp_path):

    (tmp_path / "stato-en.json").write_text(
        '{"banco_ambiente": {"SB_PAGINE_FINTE": "/f", "N": 3, "X": [1]}}'
    )
    (tmp_path / "stato-it.json").write_text('{"stato": {}}')
    (tmp_path / "rotto-en.json").write_text("{non è json")
    modello = tmp_path / "stato-{lingua}.json"
    assert si.ambiente_del_banco(modello, "en") == {"SB_PAGINE_FINTE": "/f", "N": "3"}
    assert si.ambiente_del_banco(modello, "it") == {}
    assert si.ambiente_del_banco(tmp_path / "rotto-{lingua}.json", "en") == {}
    assert si.ambiente_del_banco(tmp_path / "manca.json", "en") == {}
    assert si.ambiente_del_banco(None, "en") == {}


def test_il_lanciatore_passa_sempre_l_ambiente_del_banco(banco, monkeypatch, tmp_path):

    bin_, foto, _ = banco
    traccia = tmp_path / "ambiente.txt"
    monkeypatch.setenv("FINTO_AMBIENTE", str(traccia))
    monkeypatch.delenv("SB_PAGINE_FINTE", raising=False)
    stato = tmp_path / "s-it.json"
    stato.write_text('{"banco_ambiente": {"SB_PAGINE_FINTE": "/pagine/finte"}}')
    (tmp_path / "s-en.json").write_text('{"banco_ambiente": {"SB_PAGINE_FINTE": "/pagine/finte"}}')
    assert _lancia(bin_, foto, "--stato", str(tmp_path / "s-{lingua}.json")) == 0
    righe = traccia.read_text().splitlines()
    assert righe and set(righe) == {"/pagine/finte"}


def test_le_cartelle_vuote_del_banco_si_creano_solo_sotto_il_prefisso(tmp_path, monkeypatch):
    ""

    prefisso = str(tmp_path / "banco-prova-")
    monkeypatch.setattr(si, "PREFISSO_BANCO", prefisso)
    gia = tmp_path / "banco-prova-overview" / "gia"
    gia.mkdir(parents=True)
    (gia / "dentro.txt").write_text("x")
    amb = {
        "SBK_DATA_ROOT": prefisso + "overview/dato",
        "SB_REGOLE_MAC_DIR": prefisso + "overview/regole-mac",
        "SB_PERMESSI_DIR": str(gia),
        "SB_PAGINE_FINTE": prefisso + "overview/pagine.json",
        "FUORI": str(tmp_path / "altrove" / "dato"),
        "SU": prefisso + "overview/../../fuga",
        "SB_AVVISI_SECCO": "1",
    }
    fatte = si.crea_cartelle_del_banco(amb)
    assert sorted(fatte) == sorted([prefisso + "overview/dato", prefisso + "overview/regole-mac"])
    assert Path(prefisso + "overview/dato").is_dir()
    assert (gia / "dentro.txt").read_text() == "x"
    assert not Path(prefisso + "overview/pagine.json").exists()
    assert not (tmp_path / "altrove").exists() and not (tmp_path / "fuga").exists()
    assert si.crea_cartelle_del_banco(amb) == []


def test_il_lanciatore_crea_le_cartelle_del_banco_prima_del_giro(banco, monkeypatch, tmp_path):
    bin_, foto, _ = banco
    prefisso = str(tmp_path / "banco-prova-")
    monkeypatch.setattr(si, "PREFISSO_BANCO", prefisso)
    corpo = '{"banco_ambiente": {"SB_REGOLE_MAC_DIR": "' + prefisso + 'overview/regole-mac"}}'
    (tmp_path / "s-it.json").write_text(corpo)
    (tmp_path / "s-en.json").write_text(corpo)
    assert _lancia(bin_, foto, "--stato", str(tmp_path / "s-{lingua}.json")) == 0
    assert Path(prefisso + "overview/regole-mac").is_dir()


def test_coi_fogli_il_banco_disegna_anche_i_fogli_scelti(banco, capsys):

    bin_, foto, _ = banco
    assert (
        si.main(
            ["--binario", str(bin_), "--cartella", str(foto), "--scene", "1,75", "--senza-misura"]
        )
        == 0
    )
    assert not list(foto.rglob("75-foglio-modifiche-chiaro.png"))
    assert (
        si.main(
            [
                "--binario",
                str(bin_),
                "--cartella",
                str(foto),
                "--scene",
                "1,75",
                "--senza-misura",
                "--fogli",
            ]
        )
        == 0
    )
    assert len(list(foto.rglob("75-foglio-modifiche-chiaro.png"))) == 8
    assert "75-foglio-modifiche" in si.fogli_dal_sorgente((si.SORGENTI / "main.swift").read_text())


def test_la_memoria_vera_si_legge_da_sbk_resources():

    assert si.memoria_ferma() in (None, "G3-cedere", "G4-terminare")






ESTENSIONE = """
        RegistroSezioni.aggiungi(SchedaSezione(
            sezione: .prova,
            nome: { "Prova" },
            barra: PostoInBarra(parte: 3, prima: .strumenti)))
        RegistroSezioni.scene += [
            ScenaDiEstensione(nome: "41-prova-due", dopo: "40-prova") { s in
                s.vaiA(.prova)
            },
            ScenaDiEstensione(nome: "40-prova", dopo: "2-dati", soloLaSua: true) { s in
                s.sezione = .prova
            },
            ScenaDiEstensione(nome: "95-senza-posto", dopo: "non-esiste") { s in
                s.sezione = .prova
            },
        ]
        store.sezione = .cose
"""


def test_le_scene_di_un_estensione_vanno_dopo_quella_che_nominano():
    aggiunte = si.scene_delle_estensioni(ESTENSIONE)
    assert aggiunte == [
        ("41-prova-due", "40-prova"),
        ("40-prova", "2-dati"),
        ("95-senza-posto", "non-esiste"),
    ]
    assert si.con_le_scene_delle_estensioni(["1-cose", "2-dati", "3-posta"], aggiunte) == [
        "1-cose",
        "2-dati",
        "40-prova",
        "41-prova-due",
        "3-posta",
        "95-senza-posto",
    ]

    assert si.con_le_scene_delle_estensioni(["2-dati", "40-prova"], aggiunte[:2]) == [
        "2-dati",
        "40-prova",
        "41-prova-due",
    ]


def test_le_sezioni_delle_scene_di_un_estensione_non_escono_dall_elenco():
    sezioni = si.sezioni_delle_scene_di_estensione(ESTENSIONE)
    assert sezioni == {
        "41-prova-due": {"prova"},
        "40-prova": {"prova"},
        "95-senza-posto": {"prova"},
    }


def test_le_voci_di_un_estensione_entrano_in_barra_al_loro_posto():
    assert si.con_le_voci_delle_estensioni(["cose", "dati", "strumenti"], ESTENSIONE) == [
        "cose",
        "dati",
        "prova",
        "strumenti",
    ]
    assert si.con_le_voci_delle_estensioni(["cose", "dati"], ESTENSIONE) == [
        "cose",
        "dati",
        "prova",
    ]
    assert si.con_le_voci_delle_estensioni(["cose"], "") == ["cose"]


def test_nel_banco_vero_ogni_scena_di_estensione_trova_il_suo_posto_e_nessun_numero_e_doppio():
    estensioni = si.sorgenti_delle_estensioni()
    base = si.scene_dal_sorgente((si.SORGENTI / "main.swift").read_text())
    aggiunte = si.scene_delle_estensioni(estensioni)
    tutte = si.con_le_scene_delle_estensioni(base, aggiunte)
    assert len(tutte) == len(base) + len(aggiunte)
    for nome, dopo in aggiunte:
        assert tutte.index(nome) > tutte.index(dopo), nome
    assert si.numeri_doppi(tutte) == []
    voci = si.con_le_voci_delle_estensioni(
        si.voci_della_barra((si.SORGENTI / "Finestra.swift").read_text()), estensioni
    )
    sezioni = si.sezioni_delle_scene((si.SORGENTI / "main.swift").read_text())
    sezioni.update(si.sezioni_delle_scene_di_estensione(estensioni))
    foglietti = si.foglietti_di_data((si.SORGENTI / "Store.swift").read_text())
    senza = [k for k, v in si.copertura(sezioni, voci, foglietti).items() if not v]
    assert senza == [], senza
