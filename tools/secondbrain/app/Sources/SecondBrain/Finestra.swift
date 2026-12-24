import AppKit
import SwiftUI



extension Notification.Name {

    static let sbCerca = Notification.Name("local.sbk.secondbrain.cerca")

    static let sbNuovaTask = Notification.Name("local.sbk.secondbrain.nuovatask")
}

struct Principale: View {
    @Environment(Store.self) private var store

    var body: some View {
        @Bindable var store = store
        let barra = BarraLaterale.larghezza(store)
        NavigationSplitView {
            BarraLaterale()
                .navigationSplitViewColumnWidth(min: barra.min, ideal: barra.ideale, max: barra.max)
        } detail: {



            HStack(spacing: 0) {
                Contenuto()


                if store.pannelloFiltriAVista {
                    Rectangle().fill(Superficie.separatore).frame(width: 1)
                    PannelloFiltriBacheca()
                        .transition(.move(edge: .trailing).combined(with: .opacity))
                }



                if store.dettaglioAVista {
                    Rectangle().fill(Superficie.separatore).frame(width: 1)
                    Ispettore()
                        .frame(width: 320)
                        .frame(maxHeight: .infinity)
                        .background(Superficie.scheda)
                        .transition(.move(edge: .trailing).combined(with: .opacity))
                }
            }
            .animation(.smooth(duration: 0.25), value: store.dettaglioAVista)
            .animation(.smooth(duration: 0.25), value: store.pannelloFiltriAVista)
            .toolbar(removing: .title)
            .toolbar { BarraInAlto() }
        }









        .navigationTitle(NomeApp.sigla(store.stato?.parole_app))


        .background(SegnaFinestraPrincipale())
        .background(AperturaImpostazioni())
        .sheet(item: $store.foglio) { foglio in
            FoglioView(foglio: foglio)
        }

        .sheet(isPresented: $store.modificheAperte) {
            FoglioModifiche().environment(store)
        }

        .sheet(isPresented: Binding(get: { PrimoAvvio.condiviso.aperto }, set: { PrimoAvvio.condiviso.aperto = $0 })) {
            FoglioPrimoAvvio().environment(store)
        }
    }
}



struct SegnaFinestraPrincipale: NSViewRepresentable {
    final class Vista: NSView {
        override func viewDidMoveToWindow() {
            super.viewDidMoveToWindow()
            if let w = window { Store.finestraPrincipale = w }
        }
    }
    func makeNSView(context: Context) -> Vista { Vista() }
    func updateNSView(_ nsView: Vista, context: Context) {}
}


struct Contenuto: View {
    @Environment(Store.self) private var store

    var body: some View {
        Group {
            if store.cartellaMancante && store.stato == nil {
                CartellaMancante()
            } else if let stato = store.stato, !store.ricerca.trimmingCharacters(in: .whitespaces).isEmpty {
                PaginaRicerca(stato: stato)
            } else if let stato = store.stato {


                RegistroSezioni.pagina(store.sezione, stato)
            } else {
                Caricamento()
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Superficie.pagina)
    }
}


struct PaginaScorrevole<Contenuto: View>: View {
    let stato: Stato
    let titolo: String
    let sottotitolo: String

    var vaiA: String? = nil
    @ViewBuilder var contenuto: () -> Contenuto


    @Environment(\.misuraCorpo) private var misuraCorpo


    private var corpo: some View {
        VStack(alignment: .leading, spacing: 20) {
            Fasce(stato: stato)
            TitoloPagina(titolo: titolo, sottotitolo: sottotitolo)
            contenuto()
        }
        .padding(.horizontal, 28)
        .padding(.top, 18)
        .padding(.bottom, 28)
    }

    var body: some View {
        if misuraCorpo {
            corpo
        } else {
            scorrevole
        }
    }

    private var scorrevole: some View {
        ScrollViewReader { lettore in
            ScrollView {
                corpo





                .frame(minWidth: 0, maxWidth: 1240, alignment: .leading)
                .frame(maxWidth: .infinity, alignment: .center)
            }
            .onChange(of: vaiA) { _, nuovo in
                if let nuovo { withAnimation(.smooth(duration: 0.3)) { lettore.scrollTo(nuovo, anchor: .top) } }
            }
        }





        .frame(minWidth: 380, idealWidth: 560, maxWidth: .infinity)
    }
}



struct BarraLaterale: View {
    @Environment(Store.self) private var store













    static let parti: [[Sezione]] = [
        [.generale],
        [.dati, .plaud, .inspiration],
        [.posta, .firme, .pagine],
        [.strumenti],
    ]


    static let cima: [Sezione] = [.progetti, .cose]

    static var partiConEstensioni: [[Sezione]] { RegistroSezioni.parti(parti) }
    static var barraB: [Sezione] { partiConEstensioni.flatMap { $0 } }

