""








import importlib.util
import json
import os
import time

import pytest

QUI = os.path.dirname(os.path.abspath(__file__))
MOTORE = os.path.join(os.path.dirname(QUI), "tools", "secondbrain", "sb_pagine.py")


@pytest.fixture
def pagine(tmp_path, monkeypatch):
    monkeypatch.setenv("SB_PAGINE_BASE", str(tmp_path / "pagine"))
    spec = importlib.util.spec_from_file_location(f"sb_pagine_incr_{time.time_ns()}", MOTORE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    progetti = tmp_path / "projects"
    progetti.mkdir()
    monkeypatch.setattr(m, "PROGETTI", str(progetti))

    for nome in (
        "LIVE_HISTORY",
        "LIVE_SESSIONS",
        "PANE_MAP",
        "NOMI",
        "PRESTITI",
        "PRESTITI_STORIA",
        "SNAPSHOT",
    ):
        monkeypatch.setattr(m, nome, str(tmp_path / f"{nome}.json"))
    monkeypatch.setattr(m, "LOG_SPOSTAMENTI", ())
    lanci = []

    class PopenFinto:
        def __init__(self, args, **kw):
            lanci.append(args)

    monkeypatch.setattr(m.subprocess, "Popen", PopenFinto)
    m.lanci = lanci
    m.progetti = progetti
    return m


def _riga(o: dict) -> str:

    return json.dumps(o, separators=(",", ":"), ensure_ascii=False) + "\n"


def _uso(uid: str, file_path: str, ts: str = "2026-11-02T09:00:00Z") -> str:
    return _riga(
        {
            "type": "assistant",
            "timestamp": ts,
            "sessionId": "s1",
            "cwd": "/Users/demo/Projects/SBK",
            "message": {
                "content": [
                    {
                        "type": "tool_use",
                        "id": uid,
                        "name": "Artifact",
                        "input": {"file_path": file_path},
                    }
                ]
            },
        }
    )


def _risposta(
    uid: str, file_path: str, pid: str, vid: str, ts: str = "2026-11-02T09:00:05Z"
) -> str:
    testo = (
        f"Published {file_path} at https://claude.ai/artifact/{pid} (Version 1, version id {vid})"
    )
    return _riga(
        {
            "type": "user",
            "timestamp": ts,
            "sessionId": "s1",
            "message": {"content": [{"type": "tool_result", "tool_use_id": uid, "content": testo}]},
        }
    )


def _chiacchiera(n: int) -> str:
    ""
    return "".join(
        _riga(
            {
                "type": "assistant",
                "message": {"content": [{"type": "text", "text": f"riga {i} " + "x" * 200}]},
            }
        )
        for i in range(n)
    )


def _ids(m) -> set:
    return {r["id"] for r in m._leggi_jsonl(m.REGISTRO)}


def _cache(m) -> dict:
    with open(m.SCANSIONE, encoding="utf-8") as fh:
        return json.load(fh)


def test_un_transcript_che_cresce_si_legge_solo_in_coda(pagine):
    f = pagine.progetti / "p1" / "s1.jsonl"
    f.parent.mkdir()
    f.write_text(
        _chiacchiera(50)
        + _uso("t1", "/x/a.html")
        + _risposta("t1", "/x/a.html", "PaginaA", "1793600000-aa")
    )
    out = pagine.ricostruisci(copie=False)
    assert _ids(pagine) == {"PaginaA"} and out["scansione"]["giro_intero"] is True
    prima = f.stat().st_size
    aggiunta = _uso("t2", "/x/b.html") + _risposta("t2", "/x/b.html", "PaginaB", "1793600100-bb")
    with f.open("a") as fh:
        fh.write(aggiunta)
    out = pagine.ricostruisci(copie=False)
    scan = out["scansione"]
    assert scan["giro_intero"] is False, "il giro intero è di pochi istanti fa"
    assert scan["byte_letti"] == len(aggiunta.encode()), "si legge solo la coda"
    assert scan["da_capo"] == 0
    assert _ids(pagine) == {"PaginaA", "PaginaB"}, "la pagina di prima resta"
    voce = _cache(pagine)[str(f)]
    assert voce[3] == f.stat().st_size > prima


def test_una_pubblicazione_a_cavallo_di_due_letture(pagine):
    ""
    f = pagine.progetti / "p1" / "s1.jsonl"
    f.parent.mkdir()
    f.write_text(_uso("t1", "/x/a.html"))
    pagine.ricostruisci(copie=False)
    assert _ids(pagine) == set()
    voce = _cache(pagine)[str(f)]
    assert "t1" in voce[5], "la chiamata senza risposta resta da parte"
    with f.open("a") as fh:
        fh.write(_risposta("t1", "/x/a.html", "PaginaA", "1793600000-aa"))
    out = pagine.ricostruisci(copie=False)
    assert out["scansione"]["byte_letti"] < f.stat().st_size
    assert _ids(pagine) == {"PaginaA"}
    assert len(_cache(pagine)[str(f)]) == 5, "risposta arrivata, niente più da parte"


def test_una_riga_a_meta_si_rilegge_intera(pagine):
    ""
    f = pagine.progetti / "p1" / "s1.jsonl"
    f.parent.mkdir()
    risposta = _risposta("t1", "/x/a.html", "PaginaA", "1793600000-aa")
    f.write_text(_uso("t1", "/x/a.html") + risposta[:40])
    pagine.ricostruisci(copie=False)
    assert _ids(pagine) == set()
    assert _cache(pagine)[str(f)][3] == len(_uso("t1", "/x/a.html").encode())
    with f.open("a") as fh:
        fh.write(risposta[40:])
    pagine.ricostruisci(copie=False)
    assert _ids(pagine) == {"PaginaA"}


def test_un_file_riscritto_si_rilegge_da_capo(pagine):
    f = pagine.progetti / "p1" / "s1.jsonl"
    f.parent.mkdir()
    f.write_text(
        _chiacchiera(20)
        + _uso("t1", "/x/a.html")
        + _risposta("t1", "/x/a.html", "PaginaA", "1793600000-aa")
    )
    pagine.ricostruisci(copie=False)
    f.write_text(_uso("t2", "/x/b.html") + _risposta("t2", "/x/b.html", "PaginaB", "1793600100-bb"))
    out = pagine.ricostruisci(copie=False)
    assert out["scansione"]["da_capo"] == 1
    assert _ids(pagine) == {"PaginaB"}, (
        "gli eventi della lettura di prima di un file riscritto si rifanno"
    )


def test_un_file_nuovo_in_una_cartella_nuova_si_trova_senza_giro_intero(pagine):
    (pagine.progetti / "p1").mkdir()
    (pagine.progetti / "p1" / "s1.jsonl").write_text(_chiacchiera(5))
    pagine.ricostruisci(copie=False)
    nuovo = pagine.progetti / "p1" / "s2" / "subagents" / "agent-a.jsonl"
    nuovo.parent.mkdir(parents=True)
    nuovo.write_text(
        _uso("t9", "/x/c.html") + _risposta("t9", "/x/c.html", "PaginaC", "1793600200-cc")
    )
    out = pagine.ricostruisci(copie=False)
    assert out["scansione"]["giro_intero"] is False
    assert _ids(pagine) == {"PaginaC"}


def test_un_file_fermo_da_giorni_si_guarda_nel_giro_intero(pagine):
    ""
    f = pagine.progetti / "p1" / "s1.jsonl"
    f.parent.mkdir()
    f.write_text(_chiacchiera(5))
    vecchio = time.time() - 5 * 86400
    os.utime(f, (vecchio, vecchio))
    pagine.ricostruisci(copie=False)
    with f.open("a") as fh:
        fh.write(_uso("t1", "/x/a.html") + _risposta("t1", "/x/a.html", "PaginaA", "1793600000-aa"))
    os.utime(f, (vecchio, vecchio))
    out = pagine.ricostruisci(copie=False)
    assert out["scansione"]["guardati"] == 0 and _ids(pagine) == set(), (
        "fermo da giorni, non si guarda"
    )
    nuovi, scan = pagine.scansiona(ora=time.time() + pagine.GIRO_INTERO_OGNI_SEC + 60)
    assert scan["conti"]["giro_intero"] is True
    assert {e["id"] for e in nuovi} == {"PaginaA"}


def test_le_voci_di_prima_si_migrano_senza_rileggere_tutto(pagine):
    ""

    f = pagine.progetti / "p1" / "s1.jsonl"
    f.parent.mkdir()
    f.write_text(
        _uso("t1", "/x/a.html")
        + _risposta("t1", "/x/a.html", "PaginaA", "1793600000-aa")
        + _chiacchiera(15000)
    )
    st = f.stat()
    assert st.st_size > pagine.CODA_MIGRAZIONE + 500_000
    os.makedirs(pagine.BASE, exist_ok=True)
    with open(pagine.SCANSIONE, "w") as fh:
        json.dump(
            {"_versione": pagine.VERSIONE_LETTORE, str(f): [st.st_size, st.st_mtime_ns, True]}, fh
        )
    with open(pagine.EVENTI, "w") as fh:
        e = pagine._eventi_dal_file(str(f))[0][0]
        fh.write(json.dumps(e) + "\n")
    aggiunta = _uso("t2", "/x/b.html") + _risposta("t2", "/x/b.html", "PaginaB", "1793600100-bb")
    with f.open("a") as fh:
        fh.write(aggiunta)
    out = pagine.ricostruisci(copie=False)
    scan = out["scansione"]
    assert scan["da_capo"] == 0
    assert scan["byte_letti"] <= pagine.CODA_MIGRAZIONE + len(aggiunta.encode())
    assert _ids(pagine) == {"PaginaA", "PaginaB"}
    assert out["eventi"] == 2


def test_aprire_la_sezione_non_ricostruisce_piu(pagine, capsys):
    ""
    assert pagine.main(["sb_pagine.py", "json"]) == 0
    assert pagine.lanci == []
    assert json.loads(capsys.readouterr().out)["ok"] is True
    assert pagine.main(["sb_pagine.py", "json", "--rileggi"]) == 0
    assert len(pagine.lanci) == 1 and pagine.lanci[0][2] == "ricostruisci-staccata"
