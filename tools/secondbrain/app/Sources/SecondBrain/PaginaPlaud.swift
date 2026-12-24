import AppKit
import Charts
import SwiftUI





struct PaginaPlaud: View {
    let stato: Stato
    @Environment(Store.self) private var store
    private var plaud: PlaudStore { PlaudStore.condiviso }

    var body: some View {
        PaginaScorrevole(stato: stato, titolo: plaud.dati?.t("titolo") ?? "Plaud",
                         sottotitolo: plaud.dati?.t("sottotitolo") ?? "") {
            if let p = plaud.dati {
                if let e = plaud.errore {

                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                        Image(systemName: Simbolo.attenzione).foregroundStyle(Salute.attenzione.colore)
                        Text(e).fixedSize(horizontal: false, vertical: true)
                        Spacer(minLength: Spazio.fratelli)
                        Button(plaud.t("rileggi")) { Task { await plaud.carica(store, forza: true) } }
                            .disabled(plaud.inLettura || store.modoIstantanea)
                    }
                    .scheda()
                }
                TestaPlaud(p: p)
                switch plaud.modulo {
                case "metodo": ModuloMetodo(p: p)
                case "da_nominare": ModuloDaNominare(p: p)
                case "fuori": ModuloFuori(p: p)
                case "perche": ModuloPerche(p: p)
                case "attivita": ModuloAttivita(p: p)
                case "modello": ModuloModello(p: p)
                case "lavoro": ModuloLavoro(p: p)
                case "domande": ModuloDomande(p: p)
                default: ModuloQuadro(p: p)
                }
            } else if let e = plaud.errore {
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Image(systemName: Simbolo.attenzione).foregroundStyle(Salute.attenzione.colore)
                    Text(e).fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: Spazio.fratelli)

                    Button(plaud.t("rileggi")) { Task { await plaud.carica(store, forza: true) } }
                        .disabled(plaud.inLettura || store.modoIstantanea)
                        .help(plaud.t("aiuto_rileggi"))
                }
                .scheda()
            } else {
                ProgressView().frame(maxWidth: .infinity).scheda()
            }
        }
        .task { await plaud.carica(store) }
    }
}



struct TestaPlaud: View {
    let p: Plaud
    @Environment(Store.self) private var store

    var body: some View {
        @Bindable var plaud = PlaudStore.condiviso
        ViewThatFits(in: .horizontal) {
            HStack(spacing: Spazio.griglia) {
                segmenti($plaud.modulo)
                Spacer(minLength: Spazio.fratelli)
                lettura
            }
            VStack(alignment: .leading, spacing: 8) {
                segmenti($plaud.modulo)
                lettura
            }
            HStack(spacing: Spazio.griglia) {
                pillole(righe: 1)
                Spacer(minLength: Spazio.fratelli)
                lettura
            }
            VStack(alignment: .leading, spacing: 8) {
                pillole(righe: 1)
                lettura
            }
            VStack(alignment: .leading, spacing: 8) {
                pillole(righe: 2)
                lettura
            }

            VStack(alignment: .leading, spacing: 8) {
                menu($plaud.modulo)
                lettura
            }
        }
    }

    private func segmenti(_ modulo: Binding<String>) -> some View {
        Picker(selection: modulo) {
            ForEach(p.moduli) { m in
                Text(m.etichetta).tag(m.id).help(m.aiuto)
            }
        } label: {
            EmptyView()
        }
        .pickerStyle(.segmented)
        .labelsHidden()
        .fixedSize()
    }

    private func pillole(righe: Int) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            ForEach(Array(Self.divisi(p.moduli, in: righe).enumerated()), id: \.offset) { _, riga in
                HStack(spacing: 6) {
                    ForEach(riga) { m in PillolaModulo(m: m, scelto: PlaudStore.condiviso.modulo == m.id) }
                }
            }
        }
        .fixedSize()
    }

    private func menu(_ modulo: Binding<String>) -> some View {
        Picker(selection: modulo) {
            ForEach(p.moduli) { m in Text(m.etichetta).tag(m.id) }
        } label: {
            EmptyView()
        }
        .pickerStyle(.menu)
        .labelsHidden()
        .frame(maxWidth: 260, alignment: .leading)
    }


    static func divisi(_ moduli: [ModuloPlaud], in righe: Int) -> [[ModuloPlaud]] {
        guard righe > 1, moduli.count > 2 else { return [moduli] }
        func lunga(_ m: ArraySlice<ModuloPlaud>) -> Int { m.reduce(0) { $0 + $1.etichetta.count + 4 } }
        let taglio = (1..<moduli.count).min { max(lunga(moduli[..<$0]), lunga(moduli[$0...])) < max(lunga(moduli[..<$1]), lunga(moduli[$1...])) } ?? 1
        return [Array(moduli[..<taglio]), Array(moduli[taglio...])]
    }

    private var lettura: some View {
        HStack(spacing: 6) {
            let data = p.data(di: PlaudStore.condiviso.modulo)
            if !data.isEmpty {
                Text(data).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)
            }
            if PlaudStore.condiviso.inLettura {
                ProgressView().controlSize(.small)
            } else {
                Button {
                    Task { await PlaudStore.condiviso.carica(store, forza: true) }
                } label: {
                    Image(systemName: Simbolo.aggiorna)
                }
                .buttonStyle(.borderless)
                .disabled(store.modoIstantanea)
                .help(p.t("aiuto_rileggi"))
            }
        }
        .fixedSize()
    }
}


struct PillolaModulo: View {
    let m: ModuloPlaud
    let scelto: Bool
    @State private var sopra = false

    var body: some View {
        Button {
            PlaudStore.condiviso.modulo = m.id
        } label: {
            HStack(spacing: 5) {
                Text(m.nome).fontWeight(scelto ? .semibold : .regular)
                if !m.conteggio.isEmpty {
                    Text(m.conteggio).font(Testo.secondario).monospacedDigit().foregroundStyle(.secondary)
                }
            }
            .padding(.horizontal, 10)
            .padding(.vertical, 4)
            .background(scelto ? Superficie.selezione : (sopra ? Superficie.riquadroPremuto : Superficie.riquadro), in: Capsule())
            .contentShape(Capsule())
        }
        .buttonStyle(.plain)
        .onHover { sopra = $0 }
        .help(m.aiuto)
        .accessibilityAddTraits(scelto ? [.isSelected] : [])
    }
}







enum TintaPlaud {
    static let accento = Color.accentColor

    static let neutro = Color.dinamico(chiaro: c(0x8A8A8F), scuro: c(0x808085))
    static let arancio = Color.dinamico(chiaro: c(0xC27A1C), scuro: c(0xEAB060))
    static let rosa = Color.dinamico(chiaro: c(0xC8463F), scuro: c(0xEE8C86))

    static let verde = Color.dinamico(chiaro: c(0x1F8A70), scuro: c(0x5CC9A7))


    static let forte = gradazione(chiaro: 11, scuro: 10.5)
    static let piena = gradazione(chiaro: 7, scuro: 7)

    static let mezza = gradazione(chiaro: 5.8, scuro: 5.8)
    static let media = gradazione(chiaro: 4.7, scuro: 4.8)
    static let tenue = gradazione(chiaro: 3.3, scuro: 3.3)


    static func livello(_ id: String) -> Color {
        switch id {
        case "confermato": forte
        case "solido": piena
        case "una_prova": media
        case "solo_nome": tenue
        case "sospetto": arancio
        case "smentito": rosa
        default: neutro
        }
    }



    private static func gradazione(chiaro: CGFloat, scuro: CGFloat) -> Color {
        Color(nsColor: NSColor(name: nil) { aspetto in
            var accento = NSColor.controlAccentColor
            var fondo = NSColor.white
            let buio = aspetto.bestMatch(from: [.aqua, .darkAqua, .accessibilityHighContrastAqua,
                                                .accessibilityHighContrastDarkAqua]).map {
                $0 == .darkAqua || $0 == .accessibilityHighContrastDarkAqua
            } ?? false
            aspetto.performAsCurrentDrawingAppearance {
                accento = NSColor.controlAccentColor.usingColorSpace(.sRGB) ?? .systemBlue
                fondo = (buio ? NSColor(white: 0.168, alpha: 1) : .white).usingColorSpace(.sRGB) ?? fondo
            }
            return portato(accento, su: fondo, a: buio ? scuro : chiaro, inchiostro: buio ? .white : .black)
        })
    }

    private static func portato(_ base: NSColor, su fondo: NSColor, a contrasto: CGFloat, inchiostro: NSColor) -> NSColor {
        let ink = inchiostro.usingColorSpace(.sRGB) ?? inchiostro
        let cresce = rapporto(base, fondo) < contrasto
        var lo: CGFloat = 0, hi: CGFloat = 1
        for _ in 0..<24 {
            let m = (lo + hi) / 2
            let basta = rapporto(mischia(base, cresce ? ink : fondo, m), fondo) >= contrasto
            if basta == cresce { hi = m } else { lo = m }
        }
        return mischia(base, cresce ? ink : fondo, cresce ? hi : lo)
    }

    private static func mischia(_ a: NSColor, _ b: NSColor, _ t: CGFloat) -> NSColor {
        NSColor(srgbRed: a.redComponent + (b.redComponent - a.redComponent) * t,
                green: a.greenComponent + (b.greenComponent - a.greenComponent) * t,
                blue: a.blueComponent + (b.blueComponent - a.blueComponent) * t, alpha: 1)
    }


