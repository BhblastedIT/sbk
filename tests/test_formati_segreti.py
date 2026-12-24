""






from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "formati_segreti_prova", RADICE / "tools" / "security" / "formati_segreti.py"
)
FS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(FS)

CAMPIONI = {
    "slack-app-token": lambda: "xa" + "pp-1-" + "A1" * 6,
    "slack-token-other": lambda: "xo" + "xe-" + "12" * 6,
    "slack-webhook": lambda: "https://hooks." + "slack.com/" + "services/" + "T0" * 12,
    "github-fine-grained-token": lambda: "github" + "_pat_" + "a1" * 23,
    "gitlab-token": lambda: "gl" + "pat-" + "x2" * 11,
    "aws-access-key-other": lambda: "AS" + "IA" + "Q2" * 8,
    "openai-project-key": lambda: "sk-" + "proj-" + "a3" * 12,
    "google-oauth-client-secret": lambda: "GOC" + "SPX-" + "b4" * 12,
    "google-oauth-access-token": lambda: "ya" + "29." + "c5" * 12,
    "google-oauth-refresh-token": lambda: "1/" + "/0" + "d6" * 16,
    "stripe-key": lambda: "sk" + "_live_" + "e7" * 12,
    "huggingface-token": lambda: "hf" + "_" + "f8" * 16,
    "notion-token": lambda: "ntn" + "_" + "g9" * 21,
    "npm-token": lambda: "npm" + "_" + "h1" * 18,
    "linear-key": lambda: "lin" + "_api_" + "j2" * 20,
    "clickup-token": lambda: "pk" + "_1234567_" + "K3" * 16,
    "url-credentials": lambda: "https://" + "nomeuno" + ":" + "parola9x" + "@" + "host.example/x",
    "private-key-full-block": lambda: "-----BEGIN PGP "
    + "PRIVATE KEY BLOCK-----\nabc\n-----END PGP "
    + "PRIVATE KEY BLOCK-----",
    "private-key-header": lambda: "-----BEGIN OPENSSH " + "PRIVATE" + " KEY-----",
}


def _etichette(testo: str) -> list[str]:
    return [h.split(" (", 1)[0] for h in FS.scan_for_secrets(testo)]


@pytest.mark.parametrize("etichetta", sorted(CAMPIONI))
def test_ogni_formato_nuovo_si_riconosce(etichetta):
    trovate = _etichette("prima " + CAMPIONI[etichetta]() + " dopo")
    assert etichetta in trovate, etichetta


@pytest.mark.parametrize("etichetta", sorted(CAMPIONI))
def test_il_risultato_non_porta_pezzi_del_valore(etichetta):
    valore = CAMPIONI[etichetta]()

    coda = valore[-16:]
    righe = FS.scan_for_secrets(valore)
    pezzi_trovati = sum(1 for r in righe for i in range(len(coda) - 3) if coda[i : i + 4] in r)
    assert righe and pezzi_trovati == 0, etichetta


def test_le_etichette_sono_uniche_e_nessun_gruppo_cattura():
    nomi = [n for n, _ in FS._SECRET_PATTERNS]
    assert len(nomi) == len(set(nomi))
    assert all(p.groups == 0 for _, p in FS._SECRET_PATTERNS)


@pytest.mark.parametrize(
    "testo",
    [
        "https://example.com/a/b?x=1",
        "git@github.com:org/repo.git",
        "mailto:info@example.com",
        "ssh://git@host.example/repo",
        "http://localhost:8080/path",
        "postgres://u:pw@host.example/db",
        "secret_sauce e pk_test e ya29 da soli",
        "keychain_service: sbk-spaceship",
    ],
)
def test_i_testi_normali_restano_puliti(testo):
    assert FS.scan_for_secrets(testo) == []
