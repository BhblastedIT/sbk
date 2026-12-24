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


def problemi_motore(testo: str) -> list[str]:
    ""
    fuori = []
    m = re.search(r"static let verbiAmmessiNelBanco: Set<String> = (\[[^\]]*\])", testo)
    if not m:
        fuori.append("manca l'elenco dei verbi ammessi nel banco")
    elif m.group(1) != "[]":
        fuori.append(f"l'elenco dei verbi ammessi non è vuoto: {m.group(1)}")
    if "func rifiutoNelBanco(" not in testo:
        fuori.append("manca il rifiuto nel banco")
        return fuori
    rifiuto = corpo_di(testo, "func rifiutoNelBanco(")
    if "Store.bancoConStatoFinto" not in rifiuto:
        fuori.append("il rifiuto non guarda Store.bancoConStatoFinto")
    if "verbiAmmessiNelBanco.contains" not in rifiuto:
        fuori.append("il rifiuto non guarda l'elenco degli ammessi")
    if '"verbi-rifiutati.txt"' not in rifiuto:
        fuori.append("il rifiuto non scrive verbi-rifiutati.txt")
    if "Process()" in rifiuto:
        fuori.append("il rifiuto lancia un processo")
    esegui = corpo_di(testo, "private func esegui(")
    prima = esegui.split("Process()")[0]
    if "Motore.rifiutoNelBanco(argomenti)" not in prima or "return rifiuto" not in prima:
        fuori.append("esegui non rifiuta prima di lanciare il processo")

    if testo.count("Process()") != 1:
        fuori.append(
            f"Motore.swift lancia processi in {testo.count('Process()')} punti, atteso uno solo (esegui)"
        )
    for f in ("func chiedi(", "func chiediSubito("):
        if "esegui(argomenti" not in corpo_di(testo, f):
            fuori.append(f"{f} non passa da esegui")
    return fuori


def problemi_banco(testo: str) -> list[str]:
    ""
    fuori = []
    if "Motore.scenaDelBanco(scena.nome)" not in testo:
        fuori.append("il ciclo delle scene non dà il nome della scena al motore")
    if "Motore.scenaDelBanco(nome)" not in testo:
        fuori.append("il ciclo dei fogli non dà il nome del foglio al motore")
    if not re.search(r"Store\.bancoConStatoFinto \? statoMacFisso\(\"bene\"", testo):
        fuori.append(
            "le scene di Stato del Mac coi dati veri non prendono i dati fissi col banco finto"
        )
    return fuori


def test_il_rifiuto_nel_motore_e_completo():
    assert problemi_motore(leggi("Motore.swift")) == []


def test_il_banco_da_la_scena_e_non_usa_lo_stato_vero_del_mac():
    assert problemi_banco(leggi("main.swift")) == []


def test_lo_stato_finto_vuole_istantanea_e_stato():
    store = leggi("Store.swift")
    corpo = store[store.index("static let bancoConStatoFinto") :][:400]
    assert 'a.contains("--istantanea") && a.contains("--stato")' in corpo


def test_nessun_altro_file_lancia_il_motore():
    ""


    fuori = []
    for f in sorted(SORGENTI.rglob("*.swift")):
        if f.name == "Motore.swift":
            continue
        t = f.read_text(encoding="utf-8")
        for m in re.finditer(r"Process\(\)", t):
            pezzo = t[m.end() : m.end() + 500]
            if re.search(r"\.py\b|bin/python|\"python3?\"|\"uv\"", pezzo):
                fuori.append(f"{f.relative_to(SORGENTI)}:{t[: m.start()].count(chr(10)) + 1}")
    assert fuori == []





LETTURE_DEL_BANCO = (
    "func caricaPosta(",
    "func caricaContoPosta(",
    "func caricaFirme(",
    "func caricaPagine(",
    "func caricaStrumenti(",
)