    private static func rapporto(_ a: NSColor, _ b: NSColor) -> CGFloat {
        func l(_ x: NSColor) -> CGFloat {
            func f(_ v: CGFloat) -> CGFloat { v <= 0.03928 ? v / 12.92 : pow((v + 0.055) / 1.055, 2.4) }
            return 0.2126 * f(x.redComponent) + 0.7152 * f(x.greenComponent) + 0.0722 * f(x.blueComponent)
        }
        let (su, giu) = (max(l(a), l(b)), min(l(a), l(b)))
        return (su + 0.05) / (giu + 0.05)
    }

    private static func c(_ esa: UInt32) -> NSColor {
        NSColor(srgbRed: CGFloat((esa >> 16) & 0xff) / 255, green: CGFloat((esa >> 8) & 0xff) / 255,
                blue: CGFloat(esa & 0xff) / 255, alpha: 1)
    }


    static func pillola(_ tinta: String) -> (fondo: Color, testo: Color) {
        switch tinta {
        case "verde": (Color.dinamico(chiaro: c(0xDDF1E2), scuro: c(0x1F3D27)), Color.dinamico(chiaro: c(0x1E6B34), scuro: c(0x9FDDB0)))
        case "blu": (Color.dinamico(chiaro: c(0xDCE8FB), scuro: c(0x1E3352)), Color.dinamico(chiaro: c(0x1F4E99), scuro: c(0xA9C8F5)))
        case "arancio": (TintaPriorita.fondo(1), TintaPriorita.testo(1))

        case "blu-tenue": (Color.dinamico(chiaro: c(0xEDF3FD), scuro: c(0x18263A)), Color.dinamico(chiaro: c(0x3D649F), scuro: c(0x8FB0DD)))

        case "contorno": (Color.clear, Color.dinamico(chiaro: c(0x4A5568), scuro: c(0xB8C0CC)))
        default: (TintaPriorita.fondo(3), TintaPriorita.testo(3))
        }
    }
}



struct ModuloQuadro: View {
    let p: Plaud

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.sezioni) {
            obiettivo
            VStack(alignment: .leading, spacing: 10) {
                TitoloGruppo(titolo: p.t("numeri"))
                GrigliaNumeri(numeri: p.numeri)
            }
            livelli
            if let f = p.fiducia, !f.isEmpty { fiducia(f) }
            if let i = p.indizi, !i.isEmpty { indizi(i) }
            mesi
            storia
        }
    }

    private var obiettivo: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(p.t("obiettivo")).font(Testo.secondario.weight(.semibold)).foregroundStyle(TintaPlaud.accento)
            Text(p.obiettivo.frase).font(.title3.weight(.medium)).fixedSize(horizontal: false, vertical: true)
            if !p.obiettivo.parole_di_owner.isEmpty {
                Text("«\(p.obiettivo.parole_di_owner)»").italic().font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if !p.obiettivo.metodo.isEmpty {
                Text(p.obiettivo.metodo).font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
                    .help(p.t("metodo"))
            }
        }
        .scheda(tinta: TintaPlaud.accento)
    }

    private var livelli: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: p.t("livelli")).help(p.t("aiuto_livelli"))
            VStack(alignment: .leading, spacing: 14) {
                BarraLivelli(livelli: p.livelli)
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 250), spacing: 12, alignment: .topLeading)],
                          alignment: .leading, spacing: 10) {
                    ForEach(p.livelli) { lv in
                        HStack(alignment: .firstTextBaseline, spacing: 8) {
                            RoundedRectangle(cornerRadius: 3).fill(TintaPlaud.livello(lv.id))
                                .frame(width: 12, height: 12)
                                .alignmentGuide(.firstTextBaseline) { $0[.bottom] - 1 }
                            VStack(alignment: .leading, spacing: 1) {
                                HStack(spacing: 6) {
                                    Text(lv.nome).font(Testo.nome)
                                    Text(lv.pct).font(Testo.cifreInColonna).foregroundStyle(.secondary)
                                }
                                Text(lv.cifre).font(Testo.secondario).foregroundStyle(.secondary).monospacedDigit()
                            }
                        }
                        .help(lv.aiuto)
                    }
                }
            }
            .scheda()
        }
    }


    private func fiducia(_ fasce: [FasciaFiduciaPlaud]) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: p.t("fiducia")).help(p.t("aiuto_fiducia"))
            Grid(alignment: .leading, horizontalSpacing: 14, verticalSpacing: 10) {
                ForEach(fasce) { f in
                    GridRow(alignment: .center) {
                        Text(f.fascia).font(Testo.nome)
                        GeometryReader { geo in
                            ZStack(alignment: .leading) {
                                Capsule().fill(Superficie.traccia)

                                Capsule().fill([TintaPlaud.forte, TintaPlaud.piena, TintaPlaud.mezza, TintaPlaud.media][min(max(f.livello, 0), 3)])
                                    .frame(width: max(4, geo.size.width * f.frazione))
                            }
                        }
                        .frame(height: 10)
                        Text(f.speaker).font(Testo.cifreInColonna).foregroundStyle(.secondary)
                            .gridColumnAlignment(.trailing)
                    }
                }
            }
            .scheda()
        }
    }


    private func indizi(_ righe: [IndizioPlaud]) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: p.t("indizi")).help(p.t("aiuto_indizi"))
            Grid(alignment: .leading, horizontalSpacing: 18, verticalSpacing: 8) {
                GridRow {
                    Text(p.t("col_indizio"))
                    Text(p.t("col_partenza")).gridColumnAlignment(.trailing)
                    Text(p.t("col_giusti")).gridColumnAlignment(.trailing)
                    Text(p.t("col_sbagliati")).gridColumnAlignment(.trailing)
                    Text(p.t("col_peso")).gridColumnAlignment(.trailing)
                }
                .font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                ForEach(righe) { x in
                    Divider()
                    GridRow(alignment: .firstTextBaseline) {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(x.indizio).font(Testo.nome)
                            if !x.perche.isEmpty {
                                Text(x.perche).font(Testo.secondario).foregroundStyle(.secondary)
                                    .fixedSize(horizontal: false, vertical: true)
                            }
                        }
                        Text(x.partenza).monospacedDigit().foregroundStyle(.secondary)
                        Text(x.giusti).monospacedDigit()
                        Text(x.sbagliati).monospacedDigit()
                        Text(x.peso).monospacedDigit().fontWeight(x.verificato ? .semibold : .regular)
                    }
                }
            }
            .scheda()
        }
    }

    private var mesi: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: p.t("per_mese")).help(p.t("aiuto_per_mese"))
            VStack(alignment: .leading, spacing: 10) {
                HStack(spacing: 14) {
                    Legenda(colore: TintaPlaud.neutro, testo: p.t("serie_senza_nome"))
                    Legenda(colore: TintaPlaud.piena, testo: p.t("serie_solidi"))
                    Legenda(colore: TintaPlaud.verde, testo: p.t("serie_letti"))
                }
                GraficoMesi(mesi: p.mesi, senzaNome: p.t("serie_senza_nome"), solidi: p.t("serie_solidi"),
                            letti: p.t("serie_letti"))
                    .frame(height: 200)
            }
            .scheda()
        }
    }

    private var storia: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: p.t("storia"), conteggio: "\(p.storia_giri ?? p.storia.count)").help(p.t("aiuto_storia"))
            Grid(alignment: .leading, horizontalSpacing: 18, verticalSpacing: 8) {
                GridRow {
                    ForEach(["col_quando", "col_senza_nome", "col_solidi", "col_sospetti", "col_verificate", "col_fuori"],
                            id: \.self) { k in
                        Text(p.t(k)).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                    }
                }
                ForEach(p.storia) { g in
                    Divider()
                    GridRow {
                        Text(g.quando)
                        Text(g.senza_nome).monospacedDigit()
                        Text(g.solidi).monospacedDigit()
                        Text(g.sospetti).monospacedDigit()
                        Text(g.verificate).monospacedDigit()
                        Text(g.fuori).monospacedDigit()
                    }
                    GridRow {
                        Text(g.confronto).font(Testo.secondario).foregroundStyle(.secondary)
                            .gridCellColumns(6)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
                if let altri = p.storia_altri, !altri.isEmpty {
                    Divider()
                    GridRow {
                        Text(altri).font(Testo.secondario).foregroundStyle(.tertiary).gridCellColumns(6)
                    }
                }
            }
            .scheda()
        }
    }
}

struct GrigliaNumeri: View {
    let numeri: [NumeroPlaud]

    var body: some View {
        LazyVGrid(columns: [GridItem(.adaptive(minimum: 230), spacing: 12, alignment: .topLeading)],
                  alignment: .leading, spacing: 12) {
            ForEach(numeri) { n in
                VStack(alignment: .leading, spacing: 4) {
                    HStack(alignment: .firstTextBaseline, spacing: 6) {
                        Cifra(testo: n.cifra)
                        if n.segnale == true {
                            Image(systemName: "info.circle").foregroundStyle(.secondary)
                        }
                    }
                    Text(n.parola).font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                .frame(maxWidth: .infinity, minHeight: 64, alignment: .topLeading)
                .scheda(interno: 14)
                .help(n.aiuto)
            }
        }
    }
}


struct BarraLivelli: View {
    let livelli: [LivelloPlaud]

