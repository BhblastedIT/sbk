""







from __future__ import annotations

import copy
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
import requests

_RADICE = Path(__file__).resolve().parents[1]
SCRIPT = _RADICE / "tools" / "attio" / "at-l0-download.py"
_SPEC = importlib.util.spec_from_file_location("at_l0_download_audio", SCRIPT)
at = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(at)


PRINCIPALE = next(s for s in at.SPAZI if s.cartella == "attio")


LINK = "https://video.attio.com/call-recording/workspaces/w0/m0/r0.mp4?firma=SEGRETO-FINTO-123"
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"

pytestmark = pytest.mark.skipif(
    not (Path(FFMPEG).exists() and Path(FFPROBE).exists()), reason="ffmpeg is not there"
)


@pytest.fixture(scope="session")
def video_finto(tmp_path_factory) -> Path:
    ""
    p = tmp_path_factory.mktemp("video") / "finto.mp4"
    subprocess.run(
        [FFMPEG, "-nostdin", "-v", "error", "-y",
         "-f", "lavfi", "-i", "color=c=black:s=64x64:d=3",
         "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
         "-c:v", "mpeg4", "-c:a", "aac", "-shortest", str(p)],
        check=True,
    )
    return p


@pytest.fixture(autouse=True)
def spazio(tmp_path, monkeypatch):
    ""
    d = tmp_path / "attio"
    d.mkdir()
    monkeypatch.setattr(at, "ATTIO_DIR", d)
    monkeypatch.setattr(at.time, "sleep", lambda s: None)
    return d


def _seg(i: int, chi: str = "Persona Uno") -> dict:
    return {
        "speaker": {"name": chi},
        "speech": f"parola {i}",
        "start_time": float(i),
        "end_time": float(i) + 0.8,
    }


class Attio(at.AttioClient):
    ""

    def __init__(
        self, riunioni: dict[str, list[str]], singole: dict[str, dict], errore_in: set | None = None
    ):
        super().__init__("finta")
        self.riunioni = riunioni
        self.singole = singole
        self.errore_in = errore_in or set()
        self.chiamate: list[str] = []

    def _get(self, path, params=None):
        self.chiamate.append(path)
        if path.endswith("/transcript"):
            raise AssertionError("the /transcript path (deprecated) is no longer called")
        if path == "/meetings":
            return {"data": [self._riunione(m) for m in self.riunioni], "pagination": {}}
        m = re.fullmatch(r"/meetings/([^/]+)/call_recordings", path)
        if m:
            if m.group(1) in self.errore_in:
                raise requests.ConnectionError("finto")
            return {
                "data": [
                    {"id": {"call_recording_id": r}, "status": "completed",
                     "web_url": f"https://app.attio.com/prova/calls/{r}",
                     "created_at": f"2026-11-1{i}T10:00:00.000Z", "created_by_actor": {"type": "system"}}
                    for i, r in enumerate(self.riunioni.get(m.group(1), []))
                ],
                "pagination": {},
            }
        m = re.fullmatch(r"/meetings/([^/]+)/call_recordings/([^/]+)", path)
        if m:
            if m.group(2) not in self.singole:
                risposta = requests.Response()
                risposta.status_code = 404
                raise requests.HTTPError(response=risposta)
            return {"data": copy.deepcopy(self.singole[m.group(2)])}
        raise AssertionError(f"strada inattesa: {path}")

    @staticmethod
    def _riunione(mid: str) -> dict:
        return {
            "id": {"meeting_id": mid},
            "title": f"Riunione {mid}",
            "start": {"datetime": "2026-11-18T14:00:00Z", "timezone": "Europe/Rome"},
            "end": {"datetime": "2026-11-18T14:30:00Z"},
            "participants": [
                {"email_address": "uno@esempio.example", "name": "Persona Uno", "status": "accepted", "is_organizer": True},
                {"email_address": "due@esempio.example", "name": "Persona Due", "status": "declined", "is_organizer": False},
            ],
            "created_by_actor": {"type": "workspace-member", "id": "m1"},
        }


