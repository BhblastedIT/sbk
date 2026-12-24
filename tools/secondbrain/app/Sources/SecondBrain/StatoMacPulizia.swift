import Charts
import SwiftUI














struct PuliziaMac: Decodable {
    let letto: Bool?
    let n_aperte: Int?
    let valore: String?
    let frase_conto: String?
    let frase_vecchia: String?
    let giorni_max: NumeroMac?
    let titolo_chiuse: String?
    let vuoto: String?
    let gruppi: [Gruppo]

    enum CodingKeys: String, CodingKey {
        case letto, n_aperte, valore, frase_conto, frase_vecchia, giorni_max, titolo_chiuse, vuoto, gruppi
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func v<T: Decodable>(_ k: CodingKeys) -> T? { (try? c.decodeIfPresent(Lieve<T>.self, forKey: k))?.valore }
        letto = v(.letto); n_aperte = v(.n_aperte); valore = v(.valore); frase_conto = v(.frase_conto)
        frase_vecchia = v(.frase_vecchia); giorni_max = v(.giorni_max); titolo_chiuse = v(.titolo_chiuse)
        vuoto = v(.vuoto)

        gruppi = Array(((v(.gruppi) as [Lieve<Gruppo>]?) ?? []).compactMap(\.valore).prefix(6))
    }

    struct Gruppo: Decodable, Identifiable {
        let chiave: String?
        let titolo: String?
        let n: Int?
        let vuoto: String?
        let voci: [Voce]
        let chiuse: [Voce]
        var id: String { chiave ?? titolo ?? "" }

        enum CodingKeys: String, CodingKey { case chiave, titolo, n, vuoto, voci, chiuse }

        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: CodingKeys.self)
            func v<T: Decodable>(_ k: CodingKeys) -> T? { (try? c.decodeIfPresent(Lieve<T>.self, forKey: k))?.valore }
            chiave = v(.chiave); titolo = v(.titolo); n = v(.n); vuoto = v(.vuoto)


            voci = Array(((v(.voci) as [Lieve<Voce>]?) ?? []).compactMap(\.valore).filter { $0.id != nil }.prefix(100))
            chiuse = Array(((v(.chiuse) as [Lieve<Voce>]?) ?? []).compactMap(\.valore).filter { $0.id != nil }.prefix(20))
        }
    }

    struct Voce: Decodable {
        let id: String?
        let titolo: String?
        let stato_nome: String?
        let stato_segno: String?
        let stato_colore: String?
        let priorita: Int?
        let priorita_nome: String?
        let giorni: NumeroMac?
        let aspetta: String?
        let frase_chiusa: String?

        enum CodingKeys: String, CodingKey {
            case id, titolo, stato_nome, stato_segno, stato_colore, priorita, priorita_nome, giorni, aspetta, frase_chiusa
        }

        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: CodingKeys.self)
            func v<T: Decodable>(_ k: CodingKeys) -> T? { (try? c.decodeIfPresent(Lieve<T>.self, forKey: k))?.valore }
            id = v(.id); titolo = v(.titolo); stato_nome = v(.stato_nome); stato_segno = v(.stato_segno)
            stato_colore = v(.stato_colore); priorita = v(.priorita); priorita_nome = v(.priorita_nome)
            giorni = v(.giorni); aspetta = v(.aspetta); frase_chiusa = v(.frase_chiusa)
        }
    }
}



struct PuliziaStatoMac: View {
    let m: StatoMac
    let p: PuliziaMac
    @Environment(Store.self) private var store

