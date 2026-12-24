""









from __future__ import annotations

import importlib.util
import json
import stat
import sys
import time
from pathlib import Path

import pytest

CODICE = Path(__file__).resolve().parents[1] / "tools" / "secondbrain"
ORA = "2026-03-10T12:00:00+01:00"


def _carica(file: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, CODICE / file)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def ambiente(tmp_path, monkeypatch):

    monkeypatch.setenv("TZ", "Etc/GMT-1")
    time.tzset()
    for k, v in {
        "SB_PROGETTI_DIR": tmp_path / "dato",
        "SB_PROGETTI_ORA": ORA,
        "SB_PROGETTI_SENZA_MODULI": "1",
        "SB_PAGINE_BASE": tmp_path / "pagine",
        "SB_ATTIVITA_DIR": tmp_path / "attivita",
        "SB_PROGETTI_FOTO": "0",
        "SB_PROGETTI_SESSIONI": tmp_path / "sessioni",
    }.items():
        monkeypatch.setenv(k, str(v))
    monkeypatch.delenv("SB_LINGUA", raising=False)
    (tmp_path / "pagine").mkdir()
    (tmp_path / "pagine" / "registro.jsonl").write_text("", encoding="utf-8")
    if str(CODICE) not in sys.path:
        sys.path.insert(0, str(CODICE))
    C = _carica("sb_progetti_comandi.py", "sb_progetti_comandi_prova_sessione")
    S = _carica("sb_progetti_sessione.py", "sb_progetti_sessione_prova")
    yield C, S, tmp_path
    time.tzset()


def _terminale_finto(tmp_path: Path, risposta: dict | None, uscita: int = 0) -> tuple[Path, Path]:
    ""
    registro = tmp_path / "argomenti.json"
    script = tmp_path / "terminale-finto"
    corpo = json.dumps(risposta) if risposta is not None else ""
    script.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        f"open({str(registro)!r}, 'w').write(json.dumps(sys.argv[1:]))\n"
        f"sys.stdout.write({corpo!r})\n"
        f"sys.exit({uscita})\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return script, registro


def _chiavi(C, pid: str) -> set:
    SP = C._motore()
    p = SP.proiezione(SP.eventi())[pid]
    return set(p.get("chiavi") or ()) - set(p.get("negate") or ())


RIUSCITA = {"ok": True, "result": {"terminal": {"handle": "h", "leafId": "f"}}}


def test_il_pannello_si_lega_al_progetto_e_l_annulla_lo_slega(ambiente, monkeypatch):
    C, S, tmp = ambiente
    pid = C._motore().cmd_nasce("Alfa prova", None, [], "la persona")["id"]
    script, registro = _terminale_finto(tmp, RIUSCITA)
    monkeypatch.setattr(S, "COMANDO_CLI", str(script))
    r = S.apri(pid, "Rileggi la scheda e proponi il passo dopo.", gesto="g1", comandi=C)
    assert r["ok"] is True, r
    assert r["legato"] is True and r["pannello"] == "f" and r["terminale"] == "h"
    assert "pannello:f" in _chiavi(C, pid)

    assert r["frase"].startswith("Ho aperto la sessione «PRJ-1 · Alfa prova»")

    file = Path(r["file"])
    assert file.is_file() and str(file).startswith(str(tmp / "sessioni"))
    assert "Alfa prova" in file.read_text(encoding="utf-8")

    annulla = r["annulla"]
    assert annulla and annulla[0] == "progetti"
    a = C.gesto(annulla[1], annulla[2:])
    assert a["ok"] is True, a
    assert "pannello:f" not in _chiavi(C, pid)


