import AppKit
import SwiftUI

// MARK: - the new tabs of the Settings window (Data section)

/// The common container of a Settings tab, without the big page title: above there is already the selected tab and the
/// window title. It scrolls, with the same step and measures as the other panels (`PannelloImpostazioniInspiration`).
/// Inside, the groups stack one below the other with a spacing of 18.
struct PannelloImpostazione<Contenuto: View>: View {
    @ViewBuilder var contenuto: () -> Contenuto

    @Environment(\.nellaCornice) private var nellaCornice

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) { contenuto() }
                .padding(.horizontal, 20).padding(.bottom, 20).padding(.top, nellaCornice ? 4 : 20)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        .frame(minWidth: nellaCornice ? nil : 640, minHeight: nellaCornice ? nil : 460)
    }
}

// MARK: - General

/// The «General» tab: the app language and a pointer to About. Deliberately light, as the Settings-window rules want: few
/// things, the general ones. The alert on closing with a live run stays where it is (a context caution, not a preference)
/// and does not become a switch here.
struct PannelloGenerali: View {
    var body: some View {
        PannelloImpostazione {
            SchedaLingua()
            SchedaInformazioni()

            SchedaPrimoAvvio()
        }
    }
}





struct SchedaLingua: View {

    @AppStorage("lingua") private var lingua = NomeApp.linguaDiPartenza

    var body: some View {


        VStack(alignment: .leading, spacing: Spazio.fratelli) {
            TitoloGruppo(titolo: L.l("Lingua", "Language"))





            RigaComune(nome: L.l("Lingua di \(NomeApp.sigla())", "\(NomeApp.sigla())'s language"),
                       frase: L.l("Vale per i menu, la barra e le parole dell'app. Cambia subito.",
                                  "It applies to the menus, the bar and the words of the app. It changes at once."),
                       info: ParoleDati.frase("lingua_nota").map { [$0] } ?? []) {
                Picker("", selection: $lingua) {
                    Text(L.l("Italiano", "Italian")).tag("it")
                    Text("English").tag("en")
                }
                .labelsHidden().pickerStyle(.menu).fixedSize()
            } sotto: { EmptyView() }
            .scheda(interno: 0)
        }
    }
}

/// A pointer to the «About SBK» panel that already exists (`Comandi.informazioni`), without duplicating it: the app
/// version with, next to it, the button that opens the system panel with version, commit and engine.
struct SchedaInformazioni: View {
    @Environment(Store.self) private var store

    private var versione: String {
        Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "?"
    }

    var body: some View {



        VStack(alignment: .leading, spacing: Spazio.fratelli) {
            TitoloGruppo(titolo: L.l("Informazioni", "About"))
            VStack(alignment: .leading, spacing: Spazio.righeTesto) {
                HStack(alignment: .center, spacing: Spazio.fratelli) {

                    TestaNome()
                    Spacer(minLength: Spazio.fratelli)
                    Button(L.l("Vedi le informazioni", "See the details")) { Comandi.informazioni(store: store) }
                        .buttonStyle(.bordered)
                }
                Text(NomeApp.frase("versione", ["versione": versione], parole: store.stato?.parole_app)
                     ?? L.l("Versione \(versione)", "Version \(versione)"))
                    .font(Testo.secondario).foregroundStyle(.secondary)
            }
            .padding(.horizontal, Spazio.interno)
            .padding(.vertical, Spazio.fratelli)
            .scheda(interno: 0)
        }
    }
}








struct SchedaRimandiPagine: View {
    @Environment(Store.self) private var store
    @Environment(\.openWindow) private var apriFinestra


    @MainActor static var delProdotto: [RimandoAPagina] { [
        RimandoAPagina(sezione: .cose,
                       nome: { store in "\(Sezione.cose.nome) › \(SchedaRimandiPagine.nomeSettimana(store))" },
                       cosa: { L.l("I calendari che si vedono.", "The calendars shown.") },
                       apri: { store in
                           if let s = SchedaRimandiPagine.settimana(store) { store.coseVista = s.id }
                           store.vaiA(.cose)
                       }),
        RimandoAPagina(sezione: .pagine,

                       cosa: { L.l("Nascondi le prove.", "Hide the tests.") }),
    ] }