    @State private var chiuseAperte: Set<String> = AsseMac.apertiNelBanco ? ["*"] : []

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            testa
            if (p.n_aperte ?? 0) > 0 { figura }
            ForEach(p.gruppi) { g in gruppo(g) }
        }
    }



    private var testa: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .firstTextBaseline, spacing: 10) {
                Text(m.p("foglio_pulizia", "Pulizia", "Cleanup")).font(Testo.titoloGruppo).foregroundStyle(.secondary)
                if let valore = p.valore {
                    Text(valore).font(.title2.weight(.semibold)).monospacedDigit()
                }
                if let conto = p.frase_conto, !conto.isEmpty {
                    Text(conto).font(Testo.corpo).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            Text([m.p("pulizia_sottotitolo", "Le task con il segno della pulizia, dalle tue attività. Il clic apre la task.",
                      "Tasks marked for cleanup, from your tasks. Click one to open it."), p.frase_vecchia ?? ""]
                    .filter { !$0.isEmpty }.joined(separator: " "))
                .font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
            if let vuoto = p.vuoto, !vuoto.isEmpty {
                Label(vuoto, systemImage: "checkmark.circle")
                    .font(Testo.secondario).foregroundStyle(.secondary)
                    .padding(.top, 4)
            }
        }
    }



    @ViewBuilder private var figura: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(m.p("pulizia_figura_titolo", "Da quanto aspettano", "How long they've been waiting"))
                .font(Testo.titoloGruppo)
            AttesaPuliziaMac(m: m, p: p)
            LegendaPuliziaMac(m: m, p: p)
        }
        .scheda()
    }



    private func gruppo(_ g: PuliziaMac.Gruppo) -> some View {
        let chiave = g.id
        let aperte = Binding<Bool>(
            get: { chiuseAperte.contains(chiave) || chiuseAperte.contains("*") },
            set: { si in
                if chiuseAperte.contains("*") { chiuseAperte = Set(p.gruppi.map(\.id)) }
                if si { chiuseAperte.insert(chiave) } else { chiuseAperte.remove(chiave) }
            })
        return VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .firstTextBaseline) {
                Text(g.titolo ?? chiave).font(Testo.titoloGruppo)
                Spacer(minLength: Spazio.fratelli)
                Text("\(g.n ?? g.voci.count)").font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary)
            }
            if g.voci.isEmpty {
                Label(g.vuoto ?? "", systemImage: "checkmark.circle")
                    .font(Testo.secondario).foregroundStyle(.secondary)
            } else {
                VStack(spacing: 0) {
                    ForEach(Array(g.voci.enumerated()), id: \.offset) { i, v in
                        if i > 0 { Separatore().padding(.leading, 44) }
                        riga(v, chiusa: false)
                    }
                }
                .scheda(interno: 0)
            }
            if !g.chiuse.isEmpty {

                let titoloChiuse = p.titolo_chiuse ?? m.p("pulizia_chiuse_titolo", "Chiuse negli ultimi 7 giorni",
                                                          "Closed in the last 7 days")
                ApribileSulTitolo(titolo: titoloChiuse + " · \(g.chiuse.count)", aperto: aperte, font: Testo.secondario) {
                    VStack(spacing: 0) {
                        ForEach(Array(g.chiuse.enumerated()), id: \.offset) { i, v in
                            if i > 0 { Separatore().padding(.leading, 44) }
                            riga(v, chiusa: true)
                        }
                    }
                    .scheda(interno: 0)
                    .padding(.top, 8)
                }
            }
        }
    }


    private func riga(_ v: PuliziaMac.Voce, chiusa: Bool) -> some View {
        let dettaglio = chiusa ? (v.frase_chiusa ?? v.stato_nome ?? "")
            : [v.stato_nome, v.aspetta].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · ")
        return Button {
            if let id = v.id { Task { await store.apriTaskInAttivita(id) } }
        } label: {
            HStack(alignment: .center, spacing: 12) {
                Image(systemName: v.stato_segno ?? "circle")
                    .font(.system(size: 15)).foregroundStyle(SegnoStato.colore(v.stato_colore))
                    .frame(width: 18)
                Text(v.titolo ?? "").lineLimit(2).fixedSize(horizontal: false, vertical: true)
                    .foregroundStyle(chiusa ? Color.secondary : Color.primary)
                    .strikethrough(chiusa, color: .secondary)
                Spacer(minLength: Spazio.fratelli)
                if !chiusa, let n = v.priorita_nome, let pr = v.priorita {
                    SegnoPriorita(priorita: pr, nome: n)
                }
                Text(dettaglio).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)
                Image(systemName: "chevron.right").font(.caption.weight(.semibold)).foregroundStyle(.tertiary)
            }
            .padding(.horizontal, 14).padding(.vertical, 9)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .help(m.p("pulizia_apri", "Apri la task", "Open the task"))
    }
}







struct AttesaPuliziaMac: View {
    let m: StatoMac
    let p: PuliziaMac

