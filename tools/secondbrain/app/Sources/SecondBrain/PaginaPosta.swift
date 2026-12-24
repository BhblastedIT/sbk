import SwiftUI











struct PaginaPosta: View {
    let stato: Stato
    @Environment(Store.self) private var store

    var body: some View {
        PaginaScorrevole(stato: stato, titolo: store.posta?.t("titolo") ?? L.l("Posta", "Mail"),
                         sottotitolo: store.posta?.t("sottotitolo") ?? "") {
            if let p = store.posta {
                PillolePosta(posta: p)
                switch store.vistaPosta {
                case .dashboard: DashboardPosta(posta: p)
                case .arrivo: VistaArrivoPosta(posta: p)
                case .nuovi: VistaNuoviPosta(posta: p)
                case .mittenti: VistaMittentiPosta(posta: p)
                case .regole: VistaRegolePosta(posta: p)
                }
            } else if let e = store.errorePosta {

                RigaNonSiLegge(testo: L.l("Le regole delle caselle adesso non si leggono.",
                                          "The mailbox rules can't be read right now."))
                Text(e).font(Testo.secondario).foregroundStyle(.secondary)
            } else {
                ProgressView().frame(maxWidth: .infinity).scheda()
            }
        }

        .onAppear { if !store.modoIstantanea { store.vistaPosta = .dashboard } }

        .task {
            if !store.modoIstantanea {
                await store.caricaPosta()
                await store.caricaContoPosta()
            }
        }
    }
}




enum VistaPosta: String, CaseIterable, Identifiable {
    case dashboard, arrivo, nuovi, mittenti, regole
    var id: String { rawValue }


    init?(salto: String?) {
        guard let s = salto, let v = VistaPosta(rawValue: s) else { return nil }
        self = v
    }

    var simbolo: String {
        switch self {
        case .dashboard: "gauge.with.dots.needle.33percent"
        case .arrivo: "tray.full"
        case .nuovi: "person.badge.plus"
        case .mittenti: "person.2"
        case .regole: "checklist"
        }
    }
}



struct PillolePosta: View {
    let posta: Posta
    @Environment(Store.self) private var store

    var body: some View {
        RigaPillole(voci: VistaPosta.allCases.map { VocePillola(id: $0.rawValue, nome: nome($0), simbolo: $0.simbolo,
                                                                numero: numero($0)) },
                    scelta: Binding(get: { store.vistaPosta.rawValue },
                                    set: { store.vistaPosta = VistaPosta(rawValue: $0) ?? .dashboard }))
    }

    private func nome(_ v: VistaPosta) -> String {
        switch v {
        case .dashboard: posta.testi["pillola_dashboard"] ?? L.l("Dashboard", "Dashboard")
        case .arrivo: posta.testi["pillola_arrivo"] ?? L.l("In arrivo", "Inbox")
        case .nuovi: posta.testi["pillola_nuovi"] ?? L.l("Mittenti nuovi", "New senders")
        case .mittenti: posta.testi["pillola_mittenti"] ?? L.l("Mittenti", "Senders")
        case .regole: posta.testi["pillola_regole"] ?? L.l("Regole", "Rules")
        }
    }

    private func numero(_ v: VistaPosta) -> Int? {
        switch v {
        case .nuovi: return store.contoPosta?.nuovi.count
        case .regole: return posta.da_fare
        default: return nil
        }
    }
}



struct Posta: Codable, Hashable {
    let ok: Bool
    let verdetto: String
    let da_fare: Int
    let da_guardare: Int
    let caselle: [CasellaPosta]
    let categorie: [CategoriaPosta]
    let mittenti: [MittentePosta]
    let storia: [VocePosta]
    let testi: [String: String]


    let tono: String?
    let tessere: [DatiTessera]?




    func t(_ chiave: String) -> String { testi[chiave] ?? TestiMancanti.manca(chiave) }


    var tonoVerdetto: String {
        tono ?? (da_fare == 0 && da_guardare == 0 ? Tono.neutro.rawValue : Tono.attenzione.rawValue)
    }


