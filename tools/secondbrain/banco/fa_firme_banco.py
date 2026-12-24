""























from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

QUI = Path(__file__).resolve().parent
RADICE = QUI.parents[2]
LINGUE = ("en", "it")
STATI = ("pieno", "niente", "docusign-giu")
ADESSO = datetime(2026, 12, 9, 9, 30)
CASELLA = "firme@casella-uno.invalid"
MIA = "titolare@casella-uno.invalid"
INDIRIZZO = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")


class _Fisso(datetime):
    ""

    @classmethod
    def now(cls, tz=None):
        base = cls.fromtimestamp(ADESSO.timestamp())
        return base.astimezone(tz) if tz else base


def _sotto(percorso: Path, radice: Path) -> None:
    if not Path(percorso).resolve().is_relative_to(radice.resolve()):
        raise SystemExit(f"stopped: {percorso} is not in the temporary folder {radice}")



PAROLE = {
    "en": {
        "titoli": (
            "Test contract one",
            "Test contract two",
            "Test contract three",
            "Test contract four",
        ),
        "dopo": ("Test agreement five", "Test agreement six"),
        "tolti": ("Test contract seven", "Test contract eight"),
        "posta": "Test contract nine",


        "da": "Person A",
        "prima": "Person B",
        "perche": "A test reason.",
        "azienda": "Company A",
    },
    "it": {
        "titoli": (
            "Contratto di prova uno",
            "Contratto di prova due",
            "Contratto di prova tre",
            "Contratto di prova quattro",
        ),
        "dopo": ("Accordo di prova cinque", "Accordo di prova sei"),
        "tolti": ("Contratto di prova sette", "Contratto di prova otto"),
        "posta": "Contratto di prova nove",
        "da": "Persona A",
        "prima": "Persona B",
        "perche": "Un perché di prova.",
        "azienda": "Azienda A",
    },
}


def _iso(giorni_fa: float) -> str:
    ""
    d = datetime.fromtimestamp((ADESSO - timedelta(days=giorni_fa)).timestamp(), UTC)
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def _busta(bid: str, oggetto: str, giorni_fa: float, w: dict, mio: str, altri=()) -> dict:
    ""
    ordine = str(len(altri) + 1)
    firmatari = [{"email": MIA, "name": w["da"], "routingOrder": ordine, "status": mio}]
    firmatari += [
        {"email": f"altra.persona{i}@esempio.invalid", "name": w["prima"], "routingOrder": str(i)}
        | {"status": stato}
        for i, stato in enumerate(altri, start=1)
    ]
    return {
        "envelopeId": bid,
        "emailSubject": f"Complete with Docusign: {oggetto}.pdf",
        "status": "sent",
        "sentDateTime": _iso(giorni_fa),
        "sender": {"userName": w["da"]},
        "recipients": {"signers": firmatari},
    }


def _mail(thread: str, oggetto: str, giorni_fa: float, w: dict) -> dict:
    ""
    return {
        "casella": CASELLA,
        "id": f"{thread}-{giorni_fa}",
        "thread": thread,
        "data": int((ADESSO - timedelta(days=giorni_fa)).timestamp()),
        "da": f"{w['da']} via Docusign <dse@docusign.invalid>",
        "oggetto": oggetto,
        "etichette": ["INBOX"],
    }


def _dati(stato: str, w: dict) -> tuple[list[dict] | None, list[dict], list[dict]]:
    ""
    if stato == "niente":
        return [], [], []
    if stato == "docusign-giu":
        oggetto = f"Complete with Docusign: {w['posta']}.pdf"
        return (
            None,
            [_mail("t-nove", oggetto, 5, w), _mail("t-nove", "Reminder: " + oggetto, 2, w)],
            [],
        )
    buste, mail = [], []
    for i, (titolo, giorni) in enumerate(zip(w["titoli"], (0, 1, 8, 36), strict=True), start=1):
        buste.append(_busta(f"busta-{i}", titolo, giorni, w, "delivered" if i % 2 else "sent"))
        oggetto = f"Complete with Docusign: {titolo}.pdf"
        mail.append(_mail(f"t-{i}", oggetto, giorni, w))
        if giorni > 5:
            mail.append(_mail(f"t-{i}", "Reminder: " + oggetto, giorni / 2, w))
    for i, (titolo, giorni) in enumerate(zip(w["dopo"], (3, 12), strict=True), start=5):
        buste.append(_busta(f"busta-{i}", titolo, giorni, w, "created", altri=("sent",)))
    tolti = []
    for i, (titolo, giorni) in enumerate(zip(w["tolti"], (20, 6), strict=True), start=7):
        buste.append(_busta(f"busta-{i}", titolo, giorni + 10, w, "sent"))
        tolti.append(
            {
                "busta": f"busta-{i}",
                "titolo": titolo,
                "perche": w["perche"],
                "quando": (ADESSO - timedelta(days=giorni)).isoformat(timespec="seconds"),
            }
        )
    return buste, mail, tolti


