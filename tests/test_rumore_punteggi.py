""







from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

_RADICE = Path(__file__).resolve().parents[1]
for _p in (_RADICE / "tools", _RADICE / "tools" / "cross-source"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import rumore  # noqa: E402


def _carica(nome: str, env: str, percorso: str):
    ""
    spec = importlib.util.spec_from_file_location(
        nome, Path(os.environ.get(env, _RADICE / percorso))
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


TIPI = {
    "persona.uno@esempio.example": "rapporto",
    "news@brand.example": "newsletter-commerciale",
    "venditore@startup.example": "a-freddo",
    "billing@fornitore.example": "rapporto",
}


@pytest.fixture()
def tabella(monkeypatch):
    monkeypatch.setattr(rumore, "tipi_mittenti", lambda percorso=None: TIPI)
    monkeypatch.setattr(rumore, "regolazioni", lambda: {"dubbi_contano": True, "massa_conta": True})
    return monkeypatch


@pytest.fixture()
def xs():
    return _carica("xs_l2_merge_rumore", "XS_MERGE_SCRIPT", "tools/cross-source/xs-l2-merge.py")


@pytest.fixture()
def pesi():
    return _carica(
        "rq_interaction_weights_rumore",
        "RQ_PESI_SCRIPT",
        "tools/cross-source/rq_interaction_weights.py",
    )


def test_un_rapporto_non_e_rumore_anche_col_dominio_in_lista(tabella, xs):
    assert "google.com" in xs.NOISE_DOMAINS
    assert not xs.is_noise("persona.uno@esempio.example"), "Alex le scrive: e' un rapporto"
    assert xs.is_noise("altro@google.com"), "chi non e' un rapporto resta preso dalla lista"


def test_il_rumore_calcolato_non_fa_persone_anche_fuori_dalle_liste(tabella, xs):
    assert xs.is_noise("news@brand.example")
    assert not xs.is_noise("venditore@startup.example"), "un dubbio resta una persona"


def test_i_domini_in_lista_valgono_per_dominio_non_per_pezzo(tabella, xs):
    assert xs.is_noise("x@mail.google.com")
    assert not xs.is_noise("mario@notgoogle.com")


def test_automatico_secondo_il_tipo_e_la_regolazione(tabella, xs):
    assert not xs.is_automated_email("billing@fornitore.example"), (
        "un rapporto non ha punteggio zero"
    )
    assert not xs.is_automated_email("venditore@startup.example")
    tabella.setattr(rumore, "regolazioni", lambda: {"dubbi_contano": False, "massa_conta": True})
    assert xs.is_automated_email("venditore@startup.example"), (
        "spenta la regolazione R1, il dubbio pesa zero"
    )


OWNER = {"titolare@ditta.example"}


def test_rq00_trova_owner_in_a_coi_nomi(tabella, pesi):
    tipo, peso = pesi.classify_email(
        from_addr='"Persona Uno" <persona.uno@esempio.example>',
        to_addr='"Titolare" <titolare@ditta.example>',
        cc=None,
        bcc=None,
        in_reply_to=None,
        body_text="Ciao, ti mando il preventivo che ci siamo detti al telefono stamattina.",
        own_emails=OWNER,
        tipi_mittenti=TIPI,
    )
    assert tipo == "direct_1to1" and peso == pytest.approx(1.0), (
        "prima era «in copia esterna», 0,02"
    )


def test_rq00_il_rumore_pesa_zero(tabella, pesi):
    tipo, peso = pesi.classify_email(
        from_addr="Brand <news@brand.example>",
        to_addr="titolare@ditta.example",
        cc=None,
        bcc=None,
        in_reply_to=None,
        body_text="Le offerte della settimana",
        own_emails=OWNER,
        tipi_mittenti=TIPI,
    )
    assert (tipo, peso) == ("rumore", 0.0)


def test_rq00_dubbi_e_massa_secondo_le_regolazioni(tabella, pesi):
    def classifica(da, corpo="Ciao, quando ci sentiamo per il progetto?", labels=None):
        return pesi.classify_email(
            from_addr=da,
            to_addr="titolare@ditta.example",
            cc=None,
            bcc=None,
            in_reply_to=None,
            body_text=corpo,
            own_emails=OWNER,
            tipi_mittenti=TIPI,
            labels=labels,
        )

    assert classifica("venditore@startup.example")[0] == "direct_1to1"
    assert classifica("billing@fornitore.example", labels="CATEGORY_PROMOTIONS")[0] == "direct_1to1"
    tabella.setattr(rumore, "regolazioni", lambda: {"dubbi_contano": False, "massa_conta": False})
    assert classifica("venditore@startup.example") == ("dubbio", 0.0)
    assert classifica("billing@fornitore.example", labels="CATEGORY_PROMOTIONS") == ("massa", 0.0)
    assert classifica("billing@fornitore.example")[0] == "direct_1to1", "la sua mail normale conta"


def test_rq00_il_sqi_non_azzera_un_rapporto(tabella, pesi):
    ""

    def classifica(da):
        return pesi.classify_email(
            from_addr=da,
            to_addr="titolare@ditta.example",
            cc=None,
            bcc=None,
            in_reply_to=None,
            body_text="Ciao, in allegato la fattura del mese come d'accordo.",
            own_emails=OWNER,
            tipi_mittenti=TIPI,
            sqi_noise_scores={"billing@fornitore.example": 0.9, "ignoto@lista.example": 0.9},
        )

    assert classifica("billing@fornitore.example")[0] == "direct_1to1"
    assert classifica("ignoto@lista.example")[0] == "newsletter_mailinglist", (
        "fuori dalla tabella il SQI decide"
    )


def test_rq_v4_non_blocca_i_rapporti_e_blocca_il_rumore(tabella):
    blocco = _carica(
        "rq_scoring_blocklist_rumore",
        "RQ_BLOCCO_SCRIPT",
        "tools/cross-source/rq_scoring_blocklist.py",
    )
    lista = {"email_prefixes": ["billing@"], "domain_blocklist": [], "name_blocklist": ["GitHub"]}
    assert not blocco.is_blocked("billing@fornitore.example", lista), (
        "Alex scrive a lui: e' un rapporto"
    )
    assert blocco.is_blocked("billing@altro.example", lista), (
        "chi non e' un rapporto resta preso dalla lista"
    )
    assert blocco.is_blocked("news@brand.example", lista)
    assert blocco.is_blocked("GitHub", lista), "la lista resta per i nomi"


def test_il_rumore_non_va_agli_step_a_pagamento(tabella):
    filtro = _carica(
        "xs_l3_email_filter_rumore", "XS_FILTRO_SCRIPT", "tools/cross-source/xs_l3_email_filter.py"
    )
    corpo = (
        "Partnership, nuovi prezzi e lancio del prodotto: contratto e preventivo per il cliente "
        * 3
    )
    tenute, conti = filtro.filter_emails(
        [
            {
                "from_addr": "Brand <news@brand.example>",
                "subject": "Partnership e prezzi",
                "body_text": corpo,
            },
            {
                "from_addr": "Persona <persona.uno@esempio.example>",
                "subject": "Contratto e preventivo",
                "body_text": corpo,
            },
        ]
    )
    assert [m["from_addr"] for m in tenute] == ["Persona <persona.uno@esempio.example>"]
    assert conti["layer0_rumore"] == 1
