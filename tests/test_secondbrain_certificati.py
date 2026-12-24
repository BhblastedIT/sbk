""



from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "secondbrain"))

import certificati  # noqa: E402

A = "A" * 40
B = "B" * 40
C = "C" * 40
D = "D" * 40
NOME_DEVID = "Developer ID Application: Prova (A1B2C3D4E5)"

SCADENZE = {
    "PEM-A": ("Feb  1 22:12:15 2027 GMT", "A1B2C3D4E5"),
    "PEM-B": ("Mar 10 09:00:00 2032 GMT", "A1B2C3D4E5"),
    "PEM-C": ("Aug 21 13:51:42 2030 GMT", "A1B2C3D4E5"),
    "PEM-D": ("Aug 17 23:39:18 2027 GMT", "ABCDE12345"),
}


def _pem(nome: str) -> str:
    return f"-----BEGIN CERTIFICATE-----\n{nome}\n-----END CERTIFICATE-----"


def _finto(
    identita: list[tuple[str, str]],
    certificati_per_nome: dict[str, list[tuple[str, str]]],
    chiamate: list,
):
    def corri(cmd, **kw):
        chiamate.append(cmd)
        if cmd[:2] == ["security", "find-identity"]:
            righe = [f'  {n}) {imp} "{nome}"' for n, (imp, nome) in enumerate(identita, 1)]
            return subprocess.CompletedProcess(
                cmd, 0, "\n".join(righe) + f"\n     {len(righe)} valid identities found\n", ""
            )
        if cmd[:2] == ["security", "find-certificate"]:
            nome = cmd[-1]
            pezzi = [
                f"SHA-256 hash: {'0' * 64}\nSHA-1 hash: {imp}\n{_pem(pem)}\n"
                for imp, pem in certificati_per_nome.get(nome, [])
            ]
            return subprocess.CompletedProcess(cmd, 0, "".join(pezzi), "")
        if cmd[0] == certificati.OPENSSL:
            pem = kw.get("input") or ""
            nome = pem.split("\n")[1] if "\n" in pem else ""
            fine, team = SCADENZE[nome]
            return subprocess.CompletedProcess(
                cmd, 0, f"notAfter={fine}\nsubject= /UID={team}/CN=x/OU={team}/O=Prova/C=US\n", ""
            )
        raise AssertionError(f"comando non atteso: {cmd}")

    return corri


def test_fra_due_certificati_con_lo_stesso_nome_vince_la_scadenza_piu_lontana(monkeypatch):
    ""

    chiamate: list = []
    monkeypatch.setattr(
        certificati,
        "_corri",
        _finto(
            [(A, NOME_DEVID), (B, NOME_DEVID)],
            {NOME_DEVID: [(B, "PEM-B"), (A, "PEM-A")]},
            chiamate,
        ),
    )
    adesso = datetime(2026, 11, 28, tzinfo=UTC)
    i = certificati.scegli("Developer ID Application", adesso=adesso)
    assert i is not None and i.impronta == B
    assert i.scadenza == datetime(2032, 3, 10, 9, 0, tzinfo=UTC)

    monkeypatch.setattr(
        certificati,
        "_corri",
        _finto(
            [(B, NOME_DEVID), (A, NOME_DEVID)],
            {NOME_DEVID: [(A, "PEM-A"), (B, "PEM-B")]},
            chiamate,
        ),
    )
    assert certificati.scegli("Developer ID Application", adesso=adesso).impronta == B

    assert {tuple(c[:2]) for c in chiamate if c[0] == "security"} == {
        ("security", "find-identity"),
        ("security", "find-certificate"),
    }


def test_uno_scaduto_non_si_sceglie(monkeypatch):
    monkeypatch.setattr(
        certificati,
        "_corri",
        _finto([(A, NOME_DEVID)], {NOME_DEVID: [(A, "PEM-A")]}, []),
    )
    assert (
        certificati.scegli("Developer ID Application", adesso=datetime(2027, 2, 2, tzinfo=UTC))
        is None
    )
    assert (
        certificati.scegli(
            "Developer ID Application", adesso=datetime(2027, 1, 31, tzinfo=UTC)
        ).impronta
        == A
    )


