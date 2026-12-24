""



























from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

QUI = Path(__file__).resolve().parent
RADICE = QUI.parents[2]
LINGUE = ("en", "it")
STATI = (
    "a-posto",
    "da-portare",
    "arrivo",
    "prima-volta",
    "nuovi",
    "mittenti",
    "regole",
    "non-letta",
)

ADESSO = datetime(2026, 12, 9, 9, 30)
NOMI_CASELLE = ("uno", "due", "tre", "quattro", "cinque")


NOMI_CASELLE_EN = ("one", "two", "three", "four", "five")
CASELLE = [f"posta@casella-{n}.invalid" for n in NOMI_CASELLE]


def caselle_di(lingua: str) -> list[str]:
    if lingua == "en":
        return [f"mail@mailbox-{n}.invalid" for n in NOMI_CASELLE_EN]
    return [f"posta@casella-{n}.invalid" for n in NOMI_CASELLE]





PAROLE_INDIRIZZI = {
    "it": {
        "dominio": "esempio.invalid",
        "persona": "persona",
        "avvisi": "avvisi",
        "persona.nuova": "persona.nuova",
        "conti.n": "conti.n",
        "incontri.n": "incontri.n",
        "codice": "codice",
    },
    "en": {
        "dominio": "example.invalid",
        "persona": "person",
        "avvisi": "alerts",
        "persona.nuova": "person.new",
        "conti.n": "billing.n",
        "incontri.n": "events.n",
        "codice": "code",
    },
}
IND = PAROLE_INDIRIZZI["it"]



BUCHI = (3, 4, 11, 17, 18, 24)
INDIRIZZO = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")





class _Fisso(datetime):
    ""

    @classmethod
    def now(cls, tz=None):
        base = cls.fromtimestamp(ADESSO.timestamp())
        return base.astimezone(tz) if tz else base


def _sotto(percorso: Path, radice: Path) -> None:
    ""
    if not Path(percorso).resolve().is_relative_to(radice.resolve()):
        raise SystemExit(f"stopped: {percorso} is not in the temporary folder {radice}")


def _mittenti(casella: str, k: int, quanti: int, categorie: list[str]) -> list[dict]:
    ""
    giro = [c for c in categorie if c != "DA DECIDERE"] + ["DA DECIDERE"]
    out = []
    for i in range(quanti):
        cat = giro[i % len(giro)]
        out.append(
            {
                "casella": casella,
                "mittente": f"{IND['persona']}.c{k}n{i + 1}@{IND['dominio']}",
                "categoria": cat,
                "lista": cat not in ("PRINCIPALE", "DA DECIDERE"),
                "in_principale": cat == "PRINCIPALE" and i % 2 == 0,
                "mail_90gg": 3 + (i * 7) % 40,
                "motivo": "",
            }
        )
    return out


def _regole(mod, stato: str) -> dict:
    categorie = [c[0] for c in mod.CATEGORIE]
    mittenti = []
    for k, casella in enumerate(CASELLE, start=1):
        quanti = 200 if (stato == "mittenti" and k == 1) else 9
        mittenti += _mittenti(casella, k, quanti, categorie)
    return {
        "caselle": {f"C{k}": c for k, c in enumerate(CASELLE, start=1)},
        "categorie": categorie,
        "mittenti": mittenti,
        "speciali": [
            {
                "id": "S1",
                "casella": CASELLE[0],
                "query": f'from:{IND["avvisi"]}.n1@{IND["dominio"]} subject:"{IND["codice"]}"',
                "categoria": "@Notifiche",
                "mittente": f"{IND['avvisi']}.n1@{IND['dominio']}",
            }
        ],
        "da_togliere": [],
    }


def _vivo(IZ, dato: dict, mancano: dict[str, int], muta: str | None):
    ""

    etichette = {
        c: f"Label_{i}"
        for i, c in enumerate(dato["categorie"], start=1)
        if c not in IZ.SENZA_REGOLA
    }

    def leggi_vivo(casella: str, letture: int = 3):
        if casella == muta:
            raise TimeoutError("finto")
        voluti = IZ.compila(dato, casella)
        voluti = voluti[mancano.get(casella, 0) :]
        filtri = [
            {
                "id": f"filtro-{i}",
                "criteria": {"query": v["query"]},
                "action": IZ.azione(v["categoria"], etichette),
            }
            for i, v in enumerate(voluti)
        ]
        return filtri, dict(etichette), []

    return leggi_vivo



