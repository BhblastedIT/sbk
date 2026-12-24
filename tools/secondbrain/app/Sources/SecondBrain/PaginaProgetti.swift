import AppKit
import SwiftUI


















struct PaginaProgetti: View {


    var stato: Stato? = nil
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        VStack(spacing: 0) {
            if store.haFasce, let s = store.stato {
                Fasce(stato: s)
                    .padding(.horizontal, Spazio.margine)
                    .padding(.vertical, Spazio.interno)
                Divider()
            }

            if dati.intero == nil {
                testa
                    .padding(.horizontal, MisurePagine.testaLati)
                    .padding(.top, MisurePagine.testaSopra)
                    .padding(.bottom, Spazio.interno)
                Divider()


                    .shadow(color: .black.opacity(dati.listaScorsa ? 0.35 : 0), radius: 3, y: 2)
                    .zIndex(1)
            }
            contenuto
            if let e = dati.esito {
                Divider()
                RigaEsitoProgetti(esito: e)
            }
        }
        .task { await dati.entra(store) }
        .sheet(item: Binding(get: { store.modoIstantanea ? nil : dati.foglio }, set: { dati.foglio = $0 })) { f in
            FoglioProgettiVista(foglio: f).environment(store)
        }


        .overlay {
            if store.modoIstantanea, let f = dati.foglio {
                ZStack {
                    Color.black.opacity(0.25)
                    FoglioProgettiVista(foglio: f)
                        .background(RoundedRectangle(cornerRadius: 10).fill(Superficie.scheda))
                        .shadow(radius: 12)
                }
            }
        }
    }


    private var fraseVista: String {
        switch dati.vista {
        case .avanzamento: dati.t("sottotitolo", L.l("A che punto è ogni progetto e chi aspetta chi.", "Where each project stands and who is waiting for whom."))
        case .decidere: dati.t("decidere_intro", L.l("Chiudi, lasci aperti o riprendi i progetti finiti o fermi. Prima della tua scelta non si chiude niente.",
                                                     "Close, keep open or pick up the finished or stalled projects. Nothing closes before your choice."))
        case .collegare: dati.t("collegare_intro", L.l("Cose nate di recente senza un progetto. Un clic le lega.",
                                                       "Things created recently without a project. One click links them."))
        }
    }







    private var testa: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .center, spacing: 10) {
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Text(dati.t("titolo", L.l("Progetti", "Projects"))).font(.system(size: 22, weight: .semibold))
                        .accessibilityAddTraits(.isHeader)
                        .help(dati.vista == .avanzamento ? fraseVista : "")
                        .fixedSize()
                    if let c = dati.elenco?.conta_tutti, !c.isEmpty {
                        Text(Self.numero(c) ?? c).font(Testo.corpo).foregroundStyle(.secondary).monospacedDigit()
                            .lineLimit(1)
                            .help(c)
                    }
                }
                .layoutPriority(1)
                Spacer(minLength: 8)
                OraLetturaProgetti(lettoAlle: dati.lettoAlle ?? dati.elenco?.letto_alle, inLettura: dati.inLettura)
                    .fixedSize()
                Button {
                    Task { await dati.rileggiTutto(store) }
                } label: {
                    Image(systemName: "arrow.clockwise").frame(width: 16, height: 14)
                }
                .disabled(dati.inLettura || store.modoIstantanea)
                .help([dati.t("rileggi", L.l("Rileggi", "Read again")), dati.t("rileggi_aiuto", "")]
                    .filter { !$0.isEmpty }.joined(separator: " · "))
                .accessibilityLabel(dati.t("rileggi", L.l("Rileggi", "Read again")))
                ViewThatFits(in: .horizontal) {
                    bottoneNuovo(parola: true)
                    bottoneNuovo(parola: false)
                }
            }
            if dati.elenco != nil {
                HStack(spacing: 12) {
                    SceltaVista()
                    CercaProgetti()
                    Spacer(minLength: 0)
                }
            }
            if dati.vista != .avanzamento {
                Text(fraseVista).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1).truncationMode(.tail)
                    .help(fraseVista)
            }
        }
    }


    static func numero(_ frase: String) -> String? {
        let cifre = frase.prefix { $0.isNumber || $0 == "." || $0 == "," }
        return cifre.isEmpty ? nil : String(cifre)
    }

    private func bottoneNuovo(parola: Bool) -> some View {
        Button {
            dati.foglio = .nuovo(nil)
        } label: {
            if parola {
                Label(dati.t("nuovo_progetto", L.l("Nuovo progetto", "New project")), systemImage: "plus").fixedSize()
            } else {
                Image(systemName: "plus").frame(width: 16, height: 14)
            }
        }
        .buttonStyle(.borderedProminent)
        .disabled(dati.elenco == nil || !dati.scrivibile)
        .help(dati.t("nuovo_progetto_aiuto", L.l("Fa nascere un progetto nel registro, col nome che scrivi tu.",
                                                 "Creates a project in the register, with the name you write.")))
        .accessibilityLabel(dati.t("nuovo_progetto", L.l("Nuovo progetto", "New project")))
    }
    @ViewBuilder private var contenuto: some View {
        if let id = dati.intero {


            VStack(spacing: 0) {
                avvisi
                SchedaInteraProgetto(id: id)
            }
        } else if let e = dati.elenco {
            VStack(spacing: 0) {
                avvisi
                switch dati.vista {
                case .avanzamento:


                    ConPannelloProgetto(aperto: dati.riga(dati.scelto) != nil) { _ in
                        ElencoAree(elenco: e)
                    }
                case .decidere:
                    VistaDecidere(elenco: e)
                case .collegare:
                    VistaCollegare(elenco: e)
                }
            }
        } else if let errore = dati.errore {
            Text(errore).foregroundStyle(.secondary).frame(maxWidth: .infinity, maxHeight: .infinity)
        } else {
            ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    @ViewBuilder private var avvisi: some View {
        if dati.nonRiletto {
            RigaAvvisoProgetti(testo: dati.t("non_riletto", "", ["quando": dati.quandoLettura]))
        }
        if let g = dati.elenco?.guasti {
            RigaAvvisoProgetti(testo: g)
        }
    }
}


struct SceltaVista: View {
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let e = dati.elenco
        let decidere = e?.chiusure_proposte?.count ?? 0



        let collegare = VistaCollegare.contaLinguetta(e)

        Picker("", selection: Binding(get: { dati.vista }, set: { dati.collegareVai = nil; dati.vista = $0 })) {
            Text(dati.t("vista_avanzamento", L.l("Avanzamento", "Progress"))).tag(VistaProgetti.avanzamento)
            Text(dati.t("vista_decidere", L.l("Da decidere {n}", "To decide {n}"), ["n": "\(decidere)"])).tag(VistaProgetti.decidere)
            Text(dati.t("vista_collegare", L.l("Da collegare {n}", "To link {n}"), ["n": "\(collegare)"])).tag(VistaProgetti.collegare)
        }
        .pickerStyle(.segmented)
        .labelsHidden()
        .fixedSize()
    }
}



struct CercaProgetti: View {
    @Environment(Store.self) private var store

    @FocusState private var fuoco: Bool
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {



        TextField(dati.t("cerca_fra_tutti", L.l("Cerca per nome, codice, azienda, persona o parola",
                                                "Search by name, code, company, person or word")),
                  text: Binding(get: { dati.ricerca }, set: {
                      dati.ricerca = $0
                      if !$0.isEmpty && dati.vista != .avanzamento { dati.vista = .avanzamento }
                  }))
            .textFieldStyle(.roundedBorder)

            .frame(minWidth: 160, idealWidth: 240, maxWidth: 280)
            .focused($fuoco)
            .onReceive(NotificationCenter.default.publisher(for: .sbCerca)) { _ in
                if store.sezione == .progetti { DispatchQueue.main.async { fuoco = true } }
            }
            .help(dati.t("cerca_aiuto", L.l("Cerca anche nei nomi di prima, nelle pagine, nelle cartelle, nelle task e nelle aziende legate. Regge accenti, spazi, numeri ed errori di battitura.",
                                             "Also looks in earlier names, pages, folders, tasks and linked companies. Handles accents, spaces, numbers and typos.")))
    }
}



struct OraLetturaProgetti: View {
    let lettoAlle: String?
    let inLettura: Bool
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {


        HStack(spacing: 8) {
            if inLettura {
                HStack(spacing: 6) {
                    ProgressView().controlSize(.small)
                    Text(dati.t("in_lettura", L.l("sto rileggendo dal motore", "reading again from the engine")))
                }
                .font(Testo.secondario).foregroundStyle(.secondary)
            }
            if let s = dati.scrittoAlle {
                ChipFresco(testo: dati.t("scritto_alle", L.l("scritto alle {ora}, rileggo", "written at {ora}, reading again"),
                                         ["ora": s.formatted(.dateTime.hour(.twoDigits(amPM: .omitted)).minute(.twoDigits))]),
                           fresco: true)
            }
            if let f = dati.frase(lettoAlle: lettoAlle) {
                ChipFresco(testo: f, fresco: dati.fresca(lettoAlle))
            }
        }
    }
}


struct RigaEsitoProgetti: View {
    let esito: EsitoProgetti
    @Environment(Store.self) private var store

    @State private var controllo: Any?
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        HStack(spacing: 8) {
            Image(systemName: esito.errore ? "exclamationmark.triangle.fill" : "checkmark.circle.fill")
                .foregroundStyle(esito.errore ? Salute.attenzione.colore : ColoreProgetto.fatto)
            Text(esito.testo).font(Testo.secondario).lineLimit(2).textSelection(.enabled)
            Spacer()
            if dati.inScrittura { ProgressView().controlSize(.small) }
            if !esito.annulla.isEmpty {
                Button(dati.t("annulla", L.l("Annulla", "Undo"))) {
                    Task { await dati.annullaUltimo(store) }
                }
                .help(dati.t("annulla_aiuto", L.l("Annulla l'ultimo gesto (⌘Z quando non stai scrivendo in un campo)",
                                                  "Undo the last gesture (⌘Z when you are not typing in a field)")))
                .disabled(dati.inScrittura)
            }
            Button {
                dati.esito = nil
            } label: {
                Image(systemName: "xmark").font(.system(size: 10, weight: .bold))
            }
            .buttonStyle(.plain).foregroundStyle(.secondary)
            .help(dati.t("chiudi_riga", L.l("Togli questa riga", "Remove this line")))
        }
        .padding(.horizontal, MisurePagine.testaLati).padding(.vertical, 8)
        .background(esito.errore ? Salute.attenzione.colore.opacity(0.08) : Superficie.riquadro)


        .onAppear {
            guard controllo == nil, !store.modoIstantanea else { return }
            let s = store
            controllo = NSEvent.addLocalMonitorForEvents(matching: .keyDown) { e in
                let cmdZ = e.modifierFlags.intersection(.deviceIndependentFlagsMask) == .command
                    && e.charactersIgnoringModifiers?.lowercased() == "z"
                guard cmdZ else { return e }

                let preso = MainActor.assumeIsolated { () -> Bool in
                    guard !(NSApp.keyWindow?.firstResponder is NSText) else { return false }
                    let d = ProgettiDati.condiviso
                    guard let es = d.esito, !es.annulla.isEmpty, !d.inScrittura else { return false }
                    Task { await d.annullaUltimo(s) }
                    return true
                }
                return preso ? nil : e
            }
        }
        .onDisappear {
            if let c = controllo { NSEvent.removeMonitor(c) }
            controllo = nil
        }

        .task(id: esito.chiave) {
            guard !store.modoIstantanea else { return }
            try? await Task.sleep(for: ProgettiDati.esitoAVista)
            guard !Task.isCancelled, dati.esito?.chiave == esito.chiave, !dati.inScrittura else { return }
            dati.esito = nil
        }
    }
}







enum ColoreProgetto {
    static func pallino(_ chiave: String) -> Color {
        switch chiave {
        case "attesa": Color(red: 0.831, green: 0.314, blue: 0.043)

        case "tocca": tocca
        case "corso": Color(red: 0.114, green: 0.373, blue: 0.839)
        case "altri": Color(red: 0.165, green: 0.549, blue: 0.549)
        case "chiuso": Color(red: 0.102, green: 0.498, blue: 0.333)

        case "fermo": Color(red: 0.47, green: 0.50, blue: 0.55)
        case "pausa": Color(red: 0.639, green: 0.667, blue: 0.714)
        case "nessuno": Color(red: 0.788, green: 0.808, blue: 0.843)

        case "non_partito": Color(red: 0.894, green: 0.906, blue: 0.925)
        default: Color(red: 0.894, green: 0.906, blue: 0.925)
        }
    }


    static let tocca = Color(red: 0.965, green: 0.69, blue: 0.50)


    static func parola(_ chiave: String) -> Color {
        switch chiave {
        case "attesa": Color.dinamico(chiaro: NSColor(red: 0.651, green: 0.247, blue: 0.031, alpha: 1),
                                      scuro: NSColor(red: 1.0, green: 0.6, blue: 0.35, alpha: 1))
        case "corso": Color.dinamico(chiaro: NSColor(red: 0.102, green: 0.333, blue: 0.761, alpha: 1),
                                     scuro: NSColor(red: 0.5, green: 0.7, blue: 1.0, alpha: 1))
        case "altri": Color.dinamico(chiaro: NSColor(red: 0.122, green: 0.435, blue: 0.435, alpha: 1),
                                     scuro: NSColor(red: 0.45, green: 0.8, blue: 0.8, alpha: 1))
        case "chiuso": Color.dinamico(chiaro: NSColor(red: 0.078, green: 0.373, blue: 0.251, alpha: 1),
                                      scuro: NSColor(red: 0.45, green: 0.85, blue: 0.6, alpha: 1))
        default: Color.secondary
        }
    }


    static func attesa(_ tipo: String?) -> Color {
        switch tipo {
        case "te", "dentro", "attesa": parola("attesa")
        case "altri": parola("altri")
        default: Color.secondary
        }
    }