    func mail(_ n: Int) -> String {
        if n == 1, let uno = testi["mail_1"] { return uno }
        if let molte = testi["mail_n"] { return molte.replacingOccurrences(of: "{n}", with: "\(n)") }
        return "\(n) mail"
    }
}

struct CasellaPosta: Codable, Hashable, Identifiable {
    let id: String
    let nome: String
    let allineata: Bool
    let da_scrivere: Int
    let da_togliere: Int
    let frase: String
    let per_categoria: [ContoCategoria]
}

struct ContoCategoria: Codable, Hashable {
    let categoria: String
    let mittenti: Int

    let mail_90gg: Int?
    let etichetta: String?
}

struct CategoriaPosta: Codable, Hashable, Identifiable {
    let id: String
    let nome: String
    let simbolo: String
    let colore: String
    let aiuto: String

    var tinta: Color {
        switch colore {
        case "blue": .blue
        case "teal": .teal
        case "orange": .orange
        case "green": .green
        case "pink": .pink
        case "red": .red
        case "indigo": .indigo
        case "purple": .purple
        case "brown": .brown
        default: .gray
        }
    }
}

struct MittentePosta: Codable, Hashable, Identifiable {
    let casella: String
    let mittente: String
    let categoria: String
    let mail_90gg: Int
    let spostabile: Bool
    let aiuto: String

    var id: String { casella + "|" + mittente }
}

struct VocePosta: Codable, Hashable {
    let quando: String
    let frase: String
}

struct EsitoPosta: Codable {
    let ok: Bool
    let frase: String
}


struct SpostamentoPosta: Identifiable {
    let mittente: MittentePosta
    let verso: CategoriaPosta
    var id: String { mittente.id + ">" + verso.id }
}






struct VerdettoPosta: View {
    let posta: Posta
    var righe: [RigaVerdetto] = []


    var tonoMinimo: String? = nil




    var arrivoNonLetto: Bool = false
    @Environment(Store.self) private var store
    @State private var conferma = false

    private var tono: String {
        if arrivoNonLetto { return Tono.attenzione.rawValue }
        if tonoMinimo == Tono.attenzione.rawValue, posta.tonoVerdetto == Tono.neutro.rawValue { return Tono.attenzione.rawValue }
        return posta.tonoVerdetto
    }

    var body: some View {
        VerdettoPagina(frase: arrivoNonLetto ? posta.t("conto_non_letto") : posta.verdetto, tono: tono,
                       righe: arrivoNonLetto ? [RigaVerdetto(testo: posta.verdetto)] + righe : righe) {
            HStack(spacing: Spazio.fratelli) {
                if store.postaInCorso || (arrivoNonLetto && store.contoInLettura) {
                    ProgressView().controlSize(.small).help(posta.t("aiuto_rotella"))
                }
                if arrivoNonLetto {
                    Button(posta.t("rileggi")) { Task { await store.caricaContoPosta(rileggi: true) } }
                        .disabled(store.contoInLettura || store.gestiSpentiNelBanco)
                        .help(posta.t("aiuto_rileggi"))
                }
                Button(posta.t("pulsante")) { conferma = true }
                    .buttonStyle(.borderedProminent)
                    .disabled(posta.da_fare == 0 || store.postaInCorso || store.gestiSpentiNelBanco)
                    .help(posta.t(posta.da_fare == 0 ? "aiuto_pulsante_fermo" : "aiuto_pulsante"))
            }
            .fixedSize()
        }
        .help(posta.t(arrivoNonLetto ? "aiuto_rileggi"
                      : posta.tonoVerdetto == Tono.neutro.rawValue ? "aiuto_icona_ok" : "aiuto_icona_da_fare"))
        .alert(posta.t("conferma_titolo"), isPresented: $conferma) {
            Button(posta.t("foglio_annulla"), role: .cancel) {}
                .keyboardShortcut(.defaultAction)
            Button(posta.t("pulsante")) { Task { await store.applicaPosta() } }
        } message: {
            Text(posta.t("conferma"))
        }
    }
}










struct VistaArrivoPosta: View {
    let posta: Posta
    @Environment(Store.self) private var store

