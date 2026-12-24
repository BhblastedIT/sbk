import Charts
import SwiftUI








struct DiscoStatoMac: View {
    let m: StatoMac
    let d: DiscoMac

    let prima: Disco?
    @State private var comeAperto = AsseMac.apertiNelBanco
    @State private var scelto: Date?

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            testa
            storia
            chiRiempie
            come
        }
    }

    private var tono: String {
        switch d.salute {
        case "attenzione": "attenzione"
        case "errore": "errore"
        default: "neutro"
        }
    }

    private func gb(_ x: Double) -> String {
        AsseMac.intero(x) + " GB"
    }



    private var testa: some View {
        let colore = tono == "neutro" ? Color.primary : DashboardStatoMac.colore(tono)
        return VStack(alignment: .leading, spacing: 10) {
            Text(m.p("numero_disco_titolo", "Disco", "Disk")).font(Testo.titoloGruppo).foregroundStyle(.secondary)
            Text(d.frase ?? d.libero_gb.map { gb($0) } ?? "")
                .font(.title2.weight(.semibold)).monospacedDigit().foregroundStyle(colore)
            if let l = d.libero_gb, let t = d.totale_gb, t > 0 {
                BarraVolume(libero: l, totale: t, soglie: d.soglie ?? [:], tono: tono)
            }
            if let f = d.frase_testa, !f.isEmpty, d.storia_letta != false {


                let t = d.tono_testa ?? "neutro"
                Text(f).font(Testo.corpo)
                    .foregroundStyle(t == "neutro" ? Color.secondary : DashboardStatoMac.colore(t))
                    .fixedSize(horizontal: false, vertical: true)
            } else if let c = m.adesso?.verdetto?.chiede, !c.isEmpty, tono != "neutro" {

                Text(c).font(Testo.secondario).foregroundStyle(DashboardStatoMac.colore(tono))
            }
            if d.storia_letta == false {
                Text(m.p("non_letto_disco", "La storia del disco non si legge.", "The disk history could not be read."))
                    .font(Testo.corpo).foregroundStyle(.secondary)
            } else if d.frase_testa?.isEmpty == false {
                EmptyView()
            } else if let r = d.frase_ritmo {
                Text(r).font(Testo.corpo).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            } else if let n = m.adesso?.numeri?.disco?.nota {
                Text(n).font(Testo.corpo).foregroundStyle(.secondary)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .scheda(tinta: tono == "neutro" ? nil : DashboardStatoMac.colore(tono))
    }



    private struct Punto: Identifiable {
        let id: Int
        let t: Date
        let gb: Double
        let tratto: Int
    }

    private var punti: [Punto] {

        let tot = max(1, d.totale_gb ?? 1)
        return (d.storia ?? []).enumerated().compactMap { i, p in
            p.gb.map { Punto(id: i, t: AsseMac.data(p.t), gb: max(0, min(tot, $0)), tratto: p.tratto ?? 0) }
        }
    }



    private func finestra(_ pp: [Punto]) -> (ClosedRange<Date>, (Date, Double)?)? {
        guard let primo = pp.first, let ultimo = pp.last else { return nil }
        let largo = max(3600, ultimo.t.timeIntervalSince(primo.t))
        guard let fine = d.proiezione?.fine_t.map(AsseMac.data), fine > ultimo.t else {
            return (primo.t...ultimo.t.addingTimeInterval(largo * 0.03), nil)
        }
        let spazio = min(fine.timeIntervalSince(ultimo.t), largo * 0.5)
        let arrivo = ultimo.t.addingTimeInterval(spazio)

        let frazione = spazio / fine.timeIntervalSince(ultimo.t)
        let y = max(0, ultimo.gb * (1 - frazione))
        return (primo.t...arrivo.addingTimeInterval(largo * 0.03), (arrivo, y))
    }

    private var lineeSoglia: [(Double, String, Color)] {
        guard let t = d.totale_gb else { return [] }
        var r: [(Double, String, Color)] = []

        if let a = d.soglie?["attenzione_pct"] {
            r.append((t * a / 100, m.p("disco_soglia_attenzione", "da guardare sotto il {n}% libero", "worth a look below {n}% free",
                                       ["n": "\(AsseMac.int(a))"]), .orange))
        }
        if let e = d.soglie?["errore_pct"] {
            r.append((t * e / 100, m.p("disco_soglia_errore", "critico sotto il {n}% libero", "critical below {n}% free",
                                       ["n": "\(AsseMac.int(e))"]), .red))
        }
        return r
    }

    @ViewBuilder private var storia: some View {
        let pp = punti


        if d.storia_letta != false, !pp.isEmpty, let (dom, arrivo) = finestra(pp), let totale = d.totale_gb, totale > 0 {
            VStack(alignment: .leading, spacing: 8) {
                Text(m.p("disco_storia_titolo", "Spazio libero, ultimi 7 giorni", "Free space, last 7 days")).font(Testo.titoloGruppo)
                legenda(arrivo != nil)
                grafico(pp, dom: dom, arrivo: arrivo, totale: totale).frame(height: 220)
                if let f = d.frase_buchi { Text(f).font(Testo.secondario).foregroundStyle(.secondary) }
                Text(L.l("GB come li conta il Finder, 1 GB è un miliardo di byte. La memoria si conta in un altro modo e non sta su questo asse.",
                         "GB as the Finder counts them, 1 GB is a billion bytes. Memory is counted another way and is not on this axis."))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            .scheda()
        } else if d.storia == nil && d.storia_letta != false {


            Label(m.p("disco_figura_manca", "Il grafico del disco adesso non si può disegnare.",
                      "The disk chart can't be drawn right now."), systemImage: "questionmark.circle")
                .font(Testo.secondario).foregroundStyle(.secondary)
        }
    }

    private func legenda(_ conProiezione: Bool) -> some View {
        HStack(spacing: 14) {
            HStack(spacing: 5) {
                RoundedRectangle(cornerRadius: 2).fill(Color.blue.opacity(0.5)).frame(width: 12, height: 10)
                Text(L.l("libero", "free"))
            }
            if conProiezione {
                HStack(spacing: 5) {
                    Rectangle().fill(.clear).frame(width: 14, height: 2)
                        .overlay(Rectangle().stroke(Color.blue, style: StrokeStyle(lineWidth: 1.4, dash: [4, 3])).frame(height: 0.5))
                    Text(L.l("a questo ritmo", "at this pace"))
                }
            }
            ForEach(Array(lineeSoglia.enumerated()), id: \.offset) { _, s in
                HStack(spacing: 5) {
                    Rectangle().fill(.clear).frame(width: 14, height: 2)
                        .overlay(Rectangle().stroke(s.2, style: StrokeStyle(lineWidth: 1.2, dash: [3, 2])).frame(height: 0.5))
                    Text(s.1).foregroundStyle(s.2)
                }
            }
            if !(d.buchi ?? []).isEmpty {
                HStack(spacing: 5) {
                    RoundedRectangle(cornerRadius: 2).fill(Color.secondary.opacity(0.1)).frame(width: 12, height: 10)

                    Text(d.frase_buchi_ore ?? oreSenzaDato.map {
                        $0 == 1 ? m.p("ore_senza_dato_1", "Nessun dato per 1 ora", "No data for 1 h")
                            : m.p("ore_senza_dato_n", "Nessun dato per {n} ore", "No data for {n} h", ["n": "\($0)"])
                    } ?? m.p("nessun_dato", "Nessun dato", "No data"))
                }
            }
        }
        .font(Testo.secondario).foregroundStyle(.secondary)
        .lineLimit(1)
    }


    private var oreSenzaDato: Int? {
        let s = (d.buchi ?? []).reduce(0.0) { $0 + max(0, $1.a - $1.da) }
        let h = AsseMac.int(s / 3600)
        return h >= 1 ? h : nil
    }

    private func grafico(_ pp: [Punto], dom: ClosedRange<Date>, arrivo: (Date, Double)?, totale: Double) -> some View {
        let ultimo = pp.last
        return Chart {


            ForEach(Array((d.buchi ?? []).enumerated()), id: \.offset) { _, b in
                RectangleMark(xStart: .value("da", AsseMac.data(b.da)), xEnd: .value("a", AsseMac.data(b.a)),
                              yStart: .value("basso", 0), yEnd: .value("alto", totale))
                    .foregroundStyle(Color.secondary.opacity(0.035))
            }
            ForEach(Array(lineeSoglia.enumerated()), id: \.offset) { _, s in
                RuleMark(y: .value("soglia", s.0))
                    .lineStyle(StrokeStyle(lineWidth: 1, dash: [4, 3]))
                    .foregroundStyle(s.2.opacity(0.8))
            }
            ForEach(pp) { p in



                AreaMark(x: .value("ora", p.t), y: .value("libero", p.gb), series: .value("tratto", "area"),
                         stacking: .unstacked)
                    .foregroundStyle(Color.blue.opacity(0.18))
                LineMark(x: .value("ora", p.t), y: .value("libero", p.gb), series: .value("tratto", "l\(p.tratto)"))
                    .foregroundStyle(Color.blue)
                    .lineStyle(StrokeStyle(lineWidth: 1.5))
            }
            if let u = ultimo, let arrivo {
                LineMark(x: .value("ora", u.t), y: .value("libero", u.gb), series: .value("tratto", "proiezione"))
                    .foregroundStyle(Color.blue)
                    .lineStyle(StrokeStyle(lineWidth: 1.4, dash: [4, 3]))
                LineMark(x: .value("ora", arrivo.0), y: .value("libero", arrivo.1), series: .value("tratto", "proiezione"))
                    .foregroundStyle(Color.blue)
                    .lineStyle(StrokeStyle(lineWidth: 1.4, dash: [4, 3]))
                PointMark(x: .value("ora", arrivo.0), y: .value("libero", arrivo.1))
                    .foregroundStyle(Color.blue.opacity(0.6)).symbolSize(16)
            }
            if let u = ultimo {

                PointMark(x: .value("ora", u.t), y: .value("libero", u.gb))
                    .foregroundStyle(Color.blue).symbolSize(22)
                    .annotation(position: arrivo == nil ? .top : .topLeading, spacing: 4) {
                        Text(d.libero_testo ?? gb(u.gb)).font(.caption.weight(.semibold)).monospacedDigit()
                    }


                if arrivo != nil, let testo = giorniTesto {
                    PointMark(x: .value("ora", u.t), y: .value("libero", u.gb))
                        .opacity(0)
                        .annotation(position: .topTrailing, spacing: 4) {
                            Text(testo).font(.caption.weight(.medium)).foregroundStyle(.blue)
                        }
                }
            }
            if let scelto, let p = pp.min(by: { abs($0.t.timeIntervalSince(scelto)) < abs($1.t.timeIntervalSince(scelto)) }) {
                RuleMark(x: .value("scelto", p.t))
                    .foregroundStyle(Color.secondary.opacity(0.5))
                    .annotation(position: .top, alignment: .center, spacing: 0,
                                overflowResolution: .init(x: .fit(to: .chart), y: .fit(to: .chart))) {
                        VStack(alignment: .leading, spacing: 1) {
                            Text(p.t.formatted(.dateTime.month(.abbreviated).day().hour().minute().locale(AsseMac.locale)))
                                .font(Testo.secondario.weight(.semibold))
                            Text(L.l("\(gb(p.gb)) liberi", "\(gb(p.gb)) free")).font(Testo.secondario)
                        }
                        .padding(6)
                        .background(Superficie.scheda, in: RoundedRectangle(cornerRadius: Raggio.piccolo))
                        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo).strokeBorder(Superficie.bordo))
                    }
            }
        }
        .chartXScale(domain: dom)
        .chartYScale(domain: 0...totale)
        .chartYAxis {
            AxisMarks(position: .leading, values: tacche(totale)) { x in
                AxisGridLine(stroke: StrokeStyle(lineWidth: 0.5)).foregroundStyle(Superficie.traccia)
                AxisValueLabel {
                    Text(AsseMac.intero(x.as(Double.self) ?? 0)).font(.caption).monospacedDigit()
                }
            }
        }
        .chartXAxis { AsseMac.giorni(dom, etichette: true) }
        .chartXSelection(value: $scelto)
        .environment(\.locale, AsseMac.locale)

        .chartPlotStyle { $0.clipped() }
    }



    private var giorniTesto: String? {
        if let t = d.giorni_testo, !t.isEmpty { return t }
        guard let g = d.giorni_autonomia, g.isFinite else { return nil }
        let n = String(format: "%.0f", min(1e9, max(0, g)))
        return n == "1" ? m.p("giorni_circa_1", "circa 1 giorno", "about 1 day")
            : m.p("giorni_circa_n", "circa {n} giorni", "about {n} days", ["n": n])
    }


    private func tacche(_ totale: Double) -> [Double] {
        let grezzo = totale / 4
        let p = pow(10, floor(log10(max(1, grezzo))))
        let passo = [1.0, 2, 5, 10].map { $0 * p }.first { $0 >= grezzo } ?? grezzo
        var r: [Double] = []
        var x = 0.0
        while x < totale - passo * 0.3 {
            r.append(x)
            x += passo
        }
        return r + [totale]
    }



    private var chiRiempie: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(m.p("disco_chi_riempie", "Chi lo riempie", "What fills it")).font(Testo.titoloGruppo)
                .foregroundStyle(.secondary)

            Capsule().fill(Superficie.traccia).frame(height: 10)
            Label(d.chi_riempie ?? m.p("disco_chi_manca", "Non si misura ancora dal vivo", "Not measured live yet"),
                  systemImage: "clock")
                .font(Testo.secondario).foregroundStyle(.secondary)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .scheda()
    }



    private var come: some View {
        ApribileSulTitolo(titolo: m.p("disco_come_si_guarda", "Come si guarda lo spazio", "How disk space is watched"),
                          aperto: $comeAperto, font: Testo.titoloGruppo) {
            VStack(alignment: .leading, spacing: 10) {
                if let f = fraseSoglie {
                    Text(f).font(Testo.secondario).fixedSize(horizontal: false, vertical: true)

                    RimandoImpostazioni(testo: L.l("Cambia nelle Impostazioni", "Change in Settings"),
                                        sezione: "mac", foglio: "disco")
                }
                if let f = fraseRitmoOre {
                    Text(f).font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
                }



            }
            .padding(.top, 10)
        }
    }


    private var fraseSoglie: String? {
        if let f = d.frase_soglie, !f.isEmpty { return f }
        guard let s = d.soglie, let a = s["attenzione_pct"], let e = s["errore_pct"] else { return nil }
        var v = ["a": "\(AsseMac.int(a))", "e": "\(AsseMac.int(e))"]
        if let ga = s["autonomia_attenzione_giorni"], let ge = s["autonomia_errore_giorni"] {
            v["ga"] = "\(AsseMac.int(ga))"
            v["ge"] = "\(AsseMac.int(ge))"
            return m.p("disco_soglie_frase",
                       "Il disco è da guardare sotto il {a}% libero, o quando al ritmo degli ultimi 7 giorni restano meno di {ga} giorni. È critico sotto il {e}% libero, o con meno di {ge} giorni. Le soglie si cambiano nelle Impostazioni.",
                       "The disk is worth a look below {a}% free, or when at the pace of the last 7 days fewer than {ga} days are left. It is critical below {e}% free, or with fewer than {ge} days. The thresholds are changed in Settings.",
                       v)
        }
        return m.p("disco_soglie_frase_senza_giorni",
                   "Il disco è da guardare sotto il {a}% libero ed è critico sotto il {e}% libero. Le soglie si cambiano nelle Impostazioni.",
                   "The disk is worth a look below {a}% free and is critical below {e}% free. The thresholds are changed in Settings.",
                   v)
    }


    private var fraseRitmoOre: String? {
        if let f = d.frase_ritmo_ore, !f.isEmpty { return f }
        guard let r = d.ritmo_gb_ora, r > 0, r.isFinite else { return nil }
        let x = r.formatted(.number.precision(.fractionLength(1)).locale(AsseMac.locale))
        guard let n = d.ritmo_ore_punti.map({ AsseMac.int($0) }) else {
            return m.p("disco_ritmo_ore_senza_n", "Nelle ultime tre ore è sceso di circa {gb} GB l'ora.",
                       "In the last three hours it went down about {gb} GB an hour.", ["gb": x])
        }
        if n == 1 {
            return m.p("disco_ritmo_ore_1", "Nelle ultime tre ore è sceso di circa {gb} GB l'ora, su 1 misura.",
                       "In the last three hours it went down about {gb} GB an hour, over 1 reading.", ["gb": x])
        }
        return m.p("disco_ritmo_ore_n", "Nelle ultime tre ore è sceso di circa {gb} GB l'ora, su {n} misure.",
                   "In the last three hours it went down about {gb} GB an hour, over {n} readings.", ["gb": x, "n": "\(n)"])
    }
}





