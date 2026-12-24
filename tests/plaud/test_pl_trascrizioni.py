""






from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from tools.plaud import pl_trascrizioni as tr

_SCARICATORE = Path(__file__).resolve().parents[2] / "tools/plaud/pl-l0-download.py"


def _reg(i: int, secondi: float = 600, **altro) -> dict:
    return {
        "id": f"r{i}",
        "filename": f"10-15 Riunione {i}",
        "date": "2026-10-15",
        "st": 1_792_065_600_000 + i * 1000,
        "duration_sec": secondi,
        "has_transcript": False,
        "is_trash": False,
        **altro,
    }


class FintoPlaud:
    ""

    def __init__(self, controlli=1, risposte=None, dettagli=None, errore_http_su=None):
        self.controlli = controlli
        self.risposte = risposte or {}
        self.dettagli = dettagli or {}
        self.errore_http_su = errore_http_su
        self.richieste: list[str] = []
        self.corpi: list[dict] = []
        self.dettagli_chiesti: list[str] = []

    def dettaglio(self, file_id):
        self.dettagli_chiesti.append(file_id)
        d = self.dettagli.get(file_id, {"content_list": [], "audio_deleted": False})
        if isinstance(d, list):

            d = d.pop(0) if len(d) > 1 else d[0]
        return d, json.dumps(d).encode()

    def richiesta(self, file_id, corpo):
        if file_id == self.errore_http_su:
            raise tr.ErroreHttp(429, "Too Many Requests")
        self.richieste.append(file_id)
        self.corpi.append(corpo)
        if file_id in self.risposte:
            return self.risposte[file_id]
        return {"status": 1 if self.richieste.count(file_id) >= self.controlli else 0}


@pytest.fixture
def posti(tmp_path):
    return tmp_path / "_trascrizioni.json", tmp_path / "_copie-dettagli"


def _gestisci(client, indice, posti, **kw):
    kw.setdefault("dormi", lambda _s: None)
    kw.setdefault("log", lambda _m: None)
    return tr.gestisci(client, indice, posti[0], posti[1], **kw)





def test_le_candidate_da_40_secondi_in_su_non_nel_cestino():
    indice = [
        _reg(1, 39.9),
        _reg(2, 40),
        _reg(3, 600, is_trash=True),
        _reg(4, 600, has_transcript=True),
        _reg(5, 3600),
    ]
    assert [r["id"] for r in tr.candidati(indice, {})] == ["r5", "r2"]


def test_da_tre_ore_in_su_non_si_chiede_intera():
    ""
    indice = [_reg(1, 3 * 3600 - 1), _reg(2, 3 * 3600), _reg(3, 4 * 3600)]
    assert [r["id"] for r in tr.candidati(indice, {})] == ["r1"]


def test_in_corso_e_pronte_non_si_richiedono():
    coda = {
        "r1": {"stato": tr.IN_CORSO},
        "r2": {"stato": tr.PRONTA},
        "r3": {"stato": tr.GIA_TRASCRITTA},
    }
    assert tr.candidati([_reg(1), _reg(2), _reg(3), _reg(4)], coda) == [_reg(4)]


def test_una_rifiutata_torna_dopo_un_giorno_e_fino_a_tre_volte():
    adesso = datetime(2026, 10, 19, 12, 0)
    ieri = (adesso - timedelta(hours=25)).isoformat()
    poco_fa = (adesso - timedelta(hours=2)).isoformat()
    coda = {
        "r1": {"stato": tr.RIFIUTATA, "tentativi": 1, "ultima_richiesta": ieri},
        "r2": {"stato": tr.RIFIUTATA, "tentativi": 1, "ultima_richiesta": poco_fa},
        "r3": {"stato": tr.RIFIUTATA, "tentativi": 3, "ultima_richiesta": ieri},
    }
    assert [r["id"] for r in tr.candidati([_reg(1), _reg(2), _reg(3)], coda, adesso=adesso)] == [
        "r1"
    ]





def test_il_corpo_e_quello_dell_app():
    corpo = tr.corpo_richiesta(2)
    assert corpo["is_reload"] == 0 and corpo["timezone"] == 2
    assert corpo["info"] == '{"language":"auto","diarization":1,"llm":"auto"}'
    assert json.loads(corpo["info"])["diarization"] == 1
    assert corpo["summ_type"] == "AUTO-SELECT" and corpo["support_mul_summ"] is True