    static func chiusura(_ tipo: String?) -> Color {
        switch tipo {
        case "unito", "superato": corso
        case "fatto": fatto
        case "finito-prima": Color(red: 0.06, green: 0.36, blue: 0.24)
        case "annullato", "lasciato": Color(red: 0.42, green: 0.45, blue: 0.5)
        default: pallino("fermo")
        }
    }

    static let fatto = Color(red: 0.102, green: 0.498, blue: 0.333)

    static let dichiarata = Color(red: 0.639, green: 0.831, blue: 0.733)
    static let corso = Color(red: 0.114, green: 0.373, blue: 0.839)
    static let ics = Color(red: 0.76, green: 0.16, blue: 0.12)
    static let viola = Color(red: 0.49, green: 0.31, blue: 0.75)
}

struct PallinoProgetto: View {
    let chiave: String
    var lato: CGFloat = 9

    var body: some View {
        Circle()
            .fill(ColoreProgetto.pallino(chiave))
            .overlay(Circle().strokeBorder(Superficie.bordo, lineWidth: chiave == "non_so" || chiave == "non_partito" ? 1 : 0))
            .frame(width: lato, height: lato)
            .accessibilityHidden(true)
    }
}




struct BarraTappe: View {
    let segmenti: [SegmentoTappa]
    var altezza: CGFloat = 8


    var aiutoUnico = false

    var body: some View {
        GeometryReader { g in
            let tot = max(segmenti.reduce(0) { $0 + max($1.peso, 0.1) }, 0.1)
            let spazi = CGFloat(max(segmenti.count - 1, 0)) * 2
            HStack(spacing: 2) {
                ForEach(Array(segmenti.enumerated()), id: \.offset) { _, s in
                    let w = max((g.size.width - spazi) * CGFloat(max(s.peso, 0.1) / tot), 2)
                    ZStack(alignment: .leading) {
                        if s.tipo == "da_misurare" {

                            RoundedRectangle(cornerRadius: 2)
                                .strokeBorder(Color.secondary.opacity(0.35), style: StrokeStyle(lineWidth: 1, dash: [3, 2]))
                        } else {
                            RoundedRectangle(cornerRadius: 2).fill(Superficie.traccia)
                            RoundedRectangle(cornerRadius: 2).fill(colore(s)).frame(width: w * CGFloat(min(max(s.quota, 0), 1)))
                        }
                        if s.esterna == true {
                            RoundedRectangle(cornerRadius: 2).strokeBorder(Color.secondary.opacity(0.6), lineWidth: 1)
                        }
                    }
                    .frame(width: w)
                    .help(aiutoUnico ? "" : (s.titolo ?? ""))
                }
            }
        }
        .frame(height: altezza)
        .help(aiutoUnico ? segmenti.compactMap(\.titolo).joined(separator: " · ") : "")
        .accessibilityHidden(true)
    }

    private func colore(_ s: SegmentoTappa) -> Color {
        switch s.tipo {
        case "dichiarata", "analisi": ColoreProgetto.dichiarata
        default: ColoreProgetto.fatto
        }
    }
}



struct ChipFresco: View {
    let testo: String
    var fresco = true

    var body: some View {
        Text(testo)
            .font(Testo.secondario)
            .foregroundStyle(fresco ? ColoreProgetto.parola("chiuso") : Color.secondary)
            .padding(.horizontal, 8).padding(.vertical, 2)
            .background(Capsule().fill(fresco ? ColoreProgetto.fatto.opacity(0.12) : Superficie.riquadro))
    }
}

struct ChipProgetto: View {
    let testo: String
    var colore: Color = .secondary

    var body: some View {
        Text(testo)
            .font(Testo.secondario)
            .foregroundStyle(colore)
            .lineLimit(1)
            .padding(.horizontal, 6).padding(.vertical, 1)
            .background(Capsule().fill(Superficie.riquadro))
    }
}

struct RigaAvvisoProgetti: View {
    let testo: String

    var body: some View {
        HStack(spacing: 6) {
            Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(Salute.attenzione.colore)
            Text(testo).font(Testo.secondario)
            Spacer()
        }
        .padding(.horizontal, MisurePagine.testaLati).padding(.vertical, 6)
        .background(Salute.attenzione.colore.opacity(0.08))
    }
}



struct PalliniFase: View {
    let fase: TestataProgetto.Fase

    var body: some View {
        HStack(spacing: 3) {
            ForEach(0..<fase.passi.count, id: \.self) { i in
                Circle()
                    .fill(i == fase.indice ? ColoreProgetto.corso
                          : (i < fase.indice ? Color.secondary.opacity(0.55) : Superficie.riquadroPremuto))
                    .frame(width: 9, height: 9)
            }
        }
        .opacity(fase.da_rileggere == true ? 0.6 : 1)
        .help(fase.parola)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(fase.parola)
    }
}



struct ElencoAree: View {
    let elenco: ElencoProgetti
    private var dati: ProgettiDati { ProgettiDati.condiviso }


    @State private var larghezza: CGFloat = 1100

    @State private var tasti: Any?
    @Environment(Store.self) private var store

    var body: some View {
        let _ = MisuraProgetti.corpo("elenco")
        let aree = dati.areeFiltrate
        let cercando = !dati.ricerca.trimmingCharacters(in: .whitespaces).isEmpty
        ScrollView {
            LazyVStack(alignment: .leading, spacing: Spazio.sezioni) {


                DashboardProgetti(elenco: elenco, compatta: dati.riga(dati.scelto) != nil)
                FiltriElencoProgetti(elenco: elenco)
                let scritto = dati.ricerca.trimmingCharacters(in: .whitespaces)
                if aree.isEmpty && !scritto.isEmpty && dati.altriCercati.isEmpty {




                    HStack(spacing: 10) {
                        Text(dati.t("ricerca_vuota", L.l("Nessun progetto trovato con «{testo}». Ho guardato nomi di oggi e di prima, codici, pagine, cartelle, task e aziende legate.",
                                                         "No project found for “{testo}”. Looked at current and earlier names, codes, pages, folders, tasks and linked companies."),
                                    ["testo": scritto]))
                            .foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                        if dati.scrivibile {
                            Button(dati.t("crea_nome", L.l("Crea «{testo}»", "Create “{testo}”"), ["testo": scritto])) {
                                dati.foglio = .nuovoNome(scritto)
                            }
                            .buttonStyle(.borderedProminent)
                            .controlSize(.small)
                        }
                    }
                } else if aree.isEmpty && scritto.isEmpty {


                    Text(elenco.aree?.isEmpty != false
                         ? dati.t("vuoto", L.l("Nessun progetto nel registro.", "No projects in the register."))
                         : dati.t("vuoto_filtri", L.l("Nessun progetto passa questi filtri.", "No project passes these filters.")))
                        .foregroundStyle(.secondary)
                }
                ForEach(aree) { area in
                    GruppoRigheProgetti(titolo: area.nome, conta: area.conta, righe: area.progetti,
                                        mostraArea: area.nome.isEmpty, cercando: cercando)
                }

                let altri = dati.altriCercati
                if !altri.isEmpty {
                    AltriCercati(voci: altri)
                }

                if dati.mostraChiusi, let c = dati.chiusiOrdinati, !c.progetti.isEmpty {
                    GruppoRigheProgetti(titolo: c.nome, conta: c.conta, righe: c.progetti)
                }

                if let r = dati.riservatiOrdinati, !r.progetti.isEmpty {
                    GruppoRiservati(area: r)
                }


                if let d = elenco.domande_senza_progetto, !d.voci.isEmpty {
                    Button {
                        dati.vista = .collegare
                    } label: {
                        Text(d.voci.count == 1
                             ? dati.t("domande_in_collegare_una", L.l("Una domanda aspetta te senza un progetto · in Da collegare ›",
                                                                      "One question waits for you without a project · in To link ›"))
                             : dati.t("domande_in_collegare", L.l("{n} domande aspettano te senza un progetto · in Da collegare ›",
                                                                  "{n} questions wait for you without a project · in To link ›"),
                                      ["n": "\(d.voci.count)"]))
                            .font(Testo.secondario)
                    }
                    .buttonStyle(.link)
                }
            }
            .padding(.horizontal, Spazio.margine)
            .padding(.vertical, Spazio.griglia)
            .environment(\.formaRiga, FormaRiga.di(larghezza - 2 * Spazio.margine))
        }

        .onGeometryChange(for: CGFloat.self, of: { $0.size.width }) { larghezza = $0 }

        .onScrollGeometryChange(for: Bool.self, of: { $0.contentOffset.y > 4 }) { _, scorsa in
            if dati.listaScorsa != scorsa { dati.listaScorsa = scorsa }
        }
        .onDisappear { if dati.listaScorsa { dati.listaScorsa = false } }

        .modifier(MenuPrioritaSopra())

        .onAppear {
            MisuraProgetti.primoDisegno()
            accendiTasti()
        }
        .onDisappear {
            if let c = tasti { NSEvent.removeMonitor(c) }
            tasti = nil
        }
    }



    private func accendiTasti() {
        guard tasti == nil, !store.modoIstantanea else { return }
        let s = store
        tasti = NSEvent.addLocalMonitorForEvents(matching: .keyDown) { e in
            let preso = MainActor.assumeIsolated { () -> Bool in
                let d = ProgettiDati.condiviso
                guard s.sezione == .progetti, d.vista == .avanzamento, d.intero == nil, d.foglio == nil,
                      !(NSApp.keyWindow?.firstResponder is NSText),
                      e.modifierFlags.intersection(.deviceIndependentFlagsMask).subtracting([.numericPad, .function]).isEmpty
                else { return false }
                if e.keyCode == 53, d.menuPriorita != nil {
                    d.menuPriorita = nil
                    return true
                }

                if e.keyCode == 53, d.scelto != nil {
                    d.scelto = nil
                    return true
                }

                let delMenu = d.menuPriorita.map { $0.contains(":") ? String($0.split(separator: ":", maxSplits: 1)[1]) : $0 }
                guard let c = e.charactersIgnoringModifiers, let n = Int(c), (0...3).contains(n), d.scrivibile,
                      let id = delMenu ?? d.scelto, let r = d.riga(id), !(r.stato_s ?? "").hasPrefix("chiuso")
                else { return false }
                MenuPrioritaProgetto.scegli(id, n, s)
                return true
            }
            return preso ? nil : e
        }
    }
}


struct AltriCercati: View {
    let voci: [ProgettoRif]
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(dati.t("cercati_altri", L.l("Fuori dall'elenco o chiusi · {n}", "Not in the list or closed · {n}"), ["n": "\(voci.count)"]))
                .font(Testo.titoloGruppo)
            VStack(spacing: 0) {
                ForEach(Array(voci.enumerated()), id: \.element.id) { i, v in
                    if i > 0 { Divider() }
                    HStack(spacing: 10) {
                        Button {
                            dati.apriIntera(v.id, store)
                        } label: {
                            HStack {
                                Text(v.nome).font(Testo.corpo).foregroundStyle(.primary)
                                Spacer()
                                Text(dati.t("apri_scheda_corto", L.l("Apri la scheda ›", "Open the card ›"))).font(Testo.secondario)
                                    .foregroundStyle(.secondary)
                            }
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)

                        if dati.fuoriElenco(v.id), dati.scrivibile { MettiInElenco(id: v.id, nome: v.nome) }
                    }
                    .padding(.horizontal, 12).padding(.vertical, 8)
                }
            }
            .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
            .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))
        }
    }
}




enum FormaRiga: Equatable {
    case larga, media, stretta

    static func di(_ larghezza: CGFloat) -> FormaRiga {
        larghezza > 900 ? .larga : (larghezza >= 640 ? .media : .stretta)
    }

    var barra: CGFloat { self == .larga ? 140 : 96 }
}

private struct ChiaveFormaRiga: EnvironmentKey { static let defaultValue = FormaRiga.larga }

extension EnvironmentValues {

    var formaRiga: FormaRiga {
        get { self[ChiaveFormaRiga.self] }
        set { self[ChiaveFormaRiga.self] = newValue }
    }
}



struct MenuPrioritaSopra: ViewModifier {
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    func body(content: Content) -> some View {
        content.overlayPreferenceValue(AncoraMenuPriorita.self) { ancore in
            GeometryReader { g in
                if let id = dati.menuPriorita, let a = ancore[id], let r = dati.riga(id) {
                    let box = g[a]
                    let sotto = box.maxY + 230 < g.size.height
                    ZStack(alignment: .topLeading) {
                        Color.black.opacity(0.001).contentShape(Rectangle())
                            .onTapGesture { dati.menuPriorita = nil }
                        MenuPrioritaProgetto(riga: r)
                            .fixedSize(horizontal: false, vertical: true)
                            .alignmentGuide(.top) { d in sotto ? -(box.maxY + 4) : -(box.minY - 4 - d.height) }
                            .alignmentGuide(.leading) { _ in -max(4, min(box.minX - 6, g.size.width - 264)) }
                    }
                    .frame(width: g.size.width, height: g.size.height, alignment: .topLeading)
                }
            }
        }
    }
}



struct AncoraMenuPriorita: PreferenceKey {
    static let defaultValue: [String: Anchor<CGRect>] = [:]
    static func reduce(value: inout [String: Anchor<CGRect>], nextValue: () -> [String: Anchor<CGRect>]) {
        value.merge(nextValue()) { a, _ in a }
    }
}





struct GruppoRigheProgetti: View {
    let titolo: String
    let conta: String?
    let righe: [RigaProgetto]

    var mostraArea = false

    var cercando = false
    @Environment(\.formaRiga) private var forma
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    struct Voce: Identifiable {
        let riga: RigaProgetto
        let livello: Int
        var id: String { riga.id }
    }


    static func voci(_ righe: [RigaProgetto], _ aperti: Set<String>) -> [Voce] {
        var out: [Voce] = []
        func metti(_ rr: [RigaProgetto], _ livello: Int) {
            for r in rr {
                out.append(Voce(riga: r, livello: livello))
                if aperti.contains(r.id), let f = r.figli, !f.isEmpty { metti(f, livello + 1) }
            }
        }
        metti(righe, 0)
        return out
    }

