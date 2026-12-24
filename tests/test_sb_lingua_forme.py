""






from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools" / "secondbrain") not in sys.path:
    sys.path.append(str(ROOT / "tools" / "secondbrain"))

import sb_lingua_forme as F  # noqa: E402


def _una(testo: str, tipo: str) -> list:
    return [(f.chiave, f.it, f.en) for f in F.forme(testo, "python") if f.tipo == tipo]


def test_chiamate_coi_nomi_di_sb_lingua():
    testo = (
        "from sb_lingua import L, F as Fissa\n"
        "import sb_lingua as S\n"
        "a = L('Apri', 'Open')\n"
        'b = Fissa("registro", "log")\n'
        "c = S.L(f'{n} file', f'{n} files')\n"
        "d = x.L('non', 'conta')\n"
        "e = L('uno')\n"
    )
    assert _una(testo, "L") == [("", "'Apri'", "'Open'"), ("", "f'{n} file'", "f'{n} files'")]
    assert _una(testo, "F") == [("", '"registro"', '"log"')]

    assert F.forme("a = L('Apri', 'Open')\n", "python") == []


def test_tabella_coppie():
    testo = (
        "from sb_lingua import Coppie, scegli\n"
        "_STADI: Coppie = {\n"
        "    'l0': (('Scarica', 'Download'), ('Porta i dati.', 'Brings the data.')),\n"
        "    'l1': ('Pulisci', 'Clean'),\n"
        "    'n': 3,\n"
        "    'sotto': {'a': ('Uno', 'One')},\n"
        "}\n"
        "STADI = scegli(_STADI)\n"
        "ALTRA: dict = {'x': ('non', 'conta')}\n"
    )
    assert _una(testo, "coppie") == [
        ("_STADI[l0][0]", "'Scarica'", "'Download'"),
        ("_STADI[l0][1]", "'Porta i dati.'", "'Brings the data.'"),
        ("_STADI[l1]", "'Pulisci'", "'Clean'"),
        ("_STADI[sotto][a]", "'Uno'", "'One'"),
    ]


def test_gemelli():
    testo = (
        "APP_IT = {'nome': 'Nome', 'aiuto': 'Aiuto', 'solo': 'x'}\n"
        "APP_EN = {'nome': 'Name', 'aiuto': 'Help'}\n"
        "_IT_SEZIONE = 'Sezione'\n"
        "_EN_SEZIONE = 'Section'\n"
        "MESI_IT = ('gennaio', 'febbraio')\n"
        "MESI_EN = ('January', 'February')\n"
        "SOLO_IT = 'nessun gemello'\n"
    )
    assert _una(testo, "gemello") == [
        ("APP_IT[nome]", "'Nome'", "'Name'"),
        ("APP_IT[aiuto]", "'Aiuto'", "'Help'"),
        ("_IT_SEZIONE", "'Sezione'", "'Section'"),
        ("MESI_IT[0]", "'gennaio'", "'January'"),
        ("MESI_IT[1]", "'febbraio'", "'February'"),
    ]


def test_blocchi():
    testo = (
        "import os as _os\n"
        "from sb_lingua import EN\n"
        "STADI = {'l0': ('Scarica', 'Porta'), 'l1': 'Pulisci'}\n"
        "TITOLO = 'Pagina'\n"
        "VOCI = {'a': 'Uno', 'b': 'Due'}\n"
        "if _os.environ.get('SB_LINGUA', 'it') == 'en':\n"
        "    STADI = {**STADI, 'l0': ('Download', 'Brings')}\n"
        "    TITOLO = 'Page'\n"
        "    VOCI['b'] = 'Two'\n"
        "    VOCI.update({'a': 'One'})\n"
        "if not EN:\n"
        "    ALTRO = 'Italiano'\n"
        "else:\n"
        "    ALTRO = 'English'\n"
    )
    assert _una(testo, "blocco") == [
        ("STADI[l0][0]", "'Scarica'", "'Download'"),
        ("STADI[l0][1]", "'Porta'", "'Brings'"),
        ("TITOLO", "'Pagina'", "'Page'"),
        ("VOCI[a]", "'Uno'", "'One'"),
        ("VOCI[b]", "'Due'", "'Two'"),
        ("ALTRO", "'Italiano'", "'English'"),
    ]


def test_scelte():
    testo = (
        "import os\n"
        "from sb_lingua import inglese, lingua, L\n"
        "a = 'Apri' if os.environ.get('SB_LINGUA', 'it') != 'en' else 'Open'\n"
        "b = 'Close' if inglese() else 'Chiudi'\n"
        "c = 'Sì' if lingua() == 'it' else 'Yes'\n"
        "d = 'No' if L('it', 'en') == 'en' else 'Non'\n"
        "e = {'k': 'Voce'} if not inglese() else {'k': 'Item'}\n"
        "f = 'x' if altro else 'y'\n"
    )
    assert _una(testo, "scelta") == [
        ("", "'Apri'", "'Open'"),
        ("", "'Chiudi'", "'Close'"),
        ("", "'Sì'", "'Yes'"),
        ("", "'Non'", "'No'"),
        ("[k]", "'Voce'", "'Item'"),
    ]


