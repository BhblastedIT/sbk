""







from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_XS_COMMON_PATH = _PROJECT_ROOT / "tools" / "cross-source" / "xs_l3_common.py"


class TestSBKDataMtimeInvalidation:
    ""

    def test_contacts_not_cached_property(self):
        ""
        import re

        source = _XS_COMMON_PATH.read_text()
        assert not re.search(r"@cached_property\s+def contacts\b", source), (
            "SBKData.contacts still uses @cached_property "
            "(should use _MtimeParquetProperty descriptor)"
        )

    def test_critical_properties_have_mtime(self):
        ""
        source = _XS_COMMON_PATH.read_text()
        for prop in ("contacts", "interactions", "threads", "relationship_facts"):
            assert "_mtime" in source, f"SBKData.{prop} missing mtime-based invalidation"
            assert "_MtimeParquetProperty" in source, (
                "SBKData missing _MtimeParquetProperty descriptor"
            )