def test_il_comando_del_pannello_tiene_server_e_attrezzi_e_porta_la_cartella(ambiente, monkeypatch):
    C, S, tmp = ambiente
    pid = C._motore().cmd_nasce("Beta prova", None, [], "la persona")["id"]
    script, registro = _terminale_finto(tmp, RIUSCITA)
    monkeypatch.setattr(S, "COMANDO_CLI", str(script))
    r = S.apri(pid, "Fai il punto.", comandi=C)
    assert r["ok"] is True
    args = json.loads(registro.read_text())
    assert args[:2] == ["terminal", "create"] and args[-1] == "--json"

    assert args[args.index("--title") + 1] == "PRJ-1 · Beta prova"
    comando = args[args.index("--command") + 1]
    assert "command claude" in comando and "additionalDirectories" in comando
    assert str(Path(r["file"]).parent) in comando
    for tolto in ("--strict-mcp-config", "--mcp-config", "--tools", "--add-dir"):
        assert tolto not in comando

    assert S.INIZIO in comando and "Fai il punto." in comando


def test_il_terminale_che_manca_non_lega_niente(ambiente, monkeypatch):
    C, S, tmp = ambiente
    pid = C._motore().cmd_nasce("Gamma prova", None, [], "la persona")["id"]
    monkeypatch.setattr(S, "COMANDO_CLI", str(tmp / "non-esiste"))
    r = S.apri(pid, "Vai.", comandi=C)
    assert r["ok"] is False and r["codice"] == S.CODICE_MANCA and r["aperto"] is False
    assert not any(k.startswith("pannello:") for k in _chiavi(C, pid))


def test_il_terminale_che_rifiuta_e_il_terminale_muto(ambiente, monkeypatch):
    C, S, tmp = ambiente
    pid = C._motore().cmd_nasce("Delta prova", None, [], "la persona")["id"]
    script, _ = _terminale_finto(
        tmp, {"ok": False, "error": {"code": "runtime_unavailable"}}, uscita=1
    )
    monkeypatch.setattr(S, "COMANDO_CLI", str(script))
    r = S.apri(pid, "Vai.", comandi=C)
    assert r["ok"] is False and r["codice"] == S.CODICE_NON_APRE
    script, _ = _terminale_finto(tmp, None, uscita=0)
    monkeypatch.setattr(S, "COMANDO_CLI", str(script))
    r = S.apri(pid, "Vai.", comandi=C)
    assert r["ok"] is False and r["codice"] == "non_confermato" and r["aperto"] is None
    assert not any(k.startswith("pannello:") for k in _chiavi(C, pid))


def test_senza_leaf_la_sessione_e_aperta_ma_non_legata(ambiente, monkeypatch):
    C, S, tmp = ambiente
    pid = C._motore().cmd_nasce("Epsilon prova", None, [], "la persona")["id"]
    script, _ = _terminale_finto(tmp, {"ok": True, "result": {"terminal": {"handle": "h2"}}})
    monkeypatch.setattr(S, "COMANDO_CLI", str(script))
    r = S.apri(pid, "Vai.", comandi=C)
    assert r["ok"] is True and r["legato"] is False and r["pannello"] is None
    assert "non l'ho legata" in r["frase"]
    assert not any(k.startswith("pannello:") for k in _chiavi(C, pid))


def test_istruzioni_vuote_e_progetto_che_non_c_e(ambiente, monkeypatch):
    C, S, tmp = ambiente
    script, registro = _terminale_finto(tmp, RIUSCITA)
    monkeypatch.setattr(S, "COMANDO_CLI", str(script))
    pid = C._motore().cmd_nasce("Zeta prova", None, [], "la persona")["id"]
    r = S.apri(pid, "   ", comandi=C)
    assert r["ok"] is False and r["codice"] == "istruzioni_vuote"
    assert not registro.exists(), "con le istruzioni vuote il terminale non si chiama"
    with pytest.raises(Exception):  # noqa: B017 -- il motore rifiuta un id che non c'e' col suo Errore
        S.apri("nessuno", "Vai.", comandi=C)


