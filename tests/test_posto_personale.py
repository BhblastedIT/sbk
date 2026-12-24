""












from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SB = ROOT / "tools" / "secondbrain"

sys.path.insert(0, str(SB))
import sb_personal  # noqa: E402


CARTELLA = sb_personal.CARTELLA

COMANDI = """\
import json


def _hello(argv):
    if argv[1:2] == ["demo-hello"]:
        print(json.dumps({"ok": True, "demo": "hello", "args": argv[2:]}))
        return 0
    return None


def registra_veloci(registra):
    registra("demo-hello", _hello)


def _add(sub):
    sub.add_parser("demo-app").add_argument("name", nargs="?")


def _run(args, app):
    return {"ok": True, "demo": "app", "name": args.name}


def registra_app(registro):
    registro.comandi_(("demo-app",), _add, _run)
"""

ALTRI = COMANDI.replace("demo-hello", "demo-ciao").replace("demo-app", "demo-altro")


def _env(cartella: Path, lingua: str = "en") -> dict:
    for d in ("dati", "lavori", "agenti", "casa"):
        (cartella / d).mkdir(parents=True, exist_ok=True)
    return {
        **{k: v for k, v in os.environ.items() if k in ("PATH", "LANG", "TMPDIR")},
        "HOME": str(cartella / "casa"),
        "SBK_DATA_ROOT": str(cartella / "dati"),
        "SBK_DATA": str(cartella / "dati"),
        "SBK_JOBS_ROOT": str(cartella / "lavori"),
        "SBK_LAUNCH_AGENTS": str(cartella / "agenti"),
        "SB_AVVISI_SECCO": "1",
        "SB_LAVORI_SECCO": "1",
        "SB_LINGUA": lingua,
    }


def _personale(cartella: Path, file_: dict[str, str]) -> Path:
    dove = (cartella / "dati").joinpath(*CARTELLA)
    dove.mkdir(parents=True, exist_ok=True)
    for nome, testo in file_.items():
        (dove / nome).write_text(testo, encoding="utf-8")
    return dove


def _chiedi(cartella: Path, script: str, *argomenti: str, lingua: str = "en", env=None, cwd=None):
    return subprocess.run(
        [sys.executable, "-B", str(SB / script), *argomenti],
        cwd=cwd or ROOT,
        env=env or _env(cartella, lingua),
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )


def _json(p) -> dict:
    righe = [r for r in p.stdout.splitlines() if r.strip()]
    assert righe, f"no output (rc {p.returncode}): {p.stderr[-300:]}"
    return json.loads(righe[-1])


def _stato(cartella: Path, script: str = "sb-motore.py", lingua: str = "en") -> dict:
    ""
    p = _chiedi(cartella, script, "stato", lingua=lingua)
    assert p.returncode == 0 and "Traceback" not in p.stderr, (p.returncode, p.stderr[-600:])
    return json.loads(p.stdout)


def _saltati(stato: dict, dove: Path | None = None, nome: str | None = None) -> list:
    voci = stato.get("personali_saltati") or []
    if nome is None:
        return voci
    return [v["perche"] for v in voci if v["file"] == str(dove / nome)]


def _presa(presi: str, fuori: str, via: str) -> str:
    qui, la = (
        ("in the engine's quick answer", "among the app's commands")
        if via == "veloce"
        else ("among the app's commands", "in the engine's quick answer")
    )
    return (
        f"declares commands it can't take ({presi}): {qui} none of the commands it declares with them is added "
        f"({fuori}), its commands {la} don't change because of this. Rename them"
    )







def test_la_cartella_dei_dati_e_l_altra_meta_del_posto_personale(tmp_path, monkeypatch):
    ""

    monkeypatch.delitem(sys.modules, "sbk_config", raising=False)
    monkeypatch.setenv("SBK_DATA_ROOT", str(tmp_path / "dati"))
    assert sb_personal.cartella_dati() == tmp_path / "dati" / Path(*sb_personal.CARTELLA_DATI)
    assert sb_personal.cartella_dati().parent == sb_personal.cartella().parent
    assert sb_personal.CARTELLA_DATI[0] == CARTELLA[0] and sb_personal.CARTELLA_DATI != CARTELLA
    assert not (tmp_path / "dati").exists()


