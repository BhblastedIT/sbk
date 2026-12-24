import Charts
import SwiftUI












enum AsseMac {

    static let colonna: CGFloat = 48

    static let apertiNelBanco = ProcessInfo.processInfo.environment["SB_STATO_MAC_APERTI"] == "1"
    static func data(_ t: Double) -> Date { Date(timeIntervalSince1970: t) }
    static var locale: Locale { Locale(identifier: L.l("it_IT", "en_US")) }


    static func setteGiorni(_ m: StatoMac, ripiego: [Double] = []) -> ClosedRange<Date>? {
        if let da = m.memoria_7g?.da, let a = m.memoria_7g?.a, a > da { return data(da)...data(a) }
        guard let primo = ripiego.min(), let ultimo = ripiego.max() else { return nil }

        let a = max(ultimo, Store.adesso.timeIntervalSince1970)
        return data(min(primo, a - 7 * 86_400))...data(a)
    }


    static func etichetta(_ testo: String) -> some View {
        Text(testo).font(.caption).monospacedDigit().foregroundStyle(.secondary)
            .lineLimit(1).minimumScaleFactor(0.7)
            .frame(width: colonna - 6, alignment: .trailing)
    }


    @AxisContentBuilder
    static func giorni(_ dom: ClosedRange<Date>, etichette: Bool) -> some AxisContent {
        AxisMarks(values: .stride(by: .day)) { _ in
            AxisGridLine(stroke: StrokeStyle(lineWidth: 0.5)).foregroundStyle(Superficie.traccia)
        }
        AxisMarks(values: etichette ? mezzogiorni(dom) : []) { _ in
            AxisValueLabel(format: .dateTime.weekday(.abbreviated).day().locale(AsseMac.locale), anchor: .top)
        }
    }

    static func mezzogiorni(_ dom: ClosedRange<Date>) -> [Date] {
        let cal = Calendar.current
        var d = cal.date(bySettingHour: 12, minute: 0, second: 0, of: dom.lowerBound) ?? dom.lowerBound


        if d < dom.lowerBound.addingTimeInterval(5 * 3600) { d = d.addingTimeInterval(86_400) }
        var r: [Date] = []

        while d <= dom.upperBound.addingTimeInterval(-5 * 3600), r.count < 40 {
            r.append(d)
            d = d.addingTimeInterval(86_400)
        }
        return r
    }



    static func int(_ x: Double) -> Int {
        guard x.isFinite else { return 0 }
        return Int(max(-1e15, min(1e15, x.rounded())))
    }


    static func intervallo(_ a: Date, _ b: Date) -> ClosedRange<Date> { min(a, b)...max(a, b) }



    static func campiona<T>(_ a: [T], _ n: Int) -> [T] {
        guard a.count > n, n > 1 else { return a }
        let passo = Double(a.count - 1) / Double(n - 1)
        return (0..<n).map { a[Int((Double($0) * passo).rounded())] }
    }


    static func ore(_ dom: ClosedRange<Date>, passo: Int) -> [Date] {
        let cal = Calendar.current
        let margine = dom.upperBound.timeIntervalSince(dom.lowerBound) * 0.03
        guard var d = cal.dateInterval(of: .hour, for: dom.lowerBound)?.start else { return [] }
        var r: [Date] = []
        while d <= dom.upperBound, r.count < 60 {
            let h = cal.component(.hour, from: d)
            if h % max(1, passo) == 0, d.timeIntervalSince(dom.lowerBound) > margine,
               dom.upperBound.timeIntervalSince(d) > margine {
                r.append(d)
            }
            d = d.addingTimeInterval(3600)
        }
        return r
    }



    @AxisContentBuilder
    static func tempo(_ dom: ClosedRange<Date>, etichette: Bool) -> some AxisContent {
        let corta = dom.upperBound.timeIntervalSince(dom.lowerBound) < 2 * 86_400
        let passo = dom.upperBound.timeIntervalSince(dom.lowerBound) > 12 * 3600 ? 3 : 1
        AxisMarks(values: corta ? ore(dom, passo: passo) : []) { _ in
            AxisGridLine(stroke: StrokeStyle(lineWidth: 0.5)).foregroundStyle(Superficie.traccia)
            if etichette { AxisValueLabel(format: .dateTime.hour(.twoDigits(amPM: .omitted)).minute(.twoDigits), anchor: .top) }
        }
        AxisMarks(values: corta ? [] : giorniMezzanotte(dom)) { _ in
            AxisGridLine(stroke: StrokeStyle(lineWidth: 0.5)).foregroundStyle(Superficie.traccia)
        }
        AxisMarks(values: corta || !etichette ? [] : mezzogiorni(dom)) { _ in
            AxisValueLabel(format: .dateTime.weekday(.abbreviated).day().locale(AsseMac.locale), anchor: .top)
        }
    }

    static func giorniMezzanotte(_ dom: ClosedRange<Date>) -> [Date] {
        var d = Calendar.current.startOfDay(for: dom.lowerBound)
        var r: [Date] = []
        while d <= dom.upperBound, r.count < 40 {
            if d >= dom.lowerBound { r.append(d) }
            d = Calendar.current.date(byAdding: .day, value: 1, to: d) ?? d.addingTimeInterval(86_400)
        }
        return r
    }



    static func intero(_ x: Double) -> String {
        let n = int(x)
        let cifre = Array(String(abs(n)))
        var r = ""
        for (i, c) in cifre.enumerated() {
            if i > 0 && (cifre.count - i) % 3 == 0 { r += L.l(".", ",") }
            r.append(c)
        }
        return (n < 0 ? "-" : "") + r
    }


