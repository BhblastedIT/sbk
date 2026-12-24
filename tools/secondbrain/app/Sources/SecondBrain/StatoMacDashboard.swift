import Charts
import SwiftUI













struct FogliettiStatoMac: View {
    @Environment(Store.self) private var store

    var body: some View {
        RigaPillole(voci: VistaStatoMac.allCases.map { VocePillola(id: $0.rawValue, nome: nome($0), simbolo: simbolo($0), numero: numero($0)) },
                    scelta: Binding(get: { store.vistaStatoMac.rawValue },
                                    set: { store.vistaStatoMac = VistaStatoMac(rawValue: $0) ?? .dashboard }))
    }

    private func nome(_ v: VistaStatoMac) -> String {
        let m = store.statoMac
        return switch v {
        case .dashboard: m?.parole["foglio_dashboard"] ?? L.l("Dashboard", "Dashboard")
        case .memoria: m?.parole["foglio_memoria"] ?? L.l("Memoria", "Memory")
        case .disco: m?.parole["foglio_disco"] ?? L.l("Disco", "Disk")
        case .regole: m?.parole["foglio_regole"] ?? L.l("Regole del Mac", "Mac rules")
        case .pulizia: m?.parole["foglio_pulizia"] ?? L.l("Pulizia", "Cleanup")
        }
    }

    private func simbolo(_ v: VistaStatoMac) -> String {
        switch v {
        case .dashboard: "gauge.with.dots.needle.33percent"
        case .memoria: "memorychip"
        case .disco: "internaldrive"
        case .regole: "checklist"
        case .pulizia: "bubbles.and.sparkles"
        }
    }



    private func numero(_ v: VistaStatoMac) -> Int {
        if v == .pulizia { return store.statoMac?.pulizia?.n_aperte ?? 0 }
        guard v == .regole else { return 0 }
        if let n = store.statoMac?.adesso?.scelte_tue?.n { return n }
        if let n = store.statoMac?.regole?.da_scegliere?.count { return n }
        return store.strumenti?.regole_mac?.da_guardare ?? 0
    }
}








struct RigaStatoMacNonLetto: View {
    @Environment(Store.self) private var store

    var body: some View {
        if let e = store.erroreStatoMac {
            let ora = store.statoMacLettoAlle.map { DashboardStatoMac.ora($0) }
            let testo: String = if let m = store.statoMac, let ora {
                m.p("non_aggiornato", "Stato del Mac non aggiornato. Ultima lettura alle {ora}.",
                    "Mac status not updated. Last read at {ora}.", ["ora": ora])
            } else {
                e
            }
            RigaNonAggiornato(testo: testo, aiuto: e)
        }
    }
}



struct DashboardStatoMac: View {
    let stato: Stato
    @Environment(Store.self) private var store

    var body: some View {
        let m = store.statoMac




        VStack(alignment: .leading, spacing: 14) {
            verdetto(m)
            if let m, m.adesso == nil, m.guasta("adesso") {

                nonSiLegge(m, "non_si_legge_verdetto", "Come sta il Mac adesso non si legge.",
                           "How the Mac is doing can't be read right now.")
            }
            numeri(m)
            if let m { figura(m) }


            if let m, let d = m.da_migliorare { migliorare(d, m) }
            if let m, m.guasta("da_migliorare") {
                nonSiLegge(m, "non_si_legge_da_migliorare", "Che cosa migliorare adesso non si legge.",
                           "What's worth improving can't be read right now.")
            }
            colonne(m)

            if let m, m.successo == nil, m.guasta("successo") {
                nonSiLegge(m, "non_si_legge_successo", "Che cosa è successo adesso non si legge.",
                           "What happened can't be read right now.")
            }
            if let m, m.chi_pesa == nil, m.guasta("chi_pesa") {
                nonSiLegge(m, "non_si_legge_chi_pesa", "Chi usa la memoria adesso non si legge.",
                           "What is using memory can't be read right now.")
            }

            if let s = store.strumenti {
                ForEach(Array(RegistroSezioni.inStatoDelMac.enumerated()), id: \.offset) { _, pezzo in
                    pezzo(stato, s.automatismi)
                }
            }
        }
    }