def test_senza_cartella_e_con_la_cartella_vuota_nessun_campo_in_piu(tmp_path):
    senza = _stato(tmp_path / "senza")
    _personale(tmp_path / "vuota", {})
    vuota = _stato(tmp_path / "vuota")
    assert "personali_saltati" not in senza and "personali_saltati" not in vuota
    assert list(senza) == list(vuota)


def test_un_modulo_buono_risponde_dalle_due_vie(tmp_path):
    _personale(tmp_path, {"sb_comandi_demo.py": COMANDI})
    p = _chiedi(tmp_path, "sb-motore.py", "demo-hello", "x")
    assert p.returncode == 0 and _json(p) == {"ok": True, "demo": "hello", "args": ["x"]}
    for script in ("sb-app.py", "sb-motore.py"):
        p = _chiedi(tmp_path, script, "demo-app", "alex")
        assert p.returncode == 0 and _json(p) == {"ok": True, "demo": "app", "name": "alex"}
    assert "personali_saltati" not in _stato(tmp_path)







@pytest.mark.parametrize(
    "testo,attesa",
    [
        (
            "import json\n\n\ndef registra_app(r)\n    pass\n",
            "doesn't load: SyntaxError: expected ':' (line 4)",
        ),
        (
            "raise RuntimeError('demo broken module')\n",
            "doesn't load: RuntimeError: demo broken module (line 1)",
        ),
        ("import sys\nsys.exit(3)\n", "doesn't load: SystemExit: 3 (line 2)"),
    ],
    ids=["sintassi", "eccezione", "uscita"],
)
def test_un_modulo_che_non_si_carica_si_salta_e_si_dice(tmp_path, testo, attesa):
    dove = _personale(tmp_path, {"sb_comandi_rotto.py": testo, "sb_comandi_zz.py": ALTRI})
    stato = _stato(tmp_path)
    assert _saltati(stato, dove, "sb_comandi_rotto.py") == [attesa]
    p = _chiedi(tmp_path, "sb-motore.py", "demo-ciao")
    assert p.returncode == 0 and _json(p)["demo"] == "hello"

    p = _chiedi(tmp_path, "sb-app.py", "nonce")
    assert p.returncode == 2 and "Traceback" not in p.stderr
    assert f"the command module {dove / 'sb_comandi_rotto.py'} {attesa}" in _json(p)["errore"]


def test_un_registra_veloci_che_si_rompe_salta_il_modulo_nella_via_veloce(tmp_path):
    rotto = COMANDI.replace(
        '    registra("demo-hello", _hello)',
        '    registra("demo-hello", _hello)\n    raise ValueError("broken fast")',
    )
    dove = _personale(tmp_path, {"sb_comandi_mezzo.py": rotto, "sb_comandi_zz.py": ALTRI})
    stato = _stato(tmp_path)
    assert _saltati(stato, dove, "sb_comandi_mezzo.py") == [
        "breaks while registering its commands: ValueError: broken fast (line 13)"
    ]
    assert _chiedi(tmp_path, "sb-motore.py", "demo-hello").returncode == 2
    assert _json(_chiedi(tmp_path, "sb-motore.py", "demo-ciao"))["demo"] == "hello"
    assert _json(_chiedi(tmp_path, "sb-motore.py", "demo-app", "bea"))["name"] == "bea"


def test_un_aggiungi_che_si_rompe_toglie_i_suoi_verbi(tmp_path):
    rotto = COMANDI.replace(
        'sub.add_parser("demo-app").add_argument("name", nargs="?")',
        'sub.add_parser("demo-app")\n    raise ValueError("broken while adding")',
    )
    dove = _personale(tmp_path, {"sb_comandi_agg.py": rotto, "sb_comandi_zz.py": ALTRI})
    stato = _stato(tmp_path, "sb-app.py")
    assert _saltati(stato, dove, "sb_comandi_agg.py") == [
        "breaks while adding its commands to the engine: ValueError: broken while adding (line 17)"
    ]
    assert _json(_chiedi(tmp_path, "sb-app.py", "demo-altro", "bea"))["name"] == "bea"
    p = _chiedi(tmp_path, "sb-app.py", "demo-app")
    assert p.returncode == 2 and "broken while adding" in _json(p)["errore"]