    static func durataTonda(_ minuti: Double, _ m: StatoMac) -> String {
        minuti >= 60 ? durata((minuti / 60).rounded() * 60, m) : durata(minuti, m)
    }


    static func durata(_ minuti: Double, _ m: StatoMac) -> String {
        let tot = int(minuti)
        let h = tot / 60, mm = tot % 60

        if h == 0 {
            return mm == 1 ? m.p("durata_min_1", "1 minuto", "1 min")
                : m.p("durata_min", "{m} minuti", "{m} min", ["m": "\(mm)"])
        }
        if mm == 0 {
            return h == 1 ? m.p("durata_ora_1", "1 ora", "1 h") : m.p("durata_ore", "{h} ore", "{h} h", ["h": "\(h)"])
        }
        if h == 1 {
            return mm == 1 ? m.p("durata_ora_1_1min", "1 ora e 1 minuto", "1 h 1 min")
                : m.p("durata_ora_1_min", "1 ora e {m} minuti", "1 h {m} min", ["m": "\(mm)"])
        }
        if mm == 1 { return m.p("durata_ore_1min", "{h} ore e 1 minuto", "{h} h 1 min", ["h": "\(h)"]) }
        return m.p("durata_ore_min", "{h} ore e {m} minuti", "{h} h {m} min", ["h": "\(h)", "m": "\(mm)"])
    }
}

struct MemoriaStatoMac: View {
    let m: StatoMac
    @Environment(Store.self) private var store