struct BarraVolume: View {
    let libero: Double
    let totale: Double
    let soglie: [String: Double]
    let tono: String

    private var colore: Color { tono == "neutro" ? .blue : DashboardStatoMac.colore(tono) }

    var body: some View {
        let usato = max(0, min(1, (totale - libero) / totale))
        VStack(alignment: .leading, spacing: 4) {
            GeometryReader { g in
                ZStack(alignment: .leading) {
                    HStack(spacing: 2) {
                        Rectangle().fill(Color.primary.opacity(0.22)).frame(width: max(0, g.size.width * usato - 1))

                        Rectangle().fill(colore.opacity(tono == "neutro" ? 0.5 : 0.85))
                    }
                    .clipShape(RoundedRectangle(cornerRadius: 4))
                    ForEach(Array(segni.enumerated()), id: \.offset) { _, s in
                        Rectangle().fill(s.1).frame(width: 2, height: 22)
                            .offset(x: g.size.width * (1 - s.0 / 100) - 1)
                    }
                }
            }
            .frame(height: 16)

            GeometryReader { g in
                ZStack(alignment: .topLeading) {
                    Text(L.l("usato, in grigio · libero, in colore", "used, in grey · free, in colour")).foregroundStyle(.secondary)
                    ForEach(Array(segni.enumerated()), id: \.offset) { _, s in
                        Text(L.l("\(AsseMac.int(s.0))% libero", "\(AsseMac.int(s.0))% free")).foregroundStyle(s.1)
                            .fixedSize()
                            .position(x: g.size.width * (1 - s.0 / 100), y: 7)
                    }
                }
            }
            .frame(height: 14)
            .font(.caption)
        }
    }

    private var segni: [(Double, Color)] {
        var r: [(Double, Color)] = []
        if let a = soglie["attenzione_pct"] { r.append((a, .orange)) }
        if let e = soglie["errore_pct"] { r.append((e, .red)) }
        return r
    }
}