def _singola(n_seg: int, video: bool = True) -> dict:
    return {
        "status": "completed",
        "transcript": (
            {"segments": [_seg(i) for i in range(n_seg)], "raw_transcript": "x"} if n_seg else None
        ),
        "video_url": LINK if video else None,
        "web_url": "https://app.attio.com/prova/calls/x",
    }


class Rete:
    ""

    def __init__(self, video: Path, stato: int = 200):
        self.video, self.stato, self.chiamate = video, stato, 0

    def __call__(self, url, stream=False, timeout=None, **k):
        assert url == LINK and stream and "headers" not in k
        self.chiamate += 1
        rete = self

        class R:
            status_code = rete.stato

            def iter_content(self, n):
                with open(rete.video, "rb") as f:
                    while pezzo := f.read(1024):
                        yield pezzo

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        return R()


def _inventario(d: Path) -> dict[str, dict]:
    p = d / "call-recordings.parquet"
    return (
        {r["recording_id"]: r for r in pd.read_parquet(p).to_dict("records")} if p.exists() else {}
    )


def _scansione(cliente: Attio) -> None:
    riunioni = cliente.list_meetings()
    at.export_transcripts(cliente, riunioni, workers=1)


def _tutti_i_byte(radice: Path) -> bytes:
    return b"".join(p.read_bytes() for p in sorted(radice.rglob("*")) if p.is_file())





def test_p1_la_singola_da_il_testo_di_sempre_e_transcript_non_si_chiama(spazio):
    cliente = Attio({"m1": ["r1"]}, {"r1": _singola(3)})
    _scansione(cliente)
    d = json.loads((spazio / "transcripts" / "m1.json").read_text())
    assert d["segments"] == [
        {"speaker": "Persona Uno", "text": f"parola {i}", "start": float(i), "end": float(i) + 0.8}
        for i in range(3)
    ]
    assert d["raw_transcript"] == "\n".join(f"Persona Uno: parola {i}" for i in range(3))
    assert d["_status"] == "complete" and d["recording_id"] == "r1" and "video_url" not in d
    assert not any(c.endswith("/transcript") for c in cliente.chiamate)
    r = _inventario(spazio)["r1"]
    assert r["transcript_status"] == "complete" and r["n_segments"] == 3 and bool(r["in_attio"])


def test_p1_senza_testo_e_404_hanno_gli_stati_di_sempre(spazio):
    _scansione(Attio({"m1": ["r1", "r2"]}, {"r1": _singola(0)}))
    inv = _inventario(spazio)
    assert inv["r1"]["transcript_status"] == "empty_in_attio"
    assert inv["r2"]["transcript_status"] == "transcript_404"


def test_p8_i_partecipanti_di_prima_restano_e_si_aggiungono_nome_risposta_organizzatore(spazio):
    at.export_meetings(Attio({"m1": []}, {}))
    r = pd.read_parquet(spazio / "meetings.parquet").to_dict("records")[0]
    assert (
        r["participants"] == "uno@esempio.example|||due@esempio.example"
    )
    assert r["participant_count"] == 2
    pj = json.loads(r["participants_json"])
    assert pj == [
        {"email_address": "uno@esempio.example", "name": "Persona Uno", "status": "accepted", "is_organizer": True},
        {"email_address": "due@esempio.example", "name": "Persona Due", "status": "declined", "is_organizer": False},
    ]
    assert json.loads(r["created_by_actor"])["type"] == "workspace-member"
    assert r["start_timezone"] == "Europe/Rome"