    var body: some View {
        GeometryReader { g in
            HStack(spacing: 1.5) {
                ForEach(livelli.filter { $0.frazione > 0 }) { lv in
                    Rectangle().fill(TintaPlaud.livello(lv.id))
                        .frame(width: max(2, (g.size.width - 1.5 * CGFloat(livelli.count)) * lv.frazione))
                        .help("\(lv.nome), \(lv.pct). \(lv.aiuto)")
                }
            }
            .clipShape(RoundedRectangle(cornerRadius: 5, style: .continuous))
        }
        .frame(height: 18)
    }
}

struct Legenda: View {
    let colore: Color
    let testo: String

    var body: some View {
        HStack(spacing: 5) {
            RoundedRectangle(cornerRadius: 2).fill(colore).frame(width: 10, height: 10)
            Text(testo).font(Testo.secondario).foregroundStyle(.secondary)
        }
    }
}


struct GraficoMesi: View {
    let mesi: [MesePlaud]
    let senzaNome: String
    let solidi: String
    let letti: String

    var body: some View {
        Chart {
            ForEach(mesi) { m in
                BarMark(x: .value("mese", TempoPlaud.etichettaMese(m.id)), y: .value("%", m.pct_senza_nome))
                    .foregroundStyle(TintaPlaud.neutro)
                    .position(by: .value("serie", senzaNome))
                BarMark(x: .value("mese", TempoPlaud.etichettaMese(m.id)), y: .value("%", m.pct_solidi))
                    .foregroundStyle(TintaPlaud.piena)
                    .position(by: .value("serie", solidi))
                BarMark(x: .value("mese", TempoPlaud.etichettaMese(m.id)), y: .value("%", m.pct_letti ?? 0))
                    .foregroundStyle(TintaPlaud.verde)
                    .position(by: .value("serie", letti))
            }
        }

        .chartXScale(domain: TempoPlaud.mesi(mesi.map(\.id)).map(TempoPlaud.etichettaMese))
        .chartYScale(domain: 0...100)
        .chartYAxis {
            AxisMarks(values: [0, 25, 50, 75, 100]) { v in
                AxisGridLine()
                AxisValueLabel { if let n = v.as(Int.self) { Text("\(n)%") } }
            }
        }
        .chartXAxis {
            AxisMarks { _ in AxisValueLabel(orientation: .verticalReversed) }
        }
        .chartLegend(.hidden)
    }
}




struct ModuloMetodo: View {
    let p: Plaud

    var body: some View {
        if let m = p.metodo {
            VStack(alignment: .leading, spacing: Spazio.sezioni) {
                VStack(alignment: .leading, spacing: 8) {
                    Text(p.t("metodo_in_breve")).font(Testo.secondario.weight(.semibold)).foregroundStyle(TintaPlaud.accento)
                    Text(m.in_breve).font(.title3.weight(.medium)).fixedSize(horizontal: false, vertical: true)
                }
                .scheda(tinta: TintaPlaud.accento)
                VStack(alignment: .leading, spacing: 10) {
                    TitoloGruppo(titolo: p.t("passi"), conteggio: "\(m.passi.count)").help(p.t("aiuto_passi"))
                    VStack(spacing: 0) {
                        ForEach(Array(m.passi.enumerated()), id: \.element.id) { i, x in
                            if i > 0 { Separatore().padding(.leading, 44) }
                            HStack(alignment: .firstTextBaseline, spacing: 12) {
                                Text("\(x.n)").font(Testo.cifreInColonna).foregroundStyle(.secondary)
                                    .frame(width: 18, alignment: .trailing)
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(x.passo).font(Testo.nome).fixedSize(horizontal: false, vertical: true)
                                    if !x.parole.isEmpty || !x.quando.isEmpty {
                                        (Text(x.parole).italic()
                                            + Text(x.quando.isEmpty ? "" : (x.parole.isEmpty ? x.quando : "  \(x.quando)"))
                                            .monospacedDigit())
                                            .font(Testo.secondario).foregroundStyle(.secondary)
                                            .fixedSize(horizontal: false, vertical: true)
                                    }
                                }
                                Spacer(minLength: 0)
                            }
                            .padding(.horizontal, 14)
                            .padding(.vertical, 9)
                        }
                    }
                    .scheda(interno: 0)
                }
                if !m.scoperte.isEmpty {
                    VStack(alignment: .leading, spacing: 10) {
                        TitoloGruppo(titolo: p.t("scoperte"), conteggio: "\(m.scoperte.count)").help(p.t("aiuto_scoperte"))
                        VStack(alignment: .leading, spacing: 10) {
                            ForEach(Array(m.scoperte.enumerated()), id: \.offset) { _, s in
                                HStack(alignment: .firstTextBaseline, spacing: 10) {
                                    Image(systemName: "lightbulb").foregroundStyle(TintaPlaud.accento)
                                    Text(s).fixedSize(horizontal: false, vertical: true)
                                }
                            }
                        }
                        .scheda()
                    }
                }
            }
        }
    }
}



struct ModuloDaNominare: View {
    let p: Plaud

    var body: some View {
        @Bindable var plaud = PlaudStore.condiviso
        let righe = plaud.righeFiltrate
        VStack(alignment: .leading, spacing: 12) {
            if let piano = p.da_nominare.piano, !piano.isEmpty {
                PianoNomi(p: p, piano: piano, totale: p.da_nominare.piano_totale)
                    .padding(.bottom, Spazio.griglia)
            }
            TitoloGruppo(titolo: p.t("da_nominare"), conteggio: Self.numero(righe.count)).help(p.t("aiuto_modulo_da_nominare"))
            VStack(alignment: .leading, spacing: 4) {
                Text(p.da_nominare.frase)
                if let f = p.da_nominare.frase_lavoro, !f.isEmpty { Text(f) }
                Text(p.da_nominare.contesto).foregroundStyle(.secondary)
            }
            .font(Testo.secondario)
            .fixedSize(horizontal: false, vertical: true)
            HStack(spacing: Spazio.griglia) {
                TextField(p.t("cerca"), text: $plaud.cerca)
                    .textFieldStyle(.roundedBorder)
                    .frame(maxWidth: 340)
                    .onChange(of: plaud.cerca) { _, _ in plaud.mostrate = PlaudStore.passo }
                Toggle(p.t("con_indizi"), isOn: $plaud.soloIndizi)
                    .toggleStyle(.checkbox)
                    .help(p.t("aiuto_con_indizi"))
                    .onChange(of: plaud.soloIndizi) { _, _ in plaud.mostrate = PlaudStore.passo }
                Spacer(minLength: 0)
            }
            ElencoRegistrazioni(p: p, righe: Array(righe.prefix(plaud.mostrate)))
            if righe.count > plaud.mostrate {
                Button("\(p.t("mostra_altre")) \(min(PlaudStore.passo, righe.count - plaud.mostrate))") {
                    plaud.mostrate += PlaudStore.passo
                }
                .frame(maxWidth: .infinity)
            }
        }
    }



    static func numero(_ n: Int) -> String {
        let segno: Character = L.l(".", ",") == "," ? "," : "."
        var cifre = Array(String(n))
        var i = cifre.count - 3
        while i > 0 { cifre.insert(segno, at: i); i -= 3 }
        return String(cifre)
    }
}


struct PianoNomi: View {
    let p: Plaud
    let piano: [GruppoPianoPlaud]
    let totale: TotalePianoPlaud?

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: p.t("piano")).help(p.t("aiuto_piano"))
            Grid(alignment: .leading, horizontalSpacing: 18, verticalSpacing: 8) {
                GridRow {
                    Text(p.t("col_gruppo"))
                    Text(p.t("col_come"))
                    Text(p.t("col_voci")).gridColumnAlignment(.trailing)
                    Text(p.t("col_ore")).gridColumnAlignment(.trailing)
                }
                .font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                ForEach(Array(piano.enumerated()), id: \.element.id) { i, g in
                    Divider()
                    GridRow(alignment: .firstTextBaseline) {
                        HStack(alignment: .firstTextBaseline, spacing: 8) {
                            Text("\(i + 1)").font(Testo.cifreInColonna).foregroundStyle(.secondary)
                            Text(g.gruppo).font(Testo.nome)
                        }
                        Text(g.come).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                        Text(g.voci).monospacedDigit()
                        Text(g.ore).monospacedDigit()
                    }
                }
                if let totale {
                    Divider()
                    GridRow {
                        Text(p.t("totale")).font(Testo.nome)
                        Text("")
                        Text(totale.voci).monospacedDigit().fontWeight(.semibold)
                        Text(totale.ore).monospacedDigit().fontWeight(.semibold)
                    }
                }
            }
            .scheda()
        }
    }
}


struct ElencoRegistrazioni: View {
    let p: Plaud
    let righe: [RegistrazionePlaud]

    var body: some View {
        VStack(spacing: 0) {
            ForEach(Array(righe.enumerated()), id: \.element.id) { i, r in
                if i > 0 { Separatore().padding(.leading, 14) }
                RigaRegistrazione(p: p, r: r)
            }
            if righe.isEmpty {
                Text(p.t("nessuna")).font(Testo.secondario).foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(14)
            }
        }
        .scheda(interno: 0)
    }
}

struct RigaRegistrazione: View {
    let p: Plaud
    let r: RegistrazionePlaud
    @State private var sopra = false