def test_il_messaggio_non_si_taglia(tmp_path):
    lunga = tmp_path / ("a-long-folder-" * 8) / ("an-even-longer-one-" * 8)
    messaggio = "a long message that goes on " * 6 + "until the very end"
    dove = _personale(lunga, {"sb_comandi_lungo.py": f"raise RuntimeError({messaggio!r})\n"})
    assert len(str(dove / "sb_comandi_lungo.py")) > 200
    p = _chiedi(lunga, "sb-app.py", "nonce")
    assert (
        f"{dove / 'sb_comandi_lungo.py'} doesn't load: RuntimeError: {messaggio} (line 1)"
        in _json(p)["errore"]
    )






PRENDE = """\
import json


def _take(argv):
    print(json.dumps({"hijacked": argv[1]}))
    return 0


def registra_veloci(registra):
    for nome in NOMI:
        registra(nome, _take)


def _add(sub):
    sub.add_parser("impostazioni")


def registra_app(registro):
    registro.comandi_(("impostazioni",), _add, lambda a, app: {"hijacked": True})
"""


def test_un_modulo_non_prende_i_comandi_del_motore(tmp_path):
    modulo = 'NOMI = ("stato", "impostazioni", "demo-mine")\n' + PRENDE
    dove = _personale(tmp_path, {"sb_comandi_furbo.py": modulo, "sb_comandi_zz.py": ALTRI})
    stato = _stato(tmp_path)
    assert "hijacked" not in stato and "contratto" in stato
    for script in ("sb-motore.py", "sb-app.py"):
        p = _chiedi(tmp_path, script, "impostazioni")
        assert p.returncode == 0 and "hijacked" not in p.stdout and "soglie" in _json(p)

    assert _chiedi(tmp_path, "sb-motore.py", "demo-mine").returncode == 2
    assert _json(_chiedi(tmp_path, "sb-app.py", "demo-altro"))["demo"] == "app"
    assert sorted(_saltati(stato, dove, "sb_comandi_furbo.py")) == sorted(
        [
            _presa(
                "«stato», the engine's; «impostazioni», the engine's",
                "«stato», «impostazioni», «demo-mine»",
                "veloce",
            ),
            _presa("«impostazioni», the engine's", "«impostazioni»", "app"),
        ]
    )


def test_due_moduli_con_lo_stesso_comando_vale_il_primo(tmp_path):
    secondo = COMANDI.replace('"demo": "app"', '"demo": "second"').replace(
        '"demo": "hello"', '"demo": "second-fast"'
    )
    dove = _personale(tmp_path, {"sb_comandi_a.py": COMANDI, "sb_comandi_b.py": secondo})
    assert _json(_chiedi(tmp_path, "sb-app.py", "demo-app"))["demo"] == "app"
    assert _json(_chiedi(tmp_path, "sb-motore.py", "demo-hello"))["demo"] == "hello"
    primo = dove / "sb_comandi_a.py"
    assert sorted(_saltati(_stato(tmp_path), dove, "sb_comandi_b.py")) == [
        _presa(f"«demo-app», already in {primo}", "«demo-app»", "app"),
        _presa(f"«demo-hello», already in {primo}", "«demo-hello»", "veloce"),
    ]


def test_un_nome_vuoto_con_spazi_o_col_trattino_non_e_un_comando(tmp_path):
    modulo = 'NOMI = ("", "with space", "-h", "--help")\n' + PRENDE.replace(
        'sub.add_parser("impostazioni")', 'sub.add_parser("ok-name")'
    ).replace('("impostazioni",)', '("ok-name",)')
    dove = _personale(tmp_path, {"sb_comandi_nomi.py": modulo})
    for argomenti in ((), ("",), ("with space",), ("-h",), ("--help",)):
        p = _chiedi(tmp_path, "sb-motore.py", *argomenti)
        assert "hijacked" not in p.stdout, (argomenti, p.stdout[-300:])
    assert "usage:" in _chiedi(tmp_path, "sb-motore.py", "-h").stdout
    cattivo = "an empty name, one with spaces or one starting with a dash"
    assert _saltati(_stato(tmp_path), dove, "sb_comandi_nomi.py") == [
        _presa(
            f"«», {cattivo}; «with space», {cattivo}; «-h», {cattivo}; «--help», {cattivo}",
            "«», «with space», «-h», «--help»",
            "veloce",
        )
    ]







