""








































from __future__ import annotations

import json
import os
import shutil
import struct
import wave
from io import BytesIO
from pathlib import Path

import pytest

DATI_FINTI = Path(__file__).resolve().parent / "dati_finti"
SCENARI = ("pieno", "solo_tactiq", "solo_telefono", "niente")


ID = {
    "plaud_avanzamento": "a1000000000000000000000000000001",
    "plaud_telefonata": "a1000000000000000000000000000002",
    "plaud_lunga": "a1000000000000000000000000000003",
    "plaud_pezzo": "a1000000000000000000000000000004",
    "plaud_una_voce": "a1000000000000000000000000000005",
    "plaud_arrivata": "a1000000000000000000000000000006",
    "plaud_fallita": "a1000000000000000000000000000007",
    "tactiq_avanzamento": "TQ00000000000000001A",
    "tactiq_bilancio": "TQ00000000000000002B",
    "tactiq_caricato": "TQ00000000000000003C",
    "attio_registrazione": "0000000a-0000-4000-8000-000000000001",
    "attio_riunione": "0000000b-0000-4000-8000-000000000001",
    "gemini": "prova-account/meet-notes/Riunione di avanzamento - 2026_11_20 10_00 CET - Appunti di Gemini.md",
    "memo_con_data": "audio-clip-2026-11-19-08-15-00",
    "memo_senza_data": "new-recording-30",
    "porta_audio": "cc6b659211639f2ebad187bddf44141407b490f75ada78998e4af7a5336980c6",
    "porta_testo": "7479b787df9e1d1faba434049cca79b6ba6d352cd5cefe651f1a06c9c93dc2b2",
    "persona_uno": "person_0000a001",
    "persona_due": "person_0000a002",
    "episodio_avanzamento": "ep_7af97481ab21b9dc",
}


REGISTRI_VERI = (
    "audio/legami.jsonl",
    "audio/identita-owner.jsonl",
    "audio/porta/ingressi.jsonl",
    "audio/porta/file",
    "plaud/quadro/conferme-owner.jsonl",
    "plaud/quadro/risposte-libere.jsonl",

    "attivita",
    "knowledge/entities/person",
    "knowledge/facts/person",
)





CARTELLE_GRANDI = ("knowledge/entities/person", "knowledge/facts/person")



_RADICE_VERA = (
    Path.home() / ".sbk-data"
    if os.environ.get("SBK_PROVE_RADICE_FINTA")
    else Path(os.environ.get("SBK_DATA") or Path.home() / ".sbk-data")
)

_ATTIVITA_VERA = Path(os.environ.get("SB_ATTIVITA_DIR") or _RADICE_VERA / "attivita")



INVECCHIA_INGRESSO_S = 3600


def wav_silenzio(secondi: float = 0.5) -> bytes:
    ""
    buf = BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(struct.pack("<h", 0) * int(8000 * secondi))
    return buf.getvalue()


def _scrivi_parquet(righe: list[dict], dove: Path) -> None:
    import pyarrow as pa
    import pyarrow.parquet as pq

    pq.write_table(pa.Table.from_pylist(righe), dove)


def prepara_dato(scenario: str, radice: Path) -> Path:
    ""
    if scenario not in SCENARI:
        raise ValueError(f"scenario sconosciuto: {scenario!r}, ci sono {SCENARI}")
    radice.mkdir(parents=True, exist_ok=True)
    sorgente = DATI_FINTI / scenario
    if not sorgente.exists():
        return radice
    for p in sorted(sorgente.rglob("*")):
        if not p.is_file() or p.name == ".DS_Store":
            continue
        rel = p.relative_to(sorgente)
        dove = radice / rel
        dove.parent.mkdir(parents=True, exist_ok=True)
        if p.name.endswith(".parquet.json"):
            righe = json.loads(p.read_text(encoding="utf-8").replace("{DATO}", str(radice)))
            _scrivi_parquet(righe, dove.with_name(p.name[: -len(".json")]))
        elif p.name.endswith(".wav.finto"):
            secondi = json.loads(p.read_text(encoding="utf-8")).get("silenzio_s", 0.5)
            dove.with_name(p.name[: -len(".finto")]).write_bytes(wav_silenzio(secondi))
        elif p.suffix in (".json", ".jsonl", ".md", ".txt", ".vtt", ".srt"):
            dove.write_text(
                p.read_text(encoding="utf-8").replace("{DATO}", str(radice)), encoding="utf-8"
            )
        else:
            shutil.copyfile(p, dove)
    _invecchia_ingresso(radice)
    return radice


