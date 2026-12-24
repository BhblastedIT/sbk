""








import re
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]
SORGENTI = RADICE / "tools" / "secondbrain" / "app" / "Sources" / "SecondBrain"


def leggi(nome: str) -> str:
    return (SORGENTI / nome).read_text(encoding="utf-8")


def corpo_di(testo: str, firma: str) -> str:
    ""
    i = testo.index(firma)
    j = testo.index("{", i)
    livello = 0
    for k in range(j, len(testo)):
        if testo[k] == "{":
            livello += 1
        elif testo[k] == "}":
            livello -= 1
            if livello == 0:
                return testo[j : k + 1]
    raise AssertionError(f"graffa non chiusa dopo {firma}")


def senza_commenti(testo: str) -> str:
    return "\n".join(r.split("//")[0] for r in testo.splitlines())


def problemi(store: str, main: str, memoria: str) -> list[str]:
    ""
    fuori = []
    if not re.search(r"static var adessoDelBanco: Date\?", store):
        fuori.append("Store.swift: manca adessoDelBanco")
    if not re.search(r"static var adesso: Date \{ adessoDelBanco \?\? Date\(\) \}", store):
        fuori.append("Store.swift: adesso non ripiega sull'ora vera fuori dal banco")
    fai = senza_commenti(corpo_di(main, "static func fai(in cartella: URL"))
    if not re.search(
        r"if Store\.bancoConStatoFinto \{ Store\.adessoDelBanco = Quando\.data\(stato\.generato\) \}",
        fai,
    ):
        fuori.append("main.swift: fai non fissa adesso all'ora dello stato col banco finto")
    scena = senza_commenti(corpo_di(main, "static func scenaStatoMac("))
    if "Date()" in scena:
        fuori.append("main.swift: scenaStatoMac legge ancora l'orologio vero")
    if "Store.adesso" not in scena:
        fuori.append("main.swift: scenaStatoMac non usa Store.adesso")
    sette = senza_commenti(corpo_di(memoria, "static func setteGiorni("))
    if "Date()" in sette:
        fuori.append("StatoMacMemoria.swift: setteGiorni legge ancora l'orologio vero")
    if "Store.adesso" not in sette:
        fuori.append("StatoMacMemoria.swift: setteGiorni non usa Store.adesso")
    return fuori


def test_le_scene_di_stato_del_mac_non_leggono_l_orologio_vero():
    assert problemi(leggi("Store.swift"), leggi("main.swift"), leggi("StatoMacMemoria.swift")) == []


def test_adesso_del_banco_si_mette_in_un_posto_solo():
    ""
    posti = []
    for f in sorted(SORGENTI.rglob("*.swift")):
        for n, riga in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            codice = riga.split("//")[0]
            if re.search(r"adessoDelBanco\s*=[^=]", codice):
                posti.append(f"{f.name}:{n}")
    assert len(posti) == 1 and posti[0].startswith("main.swift:"), posti


def test_il_controllo_vede_l_orologio_vero():
    ""
    main = leggi("main.swift").replace(
        "Store.adesso.addingTimeInterval", "Date().addingTimeInterval"
    )
    memoria = leggi("StatoMacMemoria.swift").replace(
        "Store.adesso.timeIntervalSince1970", "Date().timeIntervalSince1970"
    )
    trovati = problemi(leggi("Store.swift"), main, memoria)
    assert any("scenaStatoMac legge ancora" in p for p in trovati), trovati
    assert any("setteGiorni legge ancora" in p for p in trovati), trovati
