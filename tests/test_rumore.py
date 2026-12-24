""







from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import rumore  # noqa: E402

OWNER = {"titolare@ditta.example"}
INTERNI = {"ditta.example"}
DISISCRIVITI = "Ciao, novità di ottobre. Se non vuoi più ricevere questa newsletter clicca qui per disiscriverti."


def _mail(
    da,
    a="titolare@ditta.example",
    *,
    labels="INBOX,CATEGORY_PERSONAL",
    corpo="ciao",
    thread="t1",
    cc="",
):
    return {
        "from_addr": da,
        "to_addr": a,
        "cc": cc,
        "bcc": "",
        "thread_id": thread,
        "labels": labels,
        "body_text": corpo,
        "date": pd.Timestamp("2026-10-01", tz="UTC"),
        "account": "ditta",
    }


def _tipi(mail, altrove=None, corrette=None) -> dict[str, str]:
    tab = rumore.tabella_mittenti(pd.DataFrame(mail), OWNER, INTERNI, altrove, corrette)
    return dict(zip(tab["indirizzo"], tab["tipo"], strict=True))


def test_gli_indirizzi_escono_dai_nomi():
    assert (
        rumore.addr_of('"Cognomeruma, Nomeruma" <Nomeruma.Cognomeruma@Studio.example>')
        == "nomeruma.cognomeruma@studio.example"
    )
    assert rumore.addrs_of('"Cognomeruma, Nomeruma" <a@x.example>, b@y.example') == [
        "a@x.example",
        "b@y.example",
    ]
    assert rumore.org_domain("mail.news.brand.co.uk") == "brand.co.uk"


def test_chi_ha_ricevuto_una_mail_di_owner_e_un_rapporto():
    mail = [
        _mail("Nomeruma <nomeruma@studio.example>"),
        _mail("Titolare <titolare@ditta.example>", a="nomeruma@studio.example", thread="t9"),
        _mail("nomeruma@studio.example", thread="t2"),
        _mail("nomeruma@studio.example", thread="t3"),
    ]
    assert _tipi(mail)["nomeruma@studio.example"] == "rapporto"


def test_le_categorie_di_gmail_fanno_il_tipo():
    mail = [
        *[_mail("news@brand.example", labels="INBOX,CATEGORY_PROMOTIONS") for _ in range(3)],
        *[_mail("alerts@app.example", labels="INBOX,CATEGORY_UPDATES") for _ in range(3)],
        *[_mail("amici@rete.example", labels="INBOX,CATEGORY_SOCIAL") for _ in range(3)],
        *[_mail("lista@forum.example", labels="INBOX,CATEGORY_FORUMS") for _ in range(3)],
    ]
    t = _tipi(mail)
    assert t["news@brand.example"] == "newsletter-commerciale"
    assert t["alerts@app.example"] == "notifica-servizio"
    assert t["amici@rete.example"] == "social"
    assert t["lista@forum.example"] == "liste-forum"


def test_la_disiscrizione_fa_newsletter_e_noreply_fa_notifica():
    mail = [
        _mail("ciao@marchio.example", corpo=DISISCRIVITI),
        _mail("no-reply@servizio.example"),
    ]
    t = _tipi(mail)
    assert t["ciao@marchio.example"] == "newsletter-commerciale"
    assert t["no-reply@servizio.example"] == "notifica-servizio"


def test_due_risposte_a_una_notifica_non_fanno_un_rapporto():
    mail = [
        *[
            _mail("noreply@banca.example", labels="INBOX,CATEGORY_UPDATES", thread=f"n{i}")
            for i in range(5)
        ],
        _mail("titolare@ditta.example", a="noreply@banca.example", thread="r1"),
    ]
    assert _tipi(mail)["noreply@banca.example"] == "notifica-servizio"


def test_ticket_e_firme_restano_sistemi_anche_se_rispondi():
    mail = [
        _mail("cliente@nomerumc.zendesk.com"),
        _mail("titolare@ditta.example", a="cliente@nomerumc.zendesk.com", thread="z"),
        _mail("titolare@ditta.example", a="cliente@nomerumc.zendesk.com", thread="z2"),
        _mail("titolare@ditta.example", a="cliente@nomerumc.zendesk.com", thread="z3"),
    ]
    assert _tipi(mail)["cliente@nomerumc.zendesk.com"] == "notifica-servizio"


def test_interni_e_caselle_di_ruolo_interne():
    t = _tipi([_mail("nomerumb@ditta.example"), _mail("info@ditta.example")])
    assert t["nomerumb@ditta.example"] == "interno"
    assert t["info@ditta.example"] == "interno-automatico"


