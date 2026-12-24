import AppKit
import SwiftUI



struct SBKApp: App {
    @NSApplicationDelegateAdaptor(DelegatoApp.self) private var delegato
    @State private var store = Store()

    @AppStorage(L.chiave) private var lingua = NomeApp.linguaDiPartenza

    init() {
        NSApplication.shared.setActivationPolicy(.regular)

        NSApplication.shared.disableRelaunchOnLogin()
    }

    var body: some Scene {





        Window(NomeApp.sigla(), id: "principale") {
            Principale()
                .environment(store)
                .id(lingua)




                .onChange(of: lingua) { Task { await store.linguaCambiata() } }


                .frame(minWidth: 1100, minHeight: 640)
                .onAppear {
                    delegato.store = store
                    store.finestraAperta = true
                    store.avvia()
                }
                .onDisappear { store.finestraAperta = false }

                .background(PonteFinestra(delegato: delegato))
        }
        .defaultSize(width: 1180, height: 780)
        .commands { Comandi(store: store) }


        Settings {
            ImpostazioniApp()
                .environment(store)
                .id(lingua)
        }
    }
}




@MainActor
final class DelegatoApp: NSObject, NSApplicationDelegate {

    weak var store: Store? {
        didSet {


            store?.riapriPrincipale = { [weak self] in self?.apriFinestra?() }
            if let store, let gesto = gestoInAttesa {
                gestoInAttesa = nil
                gesto(store)
            }
        }
    }


    private var gestoInAttesa: (@MainActor (Store) -> Void)?

    var apriFinestra: (() -> Void)?





    func applicationWillFinishLaunching(_ notification: Notification) {


        Avvisi.assegnaDelegato()
        NSAppleEventManager.shared().setEventHandler(self, andSelector: #selector(indirizzo(_:risposta:)),
                                                     forEventClass: AEEventClass(kInternetEventClass),
                                                     andEventID: AEEventID(kAEGetURL))
    }

    @objc func indirizzo(_ evento: NSAppleEventDescriptor, risposta: NSAppleEventDescriptor) {
        guard let testo = evento.paramDescriptor(forKeyword: AEKeyword(keyDirectObject))?.stringValue,
              let url = URL(string: testo), let gesto = Indirizzo(url) else { return }
        apri(gesto)
    }


    func application(_ application: NSApplication, open urls: [URL]) {
        if let gesto = urls.lazy.compactMap(Indirizzo.init).first { apri(gesto) }
    }


    func apri(_ s: Sezione) { apri(.sezione(s)) }



    func apri(_ gesto: Indirizzo) {
        if let store { gesto.fai(store) } else { gestoInAttesa = { gesto.fai($0) } }
        NSApp.activate()



        if case .impostazioni = gesto, store?.finestraAperta == true { return }


        apriFinestra?()
    }




    func applicationDidFinishLaunching(_ notification: Notification) {


        NSAppleEventManager.shared().setEventHandler(self, andSelector: #selector(indirizzo(_:risposta:)),
                                                     forEventClass: AEEventClass(kInternetEventClass),
                                                     andEventID: AEEventID(kAEGetURL))
        guard Avvisi.disponibili else { return }
        let versione = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "?"


        CodaAvvisi.avvia(in: CodaAvvisi.cartellaVera(), versione: versione,
                         stato: { await Avvisi.statoCoda() }) { avviso, nome in
            await Avvisi.consegna(avviso, id: nome)
        }
    }



    func applicationDidBecomeActive(_ notification: Notification) {
        guard Avvisi.disponibili else { return }
        Task { @MainActor in await CodaAvvisi.aggiornaStato() }
    }


    func applicationWillTerminate(_ notification: Notification) {
        CodaAvvisi.ferma()
    }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {


        if DelegatoApp.aggiornamentoInCorso { return .terminateNow }
        guard let store, let r = store.runVivo else { return .terminateNow }
        let avviso = NSAlert()

        avviso.messageText = L.l("Sta girando \(r.nomeAVista(comeLaTesta: true, altrimenti: "un run"))", "\(r.nomeAVista(comeLaTesta: true, altrimenti: "A run")) is running")
        let app = NomeApp.sigla(store.stato?.parole_app)
        avviso.informativeText = L.l(
            "Se chiudi \(app) il run continua, ma l'icona resta nel Dock finché non finisce. "
                + "La voce del Dock «Stop Running in Background» fermerebbe il run di colpo, senza chiudere bene i suoi "
                + "file. Conviene nascondere l'app, così ti avvisa quando ha finito.",
            "If you close \(app) the run keeps going, but the icon stays in the Dock until it finishes. "
                + "The Dock item “Stop Running in Background” would kill the run abruptly, without closing its "
                + "files properly. Better to hide the app, so it notifies you when it is done.")
        avviso.addButton(withTitle: L.l("Nascondi \(app)", "Hide \(app)"))
        avviso.addButton(withTitle: L.l("Chiudi lo stesso", "Close anyway"))
        if avviso.runModal() == .alertFirstButtonReturn {
            NSApp.hide(nil)
            return .terminateCancel
        }
        return .terminateNow
    }


