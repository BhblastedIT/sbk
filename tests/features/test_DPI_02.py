""






from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import patch

_TOOLS_DIR = Path(__file__).resolve().parent.parent.parent / "tools"
sys.path.insert(0, str(_TOOLS_DIR))
sys.path.insert(0, str(_TOOLS_DIR / "cross-source"))





def _make_doc_json(
    text: str = "Hello world",
    chat: str = "Test Person",
    sender: str = "Test Person",
    timestamp: str = "2000-12-15T14:30:00",
    doc_type: str = "pdf",
    pages: int = 1,
    word_count: int | None = None,
    source_file: str = "/path/to/doc.pdf",
    conversation_before: list | None = None,
    conversation_after: list | None = None,
) -> dict:
    ""
    if word_count is None:
        word_count = len(text.split())
    return {
        "source_file": source_file,
        "chat": chat,
        "sender": sender,
        "timestamp": timestamp,
        "type": doc_type,
        "pages": pages,
        "word_count": word_count,
        "text": text,
        "conversation_before": conversation_before or [],
        "conversation_after": conversation_after or [],
        "topic_hint": "",
        "extracted_at": "2026-04-01T00:00:00",
        "elapsed_seconds": 0.5,
    }


def _write_doc(tmp_path: Path, chat_slug: str, filename: str, doc: dict) -> Path:
    ""
    chat_dir = tmp_path / chat_slug
    chat_dir.mkdir(parents=True, exist_ok=True)
    fpath = chat_dir / filename
    fpath.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return fpath





class TestWaDocumentChunkerRegistration:
    ""

    def test_wa_document_in_all_sources(self):
        from importlib import import_module

        mod = import_module("xs-l3-index")
        assert "wa_document" in mod.ALL_SOURCES

    def test_wa_document_in_source_dirs(self):
        from importlib import import_module

        mod = import_module("xs-l3-index")
        assert "wa_document" in mod.SOURCE_DIRS


class TestWaDocumentChunkerBasic:
    ""

    def test_single_short_document(self, tmp_path):
        ""
        doc = _make_doc_json(text="This is a short document about a contract.")
        _write_doc(tmp_path, "nomedqg-cognomedqg", "doc1.json", doc)

        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", tmp_path):
            chunks = mod.chunk_wa_documents()

        assert len(chunks) == 1
        assert chunks[0].source_type == "wa_document"
        assert "nomedqg-cognomedqg" in chunks[0].source_id
        assert "This is a short document" in chunks[0].text
        assert chunks[0].date == "2000-12-15"
        assert "Test Person" in chunks[0].participants

    def test_long_document_multiple_chunks(self, tmp_path):
        ""
        long_text = " ".join([f"word{i}" for i in range(600)])
        doc = _make_doc_json(text=long_text, word_count=600)
        _write_doc(tmp_path, "nomedqg-cognomedqg", "long-doc.json", doc)

        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", tmp_path):
            chunks = mod.chunk_wa_documents()

        assert len(chunks) > 1
        for c in chunks:
            assert c.source_type == "wa_document"
            assert "nomedqg-cognomedqg" in c.source_id

    def test_empty_text_skipped(self, tmp_path):
        ""
        doc = _make_doc_json(text="")
        _write_doc(tmp_path, "nomedqg-cognomedqg", "empty.json", doc)

        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", tmp_path):
            chunks = mod.chunk_wa_documents()

        assert len(chunks) == 0

    def test_missing_dir_returns_empty(self):
        ""
        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", Path("/nonexistent/dir")):
            chunks = mod.chunk_wa_documents()

        assert chunks == []


class TestWaDocumentDeduplication:
    ""

    def test_same_content_different_chats_deduped(self, tmp_path):
        ""
        text = "Identical contract content for dedup testing."
        doc1 = _make_doc_json(text=text, chat="Nomedqa", sender="Nomedqa")
        doc2 = _make_doc_json(text=text, chat="Nomedqb", sender="Nomedqb")

        _write_doc(tmp_path, "nomedqa", "contract.json", doc1)
        _write_doc(tmp_path, "nomedqb", "contract.json", doc2)

        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", tmp_path):
            chunks = mod.chunk_wa_documents()


        assert len(chunks) == 1

    def test_different_content_not_deduped(self, tmp_path):
        ""
        doc1 = _make_doc_json(text="First unique document content.")
        doc2 = _make_doc_json(text="Second unique document content.")

        _write_doc(tmp_path, "nomedqg-cognomedqg", "doc1.json", doc1)
        _write_doc(tmp_path, "nomedqg-cognomedqg", "doc2.json", doc2)

        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", tmp_path):
            chunks = mod.chunk_wa_documents()

        assert len(chunks) == 2


