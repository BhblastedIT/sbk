""






from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


def _carica(nome: str, percorso: str):
    spec = importlib.util.spec_from_file_location(nome, ROOT / percorso)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


def test_i_documenti_di_tutte_le_chat_tranne_il_rumore(tmp_path, monkeypatch):
    docs = _carica("wa_docs_tutte", "tools/whatsapp/wa-l1-extract-docs.py")
    assert docs.DEFAULT_TOP == 0
    file = {}
    for chat in ("cognomeuno-nomeuno", "gruppo-spam", "lavoro"):
        p = tmp_path / f"{chat}.pdf"
        p.write_bytes(b"%PDF")
        file[chat] = [{"path": str(p), "ext": "pdf", "size_bytes": 4}]
    indice = tmp_path / "attachments-index.json"
    indice.write_text(json.dumps(file))
    monkeypatch.setattr(docs, "ATTACHMENTS_INDEX_FILE", indice)
    monkeypatch.setattr(docs, "_gruppi_rumore", lambda: {"gruppo-spam.json"})
    trovati = docs.discover_documents(None)
    assert sorted(trovati) == ["cognomeuno-nomeuno", "lavoro"]


def test_le_foto_di_tutte_le_chat_tranne_il_rumore(tmp_path, monkeypatch):
    foto = _carica("wa_foto_tutte", "tools/whatsapp/wa-l1-extract-photos.py")
    assert foto.DEFAULT_TOP == 0
    indice = tmp_path / "chats-index.json"
    chat = [
        {"sanitized_name": n, "message_count": c} for n, c in (("a", 5), ("spam", 900), ("b", 50))
    ]
    indice.write_text(json.dumps({"chats": chat}))
    monkeypatch.setattr(foto, "CHATS_INDEX_FILE", indice)
    import rumore

    monkeypatch.setattr(rumore, "gruppi_rumore", lambda: {"spam.json"})
    assert foto.load_top_chat_slugs(0) == ["b", "a"]
    assert foto.load_top_chat_slugs(1) == ["b"]