    static var aggiornamentoInCorso: Bool {
        let segno = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("local.sbk.secondbrain/aggiornamento-in-corso")
        guard let attributi = try? FileManager.default.attributesOfItem(atPath: segno.path),
              let quando = attributi[.modificationDate] as? Date else { return false }
        return Date().timeIntervalSince(quando) < 600
    }



    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        guard let store else { return true }
        return !store.restaAFinestraChiusa
    }



    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        if !flag { apriFinestra?() }
        return true
    }
}



struct PonteFinestra: View {
    let delegato: DelegatoApp
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        Color.clear.frame(width: 0, height: 0)
            .onAppear {
                let apri = openWindow
                delegato.apriFinestra = { apri(id: "principale") }
            }
    }
}

extension Sezione {


    static let schemaIndirizzo = NomeApp.schemaIndirizzo



    static func daIndirizzo(_ url: URL) -> Sezione? {
        guard url.scheme?.lowercased() == schemaIndirizzo, url.host?.lowercased() == "sezione" else { return nil }
        let nome = url.pathComponents.filter { $0 != "/" }.first?.lowercased() ?? ""

        guard let s = Sezione(rawValue: nome), !nonAncoraInBarra.contains(s) else { return nil }
        return s
    }
}





enum Indirizzo: Equatable {
    case sezione(Sezione)
    case oggetto(Oggetto)
    case avviso(String)



    case dentro(Sezione, [String], dove: String?)


    case impostazioni(String, foglio: String?, riga: String?)

    init?(_ url: URL) {
        guard url.scheme?.lowercased() == Sezione.schemaIndirizzo else { return nil }
        let pezzi = url.pathComponents.filter { $0 != "/" }
        switch url.host?.lowercased() {
        case "sezione":
            guard let s = Sezione.daIndirizzo(url) else { return nil }
            let dove = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems?
                .first { $0.name == "dove" }?.value
            if RegistroSezioni.scheda(s)?.indirizzo != nil, pezzi.count >= 2 || dove != nil {
                self = .dentro(s, Array(pezzi.dropFirst()), dove: dove)
            } else {
                self = .sezione(s)
            }
        case "apri":

            guard pezzi.count >= 2, !pezzi[0].isEmpty, !pezzi[1].isEmpty else { return nil }
            self = .oggetto(Oggetto(tipo: pezzi[0].lowercased(), id: pezzi[1...].joined(separator: "/")))
        case "avviso":
            guard let id = pezzi.first, !id.isEmpty else { return nil }
            self = .avviso(pezzi.joined(separator: "/"))
        case "impostazioni":


            guard let s = pezzi.first?.lowercased(), PostiImpostazioni.ordine.contains(s), pezzi.count <= 2 else { return nil }
            let f = pezzi.count == 2 ? pezzi[1].lowercased() : nil
            if let f, !(PostiImpostazioni.fogli[s] ?? []).contains(f) { return nil }
            let riga = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems?
                .first { $0.name == "riga" }?.value.flatMap { $0.isEmpty ? nil : $0 }
            self = .impostazioni(s, foglio: f, riga: riga)
        default:
            return nil
        }
    }

    @MainActor func fai(_ store: Store) {
        switch self {
        case .sezione(let s): store.vaiA(s)
        case .oggetto(let o): store.apri(o)
        case .avviso(let id): store.apriAvviso(id)
        case .dentro(let s, let resto, let dove): RegistroSezioni.scheda(s)?.indirizzo?(store, resto, dove)
        case .impostazioni(let s, let foglio, let riga): store.apriImpostazioni(sezione: s, foglio: foglio, riga: riga)
        }
    }
}

extension Sezione {

    static func daEvento(_ evento: NSAppleEventDescriptor) -> Sezione? {
        guard let testo = evento.paramDescriptor(forKeyword: AEKeyword(keyDirectObject))?.stringValue,
              let url = URL(string: testo) else { return nil }
        return daIndirizzo(url)
    }
}

struct Comandi: Commands {
    let store: Store

