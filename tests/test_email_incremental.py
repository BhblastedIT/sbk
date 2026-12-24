""






import importlib
import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_TOOLS_DIR = _PROJECT_ROOT / "tools"
_EMAIL_DIR = _TOOLS_DIR / "email"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))
if str(_EMAIL_DIR) not in sys.path:
    sys.path.insert(0, str(_EMAIL_DIR))


_spec = importlib.util.spec_from_file_location("em_l1_enrich", _EMAIL_DIR / "em-l1-enrich.py")
em_l1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(em_l1)


@pytest.fixture()
def enriched_dir(tmp_path, monkeypatch):
    ""
    d = tmp_path / "enriched"
    d.mkdir()
    monkeypatch.setattr(em_l1, "ENRICHED_DIR", d)
    return d


class TestWatermark:
    def test_load_empty(self, enriched_dir):
        wm = em_l1._load_watermark()
        assert wm == {}

    def test_save_and_load(self, enriched_dir):
        watermark = {
            "caselluno": "2025-01-15T10:00:00+00:00",
            "casellados": "2025-01-14T08:00:00+00:00",
        }
        em_l1._save_watermark(watermark)

        loaded = em_l1._load_watermark()
        assert loaded == watermark

    def test_load_corrupted(self, enriched_dir):
        wm_path = enriched_dir / "email-l1-watermark.json"
        wm_path.write_text("not json")
        wm = em_l1._load_watermark()
        assert wm == {}

    def test_save_overwrites(self, enriched_dir):
        em_l1._save_watermark({"acc1": "2025-01-01T00:00:00+00:00"})
        em_l1._save_watermark({"acc2": "2025-02-01T00:00:00+00:00"})
        loaded = em_l1._load_watermark()
        assert "acc2" in loaded
        assert "acc1" not in loaded


class TestIncrementaleTuttoPerId:
    ""





    @staticmethod
    def _casella(root, nome, righe):
        d = root / nome
        d.mkdir(parents=True, exist_ok=True)
        base = {
            "cc": "",
            "subject": "s",
            "thread_id": "t",
            "labels": "",
            "body_text": "ciao",
            "has_attachments": False,
            "attachments_json": "",
        }
        df = pd.DataFrame([{**base, **r} for r in righe])
        df["date"] = pd.to_datetime(df["date"], utc=True)
        df.to_parquet(d / "messages.parquet", index=False)

    @staticmethod
    def _lancia(monkeypatch, *argomenti):
        monkeypatch.setattr(sys, "argv", ["em-l1-enrich.py", *argomenti])
        em_l1.main()

    @pytest.fixture()
    def ambiente(self, tmp_path, monkeypatch, enriched_dir):
        dati = tmp_path / "emails"
        monkeypatch.setattr(em_l1, "DATA_DIR", dati)
        monkeypatch.setattr(em_l1, "acquire_pid_lock", lambda *a, **k: True)
        monkeypatch.setattr(em_l1, "mark_last_run", lambda *a, **k: None)
        allegato = '[{"filename": "contratto.pdf", "mime_type": "application/pdf", "size": 10, "attachment_id": "x"}]'
        self._casella(
            dati,
            "caselluno",
            [
                {"id": "a", "from_addr": "personauno@esempio.example", "to_addr": "titolare@esempio.example",
                 "date": "2026-10-10", "has_attachments": True, "attachments_json": allegato},
                {"id": "b", "from_addr": "personadue@esempio.example", "to_addr": "titolare@esempio.example",
                 "date": "2026-10-12"},
            ],
        )
        return dati, allegato

    def test_una_mail_recuperata_con_data_vecchia_entra(self, ambiente, monkeypatch, enriched_dir):
        dati, _ = ambiente
        self._lancia(monkeypatch, "--incremental")
        assert set(pd.read_parquet(enriched_dir / "email-l1-ids.parquet")["id"]) == {"a", "b"}

        self._casella(
            dati,
            "caselluno",
            [
                {"id": "a", "from_addr": "personauno@esempio.example", "to_addr": "titolare@esempio.example", "date": "2026-10-10"},
                {"id": "b", "from_addr": "personadue@esempio.example", "to_addr": "titolare@esempio.example", "date": "2026-10-12"},
                {"id": "c", "from_addr": "personatre@esempio.example", "to_addr": "titolare@esempio.example", "date": "2025-01-01"},
            ],
        )
        self._lancia(monkeypatch, "--incremental")
        contatti = pd.read_parquet(enriched_dir / "contacts.parquet")
        assert "personatre@esempio.example" in set(contatti["email"])

    def test_l_indice_degli_allegati_non_si_fida_di_un_id_tornato_libero(
        self, ambiente, monkeypatch
    ):
        ""


        con = em_l1.load_all_messages()
        senza = con.assign(has_attachments=False, attachments_json="")
        monkeypatch.setattr(em_l1, "id", lambda _o: 1, raising=False)
        assert len(em_l1.build_message_attachments(senza)) == 0
        assert len(em_l1.build_message_attachments(con)) == 1

    def test_gli_allegati_restano_di_tutte_le_mail(self, ambiente, monkeypatch, enriched_dir):
        dati, allegato = ambiente
        self._lancia(monkeypatch, "--incremental")
        assert len(pd.read_parquet(enriched_dir / "message_attachments.parquet")) == 1

        self._casella(
            dati,
            "caselluno",
            [
                {"id": "a", "from_addr": "personauno@esempio.example", "to_addr": "titolare@esempio.example",
                 "date": "2026-10-10", "has_attachments": True, "attachments_json": allegato},
                {"id": "b", "from_addr": "personadue@esempio.example", "to_addr": "titolare@esempio.example", "date": "2026-10-12"},
                {"id": "d", "from_addr": "personaquattro@esempio.example", "to_addr": "titolare@esempio.example",
                 "date": "2026-10-14", "has_attachments": True, "attachments_json": allegato},
            ],
        )
        self._lancia(monkeypatch, "--incremental")
        allegati = pd.read_parquet(enriched_dir / "message_attachments.parquet")
        assert sorted(allegati["msg_id"]) == ["a", "d"]

    def test_una_mail_tolta_dal_l0_non_resta_contata(self, ambiente, monkeypatch, enriched_dir):
        dati, _ = ambiente
        self._lancia(monkeypatch, "--incremental")
        assert "personadue@esempio.example" in set(
            pd.read_parquet(enriched_dir / "contacts.parquet")["email"]
        )

        self._casella(
            dati,
            "caselluno",
            [
                {"id": "a", "from_addr": "personauno@esempio.example", "to_addr": "titolare@esempio.example", "date": "2026-10-10"},
                {"id": "e", "from_addr": "personacinque@esempio.example", "to_addr": "titolare@esempio.example", "date": "2026-10-15"},
            ],
        )
        self._lancia(monkeypatch, "--incremental")
        contatti = set(pd.read_parquet(enriched_dir / "contacts.parquet")["email"])
        assert (
            "personadue@esempio.example" not in contatti
            and "personacinque@esempio.example" in contatti
        )

    def test_niente_di_nuovo_non_tocca_niente(self, ambiente, monkeypatch, enriched_dir):
        self._lancia(monkeypatch, "--incremental")
        contatti = enriched_dir / "contacts.parquet"
        mtime = contatti.stat().st_mtime_ns
        self._lancia(monkeypatch, "--incremental")
        assert contatti.stat().st_mtime_ns == mtime