    var body: some View {
        SchedaContoPosta(posta: posta) {
            if let s = store.contoPosta?.serie {
                VStack(alignment: .leading, spacing: 10) {
                    Text(posta.t("figura_tempo")).font(Testo.titoloGruppo)
                    FiguraTempoPosta(posta: posta, serie: s)
                }
                .scheda()
            }
        }
    }
}



struct VistaNuoviPosta: View {
    let posta: Posta
    @Environment(Store.self) private var store

    var body: some View {
        if let c = store.contoPosta {
            if c.nuovi.isEmpty {
                VStack(alignment: .leading, spacing: 10) {
                    TitoloGruppo(titolo: posta.t("nuovi"), conteggio: "0")
                        .help(posta.t("aiuto_nuovi"))
                    Text(posta.t("nessun_nuovo")).font(Testo.secondario).foregroundStyle(.secondary)
                }
            } else {
                ElencoNuovi(posta: posta, conto: c)
            }
        } else if store.contoInLettura {
            ProgressView().frame(maxWidth: .infinity).scheda()
        } else {
            RigaNonSiLegge(testo: posta.t("conto_non_letto"))
        }
    }
}






struct VistaMittentiPosta: View {
    let posta: Posta
    @Environment(Store.self) private var store
    @State private var categoria = BancoPosta.categoria ?? "tutte"

    var body: some View {
        let casella = store.postaCasella ?? posta.caselle.first?.id ?? ""
        VStack(alignment: .leading, spacing: Spazio.sezioni) {
            if let c = posta.caselle.first(where: { $0.id == casella }) {
                FiguraCategoriePosta(posta: posta, casella: c, categoria: $categoria)
            }
            ElencoMittenti(posta: posta, categoria: $categoria)
        }
    }
}



@MainActor
enum BancoPosta {
    static var categoria: String?
}



struct FiguraCategoriePosta: View {
    let posta: Posta
    let casella: CasellaPosta
    @Binding var categoria: String

    var body: some View {
        let voci = casella.per_categoria.filter { $0.mittenti > 0 }
        let massimo = max(1, voci.map(\.mittenti).max() ?? 1)
        VStack(alignment: .leading, spacing: 8) {
            Text(posta.testi["figura_categorie"] ?? L.l("Mittenti per categoria", "Senders by category"))
                .font(Testo.titoloGruppo)
            ForEach(voci, id: \.categoria) { v in
                barra(v, massimo: massimo)
            }
        }
        .scheda()
    }

    private func barra(_ v: ContoCategoria, massimo: Int) -> some View {
        let cat = posta.categorie.first(where: { $0.id == v.categoria })
        let accesa = categoria == v.categoria
        let spenta = categoria != "tutte" && !accesa
        return Button {
            categoria = accesa ? "tutte" : v.categoria
        } label: {
            HStack(spacing: 10) {
                Label {
                    Text(cat?.nome ?? v.categoria).lineLimit(1)
                } icon: {
                    Image(systemName: cat?.simbolo ?? "envelope.fill").foregroundStyle(cat?.tinta ?? .gray)
                }
                .frame(width: 150, alignment: .leading)
                GeometryReader { g in
                    ZStack(alignment: .leading) {
                        Capsule().fill(Superficie.traccia)
                        Capsule().fill(cat?.tinta ?? .gray)
                            .frame(width: max(4, g.size.width * CGFloat(v.mittenti) / CGFloat(massimo)))
                    }
                }
                .frame(height: 8)
                Text(v.etichetta ?? "\(v.mittenti)")
                    .font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary)
                    .lineLimit(1)
                    .frame(width: 230, alignment: .trailing)
            }
            .padding(.vertical, 3)
            .padding(.horizontal, 6)
            .background(accesa ? Superficie.selezione : Color.clear, in: RoundedRectangle(cornerRadius: Raggio.piccolo))
            .opacity(spenta ? 0.45 : 1)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .help(posta.testi["aiuto_barra_categoria"] ?? L.l("Clic per vedere solo questa categoria.",
                                                           "Click to see only this category."))
        .accessibilityAddTraits(accesa ? [.isButton, .isSelected] : .isButton)
    }
}