    var body: some View {




        let scelta = Binding<Sezione?>(get: { store.modoIstantanea ? nil : store.sezione },
                                       set: { if let s = $0 { store.sezione = s; store.ricerca = "" } })
        List(selection: scelta) {


            Section {
                ForEach(BarraLaterale.cima) { s in
                    VoceBarra(sezione: s)
                        .tag(s)
                }
            }
            ForEach(BarraLaterale.partiConEstensioni, id: \.self) { parte in
                Section {
                    ForEach(parte) { s in
                        VoceBarra(sezione: s)
                            .tag(s)
                    }
                }
            }
        }
        .listStyle(.sidebar)






        .safeAreaInset(edge: .top, spacing: 0) {
            VStack(alignment: .leading, spacing: 8) {
                TestaNome()
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.leading, BarraLaterale.rientroTesta).padding(.trailing, 12)
                RicercaBarra()
                    .padding(.horizontal, BarraLaterale.rientroRicerca)
            }
            .padding(.top, 4).padding(.bottom, 8)
        }
        .safeAreaInset(edge: .bottom, spacing: 0) {
            PiedeBarra()
        }
    }


    static let rientroTesta: CGFloat = 19

    static let rientroRicerca: CGFloat = 10



    @MainActor static func larghezza(_ store: Store) -> (min: CGFloat, ideale: CGFloat, max: CGFloat) {
        if store.modoIstantanea, let v = ProcessInfo.processInfo.environment["SB_BARRA_LATERALE"].flatMap(Double.init),
           v >= 160, v <= 400 {
            return (CGFloat(v), CGFloat(v), CGFloat(v))
        }
        return (200, 220, 280)
    }
}




struct RicercaBarra: View {
    @Environment(Store.self) private var store

    @State private var chiamate = 0



    @MainActor static func cedeAProgetti(_ store: Store) -> Bool {
        let dati = ProgettiDati.condiviso
        return store.sezione == .progetti && dati.intero == nil && dati.elenco != nil
            && store.ricerca.trimmingCharacters(in: .whitespaces).isEmpty
    }

    var body: some View {



        CampoRicerca(testo: Binding(get: { store.ricerca }, set: { store.ricerca = $0 }),
                     valore: store.ricerca,
                     segnaposto: L.l("Fonti, run e comandi", "Sources, runs, commands"),
                     chiamate: chiamate)
            .frame(maxWidth: .infinity)



            .onReceive(NotificationCenter.default.publisher(for: .sbCerca)) { _ in
                if !RicercaBarra.cedeAProgetti(store) { chiamate += 1 }
            }
    }
}



struct CampoRicerca: NSViewRepresentable {
    @Binding var testo: String

    let valore: String
    let segnaposto: String

    let chiamate: Int

    func makeCoordinator() -> Coordinatore { Coordinatore(testo: $testo, chiamate: chiamate) }



    final class Campo: NSSearchField {
        var frase = "" { didSet { if frase != oldValue { needsLayout = true } } }
        private var misura: CGFloat = 0

        override func layout() {
            super.layout()
            guard let cella = cell as? NSSearchFieldCell else { return }
            let spazio = cella.searchTextRect(forBounds: bounds).width - 4
            guard spazio > 0, spazio != misura || placeholderAttributedString?.string != frase else { return }
            misura = spazio
            let base = NSFont.systemFont(ofSize: NSFont.systemFontSize)
            var corpo = base.pointSize
            while corpo > 11, (frase as NSString).size(withAttributes: [.font: NSFont.systemFont(ofSize: corpo)]).width > spazio {
                corpo -= 0.5
            }
            placeholderAttributedString = NSAttributedString(string: frase, attributes: [
                .font: NSFont.systemFont(ofSize: corpo),
                .foregroundColor: NSColor.placeholderTextColor,
            ])
        }
    }

    func makeNSView(context: Context) -> NSSearchField {
        let campo = Campo()
        campo.frase = segnaposto
        campo.placeholderString = segnaposto
        campo.stringValue = testo
        campo.sendsSearchStringImmediately = true
        campo.sendsWholeSearchString = false
        campo.lineBreakMode = .byTruncatingTail
        campo.delegate = context.coordinator
        campo.target = context.coordinator
        campo.action = #selector(Coordinatore.cambiato(_:))

        campo.setContentHuggingPriority(.defaultLow, for: .horizontal)
        campo.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        return campo
    }

    func updateNSView(_ campo: NSSearchField, context: Context) {
        let c = context.coordinator
        c.testo = $testo
        if campo.stringValue != valore { campo.stringValue = valore }
        if let c = campo as? Campo, c.frase != segnaposto { c.frase = segnaposto }
        if c.chiamate != chiamate {
            c.chiamate = chiamate
            DispatchQueue.main.async { campo.window?.makeFirstResponder(campo) }
        }
    }

    final class Coordinatore: NSObject, NSSearchFieldDelegate {
        var testo: Binding<String>
        var chiamate: Int

        init(testo: Binding<String>, chiamate: Int) {
            self.testo = testo
            self.chiamate = chiamate
        }