def test_p3_l_audio_e_la_sola_traccia_copiata_senza_ricodificare(spazio, video_finto, monkeypatch):
    monkeypatch.setattr(at.requests, "get", Rete(video_finto))
    cliente = Attio({"m1": ["r1"]}, {"r1": _singola(3)})
    _scansione(cliente)
    ricevuta = at.export_audio(cliente)
    f = spazio / "audio" / "r1.m4a"
    assert f.exists()
    s = at._sonda(f)
    assert s["flussi"] == [("audio", "aac")] and 2.5 < s["durata"] < 3.5
    assert at._sonda(video_finto)["flussi"][1] == ("audio", "aac")
    assert list((spazio / "audio" / ".in-arrivo").iterdir()) == []
    r = _inventario(spazio)["r1"]
    assert (
        r["audio_stato"] == "sul_disco"
        and r["audio_file"] == "r1.m4a"
        and r["audio_codec"] == "aac"
    )
    assert r["audio_byte"] == f.stat().st_size and r["video_byte"] == video_finto.stat().st_size
    assert ricevuta["audio_sul_disco"] == 1 and ricevuta["audio_da_prendere"] == 0
    assert json.loads((spazio / "_audio.json").read_text())["presi_in_questo_giro"] == 1


def test_p2_il_link_non_tocca_mai_il_disco_ne_i_log_ne_i_comandi(
    spazio, video_finto, monkeypatch, caplog, capsys
):
    monkeypatch.setattr(at.requests, "get", Rete(video_finto))
    comandi: list[list[str]] = []
    vero = subprocess.run

    def registra(cmd, *a, **k):
        comandi.append([str(x) for x in cmd])
        return vero(cmd, *a, **k)

    monkeypatch.setattr(at.subprocess, "run", registra)
    caplog.set_level("DEBUG")
    cliente = Attio({"m1": ["r1", "r2"]}, {"r1": _singola(3), "r2": _singola(0)})
    _scansione(cliente)
    at.export_audio(cliente)
    at.export_audio(None, a_secco=True)
    uscita = capsys.readouterr()
    for testo in (_tutti_i_byte(spazio).decode("latin-1"), caplog.text, uscita.out, uscita.err):
        assert LINK not in testo and "video.attio.com" not in testo and "SEGRETO" not in testo
    assert comandi and not any("video.attio.com" in " ".join(c) for c in comandi)


@pytest.mark.parametrize(
    ("guaio", "parola"),
    [
        (requests.ConnectionError, "errore: video_ConnectionError"),
        (ValueError, "errore: ValueError"),
    ],
)
def test_p2_un_errore_della_rete_non_porta_il_link_nella_riga(
    spazio, monkeypatch, caplog, capsys, guaio, parola
):
    ""


    def rotta(url, **k):
        raise guaio(f"Max retries exceeded with url: {url}")

    monkeypatch.setattr(at.requests, "get", rotta)
    caplog.set_level("DEBUG")
    cliente = Attio({"m1": ["r1"]}, {"r1": _singola(3)})
    _scansione(cliente)
    at.export_audio(cliente)
    r = _inventario(spazio)["r1"]
    assert r["audio_errore"] == parola
    uscita = capsys.readouterr()
    for testo in (_tutti_i_byte(spazio).decode("latin-1"), caplog.text, uscita.out, uscita.err):
        assert LINK not in testo and "video.attio.com" not in testo
    assert list((spazio / "audio" / ".in-arrivo").iterdir()) == []


def test_p10_senza_video_nessuno_scarico_nessun_errore(spazio, monkeypatch):
    rete = Rete(Path("/non/esiste"))
    monkeypatch.setattr(at.requests, "get", rete)
    cliente = Attio({"m1": ["r1"]}, {"r1": _singola(3, video=False)})
    _scansione(cliente)
    ricevuta = at.export_audio(cliente)
    r = _inventario(spazio)["r1"]
    assert r["audio_stato"] == "senza_video" and not r["audio_errore"]
    assert (
        rete.chiamate == 0 and ricevuta["senza_video"] == 1 and ricevuta["audio_da_prendere"] == 0
    )

    cliente.chiamate.clear()
    at.export_audio(cliente)
    assert cliente.chiamate == []