def test_coppie_nei_dati():
    testo = (
        "frase = {'it': 'Fatto', 'en': 'Done'}\n"
        "lingue = {'it': 'Italiano', 'en': 'English', 'es': 'Espanol'}\n"
        "soglia = {'nome': 'Tempo', 'nome_en': 'Time', 'aiuto': 'Quanto', 'id': 3}\n"
    )
    assert _una(testo, "dati") == [("", "'Fatto'", "'Done'")]
    assert _una(testo, "campo") == [("nome", "'Tempo'", "'Time'")]


def test_swift_e_righe():
    testo = (
        '// L.l("commento", "comment")\n'
        'let a = L.l("Apri", "Open")\n'
        'let b = SecondBrain.L.l(\n    "Chiudi",\n    "Close",\n)\n'
        'let c = "L.l(\\"in stringa\\", \\"x\\")"\n'
    )
    trovate = F.forme(testo, "swift")
    assert [(f.riga, f.it, f.en) for f in trovate] == [
        (2, '"Apri"', '"Open"'),
        (3, '"Chiudi"', '"Close"'),
    ]
    for f in trovate:
        assert testo[f.it_da : f.it_a] == f.it and testo[f.en_da : f.en_a] == f.en


def test_le_definizioni_di_sb_lingua_stesso():
    ""

    testo = (
        "def L(it: str, en: str) -> str:\n    return it\n\n\n"
        "def F(it: str, en: str) -> str:\n    return it\n\n\n"
        "x = F('errore', 'error')\n"
    )
    assert _una(testo, "F") == [("", "'errore'", "'error'")]
    annidata = "def f():\n    def L(it, en):\n        return it\n\n    return L('a', 'b')\n"
    assert F.forme(annidata, "python") == []
    altri_argomenti = "def L(a, b):\n    return a\n\n\nx = L('a', 'b')\n"
    assert F.forme(altri_argomenti, "python") == []
    vero = (ROOT / "tools" / "secondbrain" / "sb_lingua.py").read_text(encoding="utf-8")
    assert [f.tipo for f in F.forme(vero, "python")] == ["F", "F"]


def test_le_frasi_della_riga_di_comando_sono_fisse(tmp_path, monkeypatch, capsys):
    ""

    import sb_lingua

    manca = tmp_path / "manca.py"
    rotto = tmp_path / "rotto.py"
    rotto.write_text("def (:\n", encoding="utf-8")
    monkeypatch.setenv("SB_LINGUA", "en")
    assert F.main([str(manca), str(rotto)]) == 1
    uscita = capsys.readouterr().out.splitlines()
    assert uscita == [
        f"{manca}: non si legge (FileNotFoundError)",
        f"{rotto}: il Python non si legge",
    ]
    monkeypatch.setattr(sb_lingua, "lingua_dell_edizione", lambda: "en")
    assert F.main([str(manca), str(rotto)]) == 1
    uscita = capsys.readouterr().out.splitlines()
    assert uscita == [
        f"{manca}: cannot be read (FileNotFoundError)",
        f"{rotto}: the Python code cannot be parsed",
    ]


def test_un_python_che_non_si_legge_e_altri_linguaggi():
    assert F.forme("def (:\n", "python") is None
    assert F.chiamate_l_python("x = '''\n") is None
    assert F.forme("qualunque", "markdown") == []
    assert F.linguaggio_di("a.py") == "python" and F.linguaggio_di("A.swift") == "swift"
    assert F.linguaggio_di("a.json") is None


def _python3_di_sistema() -> str | None:
    for candidato in ("/usr/bin/python3", shutil.which("python3")):
        if candidato and Path(candidato).exists():
            return candidato
    return None


@pytest.mark.skipif(_python3_di_sistema() is None, reason="nessun python3 di sistema")
def test_gira_col_python3_dei_ganci(tmp_path):
    ""
    esempio = tmp_path / "esempio.py"
    esempio.write_text(
        "from sb_lingua import L, Coppie\nT: Coppie = {'a': ('Uno', 'One')}\nx = L('Apri', 'Open')\n",
        encoding="utf-8",
    )
    p = subprocess.run(
        [
            _python3_di_sistema(),
            "-B",
            "-I",
            str(ROOT / "tools" / "secondbrain" / "sb_lingua_forme.py"),
            str(esempio),
        ],
        capture_output=True,
        text=True,
        timeout=60,
        env={"PATH": "/usr/bin:/bin", "HOME": str(tmp_path)},
    )
    assert p.returncode == 0, p.stdout + p.stderr
    assert p.stdout.strip().splitlines()[-1].endswith("2 forme L=1 coppie=1"), p.stdout