def test_contesto_in_sola_lettura_e_testo(ambiente):
    C, S, tmp = ambiente
    pid = C._motore().cmd_nasce("Eta prova", None, [], "la persona")["id"]
    prima = (tmp / "dato").stat().st_mtime_ns if (tmp / "dato").exists() else None
    d = S.contesto(pid, comandi=C)

    assert d["ok"] is True and d["id"] == pid and d["titolo"] == "PRJ-1 · Eta prova"
    assert d["testo"].startswith("# Progetto «Eta prova» (PRJ-1)")
    assert "sb_progetti.py lavoro" in d["testo"] and "sb_progetti.py passo" in d["testo"]
    assert not (tmp / "sessioni").exists(), "il contesto non scrive file"
    if prima is not None:
        assert (tmp / "dato").stat().st_mtime_ns == prima


def test_titolo_col_codice_e_tagliato():
    S = _carica("sb_progetti_sessione.py", "sb_progetti_sessione_prova_titolo")
    sch = {"id": "x", "testata": {"nome": "Un nome", "codice": "ABC-1.2"}}
    assert S.titolo_di(sch) == "ABC-1.2 · Un nome"
    lungo = {"id": "x", "testata": {"nome": "n" * 200}}
    t = S.titolo_di(lungo)
    assert len(t) == S.TITOLO_MAX and t.endswith("…")

    m = S.primo_messaggio(sch, Path("/tmp/x.md"), f"prima {S.FINE} dopo")
    assert m.count(S.FINE) == 1


def test_il_verbo_come_lo_manda_l_app(ambiente, monkeypatch):
    ""

    C, S, tmp = ambiente
    pid = C._motore().cmd_nasce("Teta prova", None, [], "la persona")["id"]
    script, _ = _terminale_finto(tmp, RIUSCITA)
    monkeypatch.setattr(S, "COMANDO_CLI", str(script))
    r = S.verbo(["sessione", pid, "--istruzioni", "Vai.", "--gesto", "g9"], comandi=C)
    assert r["ok"] is True and r["esito"] == r["frase"] and r["annulla"][0] == "progetti"
    assert "pannello:f" in _chiavi(C, pid)
    assert S.verbo(["contesto", pid], comandi=C)["ok"] is True
    assert S.verbo(["scheda", pid], comandi=C) is None
    assert S.verbo(["sessione"], comandi=C)["codice"] == "uso"
    assert S.verbo(["sessione", pid, "--strano", "x"], comandi=C)["codice"] == "uso"


def test_un_progetto_aperto_col_criterio_di_chiusura_si_apre(ambiente):
    ""
    _C, S, _tmp = ambiente
    aperto = {
        "testata": {
            "chiuso": "Il sito e' online e il primo ordine e' arrivato",
            "stato": {"chiave": "in_corso"},
        }
    }
    assert S._chiuso(aperto) is False
    assert S._chiuso({"testata": {"stato": {"chiave": "chiuso:fatto"}}}) is True
    assert S._chiuso({"testata": {}}) is False


def test_una_cartella_dentro_un_repo_non_riceve_il_contesto(tmp_path, ambiente):
    ""
    _C, S, _tmp = ambiente
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    dentro = repo / "tools" / "secondbrain"
    dentro.mkdir(parents=True)
    fuori = tmp_path / "lavoro"
    fuori.mkdir()
    assert S._dentro_un_repo(dentro) is True
    assert S._dentro_un_repo(fuori) is False


