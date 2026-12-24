""









from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

GUASTO = b"\x00\x01 non e' json {"


def _carica(nome: str, percorso: str):
    spec = importlib.util.spec_from_file_location(nome, ROOT / percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def sl(tmp_path, monkeypatch):
    conv = tmp_path / "conversations"
    conv.mkdir()
    mod = _carica("sl_l0_download_f2", "tools/slack/sl-l0-download.py")
    monkeypatch.setattr(mod, "SLACK_CONVERSATIONS_DIR", conv)
    mod.chiesti = []
    mod.risposte = {}

    def storia(token, ch_id, oldest="0"):
        mod.chiesti.append((ch_id, oldest))
        return [
            dict(m)
            for m in mod.risposte.get(ch_id, [{"ts": "1790000000.000100", "text": f"in {ch_id}"}])
        ]

    monkeypatch.setattr(mod, "fetch_channel_history", storia)
    monkeypatch.setattr(mod, "fetch_thread_replies", lambda *a: [])
    mod.conv = conv
    return mod


def _rotto_con_id(conv: Path, nome: str, ch_id: str) -> bytes:
    ""
    b = f'{{"channel": "{Path(nome).stem}", "channel_id": "{ch_id}", "messages": [{{"ts": "1.0", "te'.encode()
    (conv / nome).write_bytes(b)
    return b


def test_un_altro_canale_con_lo_stesso_nome_e_senza_file_non_si_ferma(sl):
    ""
    rotto = _rotto_con_id(sl.conv, "generale.json", "CA")
    (sl.conv / "progetto.json").write_text(
        json.dumps(
            {
                "channel": "progetto",
                "channel_id": "CP",
                "messages": [{"ts": "1700000000.000100", "text": "x"}],
            }
        )
    )
    canali = [
        {"id": "CA", "name": "generale"},
        {"id": "CB", "name": "generale"},
        {"id": "CP", "name": "progetto"},
        {"id": "CN", "name": "nuovo"},
    ]
    st = sl.download_incremental("t", canali, {}, workers=1)
    chiesti = [c for c, _ in sl.chiesti]
    assert "CA" not in chiesti, "il canale del file rotto si ferma"
    assert ("CB", "0") in sl.chiesti, "l'altro canale con lo stesso nome si scarica da capo"
    assert set(chiesti) == {"CB", "CP", "CN"}
    assert st["canali_illeggibili"] == [str(sl.conv / "generale.json")]
    assert st["errors"] == 1
    assert (sl.conv / "generale.json").read_bytes() == rotto, "il file rotto resta com'era"
    assert json.loads((sl.conv / "generale-CB.json").read_text())["channel_id"] == "CB"
    assert st["ferme"] == [{"tipo": "canale", "nome": "generale", "perche": "file_illeggibile"}]


def test_anche_coi_fili_in_parallelo(sl):
    _rotto_con_id(sl.conv, "generale.json", "CA")
    canali = [{"id": "CA", "name": "generale"}, {"id": "CB", "name": "generale"}]
    st = sl.download_incremental("t", canali, {}, workers=2)
    assert [c for c, _ in sl.chiesti] == ["CB"]
    assert st["ferme"] == [{"tipo": "canale", "nome": "generale", "perche": "file_illeggibile"}]


def test_padrone_ignoto_e_un_solo_candidato_il_canale_si_ferma_come_prima(sl):
    (sl.conv / "generale.json").write_bytes(GUASTO)
    st = sl.download_incremental("t", [{"id": "C1", "name": "generale"}], {})
    assert sl.chiesti == [], "l'unico canale che puo' esserne il padrone si ferma"
    assert st["ferme"] == [{"tipo": "canale", "nome": "generale", "perche": "file_illeggibile"}]


def test_padrone_ignoto_e_piu_candidati_nessuno_si_ferma_e_il_file_resta(sl):
    (sl.conv / "generale.json").write_bytes(GUASTO)
    canali = [{"id": "CA", "name": "generale"}, {"id": "CB", "name": "generale"}]
    st = sl.download_incremental("t", canali, {})
    assert sorted(sl.chiesti) == [("CA", "0"), ("CB", "0")], (
        "riscaricare non perde, fermare un canale mai preso si'"
    )
    assert (sl.conv / "generale.json").read_bytes() == GUASTO
    assert sorted(p.name for p in sl.conv.glob("generale-*.json")) == [
        "generale-CA.json",
        "generale-CB.json",
    ]
    assert st["canali_illeggibili"] == []
    assert st["ferme"] == [
        {"tipo": "file", "nome": "generale", "perche": "file_illeggibile_senza_canale"}
    ]


def test_il_file_rotto_di_un_canale_che_oggi_non_c_e_non_ferma_chi_ha_il_suo_nome(sl):
    _rotto_con_id(sl.conv, "generale.json", "CVECCHIO")
    st = sl.download_incremental("t", [{"id": "CB", "name": "generale"}], {})
    assert sl.chiesti == [("CB", "0")]
    assert st["ferme"] == [
        {"tipo": "file", "nome": "generale", "perche": "file_illeggibile_senza_canale"}
    ]


def test_il_file_con_l_id_in_coda_e_del_suo_canale_anche_se_non_si_legge_niente(sl):
    (sl.conv / "generale-C1.json").write_bytes(GUASTO)
    st = sl.download_incremental("t", [{"id": "C1", "name": "generale"}], {})
    assert sl.chiesti == [] and st["canali_illeggibili"] == [str(sl.conv / "generale-C1.json")]


def test_il_canale_fermo_e_i_gia_presenti_arrivano_al_diario(sl, tmp_path, monkeypatch):
    import conto_lavoro
    import da_riprendere

    monkeypatch.setenv(da_riprendere.VARIABILE, str(tmp_path / "da-riprendere"))
    _rotto_con_id(sl.conv, "generale.json", "CA")
    vecchi = [{"ts": f"17900000{i:02d}.000100", "text": f"m{i}", "user": "U1"} for i in range(3)]
    sl.risposte["CP"] = vecchi
    sl.download_incremental("t", [{"id": "CP", "name": "progetto"}], {})
    assert sl._GIA_PRESENTI["messaggi"] == 0
    sl.chiesti.clear()
    sl.risposte["CP"] = [*vecchi, {"ts": "1790000099.000100", "text": "nuovo", "user": "U1"}]
    st = sl.download_incremental(
        "t", [{"id": "CA", "name": "generale"}, {"id": "CP", "name": "progetto"}], {}
    )
    assert st["messages_new"] == 1

    file_conto = tmp_path / "lavoro" / "slack-canali.json"
    monkeypatch.setenv(conto_lavoro.VARIABILE, str(file_conto))
    sl.scrivi_il_conto(st)
    conto = json.loads(file_conto.read_text())
    assert (
        conto["richiesti_di_nuovo"] == 3 and conto["fatti"] == 1 and conto["unita"] == "messaggio"
    )

    esiti = tmp_path / "esiti.tsv"
    righe = da_riprendere.dopo_il_passo(
        esiti, "slack-canali", "", file_conto=file_conto, riscarico="finestra 30 giorni"
    )
    assert righe == ["lavoro", "riscarico", "fonte-ferma"]
    campi = [r.split("\t") for r in esiti.read_text().splitlines()]
    assert (
        campi[1][3]
        == "3 messaggio gia' presenti chiesti di nuovo, come la sorgente dichiara (finestra 30 giorni)"
    )
    assert campi[2][1:3] == ["slack-canali", "fonte-ferma"]
    assert json.loads(campi[2][3]) == {
        "tipo": "canale",
        "nome": "generale",
        "perche": "file_illeggibile",
    }
    assert "/" not in campi[2][3], "nessun percorso nel diario"




PERSONA = "Nome Finto Persona"


def _conversazioni_dirette(sl) -> list[dict]:
    ""
    _rotto_con_id(sl.conv, "dm-nome-finto-persona.json", "D0FINTO1")
    _rotto_con_id(sl.conv, "dm-mpdm-nome.finto--altro.finto-1.json", "G0FINTO2")
    (sl.conv / "dm-terza-finta.json").write_bytes(GUASTO)
    return [
        {"id": "D0FINTO1", "is_im": True, "user": "U9"},
        {"id": "G0FINTO2", "is_mpim": True, "name": "mpdm-nome.finto--altro.finto-1"},
        {"id": "CP", "name": "progetto"},
    ]


_NOMI_FINTI = ("Nome Finto", "nome-finto", "nome.finto", "altro.finto", "terza-finta", "mpdm")


def test_una_conversazione_diretta_ferma_e_detta_senza_nome_ma_col_suo_id(sl):
    ""


    users = {"U9": {"real_name": PERSONA, "name": "nome.finto"}}
    st = sl.download_incremental("t", _conversazioni_dirette(sl), users)
    assert [c for c, _ in sl.chiesti] == ["CP"], "le due conversazioni col file rotto si fermano"
    diretta = sl.NOME_DIRETTA
    assert st["ferme"] == [
        {"tipo": "diretta", "nome": diretta, "perche": "file_illeggibile", "id": "D0FINTO1"},
        {"tipo": "diretta", "nome": diretta, "perche": "file_illeggibile", "id": "G0FINTO2"},


        {
            "tipo": "diretta",
            "nome": diretta,
            "perche": "file_illeggibile_senza_canale",
            "id": sl._id_del_file(sl.conv / "dm-terza-finta.json"),
        },
    ]
    testo = json.dumps(st["ferme"], ensure_ascii=False)
    for nome in _NOMI_FINTI:
        assert nome not in testo, nome


def test_il_diario_del_giro_non_ha_il_nome_di_una_conversazione_diretta(sl, tmp_path, monkeypatch):
    ""
    import conto_lavoro
    import da_riprendere

    monkeypatch.setenv(da_riprendere.VARIABILE, str(tmp_path / "da-riprendere"))
    users = {"U9": {"real_name": PERSONA, "name": "nome.finto"}}
    st = sl.download_incremental("t", _conversazioni_dirette(sl), users)
    file_conto = tmp_path / "lavoro" / "slack-canali.json"
    monkeypatch.setenv(conto_lavoro.VARIABILE, str(file_conto))
    sl.scrivi_il_conto(st)
    esiti = tmp_path / "esiti.tsv"
    da_riprendere.dopo_il_passo(
        esiti, "slack-canali", "", file_conto=file_conto, riscarico="finestra 30 giorni"
    )
    testo = esiti.read_text(encoding="utf-8")
    for nome in _NOMI_FINTI:
        assert nome not in testo, nome
    ferme = [
        json.loads(r.split("\t")[3])
        for r in testo.splitlines()
        if r.split("\t")[2] == "fonte-ferma"
    ]
    assert [(f["tipo"], f["nome"], f.get("id")) for f in ferme] == [
        ("diretta", sl.NOME_DIRETTA, "D0FINTO1"),
        ("diretta", sl.NOME_DIRETTA, "G0FINTO2"),

        ("diretta", sl.NOME_DIRETTA, sl._id_del_file(sl.conv / "dm-terza-finta.json")),
    ]


def test_il_conto_rifiuta_un_nome_per_una_conversazione_diretta(sl):
    ""

    import conto_lavoro

    assert sl.NOME_DIRETTA == conto_lavoro.NOME_DIRETTA
    buona = {"tipo": "diretta", "nome": conto_lavoro.NOME_DIRETTA, "perche": "file_illeggibile"}
    conto_lavoro.Conto(unita="messaggio", fatti=0, ferme=(buona, {**buona, "id": "D0FINTO1"}))
    for cattiva in (
        {**buona, "nome": PERSONA},
        {**buona, "id": "nome.finto"},
        {**buona, "id": PERSONA},
    ):
        with pytest.raises(ValueError):
            conto_lavoro.Conto(unita="messaggio", fatti=0, ferme=(cattiva,))








GRUPPO = "mpdm-nome-finto--altro-finto-1"


def _senza_nomi(testo: str) -> None:
    for nome in (*_NOMI_FINTI, "altro-finto", "vecchio-nome-persona"):
        assert nome not in testo, nome


def test_g2_un_gruppo_diretto_col_file_mpdm_rotto_si_ferma_senza_nome(sl):
    ""

    _rotto_con_id(sl.conv, f"{GRUPPO}.json", "G0FINTO1")
    canali = [{"id": "G0FINTO1", "name": GRUPPO, "is_mpim": True}, {"id": "CP", "name": "progetto"}]
    st = sl.download_incremental("t", canali, {})
    assert [c for c, _ in sl.chiesti] == ["CP"], "il gruppo col file rotto non riparte da capo"
    assert st["ferme"] == [
        {
            "tipo": "diretta",
            "nome": sl.NOME_DIRETTA,
            "perche": "file_illeggibile",
            "id": "G0FINTO1",
        }
    ]
    _senza_nomi(json.dumps(st["ferme"]))


def test_g2_un_file_rotto_di_una_conversazione_diretta_non_porta_il_nome_anche_senza_prefisso(sl):
    ""


    (sl.conv / "mpdm-terza-finta--quarta-finta-1.json").write_bytes(GUASTO)
    _rotto_con_id(sl.conv, "vecchio-nome-persona.json", "D0FINTO7")
    _rotto_con_id(sl.conv, "nome-finto-persona.json", "G0FINTO9")
    (sl.conv / "dm-mpdm-gruppo-buono-1.json").write_text(
        json.dumps({"channel": "x", "channel_id": "G0FINTO9", "messages": []})
    )
    canali = [{"id": "G0FINTO9", "name": "mpdm-gruppo-buono-1", "is_mpim": True}]
    st = sl.download_incremental("t", canali, {})

    senza_id = sl._id_del_file(sl.conv / "mpdm-terza-finta--quarta-finta-1.json")
    assert sorted(st["ferme"], key=lambda f: f.get("id", "")) == sorted(
        [
            {
                "tipo": "diretta",
                "nome": sl.NOME_DIRETTA,
                "perche": "file_illeggibile_senza_canale",
                "id": senza_id,
            },
            {
                "tipo": "diretta",
                "nome": sl.NOME_DIRETTA,
                "perche": "file_illeggibile_senza_canale",
                "id": "D0FINTO7",
            },
            {
                "tipo": "diretta",
                "nome": sl.NOME_DIRETTA,
                "perche": "file_illeggibile_senza_canale",
                "id": "G0FINTO9",
            },
        ],
        key=lambda f: f["id"],
    )
    _senza_nomi(json.dumps(st["ferme"]))


def test_g2_il_diario_del_gruppo_diretto_non_ha_nomi(sl, tmp_path, monkeypatch):
    ""

    import conto_lavoro
    import da_riprendere

    monkeypatch.setenv(da_riprendere.VARIABILE, str(tmp_path / "da-riprendere"))
    _rotto_con_id(sl.conv, f"{GRUPPO}.json", "G0FINTO1")
    (sl.conv / "mpdm-terza-finta--quarta-finta-1.json").write_bytes(GUASTO)
    canali = [{"id": "G0FINTO1", "name": GRUPPO, "is_mpim": True}]
    st = sl.download_incremental("t", canali, {})
    file_conto = tmp_path / "lavoro" / "slack-canali.json"
    monkeypatch.setenv(conto_lavoro.VARIABILE, str(file_conto))
    sl.scrivi_il_conto(st)
    esiti = tmp_path / "esiti.tsv"
    da_riprendere.dopo_il_passo(
        esiti, "slack-canali", "", file_conto=file_conto, riscarico="finestra 30 giorni"
    )
    testo = esiti.read_text(encoding="utf-8")
    assert "fonte-ferma" in testo and "lavoro" in testo
    _senza_nomi(testo)


def test_g2_il_conto_rifiuta_un_canale_o_un_file_col_nome_di_una_conversazione_diretta():
    ""
    import conto_lavoro

    for tipo in ("canale", "file"):
        for nome in (GRUPPO, "dm-nome-finto"):
            with pytest.raises(ValueError, match="conversazione diretta"):
                conto_lavoro.Conto(
                    unita="messaggio",
                    fatti=0,
                    ferme=({"tipo": tipo, "nome": nome, "perche": "file_illeggibile"},),
                )


def test_g2_il_diario_neutralizza_un_conto_scritto_senza_la_classe(tmp_path):
    ""

    import da_riprendere

    file_conto = tmp_path / "conto.json"
    file_conto.write_text(
        json.dumps(
            {
                "schema": 1,
                "unita": "messaggio",
                "fatti": 0,
                "ferme": [
                    {"tipo": "file", "nome": GRUPPO, "perche": "file_illeggibile_senza_canale"},
                    {"tipo": "canale", "nome": "dm-nome-finto", "perche": "file_illeggibile"},
                    {"tipo": "canale", "nome": "generale", "perche": "file_illeggibile"},
                ],
            }
        )
    )
    esiti = tmp_path / "esiti.tsv"
    righe = da_riprendere.dopo_il_passo(esiti, "slack-canali", "", file_conto=file_conto)
    assert righe == ["lavoro", "fonte-ferma", "fonte-ferma", "fonte-ferma"]
    testo = esiti.read_text(encoding="utf-8")
    _senza_nomi(testo)
    assert '"nome": "generale"' in testo, "un canale vero resta col suo nome"


def test_g2_un_canale_rinominato_col_file_rotto_si_riconosce_dall_id(sl):
    ""


    rotto = _rotto_con_id(sl.conv, "vecchio-nome.json", "CA")
    st = sl.download_incremental("t", [{"id": "CA", "name": "nuovo-nome"}], {})
    assert sl.chiesti == [], "la storia del canale non si richiede da capo"
    assert sorted(p.name for p in sl.conv.glob("*.json")) == ["vecchio-nome.json"]
    assert (sl.conv / "vecchio-nome.json").read_bytes() == rotto
    assert st["canali_illeggibili"] == [str(sl.conv / "vecchio-nome.json")]
    assert st["ferme"] == [{"tipo": "canale", "nome": "nuovo-nome", "perche": "file_illeggibile"}]


def test_g2_il_canale_rinominato_anche_coi_fili_in_parallelo(sl):
    _rotto_con_id(sl.conv, "vecchio-nome.json", "CA")
    canali = [{"id": "CA", "name": "nuovo-nome"}, {"id": "CP", "name": "progetto"}]
    st = sl.download_incremental("t", canali, {}, workers=2)
    assert [c for c, _ in sl.chiesti] == ["CP"]
    assert st["ferme"] == [{"tipo": "canale", "nome": "nuovo-nome", "perche": "file_illeggibile"}]


def test_g2_un_canale_col_file_buono_non_si_ferma_per_un_vecchio_file_rotto_col_suo_id(sl):
    ""

    _rotto_con_id(sl.conv, "vecchio-nome.json", "CA")
    (sl.conv / "nuovo-nome.json").write_text(
        json.dumps({"channel": "nuovo-nome", "channel_id": "CA", "messages": []})
    )
    st = sl.download_incremental("t", [{"id": "CA", "name": "nuovo-nome"}], {})
    assert [c for c, _ in sl.chiesti] == ["CA"]
    assert st["ferme"] == [
        {"tipo": "file", "nome": "vecchio-nome", "perche": "file_illeggibile_senza_canale"}
    ]