    private func nonSiLegge(_ m: StatoMac, _ chiave: String, _ it: String, _ en: String) -> some View {
        RigaNonSiLegge(testo: m.p(chiave, it, en))
    }




    private func verdetto(_ m: StatoMac?) -> some View {
        let v = m?.adesso?.verdetto
        let tono = v?.tono ?? "neutro"
        var righe: [RigaVerdetto] = []
        if let c = v?.chiede, !c.isEmpty {
            righe.append(RigaVerdetto(testo: c, tono: tono == "neutro" ? "attenzione" : tono))
        }
        if let n = v?.nota, !n.isEmpty { righe.append(RigaVerdetto(testo: n)) }
        for f in v?.non_si_sa ?? [] { righe.append(RigaVerdetto(testo: f)) }
        if let s = m?.adesso?.scelte_tue, let f = s.frase, (s.n ?? 0) > 0 {



            righe.append(RigaVerdetto(testo: f, tono: s.urgente == true ? "errore" : "neutro",
                                      azione: { store.vistaStatoMac = .regole }))
        }
        return VerdettoPagina(frase: v?.frase ?? fraseRipiego, tono: tono, righe: righe)
    }


    private var fraseRipiego: String {
        if let pct = store.strumenti?.guardiano.pressione.pct {
            return L.l("Memoria \(pct) su 100.", "Memory \(pct) of 100.")
        }

        return store.statoMac?.parole["stato_non_si_legge"]
            ?? L.l("Lo stato del Mac adesso non si legge.", "Mac status can't be read right now.")
    }





    private static func tessera(_ id: String, _ vista: VistaStatoMac, _ titolo: String, _ valore: String, _ nota: String?,
                                _ tono: String) -> DatiTessera {
        DatiTessera(id: id, titolo: titolo, valore: valore, nota: nota, tono: tono,
                    azione: DatiTessera.Azione(tipo: "vista", arg: vista.rawValue))
    }

    private func tessere(_ m: StatoMac?) -> [DatiTessera] {
        if let n = m?.adesso?.numeri {
            let voci: [(String, Adesso.Numero?, VistaStatoMac)] = [("memoria", n.memoria, .memoria), ("fermi", n.fermi, .memoria),
                                                                   ("disco", n.disco, .disco), ("regole", n.regole, .regole)]

            let urgente = m?.adesso?.scelte_tue?.urgente == true
            return voci.compactMap { id, x, base in
                guard let x, let t = x.titolo, let v = x.valore else { return nil }
                var tono = x.tono ?? "neutro"
                if id == "regole", urgente, tono == "neutro" { tono = "errore" }
                return Self.tessera(id, VistaStatoMac(salto: x.vista) ?? base, t, v, x.nota, tono)
            }
        }


        var r: [DatiTessera] = []
        if let pct = store.strumenti?.guardiano.pressione.pct {
            r.append(Self.tessera("memoria", .memoria, L.l("Memoria", "Memory"),
                                  L.l("\(pct) su 100", "\(pct) of 100"), nil, "neutro"))
        }
        if let d = stato.disco {
            r.append(Self.tessera("disco", .disco, L.l("Disco", "Disk"),

                                  L.l("\(AsseMac.intero(Double(d.libero_gb))) GB liberi", "\(AsseMac.intero(Double(d.libero_gb))) GB free"), nil,
                                  d.salute == "ok" ? "neutro" : d.salute))
        }
        if let rm = store.strumenti?.regole_mac, !rm.regole.isEmpty {
            let ok = rm.regole.count - rm.da_guardare
            r.append(Self.tessera("regole", .regole, L.l("Regole del Mac", "Mac rules"),
                                  L.l("\(ok) su \(rm.regole.count) a posto", "\(ok) of \(rm.regole.count) fine"), nil, "neutro"))
        }
        return r
    }

    @ViewBuilder private func numeri(_ m: StatoMac?) -> some View {
        let t = tessere(m)
        if !t.isEmpty {


            FilaTessere(tessere: t) { x in
                { store.vistaStatoMac = VistaStatoMac(rawValue: x.azione?.arg ?? "") ?? .dashboard }
            }
        }
    }