    var body: some View {
        let scelto = dati.scelto
        let aperti = dati.programmiAperti
        let menu = dati.menuPriorita
        let voci = Self.voci(righe, aperti)

        let perche = cercando ? PercheRicercaProgetti.perId(dati.ricerca) : [:]
        VStack(alignment: .leading, spacing: 8) {
            if !titolo.isEmpty {
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Text(titolo).font(Testo.titoloGruppo)
                    if let c = conta { Text(c).font(Testo.secondario).foregroundStyle(.secondary) }
                }
            }

            LazyVStack(spacing: 0) {
                ForEach(Array(voci.enumerated()), id: \.element.id) { i, v in
                    if i > 0 { Divider().padding(.leading, RigaProgettoVista.inizioTesto(v.livello)) }
                    RigaProgettoVista(riga: v.riga, scelta: v.riga.id == scelto, forma: forma,
                                      aperto: aperti.contains(v.riga.id), livello: v.livello,
                                      menuAperto: menu == v.riga.id,
                                      area: mostraArea && v.livello == 0 ? v.riga.area : nil,
                                      padre: cercando && v.livello == 0 ? v.riga.padre?.nome : nil,
                                      perche: perche[v.riga.id])
                        .equatable()
                }
            }
            .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
            .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))
        }
    }
}


struct GruppoRiservati: View {
    let area: AreaProgetti
    @State private var aperto = false

    var body: some View {
        DisclosureGroup(isExpanded: $aperto) {
            GruppoRigheProgetti(titolo: "", conta: nil, righe: area.progetti).padding(.top, 4)
        } label: {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Image(systemName: "lock").font(.system(size: 11)).foregroundStyle(.secondary)
                Text(area.nome).font(Testo.titoloGruppo)
                if let c = area.conta { Text(c).font(Testo.secondario).foregroundStyle(.secondary) }
            }
        }
    }
}








struct DomandeSenzaProgettoVista: View {
    let domande: DomandeSenzaProgetto

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text(domande.titolo).font(Testo.titoloGruppo)
                if let c = domande.conta { Text(c).font(Testo.secondario).foregroundStyle(.secondary) }
            }
            .help(domande.aiuto ?? "")
            if !domande.voci.isEmpty {
                VStack(spacing: 0) {
                    ForEach(Array(domande.voci.enumerated()), id: \.offset) { i, v in
                        if i > 0 { Divider().padding(.leading, 31) }
                        DomandaSenzaProgettoRiga(voce: v)
                    }
                }
                .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
                .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))
            }
            if let r = domande.riservate {
                HStack(alignment: .firstTextBaseline, spacing: 10) {
                    Image(systemName: "lock").font(.system(size: 11)).foregroundStyle(.secondary).frame(width: 11)
                    Text(r).font(Testo.secondario).foregroundStyle(.secondary)
                }
                .padding(.horizontal, 10)
            }
        }
    }
}
















struct RigaProgettoVista: View, Equatable {
    let riga: RigaProgetto
    let scelta: Bool
    let forma: FormaRiga
    var aperto = false
    var livello = 0
    var menuAperto = false

    var area: String?

    var padre: String?


    var perche: String?

    var altezza: CGFloat = RigaProgettoVista.altezza

    var apreUnClic = false
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    static let altezza: CGFloat = 44
    static let rientro: CGFloat = 24

    static let colonnaPillola: CGFloat = 28

    static let rigaPerche: CGFloat = 15


    static func inizioTesto(_ livello: Int) -> CGFloat { 12 + CGFloat(livello) * rientro + 12 + 10 }

    nonisolated static func == (a: Self, b: Self) -> Bool {
        a.riga == b.riga && a.scelta == b.scelta && a.forma == b.forma && a.aperto == b.aperto && a.livello == b.livello
            && a.menuAperto == b.menuAperto && a.area == b.area && a.padre == b.padre && a.altezza == b.altezza
            && a.apreUnClic == b.apreUnClic && a.perche == b.perche
    }

    var body: some View {
        let _ = MisuraProgetti.corpo("riga")
        HStack(alignment: .center, spacing: 10) {
            freccina
            VStack(alignment: .leading, spacing: 2) {
                nome
                if let p = perche, !p.isEmpty {
                    Text(p).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1).truncationMode(.tail)
                        .help(p)
                }



                statoRiga.font(.system(size: 12)).lineLimit(1).truncationMode(.tail)
                    .help(aiutoStato)
            }
            .frame(maxWidth: .infinity, alignment: .leading)

            pillola
            if forma != .stretta {
                task
                BarraTappe(segmenti: riga.segmenti ?? [], aiutoUnico: true)
                    .frame(width: forma.barra)
            }
            numero
        }
        .padding(.leading, 12 + CGFloat(livello) * Self.rientro).padding(.trailing, 12)
        .frame(height: altezza + ((perche ?? "").isEmpty ? 0 : Self.rigaPerche))
        .background(alignment: .leading) { lineeDeiFigli }
        .background(scelta ? Superficie.selezione : (livello > 0 ? Superficie.riquadro.opacity(0.45) : Color.clear))
        .contentShape(Rectangle())

        .simultaneousGesture(TapGesture().onEnded {
            MisuraProgetti.clic("riga")
            if apreUnClic { dati.apriIntera(riga.id, store) } else { dati.scelto = riga.id }
        })
        .onTapGesture(count: 2) { dati.apriIntera(riga.id, store) }

        .contextMenu { menuDestro }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isButton)
    }



    @ViewBuilder private var menuDestro: some View {
        let p = riga.testata.priorita
        if dati.scrivibile, !(riga.stato_s ?? "").hasPrefix("chiuso") {
            Menu(dati.t("priorita_menu_titolo", L.l("Priorità", "Priority"))) {
                if let p, p.proposta == true {
                    Button(dati.t("priorita_conferma", L.l("Conferma {p}", "Confirm {p}"), ["p": p.nome])) {
                        MenuPrioritaProgetto.scegli(riga.id, p.livello, store)
                    }
                    Divider()
                }
                ForEach(0..<4, id: \.self) { n in
                    Button("P\(n) · " + dati.t("priorita_parola_\(n)", ["emergenza", "alta", "media", "bassa"][n])) {
                        MenuPrioritaProgetto.scegli(riga.id, n, store)
                    }
                }
                if p?.tua == true {
                    Divider()
                    Button(dati.t("priorita_menu_togli", L.l("Nessuna priorità", "No priority"))) {
                        MenuPrioritaProgetto.scegli(riga.id, nil, store)
                    }
                }
            }
        }
        Button(dati.t("apri_scheda", L.l("Apri la scheda intera", "Open the full card"))) { dati.apriIntera(riga.id, store) }

        if GestiProgetto.lavoraSu(stato: riga.stato_s ?? riga.stato, dati) {
            Button(GestiProgetto.parolaLavoraSu(dati)) { dati.foglio = .sessione(riga.id) }
        }
    }


    private var aiutoStato: String {
        let cosa = riga.adesso?.testo ?? riga.testata.adesso?.testo ?? riga.dettaglio ?? ""
        let mosso = ParoleSchedaProgetto.aiuto(riga.movimento ?? riga.testata.movimento, dati) ?? ""
        return [cosa, mosso].filter { !$0.isEmpty }.joined(separator: "\n")
    }


    @ViewBuilder private var freccina: some View {
        if let f = riga.figli, !f.isEmpty {
            Button {
                MisuraProgetti.clic("programma")
                if aperto { dati.programmiAperti.remove(riga.id) } else { dati.programmiAperti.insert(riga.id) }
            } label: {
                Image(systemName: aperto ? "chevron.down" : "chevron.right").font(.system(size: 11, weight: .semibold))
                    .frame(width: 12, height: 20).contentShape(Rectangle())
            }
            .buttonStyle(.plain).foregroundStyle(.secondary)
            .help(dati.t("apri_figli", L.l("Mostra i progetti dentro", "Show the projects inside")))
        } else {
            Color.clear.frame(width: 12, height: 1)
        }
    }


    @ViewBuilder private var pillola: some View {
        if (riga.stato_s ?? "").hasPrefix("chiuso") {
            Color.clear.frame(width: 28, height: 16)
        } else {
            Button {
                MisuraProgetti.clic("priorita")
                dati.menuPriorita = menuAperto ? nil : riga.id
            } label: {
                PillolaPrioritaProgetto(priorita: riga.testata.priorita, evidente: scelta || menuAperto)
            }
            .buttonStyle(.plain)
            .disabled(!dati.scrivibile)
            .help(Self.aiutoPillola(riga.testata.priorita, dati))
            .anchorPreference(key: AncoraMenuPriorita.self, value: .bounds) { menuAperto ? [riga.id: $0] : [:] }
        }
    }


    static func aiutoPillola(_ p: PrioritaProgetto?, _ dati: ProgettiDati) -> String {
        guard let p else {
            return dati.t("priorita_nessuna_aiuto", L.l("Nessuna priorità. Un clic per darla, oppure i tasti 0, 1, 2, 3.",
                                                         "No priority. One click to give it, or the keys 0, 1, 2, 3."))
        }
        var quando = p.quando.map { dati.t("priorita_quando", L.l(" il {quando}", " on {quando}"), ["quando": $0]) } ?? ""
        if !L.inglese { quando = quando.replacingOccurrences(of: #"\bil (1|8|11) "#, with: "l'$1 ", options: .regularExpression) }
        let voce = p.voce ?? p.nome
        if p.tua == true {
            return dati.t("priorita_tua_aiuto", L.l("{voce}, detta da te{quando}. Un clic per cambiarla, oppure i tasti 0, 1, 2, 3.",
                                                    "{voce}, set by you{quando}. One click to change it, or the keys 0, 1, 2, 3."),
                          ["voce": voce, "quando": quando])
        }
        return dati.t("priorita_proposta_aiuto", L.l("{voce}, proposta{quando} e non ancora detta da te. Un clic per confermarla o cambiarla.",
                                                     "{voce}, proposed{quando} and not yet set by you. One click to confirm or change it."),
                      ["voce": voce, "quando": quando])
    }


    private var nome: some View {
        HStack(alignment: .firstTextBaseline, spacing: 6) {
            Text(riga.nome).font(riga.nome_tuo == true ? Testo.nome : Testo.corpo)
                .lineLimit(1).truncationMode(.tail)

            if let c = riga.codice ?? riga.testata.codice, !c.isEmpty { CodiceProgetto(codice: c) }
            if let c = riga.chip { ChipProgetto(testo: c, colore: ColoreProgetto.parola("corso")).fixedSize().layoutPriority(1) }

            if let p0 = riga.p0_dentro, riga.testata.priorita?.livello != 0 {
                HStack(spacing: 3) {
                    SegnoPriorita(priorita: 0, nome: "P0")
                    Text(dati.t("p0_dentro_chip", L.l("dentro", "inside"))).font(Testo.secondario)
                        .foregroundStyle(TintaPriorita.testo(0))
                }
                .fixedSize().layoutPriority(1)
                .help(p0.testo ?? "")
            }
            if let c = dati.chiusura(riga.id), !c.ferma {
                ChipProgetto(testo: dati.t("da_confermare_chip", L.l("✖ da confermare", "✖ to confirm")))
                    .fixedSize().layoutPriority(1)
                    .help(dati.t("da_confermare_aiuto", L.l("Le fonti propongono di chiuderlo. Resta aperto finché non lo chiudi tu.",
                                                           "The sources propose closing it. It stays open until you close it.")))
            }
        }
    }




    private var statoRiga: Text {
        let chiave = dati.chiHaLaMossa(riga)
        let segno = Text(Image(systemName: ["non_so", "non_partito"].contains(chiave) ? "circle" : "circle.fill"))
            .font(.system(size: 8)).foregroundStyle(ColoreProgetto.pallino(chiave))
        var pezzi: [Text] = []
        if let p = padre { pezzi.append(Text(dati.t("in_padre", L.l("in «{nome}»", "in “{nome}”"), ["nome": p])).foregroundStyle(.secondary)) }
        let silenzioso = ["nessuno", "non_so"].contains(riga.stato)
        let attesaTua = riga.dettaglio_tipo == "dentro" || (riga.dettaglio_tipo == "attesa" && riga.stato == "attesa")
        if !silenzioso { pezzi.append(Text(riga.stato_parola).foregroundStyle(ColoreProgetto.parola(riga.stato))) }

        var conData = false
        if attesaTua, let d = riga.dettaglio, !d.isEmpty {
            pezzi.append(Text(d).foregroundStyle(ColoreProgetto.parola("attesa")))
        } else if dati.toccaATe(riga) {
            pezzi.append(Text(dati.t("tocca_a_te", L.l("tocca a te", "your turn"))).foregroundStyle(ColoreProgetto.parola("attesa")))
            if let tk = riga.tocca_a_te_task ?? riga.adesso?.tocca_a_te_task, !tk.titolo.isEmpty {
                pezzi.append(Text(dati.t("task_tocca", L.l("la task «{titolo}»", "the task “{titolo}”"), ["titolo": tk.titolo])).foregroundStyle(.secondary))
            } else if let a = riga.adesso ?? riga.testata.adesso, !a.testo.isEmpty {
                pezzi.append(Text(a.testo).foregroundStyle(.secondary))
            }
        } else if let a = riga.adesso ?? riga.testata.adesso, !a.testo.isEmpty {
            pezzi.append(Text(a.testo).foregroundStyle(.secondary))
        } else if let d = riga.dettaglio, !d.isEmpty {
            pezzi.append(Text(d).foregroundStyle(.secondary))

            conData = riga.dettaglio_tipo == "ultima"
        }


        if pezzi.count == (padre == nil ? 0 : 1), !riga.stato_parola.isEmpty {
            pezzi.append(Text(riga.stato_parola).foregroundStyle(.secondary))
        }


        let dataAttesa = riga.dettaglio_tipo == "dentro" ? riga.testata.attesa?.quando : nil
        if !conData, let dal = dataAttesa ?? (silenzioso ? nil : riga.stato_dal), !dal.isEmpty {
            pezzi.append(Text(dal).foregroundStyle(.secondary))
        }
        if let a = area, !a.isEmpty { pezzi.append(Text(a).foregroundStyle(.secondary)) }


        if let m = ParoleSchedaProgetto.segnoRiga(riga.movimento ?? riga.testata.movimento, dati) { pezzi.append(m) }
        let sep = Text(" · ").foregroundStyle(.secondary)
        var out = Text("\(segno) ")
        for (i, p) in pezzi.enumerated() { out = i == 0 ? Text("\(out)\(p)") : Text("\(out)\(sep)\(p)") }
        return out
    }


    private var task: some View {
        Group {
            if let n = riga.task_aperte, n > 0 {
                Button {
                    dati.apriInAttivita(riga.id, nome: riga.nome, store)
                } label: {
                    Text("☑ \(n)").font(Testo.secondario).foregroundStyle(.secondary).monospacedDigit()
                }
                .buttonStyle(.plain)
                .help(dati.t(n == 1 ? "riga_task_una" : "riga_task", L.l(n == 1 ? "1 task aperta" : "{n} task aperte",
                                                                        n == 1 ? "1 open task" : "{n} open tasks"), ["n": "\(n)"]))
            } else {
                Color.clear
            }
        }
        .frame(width: 40, alignment: .trailing)
    }


    private var numero: some View {
        VStack(alignment: .trailing, spacing: 1) {
            if riga.percentuale == nil && riga.cifra != "·" {
                Text(dati.t("da_misurare_corto", L.l("da misurare", "to measure"))).font(Testo.secondario)
                    .foregroundStyle(.secondary).lineLimit(1).fixedSize()
            } else {
                Text(riga.cifra).font(Testo.cifreInColonna.weight(.semibold)).lineLimit(1)
            }
            if let ic = riga.in_corso {
                Text(ic).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1).fixedSize()
                    .help(dati.t("tappe_in_corso_aiuto", ""))
            }
            if forma == .stretta {
                BarraTappe(segmenti: barraStretta, altezza: 6, aiutoUnico: true).frame(width: 56)
            }
        }
        .frame(width: 64, alignment: .trailing)
        .help(riga.di_che_cosa ?? "")
    }



    private var barraStretta: [SegmentoTappa] {
        let s = riga.segmenti ?? []
        guard riga.chip != nil || s.count > 4, let p = riga.percentuale else { return s }
        return [SegmentoTappa(peso: 1, quota: Double(p) / 100, tipo: "prova", esterna: nil,
                              titolo: s.compactMap(\.titolo).joined(separator: " · "))]
    }


    @ViewBuilder private var lineeDeiFigli: some View {
        if livello > 0 {
            ZStack(alignment: .leading) {
                ForEach(1...livello, id: \.self) { k in
                    Rectangle().fill(Color.secondary.opacity(0.4)).frame(width: 1)
                        .padding(.leading, 12 + CGFloat(k - 1) * Self.rientro + 6)
                }
            }
        }
    }
}