    @MainActor static func settimana(_ store: Store) -> SchedaCose? {
        store.cose?.schede?.first { $0.modo == "calendario" && !$0.nascosta }
    }

    @MainActor static func nomeSettimana(_ store: Store) -> String {
        settimana(store)?.nome ?? store.cose?.t("impostazioni_settimana") ?? L.l("Settimana", "Week")
    }

    private var righe: [RimandoAPagina] {
        (RegistroSezioni.rimandiDelleEstensioni + Self.delProdotto).filter { RegistroSezioni.conosce($0.sezione.rawValue) }
    }

    var body: some View {
        let righe = righe
        if !righe.isEmpty {
            VStack(alignment: .leading, spacing: Spazio.fratelli) {
                TitoloGruppo(titolo: L.l("Si regolano anche nelle loro pagine", "Also set in their pages"))
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(Array(righe.enumerated()), id: \.offset) { i, rimando in
                        if i > 0 { Separatore() }
                        riga(rimando)
                    }
                }
                .scheda(interno: 0)
            }
        }
    }

    private func riga(_ rimando: RimandoAPagina) -> some View {
        Button {
            if let apri = rimando.apri { apri(store) } else { store.vaiA(rimando.sezione) }
            guard !store.modoIstantanea else { return }

            apriFinestra(id: "principale")
        } label: {


            RigaComune(nome: rimando.nome?(store) ?? rimando.sezione.nome, frase: rimando.cosa()) {
                Image(systemName: "chevron.right")
                    .font(Testo.minimo.weight(.semibold))
                    .foregroundStyle(.tertiary)
            } sotto: { EmptyView() }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityElement(children: .combine)
    }
}

// MARK: - Alerts

/// The «Alerts» tab: it reuses `SchedaAvvisi` as is (it used to live in «Tools»). It already carries the four switches,
/// the permission row when it is missing and its `.task` that measures the permission, so the Settings window opened on
/// its own does not stay empty.
struct PannelloAvvisi: View {
    var body: some View {
        PannelloImpostazione {
            SchedaAvvisi()
        }
    }
}

// MARK: - Permissions

struct PannelloPermessi: View {
    @Environment(Store.self) private var store

    var body: some View {
        PannelloImpostazione {


            SezionePermessi { diPrima }
        }
    }

    private var diPrima: some View {
        Group {




            if let s = store.strumenti, let p = s.permessi, !(p.misure.isEmpty && senzaProgrammi) {
                SchedaPermessi(permessi: p)
            } else if store.strumenti != nil {



                SchedaPermessiApp()
            } else if let e = store.erroreStrumenti {
                Text(e).foregroundStyle(.secondary).scheda()
            } else {
                ProgressView().frame(maxWidth: .infinity).scheda()
            }
        }
        .task { await store.caricaStrumenti() }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            Task { await store.caricaStrumenti() }
        }
    }




    private var senzaProgrammi: Bool {
        (ParoleCornice.frase("edizione", "programmi_permessi")
            ?? NomeApp.programmiPermessiRipiego.joined(separator: ", ")).isEmpty
    }
}

/// The macOS permission state SBK manages: notifications. It reuses `store.permessoAvvisi`, measured at `.task` and when
/// the app comes back to the front, and offers the grant button or the Notifications pane when it is blocked.
struct SchedaPermessiApp: View {
    @Environment(Store.self) private var store