    var body: some Commands {
        CommandGroup(replacing: .appInfo) {

            Button(L.l("Informazioni su \(NomeApp.sigla(store.stato?.parole_app))", "About \(NomeApp.sigla(store.stato?.parole_app))")) { Comandi.informazioni(store: store) }

            Button(ParoleCornice.frase("modifiche", "menu") ?? L.l("Modifiche in \(NomeApp.sigla(store.stato?.parole_app))…", "Changes in \(NomeApp.sigla(store.stato?.parole_app))…")) {
                store.modificheAperte = true
            }
        }
        CommandGroup(replacing: .newItem) {

            Button(store.t("voce_nuova").isEmpty ? L.l("Nuova task", "New task") : store.t("voce_nuova")) {
                store.sezione = .cose
                store.coseFuocoChiesto = .nuova
            }
            .keyboardShortcut("n", modifiers: .command)

            Button(store.t("voce_detta").isEmpty ? L.l("Detta…", "Dictate…") : store.t("voce_detta")) { store.detta() }
                .keyboardShortcut("n", modifiers: [.command, .shift])
                .disabled(store.microfonoAltrove)
        }
        CommandGroup(after: .toolbar) {
            Button(L.l("Aggiorna", "Refresh")) {
                Task { await store.aggiorna(fresco: true) }

                if store.sezione == .cose { Task { await store.caricaCose(rileggi: true) } }
            }
                .keyboardShortcut("r", modifiers: .command)
            Button(L.l("Cerca", "Search")) { NotificationCenter.default.post(name: .sbCerca, object: nil) }
                .keyboardShortcut("f", modifiers: .command)
            Button(L.l("Come si legge \(NomeApp.sigla(store.stato?.parole_app))", "How to read \(NomeApp.sigla(store.stato?.parole_app))")) { store.foglio = .guida }


            if store.sezione != .cose {



                Button(store.dettaglioAVista ? L.l("Nascondi il dettaglio", "Hide the detail") : L.l("Mostra il dettaglio", "Show the detail")) { store.ispettore.toggle() }
                    .keyboardShortcut("i", modifiers: [.command, .option])
                    .disabled(!store.paginaUsaDettaglio)
                    .help(store.paginaUsaDettaglio ? "" : store.aiutoDettaglioSpento)
            }
            Divider()


            ForEach(Sezione.inOrdine) { s in
                if let tasto = Comandi.tasto(s) {
                    //: (Data section) the six engine views open «Data» on their sheet, same shortcut as before.
                    Button(s.nome) { store.vaiA(s) }
                        .keyboardShortcut(tasto.0, modifiers: tasto.1)
                } else {
                    Button(s.nome) { store.vaiA(s) }
                }
            }
            Button(L.l("Vai al run", "Go to run")) { store.vaiA(.run) }
                .keyboardShortcut("j", modifiers: .command)
            Divider()
        }
        CommandMenu(Text(store.t("menu_task").isEmpty ? "Task" : store.t("menu_task"))) {
            MenuTaskComandi(store: store)
        }
        CommandMenu("Run") {





            let altri = ParoleBarra.altreVoci(store.stato)
            Button("\(ParoleBarra.nomePrincipale(store.stato))…") { ParoleBarra.apriPrincipale(store) }
                .keyboardShortcut("r", modifiers: [.command, .shift])
                .disabled(store.occupato)
            ForEach(altri.filter { !$0.spesa }) { voce in
                Button("\(voce.nome)…") { store.apri(voce) }
                    .disabled(store.occupato)
            }


            if store.stato?.azioni.runUnico != true {
                Divider()
                ForEach(altri.filter(\.spesa)) { voce in
                    Button("\(voce.nome)…") { store.apri(voce) }
                        .disabled(store.occupato)
                }
                Button(L.l("Full run completa…", "Complete full run…")) { store.apriSpesa() }
                    .disabled(store.occupato)
            }
            Divider()
            Button(L.l("Metti in pausa", "Pause")) {
                if let r = store.runVivo { Task { await store.pausa(r) } }
            }


            .disabled(store.runVivo == nil || !(store.comandiRun?.pausa.possibile ?? false))
            Button(L.l("Continua", "Continue")) {
                if let r = store.runVivo { Task { await store.continua(r) } }
            }
            .disabled(store.runVivo == nil || !(store.comandiRun?.continua.possibile ?? false))


            if store.runVivo != nil, let togli = store.comandiRun?.togli_pausa, togli.possibile {
                Button(togli.etichetta) {
                    if let r = store.runVivo { Task { await store.continua(r) } }
                }
            }
            Button(L.l("Riprendi da dove eri…", "Resume where you left off…")) {
                if let rp = store.stato?.ripresa { store.foglio = .riprendi(rp) }
            }
            .disabled(store.stato?.ripresa.map { store.fermo($0.azione) != nil } ?? true)
            Divider()
            Button(L.l("Ferma il run…", "Stop the run…")) {
                if let r = store.runVivo { store.foglio = .ferma(r) }
            }
            .keyboardShortcut(".", modifiers: .command)
            .disabled(store.runVivo == nil)
        }
    }