        @objc func cambiato(_ campo: NSSearchField) { scrivi(campo.stringValue) }

        func controlTextDidChange(_ n: Notification) {
            if let campo = n.object as? NSSearchField { scrivi(campo.stringValue) }
        }

        private func scrivi(_ s: String) { if testo.wrappedValue != s { testo.wrappedValue = s } }
    }
}

struct VoceBarra: View {
    let sezione: Sezione
    @Environment(Store.self) private var store

    var body: some View {
        //: (Data section) «Data» pulses when a run is alive, the same condition that pulsed «Run» before.
        let vivo = (sezione == .run || sezione == .dati) && (store.runVivo != nil || store.stato?.da_fuori.attivo == true)
        Label {
            HStack(spacing: 5) {
                Text(sezione.nome)
                if sezione == .cose, let segno = store.voceSegno {

                    Image(systemName: segno == "registra" ? "mic.fill" : (segno == "chiede" ? "questionmark.circle.fill" : "waveform"))
                        .font(.system(size: 10))
                        .foregroundStyle(segno == "registra" ? Color.red : (segno == "chiede" ? Salute.attenzione.colore : Color.secondary))
                        .symbolEffect(.pulse, options: .repeating, isActive: segno != "chiede")
                        .help(store.t(segno == "registra" ? "aiuto_voce_registra" : (segno == "chiede" ? "aiuto_voce_chiede" : "aiuto_voce_lavora")))
                }
                if numeroAMano, conteggio > 0 {
                    Spacer(minLength: 4)

                    NumeroOverview(n: conteggio, guasto: sezione == .generale && store.stato?.avvisi_conti?.valore?.peggiore == "errore",
                                   colore: sezione == .progetti ? ColoreProgetto.parola("attesa") : nil)
                }
            }
        } icon: {
            Image(systemName: sezione.simbolo)
                .symbolEffect(.pulse, options: .repeating, isActive: vivo)
        }


        .badge(numeroAMano ? 0 : conteggio)

        .listRowBackground(store.modoIstantanea && store.sezione == sezione
                           ? RoundedRectangle(cornerRadius: 6, style: .continuous).fill(Color.primary.opacity(0.1))
                               .padding(.horizontal, 10)
                           : nil)

        .help(sezione == .cose ? (store.cose?.testi?["aiuto_barra"]
                                  ?? store.cose?.aiuto_numero.map { "\(store.t("sottotitolo")) \($0) (⌘T)" } ?? sezione.aiuto)

              : sezione == .progetti ? ProgettiDati.condiviso.aiutoBarra : sezione.aiuto)
    }



    private var numeroAMano: Bool { sezione == .generale || sezione == .progetti }


    private var conteggio: Int {


        RegistroSezioni.scheda(sezione)?.conto?(store, store.stato) ?? 0
    }
}




struct NumeroOverview: View {
    let n: Int
    let guasto: Bool

    var colore: Color? = nil

    var body: some View {
        Text("\(n)")

            .font(.subheadline.monospacedDigit())
            .foregroundStyle(guasto ? Salute.errore.colore : (colore ?? Color.primary))
            .fontWeight(guasto || colore != nil ? .semibold : .medium)


            .drawingGroup()

            .padding(.trailing, 3)
            .accessibilityLabel("\(n)")
    }
}



struct PiedeBarra: View {
    @Environment(Store.self) private var store