struct VistaRegolePosta: View {
    let posta: Posta

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.sezioni) {
            VerdettoPosta(posta: posta, righe: [RigaVerdetto(testo: posta.t("sotto_verdetto"))])
            SchedaCaselle(posta: posta)
            Text(posta.t("speciali"))
                .font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
            if !posta.storia.isEmpty { SchedaStoriaPosta(posta: posta) }
        }
    }
}



struct SchedaCaselle: View {
    let posta: Posta
    @Environment(Store.self) private var store

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: posta.t("caselle"), conteggio: "\(posta.caselle.count)")
                .help(posta.t("aiuto_conto_caselle"))
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 220), spacing: Spazio.griglia, alignment: .top)],
                      alignment: .leading, spacing: Spazio.griglia) {
                ForEach(posta.caselle) { c in
                    Button {

                        store.postaCasella = c.id
                        store.vistaPosta = .mittenti
                    } label: {
                        tessera(c)
                    }
                    .buttonStyle(.plain)
                    .help("\(c.id). \(posta.t("aiuto_tessera"))")
                }
            }
        }
    }

    private func tessera(_ c: CasellaPosta) -> some View {
        let scelta = (store.postaCasella ?? posta.caselle.first?.id) == c.id
        return VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 6) {

                Image(systemName: Simbolo.ok)
                    .foregroundStyle(c.allineata ? Tono.colore(Tono.neutro.rawValue) : Tono.colore(Tono.attenzione.rawValue))
                    .font(.caption)
                    .help(posta.t(c.allineata ? "aiuto_pallino_ok" : "aiuto_pallino_da_fare"))
                Text(c.nome).font(Testo.nome)
            }
            Text(c.frase).font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
            Text(conti(c)).font(Testo.minimo).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
                .help(posta.t("aiuto_conti"))
        }
        .frame(maxWidth: .infinity, alignment: .topLeading)
        .scheda(interno: 12, tinta: scelta ? .accentColor : nil)
    }

    private func conti(_ c: CasellaPosta) -> String {
        c.per_categoria.map { conto in
            let nome = posta.categorie.first(where: { $0.id == conto.categoria })?.nome ?? conto.categoria
            return "\(conto.mittenti) \(nome)"
        }.joined(separator: " · ")
    }
}



struct ElencoMittenti: View {
    let posta: Posta

    @Binding var categoria: String
    @Environment(Store.self) private var store
    @State private var spostamento: SpostamentoPosta?
    private let tetto = 150

