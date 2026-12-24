""






from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tools", ROOT / "tools" / "secondbrain"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import sb_avvisi as N  # noqa: E402

T0 = datetime(2026, 12, 3, 9, 0, 0).astimezone()


def _ore(h: float) -> datetime:
    return T0 + timedelta(hours=h)


def _tipo(id_="guasto", **kw) -> N.TipoAvviso:
    base = {
        "id": id_,
        "area": "prova",
        "gravita": ("attenzione", "errore"),
        "dove": ("generale", "sezione:prova", "pillola"),
    }
    base.update(kw)
    return N.TipoAvviso(**base)


class Fonte:
    ""

    def __init__(self):
        self.fatti: list[N.Fatto] | None = []

    def __call__(self, contesto):
        return self.fatti


def _fatto(gravita="errore", serie=None, id_="uno", tipo="guasto") -> N.Fatto:
    return N.Fatto(
        tipo=tipo,
        oggetto={"tipo": "cosa", "id": id_},
        gravita=gravita,
        titolo=f"La cosa {id_} non va",
        serie=serie,
        nome_oggetto=f"cosa {id_}",
    )


@pytest.fixture()
def reg(tmp_path):
    r = N.Registro(tmp_path / "system" / "avvisi" / "registro.json")
    r.registra_tipo(_tipo())
    fonte = Fonte()
    r.registra_emittente("prova", fonte)
    r.fonte = fonte
    return r


def _voce(vista: dict, id_="guasto|cosa|uno") -> dict | None:
    return next((v for v in vista["voci"] if v["id"] == id_), None)


def test_la_chiave_e_il_guasto_senza_la_serie():
    assert _fatto(serie="2026-12-02T22:03:00+00:00").id == "guasto|cosa|uno"


def test_id_stabile_fra_due_giri_falliti(reg):
    reg.fonte.fatti = [_fatto(serie="2026-12-02T22:03:00+00:00")]
    a = reg.raccogli({}, adesso=_ore(0))
    b = reg.raccogli({}, adesso=_ore(1))
    assert [v["id"] for v in a["voci"]] == [v["id"] for v in b["voci"]] == ["guasto|cosa|uno"]
    assert _voce(a)["serie"] == _voce(b)["serie"] == "2026-12-02T22:03:00+00:00"


def test_nascosto_resta_nascosto_finche_la_serie_e_la_stessa(reg):
    reg.fonte.fatti = [_fatto(serie="2026-12-02T22:03:00+00:00")]
    reg.raccogli({}, adesso=_ore(0))
    assert reg.nascondi("guasto|cosa|uno")["ok"]
    for h in (1, 2, 30):
        v = _voce(reg.raccogli({}, adesso=_ore(h)))
        assert v["stato"] == "nascosto", h
    assert reg.raccogli({}, adesso=_ore(31))["conti"]["pillola"] == 0


def test_dal_piu_vecchio_o_scivolato_non_fa_serie_nuova(reg):
    ""

    reg.fonte.fatti = [_fatto(serie="2026-11-01T22:03:00+00:00")]
    reg.raccogli({}, adesso=_ore(0))
    reg.nascondi("guasto|cosa|uno")
    reg.fonte.fatti = [
        _fatto(serie="2026-11-20T22:03:00+00:00")
    ]
    v = _voce(reg.raccogli({}, adesso=_ore(1)))
    assert v["stato"] == "nascosto"
    assert v["serie"] == "2026-11-01T22:03:00+00:00"
    reg.fonte.fatti = [_fatto(serie="2026-10-04T22:03:00+00:00")]
    v = _voce(reg.raccogli({}, adesso=_ore(2)))
    assert v["stato"] == "nascosto" and v["serie"] == "2026-11-01T22:03:00+00:00"


def test_dal_dopo_ultimo_visto_fa_serie_nuova_e_riapre(reg):
    ""
    reg.fonte.fatti = [_fatto(serie=_ore(-5).isoformat())]
    reg.raccogli({}, adesso=_ore(0))
    reg.nascondi("guasto|cosa|uno")
    reg.fonte.fatti = [_fatto(serie=_ore(3).isoformat())]
    v = _voce(reg.raccogli({}, adesso=_ore(4)))
    assert v["stato"] == "aperto"
    assert v["serie"] == _ore(3).isoformat(timespec="seconds")
    assert v["notificato_il"] is None
    eventi = [e["evento"] for e in reg.storia(9999)]
    assert "serie_nuova" in eventi


