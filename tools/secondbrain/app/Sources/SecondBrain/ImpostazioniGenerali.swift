import AppKit
import SwiftUI

// MARK: - the new tabs of the Settings window (Data section)

/// The common container of a Settings tab, without the big page title: above there is already the selected tab and the
/// window title. It scrolls, with the same step and measures as the other panels (`PannelloImpostazioniInspiration`).
/// Inside, the groups stack one below the other with a spacing of 18.
struct PannelloImpostazione<Contenuto: View>: View {
    @ViewBuilder var contenuto: () -> Contenuto

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) { contenuto() }
                .padding(20)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        .frame(minWidth: 640, minHeight: 460)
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
        }
    }
}

/// The app language, a pop-up with «English» and «Italian», bound to `@AppStorage("lingua")` (English by default, since
/// SBK is in English). Every change applies at once, no «Save». Below, the honest line: English is SBK's language;
/// Italian is a translation that arrives in stages and may still be partial. Here is the picker and the place to save the
/// choice; the bilingual engine and the translated words are a later step, they are not there yet.
struct SchedaLingua: View {
    @AppStorage("lingua") private var lingua = "en"

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: "Language")
            HStack(spacing: 14) {
                TesseraIcona(simbolo: "character.bubble", colore: .indigo, lato: 30)
                VStack(alignment: .leading, spacing: 2) {
                    Text("SBK's language").font(Testo.nome)
                    Text("It applies to the menus, the bar and the words of the app. It changes at once.")
                        .font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: Spazio.fratelli)
                Picker("", selection: $lingua) {
                    Text("English").tag("en")
                    Text("Italian").tag("it")
                }
                .labelsHidden().pickerStyle(.menu).fixedSize()
            }
            .padding(.horizontal, 14).padding(.vertical, 10)
            .scheda(interno: 0)
            //: the truth of now: English is the language of SBK, a translation is staged and may be incomplete
            Text("English is the language of SBK. A translation arrives in stages, the frame and the Settings first, then the rest. Until a part is translated it stays in English and stays readable.")
                .font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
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
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: "About")
            HStack(spacing: 14) {
                TesseraIcona(simbolo: "info.circle.fill", colore: .gray, lato: 30)
                VStack(alignment: .leading, spacing: 2) {
                    Text("SBK").font(Testo.nome)
                    Text("Version \(versione)")
                        .font(Testo.secondario).foregroundStyle(.secondary)
                }
                Spacer(minLength: Spazio.fratelli)
                Button("See the details") { Comandi.informazioni(store: store) }
                    .buttonStyle(.bordered)
            }
            .padding(.horizontal, 14).padding(.vertical, 10)
            .scheda(interno: 0)
        }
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

/// The «Permissions» tab: the macOS permissions SBK needs. SBK manages one, notifications, and shows its state with the
/// button to grant it or open System Settings. Generic on purpose: the open-source kernel names no account and no other
/// app, and asks for nothing beyond what it uses.
struct PannelloPermessi: View {
    var body: some View {
        PannelloImpostazione {
            SchedaPermessiApp()
        }
    }
}

/// The macOS permission state SBK manages: notifications. It reuses `store.permessoAvvisi`, measured at `.task` and when
/// the app comes back to the front, and offers the grant button or the Notifications pane when it is blocked.
struct SchedaPermessiApp: View {
    @Environment(Store.self) private var store

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: "macOS permissions")
            HStack(spacing: 14) {
                TesseraIcona(simbolo: simbolo, colore: colore, lato: 30)
                VStack(alignment: .leading, spacing: 2) {
                    Text("Notifications").font(Testo.nome)
                    Text(frase)
                        .font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: Spazio.fratelli)
                azione
            }
            .padding(.horizontal, 14).padding(.vertical, 10)
            .scheda(interno: 0)
            Text("SBK notifies you when a run finishes, when a phase closes or when an automation fails. Without the permission those alerts do not arrive. SBK asks for no other special permission.")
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

    private var frase: String {
        switch store.permessoAvvisi {
        case .dato: "Granted. Alerts can arrive."
        case .negato: "Blocked. They are re-enabled in System Settings, Notifications, SBK."
        case .daChiedere: "Not granted yet. Without it, alerts do not arrive."
        case .nonDisponibile: "Not measured right now."
        }
    }

    @ViewBuilder private var azione: some View {
        switch store.permessoAvvisi {
        case .negato:
            Button("Open Notifications") {
                let id = Bundle.main.bundleIdentifier ?? ""
                if let url = URL(string: "x-apple.systempreferences:com.apple.Notifications-Settings.extension?id=\(id)") {
                    NSWorkspace.shared.open(url)
                }
            }
            .buttonStyle(.bordered)
        case .daChiedere:
            Button("Allow notifications") { Task { await store.permettiAvvisi() } }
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
            SchedaSoglie(soglie: store.soglie)
            SchedaCartellaDati()
        }
        .task { await store.caricaSoglie() }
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

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: "Data folder")
            HStack(spacing: 14) {
                TesseraIcona(simbolo: "folder.fill", colore: .blue, lato: 30)
                VStack(alignment: .leading, spacing: 2) {
                    Text("Where SBK reads from").font(Testo.nome)
                    Text(percorso)
                        .font(Testo.secondario).foregroundStyle(.secondary)
                        .textSelection(.enabled).lineLimit(2).truncationMode(.middle)
                }
                Spacer(minLength: Spazio.fratelli)
                Button("Show in Finder") {
                    NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: store.radice)])
                }
                .buttonStyle(.bordered)
                Button("Choose…") { cambia() }
                    .buttonStyle(.bordered)
                    .disabled(store.modoIstantanea)
            }
            .padding(.horizontal, 14).padding(.vertical, 10)
            .scheda(interno: 0)
            Text("It is the repo folder the app reads. Change it only if you know what you are doing. SBK starts reading from the new folder.")
                .font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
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
        p.prompt = "Use this folder"
        if p.runModal() == .OK, let url = p.url {
            store.radice = url.path
            percorso = url.path
            Task { await store.aggiorna(fresco: true) }
        }
    }
}