    var body: some View {
        let app = NomeApp.sigla(store.stato?.parole_app)
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: L.l("Permessi di macOS", "macOS permissions"))
            HStack(spacing: 14) {
                TesseraIcona(simbolo: simbolo, colore: colore, lato: 30)
                VStack(alignment: .leading, spacing: 2) {
                    Text(L.l("Avvisi", "Notifications")).font(Testo.nome)
                    Text(frase(app))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: Spazio.fratelli)
                azione
            }
            .padding(.horizontal, 14).padding(.vertical, 10)
            .scheda(interno: 0)
            Text(L.l("\(app) ti avvisa quando un run finisce, quando una fase si chiude o quando un automatismo non riesce. Senza il permesso quegli avvisi non arrivano. \(app) non chiede nessun altro permesso speciale.",
                     "\(app) notifies you when a run finishes, when a phase closes or when an automation fails. Without the permission those alerts do not arrive. \(app) asks for no other special permission."))
                .font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
        }
        .task { await store.aggiornaPermesso() }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            Task { await store.aggiornaPermesso() }
        }
    }

    private var simbolo: String {
        switch store.permessoAvvisi {
        case .dato: "checkmark.shield.fill"
        case .negato: "xmark.shield.fill"
        default: "exclamationmark.shield.fill"
        }
    }

    private var colore: Color {
        switch store.permessoAvvisi {
        case .dato: .green
        case .negato: .red
        default: .orange
        }
    }

    private func frase(_ app: String) -> String {
        switch store.permessoAvvisi {
        case .dato: L.l("Dato. Gli avvisi possono arrivare.", "Granted. Alerts can arrive.")
        case .negato: L.l("Bloccato. Si riaccende in Impostazioni di Sistema, Notifiche, \(app).",
                          "Blocked. They are re-enabled in System Settings, Notifications, \(app).")
        case .daChiedere: L.l("Non ancora dato. Senza, gli avvisi non arrivano.", "Not granted yet. Without it, alerts do not arrive.")
        case .nonDisponibile: L.l("Non misurato in questo momento.", "Not measured right now.")
        }
    }

    @ViewBuilder private var azione: some View {
        switch store.permessoAvvisi {
        case .negato:
            Button(L.l("Apri le Notifiche", "Open Notifications")) {
                let id = Bundle.main.bundleIdentifier ?? ""
                if let url = URL(string: "x-apple.systempreferences:com.apple.Notifications-Settings.extension?id=\(id)") {
                    NSWorkspace.shared.open(url)
                }
            }
            .buttonStyle(.bordered)
        case .daChiedere:
            Button(L.l("Permetti gli avvisi", "Allow notifications")) { Task { await store.permettiAvvisi() } }
                .buttonStyle(.borderedProminent)
                .disabled(store.modoIstantanea)
        default:
            EmptyView()
        }
    }
}

// MARK: - Advanced

/// The «Advanced» tab: the engine Adjustments (`SchedaSoglie`, reused) and the data folder. It loads the thresholds on
/// its own (`.task`), because «Mac status» no longer loads them. The data folder surfaces a preference that had no face
/// before.
struct PannelloAvanzate: View {
    @Environment(Store.self) private var store

    var body: some View {
        PannelloImpostazione {


            SchedeSoglieNuove()
            SchedaSoglie(soglie: store.soglie)
            SchedaCartellaDati()
        }
        .task {
            await store.caricaSoglie()
            await store.caricaSoglieTutte()
        }
    }
}

/// The folder SBK reads from (`store.radice`), so far without a face. Read-only, copyable, with «Show in Finder» and a
/// prudent «Choose…»: it never writes the path on its own, it opens a folder picker and only on the choice sets the new
/// root and restarts reading. Off in snapshot mode, because it writes a preference.
struct SchedaCartellaDati: View {
    @Environment(Store.self) private var store
    //: `store.radice` is computed on UserDefaults and @Observable does not track it, so the label is kept in a local
    //: state that updates on appear and after «Choose», otherwise it stayed on the old path.
    @State private var percorso = ""

    @State private var senzaMotore = false
    @State private var info = false


    private var bancoSenzaMotore: Bool {
        store.modoIstantanea && ProcessInfo.processInfo.environment["SB_CARTELLA_SENZA_MOTORE"] == "1"
    }
    private var bancoCambiata: Bool {
        store.modoIstantanea && ProcessInfo.processInfo.environment["SB_CARTELLA_CAMBIATA"] == "1"
    }

