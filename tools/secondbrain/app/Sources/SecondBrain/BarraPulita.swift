import SwiftUI












extension Store {
    /// the whole system alert banners only in Overview; in the other pages they live in the bar sign (`Fasce.Quali`).
    /// (Data section) Overview now lives inside «Data», so this also holds there on its Overview sheet.
    var avvisiInteri: Bool {
        avvisiInteriDalRegistro ?? (sezione == .panoramica || (sezione == .dati && tabDati == .panoramica))
    }

    /// (Data section) Go to a section: if it is one of the six engine views, open «Data» on its sheet, so the shortcuts
    /// and the cross-links of before reach the same content. The others stay top-level.
    func vaiA(_ s: Sezione) {
        if Sezione.motore.contains(s) {
            tabDati = s
            sezione = .dati
        } else {
            sezione = s
        }
    }

    /// (Data section) how many things need a look in an engine sheet, same logic as the old `VoceBarra`: live sources not
    /// in order, steps in error, the red rows of «To fix». The other sheets do not count.
    func conteggioMotore(_ s: Sezione) -> Int {
        guard let st = stato else { return 0 }
        switch s {
        case .fonti:
            return st.fonti.filter {
                ["a_mano", "da_sole", "inventari"].contains($0.gruppo) && ["attenzione", "errore"].contains($0.salute)
            }.count
        case .pipeline:
            return st.stadi.filter { $0.salute == "errore" }.count
        case .panoramica:




            if let n = st.conti_trust?.valore?.scheda { return n }
            return st.righeDatiDaSistemare.filter { $0.livello == "errore" }.count
        default:
            return 0
        }
    }




    func aiutoFoglietto(_ s: Sezione) -> String {
        guard s == .panoramica, conteggioMotore(s) > 0,
              let a = stato?.conti_trust?.valore?.scheda_aiuto, !a.isEmpty else { return s.aiuto }
        return s.aiuto.isEmpty ? a : "\(s.aiuto) \(a)"
    }

    /// (Data section) the badge of «Data»: the sum of what needs a look in the six sheets, so the «there is something in
    /// the data» signal stays in the bar at the top level.
    var conteggioDati: Int { Sezione.motore.reduce(0) { $0 + conteggioMotore($1) } }







    static let pagineColDettaglio: Set<Sezione> = [.panoramica, .fonti, .pipeline]


    var paginaAVista: Sezione { sezione == .dati ? tabDati : sezione }


    var ricercaAVista: Bool { stato != nil && !ricerca.trimmingCharacters(in: .whitespaces).isEmpty }



    var paginaUsaDettaglio: Bool { ricercaAVista || Store.pagineColDettaglio.contains(paginaAVista) }



    var dettaglioAVista: Bool { ispettore && paginaUsaDettaglio }



    var aiutoDettaglioSpento: String { ParoleCornice.frase("avvisi", "dettaglio_spento_aiuto") ?? "" }
}


extension Store: PannelloDerivato {}




enum ParoleCornice {
    nonisolated(unsafe) static var parole: ParoleApp?


    static func frase(_ dizionario: String, _ chiave: String) -> String? {
        parole?.dizionari[dizionario]?[chiave].flatMap { $0.isEmpty ? nil : $0 }
    }


    static func sezione(_ s: Sezione, _ campo: String) -> String? {
        parole?.sezioni[s.rawValue]?[campo].flatMap { $0.isEmpty ? nil : $0 }
    }
}



struct MenuRun: View {
    @Environment(Store.self) private var store

    var body: some View {
        if store.runVivo != nil {
            PulsantiRun()
        } else {
            Menu {
                VociMenuRun()
            } label: {

                Label(ParoleBarra.nomePrincipale(store.stato), systemImage: Simbolo.fullRun)
            } primaryAction: {
                ParoleBarra.apriPrincipale(store)
            }
            .labelStyle(.titleAndIcon)
            .fixedSize()
            .disabled(store.occupato)


            .help(store.occupato ? (store.daCache ? L.l("Controllo cosa gira, un momento.", "Checking what's running, one moment.")
                                                  : store.stato?.azioni.perche ?? L.l("Un run alla volta.", "One run at a time."))
                                 : ParoleBarra.aiutoRun(store.stato))
        }
    }
}


struct VoceMenuRun: Identifiable {
    enum Gesto { case full, voce(VoceMenu), completa }
    let id: String
    let nome: String
    let frase: String
    let gesto: Gesto
}




struct VociMenuRun: View {
    @Environment(Store.self) private var store

    var body: some View {
        let (sopra, sotto) = ParoleBarra.vociMenu(store.stato, store)
        ForEach(sopra) { voce(for: $0) }

        if !sotto.isEmpty {
            Divider()
            ForEach(sotto) { voce(for: $0) }
        }
    }

    private func voce(for v: VoceMenuRun) -> some View {
        Button {
            switch v.gesto {
            case .full: store.foglio = .fullRun
            case .voce(let m): store.apri(m)
            case .completa: store.apriSpesa()
            }
        } label: {
            Text(v.nome)
            if !v.frase.isEmpty { Text(v.frase) }
        }
    }
}