def test_serie_senza_fuso_vale_nel_fuso_del_mac(reg):
    ""
    reg.fonte.fatti = [_fatto(serie=_ore(-5).replace(tzinfo=None).isoformat())]
    reg.raccogli({}, adesso=_ore(0))
    reg.fonte.fatti = [_fatto(serie=_ore(3).replace(tzinfo=None).isoformat())]
    v = _voce(reg.raccogli({}, adesso=_ore(4)))
    assert v["serie"] == _ore(3).isoformat(timespec="seconds")


def test_chiuso_e_rinato_riapre(reg):
    reg.fonte.fatti = [_fatto()]
    reg.raccogli({}, adesso=_ore(0))
    reg.nascondi("guasto|cosa|uno")
    reg.fonte.fatti = []
    vista = reg.raccogli({}, adesso=_ore(1))
    assert _voce(vista) is None
    assert vista["passati"][0]["id"] == "guasto|cosa|uno"
    assert vista["passati"][0]["era_nascosto"] is True
    reg.fonte.fatti = [_fatto()]
    v = _voce(reg.raccogli({}, adesso=_ore(2)))
    assert v["stato"] == "aperto"
    assert v["serie"] == _ore(2).isoformat(timespec="seconds")


def test_peggiorato_riapre(reg):
    ""
    reg.fonte.fatti = [_fatto(gravita="attenzione")]
    reg.raccogli({}, adesso=_ore(0))
    reg.nascondi("guasto|cosa|uno")
    v = _voce(reg.raccogli({}, adesso=_ore(1)))
    assert v["stato"] == "nascosto"
    reg.fonte.fatti = [_fatto(gravita="errore")]
    v = _voce(reg.raccogli({}, adesso=_ore(2)))
    assert v["stato"] == "aperto" and v["gravita"] == "errore"
    assert "riaperto" in [e["evento"] for e in reg.storia(9999)]


def test_migliorato_resta_nascosto(reg):
    reg.fonte.fatti = [_fatto(gravita="errore")]
    reg.raccogli({}, adesso=_ore(0))
    reg.nascondi("guasto|cosa|uno")
    reg.fonte.fatti = [_fatto(gravita="attenzione")]
    assert _voce(reg.raccogli({}, adesso=_ore(1)))["stato"] == "nascosto"
    reg.fonte.fatti = [_fatto(gravita="errore")]
    assert _voce(reg.raccogli({}, adesso=_ore(2)))["stato"] == "nascosto"


def test_fonte_illeggibile_non_chiude(reg):
    reg.fonte.fatti = [_fatto()]
    reg.raccogli({}, adesso=_ore(0))
    reg.fonte.fatti = None
    vista = reg.raccogli({}, adesso=_ore(1))
    v = _voce(vista)
    assert v["stato"] == "aperto" and v["muto"] is True
    assert vista["muti"] == ["prova"]


def test_registro_rotto_si_rinomina_e_si_riparte(reg):
    p = reg.percorso
    p.parent.mkdir(parents=True)
    p.write_text("{ non è json", encoding="utf-8")
    reg.fonte.fatti = [_fatto()]
    vista = reg.raccogli({}, adesso=_ore(0))
    assert vista["file"] == "rinominato"
    rotti = list(p.parent.glob("registro.rotto-*.json"))
    assert len(rotti) == 1 and rotti[0].read_text(encoding="utf-8") == "{ non è json"
    assert vista["rinominato"] == rotti[0].name
    assert any(v["tipo"] == "registro_illeggibile" for v in vista["voci"])
    assert json.loads(p.read_text(encoding="utf-8"))["schema"] == N.SCHEMA

    assert any(
        v["tipo"] == "registro_illeggibile" for v in reg.raccogli({}, adesso=_ore(1))["voci"]
    )
    assert not any(
        v["tipo"] == "registro_illeggibile" for v in reg.raccogli({}, adesso=_ore(26))["voci"]
    )


def test_registro_di_un_altra_forma_si_rinomina(reg):
    p = reg.percorso
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({"schema": 99, "voci": []}), encoding="utf-8")
    assert reg.raccogli({}, adesso=_ore(0))["file"] == "rinominato"
    assert len(list(p.parent.glob("registro.rotto-*.json"))) == 1


def test_si_scrive_solo_quando_cambia(reg):
    ""
    reg.fonte.fatti = [_fatto()]
    reg.raccogli({}, adesso=_ore(0))
    prima = (reg.percorso.read_bytes(), reg.percorso.stat().st_mtime_ns, reg.diario.read_bytes())
    vista = reg.raccogli({}, adesso=_ore(0) + timedelta(minutes=5))
    assert vista["scritto"] is False
    assert (
        reg.percorso.read_bytes(),
        reg.percorso.stat().st_mtime_ns,
        reg.diario.read_bytes(),
    ) == prima