    static func tasto(_ s: Sezione) -> (KeyEquivalent, EventModifiers)? {
        RegistroSezioni.scheda(s)?.tasto
    }



    static func quandoCostruita() -> String? {
        guard let b = Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String, b.count == 12 else { return nil }
        let leggi = DateFormatter()
        leggi.locale = Locale(identifier: "en_US_POSIX")
        leggi.dateFormat = "yyyyMMddHHmm"
        guard let data = leggi.date(from: b) else { return nil }
        let scrivi = DateFormatter()

        scrivi.locale = Locale(identifier: L.inglese ? "en_GB" : "it_IT")

        scrivi.dateFormat = L.l("d MMMM yyyy 'alle' HH:mm", "d MMMM yyyy 'at' HH:mm")
        return scrivi.string(from: data)
    }


    @MainActor
    static func informazioni(store: Store) {
        let versione = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "?"



        let parole = store.stato?.parole_app
        let quando = quandoCostruita().map {
            NomeApp.frase("costruita", ["quando": $0], parole: parole) ?? L.l(", del \($0)", ", built \($0)")
        } ?? ""
        let aiuto = NomeApp.frase("aiuto", parole: parole)
            ?? L.l("\(NomeApp.esteso(parole)), la faccia per Mac di SBK", "\(NomeApp.esteso(parole)), the Mac face of SBK")
        let testo = "\(NomeApp.sigla(parole)) \(versione)\(quando).\n\(aiuto)."
        NSApp.orderFrontStandardAboutPanel(options: [
            .credits: NSAttributedString(
                string: testo,
                attributes: [.font: NSFont.systemFont(ofSize: 11), .foregroundColor: NSColor.secondaryLabelColor]
            )
        ])
    }
}




struct MenuTaskComandi: View {
    let store: Store

    var body: some View {
        let qui = store.sezione == .cose && !store.coseCampoAttivo && store.cose != nil
        let ids = qui ? store.idsAzione : []
        Group {
            if let c = store.cose {
                Button(c.t("voce_dettaglio")) {
                    store.daTasto {
                        if store.dettaglioCose { store.dettaglioCose = false }
                        else if let id = ids.first { store.cosaAperta = id; store.dettaglioCose = true }
                    }
                }
                .keyboardShortcut("i", modifiers: .command)
                .disabled(!qui || (ids.isEmpty && !store.dettaglioCose))
                Divider()
                VociTask(cose: c, store: store, ids: ids, tasti: true)
                    .disabled(!qui || ids.isEmpty)
                Divider()
                Button(c.t("impostazioni_apri")) { store.apriImpostazioni(Store.sezioneImpostazioni) }
                Button(c.t("voce_scegli_tutte")) { store.coseScelte = Set(store.righeAVista().map(\.id)) }
                    .disabled(!qui)
                Button(c.t("voce_deseleziona")) { store.daTasto { store.coseScelte = [] } }
                    .keyboardShortcut("a", modifiers: [.command, .shift])
                    .disabled(!qui || store.coseScelte.isEmpty)
                Button(c.t("voce_cerca")) { store.sezione = .cose; store.coseFuocoChiesto = .cerca }
                    .keyboardShortcut("f", modifiers: [.command, .option])
                    .disabled(store.coseCampoAttivo)
                Divider()
                Button(c.t("voce_vista_prima")) { store.daTasto { store.vistaVicina(-1) } }
                    .keyboardShortcut(.leftArrow, modifiers: [.command, .option])
                    .disabled(!qui)
                Button(c.t("voce_vista_dopo")) { store.daTasto { store.vistaVicina(1) } }
                    .keyboardShortcut(.rightArrow, modifiers: [.command, .option])
                    .disabled(!qui)
                Button(c.t("voce_fatte")) { store.sezione = .cose; store.coseVista = "fatte" }
                Button(c.t("voce_eliminate")) { store.sezione = .cose; store.coseVista = "eliminate" }
                Divider()
                Button(c.t("voce_rileggi")) { Task { await store.caricaCose(rileggi: true) } }
            }
        }
    }
}
