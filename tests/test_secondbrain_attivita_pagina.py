""




import importlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")


@pytest.fixture
def pg(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_ATTIVITA_DIR", str(tmp_path / "attivita"))
    monkeypatch.setenv("SB_COSE_DIR", str(tmp_path / "cose"))
    monkeypatch.setenv("SB_COSE_ADESSO", "2026-11-20T10:00:00")
    monkeypatch.setenv("SB_FINTO_LEASE", "1")

    for k, v in {
        "SB_CALENDARI_DIR": tmp_path / "calendari",
        "SB_CALENDARI_MARCHE": tmp_path / "calendari" / "last-runs.json",
        "SB_CALENDARI_CASELLE": tmp_path / "calendari" / "accounts.json",
        "SB_CALENDARI_SCARICO": tmp_path / "non-esiste.py",
    }.items():
        monkeypatch.setenv(k, str(v))
    monkeypatch.setenv("SB_CALENDARI_PROPRI", "alex@example.com")
    monkeypatch.setenv("SB_CALENDARI_SINCRONO", "1")
    monkeypatch.delenv("SB_ATTIVITA_DA", raising=False)
    monkeypatch.syspath_prepend(str(RADICE / "tools/secondbrain"))

    for m in (
        "sb_attivita",
        "sb_cose",
        "sb_attivita_calendario",
        "sb_telefono",
        "sb_attivita_pagina",
    ):
        sys.modules.pop(m, None)
    return importlib.import_module("sb_attivita_pagina")


def test_dati_porta_la_regola_delle_urgenti_e_le_task(pg):
    import sb_attivita as A

    A.crea({"titolo": "Prova pagina", "priorita": 1, "scadenza": "2026-11-10"})
    d = pg.dati()
    assert d["urgenti"] == {"p1": True, "prima": 6, "dopo": 7}
    assert [t["t"] for t in d["task"]] == ["Prova pagina"]
    t = d["task"][0]
    assert t["p"] == 1 and t["d"] == "2026-11-10" and t["chiusa"] is False
    assert d["stati"], "gli stati servono ai filtri e alla bacheca"


def test_la_pagina_non_si_rompe_coi_dati(pg):
    d = {
        "quando": "2026-11-20T18:00",
        "stati": [],
        "urgenti": {"p1": True, "prima": 6, "dopo": 7},
        "task": [],
    }
    d["task"].append(
        {
            "id": "x",
            "t": "</script><b>",
            "p": 0,
            "s": "da_fare",
            "chiusa": False,
            "a": "",
            "d": None,
            "e": None,
            "es": "",
            "x": "",
            "c": "",
            "m": "",
            "ch": None,
            "u": None,
        }
    )
    html = pg.pagina(d)
    dentro = html.split('<script id="dati" type="application/json">', 1)[1].split("</script>", 1)[0]
    assert "</script" not in dentro and json.loads(dentro)["task"][0]["t"] == "</script><b>"


def test_niente_rosso_ne_arancio_sulle_scadenze(pg):
    css = pg.PAGINA.split("<style>", 1)[1].split("</style>", 1)[0]
    regole = {m.group(1).strip(): m.group(2) for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css)}
    for sel, corpo in regole.items():
        if ".sc" in sel:
            assert "--p0t" not in corpo and "--p1t" not in corpo, sel
            assert "#C8372D" not in corpo.upper() and "#D07A1E" not in corpo.upper(), sel
    assert "dataBreve" not in pg.PAGINA, (
        "la vecchia funzione scriveva «scaduta da» anche per «Cambiata»"
    )
    assert "${quando(t.m)}" in pg.PAGINA


def _date_js(pg) -> str:
    js = pg.PAGINA.split("// --- date: inizio", 1)[1].split("// --- date: fine", 1)[0]
    return js.split("\n", 1)[1]