    @ViewBuilder private func figura(_ m: StatoMac) -> some View {
        let ha24 = (m.memoria_24h?.punti.isEmpty == false)
        let ha7 = (m.memoria_7g?.punti.isEmpty == false)
        if ha24 || ha7 {

            let sette = ha7 && (store.memoriaSetteGiorni || !ha24)
            VStack(alignment: .leading, spacing: 10) {
                HStack(alignment: .firstTextBaseline) {
                    Text(sette ? m.p("figura_titolo_7g", "La memoria, ultimi 7 giorni", "Memory, last 7 days")
                               : m.p("figura_titolo", "La memoria, ultime 24 ore", "Memory, last 24 hours"))
                        .font(Testo.titoloGruppo)
                    Spacer(minLength: Spazio.fratelli)
                    if ha24 && ha7 {
                        Picker("", selection: Binding(get: { store.memoriaSetteGiorni }, set: { store.memoriaSetteGiorni = $0 })) {
                            Text(m.p("figura_24h", "24 ore", "24 hours")).tag(false)
                            Text(m.p("figura_7g", "7 giorni", "7 days")).tag(true)
                        }
                        .pickerStyle(.segmented)
                        .labelsHidden()
                        .fixedSize()
                    }
                }


                if let f = Self.fraseVecchia(m) {
                    Label(f, systemImage: "clock.badge.exclamationmark")
                        .font(Testo.secondario).foregroundStyle(.secondary)
                }


                GraficoMemoriaMac(m: m, setteGiorni: sette)
                    .frame(height: 196)
            }
            .scheda()
        } else if m.guasta("memoria_24h") || m.guasta("memoria_7g") {
            nonSiLegge(m, "non_si_legge_figura", "La memoria delle ultime 24 ore adesso non si legge.",
                       "Memory over the last 24 hours can't be read right now.")
        }
    }


    static func fraseVecchia(_ m: StatoMac) -> String? {
        guard m.memoria_24h?.vecchia == true, let f = m.memoria_24h?.frase_vecchia, !f.isEmpty else { return nil }
        return f
    }



    @ViewBuilder private func colonne(_ m: StatoMac?) -> some View {
        if let m, m.successo == nil && m.chi_pesa == nil {

            EmptyView()
        } else if let m, m.successo == nil || m.chi_pesa == nil {

            successo(m)
            chiPesa(m)
        } else if let m {


            HStack(alignment: .top, spacing: 12) {
                successo(m).frame(maxWidth: .infinity, alignment: .topLeading)
                chiPesa(m).frame(maxWidth: .infinity, alignment: .topLeading)
            }
        }
    }

    @ViewBuilder private func successo(_ m: StatoMac) -> some View {
        if let s = m.successo {
            VStack(alignment: .leading, spacing: 8) {
                Text(m.p("che_cosa_e_successo", "Che cosa è successo", "What happened")).font(Testo.titoloGruppo)
                let voci = Array((s.voci ?? []).prefix(4))
                if voci.isEmpty {
                    Text(s.vuoto ?? m.p("successo_vuoto_mai", "Niente negli ultimi 7 giorni.", "Nothing in the last 7 days."))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                ForEach(Array(voci.enumerated()), id: \.offset) { _, v in
                    HStack(alignment: .firstTextBaseline, spacing: 10) {
                        Text(v.quando ?? "").font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary)
                            .frame(width: 96, alignment: .leading)
                        Text(v.frase ?? "").fixedSize(horizontal: false, vertical: true)
                        Spacer(minLength: Spazio.fratelli)
                        if let c = v.chi_parola { Text(c).font(Testo.secondario).foregroundStyle(.secondary) }
                    }
                }
                tutto(m)
            }
            .scheda()
        } else {
            Color.clear.frame(height: 0)
        }
    }