def test_ultimo_visto_al_piu_ogni_dieci_minuti(reg):
    reg.fonte.fatti = [_fatto()]
    reg.raccogli({}, adesso=_ore(0))
    assert reg.raccogli({}, adesso=_ore(0) + timedelta(minutes=9))["scritto"] is False
    vista = reg.raccogli({}, adesso=_ore(0) + timedelta(minutes=11))
    assert vista["scritto"] is True
    assert _voce(vista)["ultimo_visto"] == (_ore(0) + timedelta(minutes=11)).isoformat(
        timespec="seconds"
    )


def test_a_secco_non_scrive_niente(reg):
    reg.fonte.fatti = [_fatto()]
    vista = reg.raccogli({}, adesso=_ore(0), scrivi=False)
    assert _voce(vista)["stato"] == "aperto"
    assert not reg.percorso.parent.exists()


def test_voci_chiuse_oltre_trenta_giorni_escono(reg):
    reg.fonte.fatti = [_fatto()]
    reg.raccogli({}, adesso=_ore(0))
    reg.fonte.fatti = []
    reg.raccogli({}, adesso=_ore(1))
    assert reg.raccogli({}, adesso=_ore(24 * 29))["passati"]
    vista = reg.raccogli({}, adesso=_ore(24 * 31))
    assert vista["passati"] == []
    assert "guasto|cosa|uno" not in json.loads(reg.percorso.read_text())["voci"]

    assert {e["evento"] for e in reg.storia(9999)} >= {"aperto", "chiuso"}


def test_mostra_e_l_inverso_di_nascondi(reg):
    reg.fonte.fatti = [_fatto()]
    reg.raccogli({}, adesso=_ore(0))
    prima = json.loads(reg.percorso.read_text())["voci"]["guasto|cosa|uno"]
    assert reg.nascondi("guasto|cosa|uno") == {
        "ok": True,
        "id": "guasto|cosa|uno",
        "stato": "nascosto",
    }
    assert reg.mostra("guasto|cosa|uno")["stato"] == "aperto"
    dopo = json.loads(reg.percorso.read_text())["voci"]["guasto|cosa|uno"]
    assert dopo == prima
    assert [e["evento"] for e in reg.storia(9999)][:2] == ["mostrato", "nascosto"]


def test_un_id_che_non_c_e_non_scrive(reg):
    reg.fonte.fatti = [_fatto()]
    reg.raccogli({}, adesso=_ore(0))
    prima = reg.percorso.read_bytes()
    r = reg.nascondi("guasto|cosa|due")
    assert r["ok"] is False and r["errore"] == "avviso sconosciuto"
    assert reg.percorso.read_bytes() == prima


def test_un_tipo_non_nascondibile_rifiuta(tmp_path):
    r = N.Registro(tmp_path / "registro.json")
    r.registra_tipo(_tipo(nascondibile=False))
    f = Fonte()
    f.fatti = [_fatto()]
    r.registra_emittente("prova", f)
    r.raccogli({}, adesso=_ore(0))
    assert r.nascondi("guasto|cosa|uno")["ok"] is False


def test_due_emittenti_che_dichiarano_lo_stesso_tipo(tmp_path):
    ""

    r = N.Registro(tmp_path / "registro.json")
    r.registra_tipo(_tipo())
    r.registra_tipo(_tipo())
    with pytest.raises(ValueError):
        r.registra_tipo(_tipo(area="altra"))
    a, b = Fonte(), Fonte()
    r.registra_emittente("a", a)
    r.registra_emittente("b", b)
    a.fatti = [_fatto(id_="uno", gravita="attenzione"), _fatto(id_="due")]
    b.fatti = [_fatto(id_="uno", gravita="errore"), _fatto(id_="tre")]
    vista = r.raccogli({}, adesso=_ore(0))
    ids = sorted(v["id"] for v in vista["voci"])
    assert ids == ["guasto|cosa|due", "guasto|cosa|tre", "guasto|cosa|uno"]
    assert _voce(vista)["gravita"] == "errore"

    a.fatti = None
    b.fatti = [_fatto(id_="uno", gravita="errore")]
    vista = r.raccogli({}, adesso=_ore(1))
    assert sorted(v["id"] for v in vista["voci"]) == ["guasto|cosa|due", "guasto|cosa|uno"]


def test_un_emittente_con_un_altra_funzione_e_un_errore(tmp_path):
    r = N.Registro(tmp_path / "registro.json")

    def uno(c):
        return []

    def due(c):
        return []

    r.registra_emittente("x", uno)
    r.registra_emittente("x", uno)
    with pytest.raises(ValueError):
        r.registra_emittente("x", due)