def test_le_senza_testo_vengono_prima_e_prendono_il_testo_se_attio_lo_da(
    spazio, video_finto, monkeypatch
):
    monkeypatch.setattr(at.requests, "get", Rete(video_finto))
    cliente = Attio({"m1": ["r1"], "m2": ["r2"]}, {"r1": _singola(3), "r2": _singola(0)})
    _scansione(cliente)
    assert [r["recording_id"] for r in at.da_prendere(list(_inventario(spazio).values()))] == [
        "r2",
        "r1",
    ]
    cliente.singole["r2"] = _singola(4)
    at.export_audio(cliente, quante=1)
    d = json.loads((spazio / "transcripts" / "m2.json").read_text())
    assert len(d["segments"]) == 4
    r = _inventario(spazio)["r2"]
    assert (
        r["transcript_status"] == "complete"
        and r["n_segments"] == 4
        and r["audio_stato"] == "sul_disco"
    )





class Interrotto(BaseException):
    ""


def test_p4_interrotto_fra_scarico_e_copia_nessun_file_finale_e_il_giro_dopo_lo_fa(
    spazio, video_finto, monkeypatch
):
    monkeypatch.setattr(at.requests, "get", Rete(video_finto))
    cliente = Attio({"m1": ["r1"]}, {"r1": _singola(3)})
    _scansione(cliente)
    vera = at._copia_traccia

    def interrompi(video, rid):
        raise Interrotto

    monkeypatch.setattr(at, "_copia_traccia", interrompi)
    with pytest.raises(Interrotto):
        at.export_audio(cliente)
    assert not list((spazio / "audio").glob("r1.*"))

    arrivo = spazio / "audio" / ".in-arrivo"
    arrivo.mkdir(exist_ok=True)
    (arrivo / "r1.mp4").write_bytes(b"mezzo video")
    (arrivo / "r1.part.m4a").write_bytes(b"mezza copia")
    monkeypatch.setattr(at, "_copia_traccia", vera)
    at.export_audio(cliente)
    assert at._sonda(spazio / "audio" / "r1.m4a")["flussi"] == [("audio", "aac")]
    assert list(arrivo.iterdir()) == []


def test_p4_un_file_finale_valido_non_chiede_niente_ad_attio(spazio, video_finto, monkeypatch):
    monkeypatch.setattr(at.requests, "get", Rete(video_finto))
    cliente = Attio({"m1": ["r1"]}, {"r1": _singola(3)})
    _scansione(cliente)
    at.export_audio(cliente)

    inv = pd.read_parquet(spazio / "call-recordings.parquet")
    inv["audio_stato"] = None
    inv.to_parquet(spazio / "call-recordings.parquet", index=False)
    cliente.chiamate.clear()
    at.export_audio(cliente)
    assert cliente.chiamate == []
    assert _inventario(spazio)["r1"]["audio_stato"] == "sul_disco"


def test_p9_una_scansione_dopo_l_audio_non_toglie_lo_stato(spazio, video_finto, monkeypatch):
    monkeypatch.setattr(at.requests, "get", Rete(video_finto))
    cliente = Attio({"m1": ["r1"]}, {"r1": _singola(3)})
    _scansione(cliente)
    at.export_audio(cliente)
    _scansione(
        cliente
    )
    _scansione(cliente)
    r = _inventario(spazio)["r1"]
    assert (
        r["audio_stato"] == "sul_disco"
        and r["audio_file"] == "r1.m4a"
        and r["audio_codec"] == "aac"
    )