def test_i_dubbi_a_freddo_in_copia_colleghi_e_altra_fonte():
    mail = [
        _mail("nomerumd@dominioruma.example"),
        _mail("terzo@altro.example", a="collega@ditta.example", cc="titolare@ditta.example"),
        _mail("collega@cliente.example"),
        _mail("titolare@ditta.example", a="capo@cliente.example", thread="c"),
        _mail("nomerume@persona.example"),
    ]
    t = _tipi(mail, altrove={"nomerume@persona.example"})
    assert t["nomerumd@dominioruma.example"] == "a-freddo"
    assert t["terzo@altro.example"] == "in-copia"
    assert t["collega@cliente.example"] == "collega-di-un-rapporto"
    assert t["nomerume@persona.example"] == "rapporto-altra-fonte"


def test_un_indirizzo_personale_e_una_persona_anche_se_gmail_lo_mette_in_forum():
    mail = [_mail("john.doe@gmail.com", labels="INBOX,CATEGORY_FORUMS") for _ in range(3)]
    assert _tipi(mail)["john.doe@gmail.com"] == "a-freddo"


def test_la_correzione_di_owner_vince_e_si_vede():
    tab = rumore.tabella_mittenti(
        pd.DataFrame([_mail("news@brand.example", labels="CATEGORY_PROMOTIONS")]),
        OWNER,
        INTERNI,
        corrette={"News@Brand.example": "rapporto"},
    )
    riga = tab.iloc[0]
    assert riga["tipo"] == "rapporto" and riga["tipo_calcolato"] == "newsletter-commerciale"
    assert bool(riga["corretto"])


def test_conta_nei_punteggi_rumore_mai_dubbi_dalla_regolazione(monkeypatch):
    tipi = {
        "n@b-com.example": "newsletter-commerciale",
        "f@s-io.example": "a-freddo",
        "a@s-it.example": "rapporto",
    }
    monkeypatch.setattr(rumore, "regolazioni", lambda: {"dubbi_contano": True})
    assert not rumore.conta_nei_punteggi("n@b-com.example", tipi)
    assert rumore.conta_nei_punteggi("f@s-io.example", tipi) and rumore.conta_nei_punteggi(
        "a@s-it.example", tipi
    )
    assert rumore.conta_nei_punteggi("sconosciuto@x.example", tipi), (
        "chi non e' nella tabella conta come prima"
    )
    monkeypatch.setattr(rumore, "regolazioni", lambda: {"dubbi_contano": False})
    assert not rumore.conta_nei_punteggi("f@s-io.example", tipi)
    assert rumore.e_rumore("N@B-com.example", tipi) and rumore.e_rapporto("a@s-it.example", tipi)


def test_la_tabella_si_legge_una_volta_e_si_rilegge_se_cambia(tmp_path):
    p = tmp_path / "mittenti-posta.parquet"
    pd.DataFrame([{"indirizzo": "a@b-it.example", "tipo": "social"}]).to_parquet(p)
    assert rumore.tipi_mittenti(p) == {"a@b-it.example": "social"}
    import os

    pd.DataFrame([{"indirizzo": "a@b-it.example", "tipo": "rapporto"}]).to_parquet(p)
    os.utime(p, ns=(p.stat().st_atime_ns, p.stat().st_mtime_ns + 1_000_000))
    assert rumore.tipi_mittenti(p) == {"a@b-it.example": "rapporto"}
    assert rumore.tipi_mittenti(tmp_path / "manca.parquet") == {}


def test_un_messaggio_di_massa():
    assert rumore.di_massa("INBOX,CATEGORY_PROMOTIONS", "")
    assert rumore.di_massa("INBOX", DISISCRIVITI)
    assert not rumore.di_massa("INBOX,CATEGORY_PERSONAL", "ci vediamo domani")


@pytest.mark.parametrize(
    ("argomenti", "atteso"),
    [
        ({"membri": 958, "messaggi": 63810, "tuoi": 29, "mesi_dall_ultimo_tuo": 70}, "rumore"),
        (
            {
                "membri": 35,
                "messaggi": 3005,
                "tuoi": 11,
                "mesi_dall_ultimo_tuo": 2,
                "silenziato": True,
            },
            "rumore",
        ),
        (
            {
                "membri": 4,
                "messaggi": 10,
                "tuoi": 0,
                "mesi_dall_ultimo_tuo": None,
                "speciale": True,
            },
            "rumore",
        ),
        (
            {
                "membri": 117,
                "messaggi": 5000,
                "tuoi": 0,
                "mesi_dall_ultimo_tuo": None,
                "di_lavoro": True,
            },
            "dubbio",
        ),
        (
            {"membri": 12, "messaggi": 11375, "tuoi": 106, "mesi_dall_ultimo_tuo": 1},
            "conversazione",
        ),
        (
            {"membri": 62, "messaggi": 51022, "tuoi": 600, "mesi_dall_ultimo_tuo": 30},
            "conversazione",
        ),
    ],
)
def test_i_gruppi_whatsapp(argomenti, atteso):
    assert rumore.classifica_gruppo(**argomenti) == atteso