    var body: some View {
        Button {
            if let url = URL(string: r.link) { NSWorkspace.shared.open(url) }
        } label: {
            HStack(alignment: .top, spacing: 12) {
                VStack(alignment: .leading, spacing: 3) {
                    Text(r.titolo).font(Testo.nome).lineLimit(2)
                        .fixedSize(horizontal: false, vertical: true)
                    Text([r.data, r.durata, r.fonte].filter { !$0.isEmpty }.joined(separator: " · "))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                    Text(r.contesto.isEmpty ? p.t("senza_contesto") : r.contesto)
                        .font(Testo.secondario)
                        .foregroundStyle(r.contesto.isEmpty ? .tertiary : .secondary)
                        .lineLimit(2)
                        .fixedSize(horizontal: false, vertical: true)
                    if r.una_voce_sola {
                        HStack(spacing: 5) {
                            Image(systemName: "person.wave.2")
                            Text(p.t("una_voce_sola"))
                        }
                        .font(Testo.secondario)
                        .foregroundStyle(TintaPriorita.testo(1))
                        .help(p.t("aiuto_una_voce_sola"))
                    }
                    if !r.indizi.isEmpty {
                        (Text("\(p.t("nel_testo"))  ").foregroundStyle(.secondary) + Text(r.indizi))
                            .font(Testo.secondario)
                            .lineLimit(1)
                            .help(p.t("aiuto_nel_testo"))
                    }
                }
                Spacer(minLength: Spazio.fratelli)
                VStack(alignment: .trailing, spacing: 4) {
                    if !r.stato.isEmpty { PillolaStato(testo: r.stato, tinta: r.stato_tinta) }
                    Text(r.numeri).font(Testo.secondario).monospacedDigit().foregroundStyle(.secondary)
                        .multilineTextAlignment(.trailing)
                    Image(systemName: "arrow.up.right.square")
                        .foregroundStyle(sopra ? TintaPlaud.accento : Color.secondary)
                }
                .fixedSize()
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 9)
            .contentShape(Rectangle())
            .background(sopra ? Superficie.incasso : Color.clear)
        }
        .buttonStyle(.plain)
        .onHover { sopra = $0 }
        .help(p.t("aiuto_apri"))
    }
}



struct ModuloFuori: View {
    let p: Plaud

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.sezioni) {
            VStack(alignment: .leading, spacing: 10) {
                TitoloGruppo(titolo: p.t("modulo_fuori")).help(p.t("aiuto_modulo_fuori"))
                Text(p.fuori.frase).font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
                GrigliaNumeri(numeri: p.fuori.numeri)
            }
            VStack(alignment: .leading, spacing: 10) {
                TitoloGruppo(titolo: p.t("piu_lunghe_fuori"), conteggio: "\(p.fuori.righe.count)")
                    .help(p.t("aiuto_piu_lunghe_fuori"))
                ElencoRegistrazioni(p: p, righe: p.fuori.righe)
            }
        }
    }
}



struct ModuloPerche: View {
    let p: Plaud

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.sezioni) {
            VStack(alignment: .leading, spacing: 8) {
                Text(p.t("in_breve")).font(Testo.secondario.weight(.semibold)).foregroundStyle(TintaPlaud.accento)
                Text(p.perche.in_breve).font(.title3.weight(.medium)).fixedSize(horizontal: false, vertical: true)
            }
            .scheda(tinta: TintaPlaud.accento)
            VStack(alignment: .leading, spacing: 10) {
                TitoloGruppo(titolo: p.t("fatti"), conteggio: "\(p.perche.fatti.count)")
                VStack(spacing: 0) {
                    ForEach(Array(p.perche.fatti.enumerated()), id: \.offset) { i, f in
                        if i > 0 { Separatore().padding(.leading, 44) }
                        HStack(alignment: .firstTextBaseline, spacing: 12) {
                            Text("\(i + 1)").font(Testo.cifreInColonna).foregroundStyle(.secondary)
                                .frame(width: 18, alignment: .trailing)
                            VStack(alignment: .leading, spacing: 3) {
                                Text(f.cosa).fixedSize(horizontal: false, vertical: true)
                                if !f.prova.isEmpty {
                                    (Text("\(p.t("prova"))  ").fontWeight(.medium) + Text(f.prova))
                                        .font(Testo.secondario).foregroundStyle(.secondary)
                                        .fixedSize(horizontal: false, vertical: true)
                                }
                            }
                            Spacer(minLength: 0)
                        }
                        .padding(.horizontal, 14)
                        .padding(.vertical, 9)
                    }
                }
                .scheda(interno: 0)
            }
            if !p.perche.aperto.isEmpty {
                VStack(alignment: .leading, spacing: 10) {
                    TitoloGruppo(titolo: p.t("aperto"), conteggio: "\(p.perche.aperto.count)")
                    VStack(alignment: .leading, spacing: 10) {
                        ForEach(Array(p.perche.aperto.enumerated()), id: \.offset) { _, a in
                            HStack(alignment: .firstTextBaseline, spacing: 10) {
                                Image(systemName: "questionmark.circle").foregroundStyle(.secondary)
                                Text(a).fixedSize(horizontal: false, vertical: true)
                            }
                        }
                    }
                    .scheda()
                }
            }
            if !p.perche.conseguenza.isEmpty {
                VStack(alignment: .leading, spacing: 10) {
                    TitoloGruppo(titolo: p.t("conseguenza"))
                    Text(p.perche.conseguenza).fixedSize(horizontal: false, vertical: true)
                        .scheda()
                }
            }
        }
    }
}



struct ModuloAttivita: View {
    let p: Plaud

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: p.t("attivita"), conteggio: "\(p.attivita.count)").help(p.t("aiuto_attivita"))
            VStack(spacing: 0) {
                ForEach(Array(p.attivita.enumerated()), id: \.element.id) { i, a in
                    if i > 0 { Separatore().padding(.leading, 44) }
                    HStack(alignment: .firstTextBaseline, spacing: 12) {
                        Text("\(a.n)").font(Testo.cifreInColonna).foregroundStyle(.secondary)
                            .frame(width: 18, alignment: .trailing)
                        VStack(alignment: .leading, spacing: 3) {
                            Text(a.cosa).fixedSize(horizontal: false, vertical: true)
                            let sotto = [a.esito, a.quando].filter { !$0.isEmpty }.joined(separator: " · ")
                            if !sotto.isEmpty {
                                Text(sotto).font(Testo.secondario).foregroundStyle(.secondary)
                                    .fixedSize(horizontal: false, vertical: true)
                            }
                        }
                        Spacer(minLength: Spazio.fratelli)
                        PillolaStato(testo: a.stato, tinta: a.tinta)
                    }
                    .padding(.horizontal, 14)
                    .padding(.vertical, 9)
                }
            }
            .scheda(interno: 0)
        }
    }
}

struct PillolaStato: View {
    let testo: String
    let tinta: String

    var body: some View {
        let c = TintaPlaud.pillola(tinta)


        HStack(spacing: 3) {
            if tinta == "verde" { Image(systemName: "checkmark").font(.caption2.weight(.bold)) }
            Text(testo)
        }
            .font(Testo.distintivo)
            .foregroundStyle(c.testo)
            .padding(.horizontal, 8)
            .padding(.vertical, 2)
            .background(c.fondo, in: Capsule())
            .overlay { if tinta == "contorno" { Capsule().strokeBorder(c.testo.opacity(0.6), lineWidth: 1) } }
            .fixedSize()
    }
}





struct TestaDiChiParla: View {
    let p: Plaud
    let t: TestaChiParla

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(t.frase).font(.title3.weight(.medium)).fixedSize(horizontal: false, vertical: true)
            GeometryReader { g in
                HStack(spacing: 2) {
                    ForEach(t.pezzi.filter { $0.n > 0 }) { x in
                        Rectangle().fill(colore(x.tinta))
                            .frame(width: max(3, (g.size.width - 2 * CGFloat(t.pezzi.count)) * CGFloat(x.n) / CGFloat(max(1, t.totale))))
                            .help("\(x.cifra) \(x.etichetta)")
                    }
                }
                .clipShape(RoundedRectangle(cornerRadius: 4))
            }
            .frame(height: 14)
            DisposizioneACapo(spazio: 14, fraRighe: 6) {
                ForEach(t.pezzi.filter { $0.n > 0 }) { x in
                    HStack(spacing: 6) {
                        RoundedRectangle(cornerRadius: 2).fill(colore(x.tinta)).frame(width: 10, height: 10)
                        Text(x.cifra).monospacedDigit().fontWeight(.semibold)
                        Text(x.etichetta).foregroundStyle(.secondary)
                    }
                    .font(Testo.secondario)
                }
            }
            HStack(spacing: 12) {
                if t.domande > 0 {
                    Button(t.domande_frase) { PlaudStore.condiviso.modulo = "domande" }
                        .buttonStyle(.borderedProminent)
                } else {
                    Text(t.domande_frase).foregroundStyle(.secondary)
                }
                if !t.domande_in_tutto.isEmpty {
                    Text(t.domande_in_tutto).font(Testo.secondario).foregroundStyle(.secondary)
                }
            }
        }
        .scheda(tinta: TintaPlaud.accento)
    }

    private func colore(_ tinta: String) -> Color {
        switch tinta {
        case "forte": TintaPlaud.forte
        case "blu": TintaPlaud.piena
        case "blu-tenue": TintaPlaud.media
        case "grigio-chiaro": TintaPlaud.neutro.opacity(0.5)
        case "vuoto": TintaPlaud.neutro.opacity(0.22)
        default: TintaPlaud.neutro
        }
    }
}