class TestWaDocumentMetadata:
    ""

    def test_context_contains_doc_info(self, tmp_path):
        ""
        doc = _make_doc_json(
            text="Contract terms and conditions apply.",
            doc_type="pdf",
            pages=5,
            chat="Nomedqe Cognomedqf",
            sender="Nomedqe Cognomedqf",
            source_file="/path/to/contratto.pdf",
        )
        _write_doc(tmp_path, "nomedqe-cognomedqf", "contratto.json", doc)

        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", tmp_path):
            chunks = mod.chunk_wa_documents()

        assert len(chunks) == 1
        ctx = chunks[0].context
        assert "pdf" in ctx
        assert "contratto.pdf" in ctx
        assert "Nomedqe Cognomedqf" in ctx
        assert "2000-12-15" in ctx
        assert "5 pages" in ctx

    def test_conversation_context_included(self, tmp_path):
        ""
        doc = _make_doc_json(
            text="Meeting notes from today's call.",
            conversation_before=[
                {"sender": "Nomedqa", "text": "Here are the notes", "time": "2000-12-15T14:29:00"}
            ],
            conversation_after=[
                {"sender": "Nomedqb", "text": "Thanks!", "time": "2000-12-15T14:31:00"}
            ],
        )
        _write_doc(tmp_path, "team-chat", "notes.json", doc)

        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", tmp_path):
            chunks = mod.chunk_wa_documents()

        assert len(chunks) == 1
        assert "Here are the notes" in chunks[0].text
        assert "Thanks!" in chunks[0].text

    def test_source_id_format(self, tmp_path):
        ""
        doc = _make_doc_json(text="Some document text for source ID test.")
        _write_doc(tmp_path, "nomedqh-cognomedqh", "report-2024.json", doc)

        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", tmp_path):
            chunks = mod.chunk_wa_documents()

        assert len(chunks) == 1
        assert chunks[0].source_id.startswith("wa_document:nomedqh-cognomedqh/report-2024:")

    def test_participants_field(self, tmp_path):
        ""
        doc = _make_doc_json(
            text="Document with different sender and chat.",
            chat="Group Chat",
            sender="Nomedqa Cognomedqd",
        )
        _write_doc(tmp_path, "group-chat", "doc.json", doc)

        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", tmp_path):
            chunks = mod.chunk_wa_documents()

        assert len(chunks) == 1
        assert "Nomedqa Cognomedqd" in chunks[0].participants
        assert "Group Chat" in chunks[0].participants


class TestWaDocumentEdgeCases:
    ""

    def test_invalid_json_skipped(self, tmp_path):
        ""
        chat_dir = tmp_path / "bad-chat"
        chat_dir.mkdir()
        (chat_dir / "bad.json").write_text("not valid json{{{")

        doc = _make_doc_json(text="Good document.")
        _write_doc(tmp_path, "good-chat", "good.json", doc)

        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", tmp_path):
            chunks = mod.chunk_wa_documents()

        assert len(chunks) == 1

    def test_no_timestamp_still_works(self, tmp_path):
        ""
        doc = _make_doc_json(text="Document without timestamp.", timestamp="")
        _write_doc(tmp_path, "nomedqg-cognomedqg", "no-ts.json", doc)

        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", tmp_path):
            chunks = mod.chunk_wa_documents()

        assert len(chunks) == 1
        assert chunks[0].date == ""

    def test_multiple_chat_dirs(self, tmp_path):
        ""
        doc1 = _make_doc_json(text="First person unique document text.", chat="Nomedqa")
        doc2 = _make_doc_json(text="Second person unique document text.", chat="Nomedqb")
        doc3 = _make_doc_json(text="Third person unique document text.", chat="Nomedqc")

        _write_doc(tmp_path, "nomedqa", "doc.json", doc1)
        _write_doc(tmp_path, "nomedqb", "doc.json", doc2)
        _write_doc(tmp_path, "nomedqc", "doc.json", doc3)

        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", tmp_path):
            chunks = mod.chunk_wa_documents()

        assert len(chunks) == 3
        slugs = {c.source_id.split(":")[1].split("/")[0] for c in chunks}
        assert slugs == {"nomedqa", "nomedqb", "nomedqc"}

    def test_index_file_ignored(self, tmp_path):
        ""


        (tmp_path / "_docs-index.json").write_text("{}")
        doc = _make_doc_json(text="Real document text.")
        _write_doc(tmp_path, "real-chat", "doc.json", doc)

        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", tmp_path):
            chunks = mod.chunk_wa_documents()

        assert len(chunks) == 1


class TestWaDocumentChunkingStrategy:
    ""

    def test_499_words_single_chunk(self, tmp_path):
        ""
        text = " ".join([f"word{i}" for i in range(499)])
        doc = _make_doc_json(text=text, word_count=499)
        _write_doc(tmp_path, "test", "short.json", doc)

        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", tmp_path):
            chunks = mod.chunk_wa_documents()

        assert len(chunks) == 1

    def test_500_words_multiple_chunks(self, tmp_path):
        ""
        text = " ".join([f"word{i}" for i in range(500)])
        doc = _make_doc_json(text=text, word_count=500)
        _write_doc(tmp_path, "test", "medium.json", doc)

        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", tmp_path):
            chunks = mod.chunk_wa_documents()


        assert len(chunks) >= 2

    def test_chunk_ids_are_unique(self, tmp_path):
        ""
        long_text = " ".join([f"word{i}" for i in range(800)])
        doc = _make_doc_json(text=long_text, word_count=800)
        _write_doc(tmp_path, "test", "long.json", doc)

        from importlib import import_module

        mod = import_module("xs-l3-index")

        with patch.object(mod, "WHATSAPP_DOCUMENTS_DIR", tmp_path):
            chunks = mod.chunk_wa_documents()

        ids = [c.id for c in chunks]
        assert len(ids) == len(set(ids)), "Chunk IDs must be unique"