struct MenuPrioritaProgetto: View {


    let id: String
    let priorita: PrioritaProgetto?
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    init(riga: RigaProgetto) {
        id = riga.id
        priorita = riga.testata.priorita
    }

    init(id: String, priorita: PrioritaProgetto?) {
        self.id = id
        self.priorita = priorita
    }

    var body: some View {
        let p = priorita
        VStack(alignment: .leading, spacing: 0) {
            if let p, p.proposta == true {
                voce(p.livello, Text(dati.t("priorita_conferma", L.l("Conferma {p}", "Confirm {p}"), ["p": p.nome])).fontWeight(.semibold),
                     segnata: false)
                Divider().padding(.vertical, 3)
            }
            ForEach(0..<4, id: \.self) { n in
                voce(n, Text(dati.t("priorita_parola_\(n)", ["emergenza", "alta", "media", "bassa"][n])),
                     segnata: p?.tua == true && p?.livello == n)
            }
            if p?.tua == true {
                Divider().padding(.vertical, 3)
                bottone(nil) {
                    Text(dati.t("priorita_menu_togli", L.l("Nessuna priorità", "No priority")))
                    Spacer()
                }
            }
            if let p, p.proposta == true, let perche = p.perche, !perche.isEmpty {
                Divider().padding(.vertical, 3)
                Text(dati.t("priorita_perche", L.l("Perché {p} · {perche}", "Why {p} · {perche}"), ["p": p.nome, "perche": perche])
                     + (p.fatto.map { " " + $0 } ?? ""))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                    .lineLimit(4).fixedSize(horizontal: false, vertical: true)
                    .padding(.horizontal, 8).padding(.vertical, 4)
            }
        }
        .font(Testo.corpo)
        .padding(5)
        .frame(width: 260, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 8).fill(Superficie.scheda))
        .overlay(RoundedRectangle(cornerRadius: 8).strokeBorder(Superficie.bordo))
        .shadow(color: .black.opacity(0.25), radius: 10, y: 4)
        .help(dati.t("priorita_progetto_aiuto", ""))
    }

    private func voce(_ n: Int, _ testo: Text, segnata: Bool) -> some View {
        bottone(n) {
            SegnoPriorita(priorita: n, nome: "P\(n)")
            testo
            Spacer()
            if segnata { Image(systemName: "checkmark").font(.system(size: 11, weight: .semibold)) }

            Text("\(n)").font(Testo.secondario).foregroundStyle(.tertiary).monospacedDigit()
        }
    }

    private func bottone<C: View>(_ livello: Int?, @ViewBuilder _ contenuto: () -> C) -> some View {
        Button {
            MenuPrioritaProgetto.scegli(id, livello, store)
        } label: {
            HStack(spacing: 8) { contenuto() }
                .padding(.horizontal, 8).frame(height: 24).contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }


    @MainActor static func scegli(_ id: String, _ livello: Int?, _ store: Store) {
        let dati = ProgettiDati.condiviso
        dati.menuPriorita = nil
        MisuraProgetti.clic("priorita")
        Task { _ = await dati.priorita(id, livello, store) }
    }
}






struct PillolaConMenu: View {
    let id: String
    let priorita: PrioritaProgetto?
    let chiave: String
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    private var aperto: Bool { dati.menuPriorita == chiave + id }

    var body: some View {
        Button {
            MisuraProgetti.clic("priorita")
            dati.menuPriorita = aperto ? nil : chiave + id
        } label: {
            PillolaPrioritaProgetto(priorita: priorita)
        }
        .buttonStyle(.plain)
        .disabled(!dati.scrivibile)
        .help(RigaProgettoVista.aiutoPillola(priorita, dati))
        .popover(isPresented: Binding(get: { aperto && !store.modoIstantanea },
                                      set: { if !$0, aperto { dati.menuPriorita = nil } }),
                 arrowEdge: .bottom) {
            MenuPrioritaProgetto(id: id, priorita: priorita).environment(store)
        }
        .overlay(alignment: .topLeading) {
            if aperto && store.modoIstantanea {
                MenuPrioritaProgetto(id: id, priorita: priorita)
                    .fixedSize()
                    .offset(y: 22)
            }
        }
    }
}



struct PannelloProgetto: View {
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let _ = MisuraProgetti.corpo("pannello")
        if let r = dati.riga(dati.scelto) {

            ScrollView {
                TestataVista(testata: r.testata, id: r.id, lettoAlle: dati.lettoAlle ?? dati.elenco?.letto_alle, larga: false)
                    .padding(Spazio.margine)
            }
            .background(Superficie.scheda)
        }
    }
}





struct ConPannelloProgetto<Contenuto: View>: View {
    let aperto: Bool
    @ViewBuilder let contenuto: (_ pannelloAFianco: Bool) -> Contenuto
    @State private var larghezza: CGFloat = 1400

    static var pannello: CGFloat { 360 }
    static var lista: CGFloat { 560 }

    var body: some View {
        let sopra = aperto && larghezza - Self.pannello - 1 < Self.lista
        HStack(spacing: 0) {
            contenuto(aperto && !sopra)
                .frame(minWidth: 360, maxWidth: .infinity)
            if aperto && !sopra {
                Divider()
                PannelloProgetto().frame(width: Self.pannello)
            }
        }
        .overlay(alignment: .trailing) {
            if sopra {


                PannelloProgetto()
                    .frame(width: Self.pannello)
                    .overlay(alignment: .leading) { Rectangle().fill(Color(nsColor: .separatorColor)).frame(width: 1) }
                    .shadow(color: .black.opacity(0.35), radius: 14, x: -4)
            }
        }
        .onGeometryChange(for: CGFloat.self, of: { $0.size.width }) { larghezza = $0 }
    }
}




struct TestataVista: View {
    let testata: TestataProgetto
    let id: String
    let lettoAlle: String?
    let larga: Bool
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    @State private var larghezza: CGFloat = 1100