    private var app: String { NomeApp.sigla(store.stato?.parole_app) }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            if let m = store.stato?.memoria {
                RigaMac(memoria: m, sonno: store.stato?.sonno)
            }
            rigaLettura
            //: (Data section) the Settings door at the foot of the bar: it opens the same window as ⌘, (one hub), not a
            //: second copy inside the main window.
            rigaImpostazioni
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 12)
    }






    private var etichettaImpostazioni: some View {
        HStack(spacing: Spazio.simboloTesto) {
            Label(L.l("Impostazioni", "Settings"), systemImage: "gearshape")
            Spacer(minLength: 0)


            SegnoPermessi(comeImmagine: true)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    @ViewBuilder private var rigaImpostazioni: some View {
        if #available(macOS 14.0, *) {
            SettingsLink {
                etichettaImpostazioni
            }
            .buttonStyle(.borderless)
            .font(.caption)
            .foregroundStyle(.secondary)
            .help(aiutoImpostazioni)
        } else {
            Button {
                NSApp.sendAction(Selector(("showSettingsWindow:")), to: nil, from: nil)
            } label: {
                etichettaImpostazioni
            }
            .buttonStyle(.borderless)
            .font(.caption)
            .foregroundStyle(.secondary)
            .help(aiutoImpostazioni)
        }
    }




    private var aiutoImpostazioni: String {
        L.l("Le impostazioni di \(app). Avvisi, run, fonti, Mac, permessi e altro (⌘,)", "\(app)'s settings. Notifications, runs, sources, Mac, permissions and more (⌘,)")
    }

    private var rigaLettura: some View {
        HStack(spacing: 6) {
            if store.leggendo {
                ProgressView().controlSize(.mini)
            } else {
                Image(systemName: store.errore == nil ? "checkmark.circle" : Simbolo.attenzione)
                    .foregroundStyle(store.errore == nil ? Color.secondary : Salute.attenzione.colore)
            }
            Text(riga).lineLimit(2)
                .help(L.l("Quando l'app ha letto lo stato dal motore l'ultima volta. Mentre è aperta lo rilegge da sola.", "When the app last read the state from the engine. While it is open it re-reads it on its own."))
            Spacer(minLength: 0)
            Button {
                Task { await store.aggiorna(fresco: true) }
            } label: {
                Image(systemName: Simbolo.aggiorna)
            }
            .buttonStyle(.borderless)
            .help(L.l("Rileggi adesso (⌘R)", "Re-read now (⌘R)"))
            .disabled(store.leggendo)
            Button {
                store.foglio = .guida
            } label: {
                Image(systemName: "questionmark.circle")
            }
            .buttonStyle(.borderless)
            .help(L.l("Come si legge \(app)", "How to read \(app)"))
        }
        .font(.caption)
        .foregroundStyle(.secondary)
    }

    private var riga: String {
        guard let quando = store.lettoAlle else { return L.l("Non ancora letto", "Not read yet") }
        let ora = Quando.ora24(quando)
        if store.daCache { return L.l("Stato delle \(ora), controllo…", "State as of \(ora), checking…") }
        if store.errore != nil { return L.l("Non aggiornato, letto alle \(ora)", "Not updated, read at \(ora)") }
        return L.l("Aggiornato alle \(ora)", "Updated at \(ora)")
    }
}


struct RigaMac: View {
    let memoria: Memoria
    let sonno: Sonno?

    var body: some View {
        HStack(spacing: 6) {
            Image(systemName: "laptopcomputer").foregroundStyle(colore)
            Text(testo).lineLimit(1).minimumScaleFactor(0.85)
            Spacer(minLength: 0)
        }
        .font(.caption)
        .foregroundStyle(.secondary)
        .help(L.l("La memoria è quanto il compressore è vicino al limite, la misura che anticipa i blocchi del Mac. Sotto il \(memoria.ok)% è tranquillo, dall'\(memoria.rischio)% un run lungo rischia. Il disco è lo spazio libero sul disco del Mac.", "Memory is how close the compressor is to the limit, the measure that foreshadows Mac freezes. Below \(memoria.ok)% it's calm, from \(memoria.rischio)% a long run is risky. Disk is the free space on the Mac's disk."))
    }


    private var testo: String {
        var pezzi: [String] = []
        if let p = memoria.pressione_pct { pezzi.append(L.l("Memoria \(p)%", "Memory \(p)%")) }
        if let s = sonno, s.alimentazione == "batteria" {
            pezzi.append(L.l("batteria\(s.carica.map { " \($0)%" } ?? "")", "battery\(s.carica.map { " \($0)%" } ?? "")"))
        } else if let libero = memoria.disco_libero_gb {

            pezzi.append(L.l("disco \(Self.spazio(libero, ",")) liberi", "disk \(Self.spazio(libero, ".")) free"))
        }
        return pezzi.isEmpty ? "Mac" : pezzi.joined(separator: " · ")
    }


    private static func spazio(_ gb: Int, _ virgola: String) -> String {
        if gb < 1000 { return "\(gb) GB" }
        let tb = (Double(gb) / 100).rounded() / 10
        return String(format: "%.1f TB", tb).replacingOccurrences(of: ".", with: virgola)
    }

    private var colore: Color {
        guard let p = memoria.pressione_pct else { return .secondary }
        if p >= memoria.rischio { return Salute.errore.colore }
        if p >= memoria.ok { return Salute.attenzione.colore }
        return Salute.ok.colore
    }
}



struct BarraInAlto: ToolbarContent {
    @Environment(Store.self) private var store

    var body: some ToolbarContent {



        ToolbarItem(placement: .principal) {
            HStack(spacing: Spazio.fratelli) {
                Capsula()
                SegnoAvvisi()
            }
        }
        .prioritaBarra(.alta)




        ToolbarItemGroup(placement: .primaryAction) {
            MenuRun()
        }
        .prioritaBarra(.alta)
        ToolbarSpacer(.fixed, placement: .primaryAction)
        ToolbarItem(placement: .primaryAction) {
            Button {

                if store.sezione == .cose {
                    if store.dettaglioCose { store.dettaglioCose = false }
                    else if let id = store.idsAzione.first { store.cosaAperta = id; store.dettaglioCose = true }
                } else {
                    store.ispettore.toggle()
                }
            } label: {
                Label(L.l("Dettaglio", "Detail"), systemImage: Simbolo.ispettore)
            }



            .disabled(store.sezione != .cose && !store.paginaUsaDettaglio)
            .help(store.sezione != .cose && !store.paginaUsaDettaglio
                  ? store.aiutoDettaglioSpento
                  : L.l("Mostra o nasconde il dettaglio della cosa scelta (⌥⌘I)", "Shows or hides the detail of the selected thing (⌥⌘I)"))
        }
        .prioritaBarra(.bassa)





        if store.stato?.azioni.runUnico != true {
            ToolbarItem(placement: .primaryAction) {
                PulsanteCompleta()
            }
        }
    }
}



