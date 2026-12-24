""






import sbk_resources as sr

GIB = 1024**3


def test_mac_di_agosto_ridà_la_scala_di_allora():
    s = sr._scala_compressore(int(94.4 * GIB))
    assert (s["ok"], s["ammissione"], s["avviso"], s["cedi"], s["critica"], s["muro"]) == (
        0.5,
        0.65,
        0.7,
        0.8,
        0.9,
        1.0,
    )


def test_mac_da_128_gb_arriva_al_75_e_non_oltre():
    s = sr._scala_compressore(192 * GIB)
    assert s["ammissione"] == 0.75
    assert s["avviso"] == 0.80 and s["cedi"] == 0.85 and s["critica"] == 0.90

    assert sr._scala_compressore(10_000 * GIB)["ammissione"] == 0.75


def test_il_margine_in_gb_non_scende_sotto_quello_di_agosto():
    for pool in (94.4 * GIB, 128 * GIB, 192 * GIB, 400 * GIB):
        s = sr._scala_compressore(int(pool))
        assert (1 - s["ammissione"]) * pool >= sr.MARGINE_AMMISSIONE_BYTES - GIB


def test_scala_ordinata_e_lettura_fallita_prudente():
    for pool in (None, 0, int(94.4 * GIB), 192 * GIB):
        s = sr._scala_compressore(pool)
        assert s["ok"] < s["ammissione"] < s["avviso"] < s["cedi"] < s["critica"] < s["muro"]
    assert sr._scala_compressore(None)["ammissione"] == 0.65


def test_il_margine_del_budget_resta_gli_stessi_gb_su_un_mac_piu_grande():
    ""


    agosto, nuovo = 48 * GIB, 128 * GIB
    for seg in (0.0, 0.45, 0.75, 0.90, 1.0):
        quota = min(0.60, sr.MARGIN_BASE + sr.MARGIN_SLOPE * seg)

        assert sr.margin_for(seg, agosto) == quota
        assert sr.margin_for(seg, 16 * GIB) == quota

        assert abs(sr.margin_for(seg, nuovo) * nuovo - quota * agosto) < 1
        assert abs(sr.margin_for(seg, 512 * GIB) * 512 * GIB - quota * agosto) < 1

    for ram in (agosto, nuovo):
        assert sr.margin_for(0.2, ram) < sr.margin_for(0.5, ram) < sr.margin_for(0.8, ram)

    assert round(sr.margin_for(0.448, nuovo) * nuovo / GIB, 1) == 10.2