    @State private var vociAperte: Set<String> = []
    static let righeVoce = 3








    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            if larga {
                if larghezza >= 900 {
                    HStack(alignment: .top, spacing: Spazio.sezioni) {
                        colonnaSinistra.frame(maxWidth: .infinity, alignment: .leading)
                        colonnaDestra.frame(width: 300, alignment: .leading)
                    }
                } else {
                    colonnaSinistra
                    colonnaDestra
                }
                chiusura
            } else {


                intestazione.zIndex(1)
                chiede
                percentuale
                vociPannello
                fase
                statoEChi
                GestiProgetto(testata: testata, id: id, larga: false)
                chiusura
            }
            link
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .onGeometryChange(for: CGFloat.self, of: { $0.size.width }) { larghezza = $0 }
    }

    private var colonnaSinistra: some View {
        VStack(alignment: .leading, spacing: 12) {
            intestazione.zIndex(1)
            chiede
            vociScheda
            statoEChi
        }
    }

    private var colonnaDestra: some View {
        VStack(alignment: .leading, spacing: 10) {
            percentuale
            fase
            GestiProgetto(testata: testata, id: id, larga: true)
        }
    }


    private var chiavePallino: String {
        dati.riga(id)?.aspetta_te == true || testata.attesa.map { ["te", "dentro"].contains($0.tipo ?? "te") && $0.forse != true } == true
            ? "attesa" : testata.stato.chiave
    }


    private var attesaDentro: Bool {
        testata.attesa?.tipo == "dentro" && testata.stato.chiave != "attesa"
    }


    private var parolaFuori: String {
        dati.t("fuori_dall_elenco", L.l("non ancora letto, fuori dall'elenco", "not read yet, not in the list"))
    }


    private var metaSenzaFuori: String? {
        guard let m = testata.meta, testata.fuori_campione == true else { return testata.meta }
        let coda = " · " + parolaFuori
        return m.hasSuffix(coda) ? String(m.dropLast(coda.count)) : (m == parolaFuori ? nil : m)
    }



    private var intestazione: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .center, spacing: 8) {
                pillola


                Text(testata.nome).font(larga ? Testo.titoloScheda : Testo.titoloSezione).fixedSize(horizontal: false, vertical: true)
                    .help(testata.rileggere ?? "")

                if let c = testata.codice ?? dati.riga(id)?.codice, !c.isEmpty { CodiceProgetto(codice: c) }
                if larga && daRileggere {
                    ChipProgetto(testo: dati.t("da_rileggere", L.l("da rileggere", "to read again")))
                        .fixedSize()
                        .help(testata.rileggere ?? "")
                }

                if let p0 = dati.riga(id)?.p0_dentro, testata.priorita?.livello != 0 {
                    HStack(spacing: 3) {
                        SegnoPriorita(priorita: 0, nome: "P0")

                        let nomi = (p0.progetti ?? []).map { "«\($0.nome)»" }.joined(separator: ", ")
                        Text(nomi.isEmpty ? (p0.testo ?? dati.t("p0_dentro_chip", L.l("dentro", "inside")))
                             : dati.t("p0_dentro_chip", L.l("dentro", "inside")) + " " + nomi).font(Testo.secondario)
                            .foregroundStyle(TintaPriorita.testo(0)).lineLimit(1)
                    }
                    .help(p0.testo ?? "")
                }
                Spacer(minLength: 0)
                if !larga {
                    Button {
                        dati.scelto = nil
                    } label: {
                        Image(systemName: "xmark").font(.system(size: 11, weight: .bold)).frame(width: 20, height: 20)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain).foregroundStyle(.secondary)
                    .help(dati.t("chiudi_pannello", L.l("Chiudi il pannello", "Close the panel")))
                }
            }
            .zIndex(1)
            HStack(spacing: 4) {
                if let m = metaSenzaFuori, !m.isEmpty {
                    Text(m).font(Testo.secondario).foregroundStyle(.secondary)
                }

                if let p = testata.padre {
                    Button {
                        dati.apriIntera(p.id, store)
                    } label: {
                        Text(dati.t("dentro_link", L.l("dentro «{nome}» ›", "inside “{nome}” ›"), ["nome": p.nome])).font(Testo.secondario)
                    }
                    .buttonStyle(.link)
                }
            }

            if testata.fuori_campione == true {
                HStack(spacing: 8) {
                    Text(parolaFuori).font(Testo.secondario.weight(.medium)).foregroundStyle(.secondary)

                    if dati.scrivibile { MettiInElenco(id: id, nome: testata.nome) }
                }
            }
        }
    }




    @ViewBuilder private var pillola: some View {
        if testata.stato.chiave != "chiuso" {
            HStack(spacing: 4) {
                PillolaConMenu(id: id, priorita: testata.priorita, chiave: "t:")
                if let d = testata.priorita?.proposta_diversa, testata.priorita?.tua == true {
                    Circle().strokeBorder(TintaPriorita.testo(d.livello), style: StrokeStyle(lineWidth: 1, dash: [2, 1.5]))
                        .frame(width: 9, height: 9)
                        .help(dati.t("priorita_diversa_aiuto", L.l("Dopo la tua scelta è stata proposta {p} · {perche}", "After your choice {p} was proposed · {perche}"),
                                     ["p": d.nome ?? "P\(d.livello)", "perche": d.perche ?? ""]))
                }
            }
        }
    }

    private var carteInTestata: [String: CartaScheda] {
        var out: [String: CartaScheda] = [:]
        for s in dati.schede[id]?.sezioni ?? [] {
            for c in s.carte {
                if let k = c.in_testata, out[k] == nil { out[k] = c }
            }
        }
        return out
    }


    private var daRileggere: Bool {
        testata.dove?.da_rileggere == true || carteInTestata.values.contains { $0.da_rileggere == true }
    }


    private var ripete: Bool {
        guard let a = testata.attesa else { return false }
        return testata.stato.chiave == "attesa" && ["te", "attesa", nil].contains(a.tipo) && a.forse != true
    }


    private var toccaATe: Bool {
        testata.attesa == nil && (dati.riga(id).map { dati.toccaATe($0) } ?? false)
    }


    private var taskTocca: TaskToccaATe? {
        guard toccaATe, let r = dati.riga(id) else { return nil }
        let tk = r.tocca_a_te_task ?? r.adesso?.tocca_a_te_task
        return tk?.titolo.isEmpty == false ? tk : nil
    }




    @ViewBuilder private var chiede: some View {
        if let a = testata.attesa {
            let colore = a.forse == true ? Color.secondary : ColoreProgetto.attesa(a.tipo ?? "te")
            riquadroChiede(colore: colore) {
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    if attesaDentro { PallinoProgetto(chiave: "attesa", lato: 9) }
                    Text(ripete ? testata.stato.parola : a.etichetta).fontWeight(.semibold).foregroundStyle(colore)
                    if let q = ripete ? testata.stato.dal : a.quando { Text(q).foregroundStyle(.secondary) }
                }
                .font(Testo.secondario)
                Text(a.testo).font(Testo.nome).fixedSize(horizontal: false, vertical: true)
                if let f = a.fonte, !f.isEmpty {
                    Text(f).font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
                if let n = a.nota {
                    Text(n).font(Testo.secondario).foregroundStyle(.secondary).italic().fixedSize(horizontal: false, vertical: true)
                }
            }
        } else if toccaATe {
            riquadroChiede(colore: ColoreProgetto.tocca) {
                Text(dati.t("tocca_a_te", L.l("tocca a te", "your turn"))).font(Testo.secondario.weight(.semibold))
                    .foregroundStyle(ColoreProgetto.parola("attesa"))
                if let tk = taskTocca {
                    Text(dati.t("task_tocca", L.l("la task «{titolo}»", "the task “{titolo}”"), ["titolo": tk.titolo]))
                        .font(Testo.nome).fixedSize(horizontal: false, vertical: true)
                } else if let a = testata.adesso, !a.testo.isEmpty {
                    Text(a.testo).font(Testo.nome).fixedSize(horizontal: false, vertical: true)
                    let altre = (a.altre ?? 0) > 0 ? dati.t("adesso_altre", L.l("e altre {n}", "and {n} more"), ["n": "\(a.altre ?? 0)"]) : nil
                    let sotto = [a.chi, altre].compactMap { $0 }.joined(separator: " · ")
                    if !sotto.isEmpty { Text(sotto).font(Testo.secondario).foregroundStyle(.secondary) }
                }
            }
        }
    }

    private func riquadroChiede<C: View>(colore: Color, @ViewBuilder _ contenuto: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 3) { contenuto() }
            .padding(.vertical, 8).padding(.leading, 13).padding(.trailing, 10)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(alignment: .leading) { Rectangle().fill(colore).frame(width: 3) }
            .background(colore.opacity(0.1))
            .clipShape(RoundedRectangle(cornerRadius: Raggio.piccolo))
    }



    private func etichetta(_ chiave: String, _ ripiego: String, parole: Bool?, proposto: Bool?, nota: String? = nil,
                           colonna: Bool = false) -> some View {
        let fila = colonna ? AnyLayout(VStackLayout(alignment: .leading, spacing: 3)) : AnyLayout(HStackLayout(spacing: 6))
        return fila {



            Text(dati.t(chiave, ripiego)).font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
                .help(nota ?? "")
            if parole == true {
                ChipProgetto(testo: dati.t("parole_tue", L.l("parole tue", "your words")), colore: ColoreProgetto.parola("chiuso"))
                    .fixedSize().help(nota ?? "")
                if proposto == true {
                    ChipProgetto(testo: dati.t("proposto", L.l("proposto", "proposed"))).fixedSize().help(nota ?? "")
                }
            }
        }
    }



    @ViewBuilder private var notaProposte: some View {
        let voci: [(Bool?, Bool?)] = [(testata.scopo?.parole_tue, testata.scopo?.proposto),
                                      (testata.obiettivo?.parole_tue, testata.obiettivo?.proposto),
                                      (testata.esce?.parole_tue, testata.esce?.proposto),
                                      (testata.chiuso?.parole_tue, testata.chiuso?.proposto)]
        if voci.contains(where: { $0.1 == true && $0.0 != true }) {
            HStack(spacing: 6) {
                ChipProgetto(testo: dati.t("proposto", L.l("proposto", "proposed"))).fixedSize()
                Text(dati.t("voci_proposte_nota", L.l("letto nelle fonti, non ancora detto da te",
                                                      "read in the sources, not yet said by you")))
                    .font(Testo.secondario).foregroundStyle(.secondary)
            }
        }
    }

    private func testoVoce(_ t: String, manca: Bool = false) -> some View {
        Text(t).font(manca ? Testo.secondario : Testo.corpo).foregroundStyle(manca ? .secondary : .primary)
            .fixedSize(horizontal: false, vertical: true)
    }








    @ViewBuilder private var vociPannello: some View {
        let d = testata.dove.flatMap { $0.testo.isEmpty ? nil : $0 }
        let s = testata.scopo.flatMap { $0.testo.isEmpty ? nil : $0 }
        let o = testata.obiettivo.flatMap { $0.testo.isEmpty ? nil : $0 }
        let e = testata.esce.flatMap { $0.righe.isEmpty ? nil : $0 }
        let c = testata.chiuso.flatMap { $0.righe.isEmpty ? nil : $0 }
        if d != nil || s != nil || o != nil || e != nil || c != nil {
            notaProposte
            Grid(alignment: .topLeading, horizontalSpacing: 10, verticalSpacing: 10) {
                if let d {
                    GridRow {
                        etichetta("dove", L.l("Dove si deve arrivare", "Where it has to get to"), parole: d.parole_tue, proposto: nil,
                                  colonna: true)
                            .frame(width: 88, alignment: .leading)
                        testoVoce(d.testo, manca: d.manca == true)
                    }
                }
                if let s {
                    GridRow {
                        etichetta("testata_scopo", L.l("Scopo", "Purpose"), parole: s.parole_tue, proposto: s.proposto, colonna: true)
                            .frame(width: 88, alignment: .leading)
                        testoVoce(s.testo)
                    }
                }
                if let o {
                    GridRow {
                        etichetta("testata_obiettivo", L.l("Obiettivo", "Goal"), parole: o.parole_tue, proposto: o.proposto, colonna: true)
                            .frame(width: 88, alignment: .leading)
                        testoVoce(o.testo, manca: o.manca == true)
                    }
                }
                if let e {
                    GridRow {
                        etichetta("testata_esce", L.l("Che cosa esce", "What comes out"), parole: e.parole_tue, proposto: e.proposto,
                                  colonna: true)
                            .frame(width: 88, alignment: .leading)
                        VoceBreveTestata(breve: e, titolo: dati.t("testata_esce", L.l("Che cosa esce", "What comes out")),
                                         etichetta: EmptyView(), unita: "esce_conta")
                            .id(id + "testata_esce")
                    }
                }
                if let c {
                    GridRow {
                        etichetta("testata_chiuso", L.l("Quando è chiuso", "When it is closed"), parole: c.parole_tue, proposto: c.proposto,
                                  colonna: true)
                            .frame(width: 88, alignment: .leading)
                        VoceBreveTestata(breve: c, titolo: dati.t("testata_chiuso", L.l("Quando è chiuso", "When it is closed")),
                                         etichetta: EmptyView(), unita: "chiuso_conta")
                            .id(id + "testata_chiuso")
                    }
                }
            }
        }
    }




    @ViewBuilder private var vociScheda: some View {
        let carte = carteInTestata
        VStack(alignment: .leading, spacing: 12) {
            notaProposte
            if let d = testata.dove, !d.testo.isEmpty {
                VStack(alignment: .leading, spacing: 3) {
                    etichetta("dove", L.l("Dove si deve arrivare", "Where it has to get to"), parole: d.parole_tue, proposto: nil)
                    testoVoce(d.testo, manca: d.manca == true)
                }
            }
            let s = voceScheda("scopo", carte["scopo"])
            let o = voceScheda("obiettivo", carte["obiettivo"])
            if s != nil || o != nil {
                coppia(s, o)
            }
            let e = voceScheda("esce", carte["esce"])
            let c = voceScheda("chiuso", carte["chiuso"])
            if e != nil || c != nil {
                coppia(e, c)
            }
        }
    }

    private func coppia(_ a: AnyView?, _ b: AnyView?) -> some View {
        HStack(alignment: .top, spacing: Spazio.griglia) {
            (a ?? AnyView(Color.clear.frame(height: 1))).frame(maxWidth: .infinity, alignment: .topLeading)
            (b ?? AnyView(Color.clear.frame(height: 1))).frame(maxWidth: .infinity, alignment: .topLeading)
        }
    }


    private func voceScheda(_ k: String, _ carta: CartaScheda?) -> AnyView? {
        let (chiave, ripiego): (String, String) = switch k {
        case "scopo": ("testata_scopo", L.l("Scopo", "Purpose"))
        case "obiettivo": ("testata_obiettivo", L.l("Obiettivo", "Goal"))
        case "esce": ("testata_esce", L.l("Che cosa esce", "What comes out"))
        default: ("testata_chiuso", L.l("Quando è chiuso", "When it is closed"))
        }
        let (parole, proposto): (Bool?, Bool?) = switch k {
        case "scopo": (testata.scopo?.parole_tue, testata.scopo?.proposto)
        case "obiettivo": (testata.obiettivo?.parole_tue, testata.obiettivo?.proposto)
        case "esce": (testata.esce?.parole_tue, testata.esce?.proposto)
        default: (testata.chiuso?.parole_tue, testata.chiuso?.proposto)
        }
        let testo: String? = k == "scopo" ? testata.scopo?.testo : (k == "obiettivo" ? testata.obiettivo?.testo : nil)
        let breve = k == "esce" ? testata.esce : (k == "chiuso" ? testata.chiuso : nil)

        if k == "obiettivo", carta == nil, testata.obiettivo?.manca == true, let t = testo {
            return AnyView(testoVoce(t, manca: true))
        }
        guard carta != nil || !(testo ?? "").isEmpty || !(breve?.righe.isEmpty ?? true) else { return nil }
        return AnyView(VStack(alignment: .leading, spacing: 4) {
            etichetta(chiave, ripiego, parole: parole, proposto: proposto, nota: carta?.nota)
            if let carta {


                let aperta = breve == nil || vociAperte.contains(k) || carta.righe.count <= Self.righeVoce + 1
                let righe = aperta ? carta.righe : Array(carta.righe.prefix(Self.righeVoce))
                ForEach(Array(righe.enumerated()), id: \.offset) { _, r in
                    if breve != nil {
                        HStack(alignment: .firstTextBaseline, spacing: 6) {
                            Text("·").foregroundStyle(.secondary)
                            RigaSchedaVista(riga: r)
                        }
                    } else {
                        RigaSchedaVista(riga: r)
                    }
                }
                if breve != nil, carta.righe.count > Self.righeVoce + 1 {
                    Button {
                        if vociAperte.contains(k) { vociAperte.remove(k) } else { vociAperte.insert(k) }
                    } label: {
                        Text(vociAperte.contains(k) ? dati.t("voce_meno", L.l("mostra meno", "show less"))
                             : dati.t("voce_altre", L.l("e altre {n} ›", "and {n} more ›"), ["n": "\(carta.righe.count - Self.righeVoce)"]))
                            .font(Testo.secondario)
                    }
                    .buttonStyle(.link)
                }
            } else if let t = testo, !t.isEmpty {
                testoVoce(t)
            } else if let b = breve {
                ForEach(Array(b.righe.enumerated()), id: \.offset) { _, r in
                    HStack(alignment: .firstTextBaseline, spacing: 6) {
                        Text("·").foregroundStyle(.secondary)
                        testoVoce(r)
                    }
                }
                if let a = b.altre { Text(a).font(Testo.secondario).foregroundStyle(.secondary) }
            }
        })
    }
    @ViewBuilder private var fase: some View {
        if let f = testata.fase {
            VStack(alignment: .leading, spacing: 4) {
                PassiFase(fase: f)
                if testata.alla_scoperta == true {
                    ChipProgetto(testo: dati.t("alla_scoperta", L.l("si parte alla scoperta", "starting by exploring")))
                }
            }
        }
    }


    @ViewBuilder private var chiusura: some View {
        if let c = testata.chiusura {

            RiquadroChiusura(chiusura: c, testata: testata, id: id)
        }
    }



    private var statoEChi: some View {
        VStack(alignment: .leading, spacing: 8) {
            VStack(alignment: .leading, spacing: 2) {
                if !ripete {
                    HStack(spacing: 6) {


                        PallinoProgetto(chiave: attesaDentro ? testata.stato.chiave : chiavePallino, lato: 10)
                        Text(testata.stato.parola).fontWeight(.semibold)
                            .foregroundStyle(ColoreProgetto.parola(testata.stato.chiave))
                        if let dal = testata.stato.dal { Text(dal).foregroundStyle(.secondary) }
                    }
                }


                if let f = ParoleSchedaProgetto.fermoSu(testata.stato.su_chi, dati) {
                    Text(f).font(Testo.secondario.weight(.medium))
                        .foregroundStyle(testata.stato.su_chi?.chi == "te" ? ColoreProgetto.parola("attesa") : Color.primary)
                        .fixedSize(horizontal: false, vertical: true)
                    if let c = testata.stato.su_chi?.cosa, !c.isEmpty, c != testata.attesa?.testo {
                        Text(c).font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                    }
                }

                if let m = testata.movimento ?? dati.riga(id)?.movimento, let f = ParoleSchedaProgetto.frase(m, dati) {
                    HStack(alignment: .firstTextBaseline, spacing: 6) {
                        ParoleSchedaProgetto.segno(m.finestra)
                        Text(f).font(Testo.secondario).foregroundStyle(m.finestra == "no" ? Color.secondary : Color.primary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    .help(ParoleSchedaProgetto.aiuto(m, dati) ?? "")
                }


                if testata.attesa == nil, let p = testata.stato.perche, !p.isEmpty {
                    Text(p).font(Testo.secondario).foregroundStyle(.secondary)
                }

                if let d = testata.chiusura_detta {
                    ChiusuraDettaVista(detta: d)
                }
                if let r = testata.chiusura_rifiutata {
                    Text(dati.t("chiusura_rifiutata", L.l("Hai detto che resta aperto{quando}: i segnali di prima non lo ripropongono.",
                                                          "You said it stays open{quando}: the earlier signals don't propose it again."),
                                ["quando": r.quando.map { " " + $0 } ?? ""]))
                        .font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
                if let c = testata.stato.ci_e_passata_dopo {
                    Text(c.frase + (c.quando.map { " · " + $0 } ?? "")).font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }

            if let h = testata.hai_risposto { Text(h).font(Testo.secondario).foregroundStyle(.secondary) }
            if let p = testata.proposta {
                coppia(Text(dati.t("proposta", L.l("Proposta aperta", "Open offer"))).foregroundStyle(.secondary), p)
                    .font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
            }
            if let a = testata.altre { Text(a).font(Testo.secondario).foregroundStyle(.secondary) }


            if let a = testata.adesso, !a.testo.isEmpty, !(toccaATe && taskTocca == nil) {
                let chi = a.chi.map { " · " + $0 } ?? ""
                let altre = (a.altre ?? 0) > 0
                    ? " · " + dati.t("adesso_altre", L.l("e altre {n}", "and {n} more"), ["n": "\(a.altre ?? 0)"]) : ""
                coppia(Text(dati.t("adesso", L.l("Adesso", "Now"))).foregroundStyle(.secondary), a.testo + chi + altre)
                    .font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
            }
            if let u = testata.ultima {
                coppia(Text(dati.t("ultima", L.l("Ultima cosa", "Last thing"))).foregroundStyle(.secondary),
                       u.testo + (u.quando.map { " · " + $0 } ?? ""))
                    .font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
            }
            if let c = testata.chi {
                VStack(alignment: .leading, spacing: 1) {


                    if c.vive == true || testata.stato.chiave != "nessuno" {
                        coppia(Text(dati.t("chi", L.l("Ci lavorano", "Working on it"))).foregroundStyle(.secondary), c.testo)
                            .font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
                    }

                    if let ch = c.chiuse {
                        coppia(Text(dati.t("chiuse", L.l("Sessioni chiuse", "Closed sessions"))).foregroundStyle(.secondary), ch)
                            .font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                    }
                    if let p = c.passate { Text(p).font(Testo.secondario).foregroundStyle(.secondary) }
                }
            }
        }
    }


    private func coppia(_ etichetta: Text, _ testo: String) -> Text {
        Text("\(etichetta) · \(testo)")
    }

    private var percentuale: some View {
        let p = testata.percentuale
        return VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .firstTextBaseline, spacing: 6) {
                if p.valore == nil, p.da_misurare == true {

                    Text(p.parola ?? L.l("da misurare", "not measured yet"))
                        .font(Testo.nome).foregroundStyle(.secondary)
                } else {

                    Text(p.valore.map { "\($0)%" } ?? "·")
                        .font(.system(size: larga ? 24 : 20, weight: .bold).monospacedDigit())
                    Text(p.di_che_cosa).font(Testo.secondario).foregroundStyle(.secondary)
                }

                if let ic = p.in_corso {
                    Text("· " + ic).font(Testo.secondario).foregroundStyle(.secondary)
                        .help(dati.t("tappe_in_corso_aiuto", ""))
                }
            }

            BarraTappe(segmenti: dati.segmenti(testata, id), altezza: 12)
                .help(p.come ?? "")


            if let t = ParoleSchedaProgetto.prossimaTappa(testata.cammino) {
                Text(dati.t("prossima_tappa", L.l("Prossima tappa · {nome}", "Next stage · {nome}"), ["nome": t]))
                    .font(Testo.secondario).foregroundStyle(.secondary).lineLimit(2)
                    .fixedSize(horizontal: false, vertical: true)
            }

            if let a = p.analisi, !a.isEmpty { Text(a).font(Testo.secondario).foregroundStyle(.secondary) }
            if let n = p.nota { Text(n).font(Testo.secondario).foregroundStyle(.secondary) }

            if let m = testata.misura, let t = m.testo ?? m.su.map({ "\(m.fatti ?? 0) / \($0)" }) {
                Text(t + (m.da.map { " · " + $0 } ?? "")).font(Testo.secondario).foregroundStyle(.secondary)
            }
        }
    }


    @ViewBuilder private var link: some View {
        let L0 = testata.link ?? []
        let aperte = dati.schede[id]?.task.flatMap { $0.conti?.aperte ?? $0.aperte?.count } ?? testata.task?.aperte ?? dati.riga(id)?.task_aperte
        if !L0.isEmpty || aperte != nil {
            VStack(alignment: .leading, spacing: 4) {
                FilaACapo(spazio: 6, interlinea: 6) {
                    ForEach(Array(L0.enumerated()), id: \.offset) { _, l in
                        BottoneLink(link: l)
                    }
                    if let n = aperte {
                        Button {
                            dati.linguette[id] = "task"
                            dati.apriIntera(id, store)
                        } label: {
                            HStack(spacing: 6) {
                                Text(dati.t("task_link", L.l("Task", "Tasks"))).fontWeight(.semibold)
                                Text(dati.t("task_aperte", L.l("{n} aperte ›", "{n} open ›"), ["n": "\(n)"]))
                            }
                            .font(Testo.secondario)
                        }
                        .buttonStyle(.bordered).controlSize(.small)
                    }
                }
                if let a = testata.link_altri { Text(a).font(Testo.secondario).foregroundStyle(.secondary) }
            }
        }
    }
}



struct VoceBreveTestata<Etichetta: View>: View {
    let breve: TestataProgetto.Breve
    let titolo: String
    let etichetta: Etichetta

    @State private var aperta = Store.bancoConStatoFinto && ProgettiDati.bancoVar("SB_PROGETTI_VOCI_APERTE") == "1"


    var unita = ""

    private var conta: String {
        let n = breve.n ?? breve.righe.count
        guard !unita.isEmpty else { return "\(n)" }
        let d = ProgettiDati.condiviso
        let ripieghi: (String, String) = unita == "esce_conta" ? (L.l("{n} cose", "{n} things"), L.l("1 cosa", "1 thing"))
            : (L.l("{n} condizioni", "{n} conditions"), L.l("1 condizione", "1 condition"))
        return ProgettiDati.riempi(d.tn(unita, n, ripieghi.0, ripieghi.1), ["n": "\(n)"])
    }

    var body: some View {
        DisclosureGroup(isExpanded: $aperta) {
            VStack(alignment: .leading, spacing: 3) {
                ForEach(Array(breve.righe.enumerated()), id: \.offset) { _, r in
                    HStack(alignment: .firstTextBaseline, spacing: 6) {
                        Text("·").foregroundStyle(.secondary)
                        Text(r).fixedSize(horizontal: false, vertical: true)
                    }
                    .font(Testo.secondario)
                }
                if let a = breve.altre { Text(a).font(Testo.secondario).foregroundStyle(.secondary) }
            }
            .padding(.top, 3)
        } label: {
            HStack(spacing: 6) {
                etichetta
                Text(conta).font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary)
            }
            .contentShape(Rectangle())
            .onTapGesture { aperta.toggle() }
            .accessibilityLabel("\(titolo) \(breve.n ?? breve.righe.count)")
        }
    }
}