enum ParoleBarra {

    static func nomeFull(_ stato: Stato?) -> String {

        stato?.azioni.menu.first { $0.id == "full" }?.nome.nonVuoto ?? "Full run free"
    }



    static func nomePrincipale(_ stato: Stato?) -> String {
        stato?.azioni.vocePrincipale?.nome.nonVuoto ?? nomeFull(stato)
    }


    @MainActor static func apriPrincipale(_ store: Store) {
        if let p = store.stato?.azioni.vocePrincipale { store.apri(p) } else { store.foglio = .fullRun }
    }



    static func altreVoci(_ stato: Stato?) -> [VoceMenu] {
        guard let az = stato?.azioni else { return [] }
        let tolte: Set<String> = az.vocePrincipale.map { [$0.id, "full_completa"] } ?? ["full", "full_completa"]
        return az.vociVisibili.filter { !tolte.contains($0.id) }
    }


    static func nomeCompleta(_ stato: Stato?) -> String {
        stato?.azioni.menu.first { $0.id == "full_completa" }?.nome.nonVuoto ?? L.l("Full run completa", "Complete full run")
    }




    static func aiutoRun(_ stato: Stato?) -> String {
        var frase = (stato?.azioni.vocePrincipale ?? stato?.azioni.menu.first { $0.id == "full" })?.frase.nonVuoto
            ?? fraseFull
        while frase.hasSuffix(".") { frase.removeLast() }


        if stato?.azioni.runUnico == true { return "\(frase) (⇧⌘R)." }
        return L.l("\(frase) (⇧⌘R). Dalla freccia gli altri run e la \(nomeCompleta(stato)).",
                   "\(frase) (⇧⌘R). The arrow has the other runs and the \(nomeCompleta(stato)).")
    }


    static var fraseFull: String {
        L.l("Scarica tutte le fonti e poi rilegge e aggiorna, senza spesa",
            "Downloads all the sources and then re-reads and updates, at no cost")
    }


    @MainActor static func vociMenu(_ stato: Stato?, _ store: Store) -> ([VoceMenuRun], [VoceMenuRun]) {
        let altri = altreVoci(stato)
        var sopra: [VoceMenuRun]
        if let p = stato?.azioni.vocePrincipale {

            sopra = [VoceMenuRun(id: p.id, nome: "\(nomePrincipale(stato))…", frase: p.frase, gesto: .voce(p))]
        } else {
            let full = stato?.azioni.menu.first { $0.id == "full" }
            sopra = [VoceMenuRun(id: "full", nome: "\(nomeFull(stato))…",
                                 frase: full?.frase ?? "\(fraseFull).",
                                 gesto: .full)]
        }
        sopra += altri.filter { !$0.spesa }.map { VoceMenuRun(id: $0.id, nome: "\($0.nome)…", frase: $0.frase, gesto: .voce($0)) }
        var sotto = altri.filter(\.spesa).map { VoceMenuRun(id: $0.id, nome: "\($0.nome)…", frase: $0.frase, gesto: .voce($0)) }


        if let stato, !stato.azioni.runUnico {
            let (nome, frase) = completa(stato, store)
            sotto.append(VoceMenuRun(id: "full_completa", nome: nome, frase: frase, gesto: .completa))
        }
        return (sopra, sotto)
    }




    @MainActor static func completa(_ stato: Stato, _ store: Store) -> (String, String) {
        let stima = store.stima?.totale.map {
            stato.c("aiuto_bottone_stima", ["cifra": stato.c("cifra", ["n": Cifre.conPunti($0)])])
        } ?? ""
        guard let voce = stato.azioni.menu.first(where: { $0.id == "full_completa" }), !voce.nome.isEmpty else {
            return ("\(stato.c("bottone"))…", [stato.c("aiuto_bottone"), stima].filter { !$0.isEmpty }.joined(separator: " "))
        }
        return ("\(voce.nome)…", [voce.frase, stima].filter { !$0.isEmpty }.joined(separator: " "))
    }



    static func avvisi(_ n: Int, _ frase: String) -> String {

        let clic = n == 1 ? L.l("Clic per vederlo.", "Click to see it.") : L.l("Clic per vederli.", "Click to see them.")
        return [etichettaAvvisi(n, frase), clic].joined(separator: " ")
    }



    static func etichettaAvvisi(_ n: Int, _ frase: String) -> String {
        let prima = primaFrase(frase)
        let conto = n == 1 ? L.l("1 avviso.", "1 alert.") : L.l("\(n) avvisi.", "\(n) alerts.")
        return prima.isEmpty ? conto : "\(conto) \(prima)"
    }


    static func primaFrase(_ testo: String) -> String {
        let t = testo.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !t.isEmpty else { return "" }
        let prima = t.range(of: ". ").map { String(t[..<$0.lowerBound]) } ?? t
        return prima.hasSuffix(".") ? prima : prima + "."
    }
}

extension String {

    var nonVuoto: String? { isEmpty ? nil : self }
}