def test_il_team_si_legge_dal_certificato_con_la_stessa_impronta(monkeypatch):
    ""
    nome_c = "Apple Development: Prova (AAAAAAAAAA)"
    nome_d = "Apple Development: Prova (BBBBBBBBBB)"
    monkeypatch.setattr(
        certificati,
        "_corri",
        _finto(
            [(C, nome_c), (D, nome_d)],
            {nome_c: [(C, "PEM-C")], nome_d: [(D, "PEM-D")]},
            [],
        ),
    )
    adesso = datetime(2026, 11, 28, tzinfo=UTC)
    assert certificati.scegli("Apple Development", team="ABCDE12345", adesso=adesso).impronta == D
    assert certificati.scegli("Apple Development", adesso=adesso).impronta == C


def test_senza_security_niente_identita(monkeypatch):
    def rotto(cmd, **kw):
        raise FileNotFoundError(cmd[0])

    monkeypatch.setattr(certificati, "_corri", rotto)
    assert certificati.scegli("Developer ID Application") is None


def test_la_firma_di_un_app_si_legge_dai_suoi_certificati(monkeypatch, tmp_path):
    ""

    app = tmp_path / "SecondBrain.app"
    app.mkdir()

    def corri(cmd, **kw):
        if cmd[0] == "codesign":
            assert cmd[1] == "-d"
            prefisso = cmd[2].split("=", 1)[1]
            Path(prefisso + "0").write_bytes(b"der finto")
            return subprocess.CompletedProcess(cmd, 0, "", "Executable=...\n")
        if cmd[0] == certificati.OPENSSL:
            assert "-inform" in cmd and "DER" in cmd
            return subprocess.CompletedProcess(
                cmd,
                0,
                "notAfter=Aug 17 23:39:18 2027 GMT\nsubject= /UID=ABCDE12345/CN=Apple Development: Prova (X)/"
                "OU=ABCDE12345/O=Prova/C=US\nSHA1 Fingerprint=3D:96:67:49:FF:E2:BA:59:CF:1C:11:31:23:E5:45:C6:0B:85:A9:80\n",
                "",
            )
        raise AssertionError(cmd)

    monkeypatch.setattr(certificati, "_corri", corri)
    i = certificati.firma_dell_app(app)
    assert i is not None
    assert i.impronta == "3D966749FFE2BA59CF1C113123E545C60B85A980"
    assert i.team == "ABCDE12345"
    assert i.giorni(datetime(2027, 7, 18, 23, 39, 18, tzinfo=UTC)) == 30
    assert sorted(p.name for p in app.iterdir()) == []


def test_una_firma_ad_hoc_non_ha_certificato(monkeypatch, tmp_path):
    monkeypatch.setattr(
        certificati,
        "_corri",
        lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "", "Signature=adhoc\n"),
    )
    assert certificati.firma_dell_app(tmp_path / "SecondBrain.app") is None


def _carica(nome: str, percorso: Path):
    spec = importlib.util.spec_from_file_location(nome, percorso)
    m = importlib.util.module_from_spec(spec)
    sys.modules[nome] = m
    spec.loader.exec_module(m)
    return m


def test_promemoria_e_secondbrain_scelgono_con_la_stessa_strada(monkeypatch):
    ""

    costruisci = _carica("r9_costruisci", ROOT / "tools/secondbrain/promemoria/costruisci.py")
    installa = _carica("r9_installa", ROOT / "tools/secondbrain/installa.py")
    nome_d = "Apple Development: Prova (BBBBBBBBBB)"
    finto = _finto(
        [(A, NOME_DEVID), (B, NOME_DEVID), (D, nome_d)],
        {NOME_DEVID: [(A, "PEM-A"), (B, "PEM-B")], nome_d: [(D, "PEM-D")]},
        [],
    )

    assert costruisci.certificati is installa.certificati
    monkeypatch.setattr(costruisci.certificati, "_corri", finto)
    assert costruisci._identita() == B
    assert installa._identita_stabile() == (D, nome_d)


def test_il_modulo_gira_col_python_di_sistema():
    ""
    py = shutil.which("python3", path="/usr/bin")
    if not py:
        pytest.skip("niente /usr/bin/python3")
    r = subprocess.run(
        [
            py,
            "-I",
            "-c",
            f"import sys; sys.path.insert(0, {str(ROOT / 'tools' / 'secondbrain')!r}); import certificati; "
            "print(certificati.giorni_alla_scadenza.__name__)",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "giorni_alla_scadenza"