    @ViewBuilder private func chiPesa(_ m: StatoMac) -> some View {
        if let c = m.chi_pesa {
            let voci = Array((c.voci ?? []).prefix(3))
            let ram = max(1, c.ram_gb ?? voci.compactMap(\.gb).max() ?? 1)
            VStack(alignment: .leading, spacing: 8) {
                HStack(alignment: .firstTextBaseline) {
                    Text(m.p("chi_usa_adesso", "Chi usa più memoria adesso", "Using the most memory now")).font(Testo.titoloGruppo)
                    Spacer(minLength: Spazio.fratelli)
                    if c.vecchia == true, let f = c.frase_vecchia {
                        Text(f).font(Testo.secondario).foregroundStyle(.secondary)
                    }
                }
                ForEach(Array(voci.enumerated()), id: \.offset) { _, v in
                    HStack(spacing: 10) {
                        Text(v.nome ?? "").lineLimit(1).truncationMode(.tail)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .help(v.frase ?? "")
                        ZStack(alignment: .leading) {
                            Capsule().fill(Superficie.traccia)

                            if let gb = v.gb {
                                Capsule().fill(v.nostro == true ? Color.blue : Color.gray)
                                    .frame(width: max(2, 120 * min(1, max(0, gb) / ram)))
                            }
                        }
                        .frame(width: 120, height: 8)
                        Text(Self.peso(v, m)).font(Testo.cifreInColonna).lineLimit(1).minimumScaleFactor(0.8)
                            .frame(width: 64, alignment: .trailing)
                    }
                }


                if let resto = c.resto_primi_gb, resto > 0 {
                    HStack(spacing: 10) {
                        Text(m.p("resto_nome", "Tutto il resto", "Everything else")).lineLimit(1)
                            .foregroundStyle(.secondary)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .help(c.frase_resto_primi ?? "")
                        ZStack(alignment: .leading) {
                            Capsule().fill(Superficie.traccia)
                            Capsule().fill(Color.gray.opacity(0.45))
                                .frame(width: max(2, 120 * min(1, resto / ram)))
                        }
                        .frame(width: 120, height: 8)
                        Text(c.resto_primi_peso ?? Self.gb(resto)).font(Testo.cifreInColonna).foregroundStyle(.secondary)
                            .lineLimit(1).minimumScaleFactor(0.8)
                            .frame(width: 64, alignment: .trailing)
                    }
                }
                tutto(m)
            }
            .scheda()
        } else {
            Color.clear.frame(height: 0)
        }
    }

    private func tutto(_ m: StatoMac) -> some View {
        Button { store.vistaStatoMac = .memoria } label: {
            Text(m.p("tutto", "Tutto", "All of it") + " ›").font(Testo.secondario)
        }
        .buttonStyle(.link)
    }



    private func migliorare(_ d: DaMigliorare, _ m: StatoMac) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(m.p("da_migliorare_titolo", "Da migliorare", "Worth improving")).font(Testo.titoloGruppo)
            let voci = Array((d.voci ?? []).prefix(3))
            if voci.isEmpty {
                Text(d.vuoto ?? "").font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)


                if let v = d.vicino?.frase, !v.isEmpty {
                    Label { Text(v).fixedSize(horizontal: false, vertical: true) } icon: {
                        Image(systemName: "arrow.forward.circle").foregroundStyle(.secondary)
                    }
                    .font(Testo.secondario)
                }
            } else {
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(Array(voci.enumerated()), id: \.offset) { i, v in
                        if i > 0 { Separatore() }
                        HStack(alignment: .firstTextBaseline, spacing: 10) {
                            Image(systemName: "arrow.up.forward.circle").foregroundStyle(.secondary)
                            Text(v.frase ?? "").fixedSize(horizontal: false, vertical: true)
                            Spacer(minLength: Spazio.fratelli)
                            if let c = v.chi_parola { Text(c).font(Testo.secondario).foregroundStyle(.secondary) }
                        }
                        .padding(.vertical, 8)
                    }
                }
                .padding(.horizontal, 14)
                .scheda(interno: 0)
            }
        }
    }





    static func colore(_ tono: String) -> Color { Tono.colore(tono) }

    static func ora(_ d: Date) -> String {
        let f = DateFormatter()
        f.dateFormat = "HH:mm"
        return f.string(from: d)
    }



    static func peso(_ v: ChiPesa.Voce, _ m: StatoMac) -> String {
        if let p = v.peso, !p.isEmpty { return p }
        if let g = v.gb { return gb(g) }
        return m.p("non_letto", "Non letto", "Not read")
    }


    static func gb(_ x: Double) -> String {
        if x < 0.05 { return L.l("meno di 0,1 GB", "under 0.1 GB") }
        let n = x.formatted(.number.precision(.fractionLength(x < 10 ? 1 : 0)).locale(Locale(identifier: L.l("it_IT", "en_US"))))
        return "\(n) GB"
    }
}