def _wa():
    import importlib.util

    radice = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "wa_l1_enrich_rumore", radice / "tools" / "whatsapp" / "wa-l1-enrich.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["wa_l1_enrich_rumore"] = mod
    spec.loader.exec_module(mod)
    return mod


def _chat(nome, file, membri, messaggi, tuoi, quando="2026-01-10"):
    from datetime import datetime

    t = datetime.fromisoformat(quando)
    persone = [f"Persona {i}" for i in range(membri)]
    msgs = [
        {"sender": persone[i % membri], "timestamp": t, "text": "x"} for i in range(messaggi - tuoi)
    ]
    msgs += [{"sender": "Persona Titolare", "timestamp": t, "text": "y"} for _ in range(tuoi)]
    return {
        "file_name": file,
        "chat_name": nome,
        "participants": persone,
        "is_group": True,
        "messages": msgs,
        "total_messages": len(msgs),
    }


def test_i_gruppi_della_lettura_whatsapp(monkeypatch):
    from datetime import datetime

    wa = _wa()
    monkeypatch.setattr(wa, "_marchi_di_lavoro", lambda: {"nomerumc"})
    monkeypatch.setattr(
        rumore,
        "correzioni",
        lambda: {"in_attesa": {"whatsapp": {"parenti.json": "domanda W2"}}},
    )
    chats = [
        _chat("Chatruma della citta", "chatruma.json", 300, 1000, 0, "2020-01-01"),
        _chat("Zii e cugini", "parenti.json", 60, 5000, 3, "2021-01-01"),
        _chat("Nomerumc parolaruma", "lavoro.json", 40, 800, 0, "2019-01-01"),
        _chat("Amici del esempio", "esempio.json", 12, 900, 200),
    ]
    df = wa.build_gruppi(chats, adesso=datetime(2026, 10, 19)).set_index("chiave")
    assert df.loc["chatruma.json", "tipo"] == "rumore"
    assert df.loc["parenti.json", "tipo"] == "dubbio", (
        "una domanda aperta al titolare tiene il gruppo fra i dubbi"
    )
    assert df.loc["lavoro.json", "tipo"] == "dubbio" and bool(df.loc["lavoro.json", "di_lavoro"])
    assert df.loc["esempio.json", "tipo"] == "conversazione"
    assert [c["tipo_gruppo"] for c in chats] == ["rumore", "dubbio", "dubbio", "conversazione"]


def test_le_foto_non_si_scelgono_dai_gruppi_rumore(monkeypatch, tmp_path):
    import importlib.util
    import json

    radice = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "wa_foto_rumore", radice / "tools" / "whatsapp" / "wa-l1-extract-photos.py"
    )
    foto = importlib.util.module_from_spec(spec)
    sys.modules["wa_foto_rumore"] = foto
    spec.loader.exec_module(foto)
    indice = tmp_path / "chats-index.json"
    indice.write_text(
        json.dumps(
            {
                "chats": [
                    {"sanitized_name": "spam-grosso", "message_count": 60000},
                    {"sanitized_name": "amici", "message_count": 900},
                ]
            }
        )
    )
    monkeypatch.setattr(foto, "CHATS_INDEX_FILE", indice)
    monkeypatch.setattr(rumore, "gruppi_rumore", lambda percorso=None: {"spam-grosso.json"})
    assert foto.load_top_chat_slugs(1) == ["amici"]


def test_l_intestazione_di_disiscrizione_vale_piu_del_testo():
    mail = [
        {**_mail("ciao@marchio.example"), "list_unsubscribe": "<mailto:esci@marchio.example>"}
        for _ in range(2)
    ]
    assert _tipi(mail)["ciao@marchio.example"] == "newsletter-commerciale"
    assert rumore.di_massa("INBOX", "ci vediamo", "<https://marchio.example/esci>")


def test_testi_ed_etichette_mancanti_non_fanno_cadere_la_regola():
    ""
    import math

    mail = [{**_mail("news@brand.example"), "body_text": math.nan, "labels": math.nan}]
    assert _tipi(mail)["news@brand.example"] in rumore.TIPI_RUMORE, (
        "senza categorie decide la parte locale"
    )
    assert not rumore.di_massa(math.nan, math.nan, math.nan)