enum PrioritaBarra { case alta, bassa }

extension ToolbarContent {



    @ToolbarContentBuilder
    func prioritaBarra(_ p: PrioritaBarra) -> some ToolbarContent {
        #if compiler(>=6.4)
        if #available(macOS 26.1, *) {
            self.visibilityPriority(p == .alta ? .high : .low)
        } else {
            self
        }
        #else
        self
        #endif
    }
}


struct PulsanteCompleta: View {
    @Environment(Store.self) private var store

    var body: some View {


        if store.runVivo == nil, let stato = store.stato, !stato.azioni.runUnico {
            Button {
                store.apriSpesa()
            } label: {
                Label {
                    Text(stato.c("bottone"))
                } icon: {
                    Image(systemName: Simbolo.completa).foregroundStyle(.purple)
                }
            }
            .labelStyle(.titleAndIcon)
            .buttonStyle(.bordered)
            .controlSize(.small)
            .disabled(store.occupato)
            .help(aiuto(stato))
        }
    }

    private func aiuto(_ stato: Stato) -> String {
        if store.occupato { return store.daCache ? L.l("Controllo cosa gira, un momento.", "Checking what's running, one moment.") : stato.azioni.perche }
        var t = stato.c("aiuto_bottone")
        if let totale = store.stima?.totale {
            t += " " + stato.c("aiuto_bottone_stima", ["cifra": stato.c("cifra", ["n": Cifre.conPunti(totale)])])
        }
        return t
    }
}



enum Cifre {
    static func conPunti(_ x: Double) -> String { conPunti(Int(x.rounded())) }

    static func conPunti(_ n: Int) -> String {
        let cifre = String(abs(n))
        var gruppi: [String] = []
        var fine = cifre.endIndex
        while fine > cifre.startIndex {
            let inizio = cifre.index(fine, offsetBy: -3, limitedBy: cifre.startIndex) ?? cifre.startIndex
            gruppi.insert(String(cifre[inizio..<fine]), at: 0)
            fine = inizio
        }
        return (n < 0 ? "-" : "") + gruppi.joined(separator: ".")
    }




    static func nellaLingua(_ n: Int) -> String {
        let italiano = conPunti(n)
        return L.inglese ? italiano.replacingOccurrences(of: ".", with: ",") : italiano
    }
}




struct Capsula: View {
    @Environment(Store.self) private var store

    var body: some View {
        Button {



            let c = store.runVivo == nil && store.stato?.da_fuori.attivo != true ? store.stato?.capsula : nil
            if let azione = c?.azione?.valore {
                store.esegui(azione)
            } else if let id = c?.run_id?.valore {
                store.apriRun(id)
            } else {
                store.vaiA(.run)
            }
        } label: {
            HStack(spacing: Spazio.fratelli) {
                contenuto
            }
            .lineLimit(1)
            .font(.callout)
            .padding(.horizontal, 12)

            .frame(maxWidth: store.runVivo != nil || store.stato?.da_fuori.attivo == true ? 460 : 340)
            .overlay(alignment: .bottomLeading) { lineaAvanzamento }
        }
        .buttonStyle(.plain)
        .help(aiutoCapsula)
    }


    private var aiutoCapsula: String {
        let c = store.stato?.capsula
        if store.runVivo != nil { return c?.aiuto_run ?? "" }
        if store.stato?.da_fuori.attivo == true { return c?.aiuto_terminale ?? "" }
        return c?.aiuto ?? ""
    }


    @ViewBuilder private var lineaAvanzamento: some View {
        let frazione = store.runVivo != nil
            ? (store.avanzamento ?? store.runVivo?.avanzamento)?.previsione?.frazione_tempo
            : (store.stato?.da_fuori.attivo == true ? store.stato?.da_fuori.giro?.previsione?.frazione_tempo : nil)
        if let f = frazione {
            GeometryReader { g in
                Capsule().fill(Salute.inCorso.colore)
                    .frame(width: max(4, g.size.width * min(1, max(0, f))), height: 2)
                    .frame(maxHeight: .infinity, alignment: .bottom)
            }
            .padding(.horizontal, 12)
            .accessibilityHidden(true)
        }
    }