MODELLI_NUOVI = (
    ("persona.nuova", "Hello again", False),
    ("news.n", "This week in short", True),
    ("noreply.n", "Your report is ready", False),
    ("sales.n", "Quick question about your site", False),
    ("conti.n", "Invoice 1042", False),
    ("incontri.n", "Webinar next week", False),
)


def _nuovi(k: int, quanti: int) -> dict[str, dict]:
    out = {}
    for i in range(quanti):
        locale, oggetto, lista = MODELLI_NUOVI[i % len(MODELLI_NUOVI)]
        locale = IND.get(locale, locale)
        data = ADESSO - timedelta(hours=3 + i * 5)
        out[f"{locale}{k}x{i + 1}@{IND['dominio']}"] = {
            "mail": 1 + (i * 5) % 9,
            "oggetto": oggetto,
            "data": int(data.timestamp() * 1000),
            "lista": lista,
            "scritto_da_owner": i % 11 == 0,
        }
    return out



CONTI = {
    "a-posto": [
        (260, 41, 120, 30, 6, 60),
        (180, 22, 70, 12, 4, 50),
        (140, 9, 40, 8, 2, 40),
        (80, 5, 16, 4, 1, 24),
        (40, 2, 6, 1, 0, 12),
    ],
    "arrivo": [
        (300, 30, 110, 20, 5, 6),
        (200, 18, 60, 10, 3, 4),
        (150, 7, 35, 6, 1, 2),
        (50, 1, 8, 2, 0, 0),
        (0, 0, 0, 0, 0, 0),
    ],
    "nuovi": [
        (260, 41, 120, 30, 6, 30),
        (180, 22, 70, 12, 4, 20),
        (140, 9, 40, 8, 2, 12),
        (80, 5, 16, 4, 1, 6),
        (40, 2, 6, 1, 0, 2),
    ],
}


def _letture(stato: str) -> list[tuple]:
    return CONTI.get(stato, CONTI["a-posto"])


def _leggi_casella(stato: str, muta: str | None):
    numeri = dict(zip(CASELLE, _letture(stato), strict=True))

    def leggi_casella(casella: str, conosciuti: dict, ora=None, svc=None) -> dict:
        if casella == muta:
            raise TimeoutError("finto")
        a, nl, vecchie, schede, decidere, n_nuovi = numeri[casella]
        k = CASELLE.index(casella) + 1
        return {
            "casella": casella,
            "conto": {
                "in_arrivo": a,
                "non_lette": nl,
                "altre_schede": schede,
                "oltre_un_mese": vecchie,
                "da_decidere": decidere,
            },
            "nuovi": _nuovi(k, n_nuovi),
        }

    return leggi_casella


def _serie_passata(mod, stato: str) -> None:
    ""
    if stato == "prima-volta":
        return
    buchi = () if stato == "arrivo" else BUCHI
    oggi = _letture(stato)
    for g in range(29):
        if g in buchi:
            continue
        giorno = ADESSO - timedelta(days=29 - g)
        letto = giorno.replace(hour=9, minute=0).isoformat(timespec="seconds")
        caselle = []
        for casella, (a, nl, vecchie, *_resto) in zip(CASELLE, oggi, strict=True):

            in_piu = (29 - g) * (3 if a else 0)
            caselle.append(
                {
                    "casella": casella,
                    "conto": {
                        "in_arrivo": a + in_piu,
                        "non_lette": nl + (29 - g) % 5,
                        "oltre_un_mese": vecchie,
                    },
                }
            )
        mod.scrivi_serie({"letto": letto, "caselle": caselle})