struct SegnoAvvisi: View {
    @Environment(Store.self) private var store

    @AppStorage("lavoriNascosti") private var nascosti = ""
    @State private var aperto = false

    var body: some View {
        if !store.avvisiInteri, let stato = store.stato {

            let avvisi = store.avvisiDelSegno(stato)
                ?? Fasce.avvisi(stato, store, nascoste: Set(nascosti.split(separator: "\n").map(String.init)))
            if let peggiore = Salute.peggiore(avvisi.map(\.salute)),
               let primo = avvisi.first(where: { $0.salute == peggiore }) {
                let corto = avvisi.count == 1 ? primo.corto : nil
                Button { if !store.segnoApreLaPagina() { aperto.toggle() } } label: {
                    HStack(spacing: 5) {
                        Image(systemName: peggiore.simbolo).foregroundStyle(peggiore.colore)


                        Text(corto ?? "\(avvisi.count)").monospacedDigit().foregroundStyle(.primary)
                    }
                    .font(.callout.weight(.semibold))
                    .lineLimit(1)
                    .padding(.horizontal, 8)
                    .padding(.vertical, 3)
                    .background(peggiore.colore.opacity(0.14), in: Capsule())
                }
                .buttonStyle(.plain)

                .fixedSize()
                .help(ParoleBarra.avvisi(avvisi.count, primo.frase))
                .accessibilityLabel(ParoleBarra.etichettaAvvisi(avvisi.count, primo.frase))
                .popover(isPresented: $aperto, arrowEdge: .bottom) {
                    ElencoAvvisi(stato: stato)
                        .environment(store)
                }


                .onChange(of: store.sezione) { aperto = false }
            }
        }
    }
}


struct ElencoAvvisi: View {
    let stato: Stato

    var body: some View {





        VStack(alignment: .leading, spacing: Spazio.interno) {
            Fasce(stato: stato, quali: .segno, pulsantiSotto: true)
            Separatore()
            RimandoImpostazioni(testo: L.l("Impostazioni degli avvisi", "Notification settings"), sezione: Store.schedaAvvisi)
        }
        .padding(14)
        .frame(width: 560)
    }
}

extension Salute {

    static func peggiore(_ elenco: [Salute]) -> Salute? {
        let ordine: [Salute] = [.errore, .attenzione, .inCorso, .neutra, .ok]
        return ordine.first { elenco.contains($0) }
    }
}





struct BarraFinta: View {
    @Environment(Store.self) private var store

    var body: some View {
        HStack(spacing: Spazio.griglia) {


            Color.clear.frame(width: 200, height: 1)
            Spacer()
            HStack(spacing: Spazio.fratelli) {
                Capsula().fixedSize()
                SegnoAvvisi()
            }
            Spacer()
            MenuRun()
            Image(systemName: Simbolo.ispettore).foregroundStyle(.secondary)

            PulsanteCompleta()
        }
        .padding(.horizontal, Spazio.margine)
        .padding(.vertical, 10)
        .background(Superficie.pagina)
    }
}



struct ApertoNellaPagina: View {
    @Environment(Store.self) private var store

    var body: some View {
        let env = ProcessInfo.processInfo.environment
        if env["SB_MENU_RUN"] == "1" {
            VStack(alignment: .leading, spacing: 0) {
                MenuDisegnato()
            }
            .frame(width: 360, alignment: .leading)
            .padding(.vertical, 6)
            .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 8, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 8, style: .continuous).strokeBorder(Superficie.separatore))
            .shadow(color: .black.opacity(0.18), radius: 12, y: 4)
            .frame(maxWidth: .infinity, alignment: .trailing)


            .padding(.trailing, store.stato?.azioni.runUnico == true ? destraMenuRunUnico : destraMenuDisegnato)
            .padding(.top, 2)
        } else if env["SB_AVVISI_APERTI"] == "1", let stato = store.stato {
            ElencoAvvisi(stato: stato)
                .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous).strokeBorder(Superficie.separatore))
                .shadow(color: .black.opacity(0.18), radius: 12, y: 4)
                .frame(maxWidth: .infinity, alignment: .center)
                .padding(.top, 2)
        }
    }
}




private let destraMenuDisegnato: CGFloat = 161


private let destraMenuRunUnico: CGFloat = 55


private struct MenuDisegnato: View {
    @Environment(Store.self) private var store

    var body: some View {
        let (sopra, sotto) = ParoleBarra.vociMenu(store.stato, store)
        ForEach(sopra) { voce($0.nome, $0.frase) }


        if !sotto.isEmpty {
            Rectangle().fill(Color.primary.opacity(0.15)).frame(height: 1).padding(.vertical, 4).padding(.horizontal, 10)
            ForEach(sotto) { voce($0.nome, $0.frase) }
        }
    }

    private func voce(_ nome: String, _ frase: String) -> some View {
        VStack(alignment: .leading, spacing: 1) {
            Text(nome).font(.body)
            if !frase.isEmpty { Text(frase).font(.caption).foregroundStyle(.secondary).lineLimit(3) }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 4)
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}
