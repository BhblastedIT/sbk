import AppKit
import SwiftUI













RegistroSezioni.prepara()

MainActor.assumeIsolated { AggancioProvaRicerca.metti() }
let argomenti = CommandLine.arguments






let proveDelNucleo = [
    "--prova-voce",
    "--prova-tasti", "--prova-cucitura", "--prova-dettaglio", "--prova-attivita", "--prova-progetti",
    "--prova-ricerca",
]
if let ignota = argomenti.dropFirst().first(where: { arg in
    arg.hasPrefix("--prova-") && !proveDelNucleo.contains(arg) && !RegistroSezioni.prove.contains(where: { $0.opzione == arg })
}) {
    let note = (proveDelNucleo + RegistroSezioni.prove.map(\.opzione)).joined(separator: ", ")
    FileHandle.standardError.write(Data(L.l("prova sconosciuta in questa build: \(ignota). Le prove che ci sono: \(note)\n", "unknown test in this build: \(ignota). The tests there are: \(note)\n").utf8))
    exit(2)
}
if argomenti.contains("--prova-voce") {

    let app = NSApplication.shared
    app.setActivationPolicy(.prohibited)
    Task { @MainActor in exit(await ProvaAttivita.voce() ? 0 : 1) }
    app.run()
} else if argomenti.contains("--prova-tasti") {

    let app = NSApplication.shared
    app.setActivationPolicy(.prohibited)
    Task { @MainActor in exit(await ProvaTasti.fai() ? 0 : 1) }
    app.run()
} else if let prova = RegistroSezioni.prove.first(where: { argomenti.contains($0.opzione) }) {

    let app = NSApplication.shared
    app.setActivationPolicy(.prohibited)
    Task { @MainActor in exit(prova.fai() ? 0 : 1) }
    app.run()
} else if argomenti.contains("--prova-cucitura") {

    let app = NSApplication.shared
    app.setActivationPolicy(.prohibited)
    let fileDiProva = argomenti.firstIndex(of: "--stato").flatMap { $0 + 1 < argomenti.count ? argomenti[$0 + 1] : nil }
    Task { @MainActor in
        guard let fileDiProva, let dati = FileManager.default.contents(atPath: fileDiProva),
              let stato = try? Stato.leggi(dati) else {
            FileHandle.standardError.write(L.l("errore: --prova-cucitura vuole --stato <file> che si legga\n", "error: --prova-cucitura needs a --stato <file> that can be read\n").data(using: .utf8)!)
            exit(2)
        }
        exit(await ProvaCucitura.fai(stato: stato, dati: dati) ? 0 : 1)
    }
    app.run()
} else if argomenti.contains("--prova-dettaglio") {

    let app = NSApplication.shared
    app.setActivationPolicy(.prohibited)

    let fileDiProva = argomenti.firstIndex(of: "--stato").flatMap { $0 + 1 < argomenti.count ? argomenti[$0 + 1] : nil }
    Task { @MainActor in
        if let fileDiProva {
            guard let dati = FileManager.default.contents(atPath: fileDiProva),
                  let stato = try? Stato.leggi(dati) else {
                FileHandle.standardError.write(L.l("errore: lo stato in \(fileDiProva) non si legge\n", "error: the state in \(fileDiProva) can't be read\n").data(using: .utf8)!)
                exit(2)
            }
            ProvaDettaglio.statoDiProva = stato
        }
        exit(ProvaDettaglio.fai() ? 0 : 1)
    }
    app.run()
} else if argomenti.contains("--prova-attivita") {

    let app = NSApplication.shared
    app.setActivationPolicy(.prohibited)
    Task { @MainActor in exit(await ProvaAttivita.fai() ? 0 : 1) }
    app.run()
} else if argomenti.contains("--prova-progetti") {


    let app = NSApplication.shared
    app.setActivationPolicy(.prohibited)
    Task { @MainActor in exit(await ProvaProgetti.fai() ? 0 : 1) }
    app.run()
} else if let i = argomenti.firstIndex(of: "--prova-ricerca") {



    let dato = i + 1 < argomenti.count && !argomenti[i + 1].hasPrefix("--") ? argomenti[i + 1] : nil
    let casi = dato ?? Store.radiceTrovata + "/tests/dati/ricerca_progetti_casi.json"
    if let prova = AggancioProvaRicerca.prova { exit(prova(casi)) }
    FileHandle.standardError.write(Data(L.l("questa build non ha la ricerca dei progetti\n", "this build has no project search\n").utf8))
    exit(2)
} else if argomenti.contains("--misura-lentezza") {


    let app = NSApplication.shared
    app.setActivationPolicy(.prohibited)
    Task { @MainActor in exit(await ProvaLentezza.fai() ? 0 : 1) }
    app.run()
} else if argomenti.contains("--controlla-decidere") {


    let app = NSApplication.shared
    app.setActivationPolicy(.prohibited)
    Task { @MainActor in exit(await ProvaDecidere.fai() ? 0 : 1) }
    app.run()
} else if let i = argomenti.firstIndex(of: "--istantanea"), i + 1 < argomenti.count {
    let cartella = URL(fileURLWithPath: argomenti[i + 1])
    let fileStato = argomenti.firstIndex(of: "--stato").flatMap { $0 + 1 < argomenti.count ? argomenti[$0 + 1] : nil }
    let app = NSApplication.shared
    app.setActivationPolicy(.prohibited)
    Task { @MainActor in
        let ok = await Istantanea.fai(in: cartella, fileStato: fileStato)
        exit(ok ? 0 : 1)
    }
    app.run()
} else {
    SBKApp.main()
}

@MainActor
enum Istantanea {
    struct Scena {
        let nome: String
        let prepara: (Store) -> Void
    }




    struct StatoDelBanco: Decodable {




        let stato_per_scena: [String: Lieve<Stato>]?

        let modifiche: CampoLieve<RispostaModifiche>?
    }



    static let indirizziDellaScena30: [String] = Array([
        "https://www.example.com/reel/EXAMPLE1/",
        "https://www.example.com/post/EXAMPLE2",
    ].prefix(2))


    static var statoDelFile: Stato?


    static var statoMacVero: StatoMac?




    static func statoMacFisso(_ nome: String, radice: String, ambiente: Bool) -> StatoMac? {
        let dalBanco = ambiente ? ProcessInfo.processInfo.environment["SB_STATO_MAC"] : nil
        let percorso = dalBanco ?? radice + "/tools/secondbrain/banco/stato-mac-\(nome).\(L.l("it", "en")).json"
        guard let dati = FileManager.default.contents(atPath: percorso), let s = StatoMac.leggi(dati) else {
            FileHandle.standardError.write("fixed stato-mac not read: \(percorso)\n".data(using: .utf8)!)
            return nil
        }
        return s
    }






    static func strumentiDelBanco(_ s: Store, dati: String, scena: Bool = true) {
        guard Store.bancoConStatoFinto else { return }
        let percorso = s.radice + "/tools/secondbrain/banco/strumenti-\(dati).\(L.inglese ? "en" : "it").json"
        if let d = FileManager.default.contents(atPath: percorso), let st = try? JSONDecoder().decode(Strumenti.self, from: d) {
            s.strumenti = st
            s.erroreStrumenti = nil
        } else {
            FileHandle.standardError.write("fixed tools not read: \(percorso)\n".data(using: .utf8)!)
            if scena { scenaFallita = "strumenti-\(dati)" }
        }
    }





    static func scenaStatoMac(_ s: Store, vista: VistaStatoMac, setteGiorni: Bool = false, fisso: String? = nil,
                              senzaVerbo: Bool = false, salto: String? = nil, nonRisponde: Bool = false) {
        s.sezione = .strumenti
        s.ispettore = false
        s.vistaStatoMac = vista
        s.memoriaSetteGiorni = setteGiorni
        s.erroreStatoMac = nil
        s.schedaStrumenti = salto

        strumentiDelBanco(s, dati: fisso == "non-va" || fisso == "rotto" ? "non-va" : "bene")
        if senzaVerbo {
            s.statoMacFisso = true
            s.statoMac = nil
            s.statoMacLettoAlle = nil

            s.erroreStatoMac = StatoMac.fraseManca
        } else if let fisso {
            s.statoMacFisso = true
            s.statoMac = statoMacFisso(fisso, radice: s.radice, ambiente: fisso == "bene" && !nonRisponde)
            if s.statoMac == nil { s.erroreStatoMac = "banco: stato-mac-\(fisso).json" }
            if nonRisponde, let m = s.statoMac {
                s.statoMacLettoAlle = Store.adesso.addingTimeInterval(-25 * 60)
                s.erroreStatoMac = StatoMac.fraseNonLetta(Data(), scaduto: true, parole: m.parole)
            }
        } else {
            s.statoMacFisso = false


            s.statoMac = Store.bancoConStatoFinto ? statoMacFisso("bene", radice: s.radice, ambiente: false) : statoMacVero
        }
    }
    static var statiPerScena: [String: Stato] = [:]
    static var modificheFinte: RispostaModifiche?

    static var impostazioniFinte: Data?





    static func impostazioniDelBanco(_ s: Store) -> Data? {
        if let d = impostazioniFinte { return d }
        let lingua = L.inglese ? "en" : "it"
        return FileManager.default.contents(atPath: s.radice + "/tools/secondbrain/banco/impostazioni.\(lingua).json")
    }



    static let sceneFinestraImpostazioni: Set<String> = Set(["43-impostazioni-finestra", "150-impostazioni-rifiuto",
                                                             "172-permessi-avvisi"] + scenePermessi.map(\.nome))


    static func permessoAvvisiDelBanco(predefinito: Avvisi.Permesso) -> Avvisi.Permesso {
        switch ProcessInfo.processInfo.environment["SB_PERMESSO_AVVISI"] {
        case "dato": .dato
        case "da-dare": .daChiedere
        case "negato": .negato
        default: predefinito
        }
    }





    struct ScenaPermessi {
        let nome: String
        let dati: String
        var fase: (RispostaPermessi) -> FaseGuida = { _ in .normale }
        var elenco = false
        var richiesta = false
    }

    static let scenePermessi: [ScenaPermessi] = [

        ScenaPermessi(nome: "160-permessi-tutti", dati: "tutti"),

        ScenaPermessi(nome: "161-permessi-guida", dati: "guida"),

        ScenaPermessi(nome: "162-permessi-aspetto", dati: "guida") { r in Istantanea.sulProssimo(r, .aspetta) },

        ScenaPermessi(nome: "163-permessi-fatto", dati: "fatto") { r in Istantanea.esito(r) { $0.dato_il != nil } },

        ScenaPermessi(nome: "164-permessi-ancora-spento", dati: "spento") { r in Istantanea.sulProssimo(r, .spento) },

        ScenaPermessi(nome: "165-permessi-misura-da-fuori", dati: "richiesta", fase: { r in
            Istantanea.sulProssimo(r, .tornato)
        }, richiesta: true),

        ScenaPermessi(nome: "166-permessi-da-riaprire", dati: "riaprire", fase: { r in
            Istantanea.esito(r) { $0.da_riaprire }
        }, elenco: true),

        ScenaPermessi(nome: "167-permessi-saltato", dati: "saltato", elenco: true),

        ScenaPermessi(nome: "168-permessi-vecchia", dati: "vecchia"),

        ScenaPermessi(nome: "169-permessi-menu", dati: "menu"),

        ScenaPermessi(nome: "170-permessi-tutti-oggi", dati: "oggi"),

        ScenaPermessi(nome: "171-permessi-elenco", dati: "guida", elenco: true),

        ScenaPermessi(nome: "173-permessi-mai-controllata", dati: "mai", elenco: true),
    ]

    enum SulProssimo { case aspetta, tornato, spento }


    static func sulProssimo(_ r: RispostaPermessi, _ come: SulProssimo) -> FaseGuida {
        guard let p = r.prossimo else { return FaseGuida.normale }
        switch come {
        case .aspetta: return FaseGuida.aspetto(app: p.app, voce: p.voce, tornato: false)
        case .tornato: return FaseGuida.aspetto(app: p.app, voce: p.voce, tornato: true)
        case .spento: return FaseGuida.ancoraSpento(app: p.app, voce: p.voce)
        }
    }


    static func esito(_ r: RispostaPermessi, _ quale: (VocePermessoGuidato) -> Bool) -> FaseGuida {
        for s in r.app {
            if let v = s.voci.first(where: { $0.serve_qui && quale($0) }) {
                return .esito(app: s.id, voce: v.id, testo: GuidaPermessi.testoEsito(v, scheda: s, r))
            }
        }
        return .normale
    }


    static func scenaPermessi(_ s: Store, _ nome: String) {
        guard let p = scenePermessi.first(where: { $0.nome == nome }) else { return }
        preparaPermessi(s, dati: p.dati, fase: p.fase, elenco: p.elenco, richiesta: p.richiesta)
    }


    static func preparaPermessi(_ s: Store, dati: String, fase: (RispostaPermessi) -> FaseGuida = { _ in .normale },
                                elenco: Bool = false, richiesta: Bool = false) {
        let g = s.guidaPermessi
        g.fisso = true
        g.errore = nil
        g.inCorso = false
        g.elencoAperto = elenco
        g.richiestaDal = richiesta ? Date() : nil
        let percorso = s.radice + "/tools/secondbrain/banco/permessi-\(dati).\(L.inglese ? "en" : "it").json"
        if let d = FileManager.default.contents(atPath: percorso), let r = RispostaPermessi.leggi(d) {
            g.risposta = r
            g.nonDisponibile = false
            g.fase = fase(r)
        } else {
            FileHandle.standardError.write("fixed permissions not read: \(percorso)\n".data(using: .utf8)!)
            g.risposta = nil
            g.nonDisponibile = true
            g.fase = .normale
        }
        s.schedaImpostazioni = "permessi"
        s.ispettore = false
    }





    static let sceneFirme = ["24", "220", "221", "222"]

    static func scenaFirme(_ s: Store, dati: String, esclusiAperti: Bool = false) {
        s.sezione = .firme
        s.ispettore = false
        s.firmeInLettura = false
        BancoFirme.esclusiAperti = esclusiAperti
        let percorso = s.radice + "/tools/secondbrain/banco/firme-\(dati).\(L.inglese ? "en" : "it").json"
        if let d = FileManager.default.contents(atPath: percorso), let f = try? JSONDecoder().decode(Firme.self, from: d) {
            s.firme = f
            s.erroreFirme = nil
        } else {
            FileHandle.standardError.write("fixed signatures not read: \(percorso)\n".data(using: .utf8)!)
            s.firme = nil
            s.erroreFirme = "banco: firme-\(dati)"

            scenaFallita = "firme-\(dati)"
        }
    }



    static var scenaFallita: String?






    static let scenePosta = ["23", "210", "211", "212", "213", "214", "215", "216"]



    struct PostaFinta: Decodable {
        let posta: Posta
        let conto: ContoPosta?
    }

    static func scenaPosta(_ s: Store, dati: String, vista: VistaPosta, categoria: String? = nil) {
        s.sezione = .posta
        s.ispettore = false
        s.vistaPosta = vista
        s.postaCasella = nil
        s.postaCerca = ""
        s.postaInCorso = false
        s.contoInLettura = false
        BancoPosta.categoria = categoria
        let percorso = s.radice + "/tools/secondbrain/banco/posta-\(dati).\(L.inglese ? "en" : "it").json"
        if let d = FileManager.default.contents(atPath: percorso), let f = try? JSONDecoder().decode(PostaFinta.self, from: d) {
            s.posta = f.posta
            s.contoPosta = f.conto
            s.errorePosta = nil
        } else {
            FileHandle.standardError.write("fixed mail not read: \(percorso)\n".data(using: .utf8)!)
            s.posta = nil
            s.contoPosta = nil
            s.errorePosta = "banco: posta-\(dati)"
        }
    }



    static let scenePagine = ["25", "26", "27", "70", "71", "72", "73", "74", "250"]


    static let sceneProgetti = ["270", "271", "272", "273", "274", "275", "276", "277", "278", "279", "280", "281"]


    static let sceneCose = ["31", "32", "33"]


    static func scenaProgetti(_ s: Store, pannello: Bool, intero: Bool, programma: Bool = false, vista: String? = nil,
                              linguetta: String? = nil, foglio: String? = nil, scelto: String? = nil) {
        s.ispettore = false
        if !ProgettiDati.condiviso.banco(s, pannello: pannello, intero: intero, programma: programma, vista: vista,
                                         linguetta: linguetta, foglio: foglio, scelto: scelto) {
            FileHandle.standardError.write("bench projects not read\n".data(using: .utf8)!)
            scenaFallita = "progetti"
        }
    }





