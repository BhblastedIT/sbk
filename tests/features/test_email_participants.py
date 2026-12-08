""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_XS = Path(__file__).resolve().parent.parent.parent / "tools" / "cross-source"
if str(_XS.parent) not in sys.path:
    sys.path.insert(0, str(_XS.parent))


def _load():
    spec = importlib.util.spec_from_file_location(
        "xs_l2_email_participants", _XS / "xs-l2-email-participants.py"
    )
    m = importlib.util.module_from_spec(spec)
    sys.modules["xs_l2_email_participants"] = m
    spec.loader.exec_module(m)
    return m


def test_email_regex_extracts_addresses():
    m = _load()
    found = m.EMAIL_RE.findall(
        "Nomeepa Cognomeepa <nomeepa@aziendauno-com.example>, nomeepb@x-io.example; noreply@y-co.example"
    )
    assert set(x.lower() for x in found) == {
        "nomeepa@aziendauno-com.example",
        "nomeepb@x-io.example",
        "noreply@y-co.example",
    }


def test_from_is_spoke_to_cc_is_received_minus_sender():

    m = _load()
    spoke = {x.lower() for x in m.EMAIL_RE.findall("a@x-com.example")}
    received = set()
    for fld in ("b@x-com.example, a@x-com.example", "c@x-com.example"):
        received |= {x.lower() for x in m.EMAIL_RE.findall(fld)}
    received -= spoke
    assert spoke == {"a@x-com.example"}
    assert received == {
        "b@x-com.example",
        "c@x-com.example",
    }