    var body: some View {

        let app = NomeApp.sigla(store.stato?.parole_app)


        VStack(alignment: .leading, spacing: Spazio.fratelli) {
            TitoloGruppo(titolo: L.l("Cartella dati", "Data folder"))
            VStack(alignment: .leading, spacing: Spazio.righeTesto) {
                HStack(alignment: .center, spacing: Spazio.fratelli) {
                    VStack(alignment: .leading, spacing: Spazio.righeTesto) {
                        Text(L.l("Da dove \(app) legge", "Where \(app) reads from")).font(Testo.nome)
                        Text(percorso)
                            .font(Testo.secondario).foregroundStyle(.secondary)
                            .textSelection(.enabled).lineLimit(2).truncationMode(.middle)
                    }
                    Spacer(minLength: Spazio.fratelli)
                    Button(L.l("Mostra nel Finder", "Show in Finder")) {
                        NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: store.radice)])
                    }
                    .buttonStyle(.bordered)
                    Button(L.l("Cambia…", "Choose…")) { cambia() }
                        .buttonStyle(.bordered)
                        .disabled(store.modoIstantanea)
                    Button { info.toggle() } label: {
                        Image(systemName: "info.circle").foregroundStyle(.secondary)
                    }
                    .buttonStyle(.borderless)
                    .help(L.l("Come funziona", "How it works"))
                    .accessibilityLabel(L.l("Come funziona", "How it works"))
                    .popover(isPresented: $info, arrowEdge: .trailing) {
                        Text(L.l("È la cartella del progetto SBK che l'app legge. Cambiala solo se sai cosa fai. \(app) ricomincia a leggere dalla cartella nuova.",
                                 "It is the SBK project folder the app reads. Change it only if you know what you are doing. \(app) starts reading from the new folder."))
                            .font(Testo.secondario)
                            .fixedSize(horizontal: false, vertical: true)
                            .padding(Spazio.interno)
                            .frame(width: MisureRiga.riquadroInfo, alignment: .leading)
                    }
                }
                if percorso != Store.radiceTrovata || bancoCambiata {
                    Button(store.parolaImpostazioni("cartella_torna") ?? L.l("Torna alla cartella trovata all'avvio", "Back to the folder found at start")) {
                        torna()
                    }
                    .buttonStyle(.link)
                    .font(Testo.secondario)
                    .disabled(store.modoIstantanea)
                }
                if senzaMotore || bancoSenzaMotore {
                    Label(store.parolaImpostazioni("cartella_senza_motore")
                          ?? L.l("In questa cartella non c'è il motore di \(app). Non è cambiato niente.",
                                 "This folder doesn't have \(app)'s engine. Nothing changed."),
                          systemImage: Simbolo.attenzione)
                        .font(Testo.secondario).foregroundStyle(.orange)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            .padding(.horizontal, Spazio.interno).padding(.vertical, Spazio.fratelli)
            .scheda(interno: 0)
        }
        .onAppear { percorso = store.radice }
    }

    /// The folder picker: a deliberate gesture. Only on the choice does it write the root and re-read everything. Never in snapshot mode.
    private func cambia() {
        guard !store.modoIstantanea else { return }
        let p = NSOpenPanel()
        p.canChooseDirectories = true
        p.canChooseFiles = false
        p.allowsMultipleSelection = false
        p.directoryURL = URL(fileURLWithPath: store.radice)
        p.prompt = L.l("Usa questa cartella", "Use this folder")
        if p.runModal() == .OK, let url = p.url {
            guard Store.haIlMotore(url.path) else {
                senzaMotore = true
                return
            }
            senzaMotore = false
            store.radice = url.path
            percorso = url.path
            Task { await store.aggiorna(fresco: true) }
        }
    }


    private func torna() {
        guard !store.modoIstantanea else { return }
        UserDefaults.standard.removeObject(forKey: "radice")
        senzaMotore = false
        percorso = store.radice
        Task { await store.aggiorna(fresco: true) }
    }
}