    static func scenaPagine(_ s: Store, dati: String) {
        s.pagineInLettura = false
        s.pagineNonRilette = false
        let percorso = s.radice + "/tools/secondbrain/banco/pagine-\(dati).\(L.inglese ? "en" : "it").json"
        if let d = FileManager.default.contents(atPath: percorso), let p = try? JSONDecoder().decode(Pagine.self, from: d) {
            s.pagine = p
            s.errorePagine = nil
        } else {
            FileHandle.standardError.write("fixed pages not read: \(percorso)\n".data(using: .utf8)!)
            s.pagine = nil
            s.errorePagine = "banco: pagine-\(dati)"
            scenaFallita = "pagine-\(dati)"
        }
    }



    static func scenaPagineVuote(_ s: Store) {
        s.sezione = .pagine
        s.ispettore = false
        s.paginaAperta = nil
        s.paginaScelta = nil
        s.tagPagine = nil
        s.filtroPagine = nil
        scenaPagine(s, dati: "vuoto")
    }



    static let stepDellaFoto = "l0_download"

    static func fai(in cartella: URL, fileStato: String?) async -> Bool {
        try? FileManager.default.createDirectory(at: cartella, withIntermediateDirectories: true)
        let store = Store()


        store.modoIstantanea = true


        store.filtroInspiration = .partenza
        store.vistaInspiration = nil
        store.pannelloFiltriInspiration = false
        if let fileStato {
            guard let dati = FileManager.default.contents(atPath: fileStato),
                  let stato = try? Stato.leggi(dati) else {
                FileHandle.standardError.write(L.l("errore: lo stato in \(fileStato) non si legge\n", "error: the state in \(fileStato) can't be read\n").data(using: .utf8)!)
                return false
            }
            store.stato = stato
            store.lettoAlle = Quando.data(stato.generato)

            if Store.bancoConStatoFinto { Store.adessoDelBanco = Quando.data(stato.generato) }

            if let v = stato.vocabolario { Vocabolario.voci = v }



            for leggi in RegistroSezioni.dalBanco { leggi(dati) }
            if let inPiu = try? JSONDecoder().decode(StatoDelBanco.self, from: dati) {
                statiPerScena = (inPiu.stato_per_scena ?? [:]).compactMapValues(\.valore)

                if let grezzo = (try? JSONSerialization.jsonObject(with: dati)) as? [String: Any],
                   let perScena = grezzo["stato_per_scena"] as? [String: Any] {
                    for (nome, radice) in perScena {
                        if let radice = radice as? [String: Any] { statiPerScena[nome]?.prendiCampiInPiu(radice) }
                    }
                }
                modificheFinte = inPiu.modifiche?.valore
            }
            statoDelFile = stato
            if let grezzo = (try? JSONSerialization.jsonObject(with: dati)) as? [String: Any],
               let imp = grezzo["impostazioni"] {
                impostazioniFinte = try? JSONSerialization.data(withJSONObject: imp)
            }
        } else {
            await store.aggiorna()
        }
        guard let stato = store.stato else {
            FileHandle.standardError.write(L.l("errore: \(store.errore ?? "") \(store.dettaglioErrore ?? "")\n", "error: \(store.errore ?? "") \(store.dettaglioErrore ?? "")\n").data(using: .utf8)!)
            return false
        }
        let primaFonte = stato.fonti.first(where: { $0.salute != "ok" && $0.gruppo == "da_sole" })?.id
            ?? stato.fonti.first?.id ?? ""
        let sceneDelNucleo = [
            Scena(nome: "1-panoramica") { s in
                s.vaiA(.panoramica)
                s.ispettore = false
            },
            Scena(nome: "2-fonti") { s in
                s.vaiA(.fonti)
                s.selezione = .fonte(primaFonte)
                s.ispettore = true
            },
            Scena(nome: "3-pipeline") { s in
                s.vaiA(.pipeline)
                s.selezione = .stadio("l3_extract_rel")
                s.ispettore = true
            },
            Scena(nome: "4-run") { s in
                s.vaiA(.run)
                s.ispettore = false
            },
            Scena(nome: "5-spesa-chiavi") { s in
                s.vaiA(.spesa)
                s.ispettore = false
            },
            Scena(nome: "9-ricerca") { s in
                s.ricerca = "drive"
                s.ispettore = false
            },

            Scena(nome: "13-regole-fonti") { s in
                s.vaiA(.regole)
                s.vistaRegole = .fonti
                s.regoleAperte = ["fonte:gdrive"]
                s.ispettore = false
            },
            Scena(nome: "14-regole-step") { s in
                s.vaiA(.regole)
                s.vistaRegole = .stadi
                s.regoleAperte = ["stadio:l2_knowledge_extract"]
                s.ispettore = false
            },
            Scena(nome: "15-regole-generali") { s in
                s.vaiA(.regole)
                s.vistaRegole = .generali
                s.ispettore = false
            },
            Scena(nome: "16-dettaglio-come-lavora") { s in
                s.vaiA(.fonti)
                s.selezione = .fonte("gdrive")
                s.ispettore = true

                if let d = Istantanea.impostazioniDelBanco(s) {
                    s.leggiSoglie(d)
                    s.leggiSoglieTutte(d)
                }
                s.erroreSoglia = nil
            },
            Scena(nome: "17-ricerca-regole") { s in
                s.ricerca = L.l("incrementale", "incremental")
                s.ispettore = false
            },

            Scena(nome: "20-strumenti") { s in

                Istantanea.strumentiDelBanco(s, dati: "bene")
                s.sezione = .strumenti
                s.ispettore = false
            },

            Scena(nome: "21-strumenti-permesso") { s in
                Istantanea.strumentiDelBanco(s, dati: "bene")
                s.sezione = .strumenti
                s.ispettore = false
                s.permessoAvvisi = .daChiedere
            },



            Scena(nome: "100-stato-mac") { s in Istantanea.scenaStatoMac(s, vista: .dashboard) },
            Scena(nome: "101-stato-mac-7-giorni") { s in Istantanea.scenaStatoMac(s, vista: .dashboard, setteGiorni: true) },
            Scena(nome: "102-stato-mac-bene") { s in Istantanea.scenaStatoMac(s, vista: .dashboard, fisso: "bene") },
            Scena(nome: "103-stato-mac-non-va") { s in Istantanea.scenaStatoMac(s, vista: .dashboard, fisso: "non-va") },
            Scena(nome: "104-stato-mac-pezzi") { s in Istantanea.scenaStatoMac(s, vista: .dashboard, fisso: "pezzi") },
            Scena(nome: "105-stato-mac-memoria") { s in Istantanea.scenaStatoMac(s, vista: .memoria) },
            Scena(nome: "106-stato-mac-disco") { s in Istantanea.scenaStatoMac(s, vista: .disco) },
            Scena(nome: "107-stato-mac-regole") { s in Istantanea.scenaStatoMac(s, vista: .regole) },


            Scena(nome: "108-stato-mac-memoria-non-va") { s in Istantanea.scenaStatoMac(s, vista: .memoria, fisso: "non-va") },
            Scena(nome: "109-stato-mac-memoria-pezzi") { s in Istantanea.scenaStatoMac(s, vista: .memoria, fisso: "pezzi") },
            Scena(nome: "110-stato-mac-disco-non-va") { s in Istantanea.scenaStatoMac(s, vista: .disco, fisso: "non-va") },
            Scena(nome: "111-stato-mac-disco-pezzi") { s in Istantanea.scenaStatoMac(s, vista: .disco, fisso: "pezzi") },



            Scena(nome: "112-stato-mac-memoria-bene") { s in Istantanea.scenaStatoMac(s, vista: .memoria, fisso: "bene") },
            Scena(nome: "113-stato-mac-disco-bene") { s in Istantanea.scenaStatoMac(s, vista: .disco, fisso: "bene") },
            Scena(nome: "114-stato-mac-regole-bene") { s in Istantanea.scenaStatoMac(s, vista: .regole, fisso: "bene") },
            Scena(nome: "115-stato-mac-regole-non-va") { s in Istantanea.scenaStatoMac(s, vista: .regole, fisso: "non-va") },
            Scena(nome: "116-stato-mac-regole-pezzi") { s in Istantanea.scenaStatoMac(s, vista: .regole, fisso: "pezzi") },
            Scena(nome: "117-stato-mac-rotto") { s in Istantanea.scenaStatoMac(s, vista: .dashboard, fisso: "rotto") },
            Scena(nome: "118-stato-mac-memoria-rotto") { s in Istantanea.scenaStatoMac(s, vista: .memoria, fisso: "rotto") },
            Scena(nome: "119-stato-mac-disco-rotto") { s in Istantanea.scenaStatoMac(s, vista: .disco, fisso: "rotto") },
            Scena(nome: "120-stato-mac-regole-rotto") { s in Istantanea.scenaStatoMac(s, vista: .regole, fisso: "rotto") },


            Scena(nome: "121-stato-mac-salto-regole") { s in Istantanea.scenaStatoMac(s, vista: .dashboard, salto: "regole") },
            Scena(nome: "122-stato-mac-salto-disco") { s in Istantanea.scenaStatoMac(s, vista: .dashboard, salto: "disco") },
            Scena(nome: "123-stato-mac-salto-memoria") { s in Istantanea.scenaStatoMac(s, vista: .dashboard, salto: "memoria") },
            Scena(nome: "124-stato-mac-senza-verbo") { s in Istantanea.scenaStatoMac(s, vista: .dashboard, senzaVerbo: true) },
            Scena(nome: "125-stato-mac-memoria-senza-verbo") { s in Istantanea.scenaStatoMac(s, vista: .memoria, senzaVerbo: true) },
            Scena(nome: "126-stato-mac-disco-senza-verbo") { s in Istantanea.scenaStatoMac(s, vista: .disco, senzaVerbo: true) },
            Scena(nome: "127-stato-mac-regole-senza-verbo") { s in Istantanea.scenaStatoMac(s, vista: .regole, senzaVerbo: true) },


            Scena(nome: "128-stato-mac-non-aggiornato") { s in Istantanea.scenaStatoMac(s, vista: .dashboard, fisso: "bene", nonRisponde: true) },
            Scena(nome: "129-stato-mac-memoria-non-aggiornato") { s in Istantanea.scenaStatoMac(s, vista: .memoria, fisso: "bene", nonRisponde: true) },
            Scena(nome: "130-stato-mac-disco-non-aggiornato") { s in Istantanea.scenaStatoMac(s, vista: .disco, fisso: "bene", nonRisponde: true) },
            Scena(nome: "131-stato-mac-regole-non-aggiornato") { s in Istantanea.scenaStatoMac(s, vista: .regole, fisso: "bene", nonRisponde: true) },


            Scena(nome: "132-stato-mac-pulizia") { s in Istantanea.scenaStatoMac(s, vista: .pulizia, fisso: "pulizia") },
            Scena(nome: "133-stato-mac-pulizia-non-letta") { s in Istantanea.scenaStatoMac(s, vista: .pulizia, fisso: "pulizia-non-letta") },



            Scena(nome: "23-posta") { s in
                s.sezione = .posta
                Istantanea.scenaPosta(s, dati: "a-posto", vista: .dashboard)
            },



            Scena(nome: "24-firme") { s in
                s.sezione = .firme
                Istantanea.scenaFirme(s, dati: "pieno")
            },


            Scena(nome: "25-pagine") { s in
                Istantanea.scenaPagine(s, dati: "elenco")
                s.sezione = .pagine
                s.vistaPagine = .data
                s.paginaAperta = nil
                s.ispettore = false
            },
            Scena(nome: "26-pagine-account") { s in
                Istantanea.scenaPagine(s, dati: "elenco")
                s.sezione = .pagine
                s.vistaPagine = .account
                s.paginaAperta = nil
                s.ispettore = false
            },
            Scena(nome: "27-pagina-aperta") { s in
                Istantanea.scenaPagine(s, dati: "elenco")
                s.sezione = .pagine
                s.paginaAperta = s.pagine?.pagine.first { $0.copia != nil }
                s.ispettore = false
            },

            Scena(nome: "28-inspiration") { s in
                s.sezione = .inspiration
                s.paginaAperta = nil
                s.ispettore = false
            },

            Scena(nome: "29-spunto-lavorazione") { s in
                s.sezione = .inspiration
                s.paginaAperta = nil
                s.ispettore = false
                s.spuntoAperto = ProcessInfo.processInfo.environment["SB_SPUNTO"]
                    ?? s.inspiration?.voci.first { $0.lavorazione?.perche.c_e == true }?.id



                let env = ProcessInfo.processInfo.environment
                if let id = s.spuntoAperto {
                    let chiave = env["SB_CHIAVE"] ?? "scope"
                    if let n = env["SB_REGISTRA"].flatMap({ Int($0) }) {
                        Registratore.condiviso.perIstantanea(.registra, voce: id, chiave: chiave, secondi: n)
                    } else if let n = env["SB_INVIO"].flatMap({ Int($0) }) {
                        Registratore.condiviso.perIstantanea(.invio, voce: id, chiave: chiave, secondi: n)
                    }



                    if let f = env["SB_AUDIO_DA_PARTE"], !f.isEmpty {
                        let frase = env["SB_AUDIO_DA_PARTE_FRASE"] ?? ""
                        s.audiDaParte = [AudioDaParte(voce: id, file: f, frase: frase,
                                                      secondi: env["SB_AUDIO_DA_PARTE_SECONDI"].flatMap { Int($0) } ?? 0,
                                                      quando: env["SB_ADESSO"] ?? "")]
                        if !frase.isEmpty { s.erroreGesto = frase }
                    }


                    if let t = env["SB_PAROLE_IN_VIAGGIO"], !t.isEmpty,
                       var p = ParoleInViaggio(["scope", id, "--testo", t], quando: Date()) {
                        p.dopoLettura = Int.max
                        if let a = env["SB_ADESSO"] { p.quando = a }


                        p.confermato = env["SB_PAROLE_CONFERMATE"] == "1"
                        s.paroleInViaggio[id] = p
                    }


                    if let n = env["SB_AUDIO_IN_ATTESA"].flatMap({ Int($0) }),
                       var p = ParoleInViaggio(["scope", id, "--audio", "/nessun-file/in-attesa.m4a", "--durata", "\(n)"],
                                               quando: Date()) {
                        p.dopoLettura = Int.max
                        p.inAttesa = true
                        if let a = env["SB_ADESSO"] { p.quando = a }
                        s.paroleInViaggio[id] = p
                    }
                }
            },

            Scena(nome: "30-bacheca-rilettura") { s in
                s.sezione = .inspiration
                s.paginaAperta = nil
                s.ispettore = false
                s.spuntoAperto = nil
                s.riletturaInspiration = Rilettura(
                    ok: true, messaggio: nil,
                    frase: L.l("Ho riletto il tuo DM, 118 messaggi. 2 spunti nuovi, le tue parole nuove su 1. In sottofondo scarico 2 reel, li vedi qui appena scesi", "I reread your DM, 118 messages. 2 new items, your new words on 1. I'm downloading 2 reels, you see them here as soon as they're downloaded"),
                    dettaglio: Istantanea.indirizziDellaScena30 + [
                                L.l("Le tue parole nuove su «Il «meta creative playbook» di un autore»", "Your new words on “The ‘meta creative playbook’ of an author”")])
            },



            Scena(nome: "36-inspiration-filtri") { s in
                s.sezione = .inspiration
                s.paginaAperta = nil
                s.ispettore = false
                s.spuntoAperto = nil
                s.pannelloFiltriInspiration = true
            },

            Scena(nome: "31-cose") { s in
                s.sezione = .cose
                s.ispettore = false
                let env = ProcessInfo.processInfo.environment

                if let v = env["SB_VISTA"] { s.coseVista = v }
                else if let m = env["SB_MODO"], m != "tabella" { s.coseVista = m }

                if let id = env["SB_COSA"] { s.coseScelte = [id]; s.cosaAperta = id; s.dettaglioCose = true }
                if let ids = env["SB_SCELTE"] { s.coseScelte = Set(ids.split(separator: ",").map(String.init)) }
                if let q = env["SB_CERCA"] { s.coseCerca = q }
                if let m = env["SB_MESE"] { s.coseMese = m }


                if let f = env["SB_VOCE_FINTA"], let dati = try? Data(contentsOf: URL(fileURLWithPath: f)),
                   let v = try? JSONDecoder().decode(StatoVoce.self, from: dati) {
                    s.voceAttivita = v
                    s.voceFintaCaricata = true
                    s.voceChiuse = []
                }
                if let d = env["SB_DETTATO"], let n = Int(d) { s.voceFintaSecondi = n }

                if let f = env["SB_FILTRO"] {
                    for pezzo in f.split(separator: ";") {
                        let kv = pezzo.split(separator: "=", maxSplits: 1).map(String.init)
                        if kv.count == 2 { s.coseFiltroAlVolo[kv[0]] = kv[1].split(separator: ",").map(String.init) }
                    }
                }

                if let e = env["SB_ESITO"] { s.coseEsito = EsitoRiga(testo: e, errore: env["SB_ESITO_ERRORE"] == "1", annullabile: true) }


                if let c = env["SB_COLONNE"] { s.coseColonne = colonneDa(c) }
                if env["SB_DUE_RIGHE"] == "1" { s.coseDueRighe = true }

                if let g = env["SB_GIORNO"] { StatoSettimana.condiviso.giorno = g }

                if let c = env["SB_FOGLIO_COLONNA"] { s.coseFoglioColonna = c }

                if let id = env["SB_FOGLIO_SCRIVE"] {
                    s.coseFoglioColonna = "task"
                    s.coseFoglioModifica = id
                    s.coseFoglioBozza = env["SB_FOGLIO_BOZZA"] ?? ""
                }
            },

            Scena(nome: "32-impostazioni") { s in
                s.sezione = .cose
                s.ispettore = false
                Store.sezioneImpostazioni = ProcessInfo.processInfo.environment["SB_IMPOSTAZIONI"] ?? "stati"
            },

            Scena(nome: "33-menu") { s in
                s.sezione = .cose
                s.ispettore = false
            },

            Scena(nome: "35-impostazioni-inspiration") { s in
                s.sezione = .inspiration
                s.ispettore = false
            },

            Scena(nome: "34-plaud") { s in
                s.sezione = .plaud
                s.ispettore = false
                let env = ProcessInfo.processInfo.environment
                PlaudStore.condiviso.modulo = env["SB_PLAUD_MODULO"] ?? "quadro"
                PlaudStore.condiviso.cerca = env["SB_PLAUD_CERCA"] ?? ""
                PlaudStore.condiviso.soloIndizi = env["SB_PLAUD_INDIZI"] == "1"
            },














            Scena(nome: "37-registrazioni") { s in
                s.sezione = .plaud
                s.ispettore = false
            },



            Scena(nome: "39-regole-audio") { s in
                s.vaiA(.regole)
                s.vistaRegole = .audio
                s.ispettore = false
            },
            Scena(nome: "38-porta-file") { s in
                s.sezione = .plaud
                s.ispettore = false
            },

            Scena(nome: "19-ricerca-dati") { s in
                s.ricerca = L.l("storico completo di Drive", "full Drive history")
                s.ispettore = false
            },



            Scena(nome: "55-modelli-dopo-pipeline") { s in
                s.vaiA(.pipeline)
                s.scegli(Oggetto(tipo: "stadio", id: Istantanea.stepDellaFoto))
                s.vaiA(.spesa)
            },

            Scena(nome: "56-modelli") { s in
                s.vaiA(.spesa)
            },


            Scena(nome: "57-modelli-tanti") { s in
                s.vaiA(.spesa)
            },
            Scena(nome: "58-modelli-guasto") { s in
                s.vaiA(.spesa)
            },
            Scena(nome: "59-modelli-vuota") { s in
                s.vaiA(.spesa)
            },

            Scena(nome: "90-pagine-dopo-pipeline") { s in
                Istantanea.scenaPagine(s, dati: "elenco")
                s.vaiA(.pipeline)
                s.scegli(Oggetto(tipo: "stadio", id: Istantanea.stepDellaFoto))
                s.vaiA(.pagine)
                s.vistaPagine = .data
                s.paginaAperta = nil
            },

            Scena(nome: "92-pipeline-di-ritorno") { s in
                s.vaiA(.pipeline)
                s.scegli(Oggetto(tipo: "stadio", id: Istantanea.stepDellaFoto))
                s.vaiA(.spesa)
                s.vaiA(.pipeline)
            },

            Scena(nome: "93-vedi-da-pagine") { s in
                Istantanea.scenaPagine(s, dati: "elenco")
                s.vaiA(.pagine)
                s.ispettore = false
                s.scegli(Oggetto(tipo: "stadio", id: Istantanea.stepDellaFoto))
            },

            Scena(nome: "94-scheletro-sforo") { s in
                s.ispettore = false
            },





            Scena(nome: "50-run-finito") { s in
                s.foglioRunInScena = false
                s.vaiA(.run)
                s.ispettore = false
            },
            Scena(nome: "51-run-fonte-non-chiusa") { s in
                s.foglioRunInScena = false
                s.vaiA(.run)
                s.ispettore = false
            },
            Scena(nome: "52-run-vivo-corsie") { s in
                s.foglioRunInScena = false
                s.vaiA(.run)
                s.ispettore = false
            },

            Scena(nome: "53-run-foglio") { s in
                s.vaiA(.run)
                s.ispettore = false
                s.foglioRunInScena = true
            },
            Scena(nome: "54-step-fermo") { s in
                s.foglioRunInScena = false
                s.vaiA(.pipeline)
                s.ispettore = false
            },



            Scena(nome: "85-fonti-controlli") { s in
                s.vaiA(.fonti)
                s.ispettore = false
            },


            Scena(nome: "86-modelli-motore-di-prima") { s in
                s.vaiA(.spesa)
                s.ispettore = false
            },









            Scena(nome: "70-pagine-progetto") { s in
                Istantanea.scenaPagine(s, dati: "elenco")
                s.vaiA(.pagine)
                s.vistaPagine = .progetto
                s.tagPagine = nil
                s.filtroPagine = nil
                s.organizzazioniChiuse = []
                s.paginaAperta = nil
            },
            Scena(nome: "71-pagine-settimane") { s in
                Istantanea.scenaPagine(s, dati: "elenco")
                s.vaiA(.pagine)
                s.vistaPagine = .data
                s.tagPagine = nil
                s.filtroPagine = nil
                s.paginaAperta = nil
            },
            Scena(nome: "72-pagine-account-posto") { s in
                Istantanea.scenaPagine(s, dati: "elenco")
                s.vaiA(.pagine)
                s.vistaPagine = .account
                s.tagPagine = nil
                s.filtroPagine = nil
                s.paginaAperta = nil
            },
            Scena(nome: "73-pagine-tag-ricordato") { s in
                Istantanea.scenaPagine(s, dati: "elenco")
                s.vaiA(.pagine)
                s.vistaPagine = .progetto
                s.tagPagine = "Tag A"
                s.filtroPagine = nil
                s.organizzazioniChiuse = ["org-b"]
                s.paginaAperta = nil
            },
            Scena(nome: "74-pagine-tolte") { s in
                Istantanea.scenaPagine(s, dati: "elenco")
                s.vaiA(.pagine)
                s.vistaPagine = .progetto
                s.tagPagine = nil
                s.organizzazioniChiuse = []
                s.filtroPagine = "nascoste"
                s.paginaAperta = nil
            },





            Scena(nome: "45-generale-a-posto") { s in
                BancoAvvisi.prepara(s, scena: "45-generale-a-posto")
                s.vaiA(.generale)
            },
            Scena(nome: "46-generale-guasto") { s in
                BancoAvvisi.prepara(s, scena: "46-generale-guasto")
                s.vaiA(.generale)
            },

            Scena(nome: "47-generale-nascosto-storia") { s in
                BancoAvvisi.prepara(s, scena: "47-generale-nascosto-storia", aperti: ["nascosti", "passati"])
                s.vaiA(.generale)
            },

            Scena(nome: "48-generale-motore-muto") { s in
                BancoAvvisi.prepara(s, scena: "48-generale-motore-muto", muto: true)
                s.vaiA(.generale)
            },
            Scena(nome: "49-generale") { s in
                BancoAvvisi.prepara(s, scena: "49-generale")
                s.vaiA(.generale)
            },




            Scena(nome: "80-barra-tasks") { s in
                BancoAvvisi.prepara(s, scena: "80-barra-tasks")
                s.vaiA(.cose)
            },

            Scena(nome: "81-barra-overview") { s in
                BancoAvvisi.prepara(s, scena: "46-generale-guasto")
                s.vaiA(.generale)
            },
            Scena(nome: "83-barra-motore-muto") { s in
                BancoAvvisi.prepara(s, scena: "83-barra-motore-muto", muto: true)
                s.vaiA(.generale)
            },



            Scena(nome: "42-impostazioni-avanzate") { s in

                if let d = Istantanea.impostazioniDelBanco(s) {
                    s.leggiSoglie(d)
                    s.leggiSoglieTutte(d)
                }
                s.erroreSoglia = nil
                s.ispettore = false
            },





            Scena(nome: "43-impostazioni-finestra") { s in

                Istantanea.strumentiDelBanco(s, dati: "bene")

                if let d = Istantanea.impostazioniDelBanco(s) {
                    s.leggiSoglie(d)
                    s.leggiSoglieTutte(d)
                }
                s.erroreSoglia = nil
                s.ispettore = false
                let env = ProcessInfo.processInfo.environment
                let sezione = env["SB_IMPOSTAZIONI_SEZIONE"] ?? Store.schedaGenerali
                s.schedaImpostazioni = sezione
                if let f = env["SB_IMPOSTAZIONI_FOGLIO"], !f.isEmpty {
                    if sezione == Store.schedaAttivita { Store.sezioneImpostazioni = f } else { s.foglioImpostazioni[sezione] = f }
                } else if sezione == Store.schedaAttivita {
                    Store.sezioneImpostazioni = "stati"
                }


                s.bancoAperti = env["SB_IMPOSTAZIONI_APERTI"] == "1"
                s.rigaImpostazioni = env["SB_IMPOSTAZIONI_RIGA"]


                Istantanea.preparaPermessi(s, dati: env["SB_PERMESSI_DATI"] ?? "guida")
                s.schedaImpostazioni = sezione
                s.permessoAvvisi = Istantanea.permessoAvvisiDelBanco(predefinito: .dato)
            },



            Scena(nome: "172-permessi-avvisi") { s in
                Istantanea.preparaPermessi(s, dati: "guida")
                s.schedaImpostazioni = "avvisi"
                s.permessoAvvisi = Istantanea.permessoAvvisiDelBanco(predefinito: .daChiedere)
                if let d = Istantanea.impostazioniDelBanco(s) {
                    s.leggiSoglie(d)
                    s.leggiSoglieTutte(d)
                }
                s.erroreSoglia = nil
                s.bancoAperti = false
                s.rigaImpostazioni = nil
            },


            Scena(nome: "160-permessi-tutti") { s in Istantanea.scenaPermessi(s, "160-permessi-tutti") },
            Scena(nome: "161-permessi-guida") { s in Istantanea.scenaPermessi(s, "161-permessi-guida") },
            Scena(nome: "162-permessi-aspetto") { s in Istantanea.scenaPermessi(s, "162-permessi-aspetto") },
            Scena(nome: "163-permessi-fatto") { s in Istantanea.scenaPermessi(s, "163-permessi-fatto") },
            Scena(nome: "164-permessi-ancora-spento") { s in Istantanea.scenaPermessi(s, "164-permessi-ancora-spento") },
            Scena(nome: "165-permessi-misura-da-fuori") { s in Istantanea.scenaPermessi(s, "165-permessi-misura-da-fuori") },
            Scena(nome: "166-permessi-da-riaprire") { s in Istantanea.scenaPermessi(s, "166-permessi-da-riaprire") },
            Scena(nome: "167-permessi-saltato") { s in Istantanea.scenaPermessi(s, "167-permessi-saltato") },
            Scena(nome: "168-permessi-vecchia") { s in Istantanea.scenaPermessi(s, "168-permessi-vecchia") },
            Scena(nome: "169-permessi-menu") { s in Istantanea.scenaPermessi(s, "169-permessi-menu") },
            Scena(nome: "170-permessi-tutti-oggi") { s in Istantanea.scenaPermessi(s, "170-permessi-tutti-oggi") },
            Scena(nome: "171-permessi-elenco") { s in Istantanea.scenaPermessi(s, "171-permessi-elenco") },
            Scena(nome: "173-permessi-mai-controllata") { s in Istantanea.scenaPermessi(s, "173-permessi-mai-controllata") },



            Scena(nome: "150-impostazioni-rifiuto") { s in
                s.bancoAperti = false
                s.rigaImpostazioni = nil
                s.ispettore = false
                guard let d = Istantanea.impostazioniDelBanco(s) else { return }
                s.leggiSoglie(d)
                s.leggiSoglieTutte(d)
                struct ConRifiuto: Decodable {
                    struct Rifiuto: Decodable { let sezione: String; let chiave: String; let errore: String }
                    let rifiuto_finto: Rifiuto?
                }
                guard let r = (try? JSONDecoder().decode(ConRifiuto.self, from: d))?.rifiuto_finto else { return }
                s.erroreSoglia = RifiutoSoglia(id: "\(r.sezione).\(r.chiave)", testo: r.errore)
                if let p = PostiImpostazioni.posto[r.sezione] {
                    s.schedaImpostazioni = p.sezione
                    if let f = p.foglio { s.foglioImpostazioni[p.sezione] = f }
                }
            },



            Scena(nome: "44-impostazioni-generali") { s in

                Istantanea.strumentiDelBanco(s, dati: "bene")
                s.ispettore = false
            },


            Scena(nome: "84-barra-overview-attenzione") { s in
                BancoAvvisi.prepara(s, scena: "47-generale-nascosto-storia")
                s.vaiA(.generale)
            },




            Scena(nome: "95-run-vuoto") { s in
                if let st = s.stato, let d = try? JSONEncoder().encode(st),
                   var j = (try? JSONSerialization.jsonObject(with: d)) as? [String: Any] {
                    j["runs"] = [Any]()
                    j.removeValue(forKey: "run_app")
                    if var f = j["da_fuori"] as? [String: Any] { f["attivo"] = false; j["da_fuori"] = f }
                    if let n = (try? JSONSerialization.data(withJSONObject: j)).flatMap({ try? Stato.leggi($0) }) {
                        s.stato = n
                    }
                }
                s.runScelto = nil
                s.foglioRunInScena = false
                s.vaiA(.run)
                s.ispettore = false
            },

            Scena(nome: "96-pipeline-step-gira-con") { s in
                s.vaiA(.pipeline)
                s.selezione = .stadio("l2_knowledge_extract")
                s.ispettore = true
            },




            Scena(nome: "97-generale-run-vivo") { s in
                s.generaleAperti = []
                s.vaiA(.generale)
            },
            Scena(nome: "98-generale-run-in-pausa") { s in
                s.generaleAperti = []
                s.vaiA(.generale)
            },
            Scena(nome: "99-generale-run-da-riprendere") { s in
                s.generaleAperti = []
                s.vaiA(.generale)
            },


            Scena(nome: "87-generale-run-pausa-chiesta") { s in
                s.generaleAperti = []
                s.vaiA(.generale)
            },
            Scena(nome: "88-generale-run-zitto") { s in
                s.generaleAperti = []
                s.vaiA(.generale)
            },




            Scena(nome: "200-overview-a-posto") { s in BancoOverview.prepara(s, scena: "200-overview-a-posto") },

            Scena(nome: "200b-overview-run-resta") { s in
                BancoOverview.prepara(s, scena: "200b-overview-run-resta", runResta: true)
            },
            Scena(nome: "201-overview-tutto-a-zero") { s in BancoOverview.prepara(s, scena: "201-overview-tutto-a-zero") },
            Scena(nome: "202-overview-avvisi") { s in BancoOverview.prepara(s, scena: "202-overview-avvisi") },
            Scena(nome: "203-overview-run-vivo") { s in BancoOverview.prepara(s, scena: "203-overview-run-vivo") },
            Scena(nome: "204-overview-run-in-pausa") { s in BancoOverview.prepara(s, scena: "204-overview-run-in-pausa") },
            Scena(nome: "205-overview-run-da-riprendere") { s in
                BancoOverview.prepara(s, scena: "205-overview-run-da-riprendere")
            },


            Scena(nome: "208-overview-non-si-legge") { s in BancoOverview.prepara(s, scena: "208-overview-non-si-legge") },

            Scena(nome: "209-overview-stretta") { s in BancoOverview.prepara(s, scena: "209-overview-stretta") },



            Scena(nome: "260-overview-avviso-appena-aperto") { s in
                BancoOverview.prepara(s, scena: "260-overview-avviso-appena-aperto")
            },
            Scena(nome: "261-overview-run-finito-con-avviso") { s in
                BancoOverview.prepara(s, scena: "261-overview-run-finito-con-avviso")
            },


            Scena(nome: "262-overview-scarico-finito") { s in
                BancoOverview.prepara(s, scena: "262-overview-scarico-finito")
            },


            Scena(nome: "210-posta-da-portare") { s in
                s.sezione = .posta
                Istantanea.scenaPosta(s, dati: "da-portare", vista: .dashboard)
            },
            Scena(nome: "211-posta-arrivo") { s in
                s.sezione = .posta
                Istantanea.scenaPosta(s, dati: "arrivo", vista: .arrivo)
            },
            Scena(nome: "212-posta-arrivo-prima-volta") { s in
                s.sezione = .posta
                Istantanea.scenaPosta(s, dati: "prima-volta", vista: .arrivo)
            },
            Scena(nome: "213-posta-nuovi") { s in
                s.sezione = .posta
                Istantanea.scenaPosta(s, dati: "nuovi", vista: .nuovi)
            },
            Scena(nome: "214-posta-mittenti") { s in
                s.sezione = .posta
                Istantanea.scenaPosta(s, dati: "mittenti", vista: .mittenti)
            },
            Scena(nome: "215-posta-regole") { s in
                s.sezione = .posta
                Istantanea.scenaPosta(s, dati: "regole", vista: .regole)
            },
            Scena(nome: "216-posta-non-letta") { s in
                s.sezione = .posta
                Istantanea.scenaPosta(s, dati: "non-letta", vista: .dashboard)
            },


            Scena(nome: "220-firme-niente") { s in
                s.sezione = .firme
                Istantanea.scenaFirme(s, dati: "niente")
            },
            Scena(nome: "221-firme-docusign-giu") { s in
                s.sezione = .firme
                Istantanea.scenaFirme(s, dati: "docusign-giu")
            },
            Scena(nome: "222-firme-esclusi-aperti") { s in
                s.sezione = .firme
                Istantanea.scenaFirme(s, dati: "pieno", esclusiAperti: true)
            },

            Scena(nome: "250-pagine-nessuna") { s in
                s.sezione = .pagine
                Istantanea.scenaPagineVuote(s)
            },


            Scena(nome: "270-progetti") { s in
                s.sezione = .progetti
                Istantanea.scenaProgetti(s, pannello: false, intero: false)
            },
            Scena(nome: "271-progetti-testata") { s in
                s.sezione = .progetti
                Istantanea.scenaProgetti(s, pannello: true, intero: false)
            },
            Scena(nome: "272-progetti-scheda") { s in
                s.sezione = .progetti
                Istantanea.scenaProgetti(s, pannello: true, intero: true)
            },


            Scena(nome: "273-progetti-programma") { s in
                s.sezione = .progetti
                Istantanea.scenaProgetti(s, pannello: true, intero: true, programma: true)
            },



            Scena(nome: "274-progetti-decidere") { s in
                s.sezione = .progetti
                Istantanea.scenaProgetti(s, pannello: false, intero: false, vista: "decidere")
            },
            Scena(nome: "275-progetti-collegare") { s in
                s.sezione = .progetti
                Istantanea.scenaProgetti(s, pannello: false, intero: false, vista: "collegare")
            },
            Scena(nome: "276-progetti-chiudere") { s in
                s.sezione = .progetti
                Istantanea.scenaProgetti(s, pannello: true, intero: false, foglio: "chiudi", scelto: "chiusura")
            },
            Scena(nome: "277-progetti-nuovo") { s in
                s.sezione = .progetti
                Istantanea.scenaProgetti(s, pannello: false, intero: false, foglio: "nuovo")
            },
            Scena(nome: "278-progetti-task") { s in
                s.sezione = .progetti
                Istantanea.scenaProgetti(s, pannello: true, intero: true, linguetta: "task")
            },
            Scena(nome: "279-progetti-storia") { s in
                s.sezione = .progetti
                Istantanea.scenaProgetti(s, pannello: true, intero: true, linguetta: "storia")
            },



            Scena(nome: "280-progetti-sessione") { s in
                s.sezione = .progetti
                Istantanea.scenaProgetti(s, pannello: true, intero: false)
                let dati = ProgettiDati.condiviso
                if let id = dati.scelto { dati.foglio = .sessione(id) } else { scenaFallita = "progetti-sessione" }
            },


            Scena(nome: "281-progetti-una-risposta") { s in
                s.sezione = .progetti
                Istantanea.scenaProgetti(s, pannello: false, intero: false)
                let voluto = ProgettiDati.bancoVar("SB_PROGETTI_FILTRO")
                let f = voluto.flatMap(FiltroElencoProgetti.init(rawValue:))
                    ?? FiltroElencoProgetti(rawValue: "una_risposta") ?? FiltroElencoProgetti(rawValue: "unaRisposta")
                    ?? FiltroElencoProgetti.allCases.first { $0.rawValue.lowercased().contains("rispost") }
                if let f { ProgettiDati.condiviso.filtro = f } else { scenaFallita = "progetti-filtro" }
            },


        ]

        let scene = RegistroSezioni.conScene(sceneDelNucleo, nome: { $0.nome }, crea: { Scena(nome: $0.nome, prepara: $0.prepara) })


        let numeriFogli = ["6", "7", "8", "10", "11", "12", "18", "22", "75", "76", "77", "78", "79"]
        let numeri = scene.map { String($0.nome.split(separator: "-", maxSplits: 1).first ?? "") } + numeriFogli
        let doppi = Dictionary(grouping: numeri, by: { $0 }).filter { $0.value.count > 1 }.keys.sorted()
        if !doppi.isEmpty {
            FileHandle.standardError.write(L.l("errore: numeri di scena usati due volte: \(doppi.joined(separator: ", "))\n", "error: scene numbers used twice: \(doppi.joined(separator: ", "))\n").data(using: .utf8)!)
            return false
        }



        func numeroDi(_ nome: String) -> String { String(nome.split(separator: "-", maxSplits: 1).first ?? "") }
        let sceneScelte: [String]? = ProcessInfo.processInfo.environment["SB_SCENE"].map {
            $0.split(separator: ",").map { numeroDi($0.trimmingCharacters(in: .whitespaces)) }.filter { !$0.isEmpty }
        }
        func scelta(_ nome: String) -> Bool { sceneScelte.map { $0.contains(numeroDi(nome)) } ?? true }
        func sceltaSolo(_ n: String) -> Bool { sceneScelte?.contains(n) == true }
        let larghezza = CGFloat(Double(ProcessInfo.processInfo.environment["SB_LARGHEZZA"] ?? "") ?? 1280)
        let altezza = CGFloat(Double(ProcessInfo.processInfo.environment["SB_ALTEZZA"] ?? "") ?? 820)
        if ProcessInfo.processInfo.environment["SB_MISURA"] == "1" {

            store.modoIstantanea = true
            Motore.scenaDelBanco("misura")





            func minima(_ nome: String, _ vista: some View) {
                let c = NSHostingController(rootView: vista.environment(\.misuraCorpo, true).environment(store))
                let w = c.sizeThatFits(in: CGSize(width: 120, height: 100_000)).width
                FileHandle.standardError.write("\(nome)\t\(Int(w))\n".data(using: .utf8)!)
            }
            await store.caricaRegole()
            await store.caricaStrumenti()
            await store.caricaPosta()
            await store.caricaFirme()
            await RegistroSezioni.misura("carica", store, stato) { minima($0, $1) }
            await PlaudStore.condiviso.carica(store)
            await AudioStore.condiviso.carica(store)

            minima("prova-sforo", ProvaSforo())

            minima("panoramica", Panoramica(stato: stato))
            minima("fonti", PaginaFonti(stato: stato))
            minima("pipeline", PaginaPipeline(stato: stato))
            minima("run", PaginaRun(stato: stato))
            minima("spesa", PaginaSpesa(stato: stato))
            minima("regole", PaginaRegole(stato: stato))
            minima("firme", PaginaFirme(stato: stato))

            await RegistroSezioni.misura("dopo-firme", store, stato) { minima($0, $1) }
            minima("posta", PaginaPosta(stato: stato))
            await RegistroSezioni.misura("dopo-posta", store, stato) { minima($0, $1) }
            minima("registrazioni", PaginaRegistrazioni(stato: stato))
            minima("plaud", PaginaPlaud(stato: stato))
            minima("strumenti", PaginaStrumenti(stato: stato))
            store.ricerca = "drive"
            minima("ricerca", PaginaRicerca(stato: stato))
            store.ricerca = ""



            minima("generale", PaginaGenerale(stato: stato))
            await store.apriPagine()
            if let p = store.pagine {
                minima("pagine", PaginaPagine(stato: stato))
                minima("pagine-colonna", ColonnaPagine(pagine: p))
            } else {
                FileHandle.standardError.write("pagine-assenti\t0\n".data(using: .utf8)!)
            }







            minima("foglietti-larga", BarraFoglietti(solo: false).fixedSize(horizontal: true, vertical: false))
            let sceltoPrima = store.tabDati
            store.tabDati = Sezione.motore.max { $0.nome.count < $1.nome.count } ?? sceltoPrima
            minima("foglietti", BarraFoglietti(solo: true).fixedSize(horizontal: true, vertical: false))
            store.tabDati = sceltoPrima
            for s in stato.stadi.filter(\.pagato) {

                minima("pillola-\(s.id)", Pillola(segnale: .stadio(s)).fixedSize())
            }

            await RegistroSezioni.misura("dopo-foglietti", store, stato) { minima($0, $1) }

            if let p = stato.paginaRun {
                minima("run-testa", TestaEsito(pagina: p))
                if let c = p.corsie { minima("run-corsie", CorsieConFine(corsie: c)) }
                if let f = p.foglio { minima("foglio-run", FoglioRunUnico(foglio: f)) }
            }





            await RegistroSezioni.misura("dopo-run", store, stato) { minima($0, $1) }



            for (nome, giusto) in Store.provaOrologio() + Store.provaFinestraChiusa() + Store.provaRipartenza() {
                FileHandle.standardError.write("orologio-\(nome)\t\(giusto ? 1 : 0)\n".data(using: .utf8)!)
            }

            FileHandle.standardError.write("aiuto-trust\t\(store.aiutoFoglietto(.panoramica))\n".data(using: .utf8)!)



            if let d = Istantanea.impostazioniFinte {
                store.leggiSoglie(d)
                store.leggiSoglieTutte(d)
                FileHandle.standardError.write("soglie-nuove\t\(store.soglieTutte.count)\n".data(using: .utf8)!)
                minima("impostazioni-nuove", SchedeSoglieNuove().frame(width: 600))
            }


            await RegistroSezioni.misura("dopo-impostazioni", store, stato) { minima($0, $1) }



            minima("barra-testa-riga", TestaNome().fixedSize())
            for w in [200, 220, 280] {
                let spazio = CGFloat(w) - BarraLaterale.rientroTesta - 12
                let h = NSHostingController(rootView: TestaNome().frame(width: spazio, alignment: .leading).environment(store))
                    .sizeThatFits(in: CGSize(width: spazio, height: 1000)).height
                FileHandle.standardError.write("barra-testa-spazio-\(w)\t\(Int(spazio))\n".data(using: .utf8)!)
                FileHandle.standardError.write("barra-testa-alta-\(w)\t\(Int(h.rounded()))\n".data(using: .utf8)!)
            }


            for alta in [640, 820] {
                let host = NSHostingView(rootView: Principale().environment(store))
                host.frame = NSRect(x: 0, y: 0, width: 1100, height: alta)
                let finestra = NSWindow(contentRect: host.frame, styleMask: [.titled], backing: .buffered, defer: false)
                finestra.isReleasedWhenClosed = false
                finestra.contentView = host
                host.layoutSubtreeIfNeeded()
                try? await Task.sleep(nanoseconds: 800_000_000)
                host.layoutSubtreeIfNeeded()


                func liste(_ v: NSView) -> [NSOutlineView] {
                    (v as? NSOutlineView).map { [$0] } ?? v.subviews.flatMap { liste($0) }
                }
                let barraLista = liste(host).min { a, b in
                    a.convert(a.bounds, to: host).minX < b.convert(b.bounds, to: host).minX
                }
                if let o = barraLista, let sv = o.enclosingScrollView {
                    let chiede = o.rect(ofRow: max(o.numberOfRows - 1, 0)).maxY
                    let vede = sv.contentView.bounds.height - sv.contentInsets.top - sv.contentInsets.bottom
                    FileHandle.standardError.write("barra-righe-\(alta)\t\(o.numberOfRows)\n".data(using: .utf8)!)
                    FileHandle.standardError.write("barra-lista-chiede-\(alta)\t\(Int(chiede))\n".data(using: .utf8)!)
                    FileHandle.standardError.write("barra-lista-vede-\(alta)\t\(Int(vede))\n".data(using: .utf8)!)
                } else {
                    FileHandle.standardError.write("barra-lista-\(alta)\t0\n".data(using: .utf8)!)
                }
                finestra.close()
            }


            for (i, f) in stato.fasi.enumerated() { minima("fase-\(f.id)", SchedaFase(fase: f, numero: i + 1, stato: stato)) }
            for s in stato.stadi.prefix(14) { minima("stadio-\(s.id)", RigaStadio(stadio: s)) }
            if let r = stato.run_app ?? stato.runs.last {
                minima("scheda-run", SchedaRun(run: r, avanzamento: r.avanzamento))
                minima("passi", RiquadroPassi(avanzamento: r.avanzamento, run: r))
                minima("registro", RiquadroRegistro(run: r))
            }
            minima("da-fuori", SchedaDaFuori(daFuori: stato.da_fuori, stato: stato))
            minima("passi-da-fuori", RiquadroPassi(avanzamento: stato.da_fuori.giro, run: nil))
            minima("recenti", RunRecenti(runs: stato.runs))
            return true
        }
        var ok = true
        store.modoIstantanea = true

        let dominioIstantanea = Bundle.main.bundleIdentifier ?? ProcessInfo.processInfo.processName
        let preferenzeIstantanea = UserDefaults.standard.persistentDomain(forName: dominioIstantanea)
        defer {
            if let preferenzeIstantanea { UserDefaults.standard.setPersistentDomain(preferenzeIstantanea, forName: dominioIstantanea) }
            else { UserDefaults.standard.removePersistentDomain(forName: dominioIstantanea) }
        }





        let soloLaZona = ["37", "38", "39"] + RegistroSezioni.scene.filter(\.soloLaSua).map { numeroDi($0.nome) }
        let soloZona = sceneScelte.map { !$0.isEmpty && $0.allSatisfy { soloLaZona.contains($0) } } ?? false

        if soloZona && sceltaSolo("39") {
            await store.caricaRegole()
            await AudioStore.condiviso.caricaRegole(store)
        }

        let sceneStatoMac = (100...131).map(String.init)
        let soloStatoMac = sceneScelte.map { !$0.isEmpty && $0.allSatisfy { sceneStatoMac.contains($0) } } ?? false
        if soloStatoMac {
            await store.caricaStrumenti()
            await store.caricaStatoMac(forza: true)
            Istantanea.statoMacVero = store.statoMac
        }




        let sceneOverview = (200...209).map(String.init) + ["200b", "260", "261", "262"]
        let soloOverview = sceneScelte.map { !$0.isEmpty && $0.allSatisfy { sceneOverview.contains($0) } } ?? false


        let soloFirme = sceneScelte.map { !$0.isEmpty && $0.allSatisfy { Istantanea.sceneFirme.contains($0) } } ?? false


        let soloPagine = sceneScelte.map { !$0.isEmpty && $0.allSatisfy { Istantanea.scenePagine.contains($0) } } ?? false
        if soloPagine { await store.caricaPagine() }


        let soloPosta = sceneScelte.map { !$0.isEmpty && $0.allSatisfy { Istantanea.scenePosta.contains($0) } } ?? false



        let soloProgetti = sceneScelte.map { !$0.isEmpty && $0.allSatisfy { Istantanea.sceneProgetti.contains($0) } } ?? false
        if sceneScelte == nil || sceneScelte?.contains(where: { Istantanea.sceneProgetti.contains($0) }) == true {
            await ProgettiDati.condiviso.bancoPrima(store)
        }



        let soloCose = sceneScelte.map { !$0.isEmpty && $0.allSatisfy { Istantanea.sceneCose.contains($0) } } ?? false
        if soloCose { await store.caricaCose() }
        if !soloZona && !soloStatoMac && !soloOverview && !soloFirme && !soloPagine && !soloPosta && !soloProgetti
            && !soloCose {
            await store.caricaRegole()
            await store.caricaSoglie()
            await store.caricaStrumenti()

            await store.caricaStatoMac(forza: true)
            Istantanea.statoMacVero = store.statoMac
            await store.caricaDrive()
            await store.caricaVerifiche()
            await store.caricaPosta()
            await store.caricaContoPosta()
            await store.caricaFirme()
            await store.caricaCose()
            await store.caricaPagine()
            await store.caricaInspiration()
        }
        if !soloStatoMac && !soloOverview && !soloFirme && !soloPagine && !soloPosta && !soloProgetti && !soloCose {
            await PlaudStore.condiviso.carica(store)

            await AudioStore.condiviso.carica(store)
        }
        if sceneScelte == nil || (!soloZona && sceltaSolo("39")) { await AudioStore.condiviso.caricaRegole(store) }
        if sceltaSolo("19") { await store.cercaNeiDati(L.l("storico completo di Drive", "full Drive history")) }

        for carica in RegistroSezioni.caricaPerScene {
            await carica(store) { sceneScelte == nil || sceltaSolo($0) }
        }
        if store.stima == nil && !soloZona && !soloStatoMac && !soloOverview && !soloFirme && !soloPagine && !soloPosta
            && !soloProgetti && !soloCose {
            let ultima = await store.motore.chiedi(["stima", "--ultima"])
            store.stima = (try? JSONDecoder().decode(EsitoStima.self, from: ultima.dati))?.stima
        }


        if store.strumenti == nil { Istantanea.strumentiDelBanco(store, dati: "bene", scena: false) }
        let aMano = stato.fonti.filter { $0.gruppo == "a_mano" }
        let pagati = stato.stadi.filter(\.pagato).map(\.id)

        store.spesaScelta = Set(pagati.dropLast())
        var fogli: [(String, Foglio)] = [("6-foglio-full-free", .fullRun), ("7-foglio-completa", .completa("full_completa")),
                                         ("8-foglio-come-si-fa", .comeSiFa(aMano)), ("10-foglio-guida", .guida)]



        let perScena = Istantanea.statiPerScena.sorted { $0.key < $1.key }.map(\.value)
        if let r = stato.run_app ?? perScena.compactMap(\.run_app).first { fogli.append(("11-foglio-ferma", .ferma(r))) }
        if let r = stato.ripresa ?? perScena.compactMap(\.ripresa).first { fogli.append(("12-foglio-riprendi", .riprendi(r))) }
        fogli.append(("18-foglio-copie", .copie))

        fogli.append(("22-foglio-verifiche", .verifiche))
        for (nome, foglio) in fogli where scelta(nome) {
            Motore.scenaDelBanco(nome)


            let statoPrima = store.stato

            if case .completa = foglio, let s = store.stato { store.stato = BancoC6.senzaVocePrincipale(s) ?? s }
            if !(await disegna(FoglioView(foglio: foglio).environment(store), nome: nome, in: cartella,
                               larghezza: 600, altezza: 700)) { ok = false }
            store.stato = statoPrima
        }


        let nomeModifiche = "75-foglio-modifiche"
        if scelta(nomeModifiche) {
            Motore.scenaDelBanco(nomeModifiche)
            if let m = Istantanea.modificheFinte {
                store.modifiche = m
                if !(await disegna(FoglioModifiche().frame(width: 560).padding(20).environment(store),
                                   nome: nomeModifiche, in: cartella, larghezza: 600, altezza: 700)) { ok = false }
            } else {
                FileHandle.standardError.write(L.l("foglio \(nomeModifiche): il file dello stato non porta `modifiche`\n", "sheet \(nomeModifiche): the state file has no modifications field\n").data(using: .utf8)!)
            }
        }



        for (nomeFoglio, dati) in [("76-foglio-primo-avvio", "vuoto"), ("77-foglio-primo-avvio-errori", "errori"),
                                   ("78-foglio-primo-avvio-diverse", "diverse"), ("79-foglio-primo-avvio-sola-lettura", "sola-lettura")]
            where scelta(nomeFoglio) {
            Motore.scenaDelBanco(nomeFoglio)
            if BancoPrimoAvvio.prepara(store, dati: dati) {
                if !(await disegna(FoglioPrimoAvvio().environment(store), nome: nomeFoglio, in: cartella,
                                   larghezza: 700, altezza: 900)) { ok = false }
            } else {
                FileHandle.standardError.write(L.l("foglio \(nomeFoglio): manca il file dei dati fissi\n", "sheet \(nomeFoglio): the fixed data file is missing\n").data(using: .utf8)!)
                ok = false
            }
        }
        for scena in scene where scelta(scena.nome) {
            FileHandle.standardError.write(L.l("scena \(scena.nome)\n", "scene \(scena.nome)\n").data(using: .utf8)!)

            Motore.scenaDelBanco(scena.nome)
            store.ricerca = ""


            if let s = Istantanea.statiPerScena[scena.nome] ?? Istantanea.statoDelFile {
                store.stato = s
                if let v = s.vocabolario { Vocabolario.voci = v }
            }


            let rimetti = RegistroSezioni.primaDellaScena.map { $0(scena.nome) }
            defer { for r in rimetti { r() } }


            BancoFirme.esclusiAperti = false
            Istantanea.scenaFallita = nil
            scena.prepara(store)

            if let f = Istantanea.scenaFallita {
                FileHandle.standardError.write("error: the scene \(scena.nome) does not have its data (\(f))\n".data(using: .utf8)!)
                ok = false
                Istantanea.scenaFallita = nil
            }


            if Sezione.motore.contains(store.sezione) {
                FileHandle.standardError.write(L.l("errore: la scena \(scena.nome) mette a mano la sezione \(store.sezione.rawValue), passi da vaiA\n", "error: scene \(scena.nome) sets section \(store.sezione.rawValue) by hand, go through vaiA\n").data(using: .utf8)!)
                ok = false
                continue
            }
            if ProcessInfo.processInfo.environment["SB_ISPETTORE"] == "0" { store.ispettore = false }
            if ProcessInfo.processInfo.environment["SB_ISPETTORE"] == "1" { store.ispettore = true }



            if let a = ProcessInfo.processInfo.environment["SB_AVVISO"] { store.avviso = a }
            store.notiziaDaIstantanea()
            if ProcessInfo.processInfo.environment["SB_AGGIORNANDO"] == "1" { store.aggiornando = true }

            if let e = ProcessInfo.processInfo.environment["SB_ERRORE"] { store.errore = e }
            if let sel = ProcessInfo.processInfo.environment["SB_SELEZIONE"] {
                let pezzi = sel.split(separator: ":").map(String.init)
                switch pezzi.first {
                case "stadio": store.selezione = .stadio(pezzi[1])
                case "fonte": store.selezione = .fonte(pezzi[1])
                case "fase": store.selezione = .fase(pezzi[1])
                default: store.selezione = nil
                }
            }

            if ProcessInfo.processInfo.environment["SB_BARRA_VERA"] == "1" {
                if !(await barraVera(store, nome: scena.nome, in: cartella, larghezza: larghezza, altezza: altezza)) { ok = false }
                continue
            }
            for aspetto in ["scuro", "chiaro"] {
                let vista = VStack(spacing: 0) {



                    if !Istantanea.sceneFinestraImpostazioni.contains(scena.nome) {
                        BarraFinta()
                        Divider()
                    }

                    Group {
                        if scena.nome == "32-impostazioni" { PannelloImpostazioniCose() }
                        else if Istantanea.sceneFinestraImpostazioni.contains(scena.nome) { ImpostazioniApp() }

                        else if scena.nome == "42-impostazioni-avanzate" { PannelloAvanzate() }

                        else if scena.nome == "44-impostazioni-generali" { PannelloGenerali() }
                        else if scena.nome == "33-menu" { ProvaMenuCose() }

                        else if scena.nome == "35-impostazioni-inspiration" { PannelloImpostazioniInspiration() }

                        else if scena.nome == "38-porta-file" { ProvaPortaFile() }



                        else if scena.nome == "94-scheletro-sforo" {
                            HStack(spacing: 0) {
                                ProvaSforo().frame(width: 600)
                                Rectangle().fill(Color.red.opacity(0.5)).frame(width: 2)
                                Spacer(minLength: 0)
                            }
                        }
                        else { Principale() }
                    }

                    .overlay(alignment: .top) { ApertoNellaPagina() }
                }
                .environment(store)

                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background(Color(nsColor: .windowBackgroundColor))
                let host = NSHostingView(rootView: vista)
                host.frame = NSRect(x: 0, y: 0, width: larghezza, height: altezza)

                let forte = ProcessInfo.processInfo.environment["SB_CONTRASTO"] == "1"
                host.appearance = NSAppearance(named: aspetto == "scuro" ? (forte ? .accessibilityHighContrastDarkAqua : .darkAqua)
                                                                         : (forte ? .accessibilityHighContrastAqua : .aqua))
                let finestra = NSWindow(contentRect: host.frame, styleMask: [.titled], backing: .buffered, defer: false)

                finestra.isReleasedWhenClosed = false
                finestra.appearance = host.appearance
                finestra.contentView = host
                let primoDisegno = ContinuousClock.now
                host.layoutSubtreeIfNeeded()
                let tempoDisegno = ContinuousClock.now - primoDisegno
                try? await Task.sleep(nanoseconds: 1_200_000_000)
                host.layoutSubtreeIfNeeded()


                if ProcessInfo.processInfo.environment["SB_MISURA_COSE"] == "1", aspetto == "chiaro", scena.nome == "31-cose" {
                    let t0 = ContinuousClock.now
                    let gruppi = store.disposizione()
                    let tDisp = ContinuousClock.now - t0
                    func ms(_ d: Duration) -> Double { Double(d.components.seconds) * 1000 + Double(d.components.attoseconds) / 1e15 }
                    var misura: [String: Any] = [
                        "larghezza": Int(larghezza), "decodifica_ms": Store.misuraDecodifica.map { ms($0.0) } ?? -1,
                        "pagina_byte": Store.misuraDecodifica?.1 ?? -1, "disposizione_ms": ms(tDisp),
                        "righe": gruppi.reduce(0) { $0 + $1.righe.count }, "primo_disegno_ms": ms(tempoDisegno),
                    ]
                    if let t = ProvaTasti.tabella(host), let sv = t.enclosingScrollView {
                        let vede = AdattaColonne.Coordinatore.parteVisibile(sv)
                        misura["tabella"] = ["si_vede": Int(vede), "larga": Int(t.frame.width), "oltre": t.frame.width > vede + 1,
                                             "colonne": t.tableColumns.filter { !$0.isHidden }.map { c -> [String: Any] in
                                                 let r = t.rect(ofColumn: t.column(withIdentifier: c.identifier))
                                                 let serve = c.headerCell.cellSize(forBounds: NSRect(x: 0, y: 0, width: 1000, height: 30)).width
                                                 return ["titolo": c.headerCell.stringValue, "x": Int(r.minX), "larga": Int(c.width),
                                                         "intestazione_sta": serve <= c.width + 0.5]
                                             }]
                    }
                    if let dati = try? JSONSerialization.data(withJSONObject: misura), let riga = String(data: dati, encoding: .utf8) {
                        FileHandle.standardError.write(("MISURA_COSE " + riga + "\n").data(using: .utf8)!)
                    }
                }


                let env = ProcessInfo.processInfo.environment
                if env["SB_COLONNE_DOPO"] != nil || env["SB_LARGHEZZA_DOPO"] != nil || env["SB_DETTAGLIO_DOPO"] != nil
                    || env["SB_ORDINE_DOPO"] != nil {

                    if let o = env["SB_ORDINE_DOPO"] {

                        store.coseOrdine = Store.comparatori(o.split(separator: ",").map { l in
                            let p = l.split(separator: ":").map(String.init)
                            return OrdineVista(campo: p[0], verso: p.count > 1 ? p[1] : "su")
                        })
                    }
                    if let c = env["SB_COLONNE_DOPO"] { store.coseColonne = colonneDa(c) }
                    if let d = env["SB_DETTAGLIO_DOPO"] { store.dettaglioCose = d == "1" }
                    if let w = env["SB_LARGHEZZA_DOPO"].flatMap(Double.init) {
                        finestra.setContentSize(NSSize(width: CGFloat(w), height: altezza))
                        host.frame = NSRect(x: 0, y: 0, width: CGFloat(w), height: altezza)
                    }
                    host.layoutSubtreeIfNeeded()
                    try? await Task.sleep(nanoseconds: 1_200_000_000)
                    host.layoutSubtreeIfNeeded()
                }

                if let x = ProcessInfo.processInfo.environment["SB_SCORRI_X"] { scorriTabelle(host, x) }
                host.display()
                guard let rep = host.bitmapImageRepForCachingDisplay(in: host.bounds) else {
                    ok = false
                    continue
                }
                host.cacheDisplay(in: host.bounds, to: rep)
                if ProcessInfo.processInfo.environment["SB_MISURA_TABELLA"] == "1", aspetto == "chiaro" { misuraTabelle(host) }
                let file = cartella.appendingPathComponent("\(scena.nome)-\(aspetto).png")
                if (try? rep.representation(using: .png, properties: [:])?.write(to: file)) == nil { ok = false }
                print(file.path)
                finestra.close()
            }
        }
        return ok
    }