struct ChiusuraDettaVista: View {
    let detta: ChiusuraDetta
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            if let p = detta.prova, !p.isEmpty {
                Text(dati.t("la_prova", L.l("La prova", "The proof")) + " · " + p).font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
            }
            if let r = detta.residuo, !r.isEmpty {
                Text(dati.t("che_cosa_non_fatto", L.l("Che cosa non è fatto", "What is not done")) + " · " + r).font(Testo.secondario)
                    .foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
            if let i = detta.in {
                Button {
                    dati.apriIntera(i.id, store)
                } label: {
                    Text(dati.t("andato_in", L.l("il lavoro è andato in «{nome}» ›", "the work went to “{nome}” ›"), ["nome": i.nome])).font(Testo.secondario)
                }
                .buttonStyle(.link)
            }
        }
    }
}


struct GestiProgetto: View {
    let testata: TestataProgetto
    let id: String
    let larga: Bool
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let g = dati.gesti(testata, dati.riga(id))
        FilaACapo(spazio: 6, interlinea: 6) {
            if !larga {
                Button(dati.t("apri_scheda", L.l("Apri la scheda intera", "Open the full card"))) {
                    dati.apriIntera(id, store)
                }
            }
            if g.contains("pausa") {
                Button(dati.t("gesto_pausa", L.l("Pausa", "Pause"))) { Task { await dati.pausa(id, store) } }
                    .help(dati.t("gesto_pausa_aiuto", L.l("Lo metti in pausa: non si propone più di chiuderlo per fermo, e si riprende con un clic.",
                                                         "You pause it: it is no longer proposed for closing as stalled, and it resumes with one click.")))
            }
            if g.contains("riprendi") {
                Button(dati.t("gesto_riprendi", L.l("Riprendi", "Resume"))) { Task { await dati.riprendi(id, store) } }
            }


            if testata.stato.chiave != "chiuso" && dati.scrivibile {
                Button(dati.t("gesto_aggiungi", L.l("Aggiungi…", "Add…"))) { dati.foglio = .aggiungi(id) }
                    .help(dati.t("gesto_aggiungi_aiuto", L.l("Aggiunge a questo progetto task senza progetto, sessioni, pagine, cartelle e repo.",
                                                            "Adds tasks without a project, sessions, pages, folders and repos to this project.")))
            }


            if Self.lavoraSu(stato: testata.stato_s ?? testata.stato.chiave, dati) {
                Button(Self.parolaLavoraSu(dati)) { dati.foglio = .sessione(id) }
                    .help(dati.t("gesto_sessione_aiuto", L.l("Apre una sessione col contesto del progetto e le tue istruzioni, già legata al progetto.",
                                                            "Opens a session with the project's context and your instructions, already linked to the project.")))
            }

            if g.contains("chiudi") && testata.chiusura == nil {
                Button {
                    dati.foglio = .chiudi(id)
                } label: {
                    Text(dati.t("gesto_chiudi", L.l("✖ Chiudi…", "✖ Close…"))).foregroundStyle(ColoreProgetto.ics)
                }
            }
            if g.contains("riapri") {
                Button(dati.t("gesto_riapri", L.l("Riapri", "Reopen"))) { dati.foglio = .riapri(id) }
            }
            Menu {
                Button(dati.t("vedi_in_attivita", L.l("Le sue task in Attività", "Its tasks in Tasks"))) {
                    dati.apriInAttivita(id, nome: testata.nome, store)
                }

                if dati.scrivibile {
                    Divider()
                    Button(dati.t("rinomina", L.l("Rinomina…", "Rename…"))) { dati.foglio = .rinomina(id) }
                    Button(dati.t("sposta_dentro", L.l("Sposta dentro un altro progetto…", "Move inside another project…"))) {
                        dati.foglio = .sposta(id)
                    }
                }
            } label: {
                Text("···")
            }
            .menuIndicator(.hidden)
            .fixedSize()
        }
        .controlSize(.small)
        .disabled(dati.inScrittura)
    }



    @MainActor static func lavoraSu(stato: String, _ dati: ProgettiDati) -> Bool {
        dati.scrivibile && !stato.hasPrefix("chiuso")
    }

    @MainActor static func parolaLavoraSu(_ dati: ProgettiDati) -> String {
        dati.t("gesto_sessione", L.l("Lavora su questo…", "Work on this…"))
    }
}



struct CodiceProgetto: View {
    let codice: String

    var body: some View {
        Text(codice)
            .font(Testo.secondario.monospacedDigit())
            .foregroundStyle(.secondary)
            .lineLimit(1)
            .fixedSize()
            .layoutPriority(1)
            .textSelection(.enabled)
            .accessibilityLabel(codice)
    }
}




enum ParoleSchedaProgetto {

    @ViewBuilder static func segno(_ finestra: String?) -> some View {
        Image(systemName: finestra == "12h" ? "circle.fill" : "circle")
            .font(.system(size: 7))
            .foregroundStyle(finestra == "no" || finestra == nil ? Color.secondary : ColoreProgetto.fatto)
            .accessibilityHidden(true)
    }


    @MainActor static func segnoRiga(_ m: MovimentoProgetto?, _ dati: ProgettiDati) -> Text? {
        guard let m, let f = m.finestra, f == "12h" || f == "24h" else { return nil }
        let segno = Text(Image(systemName: f == "12h" ? "circle.fill" : "circle")).font(.system(size: 7))
            .foregroundStyle(ColoreProgetto.fatto)
        let ore = m.da_ore.map { $0 < 1
            ? dati.t("mosso_ora", L.l("mosso da poco", "moved just now"))
            : dati.t("mosso_ore_fa", L.l("mosso {n} h fa", "moved {n} h ago"), ["n": Self.ore($0)]) }
            ?? dati.t(f == "12h" ? "mosso_12" : "mosso_24", L.l(f == "12h" ? "mosso nelle ultime 12 ore" : "mosso nelle ultime 24 ore",
                                                                  f == "12h" ? "moved in the last 12 hours" : "moved in the last 24 hours"))
        return Text("\(segno) \(Text(ore).foregroundStyle(ColoreProgetto.parola("chiuso")))")
    }