    @ViewBuilder private var contenuto: some View {
        if let r = store.runVivo {
            if (store.comandiRun ?? r.comandi)?.continua.possibile == true {
                Image(systemName: "pause.circle.fill").foregroundStyle(.orange)
            } else {
                ProgressView().controlSize(.small)
            }

            Text(r.nomeAVista(comeLaTesta: true)).fontWeight(.semibold)

            let pausa = (store.comandiRun ?? r.comandi)?.frase ?? ""
            Text(store.fermoRichiesto.contains(r.run_id) ? L.l("si sta fermando", "stopping") : (pausa.isEmpty ? (store.rigaRun ?? r.riga ?? "") : pausa))
                .foregroundStyle(.secondary)
        } else if let s = store.stato, s.da_fuori.attivo {
            ProgressView().controlSize(.small)
            Text(s.capsula?.da_terminale ?? "").fontWeight(.semibold)
            Text(s.da_fuori.frase).foregroundStyle(.secondary)
        } else if let c = store.stato?.capsula {
            let salute = Salute(motore: c.salute)



            Image(systemName: Simbolo.da(c.simbolo) ?? salute.simbolo)
                .foregroundStyle(salute == .ok ? Salute.neutra.colore : salute.colore)
            Text(c.frase)
        }




    }
}




struct PulsantiRun: View {
    @Environment(Store.self) private var store

    var body: some View {
        if let r = store.runVivo {
            PulsantePausa(run: r)
            Button(role: .destructive) {
                store.foglio = .ferma(r)
            } label: {
                Label(store.fermoRichiesto.contains(r.run_id) ? L.l("Si sta fermando", "Stopping") : L.l("Ferma", "Stop"), systemImage: Simbolo.ferma)
            }
            .labelStyle(.titleAndIcon)
            .buttonStyle(.borderedProminent)
            .tint(.red)
            .disabled(store.fermoRichiesto.contains(r.run_id))
            .help(L.l("Ferma il run (⌘.)", "Stop the run (⌘.)"))
        }
    }
}





struct Fasce: View {



    enum Quali { case tutte, pagina, segno }

    let stato: Stato

    var quali: Quali? = nil

    var pulsantiSotto = false
    @Environment(Store.self) private var store

    @AppStorage("lavoriNascosti") private var nascosti = ""

    var body: some View {
        let q = quali ?? (store.avvisiInteri ? .tutte : .pagina)

        let diSistema = q != .pagina

        let diPagina = q != .segno


        VStack(alignment: .leading, spacing: Spazio.fratelli) {





            if diSistema, let registro = store.fasceDelRegistro(stato, quali: q, pulsantiSotto: pulsantiSotto) {
                registro
            } else if diSistema, let lav = stato.lavori, lav.letto, let primo = lav.errori.first, !lav.frase.isEmpty,
               !chiavi(lav).allSatisfy(nascoste.contains) {
                Fascia(salute: .errore, testo: lav.frase, dettaglio: nil, pulsantiSotto: pulsantiSotto) {
                    if let azione = primo.azione {
                        Button(azione.etichetta) { store.esegui(azione, oggetto: primo.oggetto) }
                    }
                    Button(L.l("Nascondi fino al prossimo errore", "Hide until the next error")) { nascosti = chiavi(lav).joined(separator: "\n") }
                }
            }
            if diSistema, let errore = store.errore {

                Fascia(salute: .attenzione,
                       testo: store.lettoAlle.map { L.l("\(errore) Quello che vedi è delle \(Quando.ora24($0)).", "\(errore) What you see is from \(Quando.ora24($0)).") }
                           ?? L.l("\(errore) Quello che vedi è l'ultima copia salvata.", "\(errore) What you see is the last saved copy."),
                       dettaglio: store.dettaglioErrore, pulsantiSotto: pulsantiSotto) {
                    Button(L.l("Riprova", "Retry")) { Task { await store.aggiorna(fresco: true) } }
                }
            }
            if diSistema, (stato.contratto ?? 0) != contrattoAtteso {
                Fascia(salute: .attenzione, testo: Self.fraseContratto, dettaglio: nil, pulsantiSotto: pulsantiSotto) { EmptyView() }
            } else if store.aggiornando {

                if diPagina {
                    Fascia(salute: .inCorso,
                           testo: L.l("Aggiorno \(NomeApp.sigla(store.stato?.parole_app)). Quando la compilazione finisce si chiude e si riapre da sola, i run in corso continuano.", "Updating \(NomeApp.sigla(store.stato?.parole_app)). When the build finishes it closes and reopens on its own, runs in progress continue."),
                           dettaglio: store.logAggiornamento, pulsantiSotto: pulsantiSotto) { EmptyView() }
                }
            } else if diSistema, let f = store.versioneFissata {

                Fascia(salute: .neutra, testo: Self.fraseVersioneFissata(f.versione), dettaglio: nil,
                       pulsantiSotto: pulsantiSotto) {

                    Button(L.l("Aggiorna adesso", "Update now")) { Task { await store.aggiornaApp() } }
                }
            } else if diSistema, store.aggiornamentoDisponibile, let motivo = store.aggiornamentoNonRiuscito {

                Fascia(salute: .attenzione,
                       testo: L.l("L'aggiornamento di \(NomeApp.sigla(store.stato?.parole_app)) non è riuscito. Resta la versione di prima.", "\(NomeApp.sigla(store.stato?.parole_app))'s update didn't go through. The previous version stays."),
                       dettaglio: motivo.isEmpty ? nil : motivo, pulsantiSotto: pulsantiSotto) {
                    Button(L.l("Riprova", "Retry")) { Task { await store.aggiornaApp() } }
                }
            } else if diSistema, store.aggiornamentoDisponibile {
                Fascia(salute: .neutra, testo: Self.fraseVersioneNuova,


                       dettaglio: Comandi.quandoCostruita().map { L.l("Quella che usi è del \($0).", "The one you use is from \($0).") },
                       pulsantiSotto: pulsantiSotto) {
                    Button(L.l("Aggiorna adesso", "Update now")) { Task { await store.aggiornaApp() } }
                        .buttonStyle(.borderedProminent)
                }
            }



            if diPagina, let avviso = store.avvisoAVista {
                Fascia(salute: .attenzione, testo: avviso, dettaglio: nil, pulsantiSotto: pulsantiSotto) {
                    Button(L.l("Chiudi", "Close")) { store.avviso = nil }
                }
            }
            if diPagina, let notizia = store.notizia {
                FasciaNotizia(notizia: notizia)
            }
            if diSistema, let r = store.mentreEriVia.last.map({ Self.rigaViva($0, stato: stato) }) {


                Fascia(salute: Segnale.runAllineato(r, stato: stato).salute, testo: Self.fraseMentreEriVia(r, stato: stato),
                       dettaglio: r.dettaglioDelloStato(), pulsantiSotto: pulsantiSotto) {
                    Button(L.l("Vedi", "See")) {
                        store.vaiA(.run)
                        store.mentreEriVia = []
                    }
                    Button(L.l("Chiudi", "Close")) { store.mentreEriVia = [] }
                }
            }
        }

        .task(id: stato.lavori.map(chiavi)?.joined(separator: "|") ?? "") {

            guard !store.modoIstantanea, !store.notificheDalloStore, let lav = stato.lavori, lav.letto else { return }
            await Avvisi.lavori(lav.daNotificare)
        }
    }



