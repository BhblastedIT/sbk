import Charts
import SwiftUI










struct RegoleStatoMacVista: View {
    let m: StatoMac
    let r: RegoleStatoMac
    let stato: Stato
    @Environment(Store.self) private var store

    @State private var aperte: Set<String> = AsseMac.apertiNelBanco ? ["*"] : []
    @State private var sempreAperte = AsseMac.apertiNelBanco
    @State private var comeAperto = AsseMac.apertiNelBanco

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            testa
            scelte
            sistemate
            striscia

            if let s = store.strumenti {
                ForEach(Array(RegistroSezioni.inStatoDelMac.enumerated()), id: \.offset) { _, pezzo in
                    pezzo(stato, s.automatismi)
                }
            }
            come
        }
    }



    private var testa: some View {
        let num = m.adesso?.numeri?.regole
        var valore: String? = num?.valore
        if valore == nil, let ok = r.a_posto, let n = r.totale {
            valore = m.p("numero_regole_valore", "{ok} su {n} a posto", "{ok} of {n} fine", ["ok": "\(ok)", "n": "\(n)"])
        }
        let nota = m.adesso?.scelte_tue?.frase ?? num?.nota

        let titolo = valore == nil ? (r.frase_conto ?? num?.titolo) : num?.titolo
        return VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .firstTextBaseline, spacing: 10) {
                Text(titolo ?? m.p("numero_regole_titolo", "Regole del Mac", "Mac rules"))
                    .font(Testo.titoloGruppo).foregroundStyle(.secondary)
                if let valore {
                    Text(valore).font(.title2.weight(.semibold)).monospacedDigit()
                }
                if let nota, !nota.isEmpty {
                    Text(nota).font(Testo.corpo).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            if r.vecchia == true {
                Label(r.frase_vecchia ?? m.p("regole_vecchia", "L'ultimo controllo è di più di un'ora fa",
                                             "Last check over an hour ago"),
                      systemImage: "clock.badge.exclamationmark")
                    .font(Testo.secondario).foregroundStyle(.secondary)
            }
        }
    }




    private func righe(_ chiave: String?) -> [String] {
        guard let chiave, let g = store.strumenti?.regole_mac?.regole.first(where: { $0.chiave == chiave }) else { return [] }
        if !g.righe.isEmpty { return g.righe }
        if let en = g.perche_en, !en.isEmpty { return [L.l(g.perche, en)] }
        return g.perche.isEmpty ? [] : [g.perche]
    }

    @ViewBuilder private var scelte: some View {
        let voci = r.da_scegliere ?? []
        if !voci.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                HStack(alignment: .firstTextBaseline) {
                    Text(m.p("regole_scelta_titolo", "Aspettano una tua scelta", "Waiting for your choice"))
                        .font(Testo.titoloGruppo)
                    Spacer(minLength: Spazio.fratelli)
                    Text("\(voci.count)").font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary)
                }
                VStack(spacing: 0) {
                    ForEach(Array(voci.enumerated()), id: \.offset) { i, v in
                        if i > 0 { Separatore().padding(.leading, 54) }
                        rigaScelta(v)
                    }
                }
                .scheda(interno: 0)
            }
        }
    }

    private func rigaScelta(_ v: RegoleStatoMac.DaScegliere) -> some View {
        let chiave = v.chiave ?? v.nome ?? ""
        let aperta = aperte.contains(chiave) || aperte.contains("*")
        let errore = v.gravita == "errore"
        let dentro = righe(v.chiave)
        return VStack(alignment: .leading, spacing: 0) {
            Button {
                withAnimation(.easeInOut(duration: 0.15)) {
                    if aperte.contains("*") { aperte = [] }
                    if aperta { aperte.remove(chiave) } else { aperte.insert(chiave) }
                }
            } label: {
                HStack(alignment: .center, spacing: 14) {

                    TesseraIcona(simbolo: errore ? "exclamationmark.octagon" : "hand.raised",
                                 colore: errore ? Salute.errore.colore : Color.gray, lato: 26)


                        .help(store.strumenti?.regole_mac?.regole.first { $0.chiave == v.chiave }?.spiegazione ?? "")
                    Text(v.nome ?? chiave).fixedSize(horizontal: false, vertical: true)
                        .foregroundStyle(errore ? Salute.errore.colore : Color.primary)
                    Spacer(minLength: Spazio.fratelli)
                    Text([v.dal_frase, v.frase].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · "))
                        .font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)
                    if !dentro.isEmpty {
                        Image(systemName: "chevron.right")
                            .font(.caption.weight(.semibold)).foregroundStyle(.secondary)
                            .rotationEffect(.degrees(aperta ? 90 : 0))
                            .frame(width: 12)
                    }
                }
                .padding(.horizontal, 14).padding(.vertical, 10)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled(dentro.isEmpty)
            if aperta && !dentro.isEmpty {
                VStack(alignment: .leading, spacing: 3) {
                    ForEach(Array(dentro.enumerated()), id: \.offset) { _, x in
                        Text(x).font(Testo.secondario).foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
                .padding(.leading, 54).padding(.trailing, 14).padding(.bottom, 10)
            }
        }
    }



    private var sistemate: some View {
        let voci = r.sistemate ?? []
        return VStack(alignment: .leading, spacing: 8) {
            Text(m.p("regole_sistemate_titolo", "Sistemate da sole", "Fixed on their own")).font(Testo.titoloGruppo)
            if voci.isEmpty {
                Label(r.sistemate_vuoto ?? m.p("regole_sistemate_mai", "Nessuna in 7 giorni.", "None in 7 days."),
                      systemImage: "checkmark.circle")
                    .font(Testo.secondario).foregroundStyle(.secondary)
            } else {
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(Array(voci.enumerated()), id: \.offset) { i, v in
                        if i > 0 { Separatore() }
                        HStack(alignment: .firstTextBaseline, spacing: 10) {
                            Image(systemName: "checkmark.circle.fill").font(.system(size: 11)).foregroundStyle(.green)
                            Text(v.quando ?? "").font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary)
                                .frame(width: 110, alignment: .leading)
                            Text(v.frase ?? "").fixedSize(horizontal: false, vertical: true)
                            Spacer(minLength: 0)
                        }
                        .padding(.vertical, 7)
                    }
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .scheda()
    }



    @ViewBuilder private var striscia: some View {
        if let s = r.striscia, let inizio = s.inizio, let righe = s.regole, !righe.isEmpty {

            let ore = max(1, min(24 * 8, s.ore ?? (righe.compactMap { $0.celle?.count }.max() ?? 168)))
            let fine = inizio + Double(ore) * 3600
            let sette = AsseMac.setteGiorni(m) ?? AsseMac.intervallo(AsseMac.data(inizio), AsseMac.data(fine))


            let dom: ClosedRange<Date> = {
                guard let da = s.da.map(AsseMac.data), sette.upperBound.timeIntervalSince(da) < 2 * 86_400,
                      da > sette.lowerBound, da < sette.upperBound else { return sette }
                let margine = max(1800, sette.upperBound.timeIntervalSince(da) * 0.04)
                return da.addingTimeInterval(-margine)...sette.upperBound
            }()
            let sempre = Set(r.sempre_a_posto ?? [])
            let davanti = righe.filter { !sempre.contains($0.chiave ?? "") }
            let dietro = righe.filter { sempre.contains($0.chiave ?? "") }
            VStack(alignment: .leading, spacing: 10) {
                Text(m.p("regole_striscia_titolo", "Ultimi 7 giorni, regola per regola", "Last 7 days, rule by rule"))
                    .font(Testo.titoloGruppo)
                if !davanti.isEmpty {
                    StrisciaRegoleMac(m: m, s: s, righe: davanti, dominio: dom, etichetteGiorni: true)
                }
                if !dietro.isEmpty {
                    ApribileSulTitolo(titolo: r.frase_sempre
                                        ?? m.p("regole_sempre_n", "{n} regole sempre a posto in 7 giorni",
                                               "{n} rules always fine in 7 days", ["n": "\(dietro.count)"]),
                                      aperto: $sempreAperte, font: Testo.secondario) {
                        StrisciaRegoleMac(m: m, s: s, righe: dietro, dominio: dom, etichetteGiorni: true)
                            .padding(.top, 8)
                    }
                }
                LegendaStrisciaRegole(m: m, s: s, righe: sempreAperte ? righe : (davanti.isEmpty ? righe : davanti))
            }
            .scheda()
        } else if m.guasta("regole_giri") {
            Label(m.p("non_letto_regole", "Le regole del Mac non si leggono.", "The Mac rules could not be read."),
                  systemImage: "questionmark.circle")
                .font(Testo.secondario).foregroundStyle(.secondary)
        }
    }



    private var come: some View {
        ApribileSulTitolo(titolo: m.p("regole_come_funzionano", "Come funzionano le regole", "How the rules work"),
                          aperto: $comeAperto, font: Testo.titoloGruppo) {




            Group {

                if let rm = store.strumenti?.regole_mac, let scheda = RegistroSezioni.schedaRegoleMac {
                    scheda(rm, true, chiaviSopra(rm),
                           (r.sistemate?.count ?? 0) >= rm.riparate.count && !(r.sistemate ?? []).isEmpty)
                } else if let e = store.erroreStrumenti {

                    Text(e).font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                } else {
                    Text(m.p("non_letto_regole", "Le regole del Mac non si leggono.", "The Mac rules could not be read."))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                }
            }
            .padding(.top, 10)
        }
    }


    private func chiaviSopra(_ rm: RegoleMac) -> Set<String> {
        let sopra = Set((r.da_scegliere ?? []).compactMap(\.chiave))
        return Set(rm.regole.map(\.chiave).filter { sopra.contains($0) })
    }
}







struct StrisciaRegoleMac: View {
    let m: StatoMac
    let s: RegoleStatoMac.Striscia
    let righe: [RegoleStatoMac.Striscia.Riga]
    let dominio: ClosedRange<Date>
    var etichetteGiorni = true
    @State private var scelto: Date?
    @Environment(\.colorScheme) private var aspetto



    static let colonnaNomi: CGFloat = 300

    private static let rigaInizio = " "

    private struct Pezzo: Identifiable {
        let id: Int
        let riga: String
        let da: Date
        let a: Date
        let v: Int
    }

    private func nome(_ x: RegoleStatoMac.Striscia.Riga) -> String { x.nome ?? x.chiave ?? "" }

    private var pezzi: [Pezzo] {
        guard let inizio = s.inizio else { return [] }
        var r: [Pezzo] = []
        for x in righe {
            let c = x.celle ?? []
            var i = 0
            while i < c.count {
                var j = i
                while j + 1 < c.count && c[j + 1] == c[i] { j += 1 }
                r.append(Pezzo(id: r.count, riga: nome(x), da: AsseMac.data(inizio + Double(i) * 3600),
                               a: AsseMac.data(inizio + Double(j + 1) * 3600), v: c[i]))
                i = j + 1
            }
        }
        return r
    }


    static func colore(_ v: Int, scuro: Bool = true) -> Color {
        switch v {
        case 1: Color.green.opacity(scuro ? 0.3 : 0.42)
        case 2: Color.teal.opacity(0.85)
        case 3: Color.orange.opacity(0.85)
        case 4: Salute.errore.colore.opacity(0.9)
        default: scuro ? Superficie.traccia.opacity(0.55) : Color.primary.opacity(0.09)
        }
    }


    static func parola(_ v: Int, _ s: RegoleStatoMac.Striscia, _ m: StatoMac) -> String {
        if let p = s.legenda?["\(v)"], !p.isEmpty { return p }
        return switch v {
        case 1: L.l("a posto", "fine")
        case 2: L.l("sistemata da sola", "fixed on its own")
        case 3: L.l("da guardare", "to look at")
        case 4: L.l("errore", "error")
        default: m.p("celle_nessun_dato", "nessun dato", "no data")
        }
    }

    private var nomi: [String] {
        var r: [String] = []
        if s.da != nil { r.append(Self.rigaInizio) }
        for x in righe where !r.contains(nome(x)) { r.append(nome(x)) }
        return r
    }


    private static let riga: CGFloat = 24
    private var asseGiorni: CGFloat { etichetteGiorni ? 26 : 6 }

    var body: some View {
        let nn = nomi


        HStack(alignment: .top, spacing: 10) {
            VStack(alignment: .leading, spacing: 0) {
                ForEach(nn, id: \.self) { n in

                    Text(n).font(Testo.secondario).lineLimit(1).minimumScaleFactor(0.82).truncationMode(.tail)
                        .frame(width: Self.colonnaNomi, height: Self.riga, alignment: .leading)
                        .help(n)
                }
            }
            grafico(nn)
        }
        .frame(height: CGFloat(nn.count) * Self.riga + asseGiorni)
    }

    private func grafico(_ nn: [String]) -> some View {
        let pp = pezzi
        return Chart {
            ForEach(pp) { p in
                RectangleMark(xStart: .value("da", p.da), xEnd: .value("a", p.a), y: .value("regola", p.riga),
                              height: .fixed(14))
                    .foregroundStyle(Self.colore(p.v, scuro: aspetto == .dark))
            }
            if let da = s.da {
                RuleMark(x: .value("inizio", AsseMac.data(da)))
                    .foregroundStyle(Color.secondary.opacity(0.7))
                    .lineStyle(StrokeStyle(lineWidth: 1, dash: [3, 2]))

                PointMark(x: .value("inizio", AsseMac.data(da)), y: .value("regola", Self.rigaInizio))
                    .opacity(0)
                    .annotation(position: aDestra(da) ? .trailing : .leading, alignment: .center, spacing: 4) {
                        if let f = s.frase_inizio {
                            Text(f).font(.caption).foregroundStyle(.secondary).fixedSize()
                        }
                    }
            }
            if let scelto {
                RuleMark(x: .value("scelto", scelto))
                    .foregroundStyle(Color.secondary.opacity(0.5))
                    .annotation(position: .top, alignment: .center, spacing: 0,
                                overflowResolution: .init(x: .fit(to: .chart), y: .fit(to: .chart))) {
                        riquadro(scelto, pp)
                    }
            }
        }
        .chartXScale(domain: dominio)
        .chartYScale(domain: nn)
        .chartYAxis(.hidden)

        .chartPlotStyle { $0.frame(height: CGFloat(nn.count) * Self.riga).clipped() }

        .chartXAxis { AsseMac.tempo(dominio, etichette: etichetteGiorni) }
        .chartXSelection(value: $scelto)
        .environment(\.locale, AsseMac.locale)
    }


    private func aDestra(_ da: Double) -> Bool {
        let tot = dominio.upperBound.timeIntervalSince(dominio.lowerBound)
        return dominio.upperBound.timeIntervalSince(AsseMac.data(da)) > tot * 0.2
    }


    private func riquadro(_ d: Date, _ pp: [Pezzo]) -> some View {
        let qui = pp.filter { $0.da <= d && d < $0.a }
        var righe = [d.formatted(.dateTime.month(.abbreviated).day().hour().locale(AsseMac.locale))]
        for p in qui.prefix(8) { righe.append(p.riga + " · " + Self.parola(p.v, s, m)) }
        return VStack(alignment: .leading, spacing: 1) {
            ForEach(Array(righe.enumerated()), id: \.offset) { i, r in
                Text(r).font(i == 0 ? Testo.secondario.weight(.semibold) : Testo.secondario)
            }
        }
        .padding(6)
        .background(Superficie.scheda, in: RoundedRectangle(cornerRadius: Raggio.piccolo))
        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo).strokeBorder(Superficie.bordo))
    }
}


struct LegendaStrisciaRegole: View {
    let m: StatoMac
    let s: RegoleStatoMac.Striscia
    let righe: [RegoleStatoMac.Striscia.Riga]
    @Environment(\.colorScheme) private var aspetto

    var body: some View {
        let presenti = Set(righe.flatMap { $0.celle ?? [] })
        HStack(spacing: 14) {
            ForEach([0, 1, 2, 3, 4].filter { presenti.contains($0) }, id: \.self) { v in
                HStack(spacing: 5) {
                    RoundedRectangle(cornerRadius: 2).fill(StrisciaRegoleMac.colore(v, scuro: aspetto == .dark))
                        .frame(width: 12, height: 10)
                    Text(StrisciaRegoleMac.parola(v, s, m))
                }
            }
        }
        .font(Testo.secondario).foregroundStyle(.secondary)
        .lineLimit(1)
    }
}