struct GraficoMemoriaMac: View {
    let m: StatoMac
    let setteGiorni: Bool
    @State private var scelto: Date?

    private struct Punto: Identifiable {
        let id: Int
        let t: Date
        let pct: Double?
        let gb: Double?
        let tratto: Int
    }

    private struct Fascia: Identifiable {
        let id: Int
        let da: Date
        let a: Date
    }

    private struct Segno: Identifiable {
        let id: Int
        let t: Date
        let tipo: String
        let chi: String
        let testo: String
        let frase: String
    }

    private static func data(_ t: Double) -> Date { Date(timeIntervalSince1970: t) }


    private func dentro(_ x: Double?) -> Double? { x.map { max(0, min(cimaGrezza, $0)) } }

    private var punti: [Punto] {
        if setteGiorni {
            return (m.memoria_7g?.punti ?? []).enumerated().map { i, p in
                Punto(id: i, t: Self.data(p.t), pct: dentro(p.max), gb: dentro(p.gb), tratto: p.tratto ?? 0)
            }
        }
        return (m.memoria_24h?.punti ?? []).enumerated().map { i, p in
            Punto(id: i, t: Self.data(p.t), pct: dentro(p.pct), gb: dentro(p.gb), tratto: p.tratto ?? 0)
        }
    }


    private var cimaGrezza: Double {
        let gb = setteGiorni ? (m.memoria_7g?.punti ?? []).compactMap(\.gb) : (m.memoria_24h?.punti ?? []).compactMap(\.gb)
        let alto = gb.filter(\.isFinite).max() ?? 0
        return max(110, min(10_000, alto * 1.1))
    }



    static func coloreSegno(tipo: String?, chi: String?) -> Color {
        if tipo == "fermo" { return .orange }
        return chi == "da_solo" ? .green : .secondary
    }

    private var buchi: [Fascia] {
        let b = setteGiorni ? (m.memoria_7g?.buchi ?? []) : (m.memoria_24h?.buchi ?? [])
        return b.enumerated().map { Fascia(id: $0.offset, da: Self.data($0.element.da), a: Self.data($0.element.a)) }
    }

    private var fermi: [Fascia] {
        let b = setteGiorni ? (m.memoria_7g?.fermo ?? []) : (m.memoria_24h?.fermo ?? [])
        return b.enumerated().map { Fascia(id: $0.offset, da: Self.data($0.element.da), a: Self.data($0.element.a)) }
    }

    private var fraseFermo: String? { setteGiorni ? m.memoria_7g?.frase_fermo : m.memoria_24h?.frase_fermo }

    private var segni: [Segno] {
        let s = setteGiorni ? (m.memoria_7g?.segni ?? []) : (m.memoria_24h?.segni ?? [])
        let tutti = s.enumerated().map { i, x in
            let d = Self.data(x.t)
            let ora = setteGiorni ? d.formatted(.dateTime.day().month(.abbreviated).locale(locale)) : DashboardStatoMac.ora(d)
            return Segno(id: i, t: d, tipo: x.tipo ?? "", chi: x.chi ?? "",
                         testo: [ora, x.parola ?? ""].filter { !$0.isEmpty }.joined(separator: " "), frase: x.frase ?? "")
        }



        let largo = max(1, dominio.upperBound.timeIntervalSince(dominio.lowerBound))
        var ultimo: Date?
        var r: [Segno] = []
        for x in tutti.sorted(by: { $0.t > $1.t }) {
            if let u = ultimo, u.timeIntervalSince(x.t) < largo / 7 {
                r.append(Segno(id: x.id, t: x.t, tipo: x.tipo, chi: x.chi, testo: "", frase: x.frase))
            } else {
                r.append(x)
                ultimo = x.t
            }
        }
        return r.sorted { $0.t < $1.t }
    }