    static func colonneDa(_ c: String) -> TableColumnCustomization<VoceCosa> {
        if c.hasPrefix("/"), let dati = try? Data(contentsOf: URL(fileURLWithPath: c)),
           let salvate = try? JSONDecoder().decode(TableColumnCustomization<VoceCosa>.self, from: dati) { return salvate }
        var nuove = TableColumnCustomization<VoceCosa>()

        let ogni = ["priorita", "scadenza", "inizio", "stima", "area", "progetto", "stato", "cambio", "creata", "chiusa", "rinvii", "commenti"]
        let accese = c == "tutte" ? ogni : c.split(separator: ",").map(String.init)
        for k in ogni { nuove[visibility: k] = accese.contains(k) ? .visible : .hidden }
        return nuove
    }



    static func misuraTabelle(_ radice: NSView) {
        func tutte(_ v: NSView) -> [NSTableView] { (v as? NSTableView).map { [$0] } ?? v.subviews.flatMap(tutte) }
        for t in tutte(radice) where t.tableColumns.count > 2 {
            let clip = t.enclosingScrollView.map { AdattaColonne.Coordinatore.parteVisibile($0) } ?? -1
            let sv = t.enclosingScrollView
            var righe = L.l("tabella\tlarga \(Int(t.frame.width))\tsi vede \(Int(clip))\tstile \(t.columnAutoresizingStyle.rawValue)", "table\twide \(Int(t.frame.width))\tvisible \(Int(clip))\tstyle \(t.columnAutoresizingStyle.rawValue)")
            if let sv { let f = sv.convert(sv.bounds, to: nil); righe += L.l("\tfinestra y \(Int(f.minY))-\(Int(f.maxY)) x \(Int(f.minX))-\(Int(f.maxX))", "\twindow y \(Int(f.minY))-\(Int(f.maxY)) x \(Int(f.minX))-\(Int(f.maxX))") }
            righe += L.l("\tscorre \(sv?.hasHorizontalScroller == true ? "si" : "no")\tspazio \(Int(t.intercellSpacing.width))\tbarra \(sv?.horizontalScroller.map { $0.isHidden ? "nascosta" : "\(Int($0.frame.width))x\(Int($0.frame.height)) a \(Int($0.frame.minY))" } ?? "nessuna") stile \(sv?.scrollerStyle.rawValue ?? -1)\tx \(Int(sv?.contentView.bounds.origin.x ?? 0))", "\tscrolls \(sv?.hasHorizontalScroller == true ? "yes" : "no")\tspacing \(Int(t.intercellSpacing.width))\tbar \(sv?.horizontalScroller.map { $0.isHidden ? "hidden" : "\(Int($0.frame.width))x\(Int($0.frame.height)) at \(Int($0.frame.minY))" } ?? "none") style \(sv?.scrollerStyle.rawValue ?? -1)\tx \(Int(sv?.contentView.bounds.origin.x ?? 0))")
            if let b = sv?.horizontalScroller, !b.isHidden {
                let f = b.convert(b.bounds, to: nil)
                righe += L.l("\tbarra in finestra y \(Int(f.minY))-\(Int(f.maxY)) alfa \(b.alphaValue) pomello \(String(format: "%.2f", b.knobProportion)) attiva \(b.isEnabled) strato \(b.layer != nil)", "\tbar in window y \(Int(f.minY))-\(Int(f.maxY)) alpha \(b.alphaValue) knob \(String(format: "%.2f", b.knobProportion)) active \(b.isEnabled) layer \(b.layer != nil)")
            }
            if let sv {
                let v = sv.verticalScroller
                righe += L.l("\tclip \(Int(sv.contentView.frame.minX))-\(Int(sv.contentView.frame.maxX)) inserti \(Int(sv.contentInsets.left)),\(Int(sv.contentInsets.right)) barra-inserti \(Int(sv.scrollerInsets.right)) verticale \(v.map { $0.isHidden ? "nascosta" : "\(Int($0.frame.minX))-\(Int($0.frame.maxX))" } ?? "no") ha \(sv.hasVerticalScroller) automatici \(sv.automaticallyAdjustsContentInsets)", "\tclip \(Int(sv.contentView.frame.minX))-\(Int(sv.contentView.frame.maxX)) insets \(Int(sv.contentInsets.left)),\(Int(sv.contentInsets.right)) bar-insets \(Int(sv.scrollerInsets.right)) vertical \(v.map { $0.isHidden ? "hidden" : "\(Int($0.frame.minX))-\(Int($0.frame.maxX))" } ?? "no") has \(sv.hasVerticalScroller) automatic \(sv.automaticallyAdjustsContentInsets)")
            }
            righe += L.l("\taltro a destra \(ScorrimentoCose.condiviso.altroADestra) barra verticale \(Int(ScorrimentoCose.condiviso.barraVerticale)) margini \(Int(ScorrimentoCose.condiviso.margini))\n", "\tother on the right \(ScorrimentoCose.condiviso.altroADestra) vertical bar \(Int(ScorrimentoCose.condiviso.barraVerticale)) margins \(Int(ScorrimentoCose.condiviso.margini))\n")
            for c in t.tableColumns where !c.isHidden {
                let titolo = c.headerCell.stringValue
                let hc = c.headerCell
                let serve = hc.cellSize(forBounds: NSRect(x: 0, y: 0, width: 1000, height: 30)).width
                let freccia = hc.sortIndicatorRect(forBounds: NSRect(x: 0, y: 0, width: 1000, height: 30)).width
                let r = t.rect(ofColumn: t.column(withIdentifier: c.identifier))
                righe += "  \(c.identifier.rawValue.suffix(6))\t«\(titolo)»\t\(Int(c.width)) [\(Int(c.minWidth))-\(Int(min(c.maxWidth, 9999)))]"
                righe += L.l("\tx \(Int(r.minX))-\(Int(r.maxX))\tserve \(Int(serve))+freccia \(Int(freccia))\(serve + ((hc.font?.fontName ?? "").contains("Semibold") ? 0 : freccia) > c.width ? "\tTAGLIATA" : "")", "\tx \(Int(r.minX))-\(Int(r.maxX))\tneeds \(Int(serve))+arrow \(Int(freccia))\(serve + ((hc.font?.fontName ?? "").contains("Semibold") ? 0 : freccia) > c.width ? "\tCLIPPED" : "")")
                righe += L.l("\tcarattere \((hc.font?.fontName ?? "?")) \(hc.font?.pointSize ?? 0)", "\tfont \((hc.font?.fontName ?? "?")) \(hc.font?.pointSize ?? 0)")
                righe += L.l("\tmisura \(Int(MisureColonne.intestazione(titolo, hc.font, freccia: ScorrimentoCose.condiviso.postoFreccia))) freccia \(Int(ScorrimentoCose.condiviso.postoFreccia))", "\tsize \(Int(MisureColonne.intestazione(titolo, hc.font, freccia: ScorrimentoCose.condiviso.postoFreccia))) arrow \(Int(ScorrimentoCose.condiviso.postoFreccia))")
                righe += L.l(" cella \(type(of: hc)) stato \(hc.state.rawValue)\n", " cell \(type(of: hc)) state \(hc.state.rawValue)\n")
            }
            FileHandle.standardError.write(righe.data(using: .utf8)!)
        }
    }

