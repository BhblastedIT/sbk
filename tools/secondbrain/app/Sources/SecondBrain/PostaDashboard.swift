import Charts
import SwiftUI










struct DashboardPosta: View {
    let posta: Posta
    @Environment(Store.self) private var store

    var body: some View {

        VStack(alignment: .leading, spacing: 14) {
            let nonLetta = store.contoPosta == nil && !store.contoInLettura



            let alPosto = nonLetta && posta.tonoVerdetto == Tono.neutro.rawValue
            VerdettoPosta(posta: posta, righe: RigheArrivo.righe(posta: posta, conto: store.contoPosta, store: store),
                          tonoMinimo: nonLetta ? Tono.attenzione.rawValue : nil, arrivoNonLetto: alPosto)
            if nonLetta, !alPosto {




                HStack(alignment: .firstTextBaseline, spacing: Spazio.fratelli) {
                    Label(posta.t("conto_non_letto"), systemImage: Simbolo.attenzione)
                        .font(Testo.secondario)
                        .foregroundStyle(Tono.attenzione.colore)
                        .fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: Spazio.fratelli)
                    Button(posta.t("rileggi")) { Task { await store.caricaContoPosta(rileggi: true) } }
                        .disabled(store.contoInLettura || store.gestiSpentiNelBanco)
                        .help(posta.t("aiuto_rileggi"))
                }
            }
            let t = (store.contoPosta?.tessere ?? []) + (posta.tessere ?? [])
            if !t.isEmpty {
                FilaTessere(tessere: t, noteACapo: true) { x in
                    guard let v = VistaPosta(salto: x.azione?.arg), x.azione?.tipo == "vista" else { return nil }
                    return { store.vistaPosta = v }
                }
            }
            if let c = store.contoPosta { FiguraCasellePosta(posta: posta, conto: c) }
            ColonnePosta(posta: posta, conto: store.contoPosta)
        }
    }
}



enum RigheArrivo {
    @MainActor
    static func righe(posta: Posta, conto: ContoPosta?, store: Store) -> [RigaVerdetto] {
        var r: [RigaVerdetto] = []
        if let c = conto {
            r.append(RigaVerdetto(testo: "\(c.frase) \(c.letto)"))
            if let n = c.riga_nuovi, !n.isEmpty {

                let testo = n.hasSuffix("›") ? String(n.dropLast()).trimmingCharacters(in: .whitespaces) : n
                r.append(RigaVerdetto(testo: testo, azione: { store.vistaPosta = .nuovi }))
            }
        }
        return r
    }
}







struct FiguraCasellePosta: View {
    let posta: Posta
    let conto: ContoPosta
    @State private var trentaGiorni = false

    private struct Pezzo: Identifiable {
        let id: String
        let casella: String
        let parte: String
        let n: Int
        let ultimo: Bool
        let totale: Int
    }

    private var lette: [CasellaConto] { conto.caselle.filter(\.letta) }
    private var conLaStoria: Bool { (conto.serie?.giorni_letti ?? 0) >= 2 }

    private var vecchie: String { posta.testi["legenda_vecchie"] ?? L.l("da più di un mese", "older than a month") }
    private var recenti: String { posta.testi["legenda_recenti"] ?? L.l("ultimi 30 giorni", "last 30 days") }


    private var pezzi: [Pezzo] {
        lette.flatMap { k -> [Pezzo] in
            guard let r = k.recenti else {
                return [Pezzo(id: k.id + "|tutta", casella: k.nome, parte: recenti, n: k.in_arrivo, ultimo: true, totale: k.in_arrivo)]
            }
            return [Pezzo(id: k.id + "|v", casella: k.nome, parte: vecchie, n: k.oltre_un_mese, ultimo: false, totale: k.in_arrivo),
                    Pezzo(id: k.id + "|r", casella: k.nome, parte: recenti, n: r, ultimo: true, totale: k.in_arrivo)]
        }
    }