def test_l_interpretazione_delle_risposte():
    assert tr.interpreta({"status": 1})[0] == tr.PRONTA
    assert tr.interpreta({"status": 0})[0] == tr.IN_CORSO
    assert tr.interpreta({"status": -111, "msg": "x"}) == (tr.RIFIUTATA, -111, "x")
    assert tr.interpreta({"status": -419})[0] == "token_scaduto"

    assert tr.interpreta({"status": -7, "msg": "transcript empty"})[0] == tr.VUOTA
    assert tr.interpreta({"status": -1800907})[0] == "canale_fermo"
    assert tr.interpreta({"status": -1800908})[0] == "canale_fermo"
    assert tr.interpreta({})[0] == "errore"

    assert tr.interpreta({"status": 0, "msg": "success"})[0] == tr.FINITA





def test_una_gia_trascritta_o_senza_audio_non_si_chiede(posti):
    client = FintoPlaud(
        dettagli={
            "r1": {"content_list": [{"data_type": "transaction", "data_link": "https://s3/x"}]},
            "r2": {"content_list": [], "audio_deleted": True},
        }
    )
    esito = _gestisci(client, [_reg(1), _reg(2)], posti)
    assert client.richieste == [] and esito["chieste"] == []
    coda = tr.leggi_coda(posti[0])
    assert coda["r1"]["stato"] == tr.GIA_TRASCRITTA and coda["r2"]["stato"] == tr.AUDIO_CANCELLATO


def test_un_dettaglio_con_note_si_copia_prima(posti):
    client = FintoPlaud(dettagli={"r1": {"content_list": [{"data_type": "note"}]}})
    _gestisci(client, [_reg(1)], posti)
    copie = list(posti[1].glob("r1-dettaglio-*.json"))
    assert (
        len(copie) == 1
        and json.loads(copie[0].read_text())["content_list"][0]["data_type"] == "note"
    )


def test_si_segue_fino_a_pronta_e_si_tiene_il_titolo_di_prima(posti):
    client = FintoPlaud(controlli=3)
    esito = _gestisci(client, [_reg(1)], posti)
    assert esito["pronte"] == ["r1"] and client.richieste == ["r1"] * 3
    voce = tr.leggi_coda(posti[0])["r1"]
    assert voce["stato"] == tr.PRONTA and voce["titolo_prima"] == "10-15 Riunione 1"
    assert voce["tentativi"] == 1 and voce["controlli"] == 3


def test_oltre_l_attesa_resta_in_corso_e_si_riprende_al_giro_dopo(posti):
    tempo = iter(range(0, 10_000, 100))
    client = FintoPlaud(controlli=5)
    esito = _gestisci(client, [_reg(1)], posti, attesa_max_s=150, orologio=lambda: next(tempo))
    assert esito["pronte"] == [] and esito["in_corso"] == ["r1"]

    esito = _gestisci(client, [_reg(1)], posti)
    assert esito["pronte"] == ["r1"] and esito["chieste"] == []


def test_la_coda_si_fonde(posti):
    tr.scrivi_coda(posti[0], {"vecchia": {"stato": tr.PRONTA, "titolo_prima": "x"}})
    _gestisci(FintoPlaud(), [_reg(1), _reg(2)], posti)
    assert set(tr.leggi_coda(posti[0])) == {"vecchia", "r1", "r2"}


def test_il_tetto_dei_minuti_e_quante_in_volo(posti):
    in_volo_max = []
    client = FintoPlaud(controlli=2)
    originale = client.richiesta

    def conta(file_id, corpo):
        in_volo_max.append(len({f for f in client.richieste if client.richieste.count(f) < 2}))
        return originale(file_id, corpo)

    client.richiesta = conta
    indice = [_reg(i, 600) for i in range(6)]
    esito = _gestisci(client, indice, posti, minuti_giorno=40, in_volo_max=2)

    assert len(esito["chieste"]) == 4 and len(esito["pronte"]) == 4
    assert max(in_volo_max) <= 2