    private var soglie: [SogliaMemoria] {
        if let s = m.memoria_24h?.soglie, !s.isEmpty { return s }
        guard let a = m.adesso?.soglie else { return [] }
        var r: [SogliaMemoria] = []
        if let x = a["sforzo"] { r.append(SogliaMemoria(pct: x, nome: m.p("soglia_sforzo", "sopra {n} sotto sforzo", "working hard above {n}", ["n": "\(AsseMac.int(x))"]))) }
        if let x = a["attesa"] { r.append(SogliaMemoria(pct: x, nome: m.p("soglia_attesa", "sopra {n} i lavori nuovi aspettano", "new jobs wait above {n}", ["n": "\(AsseMac.int(x))"]))) }
        if let x = a["muro"] { r.append(SogliaMemoria(pct: x, nome: m.p("soglia_muro", "il Mac si riavvia da solo", "the Mac restarts by itself"))) }
        return r
    }

    private var locale: Locale { Locale(identifier: L.l("it_IT", "en_US")) }



    private var cima: Double { cimaGrezza }


    private func vicini(_ a: Punto?, _ b: Punto?) -> Bool {
        guard let p = a?.pct, let g = b?.gb else { return false }
        return abs(p - g) < 9
    }


    private var dominio: ClosedRange<Date> {
        let da = (setteGiorni ? m.memoria_7g?.da : m.memoria_24h?.da).map(Self.data) ?? punti.first?.t ?? Date()
        let a = (setteGiorni ? m.memoria_7g?.a : m.memoria_24h?.a).map(Self.data) ?? punti.last?.t ?? Date()

        let largo = max(60, abs(a.timeIntervalSince(da)))
        let r = AsseMac.intervallo(da, a)
        return r.lowerBound...r.upperBound.addingTimeInterval(largo * 0.055)
    }



    private var numeriInFondo: Bool { !setteGiorni && m.memoria_24h?.vecchia != true }



    private func aDestra(_ t: Date) -> Bool {
        t.timeIntervalSince(dominio.lowerBound) < dominio.upperBound.timeIntervalSince(dominio.lowerBound) / 2
    }


    private func inBasso(_ t: Date) -> Bool { aDestra(t) && !setteGiorni }

    private func colore(_ pct: Double) -> Color {
        guard let s = m.adesso?.soglie else { return .secondary }
        if let x = s["muro"], pct >= x { return .red }
        if let x = s["attesa"], pct >= x { return .orange }
        return .secondary
    }