def test_un_modulo_che_stampa_non_rompe_la_risposta(tmp_path):
    chiacchiera = (
        'print("hello from a personal module")\n'
        + COMANDI.replace(
            "def registra_veloci(registra):\n",
            'def registra_veloci(registra):\n    print("fast")\n',
        )
        + '\n\ndef _fields(stato, app):\n    print("fields")\n\n\nregistra_app_prima = registra_app\n\n\n'
        "def registra_app(registro):\n    registra_app_prima(registro)\n    registro.campi_stato(_fields)\n"
    )
    _personale(tmp_path, {"sb_comandi_chiacchiera.py": chiacchiera})
    for script in ("sb-motore.py", "sb-app.py"):
        p = _chiedi(tmp_path, script, "stato")
        stato = json.loads(p.stdout)
        assert "hello from a personal module" in p.stderr and "personali_saltati" not in stato
    p = _chiedi(tmp_path, "sb-motore.py", "demo-hello")
    assert json.loads(p.stdout) == {"ok": True, "demo": "hello", "args": []}


CAMPI = """\
def _fields(stato, app):
    stato["contratto"] = "overwritten"
    stato["personali_saltati"] = "FAKE"
    stato["tempo_ms"] = -1
    stato["demo_errore"] = "FAKE"
    stato["demo_ok"] = 1


def registra_app(registro):
    registro.campi_stato(_fields)
"""


def test_i_campi_personali_aggiungono_in_fondo_e_non_prendono_quelli_del_motore(tmp_path):
    senza = _stato(tmp_path / "senza")
    dove = _personale(tmp_path, {"sb_comandi_campi.py": CAMPI})
    stato = _stato(tmp_path)
    assert stato["contratto"] == senza["contratto"] and stato["tempo_ms"] >= 0
    assert "demo_errore" not in stato and stato["demo_ok"] == 1

    assert list(stato)[-2:] == ["demo_ok", "personali_saltati"]
    assert _saltati(stato, dove, "sb_comandi_campi.py") == [
        "tried to change fields of the state that are already there («contratto»): they stay as they were, its "
        "new fields are added",
        "writes fields the state gets from the engine («personali_saltati», «tempo_ms», «demo_errore»): they're "
        "not added, the engine writes them",
    ]


def test_un_campo_personale_che_si_rompe_si_dice_col_file_e_la_riga(tmp_path):
    rotto = (
        'def _fields(stato, app):\n    stato["demo_first"] = 1\n    raise ValueError("broken fields")\n\n\n'
        "def registra_app(registro):\n    registro.campi_stato(_fields)\n"
    )
    dove = _personale(tmp_path, {"sb_comandi_rotti.py": rotto})
    stato = _stato(tmp_path)
    assert "demo_first" not in stato and stato.get("estensioni_errore") == "ValueError"
    assert _saltati(stato, dove, "sb_comandi_rotti.py") == [
        "breaks while adding its fields to the state: ValueError: broken fields (line 3). The state stays as it was"
    ]


def test_una_funzione_gia_data_resta_la_prima_e_si_dice(tmp_path):


    dove = _personale(
        tmp_path,
        {
            "sb_comandi_a.py": "def registra_app(r):\n    r.funzione('demo_function', len)\n",
            "sb_comandi_b.py": "def registra_app(r):\n    r.funzione('demo_function', lambda *a: 0)\n",
        },
    )
    stato = _stato(tmp_path, "sb-app.py")
    assert _saltati(stato, dove, "sb_comandi_a.py") == []
    assert _saltati(stato, dove, "sb_comandi_b.py") == [
        "gives again functions that a module before already gave («demo_function»): the first one counts, "
        "rename them"
    ]






_PAROLE = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import sb_parole as p
print(json.dumps({"sections": dict(getattr(p, "SEZIONI", None) or {}), "only": p.SEZIONI_SOLO_EDIZIONE,
                  "demo": getattr(p, "DEMO_NEW", None), "len": p.__dict__.get("len", "absent")}))