    private func chiavi(_ lav: Lavori) -> [String] { lav.daNotificare.map(\.chiave_avviso) }
    private var nascoste: Set<String> { Set(nascosti.split(separator: "\n").map(String.init)) }


    static var fraseContratto: String {
        L.l("Il motore parla una versione diversa da questa app. Quello che vedi può essere incompleto. Va reinstallata l'app.",
            "The engine speaks a different version from this app. What you see may be incomplete. The app needs to be reinstalled.")
    }


    static var fraseVersioneNuova: String {
        L.l("C'è una versione nuova di \(NomeApp.sigla()). I run in corso continuano anche durante l'aggiornamento.",
            "There's a new version of \(NomeApp.sigla()). Runs in progress continue even during the update.")
    }
    static func fraseVersioneFissata(_ versione: String) -> String {
        L.l("Sei tornato alla \(versione), e \(NomeApp.sigla()) non si aggiorna più da sola finché non lo chiedi.",
            "You went back to \(versione), and \(NomeApp.sigla()) won't update on its own until you ask.")
    }








    static func fraseMentreEriVia(_ r: Run, stato: Stato?) -> String {
        if let via = r.stato_a_vista?.via, !via.isEmpty { return via }
        if let via = r.via_ripreso, !via.isEmpty { return via }
        let parola = Segnale.runAllineato(r, stato: stato).parola
        return L.l("Mentre eri via \(r.nomeAVista(comeLaTesta: true, altrimenti: "il run")) è \(parola) \(Quando.frase(r.fine)).",
                   "While you were away \(r.nomeAVista(comeLaTesta: true, altrimenti: "the run")) \(parola) \(Quando.frase(r.fine)).")
    }




    struct Avviso {
        let salute: Salute
        let frase: String
        var corto: String? = nil
    }






    static func avvisi(_ stato: Stato, _ store: Store, nascoste: Set<String>) -> [Avviso] {
        var fuori: [Avviso] = []
        if let lav = stato.lavori, lav.letto, !lav.errori.isEmpty, !lav.frase.isEmpty,
           !lav.errori.map(\.chiave_avviso).allSatisfy(nascoste.contains) {


            let corto = lav.errori.count == 1 ? lav.errori.first?.avviso?.titolo : nil
            fuori.append(Avviso(salute: .errore, frase: lav.frase, corto: (corto ?? "").isEmpty ? nil : corto))
        }
        if let errore = store.errore { fuori.append(Avviso(salute: .attenzione, frase: errore)) }
        if (stato.contratto ?? 0) != contrattoAtteso { fuori.append(Avviso(salute: .attenzione, frase: fraseContratto)) }
        else if store.aggiornando {  }
        else if let f = store.versioneFissata { fuori.append(Avviso(salute: .neutra, frase: fraseVersioneFissata(f.versione))) }
        else if store.aggiornamentoDisponibile { fuori.append(Avviso(salute: .neutra, frase: fraseVersioneNuova)) }
        if let r = store.mentreEriVia.last.map({ rigaViva($0, stato: stato) }) {
            fuori.append(Avviso(salute: Segnale.runAllineato(r, stato: stato).salute, frase: fraseMentreEriVia(r, stato: stato)))
        }
        return fuori
    }





