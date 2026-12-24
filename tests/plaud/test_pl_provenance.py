""









import pytest

from tools.plaud.pl_provenance import (
    WriteLedger,
    normalize_override,
    resolve_provenance,
)
from tools.plaud.pl_types import Provenance






def test_plaud_native_quando_nessuna_traccia():

    prov = resolve_provenance("file_A", 1000, overrides={}, write_ledger=WriteLedger())
    assert prov is Provenance.PLAUD_NATIVE


def test_machine_written_su_chiave_esatta():

    ledger = WriteLedger()
    ledger.append("file_A", 1000, ts_ms=1_700_000_000_000, new_label="Persona Uno")
    prov = resolve_provenance("file_A", 1000, overrides={}, write_ledger=ledger)
    assert prov is Provenance.MACHINE_WRITTEN


def test_owner_reviewed_vince_su_machine_written():

    ledger = WriteLedger()
    ledger.append("file_A", 1000, ts_ms=1_700_000_000_000, new_label="ipotesi-macchina")
    overrides = {"Speaker 1": "Persona Uno"}
    prov = resolve_provenance("file_A", 1000, overrides=overrides, write_ledger=ledger)
    assert prov is Provenance.OWNER_REVIEWED


def test_unknown_senza_file_id():

    assert resolve_provenance(None, 1000) is Provenance.UNKNOWN
    assert resolve_provenance("", 1000) is Provenance.UNKNOWN







def test_ritrascrizione_a_nuova_versione_torna_native():

    ledger = WriteLedger()
    ledger.append("file_A", 1000, ts_ms=1_700_000_000_000, new_label="ipotesi-macchina")
    assert (
        resolve_provenance("file_A", 2000, overrides={}, write_ledger=ledger)
        is Provenance.PLAUD_NATIVE
    )


def test_version_ms_ignoto_con_ledger_sul_file_e_unknown():

    ledger = WriteLedger()
    ledger.append("file_A", 1000, ts_ms=1_700_000_000_000, new_label="x")
    assert (
        resolve_provenance("file_A", None, overrides={}, write_ledger=ledger) is Provenance.UNKNOWN
    )


def test_version_ms_ignoto_senza_ledger_e_native():

    assert (
        resolve_provenance("file_B", None, overrides={}, write_ledger=WriteLedger())
        is Provenance.PLAUD_NATIVE
    )


def test_override_macchina_non_conta_come_owner_reviewed():

    overrides = {
        "Speaker 1": {"identity": "ipotesi", "provenance": "MACHINE_WRITTEN"},
    }

    prov = resolve_provenance("file_A", 1000, overrides=overrides, write_ledger=WriteLedger())
    assert prov is not Provenance.OWNER_REVIEWED
    assert prov is Provenance.PLAUD_NATIVE







def test_ledger_append_e_immutabilita():
    ledger = WriteLedger()
    entry = ledger.append(
        "file_A",
        1000,
        ts_ms=1_700_000_000_000,
        speaker_id="Speaker 1",
        old_label="Speaker 1",
        new_label="Persona Uno",
    )
    assert len(ledger) == 1
    assert entry["file_id"] == "file_A"
    assert entry["version_ms"] == 1000
    assert entry["ts_ms"] == 1_700_000_000_000
    assert entry["provenance"] == Provenance.MACHINE_WRITTEN.value

    ledger.append("file_A", 1000, ts_ms=1_700_000_000_500, new_label="Nomeuno C.")
    assert len(ledger) == 2
    assert len(ledger.entries_for("file_A")) == 2


def test_ledger_find_matcha_solo_chiave_esatta():
    ledger = WriteLedger()
    ledger.append("file_A", 1000, ts_ms=1, new_label="a")
    ledger.append("file_A", 2000, ts_ms=2, new_label="b")
    assert ledger.find("file_A", 1000)["new_label"] == "a"
    assert ledger.find("file_A", 2000)["new_label"] == "b"
    assert ledger.find("file_A", 3000) is None
    assert ledger.find("file_A", None) is None
    assert ledger.has_file("file_A") is True
    assert ledger.has_file("file_Z") is False