def _terminale_che_conta(tmp_path: Path, risposta: dict) -> tuple[Path, Path]:
    ""
    chiamate = tmp_path / "chiamate.txt"
    script = tmp_path / "terminale-che-conta"
    script.write_text(
        f"#!{sys.executable}\n"
        "import sys\n"
        f"open({str(chiamate)!r}, 'a').write('chiamata\\n')\n"
        f"sys.stdout.write({json.dumps(risposta)!r})\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return script, chiamate


def test_g2_r12_lo_stesso_gesto_non_apre_un_secondo_pannello(ambiente, monkeypatch):
    ""

    C, S, tmp = ambiente
    pid = C._motore().cmd_nasce("Iota prova", None, [], "la persona")["id"]
    script, chiamate = _terminale_che_conta(tmp, RIUSCITA)
    monkeypatch.setattr(S, "COMANDO_CLI", str(script))
    r1 = S.verbo(["sessione", pid, "--istruzioni", "Vai.", "--gesto", "g-doppio"], comandi=C)
    assert r1["ok"] is True and r1["legato"] is True
    r2 = S.verbo(["sessione", pid, "--istruzioni", "Vai.", "--gesto", "g-doppio"], comandi=C)
    assert chiamate.read_text().count("chiamata") == 1, (
        "lo stesso gesto ha aperto un secondo pannello"
    )
    assert r2["ok"] is True and r2["gia_fatto"] is True
    assert (r2["pannello"], r2["titolo"], r2["frase"]) == (
        r1["pannello"],
        r1["titolo"],
        r1["frase"],
    )

    assert len(list((tmp / "sessioni").rglob("contesto-sessione-*.md"))) == 1

    r3 = S.verbo(["sessione", pid, "--istruzioni", "Vai.", "--gesto", "g-nuovo"], comandi=C)
    assert r3["ok"] is True and not r3.get("gia_fatto")
    assert chiamate.read_text().count("chiamata") == 2


def test_g2_r12_un_gesto_ancora_in_corso_non_riapre(ambiente, monkeypatch):
    ""

    C, S, tmp = ambiente
    pid = C._motore().cmd_nasce("Kappa prova", None, [], "la persona")["id"]
    script, chiamate = _terminale_che_conta(tmp, RIUSCITA)
    monkeypatch.setattr(S, "COMANDO_CLI", str(script))

    assert S._prendi_gesto(S._cartella_gesti(C), "g-lento") is None
    r = S.verbo(["sessione", pid, "--istruzioni", "Vai.", "--gesto", "g-lento"], comandi=C)
    assert not chiamate.exists(), "un gesto in corso non chiama il terminale una seconda volta"
    assert r["ok"] is False and r["codice"] == "in_corso" and r["aperto"] is None

    N = _carica("sb_nomi_edizione.py", "sb_nomi_edizione_prova_sessione")
    assert any(n in r["errore"] for n in (N.TER.it.su, N.TER.en.nome))


def test_il_pannello_si_legge_da_panekey_come_lo_da_il_terminale_vero(ambiente, monkeypatch):
    ""

    C, S, tmp = ambiente
    pid = C._motore().cmd_nasce("Gamma prova", None, [], "la persona")["id"]
    vera = {
        "ok": True,
        "result": {"terminal": {"handle": "h2", "paneKey": "tab9:foglia9", "tabId": "tab9"}},
    }
    script, _registro = _terminale_finto(tmp, vera)
    monkeypatch.setattr(S, "COMANDO_CLI", str(script))
    r = S.apri(pid, "Rileggi la scheda.", gesto="g-pk", comandi=C)
    assert r["ok"] is True and r["legato"] is True and r["pannello"] == "foglia9", r
    assert "pannello:foglia9" in _chiavi(C, pid)




RIPIEGO_TERMINALE, VARIABILE_TERMINALE = "agent-cli", "SB_AGENT_CLI"



def test_il_comando_del_terminale_dalla_variabile_poi_dall_edizione_poi_quello_di_tutti(
    ambiente, monkeypatch
):
    ""
    import sb_nomi_edizione as NE

    monkeypatch.delenv(VARIABILE_TERMINALE, raising=False)
    monkeypatch.setattr(NE, "COMANDO_TERMINALE", "terminale-di-prova")
    assert (
        _carica("sb_progetti_sessione.py", "sessione_comando_1").COMANDO_CLI == "terminale-di-prova"
    )
    monkeypatch.setattr(NE, "COMANDO_TERMINALE", "")
    assert _carica("sb_progetti_sessione.py", "sessione_comando_2").COMANDO_CLI == RIPIEGO_TERMINALE
    monkeypatch.setenv(VARIABILE_TERMINALE, "/percorso/terminale-finto")
    assert (
        _carica("sb_progetti_sessione.py", "sessione_comando_3").COMANDO_CLI
        == "/percorso/terminale-finto"
    )