    var body: some View {
        @Bindable var store = store
        let casella = store.postaCasella ?? posta.caselle.first?.id ?? ""
        let nomeCasella = posta.caselle.first(where: { $0.id == casella })?.nome ?? casella
        let cerca = store.postaCerca.trimmingCharacters(in: .whitespaces).lowercased()
        let tutti = posta.mittenti.filter {
            $0.casella == casella && (categoria == "tutte" || $0.categoria == categoria)
                && (cerca.isEmpty || $0.mittente.contains(cerca) || $0.aiuto.lowercased().contains(cerca))
        }.sorted { ($0.mail_90gg, $1.mittente) > ($1.mail_90gg, $0.mittente) }
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: "\(posta.t("mittenti_di")) \(nomeCasella)", conteggio: "\(tutti.count)") {

                Menu {
                    ForEach(posta.caselle) { c in
                        Button {
                            store.postaCasella = c.id
                        } label: {
                            if c.id == casella { Label(c.nome, systemImage: "checkmark") } else { Text(c.nome) }
                        }
                    }
                } label: {
                    Text(posta.testi["menu_casella"] ?? L.l("Casella", "Mailbox"))
                }
                .menuStyle(.borderlessButton)
                .fixedSize()
                .help(posta.t("aiuto_conto_caselle"))
                TextField(posta.t("cerca"), text: $store.postaCerca)
                    .textFieldStyle(.roundedBorder)
                    .frame(width: 220)
                Picker(posta.t("aiuto_filtro"), selection: $categoria) {
                    Text(posta.t("tutte")).tag("tutte")
                    ForEach(posta.categorie) { c in Text(c.nome).tag(c.id) }
                }
                .labelsHidden()
                .frame(width: 160)
                .help(posta.t("aiuto_filtro"))
            }
            .help(posta.t("aiuto_conto_mittenti"))
            VStack(spacing: 0) {
                ForEach(Array(tutti.prefix(tetto).enumerated()), id: \.element.id) { i, m in
                    if i > 0 { Separatore().padding(.leading, 52) }
                    riga(m)
                }
                if tutti.isEmpty {
                    Text(posta.t("nessuno")).font(Testo.secondario).foregroundStyle(.secondary)
                        .padding(14)
                }
            }
            .scheda(interno: 0)
            if tutti.count > tetto {
                Text(posta.t("troppi").replacingOccurrences(of: "{n}", with: "\(tetto)")
                    .replacingOccurrences(of: "{tot}", with: "\(tutti.count)"))
                    .font(Testo.secondario).foregroundStyle(.secondary)
            }
            Text(posta.t("speciali"))
                .font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
        }
        .sheet(item: $spostamento) { s in
            FoglioSpostaMittente(posta: posta, spostamento: s)
        }
    }

    private func riga(_ m: MittentePosta) -> some View {
        let cat = posta.categorie.first(where: { $0.id == m.categoria })
        return HStack(spacing: 12) {
            TesseraIcona(simbolo: cat?.simbolo ?? "envelope.fill", colore: cat?.tinta ?? .gray, lato: 26)
                .help(m.aiuto)
            Text(m.mittente).font(Testo.corpo).lineLimit(1).truncationMode(.middle)
                .help(m.aiuto)
            Spacer(minLength: Spazio.fratelli)

            Text(posta.mail(m.mail_90gg))
                .font(Testo.cifreInColonna).foregroundStyle(.secondary)
                .help(posta.t("aiuto_mail"))
            Menu {
                ForEach(posta.categorie.filter { $0.id != m.categoria }) { c in
                    Button(c.nome) { spostamento = SpostamentoPosta(mittente: m, verso: c) }
                }
            } label: {
                Text(cat?.nome ?? m.categoria)
            }
            .menuStyle(.borderlessButton)
            .fixedSize()

            .disabled(!m.spostabile || store.postaInCorso || store.gestiSpentiNelBanco)
            .help(m.spostabile ? "\(cat?.aiuto ?? "") \(posta.t("aiuto_menu"))" : posta.t("aiuto_menu_fermo"))
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 8)
    }
}


struct FoglioSpostaMittente: View {
    let posta: Posta
    let spostamento: SpostamentoPosta
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var chiudi
    @State private var perche = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("\(posta.t("foglio_titolo")) \(spostamento.mittente.mittente)").font(Testo.titoloSezione)
            Text("\(posta.t("foglio_va_in")) \(spostamento.verso.nome). \(spostamento.verso.aiuto)")
                .font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
            TextField(posta.t("foglio_perche"), text: $perche, axis: .vertical)
                .textFieldStyle(.roundedBorder)
                .lineLimit(2...4)
            Text(posta.t("foglio_nota"))
                .font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
            HStack {
                Spacer()
                Button(posta.t("foglio_annulla"), role: .cancel) { chiudi() }
                    .keyboardShortcut(.cancelAction)
                Button(posta.t("foglio_sposta")) {
                    let s = spostamento
                    let p = perche
                    chiudi()
                    Task { await store.spostaMittente(s.mittente, verso: s.verso.id, perche: p) }
                }
                .buttonStyle(.borderedProminent)
                .disabled(perche.trimmingCharacters(in: .whitespaces).isEmpty)
                .keyboardShortcut(.defaultAction)
            }
        }
        .padding(20)
        .frame(width: 460)
    }
}