struct Chiuso<Contenuto: View>: View {
    let titolo: String
    @ViewBuilder let contenuto: () -> Contenuto
    @State private var aperto = false

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Button {
                withAnimation(.easeInOut(duration: 0.15)) { aperto.toggle() }
            } label: {
                HStack(spacing: 8) {
                    Image(systemName: "chevron.right").rotationEffect(.degrees(aperto ? 90 : 0))
                        .foregroundStyle(.secondary).frame(width: 12)
                    Text(titolo).font(Testo.nome)
                    Spacer(minLength: 0)
                }
                .contentShape(Rectangle())
                .padding(.horizontal, 14)
                .padding(.vertical, 11)
            }
            .buttonStyle(.plain)
            if aperto {
                contenuto().padding(14)
            }
            Separatore()
        }
    }
}


struct ModuloDentro: View {
    let p: Plaud
    let id: String

    var body: some View {
        switch id {
        case "metodo": ModuloMetodo(p: p)
        case "da_nominare": ModuloDaNominare(p: p)
        case "fuori": ModuloFuori(p: p)
        case "perche": ModuloPerche(p: p)
        case "attivita": ModuloAttivita(p: p)
        default: ModuloQuadro(p: p)
        }
    }
}



struct ModuloModello: View {
    let p: Plaud


    var soloComeDecide = false

    private var treViste: Bool { p.testa != nil }

    var body: some View {
        if let m = p.modello {
            VStack(alignment: .leading, spacing: Spazio.sezioni) {
                if treViste && !soloComeDecide {
                    if let t = p.testa { TestaDiChiParla(p: p, t: t) }
                    VStack(alignment: .leading, spacing: 10) {
                        TitoloGruppo(titolo: p.t("modello_registrazioni"), conteggio: "\(m.registrazioni.count)")
                            .help(p.t("aiuto_modello_registrazioni"))
                        ForEach(m.registrazioni) { r in RegistrazioneModello(p: p, r: r) }
                    }
                } else {
                    comeDecide(m)
                }
            }
        }
    }

    @ViewBuilder private func comeDecide(_ m: ModelloPlaud) -> some View {
                if !soloComeDecide {
                VStack(alignment: .leading, spacing: 8) {
                    Text(p.t("modello_in_breve")).font(Testo.secondario.weight(.semibold)).foregroundStyle(TintaPlaud.accento)
                    Text(m.in_breve).font(.title3.weight(.medium)).fixedSize(horizontal: false, vertical: true)
                }
                .scheda(tinta: TintaPlaud.accento)
                } else {
                    Text(m.in_breve).fixedSize(horizontal: false, vertical: true)
                }
                if !m.misure.isEmpty { misure(m.misure) }
                VStack(alignment: .leading, spacing: 10) {
                    TitoloGruppo(titolo: p.t("modello_passi"), conteggio: "\(m.passi.count)").help(p.t("aiuto_modello_passi"))
                    VStack(spacing: 0) {
                        ForEach(Array(m.passi.enumerated()), id: \.element.id) { i, x in
                            if i > 0 { Separatore().padding(.leading, 44) }
                            HStack(alignment: .firstTextBaseline, spacing: 12) {
                                Text("\(x.n)").font(Testo.cifreInColonna).foregroundStyle(.secondary)
                                    .frame(width: 18, alignment: .trailing)
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(x.passo).font(Testo.nome)
                                    Text(x.dettaglio).font(Testo.secondario).foregroundStyle(.secondary)
                                        .fixedSize(horizontal: false, vertical: true)
                                }
                                Spacer(minLength: 0)
                            }
                            .padding(.horizontal, 14)
                            .padding(.vertical, 9)
                        }
                    }
                    .scheda(interno: 0)
                }
                if !soloComeDecide {
                VStack(alignment: .leading, spacing: 10) {
                    TitoloGruppo(titolo: p.t("modello_registrazioni"), conteggio: "\(m.registrazioni.count)")
                        .help(p.t("aiuto_modello_registrazioni"))
                    ForEach(m.registrazioni) { r in RegistrazioneModello(p: p, r: r) }
                }
                }
                if !m.limiti.isEmpty {
                    VStack(alignment: .leading, spacing: 10) {
                        TitoloGruppo(titolo: p.t("modello_limiti"), conteggio: "\(m.limiti.count)")
                        VStack(alignment: .leading, spacing: 10) {
                            ForEach(Array(m.limiti.enumerated()), id: \.offset) { _, x in
                                HStack(alignment: .firstTextBaseline, spacing: 10) {
                                    Image(systemName: "exclamationmark.circle").foregroundStyle(.secondary)
                                    Text(x).fixedSize(horizontal: false, vertical: true)
                                }
                            }
                        }
                        .scheda()
                    }
                }
    }

    private func misure(_ righe: [MisuraModelloPlaud]) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: p.t("modello_misure"), conteggio: "").help(p.t("aiuto_modello_misure"))
            Grid(alignment: .leadingFirstTextBaseline, horizontalSpacing: 18, verticalSpacing: 9) {
                GridRow {
                    Text(p.t("col_misura")).foregroundStyle(.secondary)
                    Text(p.t("col_prima")).foregroundStyle(.secondary)
                    Text(p.t("col_dopo")).foregroundStyle(.secondary)
                }
                .font(Testo.secondario.weight(.semibold))
                ForEach(righe) { x in
                    Divider().gridCellColumns(3)
                    GridRow {
                        Text(x.cosa).fixedSize(horizontal: false, vertical: true)
                        Text(x.prima).monospacedDigit().foregroundStyle(.secondary)

                        Text(x.dopo).monospacedDigit().fontWeight(.semibold)
                            .foregroundStyle((x.esito ?? "meglio") == "meglio" ? TintaPlaud.accento : Color.primary)
                    }
                }
            }
            .scheda()
        }
    }
}

struct RegistrazioneModello: View {
    let p: Plaud
    let r: RegistrazioneModelloPlaud
    @Environment(Store.self) private var store
    @State private var sopra = false

    @Environment(\.aperturaNellaZona) private var nellaZona

    private var plaud: PlaudStore { PlaudStore.condiviso }


    private var tuttiDaConfermare: [SpeakerModelloPlaud] {
        let conAzioni = r.voci.filter { !($0.azioni ?? []).isEmpty }
        guard conAzioni.allSatisfy({ $0.puo("si") }) else { return [] }
        let daDire = conAzioni.filter { plaud.esitoVoce($0) == nil }
        return daDire.count >= 2 ? daDire : []
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Button {
                if let z = nellaZona { z.apri(r.id) } else if let url = URL(string: r.link) { NSWorkspace.shared.open(url) }
            } label: {
                HStack(alignment: .firstTextBaseline, spacing: 10) {
                    Text(r.titolo).font(Testo.nome).lineLimit(2).fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: Spazio.fratelli)
                    Text(r.data).font(Testo.secondario).monospacedDigit().foregroundStyle(.secondary)
                    Image(systemName: nellaZona == nil ? "arrow.up.right.square" : "chevron.right")
                        .foregroundStyle(sopra ? TintaPlaud.accento : Color.secondary)
                }
                .padding(.horizontal, 14)
                .padding(.vertical, 10)
                .contentShape(Rectangle())
                .background(sopra ? Superficie.incasso : Color.clear)
            }
            .buttonStyle(.plain)
            .onHover { sopra = $0 }
            .help(nellaZona?.aiuto ?? p.t("aiuto_apri"))
            if let c = r.ricordo { RicordoRegistrazione(p: p, c: c).padding(.horizontal, 14).padding(.bottom, 10) }
            ForEach(r.voci) { v in
                Separatore().padding(.leading, 14)
                VoceChiParla(p: p, v: v)
            }
            if !tuttiDaConfermare.isEmpty {
                Separatore().padding(.leading, 14)
                HStack(spacing: 10) {
                    Button {
                        Task { await plaud.confermaTutte(tuttiDaConfermare, store) }
                    } label: {
                        Label(p.t("chi_parla_tutti_giusti", L.l("Sono tutti giusti", "They're all right")), systemImage: "checkmark.circle")
                    }
                    .help(p.t("aiuto_chi_parla_tutti_giusti", L.l("Conferma il nome di ogni speaker di questa registrazione.", "Confirm the name of each speaker in this recording.")))
                    Spacer(minLength: 0)
                }
                .padding(.horizontal, 14)
                .padding(.vertical, 8)
            }
        }
        .scheda(interno: 0)
    }
}



struct RicordoRegistrazione: View {
    let p: Plaud
    let c: RicordoPlaud

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            if !c.quando.isEmpty {
                Label(c.quando, systemImage: "calendar").font(Testo.secondario.weight(.medium))
            }
            if !c.dove.isEmpty {
                Text(c.dove).fixedSize(horizontal: false, vertical: true)
                    .help(p.t("aiuto_chi_parla_dove", L.l("Dove eri e di cosa si parla, scritto da chi ha letto la registrazione.", "Where you were and what it's about, written by whoever read the recording.")))
            }
            if !c.giornata.isEmpty {
                VStack(alignment: .leading, spacing: 2) {
                    Text(p.t("chi_parla_quel_giorno", L.l("Quel giorno in calendario", "That day in the calendar")))
                        .font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                    ForEach(Array(c.giornata.enumerated()), id: \.offset) { _, e in
                        HStack(alignment: .firstTextBaseline, spacing: 8) {
                            Text(e.ora).monospacedDigit().frame(width: 42, alignment: .leading)
                            Text(e.testo).lineLimit(1).truncationMode(.tail)
                            if e.durante {
                                Text(p.t("chi_parla_mentre_registravi", L.l("mentre registravi", "while you were recording")))
                                    .font(Testo.distintivo).foregroundStyle(TintaPlaud.accento)
                            }
                        }
                        .font(Testo.secondario)
                        .foregroundStyle(e.durante ? Color.primary : Color.secondary)
                    }
                }
            }
            ForEach([c.periodo, c.viaggio].filter { !$0.isEmpty }, id: \.self) { x in
                Text(x).font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
        }
        .padding(10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Superficie.incasso, in: RoundedRectangle(cornerRadius: Raggio.piccolo, style: .continuous))
    }
}