    static func scorriTabelle(_ radice: NSView, _ quanto: String) {
        func tutte(_ v: NSView) -> [NSTableView] { (v as? NSTableView).map { [$0] } ?? v.subviews.flatMap(tutte) }
        for t in tutte(radice) where t.tableColumns.count > 2 {
            guard let sv = t.enclosingScrollView else { continue }

            let fine = max(0, t.frame.width - sv.contentView.bounds.width)
            let x = quanto == "fine" ? fine + 50 : CGFloat(Double(quanto) ?? 0)
            if let cg = CGEvent(scrollWheelEvent2Source: nil, units: .pixel, wheelCount: 2, wheel1: 0, wheel2: Int32(-x), wheel3: 0) {
                cg.location = CGPoint(x: 1, y: 1)
                if let e = NSEvent(cgEvent: cg) { sv.scrollWheel(with: e) }
            }
            sv.layoutSubtreeIfNeeded()
        }
    }






    static func barraVera(_ store: Store, nome: String, in cartella: URL, larghezza: CGFloat, altezza: CGFloat) async -> Bool {
        var ok = true
        for aspetto in ["scuro", "chiaro"] {
            let host = NSHostingView(rootView: Principale().environment(store).frame(maxWidth: .infinity, maxHeight: .infinity))
            host.sceneBridgingOptions = [.toolbars, .title]
            host.frame = NSRect(x: 0, y: 0, width: larghezza, height: altezza)
            host.appearance = NSAppearance(named: aspetto == "scuro" ? .darkAqua : .aqua)
            let finestra = NSWindow(contentRect: host.frame,
                                    styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView],
                                    backing: .buffered, defer: false)
            finestra.isReleasedWhenClosed = false
            finestra.appearance = host.appearance
            finestra.toolbarStyle = .unified
            finestra.contentView = host
            host.layoutSubtreeIfNeeded()
            try? await Task.sleep(nanoseconds: 1_500_000_000)
            host.layoutSubtreeIfNeeded()
            let tema = host.superview ?? host
            tema.layoutSubtreeIfNeeded()
            var righe = L.l("BARRA \(nome) \(aspetto) larga \(Int(larghezza))", "BAR \(nome) \(aspetto) wide \(Int(larghezza))")
            if let barra = finestra.toolbar {
                let visibili = Set((barra.visibleItems ?? []).map { ObjectIdentifier($0) })
                for it in barra.items {
                    let f = it.view.map { $0.convert($0.bounds, to: nil) } ?? .zero
                    righe += L.l("\nBARRA pezzo \(it.itemIdentifier.rawValue) priorita \(it.visibilityPriority.rawValue) ", "\nBAR item \(it.itemIdentifier.rawValue) priority \(it.visibilityPriority.rawValue) ")
                        + L.l("x \(Int(f.minX))-\(Int(f.maxX)) vista \(it.view != nil) ", "x \(Int(f.minX))-\(Int(f.maxX)) view \(it.view != nil) ")
                        + (visibili.contains(ObjectIdentifier(it)) ? L.l("a vista", "visible") : L.l("NEL MENU »", "IN THE MENU »"))
                }
                righe += L.l("\nBARRA visibili \(barra.visibleItems?.count ?? -1) su \(barra.items.count)", "\nBAR visible \(barra.visibleItems?.count ?? -1) of \(barra.items.count)")
            } else {
                righe += L.l("\nBARRA nessuna toolbar", "\nBARRA no toolbar")
            }
            FileHandle.standardError.write((righe + "\n").data(using: .utf8)!)
            tema.display()
            if let rep = tema.bitmapImageRepForCachingDisplay(in: tema.bounds) {
                tema.cacheDisplay(in: tema.bounds, to: rep)
                let file = cartella.appendingPathComponent("\(nome)-barravera-\(aspetto).png")
                if (try? rep.representation(using: .png, properties: [:])?.write(to: file)) == nil { ok = false }
                print(file.path)
            } else {
                ok = false
            }
            finestra.close()
        }
        return ok
    }

    static func disegna(_ vista: some View, nome: String, in cartella: URL, larghezza: CGFloat,
                        altezza: CGFloat) async -> Bool {
        var ok = true
        for aspetto in ["scuro", "chiaro"] {
            let host = NSHostingView(rootView: vista.frame(width: larghezza, height: altezza, alignment: .top)
                .background(Color(nsColor: .windowBackgroundColor)))
            host.frame = NSRect(x: 0, y: 0, width: larghezza, height: altezza)
            host.appearance = NSAppearance(named: aspetto == "scuro" ? .darkAqua : .aqua)
            let finestra = NSWindow(contentRect: host.frame, styleMask: [.titled], backing: .buffered, defer: false)
            finestra.isReleasedWhenClosed = false
            finestra.appearance = host.appearance
            finestra.contentView = host
            host.layoutSubtreeIfNeeded()
            try? await Task.sleep(nanoseconds: 600_000_000)
            host.layoutSubtreeIfNeeded()
            host.display()
            if let rep = host.bitmapImageRepForCachingDisplay(in: host.bounds) {
                host.cacheDisplay(in: host.bounds, to: rep)
                let file = cartella.appendingPathComponent("\(nome)-\(aspetto).png")
                if (try? rep.representation(using: .png, properties: [:])?.write(to: file)) == nil { ok = false }
                print(file.path)
            } else {
                ok = false
            }
            finestra.close()
        }
        return ok
    }
}