    @State private var vecchiAperti = AsseMac.apertiNelBanco
    @State private var comeAperto = AsseMac.apertiNelBanco

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            testa
            setteGiorni
            fermiEFatti
            chiUsa
            fattoDaSolo
            piuVecchi
            comeSiTiene
        }
    }



    @ViewBuilder private var testa: some View {
        let a = m.adesso
        let num = a?.numeri?.memoria

        let posto = store.strumenti?.guardiano.budget.map {
            L.l("spazio per un lavoro di circa \(DashboardStatoMac.gb($0.job_gb))",
                "room for a job of about \(DashboardStatoMac.gb($0.job_gb))")
        }
        VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .firstTextBaseline, spacing: 10) {
                Text(num?.titolo ?? m.p("numero_memoria_titolo", "Memoria", "Memory"))
                    .font(Testo.titoloGruppo).foregroundStyle(.secondary)
                if let v = num?.valore {
                    Text(v).font(.title2.weight(.semibold)).monospacedDigit()
                        .foregroundStyle((num?.tono ?? "neutro") == "neutro" ? Color.primary : DashboardStatoMac.colore(num?.tono ?? ""))
                } else if a == nil {
                    Text(m.p("non_letto", "Non letto", "Not read")).font(.title2.weight(.semibold)).foregroundStyle(.secondary)
                }
                Text([num?.nota, posto].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · "))
                    .font(Testo.corpo).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if let f = a?.fermo?.frase ?? a?.verdetto?.nota {
                Text(f).font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }



    @ViewBuilder private var setteGiorni: some View {
        if let s = m.memoria_7g, !s.punti.isEmpty, let dom = AsseMac.setteGiorni(m) {
            VStack(alignment: .leading, spacing: 10) {
                Text(m.p("figura_titolo_7g", "La memoria, ultimi 7 giorni", "Memory, last 7 days")).font(Testo.titoloGruppo)

                if let f = DashboardStatoMac.fraseVecchia(m) {
                    Label(f, systemImage: "clock.badge.exclamationmark")
                        .font(Testo.secondario).foregroundStyle(.secondary)
                }
                PannelliSetteGiorniMac(m: m, s: s, dominio: dom)
            }
            .scheda()
        } else if m.guasta("memoria_7g") || m.guasta("telemetria") {
            riga(m.p("non_letto_telemetria", "La storia della memoria non si legge.",
                     "The memory history could not be read."))
        } else {

            riga(m.p("memoria_figure_mancano", "La memoria degli ultimi giorni adesso non si può mostrare.",
                     "Memory over the last days can't be shown right now."))
        }
    }



    private struct Evento: Identifiable {
        let id: Int
        let t: Date
        let corsia: String

        let serviva: Bool?
        let fatto: Bool


        var riavvio = false
        let quando: String
        let frase: String
        let chi: String?
    }

    private func nomeCorsia(_ tipo: String?, chi: String? = nil) -> String {

        switch tipo {
        case "ceduto": return m.p("corsia_ceduto", "Hanno ceduto il posto alla memoria", "Paused to free memory")
        case "fermato": return m.p("corsia_fermato", "Fermati, memoria troppo alta", "Stopped, memory too high")
        case "oltre_il_suo_posto": return m.p("corsia_oltre", "Fermati, più memoria di quella data", "Stopped, more memory than given")
        case "non_partito": return m.p("corsia_non_partito", "Lavori a orario non partiti", "Scheduled jobs that didn't start")
        default:
            if chi == "non_registrato" {

                if let g = m.successo?.servizio_file?.soglia_gb {
                    return m.p("corsia_riavvio", "Servizio dei file, riavviato non dalla regola dei {gb} GB",
                               "File service, restarted not by the {gb} GB rule", ["gb": "\(AsseMac.int(g))"])
                }
                return m.p("corsia_riavvio_senza", "Servizio dei file, riavviato non dalla sua regola",
                           "File service, restarted not by its rule")
            }
            return m.p("fatto_da_solo_titolo", "Fatto da solo", "Done on its own")
        }
    }

    private var eventi: [Evento] {
        var r: [Evento] = []

        for v in (m.fermi?.voci ?? []).prefix(60) {
            guard let t = v.t else { continue }
            r.append(Evento(id: r.count, t: AsseMac.data(t), corsia: nomeCorsia(v.tipo), serviva: v.serviva, fatto: false,
                            quando: v.quando ?? "", frase: v.frase ?? "", chi: nil))
        }

        for v in (m.successo?.voci ?? []).prefix(60) where v.tipo != "fermo" {
            guard let t = v.t else { continue }
            let nonRegola = v.chi == "non_registrato"
            r.append(Evento(id: r.count, t: AsseMac.data(t), corsia: nomeCorsia(v.tipo, chi: v.chi), serviva: nil,
                            fatto: !nonRegola, riavvio: nonRegola, quando: v.quando ?? "", frase: v.frase ?? "",
                            chi: v.chi_parola))
        }
        return r
    }

    @ViewBuilder private var fermiEFatti: some View {
        let ev = eventi
        let f = m.fermi
        if f != nil || m.successo != nil {
            VStack(alignment: .leading, spacing: 10) {
                HStack(alignment: .firstTextBaseline) {
                    Text(m.p("fermi_titolo", "Trattenuti e fatto da solo", "Held back and done on its own"))
                        .font(Testo.titoloGruppo)
                    Spacer(minLength: Spazio.fratelli)

                    if let fr = f?.frase { Text(fr).font(Testo.secondario).foregroundStyle(.secondary) }
                }
                if ev.isEmpty {
                    let vuota = f?.letti == false ? (m.successo?.vuoto ?? m.p("non_letto", "Non letto", "Not read"))
                        : (f?.frase_vuota ?? m.successo?.vuoto ?? m.p("fermi_vuota", "Niente trattenuto per la memoria in 7 giorni",
                                                                        "Nothing held back for memory in 7 days"))
                    Label(vuota, systemImage: f?.letti == false ? "questionmark.circle" : "checkmark.circle")
                        .font(Testo.secondario).foregroundStyle(.secondary)
                } else {
                    if let dom = AsseMac.setteGiorni(m, ripiego: ev.map { $0.t.timeIntervalSince1970 }) {
                        corsie(ev, dominio: dom)
                    }
                    elencoEventi(ev)
                    if f?.letti == false, let v = m.successo?.vuoto {
                        Text(v).font(Testo.secondario).foregroundStyle(.secondary)
                    }
                }
            }
            .scheda()
        } else if m.guasta("fermi") || m.guasta("successo") {
            riga(m.p("non_letto_fermi", "I lavori trattenuti non si leggono tutti.",
                     "Held-back jobs could not all be read."))
        }
    }

    private func colore(_ e: Evento) -> Color {
        if e.fatto { return .green }
        if e.serviva == nil { return Color.gray }
        return .orange
    }

    @ViewBuilder private func simbolo(_ e: Evento) -> some View {
        if e.fatto {
            Image(systemName: "checkmark.circle.fill").font(.system(size: 10)).foregroundStyle(.green)
        } else if e.riavvio {


            Image(systemName: "arrow.clockwise.circle.fill").font(.system(size: 10)).foregroundStyle(Color.gray)
        } else if e.serviva == false {
            Circle().strokeBorder(colore(e), lineWidth: 1.6).frame(width: 10, height: 10)
        } else {
            Circle().fill(colore(e)).frame(width: 10, height: 10)
        }
    }

    private func corsie(_ ev: [Evento], dominio: ClosedRange<Date>) -> some View {

        var nomi: [String] = []
        for e in ev.sorted(by: { ($0.fatto ? 1 : 0, $0.id) < ($1.fatto ? 1 : 0, $1.id) }) where !nomi.contains(e.corsia) {
            nomi.append(e.corsia)
        }
        let conti = Dictionary(grouping: ev, by: \.corsia).mapValues(\.count)
        return VStack(alignment: .leading, spacing: 6) {
            Chart {
                ForEach(nomi, id: \.self) { n in
                    RuleMark(y: .value("corsia", n))
                        .foregroundStyle(Superficie.traccia)
                        .lineStyle(StrokeStyle(lineWidth: 1))
                        .annotation(position: .top, alignment: .leading, spacing: 8) {
                            Text("\(n) · \(conti[n] ?? 0)").font(.caption).foregroundStyle(.secondary)
                        }
                }
                ForEach(ev) { e in
                    PointMark(x: .value("ora", e.t), y: .value("corsia", e.corsia))
                        .symbol { simbolo(e) }
                }
            }
            .chartXScale(domain: dominio)
            .chartYScale(domain: nomi)

            .chartYAxis {
                AxisMarks(position: .leading, values: nomi) { _ in
                    AxisValueLabel { AsseMac.etichetta(" ") }
                }
            }
            .chartXAxis { AsseMac.giorni(dominio, etichette: true) }
            .environment(\.locale, AsseMac.locale)
            .frame(height: CGFloat(nomi.count) * 38 + 30)

            HStack(spacing: 14) {
                if ev.contains(where: { !$0.fatto && !$0.riavvio && $0.serviva == true }) {
                    HStack(spacing: 5) {
                        Circle().fill(Color.orange).frame(width: 9, height: 9)
                        Text(m.p("legenda_serviva", "la memoria lo richiedeva", "memory called for it"))
                    }
                }
                if ev.contains(where: { !$0.fatto && !$0.riavvio && $0.serviva == false }) {
                    HStack(spacing: 5) {
                        Circle().strokeBorder(Color.orange, lineWidth: 1.5).frame(width: 9, height: 9)
                        Text(m.p("legenda_non_serviva", "la memoria non lo richiedeva", "memory didn't call for it"))
                    }
                }
                if ev.contains(where: { !$0.fatto && !$0.riavvio && $0.serviva == nil }) {
                    HStack(spacing: 5) {
                        Circle().fill(Color.secondary).frame(width: 9, height: 9)
                        Text(m.p("legenda_non_giudicato", "non giudicato su una soglia della memoria", "not judged on a memory limit"))
                    }
                }


                if ev.contains(where: \.riavvio) {
                    HStack(spacing: 5) {
                        Image(systemName: "arrow.clockwise.circle.fill").font(.system(size: 9)).foregroundStyle(.secondary)
                        Text(m.p("legenda_riavvio", "un riavvio del servizio dei file, non un lavoro trattenuto",
                             "a file service restart, not a held-back job"))
                    }
                }
                if ev.contains(where: \.fatto) {
                    HStack(spacing: 5) {
                        Image(systemName: "checkmark.circle.fill").font(.system(size: 9)).foregroundStyle(.green)
                        Text(m.p("fatto_da_solo_titolo", "Fatto da solo", "Done on its own"))
                    }
                }
            }
            .font(Testo.secondario).foregroundStyle(.secondary)
        }
    }

    private func elencoEventi(_ ev: [Evento]) -> some View {
        let ordinati = Array(ev.sorted { $0.t > $1.t }.prefix(20))
        return VStack(alignment: .leading, spacing: 0) {
            ForEach(Array(ordinati.enumerated()), id: \.offset) { i, e in
                if i > 0 { Separatore() }
                HStack(alignment: .firstTextBaseline, spacing: 10) {
                    simbolo(e).frame(width: 12)

                    Text(e.fatto || e.chi != nil ? [e.quando, e.frase].filter { !$0.isEmpty }.joined(separator: " · ") : e.frase)
                        .fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: Spazio.fratelli)
                    if let c = e.chi { Text(c).font(Testo.secondario).foregroundStyle(.secondary) }
                }
                .padding(.vertical, 7)
            }
        }
    }



    @ViewBuilder private var chiUsa: some View {
        if let c = m.chi_pesa, let voci = c.voci, !voci.isEmpty {
            let ram = max(1, c.ram_gb ?? (voci.compactMap(\.gb).max() ?? 1) * 1.2)
            let righe = Array(voci.prefix(8).enumerated())
            VStack(alignment: .leading, spacing: 10) {
                HStack(alignment: .firstTextBaseline) {
                    Text(m.p("chi_usa_tutti", "Chi usa la memoria adesso", "Using memory now")).font(Testo.titoloGruppo)
                    Spacer(minLength: Spazio.fratelli)
                    if c.vecchia == true, let f = c.frase_vecchia ?? c.ora.map({ m.p("alle", "alle {ora}", "as of {ora}", ["ora": $0]) }) {
                        Text(f).font(Testo.secondario).foregroundStyle(.secondary)
                    }
                }

                VStack(alignment: .leading, spacing: 8) {
                    ForEach(righe, id: \.offset) { _, v in
                        HStack(spacing: 12) {
                            Text(v.nome ?? "").lineLimit(1).truncationMode(.tail)
                                .frame(width: 230, alignment: .leading)
                                .help(v.frase ?? "")

                            BarraSuAsse(frazione: (v.gb ?? 0) / ram, colore: v.nostro == true ? .blue : .gray,
                                        vuota: v.gb == nil)
                            Text(DashboardStatoMac.peso(v, m)).font(Testo.cifreInColonna).lineLimit(1)
                                .frame(width: 110, alignment: .trailing)
                        }
                    }


                    if let resto = c.resto_gb, resto > 0 {
                        HStack(spacing: 12) {
                            Text(m.p("resto_nome", "Tutto il resto", "Everything else")).lineLimit(1)
                                .foregroundStyle(.secondary)
                                .frame(width: 230, alignment: .leading)
                                .help(c.frase_resto ?? "")
                            BarraSuAsse(frazione: resto / ram, colore: Color.gray.opacity(0.45))
                            Text(c.resto_peso ?? DashboardStatoMac.gb(resto)).font(Testo.cifreInColonna).lineLimit(1)
                                .foregroundStyle(.secondary)
                                .frame(width: 110, alignment: .trailing)
                        }
                    }
                    HStack(spacing: 12) {
                        Color.clear.frame(width: 230, height: 1)
                        ScalaSuAsse(massimo: ram)
                        Color.clear.frame(width: 110, height: 1)
                    }
                }
                HStack(spacing: 14) {
                    HStack(spacing: 5) {
                        Capsule().fill(Color.blue).frame(width: 14, height: 8)
                        Text(L.l("nostri", "ours"))
                    }
                    HStack(spacing: 5) {
                        Capsule().fill(Color.gray).frame(width: 14, height: 8)
                        Text(L.l("app e macOS", "apps and macOS"))
                    }
                }
                .font(Testo.secondario).foregroundStyle(.secondary)

                ForEach(Array(voci.prefix(8).enumerated()), id: \.offset) { _, v in
                    if let f = v.frase, !f.isEmpty, let n = v.nome {
                        Text(n + " · " + f).font(Testo.secondario).foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }

                if let f = c.frase_resto, !f.isEmpty, (c.resto_gb ?? 0) > 0 {
                    Text(f).font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            .scheda()
        } else if m.guasta("chi_pesa") || m.guasta("sessioni") {
            riga(m.p("non_letto_sessioni", "Il peso delle sessioni non si legge.",
                     "The weight of the sessions could not be read."))
        }
    }



    @ViewBuilder private var fattoDaSolo: some View {
        if let sf = m.successo?.servizio_file {
            VStack(alignment: .leading, spacing: 8) {


                Text(m.p("servizio_regola_titolo", "La regola del servizio dei file", "File service rule"))
                    .font(Testo.titoloGruppo)
                if let r = sf.frase_regola {
                    Label { Text(r).fixedSize(horizontal: false, vertical: true) } icon: {
                        Image(systemName: "arrow.clockwise.circle").foregroundStyle(.secondary)
                    }
                }
                let riavvii = sf.riavvii ?? []
                if riavvii.isEmpty {
                    Text(sf.vuoto ?? m.p("servizio_vuoto", "Non è ancora servito", "Not needed yet"))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                } else {
                    ForEach(Array(riavvii.enumerated()), id: \.offset) { _, x in
                        HStack(alignment: .firstTextBaseline, spacing: 10) {
                            Image(systemName: x.esito == "riparata" ? "checkmark.circle.fill" : "exclamationmark.circle")
                                .foregroundStyle(x.esito == "riparata" ? Color.green : Color.orange)
                            Text(x.frase ?? x.quando ?? "").fixedSize(horizontal: false, vertical: true)
                        }
                    }
                }
            }
            .scheda()
        }
    }



    @ViewBuilder private var piuVecchi: some View {
        if let v = m.fermi?.piu_vecchi, !v.isEmpty {
            ApribileSulTitolo(titolo: m.p("piu_vecchi_titolo", "Più vecchi, sul Mac di prima", "Older, on the previous Mac")
                                + " (\(v.count))", aperto: $vecchiAperti, font: Testo.titoloGruppo) {
                VStack(alignment: .leading, spacing: 6) {
                    ForEach(Array(v.prefix(40).enumerated()), id: \.offset) { _, x in
                        Text(x.frase ?? "").font(Testo.secondario).foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
                .padding(.top, 8)
                .padding(.leading, 18)
            }
        }
    }



    private var comeSiTiene: some View {
        ApribileSulTitolo(titolo: m.p("come_si_tiene", "Come si tiene al sicuro la memoria", "How memory is kept safe"),
                          aperto: $comeAperto, font: Testo.titoloGruppo) {
            VStack(alignment: .leading, spacing: 14) {
                if let s = m.adesso?.soglie, !s.isEmpty {
                    StrisciaSoglieMac(soglie: s, adesso: m.adesso?.memoria_pct)
                }
                if let sw = m.memoria_7g?.swap?.frase {
                    Text(sw).font(Testo.secondario).foregroundStyle(.secondary)
                }




                if let g = store.strumenti?.guardiano {
                    SchedaGuardiano(g: g, dentro: true, senzaInterventi: vecchiCopronoInterventi(g))
                } else if let e = store.erroreStrumenti {

                    riga(e)
                }

                RimandoImpostazioni(testo: L.l("Cambia il guardiano nelle Impostazioni", "Change the guardian in Settings"),
                                    sezione: "mac", foglio: "memoria")
            }
            .padding(.top, 10)
        }
    }


    private func vecchiCopronoInterventi(_ g: Guardiano) -> Bool {
        let n = m.fermi?.piu_vecchi?.count ?? 0
        return n > 0 && n >= g.per_quota + g.per_pericolo
    }

    private func riga(_ t: String) -> some View {
        Label(t, systemImage: "questionmark.circle").font(Testo.secondario).foregroundStyle(.secondary)
    }
}






struct PannelliSetteGiorniMac: View {
    let m: StatoMac
    let s: Memoria7g
    let dominio: ClosedRange<Date>
    @State private var scelto: Date?
    @State private var giornoScelto: Date?

    private struct Punto: Identifiable {
        let id: Int
        let t: Date
        let max: Double?
        let media: Double?
        let gb: Double?
        let tratto: Int
    }

    private struct Giorno: Identifiable {
        let id: Int
        let da: Date
        let a: Date
        let g: Memoria7g.Giorno
    }

    private var punti: [Punto] {
        s.punti.enumerated().map { i, p in
            Punto(id: i, t: AsseMac.data(p.t), max: p.max, media: p.media, gb: p.gb, tratto: p.tratto ?? 0)
        }
    }

    private var giorni: [Giorno] {
        let f = DateFormatter()
        f.dateFormat = "yyyy-MM-dd"
        f.locale = Locale(identifier: "en_US_POSIX")
        return s.giorni.enumerated().compactMap { i, g in
            guard let txt = g.giorno, let inizio = f.date(from: txt) else { return nil }
            let fine = inizio.addingTimeInterval(86_400)
            let da = max(inizio, dominio.lowerBound), a = min(fine, dominio.upperBound)
            guard a > da else { return nil }
            return Giorno(id: i, da: da, a: a, g: g)
        }
    }


    private var soglie: [SogliaMemoria] { m.memoria_24h?.soglie ?? [] }
    private var scala: [String: Double] { m.adesso?.soglie ?? [:] }
    private var cima: Double { max(100, (punti.compactMap(\.max).max() ?? 0) + 2) }

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            legendaSoglie
            memoria.frame(height: 200)
            Text(m.p("legenda_compressa", "Memoria compressa, GB", "Compressed memory, GB"))
                .font(Testo.secondario).foregroundStyle(.secondary).padding(.top, 6)
            compressa.frame(height: 90)
            Text(L.l("Minuti sopra le soglie, giorno per giorno", "Minutes above the lines, day by day"))
                .font(Testo.secondario).foregroundStyle(.secondary).padding(.top, 6)
            minuti.frame(height: 110)
            legendaMinuti
            if let f = s.frase { Text(f).font(Testo.secondario).foregroundStyle(.secondary).padding(.top, 2) }
        }
    }


    private var legendaSoglie: some View {
        HStack(spacing: 14) {
            HStack(spacing: 5) {
                Capsule().fill(Color.blue).frame(width: 14, height: 2.5)
                Text(L.l("massimo di ogni ora, su 100", "peak of each hour, of 100"))
            }
            ForEach(soglie, id: \.pct) { x in
                HStack(spacing: 5) {
                    Rectangle().fill(.clear).frame(width: 14, height: 2)
                        .overlay(Rectangle().stroke(coloreSoglia(x.pct), style: StrokeStyle(lineWidth: 1.2, dash: [3, 2])).frame(height: 0.5))
                    Text(x.nome ?? "\(AsseMac.int(x.pct))").foregroundStyle(coloreSoglia(x.pct) == .secondary ? Color.secondary : coloreSoglia(x.pct))
                }
            }
            if !s.fermo.isEmpty {
                HStack(spacing: 5) {
                    RoundedRectangle(cornerRadius: 2).fill(Color.secondary.opacity(0.3)).frame(width: 12, height: 10)
                    Text(m.p("legenda_numero_fermo", "numero che non si aggiorna", "number not updating")).help(s.frase_fermo ?? "")
                }
            }
        }
        .font(Testo.secondario).foregroundStyle(.secondary)
        .lineLimit(1)
    }

    private func coloreSoglia(_ pct: Double) -> Color {
        if let x = scala["muro"], pct >= x { return .red }
        if let x = scala["attesa"], pct >= x { return .orange }
        return .secondary
    }

    private var veli: [(Double, Double, Color)] {
        var r: [(Double, Double, Color)] = []
        if let a = scala["attesa"], let c = scala["cedi"] { r.append((a, c, .orange)) }
        if let c = scala["cedi"] { r.append((c, scala["muro"] ?? 100, .red)) }
        return r
    }

    private var memoria: some View {
        let pp = punti
        let segni = s.segni
        return Chart {
            ForEach(Array(veli.enumerated()), id: \.offset) { _, v in
                RectangleMark(xStart: .value("da", dominio.lowerBound), xEnd: .value("a", dominio.upperBound),
                              yStart: .value("basso", v.0), yEnd: .value("alto", v.1))
                    .foregroundStyle(v.2.opacity(0.08))
            }
            ForEach(Array(s.buchi.enumerated()), id: \.offset) { _, b in
                RectangleMark(xStart: .value("da", AsseMac.data(b.da)), xEnd: .value("a", AsseMac.data(b.a)),
                              yStart: .value("basso", 0), yEnd: .value("alto", cima))
                    .foregroundStyle(Color.secondary.opacity(0.07))
            }
            ForEach(Array(s.fermo.enumerated()), id: \.offset) { _, b in
                RectangleMark(xStart: .value("da", AsseMac.data(b.da)), xEnd: .value("a", AsseMac.data(b.a)),
                              yStart: .value("basso", 0), yEnd: .value("alto", cima))
                    .foregroundStyle(Color.secondary.opacity(0.18))
            }
            ForEach(soglie, id: \.pct) { x in
                RuleMark(y: .value("soglia", x.pct))
                    .lineStyle(StrokeStyle(lineWidth: 1, dash: [4, 3]))
                    .foregroundStyle(coloreSoglia(x.pct).opacity(0.75))
            }
            ForEach(pp) { p in
                if let mx = p.max {
                    AreaMark(x: .value("ora", p.t), yStart: .value("media", p.media ?? mx), yEnd: .value("massimo", mx),
                             series: .value("tratto", "v\(p.tratto)"))
                        .foregroundStyle(Color.blue.opacity(0.16))
                    LineMark(x: .value("ora", p.t), y: .value("memoria", mx), series: .value("tratto", "m\(p.tratto)"))
                        .foregroundStyle(Color.blue)
                        .lineStyle(StrokeStyle(lineWidth: 1.4))
                }
            }
            ForEach(Array(segni.enumerated()), id: \.offset) { _, x in
                if x.tipo == "fermo" {
                    PointMark(x: .value("segno", AsseMac.data(x.t)), y: .value("basso", 3))
                        .symbol(.triangle).symbolSize(40)
                        .foregroundStyle(Color.orange)
                } else {

                    RuleMark(x: .value("segno", AsseMac.data(x.t)), yStart: .value("basso", 0), yEnd: .value("alto", cima))
                        .foregroundStyle(GraficoMemoriaMac.coloreSegno(tipo: x.tipo, chi: x.chi))
                        .lineStyle(StrokeStyle(lineWidth: 1.2))
                }
            }
            if let scelto, let p = vicino(scelto, pp) {
                RuleMark(x: .value("scelto", p.t))
                    .foregroundStyle(Color.secondary.opacity(0.5))
                    .annotation(position: .top, alignment: .center, spacing: 0,
                                overflowResolution: .init(x: .fit(to: .chart), y: .fit(to: .chart))) {

                        riquadro([p.t.formatted(.dateTime.weekday(.abbreviated).day().hour().minute().locale(AsseMac.locale))]
                                 + [p.max.map { L.l("massimo", "peak") + " · \(AsseMac.int($0))" },
                                    p.media.map { L.l("media", "average") + " · \(AsseMac.int($0))" },
                                    p.gb.map { m.p("legenda_compressa", "Memoria compressa, GB", "Compressed memory, GB") + " · "
                                               + DashboardStatoMac.gb($0) }].compactMap { $0 })
                    }
            }
        }
        .chartXScale(domain: dominio)
        .chartYScale(domain: 0...cima)
        .chartYAxis {
            AxisMarks(position: .leading, values: [0] + soglie.map(\.pct)) { x in
                AxisGridLine(stroke: StrokeStyle(lineWidth: 0.5)).foregroundStyle(Superficie.traccia)
                AxisValueLabel { AsseMac.etichetta("\(AsseMac.int(x.as(Double.self) ?? 0))") }
            }
        }
        .chartXAxis { assiGiorni(etichette: false) }
        .chartXSelection(value: $scelto)
        .chartLegend(.hidden)
        .environment(\.locale, AsseMac.locale)

        .chartPlotStyle { $0.clipped() }
    }

    private var compressa: some View {
        let pp = punti
        let ram = max(1, m.chi_pesa?.ram_gb ?? (pp.compactMap(\.gb).max() ?? 1) * 1.2)
        let alto = max(ram, pp.compactMap(\.gb).max() ?? 0)
        return Chart {
            ForEach(pp) { p in
                if let gb = p.gb {
                    AreaMark(x: .value("ora", p.t), y: .value("GB", gb), series: .value("tratto", "a\(p.tratto)"),
                             stacking: .unstacked)
                        .foregroundStyle(Color.purple.opacity(0.22))
                    LineMark(x: .value("ora", p.t), y: .value("GB", gb), series: .value("tratto", "g\(p.tratto)"))
                        .foregroundStyle(Color.purple)
                        .lineStyle(StrokeStyle(lineWidth: 1.1))
                }
            }
        }
        .chartXScale(domain: dominio)
        .chartYScale(domain: 0...alto)
        .chartYAxis {
            AxisMarks(position: .leading, values: [0, alto / 2, alto]) { x in
                AxisGridLine(stroke: StrokeStyle(lineWidth: 0.5)).foregroundStyle(Superficie.traccia)
                AxisValueLabel { AsseMac.etichetta("\(AsseMac.int(x.as(Double.self) ?? 0))") }
            }
        }
        .chartXAxis { assiGiorni(etichette: false) }
        .environment(\.locale, AsseMac.locale)
        .chartPlotStyle { $0.clipped() }
    }


    private var chiavi: (String?, String?, String?) {
        func k(_ x: Double?) -> String? { x.map { "\(AsseMac.int($0))" } }
        return (k(scala["sforzo"]), k(scala["attesa"]), k(scala["cedi"]))
    }

    private var minuti: some View {
        let gg = giorni
        let (k1, k2, k3) = chiavi
        let alto = max(60, (gg.compactMap { x in k1.flatMap { x.g.minuti_sopra?[$0] } }.max() ?? 0) * 1.18)
        return Chart {
            ForEach(gg) { x in


                let largo = x.a.timeIntervalSince(x.da)
                let margine = min(3600 * 3, largo * 0.2)
                let da = x.da.addingTimeInterval(margine), a = x.a.addingTimeInterval(-margine)
                let intero = largo >= 86_400 * 0.6
                if let k1, let v = x.g.minuti_sopra?[k1] {
                    RectangleMark(xStart: .value("da", da), xEnd: .value("a", a), yStart: .value("0", 0), yEnd: .value("min", v))
                        .foregroundStyle(Color.blue.opacity(0.45))
                        .annotation(position: .top, spacing: 2) {

                            if intero, let mx = x.g.max {
                                Text(m.p("massimo_n", "massimo {n}", "peak {n}", ["n": "\(AsseMac.int(mx))"]))
                                    .font(.caption).foregroundStyle(.secondary)
                            }
                        }
                }
                if let k1, let v = x.g.minuti_fermo?[k1], v > 0 {
                    RectangleMark(xStart: .value("da", da), xEnd: .value("a", a), yStart: .value("0", 0), yEnd: .value("min", v))
                        .foregroundStyle(Color.gray.opacity(0.55))
                }
                if let k2, let v = x.g.minuti_sopra?[k2], v > 0 {
                    RectangleMark(xStart: .value("da", da), xEnd: .value("a", a), yStart: .value("0", 0), yEnd: .value("min", v))
                        .foregroundStyle(Color.orange)
                }
                if let k3, let v = x.g.minuti_sopra?[k3], v > 0 {
                    RectangleMark(xStart: .value("da", da), xEnd: .value("a", a), yStart: .value("0", 0), yEnd: .value("min", v))
                        .foregroundStyle(Color.red)
                }
            }
            if let giornoScelto, let x = gg.first(where: { $0.da <= giornoScelto && giornoScelto < $0.a }) {
                RuleMark(x: .value("scelto", x.da.addingTimeInterval(x.a.timeIntervalSince(x.da) / 2)))
                    .foregroundStyle(Color.secondary.opacity(0.4))
                    .annotation(position: .top, alignment: .center, spacing: 0,
                                overflowResolution: .init(x: .fit(to: .chart), y: .fit(to: .chart))) {
                        riquadro(righeGiorno(x.g))
                    }
            }
        }
        .chartXScale(domain: dominio)
        .chartYScale(domain: 0...alto)
        .chartYAxis {
            AxisMarks(position: .leading, values: [0, alto / 2]) { x in
                AxisGridLine(stroke: StrokeStyle(lineWidth: 0.5)).foregroundStyle(Superficie.traccia)
                AxisValueLabel { AsseMac.etichetta(AsseMac.durataTonda(x.as(Double.self) ?? 0, m)) }
            }
        }
        .chartXAxis { assiGiorni(etichette: true) }
        .chartXSelection(value: $giornoScelto)
        .environment(\.locale, AsseMac.locale)
        .chartPlotStyle { $0.clipped() }
    }

    private func righeGiorno(_ g: Memoria7g.Giorno) -> [String] {
        var r = [(g.etichetta ?? "") + (g.max.map { " · " + L.l("massimo", "peak") + " \(AsseMac.int($0))" } ?? "")]
        for k in (g.minuti_sopra ?? [:]).keys.sorted(by: { (Double($0) ?? 0) < (Double($1) ?? 0) }) {
            guard let v = g.minuti_sopra?[k], v > 0 else { continue }
            var t = L.l("sopra \(k)", "above \(k)") + " · " + AsseMac.durata(v, m)
            if let f = g.minuti_fermo?[k], f > 0 { t += " · " + m.p("legenda_numero_fermo", "numero che non si aggiorna", "number not updating") + " " + AsseMac.durata(f, m) }
            r.append(t)
        }
        return r
    }

    private var legendaMinuti: some View {
        let (k1, k2, k3) = chiavi
        return HStack(spacing: 14) {
            if let k1 { pezzo(Color.blue.opacity(0.45), L.l("sopra \(k1)", "above \(k1)")) }
            if let k2 { pezzo(.orange, L.l("sopra \(k2)", "above \(k2)")) }
            if let k3 { pezzo(.red, L.l("sopra \(k3)", "above \(k3)")) }
            pezzo(Color.gray.opacity(0.55), m.p("legenda_di_cui_fermo", "di cui col numero che non si aggiornava", "of which with the number not updating"))
        }
        .font(Testo.secondario).foregroundStyle(.secondary)
    }

    private func pezzo(_ c: Color, _ t: String) -> some View {
        HStack(spacing: 5) {
            RoundedRectangle(cornerRadius: 2).fill(c).frame(width: 12, height: 10)
            Text(t)
        }
    }

    private func assiGiorni(etichette: Bool) -> some AxisContent {
        AsseMac.giorni(dominio, etichette: etichette)
    }

    private func vicino(_ d: Date, _ pp: [Punto]) -> Punto? {
        pp.min { abs($0.t.timeIntervalSince(d)) < abs($1.t.timeIntervalSince(d)) }
    }

    private func riquadro(_ righe: [String]) -> some View {
        VStack(alignment: .leading, spacing: 1) {
            ForEach(Array(righe.enumerated()), id: \.offset) { i, r in
                Text(r).font(i == 0 ? Testo.secondario.weight(.semibold) : Testo.secondario)
            }
        }
        .padding(6)
        .background(Superficie.scheda, in: RoundedRectangle(cornerRadius: Raggio.piccolo))
        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo).strokeBorder(Superficie.bordo))
    }
}




struct BarraSuAsse: View {
    let frazione: Double
    let colore: Color

    var vuota = false

    var body: some View {
        GeometryReader { g in
            ZStack(alignment: .leading) {
                Capsule().fill(Superficie.traccia)
                if !vuota, frazione.isFinite {
                    Capsule().fill(colore).frame(width: max(3, g.size.width * min(1, max(0, frazione))))
                }
            }
        }
        .frame(height: 10)
    }
}


struct ScalaSuAsse: View {
    let massimo: Double

    var body: some View {
        GeometryReader { g in
            ForEach(0..<5, id: \.self) { i in
                let x = g.size.width * Double(i) / 4
                Text("\(AsseMac.int(massimo * Double(i) / 4)) GB")
                    .font(.caption).monospacedDigit().foregroundStyle(.secondary)
                    .fixedSize()
                    .position(x: i == 0 ? x + 14 : (i == 4 ? x - 18 : x), y: 7)
            }
        }
        .frame(height: 14)
    }
}





struct StrisciaSoglieMac: View {
    let soglie: [String: Double]
    let adesso: Double?

    private var bande: [(Double, Double, Color)] {
        let s = soglie
        var r: [(Double, Double, Color)] = []
        if let a = s["sforzo"], let b = s["attesa"] { r.append((a, b, Color.secondary.opacity(0.25))) }
        if let a = s["attesa"], let b = s["cedi"] { r.append((a, b, Color.orange.opacity(0.45))) }
        if let a = s["cedi"] { r.append((a, s["muro"] ?? 100, Color.red.opacity(0.5))) }
        return r
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Chart {
                RectangleMark(xStart: .value("da", 0), xEnd: .value("a", 100), yStart: .value("b", 0), yEnd: .value("t", 1))
                    .foregroundStyle(Superficie.traccia)
                ForEach(Array(bande.enumerated()), id: \.offset) { _, b in
                    RectangleMark(xStart: .value("da", b.0), xEnd: .value("a", b.1), yStart: .value("b", 0), yEnd: .value("t", 1))
                        .foregroundStyle(b.2)
                }
                ForEach(Array(Set(soglie.values)).sorted(), id: \.self) { v in
                    RuleMark(x: .value("soglia", v), yStart: .value("b", 0), yEnd: .value("t", 1))
                        .foregroundStyle(Color.primary.opacity(0.5))
                        .lineStyle(StrokeStyle(lineWidth: 1))
                }
                if let a = adesso {

                    RuleMark(x: .value("adesso", a), yStart: .value("b", 0), yEnd: .value("t", 1.25))
                        .foregroundStyle(Color.blue)
                        .lineStyle(StrokeStyle(lineWidth: 2.5))
                        .annotation(position: .top, spacing: 2) {
                            Text(L.l("adesso \(AsseMac.int(a))", "now \(AsseMac.int(a))")).font(.caption.weight(.semibold)).foregroundStyle(.blue)
                        }
                }


                ForEach([0] + Array(Set(soglie.values)).sorted(), id: \.self) { v in
                    PointMark(x: .value("numero", v), y: .value("sotto", -0.32))
                        .opacity(0)
                        .annotation(position: .overlay, alignment: .center) {
                            Text("\(AsseMac.int(v))").font(.caption).monospacedDigit().foregroundStyle(.secondary).fixedSize()
                        }
                }
            }
            .chartXScale(domain: 0...100, range: .plotDimension(startPadding: 8, endPadding: 16))
            .chartYScale(domain: -0.6...1.6)
            .chartYAxis(.hidden)
            .chartXAxis(.hidden)
            .frame(height: 64)

        }
    }
}