    var body: some View {
        let punti = self.punti
        let ultimo = punti.last { $0.pct != nil }
        let ultimoGb = punti.last { $0.gb != nil }
        let massimo = setteGiorni ? nil : m.memoria_24h?.massimo
        VStack(alignment: .leading, spacing: 8) {
            Chart {
                ForEach(buchi) { b in
                    RectangleMark(xStart: .value("da", b.da), xEnd: .value("a", b.a),
                                  yStart: .value("basso", 0), yEnd: .value("alto", cima))
                        .foregroundStyle(Color.secondary.opacity(0.07))
                }
                ForEach(fermi) { b in
                    RectangleMark(xStart: .value("da", b.da), xEnd: .value("a", b.a),
                                  yStart: .value("basso", 0), yEnd: .value("alto", cima))
                        .foregroundStyle(Color.secondary.opacity(0.18))
                }
                ForEach(soglie, id: \.pct) { s in


                    if setteGiorni {
                        RuleMark(y: .value("soglia", s.pct))
                            .lineStyle(StrokeStyle(lineWidth: 1, dash: [4, 3]))
                            .foregroundStyle(colore(s.pct).opacity(0.75))
                    } else {
                        RuleMark(y: .value("soglia", s.pct))
                            .lineStyle(StrokeStyle(lineWidth: 1, dash: [4, 3]))
                            .foregroundStyle(colore(s.pct).opacity(0.75))
                            .annotation(position: .top, alignment: .leading, spacing: 1) {
                                Text(s.nome ?? "\(AsseMac.int(s.pct))").font(.caption).foregroundStyle(colore(s.pct))
                            }
                    }
                }
                ForEach(punti) { p in
                    if let pct = p.pct {
                        AreaMark(x: .value("ora", p.t), y: .value("memoria", pct), series: .value("tratto", "a\(p.tratto)"),
                                 stacking: .unstacked)
                            .foregroundStyle(Color.blue.opacity(0.14))
                        LineMark(x: .value("ora", p.t), y: .value("memoria", pct), series: .value("tratto", "m\(p.tratto)"))
                            .foregroundStyle(Color.blue)
                            .lineStyle(StrokeStyle(lineWidth: 1.6))
                    }
                    if let gb = p.gb {
                        LineMark(x: .value("ora", p.t), y: .value("memoria", gb), series: .value("tratto", "g\(p.tratto)"))
                            .foregroundStyle(Color.purple)
                            .lineStyle(StrokeStyle(lineWidth: 1.2, dash: [2, 2]))
                    }
                }
                ForEach(segni) { s in


                    let colore = Self.coloreSegno(tipo: s.tipo, chi: s.chi)
                    RuleMark(x: .value("segno", s.t), yStart: .value("basso", 0), yEnd: .value("alto", cima))
                        .foregroundStyle(colore)
                        .lineStyle(StrokeStyle(lineWidth: 1.2))




                        .annotation(position: aDestra(s.t) ? .trailing : .leading,
                                    alignment: inBasso(s.t) ? .bottom : .top, spacing: 4) {
                            if !s.testo.isEmpty {
                                Text(s.testo).font(.caption.weight(.medium)).foregroundStyle(colore)
                                    .padding(.horizontal, inBasso(s.t) ? 3 : 0)
                                    .background(inBasso(s.t) ? Superficie.scheda.opacity(0.9) : Color.clear,
                                                in: RoundedRectangle(cornerRadius: 3))
                                    .padding(.bottom, inBasso(s.t) ? 3 : 0)
                            }
                        }
                }
                if let x = massimo, let pct = dentro(x.pct), let t = x.t {
                    PointMark(x: .value("ora", Self.data(t)), y: .value("memoria", pct))
                        .foregroundStyle(Color.blue)
                        .symbolSize(28)
                        .annotation(position: .top, spacing: 3) {
                            Text("\(AsseMac.int(pct))").font(.caption.weight(.semibold)).monospacedDigit()
                        }
                }
                if numeriInFondo, let u = ultimo, let pct = u.pct {
                    PointMark(x: .value("ora", u.t), y: .value("memoria", pct))
                        .foregroundStyle(Color.blue)
                        .symbolSize(18)
                        .annotation(position: vicini(ultimo, ultimoGb) ? .topTrailing : .trailing, spacing: 4) {
                            Text("\(AsseMac.int(pct))").font(.caption.weight(.semibold)).monospacedDigit()
                        }
                }
                if numeriInFondo, let u = ultimoGb, let gb = u.gb {
                    PointMark(x: .value("ora", u.t), y: .value("memoria", gb))
                        .foregroundStyle(Color.purple)
                        .symbolSize(12)
                        .annotation(position: vicini(ultimo, ultimoGb) ? .bottomTrailing : .trailing, spacing: 4) {

                            Text(m.adesso?.compressa_testo ?? DashboardStatoMac.gb(gb))
                                .font(.caption.weight(.medium)).foregroundStyle(Color.purple)
                        }
                }
                if let scelto, let p = vicino(scelto, punti) {
                    RuleMark(x: .value("scelto", p.t))
                        .foregroundStyle(Color.secondary.opacity(0.5))

                        .annotation(position: .top, alignment: .center, spacing: 0,
                                    overflowResolution: .init(x: .fit(to: .chart), y: .fit(to: .chart))) {
                            riquadro(p)
                        }
                }
            }
            .chartXScale(domain: dominio)
            .chartYScale(domain: 0...cima)
            .chartYAxis {
                AxisMarks(position: .leading, values: [0, 25, 50, 75, 100]) { _ in
                    AxisGridLine(stroke: StrokeStyle(lineWidth: 0.5)).foregroundStyle(Superficie.traccia)
                    AxisValueLabel()
                }
            }
            .chartXAxis {


                if setteGiorni {
                    AsseMac.giorni(dominio, etichette: true)
                } else {
                    AxisMarks(values: AsseMac.ore(dominio, passo: 3)) { _ in
                        AxisGridLine(stroke: StrokeStyle(lineWidth: 0.5)).foregroundStyle(Superficie.traccia)
                        AxisValueLabel(format: .dateTime.hour(.twoDigits(amPM: .omitted)).minute(.twoDigits), anchor: .top)
                    }
                }
            }
            .chartXSelection(value: $scelto)
            .chartLegend(.hidden)


            .environment(\.locale, locale)
            legenda
            if setteGiorni, let f = m.memoria_7g?.frase { Text(f).font(Testo.secondario).foregroundStyle(.secondary) }

        }
    }