def problemi_fasce(motore: str, store: str, finestra: str) -> list[str]:
    ""
    fuori = []
    if not re.search(r"var rifiutataNelBanco\s*=\s*false", motore):
        fuori.append("la risposta del motore non dice se è un rifiuto del banco")
    elif "func rifiutoNelBanco(" in motore and "rifiutataNelBanco: true" not in corpo_di(
        motore, "func rifiutoNelBanco("
    ):
        fuori.append("il rifiuto non si segna come rifiuto")
    for firma in LETTURE_DEL_BANCO:
        if firma not in store:
            fuori.append(f"manca {firma}")
            continue

        corpo = re.sub(r"//[^\n]*", "", corpo_di(store, firma))
        i = corpo.find("r.rifiutataNelBanco")
        dopo = [corpo.find(x) for x in ("avviso =", "errore", "NonRilette = true")]
        dopo = [j for j in dopo if j >= 0]
        if i < 0 or (dopo and i > min(dopo)):
            fuori.append(f"{firma} non torna «niente» col rifiuto prima di scrivere errori o fasce")
    if "static let avvisoDellaScena" not in store or "var avvisoAVista" not in store:
        fuori.append("lo Store non sceglie la fascia da mostrare nel banco")
    else:
        vista = corpo_di(store, "var avvisoAVista")
        if "Store.bancoConStatoFinto" not in vista or "avvisoDellaScena" not in vista:
            fuori.append("la fascia nel banco finto non è solo quella della scena")
    if "let avviso = store.avvisoAVista" not in finestra:
        fuori.append("la finestra mostra la fascia senza passare da avvisoAVista")
    return fuori


def test_un_verbo_rifiutato_non_lascia_fasce():
    assert (
        problemi_fasce(leggi("Motore.swift"), leggi("Store.swift"), leggi("Finestra.swift")) == []
    )


def test_la_scena_che_vuole_la_fascia_la_mette_con_sb_avviso():
    ""
    store = leggi("Store.swift")
    riga = store[store.index("static let avvisoDellaScena") :][:200]
    assert 'environment["SB_AVVISO"]' in riga
    assert 'environment["SB_AVVISO"] { store.avviso = a }' in leggi("main.swift")


def test_i_controlli_vedono_le_fasce_di_prima():
    ""
    motore = "struct Motore {\n    struct Risposta {\n        let codice: Int32\n    }\n}\n"
    store = (
        "    func caricaContoPosta(rileggi: Bool = false) async {\n"
        '        let r = await motore.chiedi(["posta-conto"])\n'
        '        if r.codice == 0 { } else { avviso = "The inbox was not read." }\n    }\n'
    )
    trovati = problemi_fasce(motore, store, "if diPagina, let avviso = store.avviso {")
    assert "la risposta del motore non dice se è un rifiuto del banco" in trovati
    assert any("caricaContoPosta" in p for p in trovati)
    assert "la finestra mostra la fascia senza passare da avvisoAVista" in trovati


def test_i_controlli_vedono_un_motore_senza_rifiuto():
    ""
    prima = (
        "struct Motore {\n    func chiedi(_ argomenti: [String]) async -> Risposta { esegui(argomenti, scadenza: 1) }\n"
        "    func chiediSubito(_ argomenti: [String]) -> Risposta { esegui(argomenti, scadenza: 1) }\n"
        "    private func esegui(_ argomenti: [String], scadenza: TimeInterval) -> Risposta {\n"
        "        let p = Process()\n    }\n}\n"
    )
    trovati = problemi_motore(prima)
    assert "manca l'elenco dei verbi ammessi nel banco" in trovati
    assert "manca il rifiuto nel banco" in trovati
    ammessi = prima.replace(
        "struct Motore {",
        'struct Motore {\n    static let verbiAmmessiNelBanco: Set<String> = ["stato"]',
    )
    assert any("non è vuoto" in p for p in problemi_motore(ammessi))