def _invecchia_ingresso(radice: Path) -> None:
    ""

    cart = radice / "audio" / "porta" / "da-portare"
    if not cart.is_dir():
        return
    import time

    prima = time.time() - INVECCHIA_INGRESSO_S
    for p in cart.iterdir():
        if p.is_file():
            os.utime(p, (prima, prima))


@pytest.fixture
def dato_finto(tmp_path, monkeypatch):
    ""

    usata: list[str] = []

    def _prepara(scenario: str = "pieno") -> Path:
        if usata:
            raise RuntimeError(f"dato_finto già preparato con {usata[0]!r} in questa prova")
        usata.append(scenario)
        radice = prepara_dato(scenario, tmp_path / f"dato-{scenario}")
        monkeypatch.setenv("SBK_DATA", str(radice))
        monkeypatch.setenv("SB_PLAUD_QUADRO", str(radice / "plaud" / "quadro" / "quadro.json"))
        monkeypatch.setenv("SB_ATTIVITA_DIR", str(radice / "attivita"))
        return radice

    return _prepara


@pytest.fixture
def dato(dato_finto) -> Path:
    ""
    return dato_finto("pieno")


def _vero(rel: str) -> Path:
    ""
    if rel == "attivita" or rel.startswith("attivita/"):
        return _ATTIVITA_VERA / rel[len("attivita") :].lstrip("/")
    return _RADICE_VERA / rel


def _impronta_vera() -> dict[str, tuple[int, ...] | None]:
    out: dict[str, tuple[int, ...] | None] = {}
    for rel in REGISTRI_VERI:
        p = _vero(rel)
        try:
            s = p.stat()
        except OSError:
            out[rel] = None
            continue
        if rel in CARTELLE_GRANDI:
            out[rel] = (s.st_mtime_ns,)
        elif p.is_dir():

            figli = [c.stat() for c in p.iterdir() if c.is_file()]
            out[rel] = (len(figli), max((c.st_mtime_ns for c in figli), default=s.st_mtime_ns))
        else:
            out[rel] = (s.st_mtime_ns, s.st_size)
    return out


@pytest.fixture(autouse=True)
def _guardia_dato_vero(tmp_path_factory, monkeypatch):
    vuota = tmp_path_factory.mktemp("radice-vuota")
    monkeypatch.setenv("SBK_DATA", str(vuota))
    monkeypatch.setenv("SB_PLAUD_QUADRO", str(vuota / "plaud" / "quadro" / "quadro.json"))
    monkeypatch.setenv("SB_ATTIVITA_DIR", str(vuota / "attivita"))


    monkeypatch.setenv("SB_MEMO_SISTEMA", str(vuota / "memo-sistema-finta"))

    monkeypatch.setenv("SB_MEMO_PROVA_ACCESSO", str(vuota / "tcc-finto.db"))
    prima = _impronta_vera()
    yield
    dopo = _impronta_vera()
    cambiati = [rel for rel in REGISTRI_VERI if prima[rel] != dopo[rel]]
    if cambiati:
        pytest.fail(
            "the test changed records of the real data: "
            + ", ".join(cambiati)
            + " (if the owner did something in the app at that moment, run it again)"
        )
