""






from __future__ import annotations

import importlib.util
import json
import os
import time

QUI = os.path.dirname(os.path.abspath(__file__))
MOTORE = os.path.join(os.path.dirname(QUI), "tools", "secondbrain", "sb_pagine.py")
MOTORE_VELOCE = os.path.join(os.path.dirname(QUI), "tools", "secondbrain", "sb-motore.py")


ORGANIZZAZIONI = {
    "organizations": [
        {"slug": "acme", "names": ["Acme", "Acme Labs"], "repos": ["acme-app"]},
        {
            "slug": "example-corp",
            "names": ["ExampleCorp", "Examplecorp", "Example Corp"],
            "repos": [],
        },
        {"slug": "alfa-beta", "names": ["Alfa", "Beta"], "repos": []},
        {"slug": "personal", "names": ["personal"], "repos": []},
        {"slug": "sbk", "names": ["SBK"], "repos": ["SBK"]},
        {"slug": "demo-holding", "names": ["Demo Holding"], "repos": []},
    ]
}



NOMI_PARTENZA_FINTI = {"example-corp": {"it": "Example Corp", "en": "Example Corp"}}


CASA = "/casa/demo"
DATI = f"{CASA}/.sbk-data"


def ambiente(cartella: str) -> dict:
    ""
    return {
        "SB_PAGINE_BASE": os.path.join(cartella, "pagine"),
        "SB_PAGINE_SCELTE": os.path.join(cartella, "scelte"),
        "SB_PAGINE_NOMI": os.path.join(cartella, "nomi-stato.json"),
        "SB_PAGINE_SNAPSHOT": os.path.join(cartella, "snapshot.json"),
        "SB_PAGINE_ORGANIZZAZIONI": os.path.join(cartella, "organizzazioni.json"),
    }


def prepara(cartella: str, organizzazioni: dict | None = ORGANIZZAZIONI) -> dict:
    env = ambiente(cartella)
    os.makedirs(env["SB_PAGINE_BASE"], exist_ok=True)
    if organizzazioni is not None:
        with open(env["SB_PAGINE_ORGANIZZAZIONI"], "w", encoding="utf-8") as fh:
            json.dump(organizzazioni, fh)
    with open(env["SB_PAGINE_SNAPSHOT"], "w", encoding="utf-8") as fh:
        json.dump(
            {
                "accounts": [
                    {
                        "id": "conto-uno",
                        "email": "persona.n1@esempio.example",
                        "label": "Account One",
                    },
                    {
                        "id": "conto-tre",
                        "email": "persona.n3@esempio.example",
                        "label": "Account Three",
                    },
                ]
            },
            fh,
        )
    with open(env["SB_PAGINE_NOMI"], "w", encoding="utf-8") as fh:
        json.dump({"sess-a": {"voluto": "Conversazione finta"}}, fh)
    return env


def carica(tmp_path, monkeypatch, organizzazioni: dict | None = ORGANIZZAZIONI):
    ""
    env = prepara(str(tmp_path), organizzazioni)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    spec = importlib.util.spec_from_file_location(f"sb_pagine_finte_{time.time_ns()}", MOTORE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    for slug, nomi in NOMI_PARTENZA_FINTI.items():
        m.NOMI_PARTENZA["organizzazioni"].setdefault(slug, nomi)
    return m


def riga(
    pid: str,
    titolo: str,
    quando: str = "2026-12-01T10:00:00Z",
    principale: str | None = None,
    cwd: str | None = None,
    sessione: str = "sess-x",
    account: str | None = "conto-uno",
    copia: str | None = None,
    versioni: list | None = None,
    **altro,
) -> dict:
    vers = versioni
    if vers is None:
        vers = [
            {
                "n": 1,
                "vid": f"{pid}-1",
                "quando": quando,
                "sessione": sessione,
                "cwd": cwd,
                "principale": principale,
                "files": {},
            }
        ]
    r = {
        "id": pid,
        "url": f"https://claude.ai/artifact/{pid}",
        "titolo": titolo,
        "account": account,
        "certezza": "certo" if account else "non_noto",
        "progetto": "",
        "sessione": sessione,
        "ultima": quando,
        "prima": quando,
        "n_versioni": len(vers),
        "versioni": vers,
        "solo_galleria": not vers,
    }
    if copia is not None:
        r["copia"] = copia
    r.update(altro)
    return r


def scrivi_registro(m, righe: list) -> None:
    os.makedirs(m.BASE, exist_ok=True)
    righe = sorted(righe, key=lambda r: r.get("ultima") or "", reverse=True)
    with open(m.REGISTRO, "w", encoding="utf-8") as fh:
        for r in righe:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def in_inglese(m, monkeypatch, si: bool = True) -> None:
    ""
    monkeypatch.setitem(m.L.__globals__, "EN", si)


def per_id(stato: dict) -> dict:
    return {p["id"]: p for p in stato["pagine"]}