def test_p11_fino_a_si_ferma_dopo_il_file_in_corso_e_dice_quante_restano(
    spazio, video_finto, monkeypatch
):
    monkeypatch.setattr(at.requests, "get", Rete(video_finto))
    cliente = Attio(
        {"m1": ["r1"], "m2": ["r2"], "m3": ["r3"]}, {r: _singola(3) for r in ("r1", "r2", "r3")}
    )
    _scansione(cliente)
    orologio = iter(range(0, 1000, 10))
    monkeypatch.setattr(at.time, "monotonic", lambda: next(orologio))
    ricevuta = at.export_audio(cliente, fino_a=25)
    assert ricevuta["presi_in_questo_giro"] == 2 and ricevuta["audio_da_prendere"] == 1
    assert ricevuta["fermato_per"] == "fino_a"
    assert json.loads((spazio / "_audio.json").read_text())["audio_da_prendere"] == 1
    r = at.export_audio(cliente, quante=1)
    assert r["audio_da_prendere"] == 0 and r["presi_in_questo_giro"] == 1


def test_p11_l_ora_di_fine_e_comune_a_tutti_gli_spazi(monkeypatch):
    monkeypatch.setattr(at.time, "time", lambda: 1000.0)
    assert at._ora_di_fine(["--only", "audio", "--fino-a", "60"]) == 1060.0
    assert (
        at._ora_di_fine(["--fino-a=30"]) == 1030.0 and at._ora_di_fine(["--only", "audio"]) is None
    )
    monkeypatch.setenv(at.AMBIENTE_FINE, "1045")
    assert at._secondi_rimasti(60) == 45.0
    monkeypatch.setenv(at.AMBIENTE_FINE, "900")
    assert at._secondi_rimasti(60) == 0.0
    monkeypatch.delenv(at.AMBIENTE_FINE)
    assert at._secondi_rimasti(60) == 60


def test_p11_main_con_fino_a_esce_zero(spazio, video_finto, monkeypatch):
    monkeypatch.setattr(at.requests, "get", Rete(video_finto))
    cliente = Attio({"m1": ["r1"], "m2": ["r2"]}, {"r1": _singola(3), "r2": _singola(3)})
    _scansione(cliente)
    monkeypatch.setenv("SBK_ATTIO_WORKSPACE", PRINCIPALE.chiave)
    monkeypatch.delenv(at.AMBIENTE_FINE, raising=False)
    monkeypatch.setattr(at, "chiave_api", lambda: "finta")
    monkeypatch.setattr(at, "AttioClient", lambda chiave: cliente)
    monkeypatch.setattr(at, "mark_last_run", lambda marca: None)
    monkeypatch.setattr(sys, "argv", ["at-l0-download.py", "--only", "audio", "--fino-a", "0"])
    assert at.main() is None
    assert json.loads((spazio / "_audio.json").read_text())["audio_da_prendere"] == 2





def test_p5_una_registrazione_sparita_resta_e_il_suo_audio_va_in_solo_qui(
    spazio, video_finto, monkeypatch
):
    monkeypatch.setattr(at.requests, "get", Rete(video_finto))
    cliente = Attio({"m1": ["r1"], "m2": ["r2"]}, {"r1": _singola(3), "r2": _singola(3)})
    _scansione(cliente)
    at.export_audio(cliente)
    testo = (spazio / "transcripts" / "m1.json").read_bytes()

    cliente.riunioni.pop("m1")
    _scansione(cliente)
    r = _inventario(spazio)["r1"]
    assert not bool(r["in_attio"]) and r["non_piu_su_attio_dal"]
    assert r["audio_stato"] == "sul_disco" and r["transcript_status"] == "complete"
    assert (spazio / "transcripts" / "m1.json").read_bytes() == testo
    assert (spazio / "audio" / "solo-qui" / "r1.m4a").exists()
    assert not (spazio / "audio" / "r1.m4a").exists()
    cop = json.loads((spazio / "_coverage.json").read_text())
    assert cop["non_piu_su_attio"] == 1 and cop["audio_spostati"] == 1

    assert "r1" not in {
        x["recording_id"] for x in at.da_prendere(list(_inventario(spazio).values()))
    }

    cliente.riunioni["m1"] = ["r1"]
    _scansione(cliente)
    r = _inventario(spazio)["r1"]
    assert bool(r["in_attio"]) and not r["non_piu_su_attio_dal"]
    assert (spazio / "audio" / "r1.m4a").exists() and not (
        spazio / "audio" / "solo-qui" / "r1.m4a"
    ).exists()