struct SchedaStoriaPosta: View {
    let posta: Posta

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: posta.t("storia"))
            VStack(alignment: .leading, spacing: 0) {
                ForEach(Array(posta.storia.enumerated()), id: \.offset) { i, v in
                    if i > 0 { Separatore() }
                    HStack(alignment: .firstTextBaseline, spacing: 12) {
                        Text(v.quando).font(Testo.secondario).foregroundStyle(.secondary)
                            .frame(width: 150, alignment: .leading)
                        Text(v.frase).font(Testo.corpo)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    .padding(.horizontal, 14)
                    .padding(.vertical, 8)
                }
            }
            .scheda(interno: 0)
        }
    }
}



struct ContoPosta: Codable, Hashable {
    let ok: Bool
    let totale: Int
    let frase: String
    let letto: String
    let caselle: [CasellaConto]
    let nuovi: [NuovoMittente]


    let tessere: [DatiTessera]?
    let riga_nuovi: String?
    let serie: SeriePosta?
}

struct CasellaConto: Codable, Hashable, Identifiable {
    let id: String
    let nome: String
    let letta: Bool
    let in_arrivo: Int
    let non_lette: Int
    let oltre_un_mese: Int
    let altre_schede: Int
    let frase: String


    let recenti: Int?
    let da_decidere: Int?
}




struct SeriePosta: Codable, Hashable {
    struct Casella: Codable, Hashable, Identifiable {
        let id: String
        let nome: String
        let punti: [Int?]
    }

    let giorni: [String]
    let caselle: [Casella]
    let giorni_letti: Int?
    let frase_vuota: String?
    let frase_buchi: String?
}

struct NuovoMittente: Codable, Hashable, Identifiable {
    let casella: String
    let mittente: String
    let mail: Int
    let oggetto: String
    let proposta: String
    let perche: String

    var id: String { casella + "|" + mittente }
}




struct SchedaContoPosta<Figura: View>: View {
    let posta: Posta
    @ViewBuilder var figura: () -> Figura
    @Environment(Store.self) private var store

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: posta.t("posta_in_arrivo"), conteggio: store.contoPosta.map { "\($0.totale)" } ?? "") {
                if store.contoInLettura {
                    ProgressView().controlSize(.small).help(posta.t("aiuto_rileggi"))
                }
                Button(posta.t("rileggi")) { Task { await store.caricaContoPosta(rileggi: true) } }
                    .disabled(store.contoInLettura || store.gestiSpentiNelBanco)
                    .help(posta.t("aiuto_rileggi"))
            }
            .help(posta.t("aiuto_posta_in_arrivo"))
            if let c = store.contoPosta {
                Text("\(c.frase) \(c.letto)").font(Testo.secondario).foregroundStyle(.secondary)
                figura()
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 220), spacing: Spazio.griglia, alignment: .top)],
                          alignment: .leading, spacing: Spazio.griglia) {
                    ForEach(c.caselle) { k in tessera(k) }
                }
            } else if store.contoInLettura {
                ProgressView().frame(maxWidth: .infinity).scheda()
            } else {

                RigaNonSiLegge(testo: posta.t("conto_non_letto"))
            }
        }
    }

    private func tessera(_ k: CasellaConto) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline, spacing: 6) {
                Text(k.nome).font(Testo.nome)
                Spacer(minLength: Spazio.fratelli)

                if k.letta {
                    Text("\(k.in_arrivo)").font(Testo.nome).monospacedDigit()
                        .help(posta.t("aiuto_in_arrivo"))
                }
            }
            Text(k.frase).font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
                .help("\(posta.t("aiuto_non_lette")) \(posta.t("aiuto_vecchie"))")
            if k.altre_schede > 0 {
                Text(posta.t("altre_schede").replacingOccurrences(of: "{n}", with: "\(k.altre_schede)")).font(Testo.minimo).foregroundStyle(.secondary)
                    .help(posta.t("aiuto_altre_schede"))
            }
        }
        .frame(maxWidth: .infinity, alignment: .topLeading)
        .scheda(interno: 12)
    }
}