def test_al_primo_errore_http_si_ferma_e_il_resto_resta(posti):
    client = FintoPlaud(errore_http_su="r2")
    indice = [_reg(1), _reg(2), _reg(3)]

    esito = _gestisci(client, indice, posti, in_volo_max=1)
    assert esito["fermato"].startswith("HTTP 429")
    assert client.richieste == ["r3"]
    assert "r1" not in tr.leggi_coda(posti[0])


def test_una_rifiutata_si_conta_e_non_ferma_le_altre(posti):
    client = FintoPlaud(risposte={"r2": {"status": -111, "msg": "rifiutata"}})
    esito = _gestisci(client, [_reg(1), _reg(2)], posti)
    assert esito["rifiutate"] == ["r2"] and esito["pronte"] == ["r1"]
    assert tr.leggi_coda(posti[0])["r2"]["codice"] == -111


def test_un_accesso_scaduto_ferma(posti):
    client = FintoPlaud(risposte={"r2": {"status": -419}})
    esito = _gestisci(client, [_reg(1), _reg(2)], posti, in_volo_max=1)
    assert esito["fermato"] == "token_scaduto"


def test_la_prova_non_chiama_niente(posti):
    esito = _gestisci(None, [_reg(1, 600), _reg(2, 1200), _reg(3, 20)], posti, prova=True)
    assert esito["candidati"] == 2 and esito["minuti_candidati"] == 30
    assert not posti[0].exists()


def test_solo_le_registrazioni_scelte(posti):
    client = FintoPlaud()
    esito = _gestisci(client, [_reg(1), _reg(2), _reg(3)], posti, solo={"r2"})
    assert client.richieste == ["r2"] and esito["candidati"] == 1





