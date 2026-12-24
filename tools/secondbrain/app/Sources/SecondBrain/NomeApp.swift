import SwiftUI

// MARK: - the app name, short and in full
//
// The app shows the full name next to the short one. The words come from the engine (`sb_parole.APP`, in
// `parole_app.app`); the fallbacks below are only for the first start with neither engine nor cache, and match the
// engine's edition file (`tools/secondbrain/sb_nome_app.py`). This is the only place in the Swift that writes the full
// name. Dock, notifications, "Force Quit" and the permission windows show the short and full name: installa.py writes
// them into the bundle's localized names, not the Swift.
//
// The other values that change from one edition to another live here too, so the shared code reads them instead of
// writing them: the URL scheme, the language the app starts in when nobody chose one, the folders where the repo is
// looked for when none is saved. Every edition has its own file with the same names. Saved preferences always win.

enum NomeApp {
    static let siglaRipiego = "SBK"
    static let estesoRipiego = "Super Brain Kernel"
    /// the app's URL scheme (`sbk://sezione/<name>`), the same one installa.py declares in the Info.plist. A protocol
    /// value, never translated
    static let schemaIndirizzo = "sbk"
    /// the interface language when the "lingua" key holds no choice yet (`L.corrente`, Settings). SBK starts in
    /// English whatever the Mac's language; Italian is a choice in Settings. Read only, nothing is saved
    static var linguaDiPartenza: String { "en" }
    /// where the repo is looked for when no folder is saved, relative to the home folder and in order
    /// (`Store.radiceDiPartenza`). The first one is also the one the "Can't find" page names when the repo is in none
    static let cartelleDelRepo = ["sbk", "Projects/sbk", "Developer/sbk", "Projects/SBK"]
    /// the programs that, besides the app, take the macOS permissions at each install (the Tools page). SBK has none
    /// of its own
    static let programmiPermessiRipiego: [String] = []
    /// how the stages that call a model pay when the engine does not say (`ModoSpesa.corrente`): SBK uses one key,
    /// the same value as `sb_nome_app.SPESA`
    static let spesaRipiego: ModoSpesa = .chiave

    /// a line of `parole_app.app` with its placeholders filled; nil if the engine does not send it. With `parole` it
    /// reads from the state the view observes (so it redraws), without, from what the Store passed to the frame.
    static func frase(_ chiave: String, _ valori: [String: String] = [:], parole: ParoleApp? = nil) -> String? {
        let diz = (parole ?? ParoleCornice.parole)?.dizionari["app"]
        guard var s = diz?[chiave], !s.isEmpty else { return nil }
        for (k, v) in valori { s = s.replacingOccurrences(of: "{\(k)}", with: v) }
        return s
    }

    static func sigla(_ parole: ParoleApp? = nil) -> String { frase("sigla", parole: parole) ?? siglaRipiego }
    static func esteso(_ parole: ParoleApp? = nil) -> String { frase("nome_esteso", parole: parole) ?? estesoRipiego }
}

/// The short and full name on one line at 13 points, the short name bold and the full name regular in the secondary
/// colour; on two lines, still at 13 points, if the column cannot hold it. Never truncated. Used by the head of the
/// sidebar, Settings › General and the "Changes" sheet.
struct TestaNome: View {
    @Environment(Store.self) private var store

    var body: some View {
        let parole = store.stato?.parole_app
        ViewThatFits(in: .horizontal) {
            HStack(alignment: .firstTextBaseline, spacing: 5) { sigla(parole); esteso(parole) }
                .fixedSize(horizontal: true, vertical: false)
            VStack(alignment: .leading, spacing: 1) { sigla(parole); esteso(parole) }
                .fixedSize(horizontal: true, vertical: false)
        }
        .lineLimit(1)
        .accessibilityElement(children: .combine)
        .help(NomeApp.frase("aiuto", parole: parole) ?? "")
    }

    private func sigla(_ p: ParoleApp?) -> some View { Text(NomeApp.sigla(p)).font(Testo.nome) }
    private func esteso(_ p: ParoleApp?) -> some View {
        Text(NomeApp.esteso(p)).font(Testo.corpo).foregroundStyle(.secondary)
    }
}
