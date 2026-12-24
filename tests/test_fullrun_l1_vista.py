""








from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tools", ROOT / "tools" / "secondbrain"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import sb_errori as E  # noqa: E402


PAROLE_SOLE = ("fintasrl", "visione", "registro", "holding")

CASELLE = ("mario-finto", "anna.finta", "luca_finto", "x@esempio.example")


def _cartelle(radice: Path) -> None:
    for n in PAROLE_SOLE[:2] + CASELLE[:2]:
        (radice / "emails" / n).mkdir(parents=True)
    (radice / "calendars" / CASELLE[2]).mkdir(parents=True)
    (radice / "calendars" / PAROLE_SOLE[3]).mkdir(parents=True)
    (radice / "emails" / "accounts.json").write_text(f'{{"{CASELLE[3]}": {{}}}}')


def test_una_parola_sola_resta_e_un_nome_con_la_forma_di_una_casella_si_toglie(
    tmp_path, monkeypatch
):
    _cartelle(tmp_path)
    monkeypatch.setenv("SBK_DATA_ROOT", str(tmp_path))
    s = E.senza_nomi_delle_caselle
    for p in PAROLE_SOLE:
        riga = f"20:00:00 ERROR il cliente {p} ha un errore nuovo del servizio"
        assert s(riga) == riga, s(riga)
    for c in CASELLE:
        dopo = s(f"20:00:00 ERROR qualcosa di nuovo su {c}, saltata")
        assert c not in dopo and "una casella" in dopo, dopo


    (tmp_path / "emails" / "extracted-attachments").mkdir()
    riga = "20:00:00 ERROR emails/extracted-attachments: 3 file illeggibili"
    assert s(riga) == riga, s(riga)


def test_una_parola_sola_si_toglie_nelle_posizioni_dei_print_che_le_regole_conoscono(
    tmp_path, monkeypatch
):
    ""
    _cartelle(tmp_path)
    monkeypatch.setenv("SBK_DATA_ROOT", str(tmp_path))
    s = E.senza_nomi_delle_caselle
    n = PAROLE_SOLE[0]
    for riga in (
        f"{n}: ERR HttpError <HttpError 403>",
        f"[{n}] righe: 10 -> 10 (+0) · errori=3",
        f"caselle con errori (niente marca): {n}",
        f"Auth failed for {n}: invalid_grant",
        f"  {n}: calendarList fallita (HttpError 403), l'account non scarica niente",
    ):
        assert n not in s(riga), (riga, s(riga))


def _stringhe_del_codice() -> list[str]:
    fuori = []
    for f in (
        ROOT / "tools" / "cross-source" / "xs-pipeline-run.py",
        ROOT / "tools" / "secondbrain" / "sb_errori.py",
        ROOT / "tools" / "secondbrain" / "sb-full.py",
        ROOT / "tools" / "guardia_scritture.py",
    ):
        for nodo in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if (
                isinstance(nodo, ast.Constant)
                and isinstance(nodo.value, str)
                and len(nodo.value) >= 8
            ):
                fuori.append(nodo.value)
    return fuori


def test_le_parole_del_codice_come_nomi_di_cartella_non_cambiano_nessuna_stringa_del_motore(
    tmp_path, monkeypatch
):
    ""

    stringhe = _stringhe_del_codice()
    parole = sorted(
        {w for t in stringhe for w in re.findall(r"(?<![\w@.-])[a-z]{5,}(?![\w@-])", t)}
    )[:400]
    assert len(parole) >= 100
    for w in parole:
        (tmp_path / "emails" / w).mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("SBK_DATA_ROOT", str(tmp_path))
    rx = E._nomi_delle_caselle()
    cambiate = [t for t in stringhe if rx and rx.search(t)]
    assert cambiate == [], cambiate[:5]