    private struct Punto: Identifiable {
        let id: Int
        let giorni: Double
        let y: Double
        let priorita: Int
    }


    private static let colonnaNomi: CGFloat = 190
    private static let riga: CGFloat = 40
    private static let asse: CGFloat = 34

    private var corsie: [PuliziaMac.Gruppo] { p.gruppi }

    private var punti: [Punto] {
        var r: [Punto] = []
        let n = corsie.count
        for (i, g) in corsie.enumerated() {

            let base = Double(n - 1 - i)
            let perGiorno = Dictionary(grouping: g.voci.filter { $0.giorni != nil }) { Int(max(0, $0.giorni ?? 0)) }
            for (giorno, voci) in perGiorno.sorted(by: { $0.key < $1.key }) {
                for (k, v) in voci.enumerated() {
                    let scosta = (Double(k) - Double(voci.count - 1) / 2) * min(0.16, 0.6 / Double(max(1, voci.count)))
                    r.append(Punto(id: r.count, giorni: Double(giorno), y: base + scosta, priorita: v.priorita ?? 2))
                }
            }
        }
        return r
    }


    private var fine: Double {
        let massimo = p.giorni_max ?? corsie.flatMap(\.voci).compactMap(\.giorni).max() ?? 0
        return max(7, (massimo * 1.08).rounded(.up) + 1)
    }

    private func nome(_ g: PuliziaMac.Gruppo) -> String {
        "\(g.titolo ?? g.id) · \(g.n ?? g.voci.count)"
    }

    var body: some View {
        let n = max(1, corsie.count)
        HStack(alignment: .top, spacing: 10) {
            VStack(alignment: .leading, spacing: 0) {
                ForEach(corsie) { g in
                    Text(nome(g)).font(Testo.secondario).lineLimit(1).minimumScaleFactor(0.85)
                        .frame(width: Self.colonnaNomi, height: Self.riga, alignment: .leading)
                }
            }
            Chart {
                ForEach(0..<n, id: \.self) { i in
                    RuleMark(y: .value("corsia", Double(i)))
                        .foregroundStyle(Superficie.traccia)
                        .lineStyle(StrokeStyle(lineWidth: 1))
                }
                ForEach(punti) { x in


                    PointMark(x: .value("giorni", x.giorni), y: .value("corsia", x.y))
                        .symbol {
                            Circle().fill(TintaPriorita.fondo(x.priorita))
                                .overlay(Circle().strokeBorder(TintaPriorita.testo(x.priorita), lineWidth: 2))
                                .frame(width: 13, height: 13)
                        }
                }
            }
            .chartXScale(domain: 0...fine)
            .chartYScale(domain: -0.5...(Double(n) - 0.5))
            .chartYAxis(.hidden)
            .chartXAxis {
                AxisMarks(values: .automatic(desiredCount: 6)) { _ in
                    AxisGridLine(stroke: StrokeStyle(lineWidth: 0.5)).foregroundStyle(Superficie.traccia)
                    AxisValueLabel()
                }
            }
            .chartXAxisLabel(m.p("pulizia_figura_asse", "giorni di attesa", "days waiting"), alignment: .trailing)
            .chartPlotStyle { $0.frame(height: CGFloat(n) * Self.riga) }
            .environment(\.locale, AsseMac.locale)
        }
        .frame(height: CGFloat(n) * Self.riga + Self.asse)
    }
}


struct LegendaPuliziaMac: View {
    let m: StatoMac
    let p: PuliziaMac

    var body: some View {
        let presenti = Set(p.gruppi.flatMap(\.voci).compactMap(\.priorita)).sorted()
        let nomi = Dictionary(p.gruppi.flatMap(\.voci).compactMap { v in v.priorita.map { ($0, v.priorita_nome ?? "P\($0)") } },
                              uniquingKeysWith: { a, _ in a })
        HStack(spacing: 8) {
            ForEach(presenti, id: \.self) { x in
                SegnoPriorita(priorita: x, nome: nomi[x] ?? "P\(x)")
            }
            Text(m.p("pulizia_figura_nota", "Un punto per task, il colore dice la priorità.",
                     "One dot per task, the color shows the priority."))
                .font(Testo.secondario).foregroundStyle(.secondary)
        }
    }
}