def _storia(IZ, stato: str, en: bool) -> None:
    ""

    def q(giorni: float) -> str:
        return (ADESSO - timedelta(days=giorni)).isoformat(timespec="seconds")

    perche = "A test reason." if en else "Un perché di prova."
    c1, c2, c3 = CASELLE[0], CASELLE[1], CASELLE[2]
    voci = [
        {"quando": q(9), "azione": "annulla", "casella": c3, "rimesse": 12},
        {"quando": q(8), "azione": "pulizia", "esito": [{"casella": c2, "modificate": 42}]},
        {
            "quando": q(6),
            "azione": "applica",
            "esito": [{"casella": c1, "creati": 3, "togli_vecchi": [], "cancella_nostri": 1}],
        },
        {
            "quando": q(5),
            "azione": "sposta",
            "casella": c1,
            "mittente": f"{IND['persona']}.c1n3@{IND['dominio']}",
            "prima": "@Notifiche",
            "dopo": "PRINCIPALE",
            "perche": perche,
        },
        {
            "quando": q(4),
            "azione": "sposta",
            "casella": c2,
            "mittente": f"{IND['persona']}.c2n5@{IND['dominio']}",
            "prima": "DA DECIDERE",
            "dopo": "@Newsletter",
            "perche": perche,
        },
        {
            "quando": q(3),
            "azione": "applica",
            "esito": [
                {"casella": c1, "creati": 1, "togli_vecchi": [], "cancella_nostri": 0},
                {"casella": c2, "creati": 1, "togli_vecchi": [{}], "cancella_nostri": 0},
            ],
        },
        {"quando": q(2), "azione": "pulizia", "esito": [{"casella": c1, "modificate": 7}]},
        {
            "quando": q(1.5),
            "azione": "firme-escludi",
            "busta": "busta-prova",
            "titolo": "Test contract" if en else "Contratto di prova",
            "perche": perche,
        },
        {
            "quando": q(1),
            "azione": "sposta",
            "casella": c3,
            "mittente": f"{IND['persona']}.c3n2@{IND['dominio']}",
            "prima": "@Cold",
            "dopo": "@Notifiche",
            "perche": perche,
        },
    ]
    if stato != "regole":
        voci = [voci[2], voci[3], voci[6]]
    (IZ.DIR / "storia.jsonl").write_text(
        "".join(json.dumps(v, ensure_ascii=False) + "\n" for v in voci), encoding="utf-8"
    )


def figlio(lingua: str, radice: Path) -> int:
    ""
    import pytest

    global CASELLE, IND
    CASELLE = caselle_di(lingua)
    IND = PAROLE_INDIRIZZI[lingua]
    base = radice / lingua
    propri = base / "propri"
    propri.mkdir(parents=True)


    os.environ.update(
        {
            "SB_LINGUA": lingua,
            "SB_INBOX_ZERO_DIR": str(base / "avvio"),
            "SBK_DATA_ROOT": str(base / "dati"),
            "SBK_PRIVATE_DIR": str(propri),
        }
    )
    sys.path.insert(0, str(RADICE / "tools" / "secondbrain"))
    import sb_posta

    _sotto(Path(sb_posta.__file__), RADICE)
    _sotto(sb_posta.IZ.DIR, radice)
    sb_posta.datetime = _Fisso
    en = lingua == "en"
    fatti = {}
    for stato in STATI:
        mp = pytest.MonkeyPatch()
        cartella = base / stato
        cartella.mkdir()
        mp.setattr(sb_posta.IZ, "DIR", cartella)
        _sotto(sb_posta.IZ.DIR, radice)
        dato = _regole(sb_posta, stato)
        (cartella / "regole.json").write_text(
            json.dumps(dato, ensure_ascii=False), encoding="utf-8"
        )
        mancano = {CASELLE[0]: 2, CASELLE[1]: 1} if stato == "da-portare" else {}
        muta = CASELLE[2] if stato == "da-portare" else None
        mp.setattr(sb_posta.IZ, "leggi_vivo", _vivo(sb_posta.IZ, dato, mancano, muta))
        mp.setattr(sb_posta, "leggi_casella", _leggi_casella(stato, muta))
        _storia(sb_posta.IZ, stato, en)
        _serie_passata(sb_posta, stato)
        d = {"posta": sb_posta.stato()}
        if stato != "non-letta":
            d["conto"] = sb_posta.conto(rileggi=True)
        mp.undo()
        fatti[f"posta-{stato}.{lingua}.json"] = d
    vietati = sorted({d.split(".")[0] for d in sb_posta.DOMINI_TEAM})
    (radice / f"uscita-{lingua}.json").write_text(
        json.dumps({"vietati": vietati, "file": fatti}, ensure_ascii=False), encoding="utf-8"
    )
    return 0





def controlla(testo: str, vietati: list[str]) -> list[str]:
    ""
    fuori = sorted({a for a in INDIRIZZO.findall(testo) if not a.endswith(".invalid")})
    basso = testo.lower()
    return fuori + [v for v in vietati if v and re.search(rf"\b{re.escape(v)}\b", basso)]


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--figlio":
        return figlio(sys.argv[2], Path(sys.argv[3]))
    uscita = Path(sys.argv[1]) if len(sys.argv) > 1 else QUI
    fatti: dict[str, dict] = {}
    errori = []
    with tempfile.TemporaryDirectory(prefix="banco-posta-") as t:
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
                    f"the mail engine in {lingua} did not answer ({r.returncode})"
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
