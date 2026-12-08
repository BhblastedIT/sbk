""



import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools"))

from edge import errors as edge_errors  # noqa: E402
from truth.receipt import Outcome  # noqa: E402


def test_edge_outcome_strings_are_subset_of_receipt_outcome():
    valid = {o.value for o in Outcome}
    edge_strings = {
        v for k, v in vars(edge_errors).items() if k.startswith("OUTCOME_") and isinstance(v, str)
    }
    assert edge_strings, "no OUTCOME_* constant found in edge.errors"
    missing = edge_strings - valid
    assert not missing, f"stringhe-esito edge fuori da truth.receipt.Outcome: {missing}"


def test_error_table_outcomes_are_valid_outcomes():
    valid = {o.value for o in Outcome}
    for policy in edge_errors.ERROR_TABLE:
        assert policy.outcome in valid, f"{policy}: outcome {policy.outcome!r} not valid"
