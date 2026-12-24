""









from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from collections import namedtuple
from datetime import UTC, datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SB = ROOT / "tools" / "secondbrain"
for _p in (str(ROOT / "tools"), str(SB)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import sb_stato_mac as M  # noqa: E402

INTESTAZIONE = (
    "ts,seg_pct,seg_total,seg_limit,free_gb,compressed_gb,swap_used_mb,swapfiles,top1_gb,top1_name,top2_gb,"
    "top2_name,load1"
)
Uso = namedtuple("Uso", "total used free")

ADESSO = time.mktime((2026, 12, 7, 18, 0, 0, 0, 0, -1))

RIPARTITO = ADESSO - 5 * 3600 - 300


def _ts(t: float) -> str:
    return datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M:%S")


def _utc(t: float) -> str:
    return datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%dT%H:%M:%S")


def _iso(t: float) -> str:
    return datetime.fromtimestamp(t).astimezone().isoformat(timespec="seconds")



LIMITE = 1_000_000


def _telemetria(percorso: Path, campioni: list[tuple]) -> None:
    ""

    righe = [INTESTAZIONE]
    for i, c in enumerate(campioni):
        t, pct, gb, swap = c[:4]
        tot = c[4] if len(c) > 4 else int(pct * LIMITE / 100) + i % 7
        righe.append(
            f"{_ts(t)},{int(pct)},{tot},{LIMITE},0.1,{gb},{swap},1,40.0,python3,1.0,claude,3.0"
        )
    percorso.write_text("\n".join(righe) + "\n", encoding="utf-8")


def _regolare(
    da: float, a: float, passo: int = 30, pct: float = 20, gb: float = 10.0
) -> list[tuple]:
    out, t = [], da
    while t <= a:
        out.append((t, pct, gb, 20000.0))
        t += passo
    return out


@pytest.fixture
def finto(tmp_path, monkeypatch):
    ""
    radice = tmp_path / "dati"
    regole = tmp_path / "regole"
    (radice / "system").mkdir(parents=True)
    regole.mkdir()
    tele = tmp_path / "mem-telemetry.csv"
    domanda = tmp_path / "demand-history.jsonl"
    coda = tmp_path / "failure-queue.json"
    monkeypatch.setenv("SBK_DATA_ROOT", str(radice))
    monkeypatch.setenv("SB_REGOLE_MAC_DIR", str(regole))
    monkeypatch.setenv("SB_TELEMETRIA_MEMORIA", str(tele))
    monkeypatch.setenv("SB_DOMANDA_SESSIONI", str(domanda))
    monkeypatch.setenv("SBK_CODA_FALLITI", str(coda))


    monkeypatch.setenv("SB_ATTIVITA_DIR", str(tmp_path / "attivita"))
    monkeypatch.delenv("SB_COSE_ADESSO", raising=False)
    for m in ("sb_attivita", "sb_cose"):
        monkeypatch.delitem(sys.modules, m, raising=False)
    monkeypatch.setattr(M, "_pressione", lambda: (21, 10.4))
    monkeypatch.setattr(M, "_uso_disco", lambda: Uso(8000 * 10**9, 3000 * 10**9, 5000 * 10**9))
    monkeypatch.setattr(M, "_avvio_del_mac", lambda: ADESSO - 30 * 86400)
    monkeypatch.setattr(M, "_ram_gb", lambda: 128)

    monkeypatch.setattr(M, "_memoria_usata", lambda: 80.0)
    monkeypatch.setattr(
        M,
        "_soglie_disco",
        lambda: {
            "attenzione_pct": 15,
            "errore_pct": 5,
            "autonomia_attenzione_giorni": 30,
            "autonomia_errore_giorni": 7,
            "raffica_gb_ora": 50,
        },
    )
    _telemetria(tele, _regolare(ADESSO - 8 * 86400, ADESSO - 10))
    domanda.write_text(json.dumps({"t": ADESSO - 60, "b": 48 * 1024**3, "n": 70}) + "\n")
    coda.write_text("[]")
    stato = {
        "scritto": _iso(ADESSO - 120),
        "da_guardare": 1,
        "regole": [
            {
                "chiave": "app-doppie",
                "nome": "Una copia sola di ogni app",
                "nome_en": "One copy of each app",
                "esito": "da guardare",
                "dal": _iso(ADESSO - 4 * 86400),
                "dal_almeno": True,
            },
            {
                "chiave": "memoria-fseventsd",
                "nome": "Il servizio dei file",
                "esito": "a posto",
                "riavvio_gb": 40.0,
                "misura": {"pid": 200, "gb": 0.5, "dal": _iso(RIPARTITO)},
                "misurata_il": _iso(ADESSO - 120),
            },
            {
                "chiave": "memoria-processi",
                "nome": "I processi",
                "esito": "a posto",
                "piu_pesante": {"gb": 24.6, "tipo": "app"},
            },
        ],
    }
    (regole / "stato.json").write_text(json.dumps(stato))
    giri = []
    for i in range(12):
        t = ADESSO - 6 * 3600 + i * 600
        giri.append(
            {
                "ora": _iso(t),
                "regole": {
                    "app-doppie": {"esito": "da guardare"},
                    "memoria-fseventsd": {
                        "esito": "a posto",
                        "pid": 100 if i < 6 else 200,
                        "gb": 31.0 if i < 6 else 0.5,
                    },
                    "memoria-processi": {"esito": "a posto", "gb": 24.6},
                },
            }
        )
    (regole / "giri.jsonl").write_text("".join(json.dumps(g) + "\n" for g in giri))
    (regole / "registro.jsonl").write_text(
        json.dumps(
            {"ora": _iso(ADESSO - 2 * 86400), "cosa": "tolta da Spotlight", "cartella": "/x"}
        )
        + "\n"
        + json.dumps(
            {"ora": _iso(ADESSO - 2 * 86400), "cosa": "nell'elenco da prima", "cartella": "/y"}
        )
        + "\n"
    )

    punti = [
        {"t": ADESSO - 6 * 86400 + h * 3600, "libero": int((7000 - h * 2000 / 144) * 10**9)}
        for h in range(0, 144, 3)
    ]
    (radice / "system" / "secondbrain-disco.jsonl").write_text(
        "".join(json.dumps(p) + "\n" for p in punti)
    )
    return {
        "radice": radice,
        "regole": regole,
        "tele": tele,
        "coda": coda,
        "tmp": tmp_path,
        "attivita": tmp_path / "attivita",
    }


def _metriche(radice: Path, righe: list[dict]) -> None:
    (radice / "system" / "pipeline-metrics.jsonl").write_text(
        "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in righe)
    )





def test_tutte_le_parti_ci_sono_col_dato_presente(finto):
    d = M.stato_mac(ADESSO)
    assert d["ok"] is True and d["contratto"] == M.CONTRATTO
    assert d["guasti"] == []
    for parte in (
        "adesso",
        "memoria_24h",
        "memoria_7g",
        "fermi",
        "successo",
        "chi_pesa",
        "da_migliorare",
        "disco",
        "regole",
        "pulizia",
    ):
        assert d[parte] is not None, parte
    assert d["adesso"]["livello"] == "bene"
    assert set(d["adesso"]["numeri"]) == {"memoria", "fermi", "disco", "regole"}
    assert d["adesso"]["scelte_tue"]["n"] == 1

    R = M._risorse()
    assert d["adesso"]["soglie"]["attesa"] == round(R.SEG_ADMIT_MAX * 100)
    assert d["parole"] == dict(M._parole())
    json.dumps(d)


def test_il_verdetto_segue_la_scala(finto, monkeypatch):

    (finto["radice"] / "system" / "secondbrain-disco.jsonl").write_text(
        json.dumps({"t": ADESSO - 3 * 86400, "libero": 5000 * 10**9}) + "\n"
    )
    s = M._scala()
    for pct, livello, tono in (
        (s["sforzo"] - 1, "bene", "neutro"),
        (s["sforzo"], "sforzo", "neutro"),
        (s["attesa"], "attesa", "attenzione"),
        (s["critica"], "critica", "errore"),
    ):
        monkeypatch.setattr(M, "_pressione", lambda p=pct: (p, 50.0))
        a = M.stato_mac(ADESSO)["adesso"]
        assert (a["livello"], a["verdetto"]["tono"]) == (livello, tono), pct
    monkeypatch.setattr(M, "_pressione", lambda: (None, None))
    a = M.stato_mac(ADESSO)["adesso"]
    assert a["livello"] == "non_misurata" and "memoria" not in a["numeri"]





def test_la_serie_delle_24_ore_ha_il_tetto_e_il_massimo_del_passo(finto):
    campioni = _regolare(ADESSO - 30 * 3600, ADESSO, passo=10)

    campioni.append((ADESSO - 5 * 3600 + 5, 88, 70.0, 20000.0))
    campioni.sort()
    _telemetria(finto["tele"], campioni)
    m = M.stato_mac(ADESSO)["memoria_24h"]
    assert 0 < len(m["punti"]) <= 720
    assert m["passo_s"] == 120
    assert all(m["da"] <= p["t"] <= m["a"] for p in m["punti"])
    assert max(p["pct"] for p in m["punti"]) == 88
    assert max(p["gb"] for p in m["punti"]) == 70.0
    assert m["massimo"]["pct"] == 88
    assert m["buchi"] == []
    assert {s["pct"] for s in m["soglie"]} >= {M._scala()["attesa"], 100}


def test_la_serie_si_spezza_dove_manca_la_telemetria(finto):
    campioni = _regolare(ADESSO - 24 * 3600, ADESSO - 10 * 3600) + _regolare(
        ADESSO - 9 * 3600, ADESSO - 60
    )
    _telemetria(finto["tele"], campioni)
    m = M.stato_mac(ADESSO)["memoria_24h"]
    assert len(m["buchi"]) == 1
    buco = m["buchi"][0]
    assert buco["a"] - buco["da"] >= 3600 - 60
    tratti = {p["tratto"] for p in m["punti"]}
    assert tratti == {0, 1}
    assert not any(buco["da"] < p["t"] < buco["a"] - 120 for p in m["punti"])


def test_la_telemetria_vecchia_si_dice_con_l_ora(finto):
    _telemetria(finto["tele"], _regolare(ADESSO - 20 * 3600, ADESSO - 900))
    m = M.stato_mac(ADESSO)["memoria_24h"]
    assert m["vecchia"] is True
    assert M._ora(m["ultima_lettura"]) in m["frase_vecchia"]


def test_senza_telemetria_manca_la_memoria_nel_tempo_e_il_resto_c_e(finto):
    finto["tele"].unlink()
    d = M.stato_mac(ADESSO)
    assert d["memoria_24h"] is None and d["memoria_7g"] is None
    assert d["guasti"] == []
    for parte in ("adesso", "fermi", "successo", "chi_pesa", "disco", "regole", "da_migliorare"):
        assert d[parte] is not None, parte


def test_una_telemetria_con_un_altra_intestazione_non_ferma_il_resto(finto):
    finto["tele"].write_text("quando,memoria\n2026-12-07 10:00:00,20\n")
    d = M.stato_mac(ADESSO)
    assert d["ok"] is True
    assert d["memoria_24h"] is None and d["memoria_7g"] is None
    assert [g["parte"] for g in d["guasti"]] == ["telemetria"]
    assert d["disco"] is not None and d["regole"] is not None


def test_una_telemetria_con_righe_rotte_salta_le_righe(finto):
    campioni = _regolare(ADESSO - 3600, ADESSO - 30)
    _telemetria(finto["tele"], campioni)
    with finto["tele"].open("a") as f:
        f.write("riga rotta\n2026-12-07 17:59:59,non-un-numero,1\n")
    m = M.stato_mac(ADESSO)["memoria_24h"]
    assert m["punti"] and all(isinstance(p["pct"], int) for p in m["punti"])


def test_la_coda_si_legge_dal_fondo_e_non_intera(finto, monkeypatch):

    _telemetria(finto["tele"], _regolare(ADESSO - 30 * 86400, ADESSO - 30, passo=60))
    letti = []
    vero = Path.open

    class Conta:
        def __init__(self, f):
            self.f = f

        def __enter__(self):
            return self

        def __exit__(self, *a):
            self.f.close()

        def read(self, n=-1):
            b = self.f.read(n)
            letti.append(len(b))
            return b

        def __getattr__(self, k):
            return getattr(self.f, k)

    def apri(self, *a, **k):
        f = vero(self, *a, **k)
        return Conta(f) if self == finto["tele"] else f

    monkeypatch.setattr(Path, "open", apri)
    s = M.stato_mac(ADESSO)["memoria_7g"]
    assert s is not None and len(s["punti"]) <= 168
    assert sum(letti) < finto["tele"].stat().st_size / 2


def test_i_sette_giorni_contano_i_minuti_sopra_le_soglie(finto):
    s = M._scala()
    campioni = _regolare(ADESSO - 7 * 86400 + 3600, ADESSO - 3 * 3600)

    campioni += _regolare(ADESSO - 3 * 3600 + 30, ADESSO - 2 * 3600, pct=s["attesa"] + 1)
    campioni += _regolare(ADESSO - 2 * 3600 + 30, ADESSO - 30)
    _telemetria(finto["tele"], campioni)
    m = M.stato_mac(ADESSO)["memoria_7g"]
    assert len(m["punti"]) <= 168
    sopra = sum(g["minuti_sopra"][str(s["attesa"])] for g in m["giorni"])
    assert 58 <= sopra <= 61
    assert str(s["attesa"]) in m["frase"]
    assert m["swap"]["adesso_gb"] == round(20000 / 1024, 1)





def test_i_fermi_si_contano_dallo_status_mai_dall_uscita_75(finto):
    t = ADESSO - 3 * 3600
    _metriche(
        finto["radice"],
        [
            {
                "ts": _utc(t),
                "source": "L2 Merge",
                "script": "xs-l2-merge",
                "stadio_id": "l2_merge",
                "status": "yield_memoria",
                "exit_code": 75,
                "seg_ratio_inizio": 0.91,
            },

            {
                "ts": _utc(t + 60),
                "source": "L3 Extract",
                "status": "senza_abbonamento",
                "exit_code": 75,
            },
            {"ts": _utc(t + 90), "source": "L3 Extract", "status": "non_adesso", "exit_code": 75},
            {"ts": _utc(t + 120), "source": "Vecchio", "status": "failure", "exit_code": 75},
            {
                "ts": _utc(t + 200),
                "source": "L3 Index",
                "script": "xs-l3-index",
                "status": "killed_pressione",
                "exit_code": -9,
                "seg_ratio_inizio": 0.93,
            },
        ],
    )
    f = M.stato_mac(ADESSO)["fermi"]
    assert f["n_settimana"] == 2
    assert [v["tipo"] for v in f["voci"]] == ["fermato", "ceduto"]

    assert all("L2 Merge" not in v["frase"] and "L3 Index" not in v["frase"] for v in f["voci"])
    assert f["voci"][1]["serviva"] is True


def test_la_coda_e_le_misure_dello_stesso_fermo_contano_una_volta(finto):
    t = ADESSO - 3 * 3600
    _metriche(
        finto["radice"],
        [
            {
                "ts": _utc(t),
                "source": "L2 Merge",
                "script": "xs-l2-merge",
                "stadio_id": "l2_merge",
                "status": "killed_budget",
                "exit_code": -15,
                "seg_ratio_inizio": 0.3,
            }
        ],
    )
    finto["coda"].write_text(
        json.dumps(
            [
                {
                    "timestamp": datetime.fromtimestamp(t + 5, UTC).isoformat(),
                    "source": "L2 Merge",
                    "script_name": "xs-l2-merge",
                    "error_type": "memory_kill",
                    "error_message": "Guardiano memoria: budget",
                },

                {
                    "timestamp": datetime.fromtimestamp(ADESSO - 49 * 86400, UTC).isoformat(),
                    "source": "L3 Index",
                    "script_name": "xs-l3-index",
                    "error_type": "memory_kill",
                    "error_message": "Guardiano memoria: budget",
                },

                {
                    "timestamp": datetime.fromtimestamp(t, UTC).isoformat(),
                    "source": "X",
                    "error_type": "SystemExit",
                    "error_message": "sys.exit(75)",
                },
            ]
        )
    )
    f = M.stato_mac(ADESSO)["fermi"]
    assert f["n_settimana"] == 1
    assert len(f["piu_vecchi"]) == 1
    assert f["voci"][0]["serviva"] is None
    assert "L3 Index" not in f["piu_vecchi"][0]["frase"]


def test_un_fermo_con_la_memoria_bassa_va_da_migliorare(finto):

    (finto["radice"] / "system" / "secondbrain-disco.jsonl").write_text(
        json.dumps({"t": ADESSO - 3 * 86400, "libero": 5000 * 10**9}) + "\n"
    )
    t = ADESSO - 3 * 3600
    _metriche(
        finto["radice"],
        [
            {
                "ts": _utc(t),
                "source": "L2 Merge",
                "script": "xs-l2-merge",
                "stadio_id": "l2_merge",
                "status": "yield_memoria",
                "exit_code": 75,
                "seg_ratio_inizio": 0.30,
            }
        ],
    )
    d = M.stato_mac(ADESSO)
    assert d["fermi"]["voci"][0]["serviva"] is False
    voci = d["da_migliorare"]["voci"]
    assert [v["chiave"] for v in voci] == ["fermo_senza_bisogno"]
    assert d["da_migliorare"]["vuoto"] is None
    assert "30" in voci[0]["frase"]


def test_senza_fermi_e_col_disco_lungo_da_migliorare_e_vuoto_con_l_ora(finto, monkeypatch):

    (finto["radice"] / "system" / "secondbrain-disco.jsonl").write_text(
        json.dumps({"t": ADESSO - 3 * 86400, "libero": 5000 * 10**9}) + "\n"
    )
    d = M.stato_mac(ADESSO)["da_migliorare"]
    assert d["voci"] == []
    assert M._ora(ADESSO) in d["vuoto"]





def test_il_disco_col_ritmo_e_il_disco_che_scende_sotto_la_soglia(finto):
    d = M.stato_mac(ADESSO)
    disco = d["disco"]
    assert disco["libero_gb"] == 5000 and disco["totale_gb"] == 8000
    assert 300 < disco["ritmo_gb_giorno"] < 360
    assert 13 < disco["giorni_autonomia"] < 17
    assert disco["salute"] == "attenzione" and disco["motivo"] == "autonomia"
    assert disco["proiezione"]["giorni"] == disco["giorni_autonomia"]
    assert disco["storia"][-1]["gb"] == 5000.0

    assert [v["chiave"] for v in d["da_migliorare"]["voci"]] == ["disco_autonomia"]
    assert d["adesso"]["verdetto"]["chiede"]
    assert d["adesso"]["verdetto"]["tono"] == "attenzione"


def test_la_storia_del_disco_si_spezza_e_unisce_quella_del_giro(finto):
    (finto["radice"] / "system" / "secondbrain-disco.jsonl").write_text(
        json.dumps({"t": ADESSO - 5 * 86400, "libero": 5500 * 10**9})
        + "\n"
        + json.dumps({"t": ADESSO - 2 * 86400, "libero": 5200 * 10**9})
        + "\n"
    )
    d = M.stato_mac(ADESSO)["disco"]
    assert len(d["buchi"]) == 2 and d["frase_buchi"]
    (finto["regole"] / "disco.jsonl").write_text(
        json.dumps({"t": ADESSO - 3 * 86400, "libero": 5300 * 10**9, "totale": 8000 * 10**9}) + "\n"
    )
    d = M.stato_mac(ADESSO)["disco"]
    assert d["frase_buchi"] is None
    assert len(d["storia"]) == 4


def test_senza_disco_la_parte_manca_e_le_altre_restano(finto, monkeypatch):
    def rotto():
        raise OSError("niente volume")

    monkeypatch.setattr(M, "_uso_disco", rotto)
    d = M.stato_mac(ADESSO)
    assert d["disco"] is None
    assert "disco" not in d["adesso"]["numeri"]
    assert d["regole"] is not None





def test_le_regole_con_la_striscia_e_le_scelte(finto):
    r = M.stato_mac(ADESSO)["regole"]
    assert r["totale"] == 3 and r["a_posto"] == 2
    assert r["da_scegliere"][0]["chiave"] == "app-doppie"
    assert r["da_scegliere"][0]["dal_frase"]
    st = r["striscia"]
    assert st["ore"] == 168
    prima = st["regole"][0]
    assert prima["chiave"] == "app-doppie" and len(prima["celle"]) == 168
    assert max(prima["celle"]) == 3 and prima["giri_da_guardare"] == 12
    assert set(r["sempre_a_posto"]) == {"memoria-fseventsd", "memoria-processi"}
    assert len(r["sistemate"]) == 1


def test_senza_regole_e_con_regole_rotte(finto):
    (finto["regole"] / "stato.json").unlink()
    d = M.stato_mac(ADESSO)
    assert d["regole"] is None and d["successo"]["servizio_file"] is None
    assert "regole" not in d["adesso"]["numeri"]
    (finto["regole"] / "stato.json").write_text("{rotto")
    (finto["regole"] / "giri.jsonl").write_text("non json\n")
    d = M.stato_mac(ADESSO)
    assert d["ok"] is True and d["regole"] is None
    assert d["memoria_24h"] is not None


def test_il_riavvio_del_servizio_dei_file_non_registrato_e_da_solo(finto):
    ""
    d = M.stato_mac(ADESSO)
    segni = [g for g in d["memoria_24h"]["segni"] if g["tipo"] == "servizio_file"]
    assert [g["chi"] for g in segni] == ["non_registrato"]
    W = M._parole()

    assert segni[0]["parola"] == W["segno_servizio_non_registrato_gb"].format(gb="40")

    assert segni[0]["frase"].endswith(M._gb_scritto(0.5))
    assert M._gb_scritto(0.0) == W["peso_minimo"]
    assert [v["chi"] for v in d["successo"]["voci"] if v["tipo"] == "servizio_file"] == [
        "non_registrato"
    ]

    assert segni[0]["t"] == int(RIPARTITO)
    with (finto["regole"] / "registro.jsonl").open("a") as f:
        f.write(
            json.dumps(
                {
                    "ora": _iso(RIPARTITO),
                    "cosa": "servizio dei file riavviato",
                    "esito": "riparata",
                    "prima_gb": 41.0,
                    "dopo_gb": 0.1,
                }
            )
            + "\n"
        )
    d = M.stato_mac(ADESSO)
    segni = [g for g in d["memoria_24h"]["segni"] if g["tipo"] == "servizio_file"]
    assert [g["chi"] for g in segni] == ["da_solo"]
    assert d["successo"]["servizio_file"]["riavvii"][0]["prima_gb"] == 41.0


def test_un_servizio_ripartito_col_mac_non_e_un_riavvio_tuo(finto, monkeypatch):
    monkeypatch.setattr(M, "_avvio_del_mac", lambda: RIPARTITO - 30)
    d = M.stato_mac(ADESSO)
    assert [g for g in d["memoria_24h"]["segni"] if g["tipo"] == "servizio_file"] == []


def _giro_fresco(finto, primi: list[dict], prima: float = 300) -> None:
    ""
    righe = (finto["regole"] / "giri.jsonl").read_text().splitlines()
    ultima = json.loads(righe[-1])
    ultima["ora"] = _iso(ADESSO - prima)
    ultima["regole"]["memoria-processi"]["primi"] = primi
    righe.append(json.dumps(ultima))
    (finto["regole"] / "giri.jsonl").write_text("\n".join(righe) + "\n")


def test_chi_pesa_usa_solo_il_peso_vero(finto):
    ""

    c = M.stato_mac(ADESSO)["chi_pesa"]
    chiavi = [v["chiave"] for v in c["voci"]]
    assert chiavi == ["sessioni", "servizio_file"]

    assert all("python" not in v["nome"] and v["gb"] != 40.0 for v in c["voci"])
    assert c["ram_gb"] == 128 and c["vecchia"] is False


def test_chi_pesa_prende_i_lavori_del_giro_quando_ci_sono(finto):
    ""

    _giro_fresco(
        finto,
        [
            {"nome": "Claude", "tipo": "sessioni", "gb": 30.0, "n": 72},
            {"nome": "Virtualization", "tipo": "app", "gb": 12.0, "n": 1},
            {"nome": "xs-pipeline-run.py", "tipo": "script", "gb": 6.0, "n": 1},
            {"nome": "xs-l2-merge.py", "tipo": "script", "gb": 5.0, "n": 1},
            {"nome": None, "tipo": "script", "gb": 4.5, "n": 1},
            {"nome": "node", "tipo": "programma", "gb": 4.0, "n": 3},
            {"nome": "syspolicyd", "tipo": "macos", "gb": 3.0, "n": 1},
        ],
    )
    W = M._parole()
    c = M.stato_mac(ADESSO)["chi_pesa"]
    per_nome = {v["nome"]: v for v in c["voci"]}
    sessioni = [v for v in c["voci"] if v["chiave"] == "sessioni"]
    assert len(sessioni) == 1 and sessioni[0]["gb"] == 30.0 and sessioni[0]["n"] == 72
    assert per_nome["Virtualization"]["nostro"] is False
    assert per_nome[W["lavoro_nostro_script"]]["nostro"] is True
    import sb_parole as P

    assert P.nome_stadio("l2_merge", "l2_merge") in per_nome
    assert per_nome[W["lavoro_script_generico"]]["nostro"] is False
    assert per_nome[W["lavoro_programma_generico"]]["n"] == 3
    assert W["lavoro_macos"] in per_nome
    nomi = " ".join(per_nome)
    for vietato in (".py", "node", "syspolicyd", "xs-"):
        assert vietato not in nomi, vietato


def test_i_lavori_del_giro_vecchi_non_si_mostrano(finto):
    ""
    _giro_fresco(
        finto,
        [
            {"nome": "Claude", "tipo": "sessioni", "gb": 30.0, "n": 72},
            {"nome": "Virtualization", "tipo": "app", "gb": 12.0, "n": 1},
        ],
        prima=M.PESO_VECCHIO_S + 60,
    )
    c = M.stato_mac(ADESSO)["chi_pesa"]
    assert [v["chiave"] for v in c["voci"]] == ["sessioni", "servizio_file"]
    assert c["voci"][0]["gb"] == 48.0 and c["voci"][0]["n"] == 70


def test_un_app_senza_nome_e_il_servizio_dei_file_dal_giro(finto):
    ""

    stato = json.loads((finto["regole"] / "stato.json").read_text())
    stato["regole"] = [r for r in stato["regole"] if r["chiave"] != "memoria-fseventsd"]
    (finto["regole"] / "stato.json").write_text(json.dumps(stato))
    _giro_fresco(
        finto,
        [
            {"nome": None, "tipo": "app", "gb": 9.0, "n": 1},
            {"nome": "fseventsd", "tipo": "macos", "gb": 5.0, "n": 1},
        ],
    )
    W = M._parole()
    nomi = [v["nome"] for v in M.stato_mac(ADESSO)["chi_pesa"]["voci"]]
    assert W["lavoro_app_generico"] in nomi and W["servizio_nome"] in nomi
    assert "fseventsd" not in nomi


def _voce_giorno(giorno: str, **altro) -> dict:
    s = M._scala()
    voce = {
        "giorno": giorno,
        "campioni": 2800,
        "minuti": 1440.0,
        "max": 77.5,
        "media": 30.0,
        "sopra": {"ok": 120.0, "ammissione": 12.0},
        "sopra_fermo": {"ok": 30.0, "ammissione": 0.0},
        "soglie": {"ok": s["sforzo"], "ammissione": s["attesa"]},
    }
    voce.update(altro)
    return voce


def test_il_riassunto_del_giro_completa_il_primo_giorno(finto):
    ""

    s = M._scala()
    primo = datetime.fromtimestamp(ADESSO - 7 * 86400 + 3600).strftime("%Y-%m-%d")
    (finto["regole"] / "memoria-giorni.json").write_text(
        json.dumps({"versione": 2, "giorni": [_voce_giorno(primo)]})
    )
    d = M.stato_mac(ADESSO)
    g = next(x for x in d["memoria_7g"]["giorni"] if x["giorno"] == primo)
    assert g["campioni"] == 2800 and g["max"] == 78
    assert g["minuti_sopra"][str(s["attesa"])] == 12
    assert g["minuti_fermo"] == {
        str(k): v
        for k, v in zip(
            sorted({s["sforzo"], s["attesa"], s["avviso"], s["cedi"], s["critica"]}),
            [30, 0, 0, 0, 0],
            strict=True,
        )
    }
    assert d["guasti"] == []

    (finto["regole"] / "memoria-giorni.json").write_text("{rotto")
    d = M.stato_mac(ADESSO)
    assert d["memoria_7g"]["giorni"]
    assert [x["parte"] for x in d["guasti"]] == ["memoria_giorni"]

    assert d["adesso"]["verdetto"]["non_si_sa"] == []


@pytest.mark.parametrize(
    "rotto",
    [
        {"campioni": 99999},
        {"max": 0.95 * 1000},
        {"sopra": {"ok": 5000.0, "ammissione": 0.0}},
        {"sopra_fermo": {"ok": 500.0, "ammissione": 0.0}},
        {"minuti": 9000.0},
    ],
)
def test_un_giorno_del_riassunto_che_non_si_puo_credere_non_vince(finto, rotto):
    ""

    primo = datetime.fromtimestamp(ADESSO - 7 * 86400 + 3600).strftime("%Y-%m-%d")
    (finto["regole"] / "memoria-giorni.json").write_text(
        json.dumps({"versione": 2, "giorni": [_voce_giorno(primo, **rotto)]})
    )
    d = M.stato_mac(ADESSO)
    g = next(x for x in d["memoria_7g"]["giorni"] if x["giorno"] == primo)
    assert g["campioni"] < 2800 and g["max"] == 20
    assert [x["parte"] for x in d["guasti"]] == ["memoria_giorni"]
    (finto["regole"] / "memoria-giorni.json").write_text(
        json.dumps({"versione": 1, "giorni": [_voce_giorno(primo)]})
    )
    d = M.stato_mac(ADESSO)
    assert next(x for x in d["memoria_7g"]["giorni"] if x["giorno"] == primo)["max"] == 20
    assert [x["parte"] for x in d["guasti"]] == ["memoria_giorni"]


def test_il_riassunto_del_giro_in_versione_3_si_legge_come_la_2(finto):
    ""


    s = M._scala()
    primo = datetime.fromtimestamp(ADESSO - 7 * 86400 + 3600).strftime("%Y-%m-%d")
    in_piu = {
        "fermi_mac": [
            {
                "t": 1,
                "inizio": "2026-12-01 10:00:00",
                "minuti": 2.5,
                "sveglio": True,
                "memoria_prima": 68.1,
                "carico_prima": 85.1,
                "giro_fermo": None,
            }
        ],
        "carico_max": 185.9,
        "riavvii": [],
        "rapporti_blocco": {"jetsam": 1},
        "sessioni_attesa": None,
    }
    (finto["regole"] / "memoria-giorni.json").write_text(
        json.dumps(
            {
                "versione": 3,
                "processori": 18,
                "mac": {"osservato_dal": 1, "avvio": 1, "sonni": [], "riavvii": [], "rapporti": {}},
                "giorni": [_voce_giorno(primo, **in_piu)],
            }
        )
    )
    d = M.stato_mac(ADESSO)
    g = next(x for x in d["memoria_7g"]["giorni"] if x["giorno"] == primo)
    assert g["campioni"] == 2800 and g["max"] == 78
    assert g["minuti_sopra"][str(s["attesa"])] == 12
    assert d["guasti"] == []
    (finto["regole"] / "memoria-giorni.json").write_text(
        json.dumps({"versione": 4, "giorni": [_voce_giorno(primo)]})
    )
    d = M.stato_mac(ADESSO)
    assert next(x for x in d["memoria_7g"]["giorni"] if x["giorno"] == primo)["max"] == 20
    assert [x["parte"] for x in d["guasti"]] == ["memoria_giorni"]


def test_senza_sessioni_ne_regole_chi_pesa_manca(finto):
    (finto["regole"] / "stato.json").unlink()
    (finto["regole"] / "giri.jsonl").unlink()
    Path(os.environ["SB_DOMANDA_SESSIONI"]).unlink()
    assert M.stato_mac(ADESSO)["chi_pesa"] is None





def _fotografia(cartella: Path) -> dict:
    return {
        str(p.relative_to(cartella)): (p.stat().st_mtime_ns, p.read_bytes())
        for p in sorted(cartella.rglob("*"))
        if p.is_file()
    }


def test_il_verbo_non_scrive_niente(finto):
    _metriche(
        finto["radice"],
        [{"ts": _utc(ADESSO - 3600), "source": "L2 Merge", "status": "yield_memoria"}],
    )
    prima = _fotografia(finto["tmp"])
    M.stato_mac(ADESSO)
    M.stato_mac()
    assert _fotografia(finto["tmp"]) == prima


def test_una_parte_che_cade_lascia_le_altre(finto, monkeypatch):
    def rotta(ctx):
        raise ValueError("rotta")

    monkeypatch.setattr(M, "_parte_disco", rotta)
    d = M.stato_mac(ADESSO)
    assert d["ok"] is True and d["disco"] is None
    assert {"parte": "disco", "errore": "ValueError"} in d["guasti"]
    assert d["regole"] is not None and d["memoria_24h"] is not None


def test_senza_la_scala_non_solleva(finto, monkeypatch):
    def rotta():
        raise RuntimeError("scala")

    monkeypatch.setattr(M, "_scala", rotta)
    d = M.stato_mac(ADESSO)
    assert d["ok"] is False and d["contratto"] == M.CONTRATTO





def _ambiente(finto, lingua: str) -> dict:
    return {
        **os.environ,
        "SB_LINGUA": lingua,
        "SB_AVVISI_SECCO": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }


@pytest.mark.parametrize("lingua", ["en", "it"])
def test_il_motore_veloce_risponde_senza_il_motore_intero(finto, lingua):

    codice = (
        "import runpy, sys, json, io, contextlib; sys.argv = ['sb-motore.py', 'stato-mac']; "
        "raw = io.BytesIO(); buf = io.TextIOWrapper(raw, encoding='utf-8'); codice = None\n"
        "with contextlib.redirect_stdout(buf):\n"
        "    try:\n"
        f"        runpy.run_path({str(SB / 'sb-motore.py')!r}, run_name='__main__')\n"
        "    except SystemExit as e:\n"
        "        codice = e.code\n"
        "buf.flush()\n"
        "def no(x): raise ValueError(x)\n"
        "d = json.loads(raw.getvalue().decode('utf-8'), parse_constant=no)\n"
        "print(json.dumps({'ok': d['ok'], 'lingua': d['lingua'], 'motore': 'sb_app' in sys.modules, "
        "'codice': codice, 'sottotitolo': d['parole']['sottotitolo']}))"
    )
    r = subprocess.run(
        [sys.executable, "-c", codice],
        cwd=ROOT,
        env=_ambiente(finto, lingua),
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out["ok"] is True and out["lingua"] == lingua
    assert out["motore"] is False
    assert out["codice"] in (0, None)
    assert out["sottotitolo"] == (
        "How the Mac is doing, now and over the last days."
        if lingua == "en"
        else "Come sta il Mac, adesso e negli ultimi giorni."
    )


def _parole(lingua: str) -> dict:
    codice = (
        "import json, sys; sys.path[:0] = ['.', '..']; import sb_parole as P; "
        "print(json.dumps(dict(P.STATO_MAC), ensure_ascii=False))"
    )
    r = subprocess.run(
        [sys.executable, "-c", codice],
        cwd=SB,
        env={**os.environ, "SB_LINGUA": lingua, "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_le_parole_hanno_le_stesse_chiavi_e_gli_stessi_segnaposto():
    en, it = _parole("en"), _parole("it")
    assert set(en) == set(it)
    for k in en:
        assert set(re.findall(r"\{(\w+)\}", en[k])) == set(re.findall(r"\{(\w+)\}", it[k])), k
        for testo in (en[k], it[k]):
            assert "—" not in testo, k
            assert not re.search(r"(?<!\d):(?!\d)", testo), k

    for vietata in (
        "pressure",
        "guardian",
        "compressor",
        "budget",
        "quota",
        " step",
        "wall",
        "fake",
    ):
        assert not any(vietata in v.lower() for v in en.values()), vietata


def test_ogni_parola_usata_dal_verbo_esiste():
    testo = (SB / "sb_stato_mac.py").read_text(encoding="utf-8")
    usate = set(re.findall(r'W\["(\w+)"\]', testo))

    usate |= (
        set(M.RIPARAZIONI.values())
        | {v for v in M.NON_LETTO_FRASE.values() if v}
        | {
            "fermo_ceduto",
            "fermo_fermato",
            "fermo_oltre",
            "fermo_non_partito",
            "regole_sempre_1_dal",
            "regole_sempre_n_dal",
        }

        | set(M.SEGNO_PER_TIPO.values())
        | {
            "disco_ritmo_1",
            "chiede_disco_autonomia_1",
            "chiede_disco_ore_1",
            "migliorare_disco_1",
            "segno_servizio_non_registrato_gb",
            "servizio_riavviato_non_registrato_gb",
            "migliorare_non_partito_generico",
            "resto_frase",
            "resto_frase_senza_sessioni",
        }
    )
    assert usate <= set(_parole("it")), usate - set(_parole("it"))

    for testo in _parole("en").values():
        assert "this week" not in testo.lower(), testo
    for testo in _parole("it").values():
        assert "questa settimana" not in testo.lower() and "della settimana" not in testo, testo





def _stretto(b: bytes):
    ""

    def no(x):
        raise ValueError(f"costante non JSON {x}")

    return json.loads(b.decode("utf-8"), parse_constant=no)


def test_la_risposta_e_json_stretto_con_nan_infiniti_e_surrogati(finto, capsysbinary, monkeypatch):
    ""

    stato = json.loads((finto["regole"] / "stato.json").read_text())
    stato["regole"][0]["nome_en"] = "One copy \ud800 of each app"
    stato["regole"][0]["nome"] = "Una copia \ud800 sola"
    stato["regole"][1]["misura"]["gb"] = float("nan")
    (finto["regole"] / "stato.json").write_text(json.dumps(stato))
    with finto["tele"].open("a") as f:
        f.write(f"{_ts(ADESSO - 5)},20,200000,{LIMITE},0.1,10.0,nan,1,1,x,1,y,1\n")
    vero = M.stato_mac
    monkeypatch.setattr(M, "stato_mac", lambda adesso=None: vero(ADESSO))
    assert M.rispondi() == 0
    d = _stretto(capsysbinary.readouterr().out)
    assert d["ok"] is True
    assert d["memoria_7g"]["swap"]["adesso_gb"] is not None
    nomi = [r["nome"] for r in d["regole"]["striscia"]["regole"]]
    assert all("\ud800" not in n for n in nomi)

    x = _stretto(
        M.risposta_json({"a": float("nan"), "b": float("-inf"), "c": "x\udcffy", "d": 2**70})
    )
    assert x == {"a": None, "b": None, "c": "xy", "d": None}


def test_senza_risposta_buona_esce_1_ma_risponde(monkeypatch, capsysbinary):
    ""

    def cade(adesso=None):
        raise RuntimeError("tutto")

    monkeypatch.setattr(M, "stato_mac", cade)
    assert M.rispondi() == 1
    d = _stretto(capsysbinary.readouterr().out)
    assert d["ok"] is False and d["contratto"] == M.CONTRATTO

    assert d["frase"] == M._parole()["stato_non_si_legge"]
    assert "engine" not in d["frase"].lower() and "motore" not in d["frase"].lower()
    monkeypatch.setattr(M, "stato_mac", lambda adesso=None: {"ok": False, "guasti": []})
    assert M.rispondi() == 1


def _alle(h: int, m: int, s: int = 0) -> float:
    return time.mktime((2026, 12, 7, h, m, s, 0, 0, -1))


def _giornata_del_7_dicembre(pct_fermo: float = 64) -> list[tuple]:
    ""

    campioni = _regolare(_alle(15, 30) - 26 * 3600, _alle(14, 47, 30), pct=30, gb=20.0)
    campioni += _regolare(_alle(14, 48), _alle(15, 18, 30), pct=62, gb=60.0)
    fermo = int(pct_fermo * LIMITE / 100)
    t, gb = _alle(15, 19), 18.0
    while t <= _alle(15, 30):
        campioni.append((t, pct_fermo, gb, 20000.0, fermo))
        t += 30
        gb -= 0.15
    return campioni


def test_il_numero_fermo_alle_15_30_non_dice_sotto_sforzo(finto, monkeypatch):
    ""

    adesso = _alle(15, 30)

    _disco_fermo(finto)
    _telemetria(finto["tele"], _giornata_del_7_dicembre())
    monkeypatch.setattr(M, "_pressione", lambda: (64, 14.5))
    W = M._parole()
    d = M.stato_mac(adesso)
    a = d["adesso"]
    assert a["livello"] == "sforzo" and a["verdetto"]["tono"] == "neutro"
    assert a["fermo"]["ora"] == "15:19" and a["fermo"]["dal"] == int(_alle(15, 19))
    assert W["verdetto_sforzo"] not in a["verdetto"]["frase"]
    assert a["verdetto"]["frase"] == (
        W["fermo_adesso"].format(n=64, ora="15:19")
        + " "
        + W["verdetto_fermo_giu"].format(gb=M._gb(14.5))
    )
    assert a["verdetto"]["nota"] is None
    m = d["memoria_24h"]
    assert m["fermo"] == [{"da": int(_alle(15, 19)), "a": int(_alle(15, 30))}]
    assert m["frase_fermo"] == W["legenda_fermo"]
    assert d["memoria_7g"]["fermo"] == m["fermo"]
    oggi = next(g for g in d["memoria_7g"]["giorni"] if g["giorno"] == "2026-12-07")
    s = str(M._scala()["sforzo"])

    assert 5 <= oggi["minuti_fermo"][s] <= 7
    assert oggi["minuti_fermo"][s] <= oggi["minuti_sopra"][s]


def test_il_numero_fermo_sopra_75_resta_attesa_con_la_nota(finto, monkeypatch):
    ""

    adesso = _alle(15, 30)
    _telemetria(finto["tele"], _giornata_del_7_dicembre(pct_fermo=78))
    monkeypatch.setattr(M, "_pressione", lambda: (78, 14.5))
    W = M._parole()
    a = M.stato_mac(adesso)["adesso"]
    assert a["livello"] == "attesa"
    assert a["verdetto"]["frase"] == W["verdetto_attesa"].format(n=78)
    assert a["verdetto"]["nota"] == W["fermo_adesso"].format(n=78, ora="15:19")


def test_il_numero_che_si_muove_e_sotto_sforzo(finto, monkeypatch):
    adesso = _alle(15, 30)
    _telemetria(finto["tele"], _regolare(adesso - 3600, adesso, pct=64))
    monkeypatch.setattr(M, "_pressione", lambda: (64, 50.0))
    W = M._parole()
    d = M.stato_mac(adesso)
    assert d["adesso"]["fermo"] is None
    assert d["adesso"]["verdetto"]["frase"] == W["verdetto_sforzo"]
    assert d["memoria_24h"]["fermo"] == []


def test_senza_il_contatore_il_numero_fermo_non_si_sa(finto):
    ""

    righe = ["ts,seg_pct,free_gb,compressed_gb,swap_used_mb"]
    for t, pct, gb, swap in _regolare(ADESSO - 2 * 86400, ADESSO - 30, pct=65):
        righe.append(f"{_ts(t)},{pct},0.1,{gb},{swap}")
    finto["tele"].write_text("\n".join(righe) + "\n")
    d = M.stato_mac(ADESSO)
    assert d["memoria_24h"]["fermo"] is None and d["memoria_24h"]["frase_fermo"] is None
    assert all(g["minuti_fermo"] is None for g in d["memoria_7g"]["giorni"])
    assert d["memoria_24h"]["massimo"]["pct"] == 65


def test_il_numero_viene_dal_rapporto_non_dalla_colonna_troncata(finto):
    ""
    campioni = _regolare(ADESSO - 3600, ADESSO - 60, pct=20)
    campioni.append((ADESSO - 30, 66.6, 10.0, 20000.0, int(0.666 * LIMITE)))
    _telemetria(finto["tele"], sorted(campioni))
    assert M.stato_mac(ADESSO)["memoria_24h"]["massimo"]["pct"] == 67


def test_da_te_non_si_deduce_attraverso_un_buco_dei_giri(finto):
    ""
    giri = []
    for i in range(6):
        giri.append((ADESSO - 5 * 86400 + i * 600, 100))
    for i in range(6):
        giri.append((ADESSO - 2 * 86400 + i * 600, 200))
    (finto["regole"] / "giri.jsonl").write_text(
        "".join(
            json.dumps(
                {
                    "ora": _iso(t),
                    "regole": {"memoria-fseventsd": {"esito": "a posto", "pid": pid, "gb": 1.0}},
                }
            )
            + "\n"
            for t, pid in giri
        )
    )
    d = M.stato_mac(ADESSO)
    assert [g for g in d["memoria_24h"]["segni"] if g["tipo"] == "servizio_file"] == []
    assert [v for v in d["successo"]["voci"] if v["tipo"] == "servizio_file"] == []


def test_niente_dal_futuro(finto):
    ""

    domani = ADESSO + 86400
    with finto["tele"].open("a") as f:
        f.write(f"{_ts(domani)},95,{int(0.95 * LIMITE)},{LIMITE},0.1,90.0,20000,1,1,x,1,y,1\n")
    _metriche(
        finto["radice"],
        [
            {
                "ts": _utc(domani),
                "source": "L3 Index",
                "script": "xs-l3-index",
                "status": "killed_pressione",
                "seg_ratio_inizio": 0.95,
            }
        ],
    )
    finto["coda"].write_text(
        json.dumps(
            [
                {
                    "timestamp": datetime.fromtimestamp(domani, UTC).isoformat(),
                    "source": "L2 Merge",
                    "script_name": "xs-l2-merge",
                    "error_type": "memory_kill",
                    "error_message": "x",
                }
            ]
        )
    )
    with (finto["regole"] / "registro.jsonl").open("a") as f:
        f.write(json.dumps({"ora": _iso(domani), "cosa": "tolta da Spotlight"}) + "\n")
    with (finto["regole"] / "giri.jsonl").open("a") as f:
        f.write(
            json.dumps(
                {
                    "ora": _iso(domani),
                    "regole": {"memoria-fseventsd": {"esito": "a posto", "pid": 999, "gb": 1.0}},
                }
            )
            + "\n"
        )
    with (finto["radice"] / "system" / "secondbrain-disco.jsonl").open("a") as f:
        f.write(json.dumps({"t": domani, "libero": 1}) + "\n")
    with Path(os.environ["SB_DOMANDA_SESSIONI"]).open("a") as f:
        f.write(json.dumps({"t": domani, "b": 99 * 1024**3, "n": 99}) + "\n")
    lavori = finto["radice"] / "jobs"
    lavori.mkdir()
    (lavori / f"events-{datetime.fromtimestamp(domani).strftime('%Y%m')}.jsonl").write_text(
        json.dumps(
            {
                "job": "x",
                "phase": "end",
                "at": _iso(domani),
                "outcome": "skipped",
                "detail": "memory",
            }
        )
        + "\n"
    )
    d = M.stato_mac(ADESSO)
    assert d["guasti"] == []
    assert d["memoria_24h"]["massimo"]["pct"] == 20
    assert max(g["giorno"] for g in d["memoria_7g"]["giorni"]) == "2026-12-07"
    assert d["fermi"]["n_settimana"] == 0 and d["fermi"]["piu_vecchi"] == []
    assert all(g["t"] <= ADESSO for g in d["memoria_24h"]["segni"])
    assert len(d["regole"]["sistemate"]) == 1
    assert d["disco"]["storia"][-1]["t"] == int(ADESSO)
    assert d["chi_pesa"]["voci"][0]["n"] == 70


def test_le_misure_si_scelgono_dalla_data_di_modifica_e_le_doppie_contano_una_volta(finto):
    ""

    riga_r = {
        "ts": _utc(ADESSO - 3 * 3600),
        "source": "L3 Index",
        "script": "xs-l3-index",
        "status": "killed_pressione",
        "seg_ratio_inizio": 0.93,
    }
    riga_s = {
        **riga_r,
        "ts": _utc(ADESSO - 2 * 86400),
        "source": "L2 Merge",
        "script": "xs-l2-merge",
    }
    _metriche(finto["radice"], [riga_r])
    vecchio = finto["radice"] / "system" / "pipeline-metrics-2026-11-16.jsonl"
    vecchio.write_text(
        "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in (riga_s, riga_r))
    )
    os.utime(vecchio, (ADESSO - 86400, ADESSO - 86400))

    fermo = finto["radice"] / "system" / "pipeline-metrics-2026-11-01.jsonl"
    fermo.write_text(json.dumps({**riga_r, "ts": _utc(ADESSO - 3600), "source": "X"}) + "\n")
    os.utime(fermo, (ADESSO - 30 * 86400, ADESSO - 30 * 86400))
    f = M.stato_mac(ADESSO)["fermi"]
    assert f["n_settimana"] == 2
    assert len({v["frase"] for v in f["voci"]}) == 2


def test_l_ora_delle_misure_e_utc(finto):
    ""

    _metriche(
        finto["radice"],
        [
            {
                "ts": _utc(ADESSO - 7 * 86400 + 3 * 3600),
                "source": "L3 Index",
                "script": "xs-l3-index",
                "status": "killed_pressione",
                "seg_ratio_inizio": 0.93,
            }
        ],
    )
    assert M.stato_mac(ADESSO)["fermi"]["n_settimana"] == 1


def _disco_fermo(finto) -> None:
    (finto["radice"] / "system" / "secondbrain-disco.jsonl").write_text(
        json.dumps({"t": ADESSO - 3 * 86400, "libero": 5000 * 10**9}) + "\n"
    )


def _eventi(finto, righe: list[dict]) -> Path:
    lavori = finto["radice"] / "jobs"
    lavori.mkdir(exist_ok=True)
    mese = datetime.fromtimestamp(ADESSO - 2 * 86400).strftime("%Y%m")
    f = lavori / f"events-{mese}.jsonl"
    f.write_text("".join(json.dumps(r) + "\n" for r in righe))
    return f


def test_i_lavori_a_orario_non_partiti_per_la_memoria_entrano_nei_fermi(finto):
    ""


    _disco_fermo(finto)
    s = M._scala()
    t = ADESSO - 2 * 86400
    riga = {
        "job": "com.sbk.backup",
        "phase": "end",
        "at": _iso(t),
        "outcome": "skipped",
        "detail": "memory above 70%: run held back, parola-che-non-deve-uscire",
    }
    _eventi(
        finto,
        [
            riga,
            riga,
            {**riga, "job": "y", "at": _iso(t + 60), "detail": "already done today"},
            {**riga, "job": "z", "at": _iso(t + 90), "outcome": "ok"},
        ],
    )
    W = M._parole()
    d = M.stato_mac(ADESSO)
    f = d["fermi"]
    assert f["n_settimana"] == 1
    v = f["voci"][0]
    assert v["tipo"] == "non_partito"
    assert v["cosa"] == M._nomi_lavori()["com.sbk.backup"] != ""

    assert v["memoria_pct"] == 20 and v["serviva"] is (None if s["attesa"] != 70 else False)
    assert (v["soglia_allora"], v["soglia_oggi"]) == (70, s["attesa"])
    if s["attesa"] != 70:
        assert W["fermo_soglia_cambiata"].format(allora=70, oggi=s["attesa"]) in v["frase"]
        assert d["da_migliorare"]["voci"] == []
    assert d["adesso"]["numeri"]["fermi"]["valore"] == "1"
    assert "parola-che-non-deve-uscire" not in json.dumps(d)
    assert d["guasti"] == []


def test_un_lavoro_non_partito_con_la_soglia_di_oggi_va_da_migliorare(finto):
    ""

    _disco_fermo(finto)
    s = M._scala()
    riga = {
        "job": "com.esempio.lavoro",
        "phase": "end",
        "at": _iso(ADESSO - 2 * 86400),
        "outcome": "skipped",
        "detail": f"memory above {s['attesa']}%",
    }
    _eventi(finto, [riga])
    W = M._parole()
    d = M.stato_mac(ADESSO)
    assert d["fermi"]["voci"][0]["cosa"] == W["lavoro_a_orario"]
    assert [v["chiave"] for v in d["da_migliorare"]["voci"]] == ["fermo_senza_bisogno"]
    _eventi(finto, [{**riga, "detail": "memory too high"}])
    d = M.stato_mac(ADESSO)
    assert d["fermi"]["voci"][0]["soglia_allora"] is None
    assert d["da_migliorare"]["voci"] == []


def test_oltre_il_suo_posto_non_va_da_migliorare(finto):
    ""

    _disco_fermo(finto)
    _metriche(
        finto["radice"],
        [
            {
                "ts": _utc(ADESSO - 3 * 3600),
                "source": "L2 Merge",
                "script": "xs-l2-merge",
                "stadio_id": "l2_merge",
                "status": "killed_budget",
                "seg_ratio_inizio": 0.3,
            }
        ],
    )
    W = M._parole()
    d = M.stato_mac(ADESSO)
    assert d["fermi"]["voci"][0]["serviva"] is None
    assert d["da_migliorare"]["voci"] == []
    import sb_parole as P

    nome = P.nome_stadio("l2_merge", "l2_merge")

    cosa = W["passo_in_frase"].format(nome=nome)
    assert _maiuscola_t(W["fermo_oltre"].format(cosa=cosa)) in d["fermi"]["voci"][0]["frase"]
    assert d["fermi"]["voci"][0]["cosa"] == nome


def _maiuscola_t(s: str) -> str:
    return s[:1].upper() + s[1:]


@pytest.mark.parametrize(
    ("dove", "parte"),
    [
        ("coda", "coda_falliti"),
        ("misure", "misure"),
        ("eventi", "eventi_lavori"),
    ],
)
def test_i_fermi_non_letti_non_dicono_zero(finto, dove, parte):
    ""

    _disco_fermo(finto)
    if dove == "coda":
        finto["coda"].write_text("{rotto")
    elif dove == "misure":
        (finto["radice"] / "system" / "pipeline-metrics.jsonl").mkdir()
    else:
        lavori = finto["radice"] / "jobs"
        lavori.mkdir()
        (lavori / f"events-{datetime.fromtimestamp(ADESSO).strftime('%Y%m')}.jsonl").mkdir()
    W = M._parole()
    d = M.stato_mac(ADESSO)
    assert d["ok"] is True
    assert parte in [g["parte"] for g in d["guasti"]]
    f = d["fermi"]
    assert f["letti"] is False and f["n_settimana"] is None
    assert f["frase"] == W["fermi_non_letti"] and f["frase_vuota"] is None
    assert "fermi" not in d["adesso"]["numeri"]
    assert W["non_letto_fermi"] in d["adesso"]["verdetto"]["non_si_sa"]
    assert d["da_migliorare"]["vuoto"] == W["migliorare_vuoto_senza_fermi"].format(
        ora=M._ora(ADESSO)
    )


def test_un_file_che_non_c_e_non_e_un_guasto(finto):
    ""
    for f in ("stato.json", "giri.jsonl", "registro.jsonl"):
        (finto["regole"] / f).unlink()
    finto["coda"].unlink()
    Path(os.environ["SB_DOMANDA_SESSIONI"]).unlink()
    (finto["radice"] / "system" / "secondbrain-disco.jsonl").unlink()
    d = M.stato_mac(ADESSO)
    assert d["guasti"] == [] and d["adesso"]["verdetto"]["non_si_sa"] == []
    assert d["fermi"]["letti"] is True and d["fermi"]["n_settimana"] == 0


def test_le_regole_che_non_si_leggono(finto):
    ""

    W = M._parole()
    (finto["regole"] / "giri.jsonl").unlink()
    (finto["regole"] / "giri.jsonl").mkdir()
    (finto["regole"] / "registro.jsonl").unlink()
    (finto["regole"] / "registro.jsonl").mkdir()
    Path(os.environ["SB_DOMANDA_SESSIONI"]).unlink()
    Path(os.environ["SB_DOMANDA_SESSIONI"]).mkdir()
    (finto["radice"] / "system" / "secondbrain-disco.jsonl").unlink()
    (finto["radice"] / "system" / "secondbrain-disco.jsonl").mkdir()
    d = M.stato_mac(ADESSO)
    parti = {g["parte"] for g in d["guasti"]}
    assert parti == {"regole_giri", "regole_registro", "sessioni", "storia_disco"}
    r = d["regole"]
    assert r["striscia"] is None and r["sempre_a_posto"] == [] and r["frase_sempre"] is None
    assert r["sistemate_vuoto"] == W["non_letto"]
    assert d["successo"]["servizio_file"]["vuoto"] == W["non_letto"]
    assert all(v["chiave"] != "sessioni" for v in d["chi_pesa"]["voci"])
    assert d["disco"]["storia_letta"] is False and d["disco"]["ritmo_gb_giorno"] is None
    assert d["adesso"]["numeri"]["disco"]["nota"] == W["numero_disco_nota_non_letta"]
    nss = d["adesso"]["verdetto"]["non_si_sa"]
    for k in ("non_letto_giri", "non_letto_registro", "non_letto_sessioni", "non_letto_disco"):
        assert W[k] in nss, k
    (finto["regole"] / "stato.json").write_text("{rotto")
    d = M.stato_mac(ADESSO)
    assert d["regole"] is None
    assert W["non_letto_regole"] in d["adesso"]["verdetto"]["non_si_sa"]


def test_una_riga_rotta_del_registro_non_toglie_le_parti(finto):
    ""
    with (finto["regole"] / "registro.jsonl").open("a") as f:
        f.write(json.dumps({"ora": _iso(ADESSO - 3600), "cosa": ["lista"]}) + "\n")
        f.write("non json\n")
    d = M.stato_mac(ADESSO)
    assert d["guasti"] == []
    assert d["successo"] is not None and d["regole"] is not None
    assert len(d["regole"]["sistemate"]) == 1


def test_una_riga_inf_della_telemetria_si_salta(finto):
    ""
    with finto["tele"].open("a") as f:
        f.write(f"{_ts(ADESSO - 5)},20,200000,{LIMITE},0.1,inf,20000,1,1,x,1,y,1\n")
        f.write(f"{_ts(ADESSO - 3)},nan,inf,{LIMITE},0.1,10,20000,1,1,x,1,y,1\n")
    d = M.stato_mac(ADESSO)
    assert d["guasti"] == []
    assert d["memoria_24h"] is not None and d["memoria_7g"] is not None
    assert d["memoria_24h"]["ultima_lettura"] < ADESSO - 5


def test_nessuna_urgente_solo_se_nessuna_regola_e_in_errore(finto):
    ""
    W = M._parole()
    assert M.stato_mac(ADESSO)["adesso"]["scelte_tue"] == {
        "n": 1,
        "urgente": False,
        "frase": W["scelte_tue_1"],
    }
    stato = json.loads((finto["regole"] / "stato.json").read_text())
    stato["regole"][0]["gravita"] = "errore"
    (finto["regole"] / "stato.json").write_text(json.dumps(stato))
    d = M.stato_mac(ADESSO)
    assert d["adesso"]["scelte_tue"]["frase"] == W["scelte_tue_1_semplice"]
    assert d["adesso"]["scelte_tue"]["urgente"] is True
    assert d["regole"]["da_scegliere"][0]["gravita"] == "errore"


def test_sempre_a_posto_dice_da_quando_parte_la_registrazione(finto):
    ""
    W = M._parole()
    primo = ADESSO - 6 * 3600
    r = M.stato_mac(ADESSO)["regole"]
    assert r["frase_sempre"] == W["regole_sempre_n_dal"].format(n=2, data=M._data(primo))
    giri = (finto["regole"] / "giri.jsonl").read_text()
    vecchio = json.dumps(
        {"ora": _iso(ADESSO - 8 * 86400), "regole": {"memoria-processi": {"esito": "a posto"}}}
    )
    (finto["regole"] / "giri.jsonl").write_text(vecchio + "\n" + giri)
    r = M.stato_mac(ADESSO)["regole"]
    assert r["frase_sempre"] == W["regole_sempre_n"].format(n=2)


def test_le_frasi_nuove_dicono_le_cose_in_chiaro():
    ""

    en = _parole("en")
    assert "fake" not in en["riparazione_ricerca"].lower()
    assert "more memory than it was given" in en["fermo_oltre"]
    assert en["piu_vecchi_titolo"] == "Older, on the previous Mac"
    it = _parole("it")
    assert "finte" not in it["riparazione_ricerca"]
    assert "passato il suo posto" not in it["fermo_oltre"]


def test_la_pressione_non_tocca_la_sola_lettura():
    ""
    import inspect

    R = M._risorse()
    for f in (R.pressure, R._sysctl, R._vm_stat):
        assert "SOLA_LETTURA" not in inspect.getsource(f), f.__name__
    assert "R.SOLA_LETTURA" not in inspect.getsource(M)


def test_la_storia_del_disco_coi_byte_non_interi(finto):
    ""
    (finto["radice"] / "system" / "secondbrain-disco.jsonl").write_text(
        json.dumps({"t": ADESSO - 3 * 86400, "libero": 5300 * 10**9 + 0.5}) + "\n"
    )
    d = M.stato_mac(ADESSO)["disco"]
    assert d["ritmo_gb_giorno"] == 100.0
    assert d["ritmo_ore_punti"] is None


def test_il_riassunto_del_giro_scritto_dopo_adesso_non_vale_per_oggi(finto):
    ""

    oggi = datetime.fromtimestamp(ADESSO).strftime("%Y-%m-%d")
    domani = datetime.fromtimestamp(ADESSO + 86400).strftime("%Y-%m-%d")
    (finto["regole"] / "memoria-giorni.json").write_text(
        json.dumps(
            {
                "versione": 2,
                "aggiornato": _iso(ADESSO + 3600),
                "giorni": [_voce_giorno(oggi), _voce_giorno(domani)],
            }
        )
    )
    d = M.stato_mac(ADESSO)
    g = next(x for x in d["memoria_7g"]["giorni"] if x["giorno"] == oggi)
    assert g["max"] == 20 and g["campioni"] < 2800
    assert domani not in [x["giorno"] for x in d["memoria_7g"]["giorni"]]
    assert d["guasti"] == []





def _disco_a_giorni(finto, giorni: float) -> None:
    ""
    al_giorno = 5000 / giorni
    (finto["radice"] / "system" / "secondbrain-disco.jsonl").write_text(
        json.dumps({"t": ADESSO - 3 * 86400, "libero": int((5000 + 3 * al_giorno) * 10**9)}) + "\n"
    )


def test_a1_niente_da_migliorare_dice_la_voce_piu_vicina(finto):
    ""


    _disco_a_giorni(finto, 34)
    W = M._parole()
    m = M.stato_mac(ADESSO)["da_migliorare"]
    assert m["voci"] == [] and m["vuoto"]
    v = m["vicino"]
    assert (v["chiave"], v["soglia"], v["unita"]) == ("disco_autonomia", 30, "giorni")
    assert round(v["misura"]) == 34
    assert v["frase"] == W["vicino_disco"].format(giorni="34", soglia="30")
    _disco_fermo(finto)
    assert M.stato_mac(ADESSO)["da_migliorare"]["vicino"] is None
    _disco_a_giorni(finto, 15)
    m = M.stato_mac(ADESSO)["da_migliorare"]
    assert [x["chiave"] for x in m["voci"]] == ["disco_autonomia"] and m["vicino"] is None


def test_a3_a4_chi_pesa_dice_il_resto_e_l_albero_delle_sessioni(finto):
    ""


    _giro_fresco(
        finto,
        [
            {"nome": "Claude", "tipo": "sessioni", "gb": 28.53, "n": 70},
            {"nome": "Docker", "tipo": "app", "gb": 8.6, "n": 1},
            {"nome": None, "tipo": "app", "gb": 6.9, "n": 2},
        ],
    )
    W = M._parole()
    c = M.stato_mac(ADESSO)["chi_pesa"]
    s = c["voci"][0]
    assert s["chiave"] == "sessioni" and s["gb"] == 28.5
    assert s["peso"] == W["peso_gb"].format(n=M._num(28.5, 1)) and s["peso"] in s["frase"]
    assert s["albero_gb"] == 48.0
    assert s["frase"] == W["sessioni_frase_albero"].format(
        n=70, peso=s["peso"], albero=M._peso(48.0)
    )
    for v in c["voci"]:
        assert v["peso"] == M._peso(v["gb"]), v

    assert c["usata_gb"] == 80.0 and c["resto_gb"] == 35.5
    assert c["resto_peso"] == W["peso_circa"].format(n=M._num(35.5, 0))
    assert c["frase_resto"] == W["resto_frase"].format(peso=c["resto_peso"])

    assert c["resto_primi_gb"] == 36.0
    assert c["frase_resto_primi"] == W["resto_frase"].format(
        peso=W["peso_circa"].format(n=M._num(36.0, 0))
    )

    stato = json.loads((finto["regole"] / "stato.json").read_text())
    stato["regole"][1]["misura"]["gb"] = 0.0
    (finto["regole"] / "stato.json").write_text(json.dumps(stato))
    c = M.stato_mac(ADESSO)["chi_pesa"]
    assert next(v for v in c["voci"] if v["chiave"] == "servizio_file")["peso"] == W["peso_minimo"]


def test_a3_le_sessioni_senza_anello_fresco_e_dall_anello(finto, monkeypatch):
    ""


    W = M._parole()
    _giro_fresco(finto, [{"nome": "Claude", "tipo": "sessioni", "gb": 30.0, "n": 72}])
    Path(os.environ["SB_DOMANDA_SESSIONI"]).write_text(
        json.dumps({"t": ADESSO - 25 * 60, "b": 48 * 1024**3, "n": 70}) + "\n"
    )
    s = M.stato_mac(ADESSO)["chi_pesa"]["voci"][0]
    assert "albero_gb" not in s
    assert s["frase"] == W["sessioni_frase"].format(
        n=72, peso=M._peso(30.0), media=M._peso(30 / 72)
    )
    assert "together" not in s["frase"] and "insieme" not in s["frase"]

    righe = (finto["regole"] / "giri.jsonl").read_text().splitlines()[:-1]
    (finto["regole"] / "giri.jsonl").write_text("\n".join(righe) + "\n")
    Path(os.environ["SB_DOMANDA_SESSIONI"]).write_text(
        json.dumps({"t": ADESSO - 60, "b": 48 * 1024**3, "n": 70}) + "\n"
    )
    c = M.stato_mac(ADESSO)["chi_pesa"]
    s = c["voci"][0]
    assert s["albero_gb"] == s["gb"] == 48.0
    assert s["frase"] == W["sessioni_frase_anello"].format(n=70, peso=M._peso(48.0))
    assert c["frase_resto"] == W["resto_frase_senza_sessioni"].format(peso=c["resto_peso"])
    assert c["resto_gb"] == 31.5
    monkeypatch.setattr(M, "_memoria_usata", lambda: None)
    c = M.stato_mac(ADESSO)["chi_pesa"]
    assert c["usata_gb"] is None and c["resto_gb"] is None and c["frase_resto"] is None


def test_a4_i_numeri_del_disco_e_della_compressa_scritti_una_volta(finto):
    ""

    W = M._parole()
    d = M.stato_mac(ADESSO)
    a = d["adesso"]
    assert a["compressa_testo"] == W["peso_gb"].format(n=M._gb(10.4))
    assert M._gb(10.4) in a["numeri"]["memoria"]["nota"]
    k = d["disco"]
    assert k["libero_testo"] == W["peso_gb"].format(n=M._num(5000.0))
    assert M._num(5000.0) in k["frase"]
    assert k["giorni_testo"] == W["giorni_circa_n"].format(n=M._num(k["giorni_autonomia"]))
    ore = round(sum(b["a"] - b["da"] for b in k["buchi"]) / 3600)
    assert ore > 1 and k["frase_buchi_ore"] == W["ore_senza_dato_n"].format(n=ore)

    assert k["frase_ritmo_ore"] == W["disco_ritmo_ore_1"].format(gb=M._num(k["ritmo_gb_ora"], 1))
    assert k["frase_soglie"] == W["disco_soglie_frase"].format(a="15", e="5", ga="30", ge="7")

    assert M._durata(60) == W["durata_ora_1"] and M._durata(1) == W["durata_min_1"]
    assert M._durata(61) == W["durata_ora_1_1min"] and M._durata(121) == W[
        "durata_ore_1min"
    ].format(h=2)
    assert M._durata(75) == W["durata_ora_1_min"].format(m=15)


def _fermo_lungo(da: float, a: float, pct: float, tot: int) -> list[tuple]:
    out, t = [], da
    while t <= a:
        out.append((t, pct, 10.0, 20000.0, tot))
        t += 30
    return out


def test_a5_il_numero_fermo_sotto_60_ha_la_fascia_e_il_verdetto_resta(finto):
    ""


    campioni = _regolare(ADESSO - 2 * 86400, ADESSO - 3 * 3600 - 30, pct=29)
    campioni += _fermo_lungo(ADESSO - 3 * 3600, ADESSO - 2 * 3600, 29.1, 291_000)
    campioni += _regolare(ADESSO - 2 * 3600 + 30, ADESSO - 2 * 3600 + 300, pct=29)
    campioni += _fermo_lungo(ADESSO - 2 * 3600 + 330, ADESSO - 3600, 29.2, 292_000)
    campioni += _regolare(ADESSO - 3600 + 30, ADESSO - 30, pct=29)
    _telemetria(finto["tele"], campioni)
    W = M._parole()
    d = M.stato_mac(ADESSO)
    assert d["adesso"]["fermo"] is None
    assert (
        d["adesso"]["verdetto"]["frase"] == W["verdetto_bene_corto"]
        or d["adesso"]["verdetto"]["frase"] == W["verdetto_bene"]
    )
    f24 = d["memoria_24h"]["fermo"]
    assert f24 == [
        {"da": int(ADESSO - 3 * 3600), "a": int(ADESSO - 2 * 3600)},
        {"da": int(ADESSO - 2 * 3600 + 330), "a": int(ADESSO - 3600)},
    ]

    assert d["memoria_7g"]["fermo"] == []
    assert d["memoria_24h"]["frase_fermo"] == W["legenda_fermo"]

    s = str(M._scala()["sforzo"])
    oggi = next(g for g in d["memoria_7g"]["giorni"] if g["giorno"] == "2026-12-07")
    assert oggi["minuti_fermo"][s] == 0


def test_un_numero_fermo_per_pochi_minuti_sotto_60_non_fa_una_fascia(finto):
    ""


    campioni = _regolare(ADESSO - 2 * 86400, ADESSO - 5 * 3600 - 30, pct=29)
    campioni += _fermo_lungo(ADESSO - 5 * 3600, ADESSO - 5 * 3600 + 600, 29.1, 291_000)
    campioni += _regolare(ADESSO - 5 * 3600 + 630, ADESSO - 5 * 3600 + 900, pct=29)
    campioni += _fermo_lungo(ADESSO - 5 * 3600 + 930, ADESSO - 5 * 3600 + 1530, 29.2, 292_000)
    campioni += _regolare(ADESSO - 5 * 3600 + 1560, ADESSO - 2 * 3600 - 30, pct=29)
    campioni += _fermo_lungo(ADESSO - 2 * 3600, ADESSO - 2 * 3600 + 600, 64.0, 640_000)
    campioni += _regolare(ADESSO - 2 * 3600 + 630, ADESSO - 30, pct=29)
    _telemetria(finto["tele"], campioni)
    d = M.stato_mac(ADESSO)
    solo_alto = [{"da": int(ADESSO - 2 * 3600), "a": int(ADESSO - 2 * 3600 + 600)}]
    assert d["memoria_24h"]["fermo"] == solo_alto
    assert d["memoria_7g"]["fermo"] == solo_alto


def test_a8_a9_le_parole_si_capiscono_e_dicono_la_stessa_cosa():
    ""

    en, it = _parole("en"), _parole("it")
    for vietata in (
        "stuck",
        "gave way",
        "the line was",
        "instead",
        "engine",
        "verdict",
        "error below",
        "not by the rule",
    ):
        assert not any(vietata in v.lower() for v in en.values()), vietata
    for vietata in ("rimandata", "numero fermo", "fermati per la memoria", "lavori fermati"):
        assert not any(vietata in v.lower() for v in it.values()), vietata
    assert en["segno_non_partito"] == "didn't start" and it["segno_non_partito"] == "non partito"
    assert "held back" in en["numero_fermi_titolo"].lower()
    assert "trattenuti" in it["numero_fermi_titolo"].lower()
    assert en["disco_soglia_errore"].startswith("critical") and it[
        "disco_soglia_errore"
    ].startswith("critico")
    assert en["servizio_regola_titolo"] != en["fatto_da_solo_titolo"]
    assert "judged on memory" not in en["legenda_riavvio"]


def test_a9_i_segni_dicono_che_cosa_e_successo_e_il_passo_ha_l_articolo(finto):
    ""

    _disco_fermo(finto)
    _metriche(
        finto["radice"],
        [
            {
                "ts": _utc(ADESSO - 3600),
                "source": "L2 Merge",
                "script": "xs-l2-merge",
                "stadio_id": "l2_merge",
                "status": "yield_memoria",
                "seg_ratio_inizio": 0.86,
            },
            {
                "ts": _utc(ADESSO - 7200),
                "source": "L2 Merge",
                "script": "xs-l2-merge",
                "stadio_id": "l2_merge",
                "status": "killed_pressione",
                "seg_ratio_inizio": 0.93,
            },
        ],
    )
    _eventi(
        finto,
        [
            {
                "job": "com.sbk.backup",
                "phase": "end",
                "at": _iso(ADESSO - 2 * 86400),
                "outcome": "skipped",
                "detail": "memory above 70%",
            }
        ],
    )
    W = M._parole()
    import sb_parole as P

    d = M.stato_mac(ADESSO)
    parole = sorted(g["parola"] for g in d["memoria_7g"]["segni"] if g["tipo"] == "fermo")
    assert parole == sorted([W["segno_ceduto"], W["segno_fermato"], W["segno_non_partito"]])
    passo = W["passo_in_frase"].format(nome=P.nome_stadio("l2_merge", "l2_merge"))
    frasi = " ".join(v["frase"] for v in d["fermi"]["voci"])
    assert _maiuscola_t(W["fermo_ceduto"].format(cosa=passo)) in frasi
    assert (
        W["fermo_fermato"].format(cosa=passo) in frasi
        or _maiuscola_t(W["fermo_fermato"].format(cosa=passo)) in frasi
    )
    nome = M._nomi_lavori()["com.sbk.backup"]
    assert (
        _maiuscola_t(W["fermo_non_partito"].format(cosa=M._con_articolo_minuscolo(nome))) in frasi
    )


def test_b8_il_disco_in_attenzione_dice_una_frase_sola(finto, monkeypatch):
    ""

    d = M.stato_mac(ADESSO)
    k = d["disco"]
    assert (k["salute"], k["motivo"]) == ("attenzione", "autonomia")
    assert k["frase_testa"] == k["frase_ritmo"] and k["tono_testa"] == "attenzione"
    assert d["adesso"]["verdetto"]["chiede"] not in k["frase_testa"]
    monkeypatch.setattr(M, "_uso_disco", lambda: Uso(8000 * 10**9, 7200 * 10**9, 800 * 10**9))
    (finto["radice"] / "system" / "secondbrain-disco.jsonl").write_text(
        json.dumps({"t": ADESSO - 3 * 86400, "libero": 800 * 10**9}) + "\n"
    )
    d = M.stato_mac(ADESSO)
    k = d["disco"]
    assert k["motivo"] == "percento"
    assert k["frase_testa"] == d["adesso"]["verdetto"]["chiede"] + " " + k["frase_ritmo"]
    _disco_fermo(finto)
    monkeypatch.setattr(M, "_uso_disco", lambda: Uso(8000 * 10**9, 3000 * 10**9, 5000 * 10**9))
    k = M.stato_mac(ADESSO)["disco"]
    assert (
        k["salute"] == "ok" and k["frase_testa"] == k["frase_ritmo"] and k["tono_testa"] == "neutro"
    )


def test_b12_un_lavoro_non_partito_con_un_altra_soglia_non_si_giudica(finto):
    ""

    _disco_fermo(finto)
    s = M._scala()
    riga = {
        "job": "com.sbk.backup",
        "phase": "end",
        "at": _iso(ADESSO - 2 * 86400),
        "outcome": "skipped",
        "detail": f"memory above {s['attesa'] - 5}%",
    }
    _eventi(finto, [riga])
    W = M._parole()
    v = M.stato_mac(ADESSO)["fermi"]["voci"][0]
    assert v["serviva"] is None
    assert W["fermo_soglia_cambiata"].format(allora=s["attesa"] - 5, oggi=s["attesa"]) in v["frase"]
    _eventi(finto, [{**riga, "detail": f"memory above {s['attesa']}%"}])
    v = M.stato_mac(ADESSO)["fermi"]["voci"][0]
    assert v["serviva"] is False


def test_b18_senza_la_scala_la_risposta_ha_la_frase_per_owner(finto, monkeypatch):
    ""

    def rotta():
        raise RuntimeError("scala")

    monkeypatch.setattr(M, "_scala", rotta)
    d = M.stato_mac(ADESSO)
    assert d["ok"] is False
    assert d["frase"] == M._parole()["stato_non_si_legge"] and d["lingua"] in ("en", "it")


def test_le_chiavi_nuove_per_lo_swift_ci_sono_nelle_due_lingue():
    ""
    en, it = _parole("en"), _parole("it")
    nuove = (
        "non_aggiornato",
        "non_risponde",
        "stato_non_si_legge",
        "non_si_legge_verdetto",
        "non_si_legge_figura",
        "non_si_legge_successo",
        "non_si_legge_chi_pesa",
        "non_si_legge_da_migliorare",
        "memoria_figure_mancano",
        "disco_figura_manca",
        "resto_nome",
        "servizio_regola_titolo",
        "corsia_ceduto",
        "corsia_fermato",
        "corsia_oltre",
        "corsia_non_partito",
        "corsia_riavvio",
        "corsia_riavvio_senza",
        "legenda_serviva",
        "legenda_non_serviva",
        "legenda_non_giudicato",
        "legenda_riavvio",
        "legenda_numero_fermo",
        "legenda_di_cui_fermo",
        "massimo_n",
        "disco_soglia_attenzione",
        "disco_soglia_errore",
        "ore_senza_dato_n",
        "ore_senza_dato_1",
        "giorni_circa_n",
        "giorni_circa_1",
        "disco_soglie_frase",
        "disco_soglie_frase_senza_giorni",
        "disco_ritmo_ore_n",
        "disco_ritmo_ore_1",
        "disco_ritmo_ore_senza_n",
        "peso_gb",
        "peso_minimo",
        "peso_circa",
    )
    for k in nuove:
        assert en.get(k) and it.get(k), k

    assert en["non_si_legge_verdetto"] == "How the Mac is doing can't be read right now."








def _roma(t: float) -> str:
    from zoneinfo import ZoneInfo

    return (
        datetime.fromtimestamp(t, ZoneInfo("Europe/Rome"))
        .replace(tzinfo=None)
        .isoformat(timespec="seconds")
    )


def _riga_attivita(t: float, tid: str, tipo: str, **altro) -> dict:
    return {"t": _roma(t), "ms": int(t * 1000), "id": tid, "tipo": tipo, "da": "app", **altro}


def _task_finte(cartella: Path, voci: list[dict]) -> None:
    ""

    cartella.mkdir(parents=True, exist_ok=True)
    righe = []
    for v in voci:
        campi = {"titolo": v["titolo"], "stato": "da_fare", "priorita": v.get("priorita", 2)}
        if v.get("pulizia"):
            campi["pulizia"] = v["pulizia"]
        righe.append(_riga_attivita(v["nata"], v["id"], "crea", campi=campi))
        if v.get("chiusa"):
            righe.append(
                _riga_attivita(
                    v["chiusa"],
                    v["id"],
                    "cambia",
                    campi={"stato": "fatta", "chiusa": _roma(v["chiusa"])},
                    prima={"stato": "da_fare"},
                )
            )
        if v.get("eliminata"):
            righe.append(_riga_attivita(v["nata"] + 60, v["id"], "elimina"))
    (cartella / "eventi.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in righe), encoding="utf-8"
    )


GIORNO = 86400
TASK_PULIZIA = [
    {"id": "k1", "titolo": "Chiave finta uno", "nata": ADESSO - 40 * GIORNO, "pulizia": "chiave", "priorita": 1},
    {"id": "k2", "titolo": "Chiave finta due", "nata": ADESSO - 3 * GIORNO, "pulizia": "chiave"},
    {"id": "k3", "titolo": "Chiave finta tre", "nata": ADESSO - GIORNO - 60, "pulizia": "chiave", "priorita": 0},
    {"id": "s1", "titolo": "Cartella finta", "nata": ADESSO - 10 * GIORNO, "pulizia": "spazio"},
    {"id": "n1", "titolo": "Senza segno", "nata": ADESSO - 5 * GIORNO},
    {"id": "e1", "titolo": "Eliminata", "nata": ADESSO - 5 * GIORNO, "pulizia": "chiave", "eliminata": True},
    {"id": "c1", "titolo": "Chiusa da poco", "nata": ADESSO - 20 * GIORNO, "pulizia": "chiave",
     "chiusa": ADESSO - 2 * GIORNO},
    {"id": "c2", "titolo": "Chiusa da tanto", "nata": ADESSO - 20 * GIORNO, "pulizia": "spazio",
     "chiusa": ADESSO - 9 * GIORNO},
]


def test_la_pulizia_raccoglie_le_task_col_segno_in_due_gruppi(finto):
    _task_finte(finto["attivita"], TASK_PULIZIA)
    W = M._parole()
    d = M.stato_mac(ADESSO)
    assert d["guasti"] == []
    p = d["pulizia"]
    assert p["letto"] is True and p["n_aperte"] == 4
    assert p["valore"] == W["pulizia_valore_n"].format(n=4)
    assert p["frase_conto"] == ", ".join(
        [W["pulizia_conto_chiave"].format(n=3), W["pulizia_conto_spazio_1"]]
    )
    assert p["giorni_max"] == 40 and p["frase_vecchia"] == W["pulizia_vecchia_n"].format(n=40)
    assert p["vuoto"] is None and p["giorni_chiuse"] == 7
    chiave, spazio = p["gruppi"]
    assert (chiave["chiave"], chiave["titolo"], chiave["n"]) == (
        "chiave",
        W["pulizia_gruppo_chiave"],
        3,
    )
    assert (spazio["chiave"], spazio["titolo"], spazio["n"]) == (
        "spazio",
        W["pulizia_gruppo_spazio"],
        1,
    )

    assert [v["id"] for v in chiave["voci"]] == ["k3", "k1", "k2"]
    assert [v["id"] for v in spazio["voci"]] == ["s1"]
    k1 = chiave["voci"][1]
    assert (k1["giorni"], k1["aspetta"], k1["priorita_nome"], k1["stato_tipo"]) == (
        40,
        W["pulizia_aspetta_n"].format(n=40),
        "P1",
        "da_fare",
    )
    assert chiave["voci"][0]["aspetta"] == W["pulizia_aspetta_1"]

    assert [v["id"] for v in chiave["chiuse"]] == ["c1"]
    assert spazio["chiuse"] == []
    c1 = chiave["chiuse"][0]
    assert c1["frase_chiusa"] == W["pulizia_chiusa"].format(
        stato=c1["stato_nome"], data=M._data(ADESSO - 2 * GIORNO)
    )

    assert d["adesso"]["verdetto"]["non_si_sa"] == []
    assert set(d["adesso"]["numeri"]) == {"memoria", "fermi", "disco", "regole"}
    json.dumps(d)


def test_senza_il_file_delle_attivita_la_pulizia_e_vuota_e_lo_dice(finto):
    ""
    W = M._parole()
    d = M.stato_mac(ADESSO)
    p = d["pulizia"]
    assert d["guasti"] == []
    assert p["letto"] is True and p["n_aperte"] == 0
    assert p["valore"] == W["pulizia_valore_0"] and p["vuoto"] == W["pulizia_vuoto"]
    assert p["frase_conto"] is None and p["frase_vecchia"] is None


def test_le_attivita_che_non_si_leggono_non_dicono_zero(finto):
    ""
    finto["attivita"].mkdir()
    (finto["attivita"] / "eventi.jsonl").mkdir()
    W = M._parole()
    d = M.stato_mac(ADESSO)
    assert d["ok"] is True and d["pulizia"] is None
    assert "pulizia" in [g["parte"] for g in d["guasti"]]
    assert W["non_letto_pulizia"] in d["adesso"]["verdetto"]["non_si_sa"]
    assert d["regole"] is not None and d["disco"] is not None


def test_la_pulizia_non_scrive_niente_nelle_attivita(finto):
    _task_finte(finto["attivita"], TASK_PULIZIA)
    prima = _fotografia(finto["tmp"])
    M.stato_mac(ADESSO)
    assert _fotografia(finto["tmp"]) == prima
    assert not (finto["attivita"] / ".lucchetto").exists()


def test_una_voce_storta_del_motore_non_ferma_la_pulizia(finto, monkeypatch):
    monkeypatch.setattr(
        M,
        "_task_della_pulizia",
        lambda dal: {
            "aperte": [
                {"id": "x", "pulizia": "chiave", "creata_ms": float("nan"), "priorita": "alta"},
                "rotta",
                {"id": 3, "pulizia": "chiave"},
                {"id": "y", "pulizia": "altro"},
            ],
            "chiuse": [{"id": "z", "pulizia": "spazio"}],
        },
    )
    d = M.stato_mac(ADESSO)
    p = d["pulizia"]
    assert d["guasti"] == [] and p["n_aperte"] == 1
    v = p["gruppi"][0]["voci"][0]
    assert (v["id"], v["giorni"], v["aspetta"], v["priorita"]) == ("x", None, None, 2)
    assert p["frase_vecchia"] is None and p["gruppi"][1]["chiuse"] == []
    _stretto(M.risposta_json(d))


def test_le_parole_della_pulizia_nelle_due_lingue():
    en, it = _parole("en"), _parole("it")
    assert (it["foglio_pulizia"], en["foglio_pulizia"]) == ("Pulizia", "Cleanup")
    assert (it["pulizia_gruppo_chiave"], en["pulizia_gruppo_chiave"]) == (
        "Chiavi da cambiare",
        "Keys to change",
    )
    for k in [k for k in it if k.startswith("pulizia_")] + ["non_letto_pulizia"]:
        assert en.get(k) and it.get(k), k