def test_un_emittente_che_solleva_diventa_un_avviso_e_il_giro_continua(reg):
    def rotto(contesto):
        raise RuntimeError("prova")

    reg.registra_emittente("rotto", rotto)
    reg.fonte.fatti = [_fatto()]
    vista = reg.raccogli({}, adesso=_ore(0))
    tipi = sorted(v["tipo"] for v in vista["voci"])
    assert tipi == ["emittente_rotto", "guasto"]
    assert "rotto" in vista["muti"]


def test_i_fatti_storti_si_scartano_e_si_contano(reg):
    reg.fonte.fatti = [
        _fatto(tipo="sconosciuto"),
        _fatto(gravita="info"),
        N.Fatto(tipo="guasto", oggetto={"tipo": "cosa"}, gravita="errore", titolo="x"),
        _fatto(),
    ]
    vista = reg.raccogli({}, adesso=_ore(0))
    assert vista["scartati"] == 3
    assert [v["id"] for v in vista["voci"]] == ["guasto|cosa|uno"]


def test_una_previsione_senza_base_si_scarta(tmp_path):
    ""
    r = N.Registro(tmp_path / "registro.json")
    r.registra_tipo(_tipo(base_minima={"misure": 3, "finestra_s": 7200}))
    f = Fonte()
    r.registra_emittente("prova", f)
    poca = _fatto()
    poca.base = {"misure": 2, "finestra_s": 1800, "predice": True}
    f.fatti = [poca]
    assert r.raccogli({}, adesso=_ore(0))["voci"] == []
    buona = _fatto()
    buona.base = {"misure": 4, "finestra_s": 7200, "predice": True}
    f.fatti = [buona]
    assert len(r.raccogli({}, adesso=_ore(1))["voci"]) == 1


def test_chiudi_dopo_aspetta_prima_di_chiudere(tmp_path):
    r = N.Registro(tmp_path / "registro.json")
    r.registra_tipo(_tipo(chiudi_dopo_s=3600))
    f = Fonte()
    r.registra_emittente("prova", f)
    f.fatti = [_fatto()]
    r.raccogli({}, adesso=_ore(0))
    f.fatti = []
    assert len(r.raccogli({}, adesso=_ore(0.5))["voci"]) == 1
    assert r.raccogli({}, adesso=_ore(2))["voci"] == []


def test_una_notifica_per_serie_e_la_memoria_di_a3(reg, tmp_path):
    r = N.Registro(tmp_path / "r2" / "registro.json")
    r.registra_tipo(_tipo(notifica_da="app", dove=("generale", "pillola", "notifica")))
    f = Fonte()
    r.registra_emittente("prova", f)
    f.fatti = [_fatto(serie=_ore(-1).isoformat())]
    v = _voce(r.raccogli({}, adesso=_ore(0)))
    assert v["da_notificare"] is True
    r.notificato("guasto|cosa|uno")
    assert _voce(r.raccogli({}, adesso=_ore(1)))["da_notificare"] is False
    f.fatti = [_fatto(serie=_ore(2).isoformat())]
    assert _voce(r.raccogli({}, adesso=_ore(3)))["da_notificare"] is True

    detti = []
    r.registra_detti(lambda chiave, impronta: detti.append((chiave, impronta)) or True)
    v = _voce(r.raccogli({}, adesso=_ore(4)))
    assert v["da_notificare"] is False
    assert detti[-1] == ("guasto|cosa|uno", _ore(2).isoformat(timespec="seconds"))


def test_i_conti_contano_solo_gli_aperti(reg):
    reg.fonte.fatti = [_fatto(id_="uno"), _fatto(id_="due", gravita="attenzione")]
    reg.raccogli({}, adesso=_ore(0))
    reg.nascondi("guasto|cosa|due")
    c = reg.raccogli({}, adesso=_ore(1))["conti"]
    assert c == {
        "pillola": 1,
        "generale": 1,
        "per_sezione": {"prova": 1},
        "per_area": {"prova": 1},
        "peggiore": "errore",
        "nascosti": 1,
        "da_notificare": 0,
    }


def test_il_nocciolo_non_conosce_l_edizione():
    ""
    import ast

    import sb_nomi_edizione

    albero = ast.parse((ROOT / "tools/secondbrain/sb_avvisi.py").read_text(encoding="utf-8"))
    for nodo in ast.walk(albero):
        corpo = getattr(nodo, "body", None)
        if isinstance(corpo, list) and corpo and isinstance(corpo[0], ast.Expr):
            if isinstance(getattr(corpo[0], "value", None), ast.Constant):
                corpo.pop(0)
    codice = ast.unparse(albero)
    parole = [
        "blog",
        "com.sbk",
        "backup",
        "strumenti",
        "lavori",
        "Owner",
        sb_nomi_edizione.SIGLA,
    ]
    for parola in parole:
        assert parola not in codice, parola