def test_ledger_find_ritorna_ultima_su_chiave_duplicata():

    ledger = WriteLedger()
    ledger.append("file_A", 1000, ts_ms=1, new_label="vecchia")
    ledger.append("file_A", 1000, ts_ms=2, new_label="nuova")
    assert ledger.find("file_A", 1000)["new_label"] == "nuova"


def test_ledger_append_richiede_file_id():
    with pytest.raises(ValueError):
        WriteLedger().append("", 1000, ts_ms=1)


def test_ledger_jsonl_roundtrip():
    ledger = WriteLedger()
    ledger.append("file_A", 1000, ts_ms=1, new_label="Nomeuno")
    ledger.append("file_B", 2000, ts_ms=2, new_label="Nomeprv")
    restored = WriteLedger.from_jsonl(ledger.to_jsonl())
    assert len(restored) == 2
    assert restored.find("file_B", 2000)["new_label"] == "Nomeprv"


def test_ledger_persistenza_append_line(tmp_path):
    path = tmp_path / "write-ledger.jsonl"
    ledger = WriteLedger()
    entry = ledger.append("file_A", 1000, ts_ms=1, new_label="Nomeuno")
    ledger.append_line(path, entry)
    entry2 = ledger.append("file_A", 2000, ts_ms=2, new_label="Nomeuno V2")
    ledger.append_line(path, entry2)

    reloaded = WriteLedger.load(path)
    assert len(reloaded) == 2
    assert reloaded.has_write("file_A", 2000) is True
    assert reloaded.has_write("file_A", 9999) is False


def test_ledger_load_file_assente_e_vuoto(tmp_path):
    reloaded = WriteLedger.load(tmp_path / "non-esiste.jsonl")
    assert len(reloaded) == 0


def test_as_ledger_accetta_lista_di_dict():

    rows = [{"file_id": "file_A", "version_ms": 1000, "ts_ms": 1, "provenance": "MACHINE_WRITTEN"}]
    prov = resolve_provenance("file_A", 1000, overrides={}, write_ledger=rows)
    assert prov is Provenance.MACHINE_WRITTEN







def test_normalize_override_str_legacy():

    out = normalize_override("Persona Uno")
    assert out["identity"] == "Persona Uno"
    assert out["provenance"] is Provenance.OWNER_REVIEWED


def test_normalize_override_dict_senza_provenance_e_owner():

    out = normalize_override({"identity": "Persona Uno"})
    assert out["identity"] == "Persona Uno"
    assert out["provenance"] is Provenance.OWNER_REVIEWED


def test_normalize_override_dict_con_provenance_macchina():
    out = normalize_override({"identity": "ipotesi", "provenance": "MACHINE_WRITTEN"})
    assert out["provenance"] is Provenance.MACHINE_WRITTEN


def test_normalize_override_dict_usa_name_come_fallback():
    out = normalize_override({"name": "Nomeprv"})
    assert out["identity"] == "Nomeprv"


def test_normalize_override_provenance_invalida_ricade_su_default():
    out = normalize_override({"identity": "x", "provenance": "NOPE"})
    assert out["provenance"] is Provenance.OWNER_REVIEWED


def test_normalize_override_forma_sconosciuta_e_unknown():
    out = normalize_override(12345)
    assert out["identity"] == ""
    assert out["provenance"] is Provenance.UNKNOWN


def test_resolve_con_overrides_multipli_uno_owner():

    overrides = {
        "Speaker 1": {"identity": "ipotesi", "provenance": "MACHINE_WRITTEN"},
        "Speaker 2": "Nomeprv",
    }
    prov = resolve_provenance("file_A", 1000, overrides=overrides, write_ledger=WriteLedger())
    assert prov is Provenance.OWNER_REVIEWED