    @MainActor static func frase(_ m: MovimentoProgetto, _ dati: ProgettiDati) -> String? {
        guard let f = m.finestra else { return nil }
        let testa: String
        switch f {
        case "12h": testa = dati.t("mosso_12_testa", L.l("Mosso nelle ultime 12 ore", "Moved in the last 12 hours"))
        case "24h": testa = dati.t("mosso_24_testa", L.l("Mosso nelle ultime 24 ore", "Moved in the last 24 hours"))
        default: testa = dati.t("mosso_no", L.l("Nessun movimento nelle ultime 24 ore", "No movement in the last 24 hours"))
        }
        return ([testa] + [m.cosa, m.quando].compactMap { $0?.isEmpty == false ? $0 : nil }).joined(separator: " · ")
    }


    @MainActor static func aiuto(_ m: MovimentoProgetto?, _ dati: ProgettiDati) -> String? {
        guard let m, let f = m.finestra, f != "no" else { return nil }
        let cosa = [m.tipo, m.cosa].compactMap { $0?.isEmpty == false ? $0 : nil }.joined(separator: " · ")
        if let n = m.da_ore {

            if n < 1 {
                return dati.t("mosso_aiuto_ora", L.l("Si è mosso meno di un'ora fa · {cosa}", "It moved less than an hour ago · {cosa}"),
                              ["cosa": cosa])
            }
            if Int(n.rounded()) == 1 {
                return dati.t("mosso_aiuto_uno", L.l("Si è mosso un'ora fa · {cosa}", "It moved an hour ago · {cosa}"), ["cosa": cosa])
            }
            return dati.t("mosso_aiuto", L.l("Si è mosso {ore} ore fa · {cosa}", "It moved {ore} hours ago · {cosa}"),
                          ["ore": Self.ore(n), "cosa": cosa])
        }
        return frase(m, dati)
    }


    @MainActor static func fermoSu(_ s: SuChiProgetto?, _ dati: ProgettiDati) -> String? {
        guard let s, let chi = s.chi else { return nil }
        let su: String
        switch chi {
        case "te": su = dati.t("su_chi_te", L.l("su di te", "on you"))
        case "stakeholder": su = dati.t("su_chi_stakeholder", L.l("su {ruolo}", "on {ruolo}"), ["ruolo": s.ruolo ?? ""])
        case "altri": su = s.ruolo.map { dati.t("su_chi_stakeholder", L.l("su {ruolo}", "on {ruolo}"), ["ruolo": $0]) }
            ?? dati.t("su_chi_altri", L.l("su altri", "on others"))
        case "lavoro": su = dati.t("su_chi_lavoro", L.l("sul lavoro da fare", "on the work to do"))
        default:
            let nessuno = dati.t("su_chi_nessuno", L.l("nessuno ha la prossima mossa", "nobody has the next move"))
            guard let dal = s.dal, !dal.isEmpty else {
                return dati.t("fermo_nessuno_senza_data", L.l("Fermo · {nessuno}", "Stalled · {nessuno}"), ["nessuno": nessuno])
            }
            return dati.t("fermo_nessuno", L.l("Fermo dal {dal} · {nessuno}", "Stalled since {dal} · {nessuno}"),
                          ["dal": dal, "nessuno": nessuno])
        }
        guard let dal = s.dal, !dal.isEmpty else {
            return dati.t("fermo_su_senza_data", L.l("Fermo {su}", "Stalled {su}"), ["su": su])
        }
        return dati.t("fermo_su", L.l("Fermo {su} dal {dal}", "Stalled {su} since {dal}"), ["su": su, "dal": dal])
    }


    static func prossimaTappa(_ c: CamminoProgetto?) -> String? {
        guard let c, !c.tappe.isEmpty else { return nil }
        let t = c.tappe[c.indiceOggi...].first { !$0.presa } ?? c.tappe.first { !$0.presa }
        guard let nome = t?.nome, !nome.isEmpty else { return nil }
        return nome
    }


    static func ore(_ n: Double) -> String { "\(Int(n.rounded()))" }
}




@MainActor enum PercheRicercaProgetti {
    private static var ultimo: (testo: String, versione: Int, perId: [String: String]) = ("", -1, [:])

    static func perId(_ testo: String) -> [String: String] {
        let t = testo.trimmingCharacters(in: .whitespaces)
        guard !t.isEmpty else { return [:] }

        let v = RicercaProgetti.segno.versione
        if ultimo.testo == t, ultimo.versione == v { return ultimo.perId }
        var out: [String: String] = [:]
        for r in RicercaProgetti.cerca(t) where !r.frase.isEmpty { out[r.id] = r.frase }
        ultimo = (t, v, out)
        return out
    }
}



struct RiquadroChiusura: View {
    let chiusura: TestataProgetto.Chiusura
    let testata: TestataProgetto
    let id: String
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let proposta = chiusura.proposta ?? dati.chiusura(id)?.proposta
        let segnali = chiusura.segnali ?? dati.chiusura(id)?.segnali ?? []
        let parole = segnali.compactMap(\.prova).filter { $0.contains("«") }
        VStack(alignment: .leading, spacing: 8) {
            Text("\(Text(chiusura.titolo).fontWeight(.semibold))\(chiusura.testo.isEmpty ? "" : " · " + chiusura.testo)")
                .font(Testo.secondario)
                .fixedSize(horizontal: false, vertical: true)
            if let a = proposta?.superato_da {
                FiguraAssorbe(nome: testata.nome, percentuale: testata.percentuale.valore, arrivo: a)
            } else if let s = proposta?.superato_testo, !s.isEmpty {

                Text(dati.t("va_in_freccia", L.l("→ va in «{nome}»", "→ goes to “{nome}”"), ["nome": s]))
                    .font(Testo.secondario).foregroundStyle(ColoreProgetto.parola("corso"))
            }
            if !parole.isEmpty {
                DisclosureGroup(dati.t("le_tue_parole", L.l("Le tue parole", "Your words"))) {
                    VStack(alignment: .leading, spacing: 4) {
                        ForEach(Array(parole.enumerated()), id: \.offset) { _, p in
                            Text(p).font(Testo.secondario).italic().fixedSize(horizontal: false, vertical: true)
                        }
                    }
                    .padding(.top, 4)
                }
                .font(Testo.secondario)
            }
            if testata.stato.chiave != "chiuso" && dati.scrivibile {
                HStack(spacing: 6) {
                    Button {
                        dati.foglio = .chiudi(id)
                    } label: {
                        Text(dati.t("gesto_chiudi", L.l("✖ Chiudi…", "✖ Close…"))).foregroundStyle(ColoreProgetto.ics)
                    }
                    Button(dati.t("resta_aperto", L.l("Resta aperto", "Keep open"))) { Task { await dati.tieni(id, store) } }
                        .help(dati.t("resta_aperto_aiuto", L.l("I segnali di oggi non lo ripropongono; un fatto nuovo sì.",
                                                               "Today's signals won't propose it again; a new fact will.")))
                }
                .controlSize(.small)
                .disabled(dati.inScrittura)
            }
            if let n = chiusura.nota { Text(n).font(Testo.secondario).foregroundStyle(.secondary) }
        }
        .padding(10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: Raggio.piccolo).fill(Superficie.riquadro))
    }
}



struct BottoneLink: View {
    let link: TestataProgetto.Link
    @Environment(Store.self) private var store

    var body: some View {
        Button {
            ApriLink.apri(link.dove, store)
        } label: {
            HStack(spacing: 6) {
                Text(link.etichetta).fontWeight(.semibold)
                Text(link.titolo).lineLimit(1).truncationMode(.middle)
            }
            .font(Testo.secondario)
            .frame(maxWidth: 320, alignment: .leading)
        }
        .buttonStyle(.bordered)
        .controlSize(.small)
        .help(link.dove)
    }
}

enum ApriLink {
    @MainActor static func apri(_ dove: String, _ store: Store) {
        guard !store.modoIstantanea else { return }
        if dove.hasPrefix("http://") || dove.hasPrefix("https://"), let u = URL(string: dove) {
            NSWorkspace.shared.open(u)
        } else if dove.hasPrefix("/") || dove.hasPrefix("~/") {
            NSWorkspace.shared.open(URL(fileURLWithPath: (dove as NSString).expandingTildeInPath))
        }
    }



    @MainActor static func riunione(_ conversazione: String, _ store: Store) {
        guard !store.modoIstantanea, conversazione.hasPrefix("c:") else { return }
        store.vaiA(.plaud)
        ZonaRegistrazioni.apri(conversazione, fra: [conversazione], store)
    }


    static func apribile(_ dove: String?) -> Bool {
        guard let d = dove else { return false }
        return d.hasPrefix("http://") || d.hasPrefix("https://") || d.hasPrefix("/") || d.hasPrefix("~/")
    }
}




struct PassiFase: View {
    let fase: TestataProgetto.Fase

    var body: some View {
        ViewThatFits(in: .horizontal) {
            fila(fase.passi)
            if let c = fase.passi_corti, c.count == fase.passi.count { fila(c) }
            compatta
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(fase.parola)
    }

    private func fila(_ passi: [String]) -> some View {
        HStack(spacing: 3) {
            ForEach(Array(passi.enumerated()), id: \.offset) { i, p in
                Text(p)
                    .font(Testo.secondario)
                    .lineLimit(1)
                    .fixedSize()
                    .padding(.horizontal, 5).padding(.vertical, 3)
                    .frame(maxWidth: .infinity)
                    .foregroundStyle(colore(i, testo: true))
                    .background(RoundedRectangle(cornerRadius: 4).fill(colore(i, testo: false)))
                    .help(fase.passi[i])
            }
        }
    }

    private var compatta: some View {
        HStack(spacing: 6) {
            PalliniFase(fase: fase)
            Text(fase.parola).font(Testo.secondario).fontWeight(.semibold).foregroundStyle(ColoreProgetto.parola("corso")).fixedSize()
        }
    }

    private func colore(_ i: Int, testo: Bool) -> Color {
        if testo { return i == fase.indice ? Color.white : (i < fase.indice ? Color.primary : Color.secondary) }
        return i == fase.indice ? ColoreProgetto.corso : (i < fase.indice ? Superficie.riquadroPremuto : Superficie.riquadro)
    }
}



struct TappeComeBarre: View {
    let segmenti: [SegmentoTappa]
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let massimo = max(segmenti.map(\.peso).max() ?? 1, 0.1)
        VStack(alignment: .leading, spacing: 4) {
            ForEach(Array(segmenti.enumerated()), id: \.offset) { _, s in
                HStack(spacing: 8) {
                    Text(s.titolo ?? "").font(Testo.secondario).lineLimit(1).truncationMode(.tail)
                        .frame(width: 170, alignment: .leading)
                        .help(s.titolo ?? "")
                    GeometryReader { g in
                        let w = g.size.width * CGFloat(max(s.peso, 0.1) / massimo)
                        ZStack(alignment: .leading) {
                            if s.tipo == "da_misurare" {
                                RoundedRectangle(cornerRadius: 2)
                                    .strokeBorder(Color.secondary.opacity(0.35), style: StrokeStyle(lineWidth: 1, dash: [3, 2]))
                                    .frame(width: w)
                            } else {
                                RoundedRectangle(cornerRadius: 2).fill(Superficie.traccia).frame(width: w)
                                RoundedRectangle(cornerRadius: 2)
                                    .fill(s.tipo == "dichiarata" || s.tipo == "analisi" ? ColoreProgetto.dichiarata : ColoreProgetto.fatto)
                                    .frame(width: w * CGFloat(min(max(s.quota, 0), 1)))
                            }
                        }
                    }
                    .frame(height: 8)
                    Text(parolaQuota(s)).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1).fixedSize()
                        .frame(minWidth: 60, alignment: .leading)
                }
            }
        }
        .accessibilityElement(children: .combine)
    }

    func parolaQuota(_ s: SegmentoTappa) -> String {
        if s.tipo == "da_misurare" { return dati.t("da_misurare", L.l("da misurare", "not measured yet")) }
        if s.quota >= 1 { return dati.t("tappa_fatta", L.l("fatta", "done")) }
        if s.quota > 0 { return dati.t("tappa_meta", L.l("a metà", "halfway")) }
        return dati.t("tappa_da_fare", L.l("da fare", "to do"))
    }
}



struct SchedaInteraProgetto: View {
    let id: String
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let scheda = dati.schede[id]
        let testata = scheda?.testata ?? dati.riga(id)?.testata
        VStack(spacing: 0) {
            BricioleScheda(id: id, testata: testata, lettoAlle: scheda?.letto_alle ?? dati.lettoAlle ?? dati.elenco?.letto_alle)
                .padding(.horizontal, Spazio.margine).padding(.vertical, 8)
            Divider()
            ScrollView {
                VStack(alignment: .leading, spacing: Spazio.griglia) {
                    if let testata {
                        TestataVista(testata: testata, id: id, lettoAlle: scheda?.letto_alle ?? dati.lettoAlle ?? dati.elenco?.letto_alle, larga: true)
                            .padding(14)
                            .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
                            .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))
                    }
                    if let e = dati.erroreScheda, scheda == nil {
                        Text(e).foregroundStyle(.secondary)
                    }
                    if let s = scheda {
                        linguette(s, testata)
                    }
                }
                .frame(maxWidth: 1100, alignment: .leading)
                .padding(Spazio.margine)
                .frame(maxWidth: .infinity, alignment: .leading)
            }

            .modifier(MenuPrioritaSopra())
        }
    }


    private func elencoLinguette(_ s: SchedaProgetto) -> [(String, String)] {
        let sezioni = s.sezioni ?? []
        var out = sezioni.enumerated().map { ("\($0.offset)", $0.element.titolo) }
        var nuove: [(String, String)] = []

        let n = s.task?.conti?.aperte ?? s.task?.aperte?.count
        nuove.append(("task", dati.t("sez_task", L.l("Task", "Tasks")) + (n.map { " \($0)" } ?? "")))
        nuove.append(("storia", dati.t("sez_storia", L.l("Storia", "History"))))

        let dopo = (sezioni.firstIndex { $0.titolo == dati.t("sez_tappe", L.l("Tappe", "Steps")) }
            ?? sezioni.firstIndex { $0.titolo == dati.t("sez_panoramica", L.l("Panoramica", "Overview")) } ?? 0) + 1
        out.insert(contentsOf: nuove, at: min(dopo, out.count))
        return out
    }

    @ViewBuilder private func linguette(_ s: SchedaProgetto, _ testata: TestataProgetto?) -> some View {
        let tutte = elencoLinguette(s)
        let voluta = dati.linguette[id] ?? "0"
        let scelta = tutte.contains { $0.0 == voluta } ? voluta : (tutte.first?.0 ?? "0")


        FilaLinguette(voci: tutte.map { (id: $0.0, testo: $0.1) }, scelta: scelta) { dati.linguette[id] = $0 }
        switch scelta {
        case "task":
            LinguettaTask(id: id, nome: testata?.nome ?? "", task: s.task)
        case "storia":
            LinguettaStoria(storia: s.storia)
        default:
            if let k = Int(scelta), let sezioni = s.sezioni, k < sezioni.count {
                if let g = sezioni[k].grafo {
                    ProgettiDentro(id: id, grafo: g, carte: sezioni[k].carte)
                } else {


                    let restano = sezioni[k].carte.filter { $0.in_testata == nil }
                    if restano.isEmpty {


                        Text(dati.t("panoramica_in_alto", L.l("Scopo, obiettivo, che cosa esce e quando è chiuso stanno in alto.",
                                                              "Purpose, goal, what comes out and when it is closed are at the top.")))
                            .font(Testo.secondario).foregroundStyle(.secondary)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    } else {
                        CarteSezione(carte: restano)
                    }
                }
            }
        }
    }
}