struct ElencoNuovi: View {
    let posta: Posta
    let conto: ContoPosta
    @Environment(Store.self) private var store
    @State private var altra: (NuovoMittente, CategoriaPosta)?
    @State private var mostraFoglio = false
    private let tetto = 60

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: posta.t("nuovi"), conteggio: "\(conto.nuovi.count)")
                .help(posta.t("aiuto_nuovi"))
            VStack(spacing: 0) {
                ForEach(Array(conto.nuovi.prefix(tetto).enumerated()), id: \.element.id) { i, n in
                    if i > 0 { Separatore().padding(.leading, 52) }
                    riga(n)
                }
            }
            .scheda(interno: 0)
            if conto.nuovi.count > tetto {
                Text(posta.t("troppi").replacingOccurrences(of: "{n}", with: "\(tetto)")
                    .replacingOccurrences(of: "{tot}", with: "\(conto.nuovi.count)"))
                    .font(Testo.secondario).foregroundStyle(.secondary)
            }
        }
        .sheet(isPresented: $mostraFoglio) {
            if let (n, c) = altra { FoglioNuovoMittente(posta: posta, nuovo: n, verso: c) }
        }
    }

    private func riga(_ n: NuovoMittente) -> some View {
        let cat = posta.categorie.first(where: { $0.id == n.proposta })
        let casella = posta.caselle.first(where: { $0.id == n.casella })?.nome ?? n.casella
        return HStack(alignment: .top, spacing: 12) {
            TesseraIcona(simbolo: cat?.simbolo ?? "envelope.fill", colore: cat?.tinta ?? .gray, lato: 26)
                .help(cat?.aiuto ?? "")
            VStack(alignment: .leading, spacing: 2) {
                Text(n.mittente).font(Testo.corpo).lineLimit(1).truncationMode(.middle)
                Text("\(casella). \(n.oggetto)").font(Testo.secondario).foregroundStyle(.secondary)
                    .lineLimit(1).truncationMode(.tail)
                Text("\(cat?.nome ?? n.proposta). \(n.perche)").font(Testo.minimo).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            Spacer(minLength: Spazio.fratelli)
            Text(posta.mail(n.mail)).font(Testo.cifreInColonna).foregroundStyle(.secondary)
                .help(posta.t("aiuto_mail_in_arrivo"))
            Button(posta.t("conferma_proposta")) {
                Task { await store.confermaNuovo(n, verso: n.proposta, perche: n.perche) }
            }
            .disabled(store.postaInCorso || store.gestiSpentiNelBanco)
            .help(posta.t("aiuto_conferma_proposta"))
            Menu {
                ForEach(posta.categorie.filter { $0.id != n.proposta }) { c in
                    Button(c.nome) { altra = (n, c); mostraFoglio = true }
                }
            } label: {
                Text(posta.t("foglio_titolo"))
            }
            .menuStyle(.borderlessButton)
            .fixedSize()
            .disabled(store.postaInCorso || store.gestiSpentiNelBanco)
            .help(posta.t("aiuto_altra_categoria"))
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 8)
    }
}

struct FoglioNuovoMittente: View {
    let posta: Posta
    let nuovo: NuovoMittente
    let verso: CategoriaPosta
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var chiudi
    @State private var perche = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("\(posta.t("foglio_titolo")) \(nuovo.mittente)").font(Testo.titoloSezione)
            Text("\(posta.t("foglio_va_in")) \(verso.nome). \(verso.aiuto)")
                .font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
            TextField(posta.t("foglio_perche"), text: $perche, axis: .vertical)
                .textFieldStyle(.roundedBorder)
                .lineLimit(2...4)
            HStack {
                Spacer()
                Button(posta.t("foglio_annulla"), role: .cancel) { chiudi() }
                    .keyboardShortcut(.cancelAction)
                Button(posta.t("foglio_sposta")) {
                    let n = nuovo
                    let c = verso.id
                    let p = perche
                    chiudi()
                    Task { await store.confermaNuovo(n, verso: c, perche: p) }
                }
                .buttonStyle(.borderedProminent)
                .disabled(perche.trimmingCharacters(in: .whitespaces).isEmpty)
                .keyboardShortcut(.defaultAction)
            }
        }
        .padding(20)
        .frame(width: 460)
    }
}