def figlio(lingua: str, radice: Path) -> int:
    import pytest

    base = radice / lingua
    (base / "propri").mkdir(parents=True)
    os.environ.update(
        {
            "SB_LINGUA": lingua,
            "SB_INBOX_ZERO_DIR": str(base / "avvio"),
            "SBK_DATA_ROOT": str(base / "dati"),
            "SBK_PRIVATE_DIR": str(base / "propri"),
        }
    )
    sys.path.insert(0, str(RADICE / "tools" / "secondbrain"))
    import sb_firme

    _sotto(Path(sb_firme.__file__), RADICE)
    _sotto(sb_firme.IZ.DIR, radice)

    vietati = sorted(
        {a.split("@", 1)[1].split(".")[0] for a in sb_firme.MIE | {sb_firme.CASELLA_FIRME}}
    )
    w = PAROLE[lingua]
    fatti = {}
    for stato in STATI:
        mp = pytest.MonkeyPatch()
        cartella = base / stato
        cartella.mkdir()
        mp.setattr(sb_firme.IZ, "DIR", cartella)
        _sotto(sb_firme.IZ.DIR, radice)
        mp.setattr(sb_firme, "datetime", _Fisso)
        mp.setattr(sb_firme, "MIE", {MIA})
        mp.setattr(sb_firme, "CASELLA_FIRME", MIA)
        (cartella / "regole.json").write_text(
            json.dumps({"caselle": {"C1": CASELLA}, "mittenti": [], "speciali": []}),
            encoding="utf-8",
        )
        buste, mail, tolti = _dati(stato, w)

        def docusign(dal, buste=buste):
            if buste is None:
                raise TimeoutError("finto")
            return buste

        mp.setattr(sb_firme, "buste_docusign", docusign)
        mp.setattr(sb_firme, "mail_firme", lambda casella, giorni=90, mail=mail: list(mail))

        sb_firme._file_esclusi().write_text(
            json.dumps(tolti, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        d = sb_firme.stato(rileggi=True)
        mp.undo()
        testo = json.dumps(d, ensure_ascii=False)
        for nome in vietati:
            testo = re.sub(rf"\b{re.escape(nome)}\b", w["azienda"], testo, flags=re.I)
        fatti[f"firme-{stato}.{lingua}.json"] = json.loads(testo)
    (radice / f"uscita-{lingua}.json").write_text(
        json.dumps({"vietati": vietati, "file": fatti}, ensure_ascii=False), encoding="utf-8"
    )
    return 0


def controlla(testo: str, vietati: list[str]) -> list[str]:
    fuori = sorted({a for a in INDIRIZZO.findall(testo) if not a.endswith(".invalid")})
    basso = testo.lower()
    return fuori + [v for v in vietati if v and re.search(rf"\b{re.escape(v)}\b", basso)]


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--figlio":
        return figlio(sys.argv[2], Path(sys.argv[3]))
    uscita = Path(sys.argv[1]) if len(sys.argv) > 1 else QUI
    fatti: dict[str, dict] = {}
    errori = []
    with tempfile.TemporaryDirectory(prefix="banco-firme-") as t:
        for lingua in LINGUE:
            r = subprocess.run(
                [sys.executable, "-B", str(Path(__file__).resolve()), "--figlio", lingua, t],
                capture_output=True,
                text=True,
                timeout=600,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                check=False,
            )
            if r.returncode != 0:
                print(r.stderr[-3000:])
                raise SystemExit(
                    f"the signatures engine in {lingua} did not answer ({r.returncode})"
                )
            risposta = json.loads((Path(t) / f"uscita-{lingua}.json").read_text(encoding="utf-8"))
            for nome, d in risposta["file"].items():
                resto = controlla(json.dumps(d, ensure_ascii=False), risposta["vietati"])
                print(nome, "rimasti:", resto or "nessuno")
                if resto:
                    errori.append(nome)
                fatti[nome] = d
    if errori:
        print("nothing written: addresses or names are left in", ", ".join(errori))
        return 1
    uscita.mkdir(parents=True, exist_ok=True)
    for nome, d in fatti.items():
        (uscita / nome).write_text(
            json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8"
        )
    print("scritti", len(fatti), "file in", uscita)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