struct VoceChiParla: View {
    let p: Plaud
    let v: SpeakerModelloPlaud
    @Environment(Store.self) private var store
    @State private var altroNome = false
    @State private var nome = ""
    @FocusState private var nelNome: Bool

    private var plaud: PlaudStore { PlaudStore.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline, spacing: 12) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(v.speaker).font(Testo.secondario).foregroundStyle(.secondary)
                    Text(v.minuti).font(Testo.secondario).monospacedDigit().foregroundStyle(.secondary)
                }
                .frame(width: 96, alignment: .leading)
                VStack(alignment: .leading, spacing: 4) {
                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                        if !v.nome.isEmpty { Text(v.nome).font(Testo.nome) }
                        PillolaStato(testo: v.corsia, tinta: v.tinta)
                    }
                    if !v.segni.isEmpty {
                        Text(v.segni.joined(separator: " · ")).font(Testo.secondario).foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    if !v.perche.isEmpty {
                        Text(v.perche).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(2)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
                Spacer(minLength: Spazio.fratelli)
                azioni
            }
            esito
            if altroNome {
                HStack(spacing: 8) {
                    TextField(p.t("domande_nome", L.l("Nome e cognome", "First and last name")), text: $nome)
                        .textFieldStyle(.roundedBorder)
                        .frame(maxWidth: 320)
                        .focused($nelNome)
                        .onSubmit(mandaNome)
                    Button(p.t("domande_scrivi", L.l("Scrivi", "Write")), action: mandaNome)
                        .disabled(nome.trimmingCharacters(in: .whitespaces).isEmpty)
                }
                .padding(.leading, 108)
            }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 8)
    }

    @ViewBuilder private var azioni: some View {
        if plaud.esitoVoce(v) == .inCorso {
            ProgressView().controlSize(.small)
        } else if v.annullabile == true {
            Button(p.t("domande_annulla", L.l("Annulla", "Cancel"))) { Task { await plaud.annullaVoce(v, store) } }
                .help(p.t("aiuto_chi_parla_annulla", L.l("Toglie la risposta data da qui, lo speaker torna com'era.", "Removes the answer given here, the speaker goes back as it was.")))
        } else if !(v.azioni ?? []).isEmpty {
            HStack(spacing: 6) {
                if v.puo("si") {
                    Button { dai("si") } label: { Label(p.t("domande_si", L.l("Sì", "Yes")), systemImage: "checkmark") }
                        .help(p.t("aiuto_chi_parla_si", L.l("Il nome è giusto.", "The name is right.")))
                }
                if v.puo("io") {
                    Button(p.t("chi_parla_sono_io", L.l("Sono io", "It's me"))) { dai("io") }
                }
                Menu(p.t("domande_altre_risposte", L.l("Altro", "Other"))) {
                    if v.puo("no") { Button(p.t("domande_no", L.l("No", "No"))) { dai("no") } }
                    Button(p.t("domande_altro", L.l("Un altro nome", "Another name"))) {
                        altroNome.toggle()
                        nelNome = altroNome
                    }
                    if v.puo("non-cera") { Button(p.t("domande_non_cera", L.l("Non c'era", "Wasn't there"))) { dai("non-cera") } }
                    if v.puo("mista") { Button(p.t("domande_mista", L.l("Più persone", "Several people"))) { dai("mista") } }
                    if v.puo("rumore") { Button(p.t("domande_rumore", L.l("Rumore", "Noise"))) { dai("rumore") } }
                }
                .menuStyle(.borderlessButton)
                .fixedSize()
            }
            .controlSize(.small)
        }
    }

    @ViewBuilder private var esito: some View {
        switch plaud.esitoVoce(v) {
        case .scritta(_, let frase), .tolta(let frase):
            if !frase.isEmpty {
                Text(frase).font(Testo.secondario).foregroundStyle(.secondary).padding(.leading, 108)
            }
        case .nonSo(let frase), .errore(let frase):
            HStack(alignment: .firstTextBaseline, spacing: 6) {
                Image(systemName: Simbolo.attenzione).foregroundStyle(Salute.attenzione.colore)
                Text(frase).fixedSize(horizontal: false, vertical: true)
            }
            .font(Testo.secondario)
            .padding(.leading, 108)
        default:
            EmptyView()
        }
    }

    private func mandaNome() {
        let n = nome.trimmingCharacters(in: .whitespaces)
        guard !n.isEmpty else { return }
        altroNome = false
        dai("altro", nome: n)
    }

    private func dai(_ esito: String, nome: String? = nil) {
        Task { await plaud.rispondiVoce(v, esito: esito, nome: nome, store) }
    }
}





struct ModuloLavoro: View {
    let p: Plaud

    @State private var prossimeMostrate = ModuloLavoro.passoProssime
    private static let passoProssime = 10

    var body: some View {
        if let w = p.lavoro {
            VStack(alignment: .leading, spacing: Spazio.sezioni) {
                VStack(alignment: .leading, spacing: 8) {
                    Text(p.t("modello_in_breve")).font(Testo.secondario.weight(.semibold)).foregroundStyle(TintaPlaud.accento)
                    Text(w.in_breve).font(.title3.weight(.medium)).fixedSize(horizontal: false, vertical: true)
                }
                .scheda(tinta: TintaPlaud.accento)
                if let f = w.fatto, !f.isEmpty {
                    VStack(alignment: .leading, spacing: 10) {
                        TitoloGruppo(titolo: p.t("lavoro_fatto", L.l("Cosa è stato fatto", "What was done")))
                        GrigliaNumeri(numeri: f)
                    }
                }
                mesi(w)
                if let dentro = p.dentro_lavoro {

                    VStack(alignment: .leading, spacing: 10) {
                        TitoloGruppo(titolo: p.t("lavoro_dentro", L.l("Il resto, quando serve", "The rest, when needed")))
                        VStack(alignment: .leading, spacing: 0) {
                            if !w.fatica.isEmpty { Chiuso(titolo: p.t("lavoro_fatica")) { fatica(w) } }
                            if !w.giorni.isEmpty { Chiuso(titolo: p.t("lavoro_giorni")) { giorni(w) } }
                            if !w.prossimo.isEmpty { Chiuso(titolo: p.t("lavoro_prossimo")) { prossimo(w) } }
                            Chiuso(titolo: p.t("lavoro_come_decide", L.l("Come decide chi parla", "How it decides who's speaking"))) { ModuloModello(p: p, soloComeDecide: true) }
                            ForEach(dentro, id: \.self) { id in
                                Chiuso(titolo: p.t("modulo_\(id)")) { ModuloDentro(p: p, id: id) }
                            }
                        }
                        .scheda(interno: 0)
                    }
                } else {
                    if !w.fatica.isEmpty { fatica(w) }
                    if !w.giorni.isEmpty { giorni(w) }
                    if !w.prossimo.isEmpty { prossimo(w) }
                }
            }
        }
    }