enum BancoC6 {



    static func senzaVocePrincipale(_ s: Stato) -> Stato? {
        guard let d = try? JSONEncoder().encode(s),
              var j = (try? JSONSerialization.jsonObject(with: d)) as? [String: Any],
              var az = j["azioni"] as? [String: Any] else { return nil }
        az.removeValue(forKey: "principale")
        j["azioni"] = az
        return (try? JSONSerialization.data(withJSONObject: j)).flatMap { try? Stato.leggi($0) }
    }
}





struct ProvaSforo: View {
    @Environment(Store.self) private var store

    var body: some View {
        if let stato = store.stato {
            PaginaScorrevole(stato: stato, titolo: L.l("Scheletro", "Skeleton"), sottotitolo: L.l("Un pezzo largo 900 punti", "A piece 900 points wide")) {
                HStack {
                    Text(L.l("inizio", "start")).font(.headline)
                    Spacer()
                    Text(L.l("fine", "end")).font(.headline)
                }
                .padding(.horizontal, 8)
                .frame(width: 900, height: 40)
                .background(Color.purple.opacity(0.18))
            }
        }
    }
}



@MainActor
enum ProvaAttivita {
    static func fai() async -> Bool {
        setvbuf(stdout, nil, _IONBF, 0)


        guard Bundle.main.bundleIdentifier != "local.sbk.secondbrain" else {
            print(L.l("RIFIUTO: la prova non gira dentro l'app installata", "REFUSE: the test does not run inside the installed app"))
            return false
        }
        let dominio = Bundle.main.bundleIdentifier ?? ProcessInfo.processInfo.processName
        let preferenze = UserDefaults.standard.persistentDomain(forName: dominio)
        defer {
            if let preferenze { UserDefaults.standard.setPersistentDomain(preferenze, forName: dominio) }
            else { UserDefaults.standard.removePersistentDomain(forName: dominio) }
        }
        let dir = ProcessInfo.processInfo.environment["SB_ATTIVITA_DIR"] ?? ""
        let vera = NSHomeDirectory() + "/.sbk-data/attivita"

        guard !dir.isEmpty, URL(fileURLWithPath: dir).resolvingSymlinksInPath().standardized.path
                != URL(fileURLWithPath: vera).resolvingSymlinksInPath().standardized.path else {
            print(L.l("RIFIUTO: serve SB_ATTIVITA_DIR su una copia del dato", "REFUSE: SB_ATTIVITA_DIR must point to a copy of the data"))
            return false
        }

        Store.senzaCache = true
        let cacheVera = Store.impronteCacheCose()
        let store = Store()
        let um = UndoManager()
        um.groupsByEvent = false
        store.coseUndo = um
        store.coseVista = "tutte"
        await store.caricaCose()
        var ok = true
        func controlla(_ nome: String, _ cond: Bool) { print(cond ? "OK  " : "NO  ", nome); if !cond { ok = false } }
        func aspetta(_ cond: () -> Bool) async { for _ in 0..<300 where !cond() { try? await Task.sleep(nanoseconds: 50_000_000) } }
        guard let righe = store.cose?.righe, righe.count >= 3 else { print(L.l("NO   niente righe", "NO   no rows")); return false }
        let a = righe[0], b = righe[1], c = righe[2]
        let pa = a.priorita ?? 2
        let nuova = pa == 0 ? "3" : "0"
        um.beginUndoGrouping()
        let e = await store.gestoTask("priorita", [a.id], [nuova])
        um.endUndoGrouping()
        controlla(L.l("priorità cambiata e riga di esito «\(store.coseEsito?.testo ?? "")»", "priority changed and outcome line “\(store.coseEsito?.testo ?? "")”"), store.coseIndice[a.id]?.priorita == Int(nuova) && e?.ok == true)
        controlla(L.l("la riga resta tenuta finché la scelta non si sposta", "the row stays held until the selection moves"), store.coseTenute.contains(a.id))
        controlla(L.l("annulla registrato col nome «\(um.undoActionName)»", "undo registered with the name “\(um.undoActionName)”"), um.canUndo && !um.undoActionName.isEmpty)
        um.undo()
        await aspetta { store.coseIndice[a.id]?.priorita == pa }
        controlla(L.l("⌘Z rimette P\(pa)", "⌘Z restores P\(pa)"), store.coseIndice[a.id]?.priorita == pa)
        controlla(L.l("⇧⌘Z possibile", "⇧⌘Z available"), um.canRedo)
        um.redo()
        await aspetta { store.coseIndice[a.id]?.priorita == Int(nuova) }
        controlla(L.l("⇧⌘Z rifà P\(nuova)", "⇧⌘Z redoes P\(nuova)"), store.coseIndice[a.id]?.priorita == Int(nuova))
        um.undo()
        await aspetta { store.coseIndice[a.id]?.priorita == pa }
        controlla(L.l("⌘Z di nuovo rimette P\(pa)", "⌘Z again puts back P\(pa)"), store.coseIndice[a.id]?.priorita == pa)

        let ids = [b.id, c.id]
        let prima = ids.map { store.coseIndice[$0]?.giorno }
        um.beginUndoGrouping()
        await store.gestoTask("data", ids, ["2027-01-15"])
        um.endUndoGrouping()
        controlla(L.l("data su due righe", "date on two rows"), ids.allSatisfy { store.coseIndice[$0]?.giorno == "2027-01-15" })
        um.undo()
        await aspetta { ids.map { store.coseIndice[$0]?.giorno } == prima }
        controlla(L.l("un ⌘Z rimette le due date", "one ⌘Z restores both dates"), ids.map { store.coseIndice[$0]?.giorno } == prima)

        um.beginUndoGrouping()
        await store.fattaORiapri([b.id])
        um.endUndoGrouping()
        controlla(L.l("fatta: fra le chiuse, resta a vista barrata", "done: among the closed ones, stays visible and struck through"), store.coseIndice[b.id]?.stato == "fatta" && store.righeAVista().contains { $0.id == b.id })
        um.undo()
        await aspetta { store.coseIndice[b.id]?.stato != "fatta" }
        controlla(L.l("⌘Z la riapre", "⌘Z reopens it"), store.coseIndice[b.id]?.stato != "fatta")

        um.beginUndoGrouping()
        await store.gestoTask("elimina", [c.id])
        um.endUndoGrouping()
        controlla(L.l("eliminata, fra le eliminate", "deleted, among the deleted"), store.coseIndice[c.id]?.eliminata == true)
        um.undo()
        await aspetta { store.coseIndice[c.id]?.eliminata == false }
        controlla(L.l("⌘Z la rimette", "⌘Z restores it"), store.coseIndice[c.id]?.eliminata == false)

        store.coseVista = "foglio"
        store.filtraAlVolo("pronto", "veloci", true, una: true)
        store.coseScelte = []
        um.beginUndoGrouping()
        let id = await store.nuovaTask(L.l("Prova B1 della task nuova", "Test B1 of the new task"), campi: ["priorita": "3"])
        um.endUndoGrouping()
        controlla(L.l("task nuova in testa al Foglio con Veloci al volo «\(store.coseEsito?.testo ?? "")»", "new task on top of the Sheet with Quick on the fly “\(store.coseEsito?.testo ?? "")”"), id != nil && store.righeAVista().first?.id == id)
        um.undo()
        await aspetta { store.coseIndice[id ?? ""]?.eliminata == true }
        controlla(L.l("⌘Z toglie la task nuova (fra le eliminate)", "⌘Z removes the new task (among the deleted ones)"), store.coseIndice[id ?? ""]?.eliminata == true)
        controlla(L.l("e non resta in testa alla vista (R6, 6)", "and it does not stay on top of the view (R6, 6)"), !store.coseAppenaAggiunte.contains(id ?? "") && !store.righeAVista().contains { $0.id == id })
        store.coseFiltroAlVolo = [:]

        let t0 = store.coseIndice[a.id]?.titolo ?? ""
        let r = await store.gestoTask("titolo", [a.id], [t0 + " (prova)"], era: L.l("un titolo che non c'è", "a title that is not there"))
        controlla(L.l("titolo non scritto se intanto è cambiato", "title not written if it changed in the meantime"), r?.ok == false && r?.intanto == t0)

        um.beginUndoGrouping()
        await store.gestoVista(["vista-nascondi", "bacheca"])
        um.endUndoGrouping()
        controlla(L.l("vista nascosta", "view hidden"), store.cose?.schede?.first { $0.id == "bacheca" }?.nascosta == true)
        um.undo()
        await aspetta { store.cose?.schede?.first { $0.id == "bacheca" }?.nascosta == false }
        controlla(L.l("⌘Z la rimette fra le schede", "⌘Z puts it back among the tabs"), store.cose?.schede?.first { $0.id == "bacheca" }?.nascosta == false)

        store.coseVista = "tutte"
        store.filtraAlVolo("priorita", "1", true, una: false)
        store.filtraAlVolo("scadenza", "scadute", true, una: true)
        let filtrate = store.righeAVista().count
        controlla(L.l("filtro al volo P1 scadute: \(filtrate) righe", "quick filter P1 overdue: \(filtrate) rows"), filtrate > 0 && store.righeAVista().allSatisfy { $0.priorita == 1 && $0.tono_breve == "scaduta" })
        um.beginUndoGrouping()
        await store.salvaFiltri(nuova: true)
        um.endUndoGrouping()
        let nuovaVista = store.schedaCose
        controlla(L.l("salvata come vista nuova «\(nuovaVista?.nome ?? "")» con \(nuovaVista?.numero ?? -1) task", "saved as a new view “\(nuovaVista?.nome ?? "")” with \(nuovaVista?.numero ?? -1) tasks"), nuovaVista?.pronta == nil && nuovaVista?.numero == filtrate && store.coseFiltroAlVolo.isEmpty)
        if let v = nuovaVista {
            store.impostaOrdine(v, "titolo", "su")
            try? await Task.sleep(nanoseconds: 600_000_000)
            await store.caricaCose()
            controlla(L.l("ordine per titolo salvato nella vista", "order by title saved in the view"), store.schedaCose?.ordine?.campo == "titolo")
            um.beginUndoGrouping()
            await store.gestoVista(["vista-imposta", v.id, "gruppo", "\"area\""])

            let nomeProva = L.l("Le mie P1 scadute", "My overdue P1s")
            um.endUndoGrouping()
            controlla(L.l("gruppo per area", "group by area"), store.schedaCose?.gruppo == "area" && store.disposizione().count > 1)
            um.beginUndoGrouping()
            await store.gestoVista(["vista-nome", v.id, nomeProva])
            um.endUndoGrouping()
            controlla(L.l("rinominata", "renamed"), store.schedaCose?.nome == nomeProva)
            um.undo()
            await aspetta { store.schedaCose?.nome != nomeProva }
            controlla(L.l("⌘Z rimette il nome «\(store.schedaCose?.nome ?? "")»", "⌘Z puts back the name “\(store.schedaCose?.nome ?? "")”"), store.schedaCose?.nome != nomeProva)
            um.beginUndoGrouping()
            await store.gestoVista(["vista-elimina", v.id])
            um.endUndoGrouping()
            controlla(L.l("vista eliminata (fra le eliminate)", "view deleted (among the deleted)"), store.cose?.schede_eliminate?.contains { $0.id == v.id } == true)
            um.undo()
            await aspetta { store.cose?.schede?.contains { $0.id == v.id } == true }
            controlla(L.l("⌘Z la rimette", "⌘Z restores it"), store.cose?.schede?.contains { $0.id == v.id } == true)
            try? await Task.sleep(nanoseconds: 500_000_000)
            await store.caricaCose()
            controlla(L.l("e nel file non è più eliminata", "and in the file it is no longer deleted"), store.cose?.schede_eliminate?.contains { $0.id == v.id } != true)
        }

        store.coseVista = "tutte"
        await store.fattaORiapri([c.id])
        um.beginUndoGrouping()
        await store.gestoTask("elimina", [c.id])
        um.endUndoGrouping()
        await store.fattaORiapri([c.id])
        controlla(L.l("il cerchio su un'eliminata che era fatta la rimette (R6, 7)", "the circle on a deleted one that was done brings it back (R6, 7)"), store.coseIndice[c.id]?.eliminata == false)

        um.removeAllActions()
        let pa2 = store.coseIndice[a.id]?.priorita ?? 2
        um.beginUndoGrouping()
        await store.gestoTask("priorita", [a.id], [pa2 == 0 ? "3" : "0"])
        um.endUndoGrouping()
        um.beginUndoGrouping()
        await store.gestoTask("stima", [b.id], ["45"])
        um.endUndoGrouping()
        _ = await store.motore.chiedi(["cose", "stima", b.id, "120"])
        store.coseEsito = nil
        um.undo()
        await aspetta { store.coseEsito?.errore == true }
        controlla(L.l("annulla rifiutato: «\(store.coseEsito?.testo ?? "")»", "undo refused: “\(store.coseEsito?.testo ?? "")”"), store.coseEsito?.errore == true)
        controlla(L.l("ma la storia di prima resta (R6, 3)", "but the earlier history stays (R6, 3)"), um.canUndo)
        um.undo()
        await aspetta { store.coseIndice[a.id]?.priorita == pa2 }
        controlla(L.l("e ⌘Z annulla ancora il gesto di prima", "and ⌘Z still undoes the earlier gesture"), store.coseIndice[a.id]?.priorita == pa2)

        store.coseVista = "bacheca"
        um.beginUndoGrouping()
        await store.gestoVista(["vista-nascondi", "bacheca"])
        um.endUndoGrouping()
        controlla(L.l("nascosta la vista aperta, si apre «\(store.schedaCose?.nome ?? "")» (R6, 5)", "the open view hidden, “\(store.schedaCose?.nome ?? "")” opens (R6, 5)"),
                  store.coseVista == store.schedeVisibili.first?.id && store.coseVista != "bacheca")
        await store.gestoVista(["vista-mostra", "bacheca"], annullabile: false)

        var inOrdine = 0
        for _ in 0..<5 {

            let uno = Task { @MainActor in await store.gestoTask("priorita", [a.id], ["1"]) }
            let due = Task { @MainActor in await store.gestoTask("priorita", [a.id], ["3"]) }
            _ = await (uno.value, due.value)
            if store.coseIndice[a.id]?.priorita == 3 { inOrdine += 1 }
            _ = await store.gestoTask("priorita", [a.id], ["2"])
        }
        controlla(L.l("due gesti insieme sulla stessa riga: vince l'ultimo \(inOrdine) volte su 5 (R6, 4)", "two gestures together on the same row: the last one wins \(inOrdine) times out of 5 (R6, 4)"), inOrdine == 5)

        store.coseVista = "tutte"
        if let s = store.schedaCose {
            func gruppiInFila() -> Bool {
                store.disposizione().allSatisfy { g in g.righe.map(\.id) == Store.ordinate(g.righe, store.coseOrdine).map(\.id) }
            }
            for campo in ["area", "stato"] {
                store.impostaOrdine(s, campo, "giu")
                try? await Task.sleep(nanoseconds: 300_000_000)
                await store.caricaCose()
                let tiene = store.coseOrdine.first.map { $0.campo == campo && $0.order == .reverse } ?? false
                controlla(L.l("clic su «\(campo)»: l'ordine resta anche dopo una rilettura (P1 §3.1, 1)", "click on “\(campo)”: the order stays even after a reread (P1 §3.1, 1)"), tiene && gruppiInFila())
            }

            if let pr = store.righeAVista().first {
                store.coseScelte = [pr.id]
                _ = await store.gestoTask("priorita", [pr.id], [pr.priorita == 3 ? "2" : "3"])
                let tenuta = !store.coseTenute.isEmpty
                store.impostaOrdine(s, "titolo", "su")
                controlla(L.l("dopo un gesto (riga tenuta \(tenuta)) l'ordine nuovo si vede subito (P1 §3.1, 2)", "after a gesture (row held \(tenuta)) the new order shows at once (P1 §3.1, 2)"),
                          tenuta && store.coseTenute.isEmpty && gruppiInFila())
                _ = await store.gestoTask("priorita", [pr.id], [String(pr.priorita ?? 2)])
            }
            let vuote: [(String, (VoceCosa) -> Bool)] = [("scadenza", { ($0.giorno ?? "").isEmpty }), ("stima", { $0.stima_min == nil })]
            for (campo, vuota) in vuote {
                store.impostaOrdine(s, campo, "giu")

                var vuoteN = 0
                let inFondo = store.disposizione().allSatisfy { g in
                    let i = g.righe.firstIndex(where: vuota) ?? g.righe.count
                    vuoteN += g.righe.count - i
                    return !g.righe[i...].contains { !vuota($0) }
                }
                controlla(L.l("«\(campo)» decrescente: le vuote in fondo a ogni gruppo (P1 §3.1, 3), \(vuoteN) vuote", "“\(campo)” descending: the empty ones at the bottom of each group (P1 §3.1, 3), \(vuoteN) empty"), inFondo && vuoteN > 0)
            }
            store.impostaOrdine(s, "pronto", "su")
        }

        if store.cose?.stati != nil, let s = store.schedaCose, let t = store.righeAVista().first {
            um.removeAllActions()

            await store.inFila { () }
            try? await Task.sleep(nanoseconds: 500_000_000)
            await store.caricaCose()
            let ordinePrima = store.cose?.schede?.first { $0.id == s.id }?.livelli ?? []
            store.impostaOrdine(s, [OrdineVista(campo: "priorita", verso: "su"), OrdineVista(campo: "scadenza", verso: "giu")])
            try? await Task.sleep(nanoseconds: 800_000_000)
            await store.caricaCose()
            controlla(L.l("ordine a due livelli salvato: «\(store.schedaCose?.ordine_parole ?? "")»", "two-level order saved: “\(store.schedaCose?.ordine_parole ?? "")”"), store.schedaCose?.livelli.count == 2)
            um.undo()
            await aspetta { store.schedaCose?.livelli == ordinePrima }
            try? await Task.sleep(nanoseconds: 300_000_000)
            await store.caricaCose()
            controlla(L.l("⌘Z rimette l'ordine di prima \(ordinePrima.map(\.campo)) (esito «\(store.coseEsito?.testo ?? "")»)", "⌘Z puts back the earlier order \(ordinePrima.map(\.campo)) (outcome “\(store.coseEsito?.testo ?? "")”)"), store.schedaCose?.livelli == ordinePrima)

            controlla(L.l("⌘Z rimette anche l'ordine a vista \(store.livelliOrdine.map(\.campo))", "⌘Z also puts back the visible order \(store.livelliOrdine.map(\.campo))"), store.livelliOrdine == ordinePrima)
            await store.gestoTask("stima", [t.id], ["1h30"])
            controlla(L.l("tempo scritto «1h30» = \(store.coseIndice[t.id]?.stima_min ?? -1) minuti, «\(store.coseIndice[t.id]?.stima_breve ?? "")»", "time written “1h30” = \(store.coseIndice[t.id]?.stima_min ?? -1) minutes, “\(store.coseIndice[t.id]?.stima_breve ?? "")”"), store.coseIndice[t.id]?.stima_min == 90)
            await store.gestoTask("area", [t.id], [L.l("Area della prova", "Test area")])
            controlla(L.l("«Nuova area…»: «\(store.coseIndice[t.id]?.area ?? "")»", "“New area…”: “\(store.coseIndice[t.id]?.area ?? "")”"), store.coseIndice[t.id]?.area == L.l("Area della prova", "Test area"))
            await store.gestoTask("commenta", [t.id], [L.l("Commento della prova", "Test comment")])
            controlla(L.l("commento scritto: commenti_n \(store.coseIndice[t.id]?.commenti_n ?? 0)", "comment written: comment count \(store.coseIndice[t.id]?.commenti_n ?? 0)"), (store.coseIndice[t.id]?.commenti_n ?? 0) >= 1)
            um.removeAllActions()
            let nomeStato = L.l("Stato della prova \(Int(Date().timeIntervalSince1970) % 100000)", "Test state \(Int(Date().timeIntervalSince1970) % 100000)")
            await store.gestoVista(["stato-nuovo", nomeStato, "aspetta"])
            controlla(L.l("stato nuovo fra le impostazioni", "new status among the settings"), store.cose?.stati?.contains { $0.nome == nomeStato } == true)
            um.undo()
            await aspetta { store.cose?.stati?.contains { $0.nome == nomeStato && $0.tolto != true } != true }
            controlla(L.l("⌘Z lo toglie (esito «\(store.coseEsito?.testo ?? "")»)", "⌘Z removes it (result “\(store.coseEsito?.testo ?? "")”)"), store.cose?.stati?.contains { $0.nome == nomeStato && $0.tolto != true } != true)
            um.redo()
            await aspetta { store.cose?.stati?.contains { $0.nome == nomeStato && $0.tolto != true } == true }
            controlla(L.l("⇧⌘Z lo rimette (rifare dalla risposta, D-S08-01)", "⇧⌘Z puts it back (redo from the answer, D-S08-01)"), store.cose?.stati?.contains { $0.nome == nomeStato && $0.tolto != true } == true)

            if let ns = store.cose?.stati?.first(where: { $0.tipo == "non_serve" }) {
                await store.gestoTask("stato", [t.id], [ns.id])
                await store.fattaORiapri([t.id])
                controlla(L.l("il cerchio su «\(ns.nome)» la riapre nello stato \(store.coseIndice[t.id]?.stato_nome ?? "")", "the circle on “\(ns.nome)” reopens it in the state \(store.coseIndice[t.id]?.stato_nome ?? "")"), store.coseIndice[t.id]?.chiusaOra == false)
            }
        }

        do {
            let prima = Motore.chiamate.count
            for v in ["foglio", "bacheca", "tutte", "foglio", "tutte"] {
                store.coseVista = v
                try? await Task.sleep(nanoseconds: 200_000_000)
            }
            let nuove = Array(Motore.chiamate.dropFirst(prima))
            controlla(L.l("O · cinque cambi di scheda fra Tabella, Foglio e Bacheca: \(nuove.count) chiamate al motore \(nuove)", "O · five tab changes among Table, Sheet and Board: \(nuove.count) calls to the engine \(nuove)"), nuove.isEmpty)
        }


        StatoSettimana.condiviso.errore = nil
        store.assorbiSettimana(Data(#"{"ok": true}"#.utf8), chiesta: true)
        controlla(L.l("D-T4-04 · settimana chiesta e non arrivata: «\(StatoSettimana.condiviso.errore ?? "")»", "D-T4-04 · week asked for and not arrived: “\(StatoSettimana.condiviso.errore ?? "")”"),
                  StatoSettimana.condiviso.errore == store.settimanaNonArrivata && !(StatoSettimana.condiviso.errore ?? "").isEmpty)
        StatoSettimana.condiviso.errore = nil

        do {
            let f = DateFormatter()
            f.calendar = Calendar(identifier: .gregorian)
            f.locale = Locale(identifier: "en_US_POSIX")
            f.timeZone = store.fusoRichieste
            f.dateFormat = "yyyy-MM-dd'T'HH:mm:ss"
            let unOraFa = f.string(from: Date().addingTimeInterval(-3600))
            let dueGiorniFa = f.string(from: Date().addingTimeInterval(-50 * 3600))
            func richiesta(_ c: String) -> RichiestaVoce? {
                try? JSONDecoder().decode(RichiestaVoce.self, from: Data(#"{"id": "r", "creata": "\#(c)", "stato": "fatta", "finita": true}"#.utf8))
            }
            if let r1 = richiesta(unOraFa), let r2 = richiesta(dueGiorniFa) {
                controlla(L.l("D-T3-02 · una richiesta finita di un'ora fa resta a vista, una di due giorni fa no", "D-T3-02 · a request finished an hour ago stays visible, one from two days ago does not"),
                          store.richiestaRecente(r1) && !store.richiestaRecente(r2))
            } else {
                controlla(L.l("D-T3-02 · una richiesta finta si legge", "D-T3-02 · a fake request can be read"), false)
            }
        }

        do {
            let cart = URL(fileURLWithPath: NSTemporaryDirectory()).appendingPathComponent("prova-n-t309-\(UUID().uuidString.prefix(6))")
            try? FileManager.default.createDirectory(at: cart, withIntermediateDirectories: true)
            let a = cart.appendingPathComponent("stesso.m4a")
            FileManager.default.createFile(atPath: a.path, contents: Data([1]))
            Store.segnaDettatoMandato(a)
            FileManager.default.createFile(atPath: a.path, contents: Data([2]))
            Store.segnaDettatoMandato(a)
            let mandati = (try? FileManager.default.contentsOfDirectory(atPath: cart.appendingPathComponent("mandati").path)) ?? []
            controlla(L.l("D-T3-09 · due dettati con lo stesso nome: tutti e due fra i mandati (\(mandati.count)), nessuno rimasto", "D-T3-09 · two dictations with the same name: both among the sent ones (\(mandati.count)), none left"),
                      mandati.count == 2 && !FileManager.default.fileExists(atPath: a.path))
            try? FileManager.default.removeItem(at: cart)
        }

        store.cosaAperta = "non-esiste-xyz"
        store.coseScelte = []
        store.dettaglioCose = true
        await store.caricaCose()
        controlla(L.l("D-T1-04 · dettaglio su una task che la pagina non ha: si chiude", "D-T1-04 · detail on a task the page does not have: it closes"), !store.dettaglioCose)

        if let vecchia = try? JSONDecoder().decode(Cose.self, from: Data(#"{"ok": true, "righe": [], "testi": {}}"#.utf8)) {
            let buona = store.cose
            store.cose = vecchia
            let r = await store.gestoTask("priorita", [a.id], ["0"])
            let n = await store.nuovaTask(L.l("Non deve nascere", "Must not be created"), campi: [:])
            controlla(L.l("§15 · motore senza contratto: nessun gesto, «\(store.coseEsito?.testo ?? "")»", "§15 · engine without contract: no gesture, “\(store.coseEsito?.testo ?? "")”"), r == nil && n == nil && store.coseEsito?.errore == true)
            store.cose = buona
            await store.caricaCose()
            controlla(L.l("§15 · col motore di adesso (contratto \(store.cose?.contratto ?? -1)) i gesti ripartono", "§15 · with the current engine (contract \(store.cose?.contratto ?? -1)) the gestures start again"), !store.motoreVecchio)
        } else {
            controlla(L.l("§15 · una pagina di prima si legge", "§15 · an older page can be read"), false)
        }

        store.coseFiltroAlVolo = [:]
        await store.caricaCose()
        let aVista = store.schedeVisibili.map(\.id)
        let pronte = aVista.filter { ["tutte", "foglio", "bacheca", "calendario", "urgenti", "veloci", "attese"].contains($0) }
        controlla(L.l("M · le schede pronte a vista: Tabella, Foglio, Bacheca, Calendario, nell'ordine; le filtrate no \(pronte)", "M · the ready tabs visible: Table, Sheet, Board, Calendar, in this order; the filtered ones not \(pronte)"),
                  pronte == ["tutte", "foglio", "bacheca", "calendario"])
        controlla(L.l("M · il menu Mostra ▸ Modo offre il Foglio \(store.cose?.idModi ?? [])", "M · the Show ▸ Mode menu offers the Sheet \(store.cose?.idModi ?? [])"), store.cose?.idModi.contains("foglio") == true)
        let pronti = store.cose?.filtri_pronti ?? []
        controlla(L.l("M · tre filtri pronti dal motore \(pronti.map(\.id))", "M · three ready filters from the engine \(pronti.map(\.id))"), pronti.map(\.id) == ["urgenti", "veloci", "attese"])
        store.coseVista = "foglio"
        await store.caricaCose()
        let tutteF = store.righeAVista().count
        controlla(L.l("M · il Foglio ha tutte le aperte in fila, senza gruppi (\(tutteF) righe, \(store.disposizione().count) gruppi)", "M · the Sheet has all the open ones in a row, without groups (\(tutteF) rows, \(store.disposizione().count) groups)"),
                  tutteF == (store.schedaCose?.numero ?? -1) && store.schedaCose?.gruppo == "nessuno")
        if let urg = pronti.first(where: { $0.id == "urgenti" }) {
            store.filtraAlVolo("pronto", "urgenti", true, una: true)
            let nu = store.righeAVista().count
            controlla(L.l("M · Urgenti al volo sul Foglio: \(nu) righe, il motore ne conta \(urg.n ?? -1)", "M · Urgent on the fly on the Sheet: \(nu) rows, the engine counts \(urg.n ?? -1)"), nu == urg.n)
            store.filtraAlVolo("pronto", "veloci", true, una: true)
            controlla(L.l("M · un filtro pronto alla volta: Veloci prende il posto di Urgenti", "M · one ready filter at a time: Quick takes the place of Urgent"), store.coseFiltroAlVolo["pronto"] == ["veloci"])
            store.filtraAlVolo("pronto", "urgenti", true, una: true)
            store.filtraAlVolo("stima", "fino_30", true, una: true)
            let attese = (store.cose?.righe ?? []).filter { r in
                let k = Set(r.filtro_chiavi ?? [])
                return k.contains("pronto:urgenti") && k.contains("stima:fino_30") && r.aperta != false && r.eliminata != true
            }.count
            let incrocio = store.righeAVista().count
            controlla(L.l("M · Urgenti e «Fino a mezz'ora» insieme: \(incrocio) righe, attese \(attese)", "M · Urgent and “Up to 30 minutes” together: \(incrocio) rows, expected \(attese)"), incrocio == attese)
            store.coseFiltroAlVolo = [:]

            store.filtraAlVolo("pronto", "urgenti", true, una: true)
            let idN = await store.nuovaTask(L.l("Prova M urgente", "Test M urgent"), campi: [:])
            controlla(L.l("M · task nuova con Urgenti al volo: P\(store.coseIndice[idN ?? ""]?.priorita ?? -1)", "M · new task with Urgent on the fly: P\(store.coseIndice[idN ?? ""]?.priorita ?? -1)"), store.coseIndice[idN ?? ""]?.priorita == 1)
            if let idN { await store.gestoTask("elimina", [idN]) }

            await store.salvaFiltri(nuova: true)
            let nuovaId = store.coseVista
            controlla(L.l("M · «Salva come vista nuova» con Urgenti: filtro della vista «\(store.schedaCose?.filtro?.pronto ?? "nessuno")», modo \(store.schedaCose?.modo ?? "")", "M · “Save as new view” with Urgent: filter of the view “\(store.schedaCose?.filtro?.pronto ?? "none")”, mode \(store.schedaCose?.modo ?? "")"),
                      store.schedaCose?.filtro?.pronto == "urgenti" && store.schedaCose?.modo == "foglio" && store.coseFiltroAlVolo.isEmpty)
            controlla(L.l("M · e mostra le urgenti (\(store.righeAVista().count))", "M · and shows the urgent ones (\(store.righeAVista().count))"), store.righeAVista().count == urg.n)
            if nuovaId != "foglio" { await store.gestoVista(["vista-elimina", nuovaId], annullabile: false) }
        }

        store.sezione = .cose
        store.coseVista = "tutte"
        store.coseFiltroAlVolo = [:]
        if let a = try? JSONDecoder().decode(AperturaVoce.self, from: Data(#"{"filtro": {"pronto": "urgenti"}}"#.utf8)) {
            store.applicaApri(a)
            controlla(L.l("M · la voce mette Urgenti al volo sulla vista aperta \(store.coseFiltroAlVolo)", "M · the voice puts Urgent on the fly on the open view \(store.coseFiltroAlVolo)"), store.coseVista == "tutte" && store.coseFiltroAlVolo["pronto"] == ["urgenti"])
        }
        store.coseFiltroAlVolo = [:]

        if let e = await store.gestoVista(["vista-nuova", "foglio"], annullabile: false), let nid = e.id {
            controlla(L.l("M · «+» ▸ Foglio fa una vista nel modo foglio (\(store.cose?.schede?.first { $0.id == nid }?.modo ?? ""))", "M · “+” ▸ Sheet makes a view in sheet mode (\(store.cose?.schede?.first { $0.id == nid }?.modo ?? ""))"),
                      store.cose?.schede?.first { $0.id == nid }?.modo == "foglio")
            await store.gestoVista(["vista-elimina", nid], annullabile: false)
        }


        let unoP = [ProgettoScelta(id: "a1b2c3d4e5", nome: "Uno")]
        controlla(L.l("Progetti · Invio a campo vuoto nel foglio Cerca non sceglie niente, con un testo il primo", "Projects · Return with an empty field in Find picks nothing, with some text the first"),
                  FoglioCercaProgetto.sceltaInvio("", unoP) == nil && FoglioCercaProgetto.sceltaInvio("  ", unoP) == nil
                  && FoglioCercaProgetto.sceltaInvio("un", unoP) == "a1b2c3d4e5" && FoglioCercaProgetto.sceltaInvio("un", []) == nil)
        controlla(L.l("Progetti · la riga dei riservati e «Senza progetto» non danno un progetto alla task nuova", "Projects · the private row and “No project” don't give a project to the new task"),
                  Store.progettiSenzaNascita == ["senza_progetto", "progetti_riservati"])

        controlla(L.l("la cache delle task dell'app vera non è cambiata (D-P5-01)", "the task cache of the real app did not change (D-P5-01)"), Store.impronteCacheCose() == cacheVera)
        print(ok ? L.l("TUTTO VERDE", "ALL GREEN") : L.l("QUALCOSA NON TORNA", "SOMETHING'S WRONG"))
        return ok
    }
}

extension Store {

    static func impronteCacheCose() -> String {
        let f = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("local.sbk.secondbrain/ultime-cose.json")
        guard let dati = try? Data(contentsOf: f) else { return "nessuna" }
        let data = (try? FileManager.default.attributesOfItem(atPath: f.path))?[.modificationDate] as? Date
        return "\(dati.count)·\(dati.hashValue)·\(data?.timeIntervalSince1970 ?? 0)"
    }
}

extension ProvaAttivita {


    static func voce() async -> Bool {
        setvbuf(stdout, nil, _IONBF, 0)


        guard Bundle.main.bundleIdentifier != "local.sbk.secondbrain" else {
            print("REFUSED: the self-test doesn't run inside the installed app")
            return false
        }
        let dominio = Bundle.main.bundleIdentifier ?? ProcessInfo.processInfo.processName
        let preferenze = UserDefaults.standard.persistentDomain(forName: dominio)
        defer {
            if let preferenze { UserDefaults.standard.setPersistentDomain(preferenze, forName: dominio) }
            else { UserDefaults.standard.removePersistentDomain(forName: dominio) }
        }
        let env = ProcessInfo.processInfo.environment
        let dir = env["SB_ATTIVITA_DIR"] ?? ""
        guard dir.contains("prova"), env["SBK_APP_CLAUDE"] == "0",
              env["SB_ATTIVITA_TRASCRIVI"]?.contains("non-esiste") == true else {
            print("REFUSED: needs a copy of the data, SBK_APP_CLAUDE=0 and a fake recipe")
            return false
        }

        Store.senzaCache = true
        let store = Store()
        var ok = true
        func controlla(_ nome: String, _ cond: Bool) { print(cond ? "OK  " : "NO  ", nome); if !cond { ok = false } }
        await store.caricaCose()

        let preso = await store.mandaTestoVoce("move the test to Monday")
        controlla("voce-testo taken: «\(store.coseEsito?.testo ?? "")»", preso)

        let chiaveDoppia = UUID().uuidString.lowercased()
        let uno = try? JSONDecoder().decode(EsitoVoce.self, from: await store.motore.chiedi(["cose", "voce-testo", "double-send test", "--una-volta", chiaveDoppia], scadenza: 20).dati)
        let due = try? JSONDecoder().decode(EsitoVoce.self, from: await store.motore.chiedi(["cose", "voce-testo", "double-send test", "--una-volta", chiaveDoppia], scadenza: 20).dati)
        controlla("§16 · two Enters with the same key make one request (\(uno?.id ?? "-") and \(due?.id ?? "-"), «\(due?.messaggio ?? "")»)",
                  uno?.ok == true && due?.ok == true && uno?.id != nil && uno?.id == due?.id)
        let k1 = store.chiaveVoce("a message"), k2 = store.chiaveVoce("a message"), k3 = store.chiaveVoce("another")
        controlla("§16 · the same un-taken message keeps its key, another has its own", k1 == k2 && k1 != k3)
        for _ in 0..<200 where store.voceAttivita?.richieste?.first?.finita != true {
            try? await Task.sleep(nanoseconds: 100_000_000)
            await store.caricaVoce()
        }
        let r1 = store.voceAttivita?.richieste?.first
        controlla("the written request stops without your consent to Claude Code sessions: «\(r1?.stato_nome ?? "") · \(r1?.motivo ?? "")»", r1?.stato == "non_riuscita")
        controlla("has the Retry button from the engine: \(r1?.riprova ?? [])", r1?.riprova?.first == "voce-riprova")
        controlla("shows among the page's requests", store.richiesteAVista.contains { $0.id == r1?.id })

        let audio = URL(fileURLWithPath: store.cartellaDettati).appendingPathComponent("audio/prova-b1.m4a")
        try? FileManager.default.createDirectory(at: audio.deletingLastPathComponent(), withIntermediateDirectories: true)
        try? Data(repeating: 0, count: 2048).write(to: audio)
        let reg = Registrazione(file: audio, voce: Registrazione.attivita, chiave: Registrazione.attivita, cosa: "", esito: "",
                                cartella: store.cartellaDettati, cartellaRegistro: store.cartellaDettati, secondi: 4)
        let ad = reg.argomentiAttivita
        controlla("dictation args: \(ad.prefix(1)) … --durata 4 … --una-volta audio-…", ad.first == "voce" && ad.contains("--durata")
                  && ad[(ad.firstIndex(of: "--durata") ?? 0) + 1] == "4" && ad.suffix(2).first == "--una-volta" && ad.last == "audio-" + audio.lastPathComponent)
        let errore = await store.mandaRegistrazione(reg)
        controlla("mandaRegistrazione delivered it to the voice engine (no error)", errore == nil)
        for _ in 0..<200 where store.voceAttivita?.richieste?.first?.via != "voce" || store.voceAttivita?.richieste?.first?.finita != true {
            try? await Task.sleep(nanoseconds: 100_000_000)
            await store.caricaVoce()
        }
        let r2 = store.voceAttivita?.richieste?.first
        controlla("the dictation is a voice request: «\(r2?.stato_nome ?? "") · \(r2?.motivo ?? "")»", r2?.via == "voce" && r2?.finita == true)
        controlla("the engine has its own copy of the audio", (r2?.audio ?? "").hasSuffix(".m4a") && FileManager.default.fileExists(atPath: r2?.audio ?? ""))
        let mandato = audio.deletingLastPathComponent().appendingPathComponent("mandati").appendingPathComponent(audio.lastPathComponent)
        controlla("the app's audio, taken by the engine, is among the sent (R6, F2)", FileManager.default.fileExists(atPath: mandato.path) && !FileManager.default.fileExists(atPath: audio.path))

        let rimasto = audio.deletingLastPathComponent().appendingPathComponent("rimasto-b1.m4a")
        try? Data(repeating: 0, count: 2048).write(to: rimasto)
        try? FileManager.default.setAttributes([.modificationDate: Date().addingTimeInterval(-60)], ofItemAtPath: rimasto.path)
        store.cercaDettatiNonMandati()
        controlla("the leftover dictation shows among the cards", store.voceNonMandati.contains(rimasto))
        await store.mandaDettatoRimasto(rimasto)
        controlla("«Send it»: taken by the engine and moved among the sent", store.voceNonMandati.isEmpty && !FileManager.default.fileExists(atPath: rimasto.path))

        if let rp = r1?.riprova { await store.azioneVoce(rp) }
        controlla("Retry accepted: «\(store.coseEsito?.testo ?? "")»", store.coseEsito?.errore == false)

        if let id = r1?.id { store.voceChiuse.insert(id) }
        controlla("closed, no longer visible", !store.richiesteAVista.contains { $0.id == r1?.id })
        if let id = r1?.id { store.voceChiuse.remove(id) }
        print(ok ? "ALL GREEN" : "SOMETHING'S OFF")
        return ok
    }
}