    var body: some View {
        let nelTempo = conLaStoria && trentaGiorni
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .firstTextBaseline) {
                Text(nelTempo ? posta.t("figura_tempo") : posta.t("figura_caselle")).font(Testo.titoloGruppo)
                Spacer(minLength: Spazio.fratelli)
                if conLaStoria {
                    Picker("", selection: $trentaGiorni) {
                        Text(posta.t("figura_adesso")).tag(false)
                        Text(posta.t("figura_30g")).tag(true)
                    }
                    .pickerStyle(.segmented)
                    .labelsHidden()
                    .fixedSize()
                }
            }
            if nelTempo, let s = conto.serie {
                FiguraTempoPosta(posta: posta, serie: s)
            } else if !lette.isEmpty {
                barre
            }
            ForEach(conto.caselle.filter { !$0.letta }) { k in
                RigaNonSiLegge(testo: "\(k.nome) · \(k.frase)")
            }
        }
        .scheda()
        .help(posta.t("aiuto_posta_in_arrivo"))
    }

    private var barre: some View {
        Chart(pezzi) { p in
            BarMark(x: .value("posta", p.n), y: .value("casella", p.casella))
                .foregroundStyle(by: .value("parte", p.parte))
                .annotation(position: .trailing, alignment: .leading, spacing: 6) {
                    if p.ultimo {
                        Text("\(p.totale)").font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary)
                    }
                }
        }

        .chartForegroundStyleScale([vecchie: Color.gray.opacity(0.55), recenti: Color.accentColor.opacity(0.75)])
        .chartLegend(position: .bottom, alignment: .leading)
        .chartXAxis {
            AxisMarks { v in
                AxisGridLine()
                AxisValueLabel { if let n = v.as(Int.self) { Text(Cifre.nellaLingua(n)) } }
            }
        }
        .frame(height: CGFloat(max(1, lette.count)) * 28 + 44)
    }
}







struct FiguraTempoPosta: View {
    let posta: Posta
    let serie: SeriePosta

    private struct Punto: Identifiable {
        let id: String
        let giorno: Date
        let n: Int
        let casella: String
        let tratto: String
    }

    private static let giorno: DateFormatter = {
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = TimeZone.current
        f.dateFormat = "yyyy-MM-dd"
        return f
    }()


    private static func etichetta(_ d: Date) -> String {
        let f = DateFormatter()
        f.locale = Locale(identifier: L.inglese ? "en_US" : "it_IT")
        f.setLocalizedDateFormatFromTemplate("dMMM")
        return f.string(from: d)
    }


    private var caselle: [String] { serie.caselle.map(\.nome) }


    private static let toni: [Color] = [
        Color.accentColor, Color(nsColor: .secondaryLabelColor), Color.accentColor.opacity(0.5),
        Color(nsColor: .tertiaryLabelColor), Color.primary.opacity(0.8),
    ]
    private static let forme: [BasicChartSymbolShape] = [.circle, .square, .triangle, .diamond, .pentagon]


    private var punti: [Punto] {
        serie.caselle.flatMap { c -> [Punto] in
            var tratto = 0
            var r: [Punto] = []
            for (i, p) in c.punti.enumerated() {
                guard i < serie.giorni.count, let d = Self.giorno.date(from: serie.giorni[i]) else { continue }
                if let n = p {
                    r.append(Punto(id: "\(c.id)|\(i)", giorno: d, n: n, casella: c.nome, tratto: "\(c.id)#\(tratto)"))
                } else {
                    tratto += 1
                }
            }
            return r
        }
    }