    private func mesi(_ w: LavoroPlaud) -> some View {

        let vuote = w.mesi.contains { ($0.vuote ?? 0) > 0 }
        let tutteLeSerie = [p.t("lavoro_lette"), p.t("lavoro_nomi"), p.t("lavoro_in_parte"), p.t("lavoro_da_fare")]
            + (vuote ? [p.t("lavoro_vuote", L.l("Senza voci", "No entries"))] : [])
        let tutteLeTinte = [TintaPlaud.forte, TintaPlaud.mezza, TintaPlaud.tenue, TintaPlaud.neutro]
            + (vuote ? [TintaPlaud.arancio] : [])


        let somme = tutteLeSerie.indices.map { i in
            w.mesi.reduce(0) { $0 + ([$1.lette, $1.nomi, $1.in_parte, $1.da_fare] + (vuote ? [$1.vuote ?? 0] : []))[i] }
        }
        let tenute = tutteLeSerie.indices.filter { somme[$0] > 0 }
        let serie = tenute.isEmpty ? tutteLeSerie : tenute.map { tutteLeSerie[$0] }
        let tinte = tenute.isEmpty ? tutteLeTinte : tenute.map { tutteLeTinte[$0] }
        let quali = tenute.isEmpty ? Array(tutteLeSerie.indices) : tenute
        let mesi = TempoPlaud.mesi(w.mesi.map(\.id)).map(TempoPlaud.etichettaMese)
        return VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: p.t("lavoro_mesi")).help(p.t("aiuto_lavoro_mesi"))
            VStack(alignment: .leading, spacing: 10) {
                if let f = w.frase_mesi, !f.isEmpty { Text(f).fixedSize(horizontal: false, vertical: true) }
                DisposizioneACapo(spazio: 14, fraRighe: 6) {
                    ForEach(serie.indices, id: \.self) { i in Legenda(colore: tinte[i], testo: serie[i]) }
                }
                Chart {
                    ForEach(w.mesi) { m in
                        let mese = TempoPlaud.etichettaMese(m.id)
                        let tutti = [m.lette, m.nomi, m.in_parte, m.da_fare] + (vuote ? [m.vuote ?? 0] : [])
                        let valori = quali.map { tutti[$0] }
                        ForEach(valori.indices, id: \.self) { i in
                            BarMark(x: .value("mese", mese), y: .value("registrazioni", valori[i]))
                                .foregroundStyle(by: .value("serie", serie[i]))
                        }
                    }
                }
                .chartXScale(domain: mesi)
                .chartForegroundStyleScale(domain: serie, range: tinte)
                .chartLegend(.hidden)
                .chartXAxis { AxisMarks { _ in AxisValueLabel(orientation: .verticalReversed) } }
                .frame(height: 220)
            }
            .scheda()
        }
    }

    private func fatica(_ w: LavoroPlaud) -> some View {
        let serie = [p.t("lavoro_giuste"), p.t("lavoro_sbagliate"), p.t("lavoro_senza_nome")]
        let gruppi = w.fatica.reduce(into: [String]()) { a, f in if !a.contains(f.chi) { a.append(f.chi) } }

        let passo = 10
        let massimo = max(passo, w.fatica.map { $0.giuste + $0.sbagliate + $0.senza_nome }.max() ?? 0)
        let fine = (massimo + passo - 1) / passo * passo
        return VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: p.t("lavoro_fatica")).help(p.t("aiuto_lavoro_fatica"))
            VStack(alignment: .leading, spacing: 14) {
                Text(w.frase_fatica).fixedSize(horizontal: false, vertical: true)
                HStack(spacing: 14) {
                    Legenda(colore: TintaPlaud.media, testo: serie[0])
                    Legenda(colore: TintaPlaud.rosa, testo: serie[1])
                    Legenda(colore: TintaPlaud.neutro, testo: serie[2])
                }
                ForEach(gruppi, id: \.self) { chi in
                    let righe = w.fatica.filter { $0.chi == chi }
                    VStack(alignment: .leading, spacing: 6) {
                        Text(chi).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                        Chart {
                            ForEach(righe) { f in
                                BarMark(x: .value("voci", f.giuste), y: .value("tipo", f.tipo))
                                    .foregroundStyle(by: .value("serie", serie[0]))
                                BarMark(x: .value("voci", f.sbagliate), y: .value("tipo", f.tipo))
                                    .foregroundStyle(by: .value("serie", serie[1]))
                                BarMark(x: .value("voci", f.senza_nome), y: .value("tipo", f.tipo))
                                    .foregroundStyle(by: .value("serie", serie[2]))
                            }
                        }
                        .chartXScale(domain: 0...fine)
                        .chartForegroundStyleScale(domain: serie,
                                                   range: [TintaPlaud.media, TintaPlaud.rosa, TintaPlaud.neutro])
                        .chartLegend(.hidden)
                        .frame(height: CGFloat(righe.count) * 30 + 28)
                    }
                }
            }
            .scheda()
        }
    }

    private func giorni(_ w: LavoroPlaud) -> some View {
        let serie = [p.t("lavoro_partite"), p.t("lavoro_chiuse")]

        let giorni = TempoPlaud.giorni(w.giorni.map(\.id)).map(TempoPlaud.etichettaGiorno)
        let ogni = max(1, (giorni.count + 13) / 14)
        let scritti = giorni.enumerated().filter { $0.offset % ogni == 0 }.map(\.element)
        return VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: p.t("lavoro_giorni")).help(p.t("aiuto_lavoro_giorni"))
            VStack(alignment: .leading, spacing: 10) {
                HStack(spacing: 14) {
                    Legenda(colore: TintaPlaud.neutro, testo: serie[0])
                    Legenda(colore: TintaPlaud.media, testo: serie[1])
                }
                Chart {
                    ForEach(w.giorni) { g in
                        let giorno = TempoPlaud.etichettaGiorno(g.id)
                        BarMark(x: .value("giorno", giorno), y: .value("registrazioni", g.partite))
                            .foregroundStyle(by: .value("serie", serie[0]))
                            .position(by: .value("serie", serie[0]))
                        BarMark(x: .value("giorno", giorno), y: .value("registrazioni", g.lette))
                            .foregroundStyle(by: .value("serie", serie[1]))
                            .position(by: .value("serie", serie[1]))
                    }
                    RuleMark(y: .value("obiettivo", w.obiettivo))
                        .lineStyle(StrokeStyle(lineWidth: 1, dash: [4, 3]))
                        .foregroundStyle(.secondary)
                }
                .chartXScale(domain: giorni)
                .chartXAxis { AxisMarks(values: scritti) { _ in AxisValueLabel() } }
                .chartForegroundStyleScale(domain: serie, range: [TintaPlaud.neutro, TintaPlaud.media])
                .chartLegend(.hidden)
                .frame(height: 180)
            }
            .scheda()
        }
    }

    private func prossimo(_ w: LavoroPlaud) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: p.t("lavoro_prossimo"), conteggio: "\(w.prossimo.count)").help(p.t("aiuto_lavoro_prossimo"))
            VStack(spacing: 0) {
                ForEach(Array(w.prossimo.prefix(prossimeMostrate).enumerated()), id: \.element.id) { i, x in
                    if i > 0 { Separatore().padding(.leading, 14) }
                    RigaProssima(p: p, x: x)
                }
            }
            .scheda(interno: 0)
            if w.prossimo.count > prossimeMostrate {
                Button("\(p.t("mostra_altre")) \(min(Self.passoProssime, w.prossimo.count - prossimeMostrate))") {
                    prossimeMostrate += Self.passoProssime
                }
                .frame(maxWidth: .infinity)
            }
        }
    }
}

struct RigaProssima: View {
    let p: Plaud
    let x: ProssimaPlaud
    @State private var sopra = false

    var body: some View {
        Button {
            if let url = URL(string: x.link) { NSWorkspace.shared.open(url) }
        } label: {
            HStack(alignment: .firstTextBaseline, spacing: 12) {
                VStack(alignment: .leading, spacing: 3) {
                    Text(x.titolo).font(Testo.nome).lineLimit(1)
                    Text([x.data, x.durata, L.l("\(x.voci) speaker", "\(x.voci) speakers")].joined(separator: " · "))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                }
                Spacer(minLength: Spazio.fratelli)
                Text(x.tipo).font(Testo.secondario).foregroundStyle(.secondary)
                Image(systemName: "arrow.up.right.square")
                    .foregroundStyle(sopra ? TintaPlaud.accento : Color.secondary)
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 8)
            .contentShape(Rectangle())
            .background(sopra ? Superficie.incasso : Color.clear)
        }
        .buttonStyle(.plain)
        .onHover { sopra = $0 }
        .help(p.t("aiuto_apri"))
    }
}





struct ModuloDomande: View {
    let p: Plaud
    @State private var mostrate = ModuloDomande.passo
    private static let passo = 20

    var body: some View {
        let (righe, altre) = PlaudStore.condiviso.domandeInElenco(mostrate)
        let gia = PlaudStore.condiviso.domandeGiaRisposte
        VStack(alignment: .leading, spacing: 12) {
            if let d = p.domande {
                TitoloGruppo(titolo: p.t("modulo_domande", L.l("Domande", "Questions")),
                             conteggio: ModuloDaNominare.numero(d.totale ?? righe.count + altre))
                    .help(p.t("aiuto_modulo_domande", L.l("Gli speaker su cui serve una tua risposta.", "The speakers that need an answer from you.")))
                VStack(alignment: .leading, spacing: 4) {
                    if !d.frase.isEmpty, !righe.isEmpty { Text(d.frase) }
                }
                .font(Testo.secondario)
                .fixedSize(horizontal: false, vertical: true)
                if righe.isEmpty {
                    HStack(spacing: 8) {
                        Image(systemName: Simbolo.ok).foregroundStyle(Salute.ok.colore)
                        Text(p.t("domande_vuoto", L.l("Nessuna domanda aperta.", "No open questions.")))
                    }
                    .scheda()
                }
                ForEach(righe) { SchedaDomanda(p: p, d: $0) }
                if altre > 0 {
                    Button("\(p.t("mostra_altre")) \(min(Self.passo, altre))") { mostrate += Self.passo }
                        .frame(maxWidth: .infinity)
                } else if !d.altre.isEmpty {
                    Text(d.altre).font(Testo.secondario).foregroundStyle(.secondary)
                }
                if !gia.isEmpty {
                    TitoloGruppo(titolo: p.t("domande_gia_risposte", L.l("Già risposte", "Already answered")), conteggio: ModuloDaNominare.numero(gia.count))
                        .help(p.t("aiuto_domande_gia_risposte", L.l("Restano qui fino al prossimo giro, con Annulla accanto.", "They stay here until the next pass, with Cancel beside them.")))
                        .padding(.top, Spazio.griglia)
                    ForEach(gia) { SchedaDomanda(p: p, d: $0) }
                }
            } else {

                Text(p.t("domande_senza_motore", L.l("Le domande non sono ancora arrivate. Riprova con Rileggi.", "The questions haven't arrived yet. Try again with Re-read.")))
                    .foregroundStyle(.secondary)
                    .scheda()
            }
        }
    }
}

struct SchedaDomanda: View {
    let p: Plaud
    let d: DomandaPlaud
    @Environment(Store.self) private var store
    @State private var altroNome = false
    @State private var nome = ""
    @FocusState private var nelNome: Bool