@pytest.mark.skipif(NODE is None, reason="serve node per eseguire le funzioni della pagina")
def test_le_parole_delle_date_come_il_motore(pg, tmp_path):
    prove = r"""
const r = {
  oggi: breve('2026-11-20', false), domani: breve('2026-11-21', false), mar: breve('2026-11-24', false),
  lontana: breve('2026-12-05', false), ieri_davanti: breve('2026-11-19', true), fa: breve('2026-11-16', false),
  vecchia_davanti: breve('2026-09-01', true), anno: breve('2025-12-01', false), vuota: breve(null, false),
  dav: [davanti({p:0, d:'2026-09-01', chiusa:false}), davanti({p:2, d:'2026-09-01', chiusa:false}),
        davanti({p:2, d:'2026-11-15', chiusa:false}), davanti({p:2, d:'2026-11-10', chiusa:false}),
        davanti({p:1, d:null, chiusa:false}), davanti({p:0, d:'2026-11-19', chiusa:true})],
  cambiata: [quando('2026-11-16T10:00'), quando('2026-11-20T09:00'), quando('2026-11-19T23:59'), quando('2026-10-01T09:00'), quando('')],
  scadenza_html: scadenza({p:2, d:'2026-09-01', chiusa:false}),
};
console.log(JSON.stringify(r));
"""
    testa = "const oggi = new Date(2026, 10, 20);\nconst D = {urgenti: {p1: true, prima: 6, dopo: 7}};\n"
    file = tmp_path / "date.js"
    file.write_text(testa + _date_js(pg) + prove, encoding="utf-8")
    out = subprocess.run([NODE, str(file)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    r = json.loads(out.stdout)
    assert r["oggi"] == ["oggi", "oggi"]
    assert r["domani"] == ["domani", "vicina"]
    assert r["mar"] == ["mar 24", "vicina"]
    assert r["lontana"] == ["5 dic", "lontana"]
    assert r["ieri_davanti"] == ["ieri", "scaduta"]
    assert r["fa"] == ["4 giorni fa", "passata"]
    assert r["vecchia_davanti"] == ["1 set", "scaduta"]
    assert r["anno"] == ["1 dic 2025", "passata"]
    assert r["vuota"] == ["", "vuota"]
    assert r["dav"] == [True, False, True, False, True, False]
    assert r["cambiata"] == ["4 giorni fa", "oggi", "ieri", "1 ott", ""]
    assert all("scaduta" not in x for x in r["cambiata"])
    assert r["scadenza_html"] == '<span class="sc passata">1 set</span>'


@pytest.mark.skipif(NODE is None, reason="serve node per eseguire le funzioni della pagina")
def test_la_pagina_inglese_ha_le_stesse_date_con_le_sue_parole(pg, monkeypatch, tmp_path):
    ""

    monkeypatch.setenv("SB_LINGUA", "en")
    sys.modules.pop("sb_attivita_pagina", None)
    en = importlib.import_module("sb_attivita_pagina")
    assert '<html lang="en">' in en.PAGINA and '<html lang="it">' in pg.PAGINA
    prove = r"""
console.log(JSON.stringify([breve('2026-11-20', false), breve('2026-11-21', false), breve('2026-11-24', false),
  breve('2026-11-19', true), breve('2026-11-16', false), breve('2026-12-05', false), quando('2026-11-19T23:59')]));
"""
    testa = "const oggi = new Date(2026, 10, 20);\nconst D = {urgenti: {p1: true, prima: 6, dopo: 7}};\n"
    file = tmp_path / "date-en.js"
    file.write_text(testa + _date_js(en) + prove, encoding="utf-8")
    out = subprocess.run([NODE, str(file)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [
        ["today", "oggi"],
        ["tomorrow", "vicina"],
        ["Tue 24", "vicina"],
        ["yesterday", "scaduta"],
        ["4 days ago", "passata"],
        ["5 Dec", "lontana"],
        "yesterday",
    ]