    var body: some View {
        let letti = serie.giorni_letti ?? 0
        if let v = serie.frase_vuota, !v.isEmpty {
            RigaNonSiLegge(testo: v)
        } else if letti < 2 {
            if let b = serie.frase_buchi, !b.isEmpty { RigaNonSiLegge(testo: b) }
        } else {
            VStack(alignment: .leading, spacing: 8) {
                Chart(punti) { p in
                    LineMark(x: .value("giorno", p.giorno, unit: .day), y: .value("posta", p.n),
                             series: .value("tratto", p.tratto))
                        .foregroundStyle(by: .value("casella", p.casella))
                        .interpolationMethod(.linear)
                    PointMark(x: .value("giorno", p.giorno, unit: .day), y: .value("posta", p.n))
                        .foregroundStyle(by: .value("casella", p.casella))
                        .symbol(by: .value("casella", p.casella))
                        .symbolSize(14)
                }
                .chartYScale(domain: 0...max(1, (punti.map(\.n).max() ?? 1)))



                .chartForegroundStyleScale(domain: caselle, range: caselle.indices.map { Self.toni[$0 % Self.toni.count] })
                .chartSymbolScale(domain: caselle, range: caselle.indices.map { Self.forme[$0 % Self.forme.count] })
                .chartXAxis {
                    AxisMarks(values: .stride(by: .day, count: 7)) { v in
                        AxisGridLine()
                        AxisValueLabel { if let d = v.as(Date.self) { Text(Self.etichetta(d)) } }
                    }
                }
                .chartLegend(position: .bottom, alignment: .leading)
                .frame(height: 180)
                if let b = serie.frase_buchi, !b.isEmpty {
                    Text(b).font(Testo.secondario).foregroundStyle(.secondary)
                }
            }
        }
    }
}





struct ColonnePosta: View {
    let posta: Posta
    let conto: ContoPosta?
    @Environment(Store.self) private var store

    var body: some View {

        HStack(alignment: .top, spacing: 12) {
            if !posta.storia.isEmpty { storia.frame(maxWidth: .infinity, alignment: .topLeading) }
            if let conto { nuovi(conto).frame(maxWidth: .infinity, alignment: .topLeading) }
        }
    }

    private var storia: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(posta.t("storia")).font(Testo.titoloGruppo)
            ForEach(Array(posta.storia.prefix(3).enumerated()), id: \.offset) { _, v in
                VStack(alignment: .leading, spacing: Spazio.righeTesto) {
                    Text(v.quando).font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary)
                    Text(v.frase).fixedSize(horizontal: false, vertical: true)
                }
            }
            rimando(posta.testi["tutto"] ?? L.l("Tutto ›", "All of it ›")) { store.vistaPosta = .regole }
        }
        .scheda()
    }

    private func nuovi(_ c: ContoPosta) -> some View {

        let primi = c.nuovi.sorted { ($0.mail, $1.mittente) > ($1.mail, $0.mittente) }.prefix(3)
        return VStack(alignment: .leading, spacing: 8) {
            Text(posta.testi["colonna_nuovi"] ?? L.l("Mittenti nuovi con più mail", "New senders with the most mail"))
                .font(Testo.titoloGruppo)
            if primi.isEmpty {
                Text(posta.t("nessun_nuovo")).font(Testo.secondario).foregroundStyle(.secondary)
            }
            ForEach(Array(primi)) { n in
                HStack(alignment: .firstTextBaseline, spacing: 10) {
                    VStack(alignment: .leading, spacing: Spazio.righeTesto) {
                        Text(n.mittente).lineLimit(1).truncationMode(.middle)
                        Text(posta.caselle.first(where: { $0.id == n.casella })?.nome ?? n.casella)
                            .font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)
                    }
                    Spacer(minLength: Spazio.fratelli)
                    Text(posta.mail(n.mail)).font(Testo.cifreInColonna).foregroundStyle(.secondary)
                        .help(posta.t("aiuto_mail_in_arrivo"))
                }
            }
            if !primi.isEmpty {
                rimando(posta.testi["tutti"] ?? L.l("Tutti ›", "All of them ›")) { store.vistaPosta = .nuovi }
            }
        }
        .scheda()
    }


    private func rimando(_ testo: String, _ azione: @escaping @MainActor () -> Void) -> some View {
        Button(action: azione) { Text(testo).font(Testo.secondario) }
            .buttonStyle(.link)
    }
}