def test_p5_un_404_della_singola_nella_fase_audio_segna_la_sparita(spazio, monkeypatch):
    cliente = Attio({"m1": ["r1"]}, {"r1": _singola(3)})
    _scansione(cliente)
    cliente.singole.pop("r1")
    ricevuta = at.export_audio(cliente)
    r = _inventario(spazio)["r1"]
    assert (
        not bool(r["in_attio"])
        and r["non_piu_su_attio_dal"]
        and ricevuta["sparite_in_questo_giro"] == 1
    )


def test_p6_una_scansione_con_una_riunione_in_errore_non_marca_niente(spazio):
    cliente = Attio({"m1": ["r1"], "m2": ["r2"]}, {"r1": _singola(3), "r2": _singola(3)})
    _scansione(cliente)
    cliente.riunioni.pop("m1")
    cliente.errore_in = {"m2"}
    with pytest.raises(RuntimeError, match="non scansionati"):
        _scansione(cliente)
    inv = _inventario(spazio)
    assert bool(inv["r1"]["in_attio"]) and bool(inv["r2"]["in_attio"])
    assert json.loads((spazio / "_coverage.json").read_text())["scansione_completa"] is False


def test_p7_un_testo_fuori_inventario_diventa_una_riga_un_guscio_no(spazio):
    cliente = Attio({"m1": ["r1"]}, {"r1": _singola(3)})
    (spazio / "transcripts").mkdir()
    fuori = {"meeting_date": "2026-01-26T10:00:00Z", "meeting_id": "m-vecchia", "meeting_title": "Titolo finto",
             "raw_transcript": "x", "recording_id": "r-fuori", "segments": [{"speaker": "A", "text": "b", "start": 0,
             "end": 1}]}
    (spazio / "transcripts" / "vecchio.json").write_text(json.dumps(fuori))
    guscio = {
        "meeting_id": "m-g",
        "recording_id": "r-guscio",
        "segments": [],
        "_status": "recording_gone",
    }
    (spazio / "transcripts" / "guscio.json").write_text(json.dumps(guscio))
    _scansione(cliente)
    inv = _inventario(spazio)
    assert "r-guscio" not in inv
    r = inv["r-fuori"]
    assert bool(r["da_file"]) and not bool(r["in_attio"]) and r["file"] == "vecchio.json"
    assert r["transcript_status"] == "complete" and r["n_segments"] == 1 and r["web_url"] == ""
    assert r["meeting_title"] == "Titolo finto" and r["non_piu_su_attio_dal"]
    assert json.loads((spazio / "_coverage.json").read_text())["righe_da_file"] == 1

    _scansione(cliente)
    assert json.loads((spazio / "_coverage.json").read_text())["righe_da_file"] == 0
    assert "r-fuori" not in {
        x["recording_id"] for x in at.da_prendere(list(_inventario(spazio).values()))
    }





def test_a_secco_non_chiama_e_non_scrive(spazio, monkeypatch, capsys):
    cliente = Attio({"m1": ["r1"], "m2": ["r2"]}, {"r1": _singola(3), "r2": _singola(0)})
    _scansione(cliente)
    prima = {p: p.read_bytes() for p in spazio.rglob("*") if p.is_file()}
    monkeypatch.setattr(at.requests, "get", lambda *a, **k: pytest.fail("dry run, no network"))
    piano = at.export_audio(None, a_secco=True, quante=1)
    assert {p: p.read_bytes() for p in spazio.rglob("*") if p.is_file()} == prima
    assert piano["audio_da_prendere"] == 2 and piano["prima_le_senza_testo"] == 1
    assert piano["primi_id"] == ["r2", "r1"] and piano["si_fermerebbe"] == "after 1 recordings"
    assert '"a_secco": true' in capsys.readouterr().out


