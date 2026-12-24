""

from __future__ import annotations

from tools.plaud import pl_lunghe as L

STDERR = """
[silencedetect @ 0x1] silence_start: 4990.5
[silencedetect @ 0x1] silence_end: 4993.0 | silence_duration: 2.5
[silencedetect @ 0x1] silence_start: 5100.0
[silencedetect @ 0x1] silence_end: 5140.0 | silence_duration: 40
[silencedetect @ 0x1] silence_start: 9000.0
[silencedetect @ 0x1] silence_end: 9002.0 | silence_duration: 2
"""


def test_silenzi():
    assert L.silenzi(STDERR) == [(4990.5, 4993.0), (5100.0, 5140.0), (9000.0, 9002.0)]


def test_tagli_a_meta_del_silenzio_piu_lungo_vicino():
    durata = 16786.0
    assert L.tagli(durata, [(8000.0, 8002.0), (8700.0, 8760.0), (12000.0, 12100.0)]) == [8730.0]
    assert L.tagli(durata, []) == [8393.0]
    assert L.tagli(9000.0, []) == []


def test_pezzi_sotto_170_minuti_con_sovrapposizione():
    durata = 50127.0
    cut = L.tagli(durata, [])
    pz = L.pezzi(durata, cut)
    assert len(pz) == 5 and pz[0]["da_s"] == 0 and pz[-1]["a_s"] == durata
    assert all(p["a_s"] - p["da_s"] <= L.PEZZO_MAX_S + L.SOVRAPPOSIZIONE_S for p in pz)
    assert pz[1]["da_s"] == round(cut[0] - L.SOVRAPPOSIZIONE_S, 2)


def test_seriale_e_nome():
    assert L.seriale("SERIALEFINTO0001", 1780950219220) == "SERIALEFINTO0001-1780950219220"
    assert L.nome_pezzo("Cena", 2, 3) == "Cena · part 2 of 3"


def test_registro_tiene_l_ultimo_stato(tmp_path):
    p = tmp_path / "r.jsonl"
    L.scrivi_registro({"orig_id": "o", "k": 1, "serial": "S-0", "stato": "intento"}, p)
    L.scrivi_registro(
        {"orig_id": "o", "k": 1, "serial": "S-0", "stato": "caricato", "file_id": "x"}, p
    )
    L.scrivi_registro({"orig_id": "altra", "k": 1, "serial": "S-0", "stato": "intento"}, p)
    r = L.leggi_registro(p)
    assert r["o:1"]["stato"] == "caricato" and r["o:1"]["file_id"] == "x"
    assert (
        r["altra:1"]["stato"] == "intento"
    )


def test_una_lunga_che_non_entra_non_ferma_le_piccole(monkeypatch):
    ""
    el = [
        {"id": "grande00x", "durata_min": 1322},
        {"id": "piccola1x", "durata_min": 229},
        {"id": "piccola2x", "durata_min": 194},
    ]
    caricate = []
    monkeypatch.setattr(L, "elenco", lambda: el)
    monkeypatch.setattr(L, "leggi_registro", lambda: {})
    monkeypatch.setattr(L, "GIA_TAGLIATE", set())
    monkeypatch.setattr(L, "carica", caricate.append)
    L.tutte(576)
    assert caricate == ["piccola1x", "piccola2x"]


def test_da_tagliare_anche_con_piu_voci_se_non_letta():
    ""
    una = {"id": "a", "durata_min": 200, "una_voce_sola": True}
    piu = {"id": "b", "durata_min": 274, "una_voce_sola": False}
    corta = {"id": "c", "durata_min": 170, "una_voce_sola": True}
    sost = {"id": "d", "durata_min": 300, "una_voce_sola": True, "sostituita_da": ["p1", "p2"]}
    assert L.da_tagliare(una, {"a"}) and L.da_tagliare(piu, set())
    assert (
        not L.da_tagliare(piu, {"b"})
        and not L.da_tagliare(corta, set())
        and not L.da_tagliare(sost, set())
    )


def test_le_lunghe_senza_trascrizione_entrano_nell_elenco():
    ""
    from tools.plaud import pl_lunghe as L

    indice = [
        {
            "id": "a",
            "duration_sec": 4 * 3600,
            "has_transcript": False,
            "date": "2026-11-26",
            "filename": "x",
        },
        {"id": "b", "duration_sec": 2 * 3600, "has_transcript": False},
        {"id": "c", "duration_sec": 4 * 3600, "has_transcript": True},
        {"id": "d", "duration_sec": 4 * 3600, "has_transcript": False, "is_trash": True},
        {"id": "e", "duration_sec": 4 * 3600, "has_transcript": False},
        {"id": "f", "duration_sec": 4 * 3600, "has_transcript": False},
    ]
    fuori = L.senza_trascrizione(indice, nel_quadro={"e"}, tagliate={"f"})
    assert [r["id"] for r in fuori] == ["a"]
    assert fuori[0]["durata_min"] == 240 and L.da_tagliare(fuori[0], set())


def test_pezzo_vuoto_dalla_risposta_di_plaud():
    ""
    from tools.plaud import pl_lunghe as L

    assert L.pezzo_vuoto({"status": -7, "msg": "transcript empty"})
    assert not L.pezzo_vuoto({"status": 0, "msg": "task processing"})
    assert not L.pezzo_vuoto({})
