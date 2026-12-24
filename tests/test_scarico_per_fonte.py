""






from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "secondbrain"))
sys.path.insert(0, str(ROOT / "tools"))

import sb_pagina_run as SPR  # noqa: E402


def _av(**c):
    av = {
        "tipo": "giro",
        "fine": None,
        "passi": [
            {
                "id": "email",
                "sorgente": "email",
                "stato": "fatto",
                "durata_s": 10.0,
                "tentativi": 1,
            },
            {"id": "email-allegati", "sorgente": "email", "stato": "in_corso", "tentativi": 0},
            {"id": "slack", "sorgente": "slack", "stato": "fatto", "durata_s": 5.0, "tentativi": 1},
            {
                "id": "slack-dm",
                "sorgente": "slack",
                "stato": "fallito",
                "durata_s": 7.0,
                "tentativi": 3,
            },
            {"id": "gdrive", "sorgente": "gdrive", "stato": "da_fare", "tentativi": 0},
            {"id": "backup-kb", "stato": "da_fare", "tentativi": 0},
        ],
    }
    av.update(c)
    return av


def test_una_riga_per_fonte_coi_passi_dentro():
    righe = SPR.fonti_del_giro(_av())
    assert [r["id"] for r in righe] == ["email", "slack", "gdrive"]
    email, slack, drive = righe
    assert email["passi"] == ["email", "email-allegati"] and email["totale"] == 2
    assert email["stato"] == "in_corso" and email["corrente"] == "email-allegati"
    assert email["fatti"] == 1 and email["durata_s"] == 10.0

    assert slack["stato"] == "fallito" and slack["chiusi_bene"] == 1 and slack["tentativi"] == 3
    assert slack["durata_s"] == 12.0
    assert drive["stato"] == "da_fare" and drive["durata_s"] is None

    assert all(r["id"] != "backup-kb" for r in righe)


def test_la_fonte_a_meta_fra_due_passi_gira_ancora_e_a_run_finito_no():
    passi = [
        {"id": "email", "sorgente": "email", "stato": "fatto"},
        {"id": "email-allegati", "sorgente": "email", "stato": "da_fare"},
    ]
    assert SPR.fonti_del_giro(_av(passi=passi))[0]["stato"] == "in_corso"
    assert SPR.fonti_del_giro(_av(passi=passi, fine="fermato"))[0]["stato"] == "da_fare"


def test_tutti_saltati_dice_saltata_e_un_misto_chiuso_dice_fatta():
    salt = [
        {"id": "a", "sorgente": "x", "stato": "saltato_si_riprova"},
        {"id": "b", "sorgente": "x", "stato": "saltato_si_riprova"},
    ]
    assert SPR.fonti_del_giro(_av(passi=salt))[0]["stato"] == "saltato_si_riprova"
    misto = [
        {"id": "a", "sorgente": "x", "stato": "fatto"},
        {"id": "b", "sorgente": "x", "stato": "saltato_si_riprova"},
    ]
    assert SPR.fonti_del_giro(_av(passi=misto))[0]["stato"] == "fatto"


def test_senza_giro_nessuna_riga():
    assert SPR.fonti_del_giro(None) == []
    assert SPR.fonti_del_giro({"tipo": "run", "passi": []}) == []


FIGLIO = r"""
import importlib.util, json, sys
from pathlib import Path
ROOT, CARTELLA = Path(sys.argv[1]), Path(sys.argv[2])
for p in (ROOT / "tools", ROOT / "tools" / "cross-source", ROOT / "tools" / "secondbrain"):
    sys.path.insert(0, str(p))
spec = importlib.util.spec_from_file_location("sb_app_fonti_k", ROOT / "tools/secondbrain/sb-app.py")
mod = importlib.util.module_from_spec(spec)
sys.modules["sb_app_fonti_k"] = mod
spec.loader.exec_module(mod)
piano = [p.nome for p in mod.L0R.PIANO]
d = CARTELLA / "2026-12-02-app-full-run-225442"
(d / "log").mkdir(parents=True)
righe = ["02/12 22:54:42\tINIZIO\t%d passi\tpoi-ingest" % len(piano)]
for n in piano:
    righe.append("03/12 01:00:00\t%s\ttent.1\trc=0\t60s\t" % n)
righe.append("03/12 01:59:09\tbackup-kb\trc=0\tcopia.tar.gz")
righe.append("03/12 03:27:32\tingest\ttent.1\trc=0\t5302s\t")
righe.append("03/12 03:27:32\tFINE\tok")
(d / "esiti.tsv").write_text("\n".join(righe) + "\n", encoding="utf-8")
letto = mod._leggi_giro(d, None, True, "ingest")
print(json.dumps({
    "piano": [[p.nome, p.sorgente] for p in mod.L0R.PIANO],
    "passi": [p["id"] for p in letto["passi"]],
    "fonti": letto.get("fonti"),
    "denominatore": letto["denominatore"],
}))
"""


def test_il_motore_manda_le_righe_per_fonte_e_tiene_i_passi(tmp_path):
    vuota = tmp_path / "radice"
    vuota.mkdir()
    r = subprocess.run(
        [sys.executable, "-c", FIGLIO, str(ROOT), str(tmp_path)],
        capture_output=True,
        text=True,
        timeout=180,
        cwd=str(tmp_path),
        env={
            **os.environ,
            "SB_LINGUA": "en",
            "SBK_DATA_ROOT": str(vuota),
            "SBK_DATA": str(vuota),
            "SB_AVVISI_SECCO": "1",
        },
    )
    assert r.returncode == 0, "\n".join(
        x for x in r.stderr.splitlines()[-8:] if "environ(" not in x
    )
    out = json.loads(r.stdout.strip().splitlines()[-1])
    piano = out["piano"]
    sorgenti = list(dict.fromkeys(s for _, s in piano))

    assert out["passi"] == [n for n, _ in piano] + ["backup-kb", "ingest"]
    fonti = out["fonti"]
    assert fonti is not None, "il motore non manda le righe per fonte"
    assert [f["id"] for f in fonti] == sorgenti
    assert sum(f["totale"] for f in fonti) == len(piano)
    for f in fonti:
        assert f["passi"] == [n for n, s in piano if s == f["id"]]
        assert f["stato"] == "fatto" and f["fatti"] == f["totale"]
        assert f["nome"]

    assert out["denominatore"] == f"{len(fonti)} of {len(fonti)} sources"

    assert any(f["totale"] > 1 for f in fonti)