def test_a_secco_lanciato_come_lo_lancia_il_main_non_scrive_niente(tmp_path):
    ""


    radice = tmp_path / "dato-finto"
    radice.mkdir()
    env = {**os.environ, "SBK_DATA_ROOT": str(radice)}
    env.pop("SBK_ATTIO_WORKSPACE", None)
    script = Path(at.__file__)
    r = subprocess.run(
        [sys.executable, str(script), "--workspace", PRINCIPALE.chiave, "--only", "audio", "--a-secco"],
        env=env, capture_output=True, text=True, timeout=120, cwd=script.parents[2],
    )
    assert r.returncode == 0, r.stderr[-500:]
    assert '"a_secco": true' in r.stdout
    assert [p for p in radice.rglob("*")] == []


def test_a_secco_dal_main_senza_chiave(spazio, monkeypatch):
    monkeypatch.setenv("SBK_ATTIO_WORKSPACE", PRINCIPALE.chiave)
    monkeypatch.setattr(at, "chiave_api", lambda: pytest.fail("a dry run does not need the key"))
    monkeypatch.setattr(sys, "argv", ["x", "--only", "audio", "--a-secco"])
    assert at.main() is None
    assert not (spazio / "_chiave.json").exists()


def test_a_secco_solo_con_audio(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["x", "--only", "transcripts", "--a-secco"])
    with pytest.raises(SystemExit) as e:
        at.main()
    assert e.value.code == 2


def test_uno_spazio_senza_chiave_mai_scaricato_esce_zero_e_lo_dice(spazio, monkeypatch):
    monkeypatch.setenv("SBK_ATTIO_WORKSPACE", PRINCIPALE.chiave)
    monkeypatch.setattr(at, "chiave_api", lambda: None)
    monkeypatch.setattr(sys, "argv", ["x", "--retry-stubs"])
    with pytest.raises(SystemExit) as e:
        at.main()
    assert e.value.code == 0
    d = json.loads((spazio / "_chiave.json").read_text())
    assert d["chiave"] == "assente" and d["portachiavi"] == f"sbk-attio/{PRINCIPALE.portachiavi}"

    (spazio / "call-recordings.parquet").write_bytes(b"")
    with pytest.raises(SystemExit) as e:
        at.main()
    assert e.value.code == 1


def test_la_chiave_viene_dall_ambiente_poi_dal_portachiavi(monkeypatch):
    import secrets_adapter

    chieste = []
    monkeypatch.setattr(
        secrets_adapter, "get_secret", lambda s, a: chieste.append((s, a)) or "dal-portachiavi"
    )
    monkeypatch.setenv("ATTIO_API_KEY", "dall-ambiente")
    assert at.chiave_api() == "dall-ambiente" and chieste == []
    monkeypatch.delenv("ATTIO_API_KEY")
    assert at.chiave_api() == "dal-portachiavi" and chieste == [
        ("sbk-attio", PRINCIPALE.portachiavi)
    ]





def test_p12_il_passo_dell_audio_sta_dopo_attio_nel_giro_l0():
    spec = importlib.util.spec_from_file_location(
        "xs_l0_refresh_prova_fn1", _RADICE / "tools" / "cross-source" / "xs-l0-refresh.py"
    )
    giro = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = giro
    spec.loader.exec_module(giro)
    nomi = [p.nome for p in giro.PIANO]
    assert "attio-audio" in nomi, (
        "the attio-audio step is missing (request to FN3, F6/FN1/RICHIESTE.md §1)"
    )
    passo = giro.PIANO[nomi.index("attio-audio")]
    assert nomi.index("attio-audio") == nomi.index("attio") + 1 and passo.sorgente == "attio"
    a = list(passo.args)
    assert a[0] == "tools/attio/at-l0-download.py" and a[a.index("--only") + 1] == "audio"
    assert a[a.index("--workspace") + 1] == "tutti"
    assert 0 < float(a[a.index("--fino-a") + 1]) < passo.timeout_s
    assert giro.controlla_copertura() == []
