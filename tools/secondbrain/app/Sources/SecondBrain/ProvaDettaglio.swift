import AppKit
import Foundation










@MainActor
enum ProvaDettaglio {
    private static var fallite = 0


    static var statoDiProva: Stato?

    private static func controlla(_ nome: String, _ ok: Bool) {
        print("\(ok ? "OK  " : "FAIL") \(nome)")
        if !ok { fallite += 1 }
    }


    static let pagineDelDettaglio: [Sezione] = [.panoramica, .fonti, .pipeline]



    static var pagineSenza: [Sezione] {

        [.spesa, .run, .regole, .pagine] + RegistroSezioni.estensioni + [.strumenti, .posta, .firme, .inspiration, .plaud, .progetti]
    }


    static func aVista(_ s: Store) -> Bool {
        s.ispettore && ((s as? any PannelloDerivato)?.paginaUsaDettaglio ?? true)
    }

    static func nuovo() -> Store {
        let s = Store()
        s.modoIstantanea = true
        s.ricerca = ""
        s.ispettore = false
        s.selezione = nil
        return s
    }

    static func fai() -> Bool {
        let dominio = Bundle.main.bundleIdentifier ?? ProcessInfo.processInfo.processName
        let prima = UserDefaults.standard.persistentDomain(forName: dominio)
        defer {
            if let prima { UserDefaults.standard.setPersistentDomain(prima, forName: dominio) }
            else { UserDefaults.standard.removePersistentDomain(forName: dominio) }
        }
        controlla(L.l("la cornice dichiara la visibilità derivata (PannelloDerivato)", "the frame declares the derived visibility (derived panel)"), Store() is any PannelloDerivato)
        apertoDaFuori()
        andataERitorno()
        partenzaSuPipeline()
        vediDaOgniSezione()
        ricerca()
        attivita()
        print(fallite == 0 ? L.l("tutto OK", "all OK") : L.l("\(fallite) controlli falliti", "\(fallite) checks failed"))
        return fallite == 0
    }


    private static func apertoDaFuori() {
        let s = nuovo()
        s.scegli(Oggetto(tipo: "stadio", id: Istantanea.stepDellaFoto))
        for sez in pagineSenza {
            s.vaiA(sez)
            s.ispettore = true
            controlla(L.l("aperto da fuori, \(sez.rawValue): non a vista", "opened from outside, \(sez.rawValue): not visible"), !aVista(s))
        }
        for sez in pagineDelDettaglio {
            s.vaiA(sez)
            s.ispettore = true
            controlla(L.l("aperto da fuori, \(sez.rawValue): a vista", "opened from outside, \(sez.rawValue): visible"), aVista(s))
        }
    }



    private static func andataERitorno() {
        let s = nuovo()
        s.vaiA(.pipeline)
        s.scegli(Oggetto(tipo: "stadio", id: Istantanea.stepDellaFoto))
        controlla(L.l("Pipeline, step scelto: a vista", "Pipeline, step chosen: visible"), aVista(s))

        for sez in [Sezione.spesa, .pagine] + RegistroSezioni.estensioni.prefix(1) {
            s.vaiA(sez)
            controlla(L.l("da Pipeline a \(sez.rawValue): non a vista", "from Pipeline to \(sez.rawValue): not visible"), !aVista(s))
            s.vaiA(.pipeline)
            controlla(L.l("ritorno da \(sez.rawValue) a Pipeline: a vista", "back from \(sez.rawValue) to Pipeline: visible"), aVista(s))
            controlla(L.l("ritorno da \(sez.rawValue): lo stesso step", "back from \(sez.rawValue): the same step"), s.selezione == .stadio(Istantanea.stepDellaFoto))
        }

        s.ispettore = false
        s.vaiA(.spesa)
        s.vaiA(.pipeline)
        controlla(L.l("chiuso a mano, andata e ritorno: resta chiuso", "closed by hand, there and back: stays closed"), !aVista(s))
    }


    private static func partenzaSuPipeline() {
        let s = nuovo()
        s.tabDati = .pipeline
        s.sezione = .dati
        controlla(L.l("avvio su Pipeline: chiuso", "start on Pipeline: closed"), !aVista(s))
        s.scegli(Oggetto(tipo: "stadio", id: Istantanea.stepDellaFoto))
        controlla(L.l("avvio, step scelto: a vista", "start, step chosen: visible"), aVista(s))
        s.vaiA(.spesa)
        controlla(L.l("avvio, Model steps: non a vista", "start, Model steps: not visible"), !aVista(s))
        s.vaiA(.pipeline)
        controlla(L.l("avvio, ritorno: a vista", "start, back: visible"), aVista(s))
    }


    private static func vediDaOgniSezione() {
        let casi: [(String, String, Sezione)] = [("fonte", "gdrive", .fonti), ("stadio", Istantanea.stepDellaFoto, .pipeline),
                                                 ("fase", "scarico", .pipeline)]
        for sez in pagineSenza + pagineDelDettaglio {
            for (tipo, id, dove) in casi {
                let s = nuovo()
                s.vaiA(sez)
                s.scegli(Oggetto(tipo: tipo, id: id))
                let pagina = s.sezione == .dati ? s.tabDati : s.sezione
                let suUnaDelDettaglio = pagineDelDettaglio.contains(pagina)
                controlla(L.l("See \(tipo) da \(sez.rawValue): a vista", "See \(tipo) from \(sez.rawValue): visible"), aVista(s))

                controlla(L.l("See \(tipo) da \(sez.rawValue): pagina col pannello (\(pagina.rawValue))",
                              "See \(tipo) from \(sez.rawValue): page with the panel (\(pagina.rawValue))"),
                          suUnaDelDettaglio && (pagineDelDettaglio.contains(sez) || pagina == dove))
            }
        }
    }


    private static func ricerca() {
        let s = nuovo()
        s.vaiA(.spesa)
        s.ricerca = "drive"
        s.selezione = .fonte("gdrive")
        s.ispettore = true



        controlla(L.l("ricerca senza stato letto: niente risultati e niente pannello", "search without a state read: no results and no panel"), !aVista(s))
        if let stato = statoDiProva {
            s.stato = stato
            controlla(L.l("ricerca, fonte aperta: a vista", "search, source open: visible"), aVista(s))
        } else {
            print(L.l("SALTATA ricerca, fonte aperta: a vista (serve --stato <file>)", "SKIPPED search, source open: visible (needs --stato <file>)"))
        }
        s.ricerca = ""
        controlla(L.l("ricerca chiusa su Model steps: non a vista", "search closed on Model steps: not visible"), !aVista(s))
    }


    private static func attivita() {
        let s = nuovo()
        s.sezione = .cose
        let dettaglio = s.dettaglioCose
        s.vaiA(.pipeline)
        s.scegli(Oggetto(tipo: "stadio", id: Istantanea.stepDellaFoto))
        s.vaiA(.cose)
        controlla(L.l("Attività: il suo dettaglio non cambia", "Tasks: its detail does not change"), s.dettaglioCose == dettaglio)
    }
}