    static func rigaViva(_ r: Run, stato: Stato) -> Run {
        stato.runs.last(where: { $0.run_id == r.run_id }) ?? r
    }
}




struct FasciaNotizia: View {
    let notizia: String
    @Environment(Store.self) private var store

    var body: some View {
        Fascia(salute: .ok, testo: notizia, dettaglio: nil) {



            if let t = store.notiziaTask, t.frase == notizia {
                Button(store.inspiration?.testi["apri_in_attivita"].flatMap { $0.isEmpty ? nil : $0 } ?? L.l("Apri in Attività", "Open in Activities")) {
                    store.notizia = nil
                    Task { await store.apriTaskInAttivita(t.id) }
                }
            }
            Button(L.l("Chiudi", "Close")) { store.notizia = nil }
        }
        .task(id: notizia) {

            try? await Task.sleep(for: .seconds(10))
            if store.notizia == notizia { store.notizia = nil }
        }
    }
}

struct Fascia<Azioni: View>: View {
    let salute: Salute
    let testo: String
    let dettaglio: String?

    var pulsantiSotto = false
    @ViewBuilder let azioni: () -> Azioni
    @State private var mostraDettaglio = false

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.fratelli) {
            if pulsantiSotto {
                HStack(alignment: .firstTextBaseline, spacing: Spazio.fratelli) {
                    Image(systemName: salute.simbolo).foregroundStyle(salute.colore)
                    Text(testo).fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: 0)
                }
                HStack(spacing: Spazio.fratelli) {
                    Spacer(minLength: 0)
                    if dettaglio != nil {
                        Button(mostraDettaglio ? L.l("Nascondi il dettaglio", "Hide the detail") : L.l("Dettagli", "Details")) { mostraDettaglio.toggle() }
                    }
                    azioni()
                }
                .fixedSize(horizontal: false, vertical: true)
            } else {
                HStack(alignment: .firstTextBaseline, spacing: Spazio.fratelli) {
                    Image(systemName: salute.simbolo).foregroundStyle(salute.colore)
                    Text(testo).fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: Spazio.fratelli)
                    if dettaglio != nil {
                        Button(mostraDettaglio ? L.l("Nascondi il dettaglio", "Hide the detail") : L.l("Dettagli", "Details")) { mostraDettaglio.toggle() }
                    }
                    azioni()
                }
            }
            if mostraDettaglio, let dettaglio {
                Text(dettaglio)
                    .font(Testo.log)
                    .textSelection(.enabled)
                    .foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
        .scheda(interno: 12, tinta: salute.colore)
    }
}



struct Caricamento: View {
    var body: some View {
        VStack(spacing: Spazio.interno) {
            ProgressView()
            Text(L.l("Leggo lo stato di fonti e step…", "Reading the state of sources and steps…")).foregroundStyle(.secondary)
        }
    }
}

struct CartellaMancante: View {
    @Environment(Store.self) private var store

    var body: some View {
        VStack(spacing: Spazio.interno) {
            TesseraIcona(simbolo: "folder.fill", colore: .blue, lato: 64)

            let app = NomeApp.sigla(store.stato?.parole_app)
            let solito = "~/" + (NomeApp.cartelleDelRepo.first ?? "")

            let progetto = (NomeApp.cartelleDelRepo.first ?? "").split(separator: "/").last
                .map { String($0.split(separator: "-").first ?? $0) } ?? app
            Text(L.l("Non trovo \(progetto)", "Can't find \(progetto)")).font(.title2.weight(.bold))
            Text(L.l("\(app) legge lo stato dalla cartella del progetto, di solito \(solito). In \(store.radice) oggi non c'è.", "\(app) reads the state from the project folder, usually \(solito). In \(store.radice) it isn't there today."))
                .multilineTextAlignment(.center)
                .foregroundStyle(.secondary)
                .frame(maxWidth: 420)
            Button(L.l("Scegli la cartella…", "Choose the folder…")) { store.scegliCartella() }
                .buttonStyle(.borderedProminent)
            Text(L.l("Le fonti e la pipeline compaiono appena la cartella è quella giusta. Non si sposta e non si cancella niente.", "The sources and the pipeline appear as soon as the folder is the right one. Nothing is moved or deleted."))
                .font(Testo.secondario)
                .foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
                .frame(maxWidth: 420)
        }
    }
}


struct IconaFonte: View {
    let fonte: Fonte
    var lato: CGFloat = 28

    var body: some View {
        TesseraIcona(simbolo: Self.simbolo(fonte), colore: Self.colore(fonte), lato: lato)
    }
}