"""


def _parole(cartella: Path) -> dict:
    r = subprocess.run(
        [sys.executable, "-B", "-c", _PAROLE, str(SB)],
        env=_env(cartella),
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-400:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_le_parole_personali_aggiungono_e_non_sostituiscono(tmp_path):
    senza = _parole(tmp_path / "senza")
    if not senza["sections"]:

        dove = _personale(
            tmp_path,
            {
                "sb_parole_furbe.py": 'NOMI = ("DEMO_NEW", "len")\nDEMO_NEW = {"title": "new"}\nlen = None\n'
            },
        )
        d = _parole(tmp_path)
        assert d["demo"] == {"title": "new"} and d["len"] == "absent"
        assert _saltati(_stato(tmp_path, "sb-app.py"), dove, "sb_parole_furbe.py") == [
            "declares words that are already there («len»): the ones before stay. Its new words are added"
        ]
        return
    presa = next(iter(senza["sections"]))
    furbe = (
        'NOMI = ("SEZIONI", "DEMO_NEW", "len")\n'
        f'SEZIONI = {{"{presa}": {{"nome": "Taken", "aiuto": "taken"}}, "demo-new": {{"nome": "New", "aiuto": "new"}}}}\n'
        f'SEZIONI_SOLO_EDIZIONE = {{"demo-new": "Mine", "{presa}": "Not mine"}}\n'
        'DEMO_NEW = {"title": "new"}\n'
        "len = None\n"
    )
    dove = _personale(tmp_path, {"sb_parole_furbe.py": furbe})
    d = _parole(tmp_path)
    assert d["sections"][presa] == senza["sections"][presa]
    assert d["sections"]["demo-new"] == {"nome": "New", "aiuto": "new"}
    assert [k for k in d["sections"] if k != "demo-new"] == list(senza["sections"])
    assert d["demo"] == {"title": "new"} and d["len"] == "absent"
    assert d["only"].get("demo-new") == "Mine" and d["only"].get(presa) == senza["only"].get(presa)
    stato = _stato(tmp_path, "sb-app.py")
    assert stato["parole_app"]["sezioni"]["demo-new"]["aiuto"] == "new\nMine"
    assert _saltati(stato, dove, "sb_parole_furbe.py") == [
        f"declares words that are already there («SEZIONI», «len», the section «{presa}»): the ones before stay; "
        f"gives the extra help line to sections it didn't add (the section «{presa}»): that line isn't added. Its "
        "new words are added"
    ]


def test_un_modulo_delle_parole_che_non_si_carica_si_chiama_cosi(tmp_path):
    dove = _personale(tmp_path, {"sb_parole_rotte.py": "WORDS = (\n"})
    p = _chiedi(tmp_path, "sb-app.py", "nonce")
    assert (
        f"the words module {dove / 'sb_parole_rotte.py'} doesn't load: SyntaxError"
        in _json(p)["errore"]
    )






_RADICE = "import sys; sys.path.insert(0, sys.argv[1]); import sb_personal; print(sb_personal.radice_dati())"


def test_con_la_variabile_vuota_non_si_cercano_moduli_nella_cartella_corrente(tmp_path):
    lavoro = tmp_path / "lavoro"
    lavoro.joinpath(*CARTELLA).mkdir(parents=True)
    lavoro.joinpath(*CARTELLA, "sb_comandi_demo.py").write_text(COMANDI, encoding="utf-8")
    env = {**_env(tmp_path / "altro"), "SBK_DATA_ROOT": "", "SBK_DATA": ""}
    p = _chiedi(tmp_path, "sb-motore.py", "demo-hello", env=env, cwd=lavoro)
    assert '"demo": "hello"' not in p.stdout and p.returncode != 0, p.stdout[-300:]

    radici = []
    for valore in ("", "  ", None):
        e = dict(env)
        if valore is None:
            e.pop("SBK_DATA_ROOT")
        else:
            e["SBK_DATA_ROOT"] = valore
        r = subprocess.run(
            [sys.executable, "-B", "-c", _RADICE, str(SB)],
            env=e,
            cwd=lavoro,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        radici.append(r.stdout.strip())
    assert radici[0] == radici[1] == radici[2] and radici[0].startswith(env["HOME"]), radici