struct FilaLinguette: View {
    let voci: [(id: String, testo: String)]
    let scelta: String
    let scegli: (String) -> Void

    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(alignment: .bottom, spacing: 20) {
                ForEach(voci, id: \.id) { v in
                    let su = v.id == scelta
                    Button {
                        scegli(v.id)
                    } label: {
                        VStack(spacing: 5) {
                            Text(v.testo).font(Testo.corpo.weight(su ? .semibold : .regular))
                                .foregroundStyle(su ? Color.primary : Color.secondary)
                                .fixedSize()
                            Rectangle().fill(su ? Color.accentColor : Color.clear).frame(height: 2)
                        }
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityAddTraits(su ? [.isButton, .isSelected] : .isButton)
                }
            }
            .padding(.top, 2)
        }
        .scrollBounceBehavior(.basedOnSize, axes: .horizontal)
        .overlay(alignment: .bottom) { Rectangle().fill(Superficie.bordo).frame(height: 1) }
    }
}






struct ProgettiDentro: View {
    let id: String
    let grafo: GrafoProgramma
    let carte: [CartaScheda]
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let figli = dati.riga(id)?.figli ?? []
        let ordine = Dictionary(figli.enumerated().map { ($0.element.id, $0.offset) }, uniquingKeysWith: { a, _ in a })
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 12) {
                Picker("", selection: Binding(get: { dati.formaDentro }, set: { dati.formaDentro = $0 })) {
                    Text(dati.t("forma_elenco", L.l("Elenco", "List"))).tag("elenco")
                    Text(dati.t("forma_sequenza", L.l("Prima e dopo", "Before and after"))).tag("sequenza")
                }
                .pickerStyle(.segmented).labelsHidden().fixedSize().controlSize(.small)

                if dati.formaDentro != "sequenza", !figli.isEmpty,
                   let o = dati.elenco?.ordini?.first(where: { $0.id == dati.ordineAVista }) {
                    Text(dati.t("ordine_menu", L.l("Ordine · {ordine}", "Order · {ordine}"), ["ordine": o.nome]))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                }
                Spacer(minLength: 0)
            }
            if dati.formaDentro == "sequenza" {
                FiguraProgramma(grafo: grafo, ordine: ordine)
            } else if !figli.isEmpty {
                ElencoFigli(figli: figli)
            } else {
                CarteSezione(carte: carte)
            }
        }
    }
}



struct ElencoFigli: View {
    let figli: [RigaProgetto]
    @State private var larghezza: CGFloat = 1000
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let menu = dati.menuPriorita
        let forma = FormaRiga.di(larghezza)
        LazyVStack(spacing: 0) {
            ForEach(Array(figli.enumerated()), id: \.element.id) { i, r in
                if i > 0 { Divider().padding(.leading, RigaProgettoVista.inizioTesto(0)) }
                RigaProgettoVista(riga: r, scelta: false, forma: forma, menuAperto: menu == r.id, altezza: 36, apreUnClic: true)
                    .equatable()
            }
        }
        .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))
        .onGeometryChange(for: CGFloat.self, of: { $0.size.width }) { larghezza = $0 }
    }
}


struct BricioleScheda: View {
    let id: String
    let testata: TestataProgetto?
    let lettoAlle: String?
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        HStack(spacing: 6) {
            if let task = dati.daAttivita {
                Button {
                    dati.daAttivita = nil
                    dati.intero = nil
                    Task { await store.apriTaskInAttivita(task) }
                } label: {
                    Label(dati.t("torna_attivita", L.l("Attività", "Tasks")), systemImage: "chevron.left")
                }
                .buttonStyle(.link)
                Text("·").foregroundStyle(.secondary)
            }
            Button {
                dati.daAttivita = nil
                dati.intero = nil
            } label: {

                Label(ritorno, systemImage: "chevron.left")
            }
            .buttonStyle(.link)
            ForEach(Array(dati.pila.dropLast().enumerated()), id: \.offset) { i, p in
                Text("›").foregroundStyle(.secondary)
                Button(nome(p)) { dati.pila = Array(dati.pila.prefix(i + 1)) }
                    .buttonStyle(.link)
            }
            Text("›").foregroundStyle(.secondary)
            Text(dati.pila.count > 1 ? (testata?.nome ?? "") : areaDi(id) ?? (testata?.nome ?? ""))
                .foregroundStyle(.secondary).lineLimit(1)
            Spacer()
            OraLetturaProgetti(lettoAlle: lettoAlle, inLettura: dati.schedaInLettura == id || dati.inLettura)
            Button(dati.t("rileggi", L.l("Rileggi", "Read again"))) {
                Task { await dati.rileggiTutto(store) }
            }
            .controlSize(.small)
            .disabled(dati.inLettura || dati.schedaInLettura == id || store.modoIstantanea)
        }
        .font(Testo.secondario)
    }

    private func nome(_ id: String) -> String {
        dati.schede[id]?.testata?.nome ?? dati.riga(id)?.nome ?? "…"
    }

    private var ritorno: String {
        switch dati.vista {
        case .avanzamento: dati.t("torna_progetti", L.l("Progetti", "Projects"))
        case .decidere: dati.t("torna_decidere", L.l("Da decidere", "To decide"))
        case .collegare: dati.t("torna_collegare", L.l("Da collegare", "To link"))
        }
    }

    private func areaDi(_ id: String) -> String? {
        dati.elenco?.aree?.first { $0.progetti.contains { $0.id == id } }?.nome
    }
}


struct CarteSezione: View {
    let carte: [CartaScheda]

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            ForEach(Array(file.enumerated()), id: \.offset) { _, fila in
                HStack(alignment: .top, spacing: 12) {
                    ForEach(fila) { c in CartaVista(carta: c).frame(maxWidth: .infinity, alignment: .topLeading) }
                    if fila.count == 1 && fila[0].larga != true { Color.clear.frame(maxWidth: .infinity, maxHeight: 1) }
                }
            }
        }
    }

    private var file: [[CartaScheda]] {
        var out: [[CartaScheda]] = []
        var coppia: [CartaScheda] = []
        for c in carte {
            if c.larga == true {
                if !coppia.isEmpty { out.append(coppia); coppia = [] }
                out.append([c])
            } else {
                coppia.append(c)
                if coppia.count == 2 { out.append(coppia); coppia = [] }
            }
        }
        if !coppia.isEmpty { out.append(coppia) }
        return out
    }
}

struct CartaVista: View {
    let carta: CartaScheda
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .firstTextBaseline, spacing: 6) {


                Text(carta.titolo).font(Testo.titoloGruppo)
                    .help([carta.nota, carta.da_rileggere == true ? dati.t("da_rileggere", L.l("da rileggere", "to read again")) : nil]
                        .compactMap { $0 }.joined(separator: " · "))
                Spacer(minLength: 4)

                if let g = carta.gruppoAggiungi, g != .task, let id = dati.intero ?? dati.scelto, dati.scrivibile {
                    Button {
                        dati.foglio = .aggiungi(id, gruppo: g.rawValue)
                    } label: {
                        Image(systemName: "plus")
                    }
                    .buttonStyle(.borderless)
                    .help(dati.t("gesto_aggiungi_aiuto", L.l("Aggiunge a questo progetto task senza progetto, sessioni, pagine, cartelle e repo.",
                                                            "Adds tasks without a project, sessions, pages, folders and repos to this project.")))
                }
            }

            FiguraCarta(carta: carta)

            if carta.righe.count >= 4 && carta.righe.allSatisfy({ $0.segno != nil }) {
                LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 6), count: 4), alignment: .leading, spacing: 6) {
                    ForEach(Array(carta.righe.enumerated()), id: \.offset) { _, r in
                        let si = r.segno == "si"
                        HStack(spacing: 5) {
                            Image(systemName: si ? "checkmark" : "circle").font(.caption2)
                            Text(r.testo).font(Testo.secondario).lineLimit(2)
                            Spacer(minLength: 0)
                        }
                        .foregroundStyle(si ? ColoreProgetto.parola("chiuso") : Color.secondary)
                        .padding(.horizontal, 8).padding(.vertical, 6)
                        .frame(maxWidth: .infinity, minHeight: 30, alignment: .leading)
                        .background(RoundedRectangle(cornerRadius: 5).fill(si ? ColoreProgetto.fatto.opacity(0.12) : Color.clear))
                        .overlay(RoundedRectangle(cornerRadius: 5).strokeBorder(Superficie.bordo))
                        .help([r.testo, r.nota ?? ""].filter { !$0.isEmpty }.joined(separator: " · "))
                    }
                }
            } else {
                VStack(alignment: .leading, spacing: 6) {
                    ForEach(Array(carta.righe.enumerated()), id: \.offset) { _, r in RigaSchedaVista(riga: r) }
                }
            }
        }
        .padding(12)
        .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))
    }
}

struct RigaSchedaVista: View {
    let riga: RigaScheda
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        if let peso = riga.peso, let q = riga.quota {
            tappa(peso: peso, quota: q)
        } else {
            normale
        }
    }



    private func tappa(peso: Double, quota: Double) -> some View {
        HStack(alignment: .center, spacing: 10) {
            VStack(alignment: .leading, spacing: 1) {
                Text(riga.testo).font(Testo.corpo).fixedSize(horizontal: false, vertical: true)
                if let n = riga.nota, !n.isEmpty { Text(n).font(Testo.secondario).foregroundStyle(.secondary) }
            }
            .frame(width: 230, alignment: .leading)
            HStack(spacing: 8) {
                BarraTappe(segmenti: [SegmentoTappa(peso: 1, quota: quota, tipo: riga.tipo ?? "dichiarata", esterna: false, titolo: riga.testo)],
                           altezza: 8)
                    .frame(width: CGFloat(min(max(peso, 0.5), 4)) * 70)
                Text(riga.stato ?? "").font(Testo.secondario).foregroundStyle(.secondary).fixedSize()
            }
            Spacer(minLength: 0)
        }
    }

    private var normale: some View {
        HStack(alignment: .firstTextBaseline, spacing: 6) {
            if let s = riga.segno {
                Image(systemName: s == "si" ? "checkmark.circle.fill" : "circle")
                    .foregroundStyle(s == "si" ? ColoreProgetto.fatto : Color.secondary)
                    .font(Testo.secondario)
            }
            VStack(alignment: .leading, spacing: 1) {
                testo
                if let n = riga.nota, !n.isEmpty {
                    Text(n).font(Testo.secondario)
                        .foregroundStyle(riga.colore.map { ColoreProgetto.attesa($0) } ?? Color.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            if let q = riga.quota {
                HStack(spacing: 6) {
                    BarraTappe(segmenti: [SegmentoTappa(peso: 1, quota: q, tipo: riga.tipo ?? "figlio", esterna: false, titolo: riga.stato)],
                               altezza: 6)
                        .frame(width: 70)
                    Text(riga.valore.map { "\($0)%" } ?? riga.stato ?? "")
                        .font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary)
                        .frame(width: 52, alignment: .trailing)
                }
            }
        }

        .contextMenu {


            if let k = riga.lega, let id = dati.intero {
                Button(dati.t("e_di_questo", L.l("È di questo progetto", "Part of this project"))) {
                    Task { await dati.gesto(["lega", id, k], store) }
                }
            }
            if let k = riga.slega, let id = dati.intero {
                Button(dati.t("non_di_questo", L.l("Non è di questo progetto", "Not part of this project"))) {
                    Task { await dati.gesto(["slega", id, k], store) }
                }
            }
        }
    }

    @ViewBuilder private var testo: some View {
        let t = Text(riga.testo).font(Testo.corpo).italic(riga.citazione == true)
        if let a = riga.apre {
            Button { dati.apriIntera(a, store) } label: { t.underline() }
                .buttonStyle(.plain)
                .foregroundStyle(Color.accentColor)
        } else if let c = riga.audio {


            Button { ApriLink.riunione(c, store) } label: { t }
                .buttonStyle(.plain)
                .foregroundStyle(Color.accentColor)
                .help(dati.t("apri_riunione_aiuto", L.l("Apre la riunione nella zona Audio", "Opens the meeting in the Audio area")))
        } else if let l = riga.link, ApriLink.apribile(l) {

            Button { ApriLink.apri(l, store) } label: { t }
                .buttonStyle(.plain)
                .foregroundStyle(Color.accentColor)
                .help(l)
        } else {
            t.fixedSize(horizontal: false, vertical: true)
        }
    }
}
