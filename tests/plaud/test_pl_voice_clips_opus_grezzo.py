""



from __future__ import annotations

import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RADICE))
from tools.plaud import pl_voice_clips as C  # noqa: E402


def _grezzo(pacchetti: int) -> bytes:
    return b"".join(
        bytes([C.OPUS_TESTA]) + os.urandom(C.OPUS_PACCHETTO - 1) for _ in range(pacchetti)
    )


def test_si_riconosce_solo_la_forma_dei_registratori_vecchi():
    assert C.e_opus_grezzo(_grezzo(3))
    assert not C.e_opus_grezzo(b"OggS" + _grezzo(1)[4:])
    assert not C.e_opus_grezzo(_grezzo(3)[:-1])
    altro = bytearray(_grezzo(3))
    altro[C.OPUS_PACCHETTO] = 0x78
    assert not C.e_opus_grezzo(bytes(altro))
    assert not C.e_opus_grezzo(b"")


def test_il_contenitore_ha_le_pagine_e_la_posizione_giusta():
    ogg = C.ogg_da_opus_grezzo(_grezzo(120))
    pagine, i = [], 0
    while i < len(ogg):
        assert ogg[i : i + 4] == b"OggS"
        granulo = struct.unpack("<q", ogg[i + 6 : i + 14])[0]
        crc = struct.unpack("<I", ogg[i + 22 : i + 26])[0]
        n = ogg[i + 26]
        lunghi = ogg[i + 27 : i + 27 + n]
        fine = i + 27 + n + sum(lunghi)
        senza_crc = ogg[i : i + 22] + b"\0\0\0\0" + ogg[i + 26 : fine]
        assert C._crc_ogg(senza_crc) == crc
        pagine.append((ogg[i + 5], granulo))
        i = fine
    assert pagine[0] == (0x02, 0) and pagine[-1][0] == 0x04
    assert pagine[-1][1] == 120 * C.OPUS_CAMPIONI


def test_sul_posto_e_un_file_ogg_non_si_tocca(tmp_path):
    f = tmp_path / "abc.opus"
    f.write_bytes(_grezzo(10))
    assert C.metti_in_ogg(f) is True
    assert f.read_bytes()[:4] == b"OggS"
    prima = f.read_bytes()
    assert C.metti_in_ogg(f) is False and f.read_bytes() == prima
    assert sorted(p.name for p in tmp_path.iterdir()) == ["abc.opus"]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg: no")
def test_ffmpeg_lo_legge_con_la_durata_dei_pacchetti(tmp_path):
    f = tmp_path / "abc.opus"
    f.write_bytes(_grezzo(250))
    rifiutato = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(f), "-f", "null", "-"], capture_output=True
    )
    assert rifiutato.returncode != 0
    C.metti_in_ogg(f)
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(f), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
        capture_output=True,
        check=True,
    )
    assert abs(len(r.stdout) / 2 / 16000 - 5.0) < 0.05