    private var plaud: PlaudStore { PlaudStore.condiviso }
    private var esito: EsitoDomanda? { plaud.gesti[d.id]?.esito }


    private var alMinuto: String { p.t("domande_al_minuto", L.l("al minuto", "at minute")) }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            testa
            prova
            Separatore()
            risposta
        }
        .scheda()
    }

    private var testa: some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            VStack(alignment: .leading, spacing: 3) {
                Text(d.domanda).font(.title3.weight(.semibold)).fixedSize(horizontal: false, vertical: true)
                Text([d.speaker, d.minuti, d.titolo, d.data].filter { !$0.isEmpty }.joined(separator: " · "))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            Spacer(minLength: Spazio.fratelli)
            if let url = URL(string: d.link), !d.link.isEmpty {
                Button {
                    NSWorkspace.shared.open(url)
                } label: {
                    Label(p.t("domande_apri", p.t("apri")), systemImage: "arrow.up.right.square")
                }
                .buttonStyle(.borderless)
                .fixedSize()
                .help(p.t("aiuto_apri"))
            }
        }
    }

    @ViewBuilder private var prova: some View {
        if !d.scena.isEmpty {
            Text(d.scena).fixedSize(horizontal: false, vertical: true)
        }
        if !d.frase.isEmpty {
            VStack(alignment: .leading, spacing: 2) {
                Text(d.frase.hasPrefix("«") ? d.frase : "«\(d.frase)»").italic().fixedSize(horizontal: false, vertical: true)
                if !d.minuto.isEmpty {
                    Text("\(alMinuto) \(d.minuto)")
                        .font(Testo.secondario).monospacedDigit().foregroundStyle(.secondary)
                }
            }
            .padding(10)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Superficie.incasso, in: RoundedRectangle(cornerRadius: Raggio.piccolo, style: .continuous))
        }
        if !d.da.isEmpty {
            Text(d.da).font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
        }
    }



    @ViewBuilder private var risposta: some View {
        switch esito {
        case .inCorso:
            HStack(spacing: 8) {
                ProgressView().controlSize(.small)
                Text(p.t("domande_in_corso", L.l("Un momento…", "One moment…"))).foregroundStyle(.secondary)
            }
        case .scritta(_, let frase):
            scritta(frase)
        case .tolta(let frase):
            esitoInRiga(frase.isEmpty ? p.t("domande_tolta", L.l("Risposta tolta.", "Answer removed.")) : frase, simbolo: "arrow.uturn.backward",
                        colore: .secondary)
            rispostaOPulsanti
        case .nonSo(let frase), .errore(let frase):
            esitoInRiga(frase, simbolo: Simbolo.attenzione, colore: Salute.attenzione.colore)
            rispostaOPulsanti
        case nil:
            rispostaOPulsanti
        }
    }


    @ViewBuilder private var rispostaOPulsanti: some View {
        if let r = d.risposta { scritta(r.frase) } else { pulsanti }
    }

    private func scritta(_ frase: String) -> some View {
        DisposizioneACapo(spazio: 10, fraRighe: 6) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Image(systemName: "checkmark.circle.fill").foregroundStyle(Salute.ok.colore)
                Text(frase.isEmpty ? p.t("domande_scritta", L.l("Risposta scritta.", "Answer written.")) : frase)
                    .fixedSize(horizontal: false, vertical: true)
            }
            Button(p.t("domande_annulla", L.l("Annulla", "Cancel"))) { Task { await plaud.annulla(d, store) } }
                .help(p.t("aiuto_domande_annulla", L.l("Toglie questa risposta, la domanda torna aperta.", "Removes this answer, the question goes back to open.")))
        }
    }

    private func esitoInRiga(_ frase: String, simbolo: String, colore: Color) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            Image(systemName: simbolo).foregroundStyle(colore)
            Text(frase).fixedSize(horizontal: false, vertical: true)
        }
    }


    private func ammessa(_ esito: String) -> Bool {
        if let e = d.esiti { return e.contains(esito) }
        if d.tipo == "registrazione" { return esito == "scelta" || esito == "non-so" }
        return ["si", "no", "non-cera"].contains(esito) ? !d.proposto.isEmpty : true
    }

    private var altreRisposte: Bool {
        ["altro", "mista", "non-cera", "rumore"].contains(where: ammessa) || d.esiti?.contains("cameriere") == true
    }

    @ViewBuilder private var pulsanti: some View {
        DisposizioneACapo(spazio: 8, fraRighe: 8) {
            if ammessa("si") {
                Button(p.t("domande_si", L.l("Sì", "Yes"))) { dai("si") }.buttonStyle(.borderedProminent)
            }
            if ammessa("no") { Button(p.t("domande_no", L.l("No", "No"))) { dai("no") } }
            if ammessa("scelta") {
                ForEach(Array(d.scelte.enumerated()), id: \.offset) { i, s in
                    Button(s) { dai("scelta", scelta: i + 1) }
                }
            }
            if ammessa("non-so") { Button(p.t("domande_non_so", L.l("Non so", "Don't know"))) { dai("non-so") } }

            if altreRisposte {
                Menu(p.t("domande_altre_risposte", L.l("Altro", "Other"))) {
                    if ammessa("altro") {
                        Button(p.t("domande_altro", L.l("Un altro nome", "Another name"))) {
                            altroNome.toggle()
                            nelNome = altroNome
                        }
                    }
                    if ammessa("mista") { Button(p.t("domande_mista", L.l("Più persone", "Several people"))) { dai("mista") } }
                    if ammessa("non-cera") { Button(p.t("domande_non_cera", L.l("Non c'era", "Wasn't there"))) { dai("non-cera") } }
                    if ammessa("rumore") { Button(p.t("domande_rumore", L.l("Rumore", "Noise"))) { dai("rumore") } }

                    if d.esiti?.contains("cameriere") == true {
                        Button(p.t("domande_cameriere", L.l("Cameriere", "Waiter"))) { dai("cameriere") }
                    }
                }
                .menuStyle(.borderlessButton)
                .fixedSize()
            }
        }
        if altroNome {
            HStack(spacing: 8) {
                TextField(p.t("domande_nome", L.l("Nome e cognome", "First and last name")), text: $nome)
                    .textFieldStyle(.roundedBorder)
                    .frame(maxWidth: 320)
                    .focused($nelNome)
                    .onSubmit(mandaNome)
                Button(p.t("domande_scrivi", L.l("Scrivi", "Write")), action: mandaNome)
                    .disabled(nome.trimmingCharacters(in: .whitespaces).isEmpty)
            }
        }

        if ammessa("testo") {
            HStack(spacing: 8) {
                TextField(p.t("domande_testo", L.l("Chi c'era e chi è chi", "Who was there and who's who")), text: $nome, axis: .vertical)
                    .textFieldStyle(.roundedBorder)
                    .lineLimit(1...3)
                    .frame(maxWidth: 520)
                    .onSubmit(mandaTesto)
                Button(p.t("domande_scrivi", L.l("Scrivi", "Write")), action: mandaTesto)
                    .disabled(nome.trimmingCharacters(in: .whitespaces).count < 2)
            }
        }
    }

    private func mandaTesto() {
        let n = nome.trimmingCharacters(in: .whitespacesAndNewlines)
        guard n.count >= 2 else { return }
        dai("testo", nome: n)
    }

    private func mandaNome() {
        let n = nome.trimmingCharacters(in: .whitespaces)
        guard !n.isEmpty else { return }
        altroNome = false
        dai("altro", nome: n)
    }

    private func dai(_ esito: String, scelta: Int? = nil, nome: String? = nil) {
        Task { await plaud.rispondi(d, RispostaDomanda(esito: esito, scelta: scelta, nome: nome), store) }
    }
}


struct DisposizioneACapo: Layout {
    var spazio: CGFloat = 8
    var fraRighe: CGFloat = 8

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let m = misura(proposal.width ?? .infinity, subviews)
        return CGSize(width: m.larga, height: m.alta)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        for (i, r) in misura(bounds.width, subviews).posti.enumerated() {
            subviews[i].place(at: CGPoint(x: bounds.minX + r.minX, y: bounds.minY + r.minY), anchor: .topLeading,
                              proposal: ProposedViewSize(r.size))
        }
    }

    private func misura(_ larghezza: CGFloat, _ viste: Subviews) -> (posti: [CGRect], larga: CGFloat, alta: CGFloat) {
        var posti: [CGRect] = []
        var righe: [Range<Int>] = []
        var x: CGFloat = 0, y: CGFloat = 0, alta: CGFloat = 0, larga: CGFloat = 0, inizio = 0
        for (i, v) in viste.enumerated() {
            var s = v.sizeThatFits(.unspecified)
            if s.width > larghezza { s = v.sizeThatFits(ProposedViewSize(width: larghezza, height: nil)) }
            if x > 0, x + s.width > larghezza {
                righe.append(inizio..<i)
                inizio = i
                y += alta + fraRighe
                x = 0
                alta = 0
            }
            posti.append(CGRect(origin: CGPoint(x: x, y: y), size: s))
            x += s.width + spazio
            alta = max(alta, s.height)
            larga = max(larga, x - spazio)
        }
        righe.append(inizio..<viste.count)

        for r in righe {
            let h = posti[r].map(\.height).max() ?? 0
            for i in r { posti[i].origin.y += (h - posti[i].height) / 2 }
        }
        return (posti, larga, y + alta)
    }
}