@pytest.fixture
def dl(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("pl_l0_download_trascrizioni", _SCARICATORE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for nome, valore in {
        "OUTPUT_DIR": tmp_path,
        "INDEX_PATH": tmp_path / "_file_index.json",
        "VERSION_LEDGER_PATH": tmp_path / "_version_ledger.json",
        "COVERAGE_PATH": tmp_path / "_coverage.json",
        "DOPPIONI_DIR": tmp_path / "_doppioni",
        "CODA_TRASCRIZIONI_PATH": tmp_path / "_trascrizioni.json",
        "COPIE_DETTAGLI_DIR": tmp_path / "_copie-dettagli",
    }.items():
        monkeypatch.setattr(mod, nome, valore)
    monkeypatch.setattr(mod, "get_token_direct", lambda: "Bearer finto")

    monkeypatch.setattr(mod, "TRASCRIZIONI_PORTATE", True)
    monkeypatch.setattr(mod.time, "sleep", lambda _s: None)
    monkeypatch.setattr(tr.time, "sleep", lambda _s: None)
    mod.marche = []
    monkeypatch.setattr(mod, "mark_last_run", lambda nome: mod.marche.append(nome))
    monkeypatch.setattr(
        mod,
        "_impostazioni_plaud",
        lambda: {"trascrivi": True, "soglia_secondi": 40, "minuti_giorno": 1200},
    )
    return mod


def _elenco_finto(monkeypatch, dl, trascritta: set[str]):
    def api(path, timeout=30):

        assert path.startswith("/file-app/v4/recordings/all?"), path
        return {
            "status": 0,
            "data": {
                "items": [
                    {
                        "file_id": "of_r1",
                        "name": "10-15 Riunione",
                        "duration_ms": 600_000,
                        "created_at_show_ms": 1_792_065_600_000,
                        "file_transcription_status": 1 if "r1" in trascritta else None,
                        "version_ms": 2 if "r1" in trascritta else 1,
                    }
                ],
                "next_cursor": None,
            },
        }

    monkeypatch.setattr(dl, "api_get_direct", api)


def test_lo_scaricatore_chiede_e_scarica_nello_stesso_giro(dl, monkeypatch, tmp_path):
    trascritta: set[str] = set()
    _elenco_finto(monkeypatch, dl, trascritta)
    plaud = FintoPlaud(controlli=2)
    originale = plaud.richiesta

    def richiesta(file_id, corpo):
        risposta = originale(file_id, corpo)
        if risposta["status"] == 1:
            trascritta.add(file_id)
        return risposta

    plaud.richiesta = richiesta
    monkeypatch.setattr(dl, "_ClientePlaud", lambda: plaud)
    monkeypatch.setattr(
        dl,
        "fetch_transcript_direct",
        lambda fid: [{"speaker": "Speaker 1", "content": "ciao " * 40}],
    )
    dl.main(trascrivi=True)
    assert plaud.richieste == ["r1", "r1"]
    assert len(list(tmp_path.glob("2026-10-15_*.txt"))) == 1
    ricevuta = json.loads((tmp_path / "_coverage.json").read_text())
    assert ricevuta["trascrizioni_chieste"]["pronte"] == ["r1"]
    assert dl.marche == ["plaud"]


def test_la_prova_dello_scaricatore_non_chiama_e_non_scarica(dl, monkeypatch, tmp_path):
    _elenco_finto(monkeypatch, dl, set())
    monkeypatch.setattr(dl, "_ClientePlaud", lambda: pytest.fail("no call in a test"))
    dl.main(prova_trascrizioni=True)
    assert list(tmp_path.glob("*.txt")) == [] and dl.marche == []


def test_la_richiesta_si_presenta_come_il_browser(dl, monkeypatch):
    ""
    viste = []

    class Risposta:
        status = 200

        def read(self):
            return b'{"status": 0, "msg": "task processing"}'

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def apri(req, timeout=30):
        viste.append(req)
        return Risposta()

    monkeypatch.setattr(dl.urllib.request, "urlopen", apri)
    dl._DIRECT_TOKEN = "Bearer finto"
    risposta = dl._api_post_direct("/ai/transsumm/r1", {"is_reload": 0}, {"edit-from": "desktop"})
    assert risposta["status"] == 0
    assert viste[0].get_method() == "POST"
    assert viste[0].get_header("User-agent", "").startswith("Mozilla/5.0")
    assert viste[0].get_header("Content-type") == "application/json"


VOCE_PRONTA = {
    "content_list": [{"data_type": "transaction", "data_link": "https://s3/x", "task_status": 1}]
}
VOCE_FALLITA = {
    "content_list": [{"data_type": "transaction", "data_link": "", "task_status": -114}]
}


def test_finita_con_la_trascrizione_nel_dettaglio_e_pronta(posti):
    ""
    vuoto = {"content_list": [], "audio_deleted": False}
    client = FintoPlaud(
        risposte={"r1": {"status": 0, "msg": "success"}}, dettagli={"r1": [vuoto, VOCE_PRONTA]}
    )
    esito = _gestisci(client, [_reg(1)], posti)
    assert esito["pronte"] == ["r1"] and esito["fallite"] == []
    assert tr.leggi_coda(posti[0])["r1"]["stato"] == tr.PRONTA


def test_finita_con_la_trascrizione_fallita_non_si_aspetta_e_non_si_richiede(posti):
    vuoto = {"content_list": [], "audio_deleted": False}
    client = FintoPlaud(
        risposte={"r1": {"status": 0, "msg": "success"}}, dettagli={"r1": [vuoto, VOCE_FALLITA]}
    )
    esito = _gestisci(client, [_reg(1)], posti)
    assert esito["fallite"] == ["r1"] and esito["in_corso"] == []
    assert tr.leggi_coda(posti[0])["r1"]["stato"] == tr.FALLITA
    assert tr.candidati([_reg(1)], tr.leggi_coda(posti[0])) == []


def test_una_trascrizione_gia_fallita_su_plaud_non_si_richiede(posti):
    client = FintoPlaud(dettagli={"r1": VOCE_FALLITA})
    esito = _gestisci(client, [_reg(1)], posti)
    assert client.richieste == [] and esito["chieste"] == []
    assert tr.leggi_coda(posti[0])["r1"]["stato"] == tr.FALLITA


def test_una_registrazione_senza_parlato_non_si_riprova(posti):
    client = FintoPlaud(risposte={"r1": {"status": -7, "msg": "transcript empty"}})
    esito = _gestisci(client, [_reg(1)], posti)
    assert esito["rifiutate"] == ["r1"]
    domani = datetime.now() + timedelta(days=2)
    assert tr.candidati([_reg(1)], tr.leggi_coda(posti[0]), adesso=domani) == []