    private func vicino(_ d: Date, _ punti: [Punto]) -> Punto? {
        punti.min { abs($0.t.timeIntervalSince(d)) < abs($1.t.timeIntervalSince(d)) }
    }


    private func riquadro(_ p: Punto) -> some View {
        let quando = setteGiorni ? p.t.formatted(.dateTime.weekday(.abbreviated).day().hour().minute().locale(locale))
            : DashboardStatoMac.ora(p.t)
        var righe = [quando]
        if let pct = p.pct {
            righe.append(nomeLinea + " · \(AsseMac.int(pct))")
        }
        if let gb = p.gb {
            righe.append(m.p("legenda_compressa", "Memoria compressa, GB", "Compressed memory, GB") + " · " + DashboardStatoMac.gb(gb))
        }
        return VStack(alignment: .leading, spacing: 1) {
            ForEach(Array(righe.enumerated()), id: \.offset) { i, r in
                Text(r).font(i == 0 ? Testo.secondario.weight(.semibold) : Testo.secondario)
            }
        }
        .padding(6)
        .background(Superficie.scheda, in: RoundedRectangle(cornerRadius: Raggio.piccolo))
        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo).strokeBorder(Superficie.bordo))
    }


    private var nomeLinea: String {
        setteGiorni ? L.l("massimo di ogni ora, su 100", "peak of each hour, of 100")
            : m.p("legenda_memoria", "Memoria, su 100", "Memory, of 100")
    }

    private var legenda: some View {
        let massimo = setteGiorni ? nil : m.memoria_24h?.massimo?.frase
        let pezzi = HStack(spacing: 14) {
            HStack(spacing: 5) {
                Capsule().fill(Color.blue).frame(width: 14, height: 2.5)
                Text(nomeLinea)
            }
            HStack(spacing: 5) {
                Rectangle().fill(.clear).frame(width: 14, height: 2)
                    .overlay(Rectangle().stroke(Color.purple, style: StrokeStyle(lineWidth: 1.5, dash: [2, 2])).frame(height: 0.5))
                Text(m.p("legenda_compressa", "Memoria compressa, GB", "Compressed memory, GB") + " · "
                     + m.p("stessa_scala", "stessa scala", "same scale"))
            }
            if !fermi.isEmpty, let f = fraseFermo {
                HStack(spacing: 5) {
                    RoundedRectangle(cornerRadius: 2).fill(Color.secondary.opacity(0.3)).frame(width: 12, height: 10)
                    Text(f)
                }
            }
            if !buchi.isEmpty {
                HStack(spacing: 5) {
                    RoundedRectangle(cornerRadius: 2).fill(Color.secondary.opacity(0.12)).frame(width: 12, height: 10)
                    Text(m.p("nessun_dato", "Nessun dato", "No data"))
                }
            }
        }

        let nomiSoglie = HStack(spacing: 14) {
            ForEach(soglie, id: \.pct) { s in
                HStack(spacing: 5) {
                    Rectangle().fill(.clear).frame(width: 14, height: 2)
                        .overlay(Rectangle().stroke(colore(s.pct), style: StrokeStyle(lineWidth: 1.2, dash: [3, 2])).frame(height: 0.5))
                    Text(s.nome ?? "\(AsseMac.int(s.pct))").foregroundStyle(colore(s.pct))
                }
            }
        }
        return VStack(alignment: .leading, spacing: 4) {
            if setteGiorni && !soglie.isEmpty { nomiSoglie }
            ViewThatFits(in: .horizontal) {
                HStack(spacing: 14) {
                    pezzi
                    Spacer(minLength: Spazio.fratelli)
                    if let massimo { Text(massimo) }
                }
                VStack(alignment: .leading, spacing: 4) {
                    pezzi
                    if let massimo { Text(massimo) }
                }
            }
        }
        .font(Testo.secondario)
        .foregroundStyle(.secondary)
    }
}
