""





from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

CODICE = Path(__file__).resolve().parents[1] / "tools" / "secondbrain"
PIU_UNO = timezone(timedelta(hours=1))
ORA = datetime(2026, 12, 15, 4, 0, tzinfo=PIU_UNO)


@pytest.fixture(scope="module")
def V():
    spec = importlib.util.spec_from_file_location(
        "sb_progetti_vista_prova", CODICE / "sb_progetti_vista.py"
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def W(V):
    return V.parole("it")


def _t(**kw) -> dict:
    base = {
        "id": "p1",
        "nome": "Progetto di prova",
        "stato_s": "aperto",
        "stato": {
            "chiave": "nessuno",
            "parola": "nessuna sessione al lavoro",
            "dal": None,
            "perche": "si è mosso",
        },
        "attese": {"prima": None, "altre": 0, "dai_progetti_dentro": 0},
        "percentuale": {"valore": None, "chiave": "da_misurare", "tappe": []},
        "figli": [],
        "ultima_cosa": None,
        "dove_si_arriva": {"testo": None},
        "tocca_a_te": False,
    }
    base.update(kw)
    return base


TAPPE = [
    {"nome": "Marchio scelto", "peso": "grande", "quota": 1.0, "conta": "con prova", "prova": None},
    {"nome": "Bottiglie decise", "peso": "media", "quota": 0.5, "conta": "dichiarata", "prova": None,
     "stato": "in corso"},
    {"nome": "Preordini aperti", "peso": "piccola", "quota": 0.0, "conta": "dichiarata", "prova": None},
]


def _con_tappe(**kw) -> dict:
    return _t(
        percentuale={"valore": 67, "chiave": "obiettivo", "tappe": [dict(x) for x in TAPPE]},
        S={"obiettivo": {"valore": "Vendere la prima linea"}},
        **kw,
    )





def test_cammino_tappe_in_ordine_oggi_e_niente_date(V, W):
    c = V.cammino(_con_tappe(), W)
    assert [x["stato"] for x in c["tappe"]] == ["presa", "avviata", "da_prendere"]
    assert [x["peso"] for x in c["tappe"]] == [3, 2, 1]
    assert c["oggi"] == 1
    assert c["obiettivo"] == "Vendere la prima linea"

    assert c["con_date"] is False and c["nota"] is None and c["senza_date"] is True
    assert c["prossima"] == {"nome": "Bottiglie decise", "peso": 2}
    assert all(x["presa_il"] is None and x["entro"] is None for x in c["tappe"])


def test_cammino_presa_il_dal_registro_ed_entro_dalle_scadenze(V, W):
    righe = [
        {"t": "2026-12-12T11:00:00+09:00", "tipo": "legge", "id": "p1",
         "campi": {"tappe": {"valore": [{"nome": "Marchio scelto", "quota": 0.5}]}}},
        {"t": "2026-12-13T05:00:00+09:00", "tipo": "legge", "id": "p1",
         "campi": {"tappe": {"valore": [{"nome": "Marchio scelto", "stato": "Fatta."}]}}},
        {"t": "2026-12-14T10:00:00+01:00", "tipo": "legge", "id": "p1",
         "campi": {"tappe": {"valore": [{"nome": "Marchio scelto", "quota": 1}]}}},
        {"t": "2026-12-11T10:00:00+01:00", "tipo": "legge", "id": "altro",
         "campi": {"tappe": {"valore": [{"nome": "Marchio scelto", "quota": 1}]}}},
    ]
    prese = V.tappe_prese_il(righe, "p1")
    assert prese == {"marchio scelto": "2026-12-13T05:00:00+09:00"}
    t = _con_tappe()
    t["S"]["scadenze"] = {
        "valore": [{"tipo": "scadenza", "cosa": "Preordini aperti", "data": "2026-12-20"}]
    }
    c = V.cammino(t, W, prese_il=prese, fuso=PIU_UNO)
    assert c["tappe"][0]["presa_il"] == "12 dic"
    assert c["tappe"][2]["entro"] == "20 dic"
    assert c["con_date"] is True


@pytest.fixture
def fuso_del_mac(monkeypatch):
    ""
    import time

    def metti(tz: str) -> None:
        monkeypatch.setenv("TZ", tz)
        time.tzset()

    yield metti
    monkeypatch.undo()
    time.tzset()


@pytest.mark.parametrize(
    ("mac", "vista"),
    [("Asia/Tokyo", PIU_UNO), ("Europe/Paris", "America/New_York")],
)
def test_una_scadenza_senza_ora_e_lo_stesso_giorno_in_ogni_fuso(V, W, fuso_del_mac, mac, vista):
    ""



    from zoneinfo import ZoneInfo

    fuso_del_mac(mac)
    fuso = ZoneInfo(vista) if isinstance(vista, str) else vista
    assert V.giorno("2026-12-20", W, fuso=fuso) == "20 dic"
    t = _con_tappe()
    t["S"]["scadenze"] = {
        "valore": [{"tipo": "scadenza", "cosa": "Preordini aperti", "data": "2026-12-20"}]
    }
    assert V.scadenze_dette(t) == [{"cosa": "Preordini aperti", "data": "2026-12-20"}]
    c = V.cammino(t, W, prese_il={}, fuso=fuso)
    assert (c["tappe"][2]["entro"], c["tappe"][2]["entro_iso"]) == ("20 dic", "2026-12-20")


def test_cammino_senza_tappe_dice_la_frase_e_non_disegna(V, W):
    c = V.cammino(_t(), W)
    assert c["tappe"] == [] and c["oggi"] == 0
    assert c["nota"] == W["cammino_nessuna"]
    assert c["obiettivo_manca"] is True and c["obiettivo"] == W["cammino_obiettivo_manca"]


def test_cammino_di_un_programma_sono_i_progetti_dentro(V, W):
    t = _t(
        percentuale={"valore": 50, "chiave": "programma", "tappe": [], "pesi_figli": {"f1": 2.0}},
        figli=[
            {"id": "f1", "nome": "Figlio uno", "valore": 100, "peso": 2},
            {"id": "f2", "nome": "Figlio due", "valore": None, "peso": None},
            {"id": "f3", "nome": "Figlio fuori", "valore": None, "fuori": True},
        ],
    )
    c = V.cammino(t, W)
    assert [x["nome"] for x in c["tappe"]] == ["Figlio uno", "Figlio due"]
    assert [x["stato"] for x in c["tappe"]] == ["presa", "da_prendere"]
    assert c["tappe"][1]["peso"] == 3


def test_cammino_con_le_parti_del_motore(V, W):
    t = _t(
        percentuale={
            "valore": 40,
            "chiave": "programma",
            "misto": True,
            "tappe": [{"nome": "Tappa sua", "peso": "media", "quota": 1.0, "conta": "con prova"}],
            "parti": [
                {"tipo": "tappa", "nome": "Tappa sua", "peso": 2.0, "quota": 1.0},
                {"tipo": "figlio", "id": "f1", "nome": "Dentro", "peso": 3.0, "quota": 0.2},
            ],
        }
    )
    c = V.cammino(t, W)
    assert [(x["tipo"], x["stato"]) for x in c["tappe"]] == [
        ("tappa", "presa"),
        ("figlio", "avviata"),
    ]
    assert c["tappe"][0]["prova"] is True





@pytest.mark.parametrize(
    ("quando", "finestra", "ore"),
    [
        ("2026-12-15T11:30:00+09:00", "12h", 0),
        ("2026-12-14T14:00:00+01:00", "24h", 14),
        ("2026-12-14T16:00:00+01:00", "12h", 12),
        ("2026-12-15T00:00:00+09:00", "12h", 12),
        ("2026-12-14T23:00:00+09:00", "24h", 13),
        ("2026-12-14T03:00:00+01:00", "no", 25),
    ],
)
def test_movimento_finestre_coi_due_fusi(V, W, quando, finestra, ore):
    t = _t(
        ultima_cosa={"quando": quando, "cosa": "task «X» cambiata", "fonte": "task", "tipo": "task"}
    )
    m = V.movimento(t, ORA, W, fuso=PIU_UNO)
    assert m["finestra"] == finestra
    assert m["da_ore"] == ore
    assert m["tipo"] == "task" and m["meccanico"] is True and m["tipo_parola"] == "una task"


def test_movimento_un_passo_piu_nuovo_vince_e_conta(V, W):
    t = _t(ultima_cosa={"quando": "2026-12-13T10:00:00+01:00", "cosa": "commit", "tipo": "commit"})
    passi = [{"t": "2026-12-15T11:00:00+09:00", "testo": "Fase uno chiusa"}]
    m = V.movimento(t, ORA, W, passi=passi, fuso=PIU_UNO)
    assert m["finestra"] == "12h" and m["tipo"] == "passo" and m["cosa"] == "Fase uno chiusa"
    assert m["quando"] == "15 dic 03:00"
    assert m["meccanico"] is False


def test_movimento_senza_righe_lo_dice(V, W):
    m = V.movimento(_t(), ORA, W)
    assert m["finestra"] == "no" and m["cosa"] == W["mosso_mai"] and m["da_ore"] is None


def test_movimento_ignora_le_ore_nel_futuro(V, W):
    t = _t(ultima_cosa={"quando": "2026-12-16T10:00:00+01:00", "cosa": "previsto", "tipo": "altro"})
    assert V.movimento(t, ORA, W)["tipo"] == "nessuno"





def test_su_chi_te_con_la_domanda(V, W):
    t = _t(
        stato={"chiave": "attesa", "parola": "in attesa di te", "dal": "2026-12-10T10:00:00+01:00"},
        attese={"prima": {"chi": "te", "che_cosa": "Quale bottiglia tieni?", "dal": "2026-12-10T10:00:00+01:00"},
                "altre": 0},
    )
    s = V.su_chi(t, ORA, W, fuso=PIU_UNO)
    assert s["chi"] == "te" and s["giorni"] == 4 and s["dal"] == "10 dic"
    assert s["cosa"] == "Quale bottiglia tieni?" and s["parola"] == "su di te"


def test_su_chi_stakeholder_col_ruolo_mai_il_nome(V, W):
    t = _t(
        stato={"chiave": "altri", "dal": "2026-12-01T10:00:00+01:00"},
        attese_aperte=[
            {
                "chi": "Persona Inventata",
                "che_cosa": "Il conto della società",
                "dal": "2026-12-01T10:00:00+01:00",
            }
        ],
        L={
            "persone": {
                "valore": {"stakeholder": [{"chi": "Persona Inventata", "ruolo": "il legale"}]}
            }
        },
    )
    s = V.su_chi(t, ORA, W)
    assert s["chi"] == "stakeholder" and s["ruolo"] == "il legale" and s["giorni"] == 13
    assert "Inventata" not in json.dumps(s, ensure_ascii=False)
    assert s["parola"] == "su il legale"


def test_su_chi_altri_dalle_task_in_attesa(V, W):
    task = {"aperte": [{"titolo": "Firma del fornitore", "stato": {"chiave": "in_attesa", "tipo": "aspetta"}}],
            "conti": {"aperte": 1}}
    s = V.su_chi(_t(), ORA, W, task=task)
    assert s["chi"] == "altri" and "Firma del fornitore" in s["cosa"] and s["giorni"] is None


def test_su_chi_fermo_e_nessuno(V, W):
    t = _t(stato={"chiave": "fermo", "parola": "fermo da 9 giorni", "dal": "2026-12-06T04:00:00+01:00",
                  "perche": "nessun evento da 9 giorni"})
    s = V.su_chi(t, ORA, W)
    assert s["chi"] == "nessuno" and s["giorni"] == 9


def test_su_chi_sessione_al_lavoro(V, W):
    t = _t(
        stato={
            "chiave": "corso",
            "dal": "2026-12-15T03:00:00+01:00",
            "perche": "una sessione ci lavora",
        }
    )
    assert V.su_chi(t, ORA, W)["chi"] == "lavoro"





def test_grandezza_coi_terzi_e_mai_durate(V, W):
    piccolo = _t(
        percentuale={"chiave": "obiettivo", "tappe": [{"nome": "a", "peso": "piccola", "quota": 0}]}
    )
    medio = _con_tappe()
    grande = _t(percentuale={"chiave": "obiettivo", "tappe": [{"nome": str(i), "peso": "grande", "quota": 0}
                                                               for i in range(5)]})
    tagli = V.soglie([piccolo, medio, grande, _t()])
    assert tagli == (1.0, 6.0)
    g = V.grandezza(medio, W, tagli=tagli, task={"conti": {"aperte": 4}})
    assert g["punti"] == 6 and g["tappe"] == 3 and g["task"] == 4 and g["taglia"] == "medio"
    assert g["mancano"]["punti"] == 2 and g["mancano"]["di_punti"] == 6
    assert [x["nome"] for x in g["mancano"]["tappe"]] == ["Bottiglie decise", "Preordini aperti"]
    assert V.grandezza(grande, W, tagli=tagli)["taglia"] == "grande"
    assert V.grandezza(piccolo, W, tagli=tagli)["taglia"] == "piccolo"
    testo = json.dumps([g, V.grandezza(_t(), W, tagli=tagli)], ensure_ascii=False)
    assert not re.search(r"\b(ore|ora|giorni|giorno|settiman\w*|mesi|hours?|days?|weeks?)\b", testo)


def test_grandezza_senza_tappe_da_misurare(V, W):
    g = V.grandezza(_t(), W, tagli=(8, 12))
    assert g["taglia"] == "da_misurare" and g["mancano"]["frase"] == W["mancano_senza_tappe"]


def test_quanto_manca_dice_i_criteri_del_chiuso(V, W):
    t = _con_tappe()
    t["S"]["quando_chiuso"] = {
        "valore": {"criteri": ["Prima linea in vendita", {"testo": "Fatto", "fatto": True}]}
    }
    g = V.grandezza(t, W, tagli=(8, 12))
    assert g["mancano"]["criteri"] == ["Prima linea in vendita"]





def test_autonomia_ordine_e_mai_vuota(V, W):
    t = _con_tappe(
        attese_aperte=[
            {"chi": "Fornitore", "che_cosa": "Il listino", "dal": None},
            {"chi": "te", "che_cosa": "Quale bottiglia tieni?", "dal": None},
        ],
        tocca_a_te=True,
        tocca_a_te_task={"titolo": "Firma il contratto"},
        stato={"chiave": "attesa", "fonti_mancanti": ["la posta"]},
    )
    t["L"] = {
        "requisiti": {"valore": ["Accesso al conto"]},
        "dipende_da": {"valore": "Il marchio registrato"},
    }
    task = {"aperte": [{"titolo": "Risposta del grafico", "stato": {"chiave": "in_attesa"}}]}
    a = V.autonomia(t, W, task=task)
    assert [x["da"] for x in a] == [
        "te",
        "te",
        "altri",
        "altri",
        "lettura",
        "lettura",
        "lettura",
        "lettura",
    ]
    assert a[0]["cosa"] == "Quale bottiglia tieni?" and a[1]["cosa"] == "Firma il contratto"
    assert "Manca quando è chiuso" in [x["cosa"] for x in a]
    assert a[-1]["cosa"] == "Non si legge la posta"


def test_autonomia_frase_onesta_quando_non_manca_niente(V, W):
    t = _con_tappe()
    t["S"]["quando_chiuso"] = {"valore": ["Prima linea in vendita"]}
    a = V.autonomia(t, W)
    assert len(a) == 1 and a[0]["pronto"] is True and a[0]["cosa"] == W["autonomia_pronto"]
    assert V.autonomia(_t(stato={"chiave": "chiuso"}), W) == []


def test_autonomia_lettura_dedicata_in_testa(V, W):
    t = _con_tappe(
        L={"serve_per_procedere": {"valore": [{"cosa": "Il logo in vettoriale", "da": "te"}]}}
    )
    a = V.autonomia(t, W)
    assert a[0]["cosa"] == "Il logo in vettoriale" and a[0]["da"] == "te"





def _attesa(altre=0, dentro=0, chi="te"):
    return _t(
        stato={"chiave": "attesa", "dal": "2026-12-12T10:00:00+01:00"},
        attese={"prima": {"chi": chi, "che_cosa": "Quale bottiglia tieni?", "dal": "2026-12-12T10:00:00+01:00"},
                "altre": altre, "dai_progetti_dentro": dentro},
    )


def test_riparte_con_una_sola_domanda(V, W):
    r = V.riparte_con(_attesa(), W)
    assert r["tipo"] == "domanda" and r["testo"] == "Quale bottiglia tieni?"
    assert V.riparte_con(_attesa(altre=1), W) is None
    assert V.riparte_con(_attesa(dentro=1), W) is None
    assert V.riparte_con(_t(tocca_a_te=True), W) is None


def test_situazioni_e_conti(V, W):
    t = _attesa()
    t["ultima_cosa"] = {"quando": "2026-12-14T20:00:00+01:00", "cosa": "x", "tipo": "sessione"}
    v = V.vista(t, ORA, W)
    assert v["situazioni"][:2] == ["una_risposta", "ti_aspetta"]
    assert "mossi_24" in v["situazioni"] and "fermi_su_te" not in v["situazioni"]
    fermo = _t(stato={"chiave": "fermo", "dal": "2026-12-01T10:00:00+01:00"})
    vf = V.vista(fermo, ORA, W)
    assert (
        "nessuno_ha_la_mossa" in vf["situazioni"] and "senza_obiettivo_o_tappe" in vf["situazioni"]
    )
    conti = V.conti_situazioni([v["situazioni"], vf["situazioni"]])
    assert (
        conti["una_risposta"] == 1
        and conti["nessuno_ha_la_mossa"] == 1
        and set(conti) == set(V.SITUAZIONI)
    )


def test_filtri_dell_app_hanno_le_chiavi_del_motore(V):
    ""

    swift = (CODICE / "app" / "Sources" / "SecondBrain" / "ProgettiGesti.swift").read_text(
        encoding="utf-8"
    )
    m = re.search(r"static let situazioni: \[FiltroElencoProgetti\] = \[([^\]]*)\]", swift)
    assert m, "la lista delle situazioni nello Swift non si trova"
    casi = [c.strip().lstrip(".") for c in m.group(1).split(",") if c.strip()]
    assert len(casi) == 6
    fuori = [c for c in casi if c not in V.SITUAZIONI]
    assert not fuori, f"chiavi dell'app che il motore non scrive: {fuori}"


def test_situazione_scadenza_vicina_da_task_e_dette(V, W):
    task = {
        "aperte": [{"titolo": "x", "scadenza_iso": "2026-12-18", "stato": {"chiave": "da_fare"}}]
    }
    assert V.scadenza_vicina(_t(), ORA, task) is not None
    assert (
        V.scadenza_vicina(
            _t(S={"scadenze": {"valore": [{"tipo": "scadenza", "data": "2027-02-01"}]}}), ORA
        )
        is None
    )


def test_ordine_una_risposta(V, W):
    righe = [
        {"id": "a", "riparte_con": None, "aspetta_te": False},
        {"id": "b", "riparte_con": {"dal": "2026-12-12T10:00:00+01:00"}, "aspetta_te": True},
        {"id": "c", "riparte_con": {"dal": "2026-12-10T10:00:00+01:00"}, "aspetta_te": True},
        {"id": "d", "riparte_con": None, "aspetta_te": True},
    ]
    assert [r["id"] for r in sorted(righe, key=V.chiave_una_risposta)] == ["c", "b", "d", "a"]


def test_vista_ha_tutte_le_voci_piene_e_le_parole_nelle_due_lingue(V):
    for lingua in ("it", "en"):
        W = V.parole(lingua)
        v = V.vista(_t(), ORA, W)
        for k in ("cammino", "movimento", "su_chi", "grandezza", "autonomia"):
            assert v[k], k
        assert v["autonomia"] and v["su_chi"]["parola"] and v["movimento"]["parola"]
    assert set(V.PAROLE["it"]) == set(V.PAROLE["en"])
    for lingua in ("it", "en"):
        for k, testo in V.PAROLE[lingua].items():
            assert ":" not in testo and "—" not in testo and " - " not in testo, (lingua, k)


def test_il_modulo_non_importa_il_motore(V):
    testo = (CODICE / "sb_progetti_vista.py").read_text(encoding="utf-8")
    importi = re.findall(r"^(?:from|import) (\S+)", testo, re.M)


    assert set(importi) <= {"__future__", "os", "re", "sys", "datetime", "sb_lingua"}, importi


    cartella = str(CODICE) + os.sep
    codice = (
        "import json, sys; sys.path.insert(0, sys.argv[1]); import sb_lingua; "
        "print(json.dumps(sorted(n for n, m in list(sys.modules.items()) "
        "if (getattr(m, '__file__', None) or '').startswith(sys.argv[1]))))"
    )
    uscita = subprocess.run(
        [sys.executable, "-c", codice, cartella],
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    assert json.loads(uscita.stdout) == ["sb_lingua"], uscita.stdout





def _figlio(pid, **kw) -> dict:
    return _t(id=pid, nome="Figlio " + pid, **kw)


def _programma(**kw) -> dict:
    base = {
        "id": "prog",
        "nome": "Programma di prova",
        "stato": {"chiave": "fermo", "parola": "fermo da 6 giorni", "dal": "2026-12-09T09:00:00+01:00",
                  "perche": "nessun evento da 6 giorni"},
        "percentuale": {"valore": 20, "chiave": "programma", "tappe": []},
        "figli": [{"id": "f1", "nome": "Figlio f1", "valore": 0}, {"id": "f2", "nome": "Figlio f2", "valore": 0}],
    }
    base.update(kw)
    return _t(**base)


def test_g2_su_chi_di_un_programma_sale_dai_progetti_dentro_che_aspettano_te(V, W):
    ""

    f1 = _figlio(
        "f1",
        stato={"chiave": "attesa", "dal": "2026-12-10T10:00:00+01:00"},
        attese={
            "prima": {"chi": "te", "che_cosa": "Quale tieni?", "dal": "2026-12-10T10:00:00+01:00"}
        },
    )
    f2 = _figlio(
        "f2",
        stato={"chiave": "attesa", "dal": "2026-12-08T10:00:00+01:00"},
        attese={"prima": {"chi": "te", "che_cosa": "Va bene?", "dal": "2026-12-08T10:00:00+01:00"}},
    )

    s = V.su_chi(_programma(), ORA, W, fuso=PIU_UNO, dentro=[f1, f2])
    assert s["chi"] == "te" and s["dal"] == "8 dic" and s["giorni"] == 6
    assert s["da_dentro"] == 2 and s["cosa"] == V._f(W, "su_chi_dentro_te", n=2)
    uno = V.su_chi(_programma(), ORA, W, fuso=PIU_UNO, dentro=[f1])
    assert uno["chi"] == "te" and uno["cosa"] == W["su_chi_dentro_te_uno"]
    v = V.vista(_programma(), ORA, W, fuso=PIU_UNO, dentro=[f1, f2])
    assert "nessuno_ha_la_mossa" not in v["situazioni"] and "fermi_su_te" in v["situazioni"]


def test_g2_su_chi_di_un_programma_poi_altri_poi_lavoro_e_mai_un_chiuso(V, W):
    altri = _figlio(
        "f1",
        stato={"chiave": "altri", "dal": "2026-12-05T10:00:00+01:00", "perche": "1 task in attesa"},
    )
    corso = _figlio("f2", stato={"chiave": "corso", "dal": "2026-12-15T03:00:00+01:00"})
    chiuso = _figlio(
        "f3", stato={"chiave": "chiuso"}, attese={"prima": {"chi": "te", "che_cosa": "x"}}
    )

    s = V.su_chi(_programma(), ORA, W, fuso=PIU_UNO, dentro=[corso, altri, chiuso])
    assert s["chi"] == "altri" and s["dal"] == "5 dic" and s["da_dentro"] == 1
    assert V.su_chi(_programma(), ORA, W, fuso=PIU_UNO, dentro=[corso])["chi"] == "lavoro"
    assert V.su_chi(_programma(), ORA, W, fuso=PIU_UNO, dentro=[chiuso])["chi"] == "nessuno"

    proprio = _programma(stato={"chiave": "corso", "dal": "2026-12-15T03:00:00+01:00"})
    assert V.su_chi(proprio, ORA, W, dentro=[altri])["chi"] == "lavoro"


def test_g2_si_e_mosso_di_recente_non_sta_accanto_a_fermo(V, W):
    ""

    t = _t(stato={"chiave": "nessuno", "parola": "nessuna sessione al lavoro",
                  "dal": "2026-12-09T09:00:00+01:00", "perche": "si è mosso di recente"})
    s = V.su_chi(t, ORA, W, fuso=PIU_UNO)
    assert s["chi"] == "nessuno" and s["dal"] is None and s["giorni"] is None and s["cosa"] == ""
    fermo = V.su_chi(_programma(), ORA, W, fuso=PIU_UNO)
    assert fermo["chi"] == "nessuno" and fermo["dal"] == "9 dic"


def test_g2_chi_aspetta_altri_dice_da_quando(V, W):
    ""
    task = {
        "aperte": [{"titolo": "Firma del fornitore", "stato": {"chiave": "in_attesa"}}],
        "conti": {"aperte": 1},
    }
    t = _t(stato={"chiave": "altri", "parola": "aspetta altri", "dal": "2026-12-01T10:00:00+01:00",
                  "perche": "1 task in attesa"})
    s = V.su_chi(t, ORA, W, task=task, fuso=PIU_UNO)
    assert s["chi"] == "altri" and s["dal"] == "1 dic" and s["giorni"] == 13
    senza_task = V.su_chi(t, ORA, W, fuso=PIU_UNO)
    assert senza_task["chi"] == "altri" and senza_task["dal"] == "1 dic"
    att = _t(stato={"chiave": "altri", "dal": "2026-12-03T10:00:00+01:00"},
             attese={"prima": {"chi": "Fornitore", "che_cosa": "Il listino", "dal": None}})
    assert V.su_chi(att, ORA, W, fuso=PIU_UNO)["dal"] == "3 dic"


STRANI = [
    {"stato": "fermo"},
    {"stato": ["x"]},
    {"percentuale": "67"},
    {"percentuale": {"chiave": "obiettivo", "tappe": [{"nome": "a", "quota": "metà"}]}},
    {"percentuale": {"chiave": "obiettivo", "tappe": [{"nome": "a", "quota": float("nan")}]}},
    {"percentuale": {"chiave": "obiettivo", "tappe": [{"nome": "a", "quota": float("inf"), "peso": float("inf")}]}},
    {"percentuale": {"chiave": "obiettivo", "tappe": [{"nome": "a", "peso": float("nan")}]}},
    {"percentuale": {"chiave": "obiettivo", "tappe": "a, b"}},
    {"percentuale": {"chiave": "obiettivo", "tappe": 3}},
    {"percentuale": {"parti": [{"tipo": "tappa", "nome": "a", "quota": "metà", "peso": "inf"}]}},
    {"percentuale": {"chiave": "programma", "tappe": [], "pesi_figli": ["x"]},
     "figli": [{"id": "f", "nome": "F", "valore": float("nan")}, {"id": "g", "valore": "tanto"}]},
    {"S": ["x"]},
    {"S": {"scadenze": {"valore": "domani"}, "obiettivo": {"valore": 12}}},
    {"L": "niente"},
    {"attese": "una"},
    {"attese": {"prima": "una domanda", "altre": "tre"}},
    {"attese_aperte": ["una", 3, None]},
    {"ultima_cosa": "ieri"},
    {"ultima_cosa": {"quando": "non è una data", "cosa": {"testo": "x"}}},
    {"tocca_a_te": True, "tocca_a_te_task": "Firma"},
    {"dove_si_arriva": "da qualche parte"},
    {"figli": "f1"},
]


@pytest.mark.parametrize("strano", STRANI, ids=range(len(STRANI)))
def test_g2_la_vista_non_cade_per_un_campo_storto(V, W, strano):
    ""

    task = {"aperte": "nessuna", "conti": "zero"}
    v = V.vista(_t(**strano), ORA, W, task=task, tagli=(1.0, 3.0), passi=["x", {"t": "mai"}])
    for k in ("cammino", "movimento", "su_chi", "grandezza", "autonomia"):
        assert v[k], k
    testo = json.dumps(v, ensure_ascii=False, allow_nan=False)
    assert "NaN" not in testo and "Infinity" not in testo
    assert V.soglie([_t(**strano), _con_tappe(), _t()]) is None or True
    assert V.chiave_una_risposta({"riparte_con": "x"})


def test_g2_una_quota_nan_non_segna_presa_e_un_peso_infinito_vale_uno(V, W):
    t = _t(percentuale={"chiave": "obiettivo", "tappe": [
        {"nome": "Senza dato", "quota": float("nan"), "peso": float("inf")},
        {"nome": "Scritta a mano", "quota": "metà", "peso": "grande"},
    ]})
    u = V.unita(t)
    assert [x["stato"] for x in u] == ["da_prendere", "da_prendere"]
    assert [x["peso"] for x in u] == [1.0, 3.0]
    assert V.grandezza(t, W)["punti"] == 4


def test_g2_movimento_con_righe_a_fusi_diversi(V, W):
    ""

    t = _t(ultima_cosa={"quando": "2026-12-14T20:00:00+01:00", "cosa": "commit", "tipo": "commit"})
    passi = [
        {"t": "2026-12-15T11:30:00+09:00", "testo": "Passo a Tokyo"},
        {"t": "2026-12-15T02:00:00Z", "testo": "Passo in UTC"},
        {"t": "2026-12-15T01:59:00+09:00", "testo": "Passo vecchio"},
    ]
    for ora in (ORA, ORA.astimezone(UTC), ORA.astimezone(timezone(timedelta(hours=9)))):
        m = V.movimento(t, ora, W, passi=passi, fuso=PIU_UNO)
        assert m["finestra"] == "12h" and m["cosa"] == "Passo a Tokyo" and m["da_ore"] == 0, ora
        assert m["quando"] == "15 dic 03:30"
    vecchio = _t(ultima_cosa={"quando": "2026-12-14T08:30:00Z", "cosa": "x", "tipo": "task"})
    assert V.movimento(vecchio, ORA, W)["finestra"] == "24h"
    oltre = _t(ultima_cosa={"quando": "2026-12-14T11:59:00+09:00", "cosa": "x", "tipo": "task"})
    assert V.movimento(oltre, ORA, W)["finestra"] == "no"
    senza_fuso = ORA.astimezone(PIU_UNO).replace(tzinfo=None)
    m = V.movimento(t, senza_fuso, W, passi=passi, fuso=PIU_UNO)
    assert m["finestra"] == "12h"
    assert V.vista(t, senza_fuso, W, passi=passi)["movimento"]["finestra"] in ("12h", "24h")


def test_g2_aiuto_del_movimento_dice_meno_di_un_ora_e_un_ora(V):
    for lingua, meno, una in (
        ("it", "meno di un'ora fa", "un'ora fa"),
        ("en", "less than an hour ago", "an hour ago"),
    ):
        W = V.parole(lingua)
        t = _t(ultima_cosa={"quando": "2026-12-15T03:40:00+01:00", "cosa": "x", "tipo": "task"})
        a = V.movimento(t, ORA, W)["aiuto"]
        assert meno in a and " 0 " not in a, a
        t = _t(ultima_cosa={"quando": "2026-12-15T02:40:00+01:00", "cosa": "x", "tipo": "task"})
        a = V.movimento(t, ORA, W)["aiuto"]
        assert una in a and " 1 " not in a, a
        t = _t(ultima_cosa={"quando": "2026-12-14T22:40:00+01:00", "cosa": "x", "tipo": "task"})
        assert " 5 " in V.movimento(t, ORA, W)["aiuto"]


def test_g2_la_frase_senza_date_una_volta_e_oggi_dopo_l_ultima_presa(V, W):
    ""

    c = V.cammino(_con_tappe(), W)
    assert c["nota"] is None and c["senza_date"] is True
    t = _t(percentuale={"valore": 23, "chiave": "obiettivo", "tappe": [
        {"nome": "Formazione", "peso": "media", "quota": 0.3},
        {"nome": "Analisi", "peso": "piccola", "quota": 1.0},
        {"nome": "Lancio", "peso": "grande", "quota": 0.0},
    ]})
    c = V.cammino(t, W)
    assert [x["stato"] for x in c["tappe"]] == ["avviata", "presa", "da_prendere"]
    assert c["oggi"] == 2
    assert V.cammino(_t(), W)["nota"] == W["cammino_nessuna"]
