""














from __future__ import annotations

import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parent.parent
for p in (RADICE / "tools", RADICE / "tools" / "cross-source"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import cooccorrenza as co  # noqa: E402


SOLO = "person_0000a001"
EGO = "person_0000a002"
PONTE = "person_0000a003"
TERZO = "person_0000a004"


def _sorgente(occorrenze) -> co.Sorgente:
    return co.Sorgente("prova", occorrenze, {})


@pytest.fixture
def grafo_del_caso_vero() -> co.Indice:
    ""







    occ = []
    for i in range(150):
        occ.append((EGO, f"ep_owner_{i}", co.Prova(f"ep_owner_{i}", "2026-01-01", "meeting", "spoke")))
    for i in range(4):
        occ.append((SOLO, f"ep_owner_{i}", co.Prova(f"ep_owner_{i}", "2026-01-01", "note", "spoke")))
    for i in range(20, 100):
        occ.append(
            (f"person_folla{i:03d}", f"ep_owner_{i}", co.Prova(f"ep_owner_{i}", None, "meeting", ""))
        )

    for i in range(3):
        occ.append((PONTE, f"ep_pt_{i}", co.Prova(f"ep_pt_{i}", "2026-02-02", "meeting", "spoke")))
    occ.append((SOLO, "ep_pt_0", co.Prova("ep_pt_0", "2026-02-02", "meeting", "spoke")))
    occ.append((TERZO, "ep_pt_1", co.Prova("ep_pt_1", "2026-02-02", "meeting", "spoke")))
    return co.Indice(_sorgente(occ))







def test_caso_vero_una_persona_ha_un_solo_vicino(grafo_del_caso_vero):
    v = grafo_del_caso_vero.vista(SOLO, cancelli=True)

    assert [a.chi for a in v.un_salto] == [EGO, PONTE]
    assert next(a.quanti for a in v.un_salto if a.chi == EGO) == 4


def test_caso_vero_il_ponte_generico_esce_dalle_prove(grafo_del_caso_vero):
    ""
    v = grafo_del_caso_vero.vista(SOLO, cancelli=True)
    assert EGO in v.ponti_scartati
    assert all(EGO not in [p.chi for p in d.ponti] for d in v.due_salti)

    assert not [d.chi for d in v.due_salti if d.chi.startswith("person_folla")]


def test_controllo_positivo_il_ponte_onesto_sopravvive(grafo_del_caso_vero):
    ""
    v = grafo_del_caso_vero.vista(SOLO, cancelli=True)
    assert [d.chi for d in v.due_salti] == [TERZO]
    assert [p.chi for p in v.due_salti[0].ponti] == [PONTE]
    assert v.due_salti[0].ponti[0].episodi_del_ponte == 3


def test_senza_cancelli_la_vista_diventa_falsa(grafo_del_caso_vero):
    ""
    con = grafo_del_caso_vero.vista(SOLO, cancelli=True)
    senza = grafo_del_caso_vero.vista(SOLO, cancelli=False)
    assert len(senza.due_salti) > 80
    assert len(con.due_salti) == 1
    assert len(senza.due_salti) > len(con.due_salti) * 80


def test_hub_ferma_il_secondo_salto(grafo_del_caso_vero):
    v = grafo_del_caso_vero.vista(EGO, cancelli=True)
    assert v.fermata_da is not None and "hub" in v.fermata_da
    assert v.due_salti == ()
    assert len(v.un_salto) >= co.CANCELLO_HUB


def test_un_salto_e_due_salti_sono_disgiunti(grafo_del_caso_vero):
    v = grafo_del_caso_vero.vista(SOLO, cancelli=False)
    assert not ({a.chi for a in v.un_salto} & {d.chi for d in v.due_salti})


def test_ogni_arco_porta_le_sue_prove(grafo_del_caso_vero):
    ""
    v = grafo_del_caso_vero.vista(SOLO, cancelli=True)
    arco = next(a for a in v.un_salto if a.chi == EGO)
    assert arco.prove and all(p.episodio.startswith("ep_") for p in arco.prove)
    assert arco.prove[0].quando == "2026-01-01"
    assert arco.prove[0].tipo == "meeting"







def test_ogni_arco_dichiara_di_essere_un_inferenza(grafo_del_caso_vero):
    v = grafo_del_caso_vero.vista(SOLO, cancelli=True)
    assert {a.origine for a in v.un_salto} == {co.ORIGINE_INFERENZA}


def test_la_vista_di_soli_archi_umani_non_esiste(grafo_del_caso_vero):
    ""
    with pytest.raises(co.VistaVuotaPerCostruzione):
        grafo_del_caso_vero.vista(SOLO, solo_atti_umani=True)


def test_esca_asimmetria_se_qualcuno_dichiara_una_sorgente_umana(monkeypatch, grafo_del_caso_vero):
    ""




    monkeypatch.setattr(co, "SORGENTI_ATTO_UMANO", frozenset({"finta"}))
    v = grafo_del_caso_vero.vista(SOLO, solo_atti_umani=True)
    assert v.chi == SOLO










CHIAVI_DEL_FILE = {"pairs_count", "warm_intros_count", "pairs", "warm_intros", "generated_at"}
CHIAVI_DELL_ARCO = {"person_a", "person_b", "strength", "signals"}


def test_la_vista_sa_emettere_la_forma_del_file(grafo_del_caso_vero):
    d = grafo_del_caso_vero.come_indice()
    assert set(d) >= CHIAVI_DEL_FILE
    assert d["pairs_count"] == len(d["pairs"])
    if d["pairs"]:
        assert set(d["pairs"][0]) >= CHIAVI_DELL_ARCO
        assert set(d["pairs"][0]["signals"][0]) == {"type", "count", "confidence"}


def test_esca_forma_una_chiave_rinominata_si_vede(grafo_del_caso_vero):
    ""
    d = grafo_del_caso_vero.come_indice()
    d.pop("pairs_count")
    assert not set(d) >= CHIAVI_DEL_FILE


def test_le_coppie_sono_quelle_di_build_meeting_pairs(grafo_del_caso_vero):
    ""
    from rq_third_party import _pair_key

    coppie = grafo_del_caso_vero.coppie()
    for a, b in coppie:
        assert (a, b) == _pair_key(a, b)
    assert coppie[(SOLO, EGO) if SOLO <= EGO else (EGO, SOLO)] == 4








RIGA = (
    '[{"email": "persona.n1@esempio.example", "status": "needsAction"}, '
    '{"email": "persona.n2@esempio.example", "status": "accepted"}]'
)


def test_il_parser_di_produzione_conia_nodi_che_non_esistono():
    fuori = co.attendees_produzione(RIGA)
    assert '[{"email": "persona.n1@esempio.example"' in fuori
    assert "persona.n1@esempio.example" not in fuori


def test_il_parser_corretto_da_le_persone():
    assert co.attendees_json(RIGA) == [
        "persona.n1@esempio.example",
        "persona.n2@esempio.example",
    ]


def test_gli_alias_di_owner_sono_spenti_di_default():
    ""
    riga = '[{"email": "titolare.sei@esempio.example"}, {"email": "persona.n2@esempio.example"}]'
    assert "titolare.sei@esempio.example" in co.attendees_json(riga)
    assert "titolare.sei@esempio.example" not in co.attendees_json_owner_completo(riga)


def test_il_ripiego_non_perde_la_riga_rotta():
    ""
    assert co.attendees_json('[{"email": "a@b-com.example"') == co.attendees_produzione(
        '[{"email": "a@b-com.example"'
    )







def test_le_soglie_sono_quelle_del_changelog_cosense():
    assert co.CANCELLO_HUB == 50
    assert co.CANCELLO_GENERICO == 100


def test_misura_dichiara_la_popolazione(grafo_del_caso_vero):
    m = co.misura(grafo_del_caso_vero)
    assert m["persone"].su == m["persone"].valore
    assert m["fermati_da_hub"].su == len(grafo_del_caso_vero.persone())
