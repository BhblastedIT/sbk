import SwiftUI











struct DashboardProgetti: View {
    let elenco: ElencoProgetti

    var compatta = false
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }


    struct Conti {
        var totale = 0, righe = 0, dentro = 0, aspettano = 0, tocca = 0
        var analisi: [RigaProgetto] = []
        var finiti: [ChiusuraProposta] = []
        var fermi: [ChiusuraProposta] = []
        var mai: [ChiusuraProposta] = []

        var nonPartiti = 0
        var aperti = 0
    }

    var conti: Conti {
        var c = Conti()
        let righe = (elenco.aree ?? []).flatMap(\.progetti)
        c.righe = righe.count


        var pila = righe.flatMap { $0.figli ?? [] }
        var dentro = 0
        while let x = pila.popLast() {
            if !(x.stato_s ?? "").hasPrefix("chiuso"), x.stato != "chiuso" { dentro += 1 }
            pila += x.figli ?? []
        }
        c.dentro = dentro


        c.totale = c.righe + c.dentro
        c.aspettano = elenco.aspettano_te ?? righe.filter { $0.aspetta_te == true }.count
        c.tocca = dati.toccanoATe
        let chiusure = elenco.chiusure_proposte ?? []
        let conChiusura = Set(chiusure.map(\.id))
        c.analisi = righe.filter { $0.testata.fase?.indice == 1 && !conChiusura.contains($0.id) }
        c.finiti = chiusure.filter { !$0.ferma }
        c.mai = chiusure.filter(\.maiPartita)
        c.fermi = chiusure.filter { $0.ferma && !$0.maiPartita }
        c.nonPartiti = dati.righeTutte.filter { $0.stato == "non_partito" && !conChiusura.contains($0.id) }.count
        c.aperti = max(c.totale - c.analisi.count - c.finiti.count - c.fermi.count - c.mai.count - c.nonPartiti, 0)
        return c
    }




    var body: some View {
        let _ = MisuraProgetti.corpo("dashboard")
        let c = conti
        VStack(alignment: .leading, spacing: 12) {
            VStack(alignment: .leading, spacing: 12) {
                RigaToccaATe(elenco: elenco, conti: c)
                FiguraPuntiProgetti(elenco: elenco, conti: c)
            }
            .padding(14)
            .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
            .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))


            BarraDoveStanno(conti: c, elenco: elenco)
        }
    }
}






struct RigaToccaATe: View {
    let elenco: ElencoProgetti
    let conti: DashboardProgetti.Conti
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let aspettano = (elenco.aree ?? []).flatMap(\.progetti).filter { $0.aspetta_te == true }
        ViewThatFits(in: .horizontal) {
            fila(aspettano, nomi: 3, parti: true)
            fila(aspettano, nomi: 2, parti: false)
            fila(aspettano, nomi: 0, parti: false)
        }
        .accessibilityElement(children: .contain)
    }



    private var aiutoTocca: String {
        let base = dati.t("dash_tocca_aiuto", L.l("I progetti dove la cosa da fare adesso tocca a te. Un clic li filtra nell'elenco.",
                                                 "The projects where the thing to do now is yours. One click filters them in the list."))
        guard let tutti = elenco.tocchi_a_te, tutti > conti.tocca else { return base }
        return base + " " + dati.t("dash_tocca_aiuto_tutti", L.l("Contando anche i progetti dentro i programmi sono {n}.",
                                                                 "Counting the projects inside programmes too, there are {n}."),
                                   ["n": "\(tutti)"])
    }

    private func fila(_ aspettano: [RigaProgetto], nomi: Int, parti: Bool) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            Text("\(conti.aspettano)").font(.system(size: 28, weight: .bold).monospacedDigit())
                .foregroundStyle(conti.aspettano > 0 ? ColoreProgetto.parola("attesa") : Color.secondary)
                .fixedSize()
            Text(conti.aspettano == 1 ? dati.t("dash_ti_aspetta", L.l("ti aspetta", "is waiting for you"))
                 : dati.t("dash_ti_aspettano", L.l("ti aspettano", "are waiting for you")))
                .font(Testo.corpo).foregroundStyle(.secondary).fixedSize()

            ForEach(Array(aspettano.prefix(nomi).enumerated()), id: \.element.id) { _, riga in
                Button {
                    dati.scelto = riga.id
                } label: {
                    Text(riga.nome).font(Testo.nome).foregroundStyle(ColoreProgetto.parola("attesa")).lineLimit(1).fixedSize()
                }
                .buttonStyle(.plain)
                .help(riga.dettaglio ?? "")
            }
            if aspettano.count > nomi {

                Text(nomi == 0 ? "" : ProgettiDati.riempi(dati.tn("e_altri", aspettano.count - nomi, L.l("e altri {n}", "and {n} more"),
                                                                  L.l("e un altro", "and 1 more")), ["n": "\(aspettano.count - nomi)"]))
                    .font(Testo.secondario).foregroundStyle(.secondary).fixedSize()
                    .help(aspettano.dropFirst(nomi).map(\.nome).joined(separator: ", "))
            }
            Spacer(minLength: 16)
            if conti.tocca > 0 {
                Button {
                    dati.filtro = dati.filtro == .tocca ? .tutti : .tocca
                } label: {
                    Text("\(conti.tocca) " + (conti.tocca == 1 ? dati.t("dash_tocca_uno", L.l("tocca a te", "your turn"))
                                                               : dati.t("dash_tocca", L.l("tocca a te", "your turn"))) + " ›")
                        .font(Testo.corpo).fixedSize()
                }
                .buttonStyle(.link)
                .help(aiutoTocca)
            }


            if parti && conti.dentro > 0 {
                Text(dati.t("dash_numero_parti", L.l("{righe} nell'elenco e {dentro} dentro i programmi",
                                                     "{righe} in the list and {dentro} inside programmes"),
                            ["righe": "\(conti.righe)", "dentro": "\(conti.dentro)"]))
                    .font(Testo.secondario).foregroundStyle(.secondary).fixedSize()
            }
        }
    }
}

@MainActor
extension ProgettiDati {


    func chiHaLaMossa(_ r: RigaProgetto) -> String {
        if r.aspetta_te == true { return "attesa" }
        if toccaATe(r) { return "tocca" }
        switch r.stato {
        case "altri", "corso", "fermo", "pausa", "non_partito", "chiuso", "non_so": return r.stato
        default: return "nessuno"
        }
    }



    func tn(_ chiave: String, _ n: Int, _ piu: String, _ uno: String) -> String {
        if n == 1 { return testi[chiave + "_uno"] ?? elenco?.testi?[chiave + "_uno"] ?? t(chiave, uno) }
        return t(chiave, piu)
    }
}










struct FiguraPuntiProgetti: View {
    let elenco: ElencoProgetti
    let conti: DashboardProgetti.Conti
    private var dati: ProgettiDati { ProgettiDati.condiviso }
    private let etichetta: CGFloat = 64

    private let colonna: CGFloat = 84

    private let passo: CGFloat = 13

    @State private var asseLargo: CGFloat = 700


    struct Fascia: Identifiable {
        let livello: Int
        let punti: [RigaProgetto]
        let fuori: [RigaProgetto]
        var id: Int { livello }
        var tutte: Int { punti.count + fuori.count }
    }


    static func livello(_ r: RigaProgetto) -> Int {
        if let o = r.priorita_ordine, (0...4).contains(o) { return o }
        if let p = r.testata.priorita?.livello, (0...3).contains(p) { return p }
        return 4
    }

    private func fasce(_ righe: [RigaProgetto]) -> [Fascia] {
        let perLivello = Dictionary(grouping: righe, by: Self.livello)
        return (0...4).compactMap { l in
            let rr = perLivello[l] ?? []
            let f = Fascia(livello: l,
                           punti: rr.filter { $0.percentuale != nil || $0.testata.fase?.indice == 1 },
                           fuori: rr.filter { $0.percentuale == nil && $0.da_misurare == true && $0.testata.fase?.indice != 1 })
            return f.tutte > 0 ? f : nil
        }
    }


    func chi(_ r: RigaProgetto) -> String { dati.chiHaLaMossa(r) }

    func colore(_ k: String) -> Color { ColoreProgetto.pallino(k) }

    var body: some View {
        let _ = MisuraProgetti.corpo("figura")
        let righe = (elenco.aree ?? []).flatMap(\.progetti)
        let ff = fasce(righe)
        let tutti = ff.flatMap(\.punti)
        let nonMisurati = ff.flatMap(\.fuori).count


        let perChi = Dictionary(grouping: righe, by: chi).mapValues(\.count)
            .merging(["attesa": conti.aspettano, "tocca": conti.tocca]) { _, nuovo in nuovo }
        let chiusure = Set((elenco.chiusure_proposte ?? []).map(\.id))
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .firstTextBaseline) {
                Text(dati.t("dash_figura", L.l("Quanto manca all'obiettivo, un punto per progetto", "How far to the goal, one dot per project")))
                    .font(Testo.titoloGruppo)
                Spacer()
            }
            FilaACapo(spazio: 12, interlinea: 4) {
                ForEach(["attesa", "tocca", "altri", "corso", "fermo", "nessuno"], id: \.self) { k in
                    if let n = perChi[k], n > 0 {
                        legenda(colore(k), n, parola(k, n))
                    }
                }
                if tutti.contains(where: { $0.testata.fase?.indice == 1 }) {
                    HStack(spacing: 5) {
                        Circle().strokeBorder(Color.secondary, lineWidth: 1.5).frame(width: 10, height: 10)
                        Text(dati.t("leg_analisi", L.l("in analisi", "in analysis")))
                    }
                }
                if nonMisurati > 0 {
                    HStack(spacing: 5) {
                        PuntoDaMisurare()
                        Text("\(nonMisurati)").fontWeight(.semibold).foregroundStyle(.primary)
                        Text(dati.t("leg_da_misurare", L.l("da misurare", "not measured yet")))
                    }
                }

                if tutti.contains(where: { chiusure.contains($0.id) }) {
                    HStack(spacing: 5) {
                        Circle().fill(Color.secondary.opacity(0.4)).frame(width: 8, height: 8)
                            .overlay(Circle().strokeBorder(ColoreProgetto.ics, lineWidth: 1.5).frame(width: 14, height: 14))
                            .frame(width: 14, height: 14)
                        Text(dati.t("leg_chiusura", L.l("chiusura proposta", "closure proposed")))
                    }
                }
                if tutti.contains(where: { $0.chip != nil }) {
                    HStack(spacing: 5) {
                        Circle().strokeBorder(Color.secondary, lineWidth: 2.5).frame(width: 14, height: 14)
                        Text(dati.t("leg_programma", L.l("programma, coi suoi progetti dentro", "programme, with its projects inside")))
                    }
                }
            }
            .font(Testo.secondario).foregroundStyle(.secondary)
            asse
            ForEach(ff) { f in fascia(f, chiusure: chiusure) }
        }
    }


    private func parola(_ k: String, _ n: Int) -> String {
        switch k {
        case "attesa": dati.tn("leg_ti_aspetta", n, L.l("ti aspettano", "waiting for you"), L.l("ti aspetta", "waiting for you"))
        case "tocca": dati.tn("leg_tocca", n, L.l("tocca a te", "your turn"), L.l("tocca a te", "your turn"))
        case "altri": dati.tn("leg_altri", n, L.l("aspettano altri", "waiting for others"), L.l("aspetta altri", "waiting for others"))
        case "corso": dati.tn("leg_lavoro", n, L.l("al lavoro adesso", "being worked on now"), L.l("al lavoro adesso", "being worked on now"))
        case "fermo": dati.tn("leg_fermo", n, L.l("fermi", "stalled"), L.l("fermo", "stalled"))
        default: dati.tn("leg_nessuno", n, L.l("nessuna sessione al lavoro", "no session on it"), L.l("nessuna sessione al lavoro", "no session on it"))
        }
    }

    private func legenda(_ c: Color, _ n: Int, _ testo: String) -> some View {
        HStack(spacing: 5) {
            Circle().fill(c).frame(width: 9, height: 9)
            Text("\(n)").fontWeight(.semibold).foregroundStyle(.primary)
            Text(testo)
        }
    }


    private var asse: some View {
        HStack(spacing: 0) {
            Color.clear.frame(width: etichetta, height: 14)
            Text(dati.t("da_misurare", L.l("da misurare", "not measured yet")))
                .font(.system(size: 11)).foregroundStyle(.secondary).lineLimit(1).minimumScaleFactor(0.8)
                .frame(width: colonna, alignment: .leading)
            GeometryReader { g in
                ForEach([0, 25, 50, 75, 100], id: \.self) { p in
                    Text("\(p)%").font(.system(size: 11)).foregroundStyle(.secondary)
                        .position(x: min(max(g.size.width * CGFloat(p) / 100, 12), g.size.width - 16), y: 7)
                }
            }
            .frame(height: 14)
            .onGeometryChange(for: CGFloat.self, of: { $0.size.width }) { asseLargo = max($0, 100) }
        }
    }



    static func piani(_ xs: [CGFloat], passo: CGFloat) -> [Int] {
        var out = [Int](repeating: 0, count: xs.count)
        var presi: [Int: [CGFloat]] = [:]
        for i in xs.indices.sorted(by: { xs[$0] < xs[$1] }) {
            var scelto = 0
            for t in 0..<400 {
                let l = t == 0 ? 0 : (t % 2 == 1 ? -((t + 1) / 2) : t / 2)
                if !(presi[l] ?? []).contains(where: { abs($0 - xs[i]) < passo }) {
                    scelto = l
                    break
                }
            }
            out[i] = scelto
            presi[scelto, default: []].append(xs[i])
        }
        return out
    }


    private func scritta(_ progetto: RigaProgetto, _ livello: Int) -> String? {


        if livello == 0, progetto.testata.priorita?.livello != 0, progetto.p0_dentro != nil {
            let sua = progetto.testata.priorita.map { $0.nome + " · " } ?? ""
            return progetto.nome + " · " + sua + "P0 " + dati.t("p0_dentro_chip", L.l("dentro", "inside"))
        }
        if livello <= 1 { return progetto.nome }
        if progetto.chip != nil {
            return dati.t("n_dentro", L.l("{n} dentro", "{n} inside"),
                          ["n": "\(progetto.figli?.count ?? progetto.segmenti?.filter { $0.tipo == "figlio" }.count ?? 0)"])
        }
        return nil
    }



    struct PostoScritta: Equatable {
        var lato = 0
        var piano = 0
    }


    nonisolated static func largaScritta(_ s: String) -> CGFloat { CGFloat(s.count) * 6.6 + 4 }







    nonisolated static func postiScritte(_ scritte: [String?], _ xs: [CGFloat], _ pp: [Int], tutte: Bool,
                                         larghezza: CGFloat, colonna: CGFloat) -> [PostoScritta] {
        var occupato: [Int: [ClosedRange<CGFloat>]] = [:]
        for (i, x) in xs.enumerated() { occupato[pp[i], default: []].append((x - 8)...(x + 8)) }
        func libero(_ r: ClosedRange<CGFloat>, _ l: Int) -> Bool {
            !(occupato[l] ?? []).contains(where: { $0.overlaps(r) })
        }
        var out = [PostoScritta](repeating: PostoScritta(), count: xs.count)
        let scarti = tutte ? [0] + (1..<120).map { t in t % 2 == 1 ? (t + 1) / 2 : -(t / 2) } : [0]
        for i in xs.indices.sorted(by: { xs[$0] < xs[$1] }) {
            guard i < scritte.count, let s = scritte[i] else { continue }
            let w = largaScritta(s)
            let destra = (xs[i] + 12)...(xs[i] + 12 + w)
            let sinistra = (xs[i] - 12 - w)...(xs[i] - 12)
            let dentroD = destra.upperBound <= larghezza + 40
            let dentroS = sinistra.lowerBound >= -colonna
            var scelto: (PostoScritta, ClosedRange<CGFloat>)?
            for d in scarti {
                let l = pp[i] + d
                if dentroD, libero(destra, l) { scelto = (PostoScritta(lato: 1, piano: l), destra); break }
                if dentroS, libero(sinistra, l) { scelto = (PostoScritta(lato: -1, piano: l), sinistra); break }
            }

            if scelto == nil, tutte, let d = scarti.first(where: { libero(destra, pp[i] + $0) }) {
                scelto = (PostoScritta(lato: 1, piano: pp[i] + d), destra)
            }
            guard let (posto, r) = scelto else { continue }
            out[i] = posto
            occupato[posto.piano, default: []].append(r)
        }
        return out
    }

    private func fascia(_ f: Fascia, chiusure: Set<String>) -> some View {
        let w = asseLargo
        let xs = f.punti.map { w * CGFloat(min(max($0.percentuale ?? 0, 0), 100)) / 100 }
        let pp = Self.piani(xs, passo: passo)
        let scritte = f.punti.map { scritta($0, f.livello) }
        let posti = Self.postiScritte(scritte, xs, pp, tutte: f.livello == 0, larghezza: w, colonna: colonna)

        let piani = pp + posti.filter { $0.lato != 0 }.map(\.piano)
        let cima = min(piani.min() ?? 0, 0)
        let fondo = max(piani.max() ?? 0, 0)
        let contenuto = CGFloat(fondo - cima + 1) * passo
        let alto = max(26, contenuto + 10)
        let y: (Int) -> CGFloat = { l in (alto - contenuto) / 2 + passo / 2 + CGFloat(l - cima) * passo }

        let spostate = f.punti.indices.filter { posti[$0].lato != 0 && posti[$0].piano != pp[$0] }
        return HStack(spacing: 0) {

            HStack(spacing: 6) {
                PillolaPrioritaProgetto(priorita: f.livello < 4
                    ? PrioritaProgetto(livello: f.livello, nome: "P\(f.livello)", tua: true) : nil)
                Text("\(f.tutte)").font(Testo.secondario).foregroundStyle(.secondary).monospacedDigit()
            }
            .frame(width: etichetta, alignment: .leading)
            .help((f.livello < 4
                  ? "P\(f.livello), " + dati.t("priorita_parola_\(f.livello)", ["emergenza", "alta", "media", "bassa"][f.livello]) + " · \(f.tutte)"
                  : dati.t("priorita_menu_togli", L.l("Nessuna priorità", "No priority")) + " · \(f.tutte)")
                  + (f.livello == 0 && (f.punti + f.fuori).contains { $0.testata.priorita?.livello != 0 }
                     ? " · " + dati.t("figura_p0_dentro_aiuto", L.l("compresi i progetti con una P0 dentro", "including the projects with a P0 inside"))
                     : ""))

            HStack(spacing: 3) {
                ForEach(f.fuori.prefix(4), id: \.id) { progetto in
                    PuntoDaMisurare(scelto: dati.scelto == progetto.id)
                        .contentShape(Circle())
                        .help("\(progetto.nome) · \(progetto.cifra)")
                        .onTapGesture { dati.scelto = progetto.id }
                }
                if f.fuori.count > 4 {
                    Text("+\(f.fuori.count - 4)").font(.system(size: 11)).foregroundStyle(.secondary).fixedSize()
                        .help(f.fuori.dropFirst(4).map(\.nome).joined(separator: ", "))
                }
            }
            .frame(width: colonna, alignment: .leading)
            ZStack(alignment: .topLeading) {
                ForEach([0, 25, 50, 75, 100], id: \.self) { p in
                    Rectangle().fill(Superficie.traccia).frame(width: 1, height: alto)
                        .position(x: w * CGFloat(p) / 100, y: alto / 2)
                }
                Rectangle().fill(Superficie.traccia).frame(width: w, height: 1).position(x: w / 2, y: y(0))
                if !spostate.isEmpty {
                    Path { p in
                        for i in spostate {
                            let lato = CGFloat(posti[i].lato)
                            let giu = posti[i].piano > pp[i]
                            p.move(to: CGPoint(x: xs[i] + lato * 3, y: y(pp[i]) + (giu ? 5 : -5)))
                            p.addLine(to: CGPoint(x: xs[i] + lato * 10, y: y(posti[i].piano)))
                        }
                    }
                    .stroke(Color.secondary.opacity(0.55), lineWidth: 1)
                    .allowsHitTesting(false)
                }
                ForEach(Array(f.punti.enumerated()), id: \.element.id) { i, r in
                    let qui = posti[i].lato != 0 && posti[i].piano == pp[i]
                    punto(r, chiusura: chiusure.contains(r.id), scritta: qui ? scritte[i] : nil, aSinistra: posti[i].lato == -1)
                        .position(x: xs[i], y: y(pp[i]))
                }
                ForEach(spostate, id: \.self) { i in
                    if let s = scritte[i] {
                        let sx = posti[i].lato == -1
                        Color.clear.frame(width: 1, height: 1)
                            .overlay(alignment: sx ? .trailing : .leading) {
                                Text(s)
                                    .font(Testo.secondario.weight(.medium))
                                    .foregroundStyle(s.hasPrefix(f.punti[i].nome) ? Color.primary : Color.secondary)
                                    .lineLimit(1).fixedSize()
                                    .background(Superficie.scheda)
                            }
                            .position(x: xs[i] + (sx ? -11 : 11), y: y(posti[i].piano))
                            .allowsHitTesting(false)
                    }
                }
            }
            .frame(width: w, height: alto, alignment: .topLeading)
            Spacer(minLength: 0)
        }
    }

    @ViewBuilder private func punto(_ progetto: RigaProgetto, chiusura: Bool, scritta: String?, aSinistra: Bool = false) -> some View {
        let scelta = dati.scelto == progetto.id
        let c = colore(chi(progetto))
        let analisi = progetto.testata.fase?.indice == 1
        ZStack {
            if progetto.chip != nil {
                Circle().strokeBorder(c, lineWidth: 3).frame(width: 13, height: 13)
            } else if analisi {
                Circle().strokeBorder(c == ColoreProgetto.pallino("nessuno") ? Color.secondary : c, lineWidth: 1.5).frame(width: 10, height: 10)
            } else {
                Circle().fill(c).frame(width: 10, height: 10)
            }
            if chiusura {
                Circle().strokeBorder(ColoreProgetto.ics, lineWidth: 1.5).frame(width: 15, height: 15)
            }
            if scelta {
                Circle().strokeBorder(Color.primary.opacity(0.8), lineWidth: 1.5).frame(width: 18, height: 18)
            }
        }
        .frame(width: 18, height: 18)
        .overlay(alignment: aSinistra ? .trailing : .leading) {
            if let s = scritta {
                Text(s)
                    .font(Testo.secondario.weight(progetto.chip == nil || s.hasPrefix(progetto.nome) ? .medium : .regular))
                    .foregroundStyle(s.hasPrefix(progetto.nome) ? Color.primary : Color.secondary)
                    .lineLimit(1).fixedSize()

                    .background(Superficie.scheda)
                    .offset(x: aSinistra ? -20 : 20)
                    .allowsHitTesting(false)
            }
        }
        .contentShape(Circle())
        .help("\(progetto.nome) · \(progetto.cifra) · \(progetto.stato_parola)")
        .onTapGesture { dati.scelto = progetto.id }
    }
}

struct PuntoDaMisurare: View {
    var scelto = false

    var body: some View {
        ZStack {
            Circle().fill(Color.secondary.opacity(0.12)).frame(width: 9, height: 9)
            Circle().strokeBorder(Color.secondary.opacity(0.45), style: StrokeStyle(lineWidth: 1, dash: [2, 1.5]))
                .frame(width: 9, height: 9)
            if scelto {
                Circle().strokeBorder(Color.primary.opacity(0.8), lineWidth: 1.5).frame(width: 15, height: 15)
            }
        }
        .frame(width: 15, height: 15)
    }
}






struct BarraDoveStanno: View {
    let conti: DashboardProgetti.Conti
    var elenco: ElencoProgetti?
    private var dati: ProgettiDati { ProgettiDati.condiviso }


    private struct Pezzo {
        let n: Int
        let colore: Color
        let parola: String
        var gesto: (() -> Void)?
        var freccia = false
        var aiuto = ""
    }

    private static func aiuto(_ testo: String, _ nomi: [String]) -> String {
        [testo, nomi.joined(separator: ", ")].filter { !$0.isEmpty }.joined(separator: "\n")
    }

    private var tutti: [Pezzo] {
        let c = conti
        let d = dati
        return [
            Pezzo(n: c.aperti, colore: ColoreProgetto.corso, parola: d.t("dove_aperti", L.l("aperti, in lavorazione", "open, in progress"))),

            Pezzo(n: c.analisi.count, colore: Color(red: 0.55, green: 0.68, blue: 0.95),
                  parola: d.t("dove_analisi", L.l("in analisi", "in analysis")),
                  gesto: { if let p = c.analisi.first { d.scelto = p.id } },
                  aiuto: Self.aiuto(d.t("corsia_analisi_aiuto", L.l("Si sa che cosa si vuole, non ancora come ci si arriva.",
                                                                    "It is known what is wanted, not yet how to get there.")),
                                    c.analisi.map(\.nome))),
            Pezzo(n: c.finiti.count, colore: ColoreProgetto.dichiarata,
                  parola: d.t("dove_finiti_link", L.l("sembrano finiti, da confermare", "look finished, to confirm")),
                  gesto: { d.vista = .decidere }, freccia: true,
                  aiuto: Self.aiuto(d.t("corsia_finiti_aiuto", L.l("Le fonti dicono finiti, superati o uniti. Restano aperti finché non li chiudi.",
                                                                   "The sources say finished, superseded or merged. They stay open until you close them.")),
                                    c.finiti.map(\.nome))),
            Pezzo(n: c.fermi.count, colore: ColoreProgetto.pallino("fermo"),
                  parola: d.t("dove_fermi_link", L.l("fermi, da decidere", "stalled, to decide")),
                  gesto: { d.vista = .decidere }, freccia: true,
                  aiuto: Self.aiuto(d.t("corsia_fermi_aiuto", L.l("Avevano dei fatti, poi più niente. Chiudi, lasci fermo o riprendi.",
                                                                  "They had facts, then nothing more. Close, leave stalled or pick up.")),
                                    c.fermi.map(\.nome))),


            Pezzo(n: c.mai.count + c.nonPartiti, colore: ColoreProgetto.pallino("non_partito"),
                  parola: d.t("dove_non_partiti", L.l("dentro i programmi, non ancora partiti", "inside programmes, not started yet")),
                  gesto: c.mai.isEmpty ? nil : { d.vista = .decidere }, freccia: !c.mai.isEmpty,
                  aiuto: c.mai.isEmpty ? "" : Self.aiuto(d.t("corsia_mai_corta", L.l("di cui {n} da decidere, dentro un programma",
                                                                                    "of which {n} to decide, inside a programme"),
                                                             ["n": "\(c.mai.count)"]),
                                                        c.mai.map(\.nome))),
        ]
    }

    private func voce(_ p: Pezzo) -> some View {
        HStack(spacing: 5) {
            RoundedRectangle(cornerRadius: 2).fill(p.colore).frame(width: 10, height: 10)
                .overlay(RoundedRectangle(cornerRadius: 2).strokeBorder(Superficie.bordo))
            Text("\(p.n)").fontWeight(.semibold).monospacedDigit()
                .foregroundStyle(p.gesto == nil ? Color.primary : Color.accentColor)
            Text(p.parola + (p.freccia ? " ›" : "")).foregroundStyle(p.gesto == nil ? Color.secondary : Color.accentColor)
        }
    }

    var body: some View {
        let pezzi = tutti.filter { $0.n > 0 }
        let tot = max(pezzi.reduce(0) { $0 + $1.n }, 1)
        VStack(alignment: .leading, spacing: 6) {
            Text(dati.t("dove_stanno", L.l("Dove stanno tutti i progetti", "Where all the projects are"))).font(Testo.titoloGruppo)
            GeometryReader { g in
                HStack(spacing: 2) {
                    ForEach(Array(pezzi.enumerated()), id: \.offset) { _, p in
                        RoundedRectangle(cornerRadius: 2).fill(p.colore)
                            .overlay(RoundedRectangle(cornerRadius: 2).strokeBorder(Superficie.bordo, lineWidth: p.colore == ColoreProgetto.pallino("non_partito") ? 1 : 0))
                            .frame(width: max((g.size.width - CGFloat(pezzi.count - 1) * 2) * CGFloat(p.n) / CGFloat(tot), 3))
                            .help("\(p.n) \(p.parola)")
                    }
                }
            }
            .frame(height: 12)
            FilaACapo(spazio: 14, interlinea: 4) {
                ForEach(Array(pezzi.enumerated()), id: \.offset) { _, p in
                    if let gesto = p.gesto {
                        Button(action: gesto) { voce(p) }
                            .buttonStyle(.plain)
                            .help(p.aiuto)
                    } else {
                        voce(p).help(p.aiuto)
                    }
                }


                if let s = elenco?.task_senza_progetto, s.conta > 0 {
                    Button {

                        dati.collegareVai = "task-sfuse"
                        dati.vista = .collegare
                    } label: {
                        Text(ProgettiDati.riempi(dati.tn("task_sfuse_conta", s.conta, L.l("{n} task senza progetto ›", "{n} tasks without a project ›"),
                                                         L.l("1 task senza progetto ›", "1 task without a project ›")), ["n": "\(s.conta)"]))
                    }
                    .buttonStyle(.link)
                }
            }
            .font(Testo.secondario)
        }
    }
}



struct FiltriElencoProgetti: View {
    let elenco: ElencoProgetti
    @State private var legendaAperta = false
    private var dati: ProgettiDati { ProgettiDati.condiviso }





    static let aVista: [FiltroElencoProgetti] = [.tutti, .aspettano, .tocca, .lavoro, .una_risposta, .fermi_su_te]
    static let nellAltro: [FiltroElencoProgetti] = [.mossi_24, .aspettano_altri, .senza_obiettivo_o_tappe, .scadenza_vicina,
                                                     .confermare, .programmi, .nomi, .proposte]



    var body: some View {
        ViewThatFits(in: .horizontal) {
            fila(pastiglie: true)
            fila(pastiglie: false)
        }
    }

    private func fila(pastiglie: Bool) -> some View {
        HStack(spacing: 6) {
            if pastiglie {
                ForEach(Self.aVista) { f in
                    if f == .tutti || dati.conta(f) > 0 { pillola(f) }
                }
            } else {
                menuMostra
            }
            menuAree
            menuOrdine
            menuAltro
            Button {
                legendaAperta = true
            } label: {
                Image(systemName: "questionmark.circle")
            }
            .buttonStyle(.plain).foregroundStyle(.secondary)
            .help(dati.t("legenda_aiuto", L.l("Che cosa vogliono dire le barre e i pallini delle righe", "What the bars and dots of the rows mean")))
            .popover(isPresented: $legendaAperta, arrowEdge: .bottom) { legenda.padding(14).frame(width: 360) }
        }
        .fixedSize(horizontal: true, vertical: false)
    }


    private var menuMostra: some View {
        Menu {
            ForEach(Self.aVista) { f in
                if f == .tutti || dati.conta(f) > 0 {
                    Button { scegli(f) } label: { voce(nome(f) + (f == .tutti ? "" : " \(dati.conta(f))"), dati.filtro == f) }
                }
            }
        } label: {
            Text(dati.t("mostra_menu", L.l("Mostra · {filtro}", "Show · {filtro}"),
                        ["filtro": Self.aVista.contains(dati.filtro) ? nome(dati.filtro) : nome(.tutti)]))
                .font(Testo.secondario)
        }
        .menuStyle(.button).controlSize(.small).fixedSize()
    }

    private var menuAree: some View {
        Menu {
            Button(dati.t("area_tutte", L.l("Tutte le aree", "All areas"))) { dati.areaFiltro = nil }
            Divider()
            ForEach(elenco.aree ?? []) { a in Button(a.nome) { dati.areaFiltro = a.nome } }
        } label: {
            Text(dati.areaFiltro ?? dati.t("area_tutte_corto", L.l("Tutte le aree", "All areas")))
                .font(Testo.secondario)
        }
        .menuStyle(.button).controlSize(.small).fixedSize()
    }



    @ViewBuilder private var menuOrdine: some View {
        if let ordini = elenco.ordini, !ordini.isEmpty {
            let o = dati.ordineAVista
            Menu {
                ForEach(ordini) { x in
                    Button {
                        MisuraProgetti.clic("ordine")
                        dati.ordine = x.id
                    } label: { voce(x.nome, x.id == o) }
                    .help(x.aiuto ?? "")
                }
                Divider()
                Button {
                    MisuraProgetti.clic("ordine")
                    dati.perArea.toggle()
                } label: { voce(dati.t("raggruppa_aree", L.l("Raggruppa per area", "Group by area")), dati.perArea) }
                .help(dati.t("raggruppa_aree_aiuto", ""))
            } label: {
                Text(dati.t("ordine_menu", L.l("Ordine · {ordine}", "Order · {ordine}"),
                            ["ordine": ordini.first { $0.id == o }?.nome ?? ""]))
                    .font(Testo.secondario)
            }
            .menuStyle(.button).controlSize(.small).fixedSize()
            .overlay(RoundedRectangle(cornerRadius: 5).strokeBorder(ColoreProgetto.corso.opacity(0.7), lineWidth: 1))
            .help(dati.t("ordine_menu_aiuto", ""))
        }
    }



    private var menuAltro: some View {
        let scelto = Self.nellAltro.contains(dati.filtro) ? dati.filtro : nil
        return Menu {
            ForEach(Self.nellAltro) { f in
                let n = dati.conta(f)
                if n > 0 {
                    Button { scegli(f) } label: { voce("\(nome(f)) \(n)", dati.filtro == f) }
                        .help(aiuto(f))
                }
            }
            if let c = elenco.chiusi, !c.progetti.isEmpty {
                Divider()
                Button {
                    MisuraProgetti.clic("filtro")
                    dati.mostraChiusi.toggle()
                } label: {
                    voce(dati.t("mostra_chiusi", L.l("Mostra i chiusi · {n}", "Show the closed · {n}"), ["n": "\(c.progetti.count)"]),
                         dati.mostraChiusi)
                }
            }
        } label: {
            Text(scelto.map { dati.t("altro_menu", L.l("Altro", "More")) + " · " + nome($0) }
                 ?? dati.t("altro_menu", L.l("Altro", "More")))
                .font(Testo.secondario)
        }
        .menuStyle(.button).controlSize(.small).fixedSize()
    }


    @ViewBuilder private func voce(_ testo: String, _ si: Bool) -> some View {
        if si { Label(testo, systemImage: "checkmark") } else { Text(testo) }
    }

    private func scegli(_ f: FiltroElencoProgetti) {
        MisuraProgetti.clic("filtro")
        dati.filtro = dati.filtro == f && f != .tutti ? .tutti : f
    }

    private func nome(_ f: FiltroElencoProgetti) -> String {
        switch f {
        case .tutti: dati.t("filtro_tutti", L.l("Tutti", "All"))
        case .aspettano: dati.t("filtro_aspettano", L.l("Aspettano te", "Waiting for you"))
        case .tocca: dati.t("filtro_tocca", L.l("Tocca a te", "Your turn"))
        case .lavoro: dati.t("filtro_lavoro", L.l("Al lavoro", "Being worked on"))

        case .confermare: dati.t("filtro_chiusura_elenco", L.l("Chiusura proposta, nell'elenco", "Closure proposed, in the list"))
        case .programmi: dati.t("filtro_programmi", L.l("Programmi", "Programmes"))
        case .nomi: dati.t("filtro_nomi", L.l("Nomi tuoi", "Your names"))
        case .proposte: dati.t("filtro_priorita_da_confermare", L.l("Priorità da confermare", "Priority to confirm"))

        case .una_risposta: dati.t("filtro_una_risposta", L.l("Ripartono con una risposta", "Restart with one answer"))
        case .fermi_su_te: dati.t("filtro_fermi_te", L.l("Fermi su di te", "Stalled on you"))
        case .mossi_24: dati.t("filtro_mossi", L.l("Mossi nelle 24 ore", "Moved in 24 hours"))
        case .aspettano_altri: dati.t("filtro_fermi_altri", L.l("Fermi su altri", "Stalled on others"))
        case .senza_obiettivo_o_tappe: dati.t("filtro_senza_obiettivo", L.l("Senza obiettivo o tappe", "No goal or stages"))
        case .scadenza_vicina: dati.t("filtro_scadenza", L.l("Scadenza entro 7 giorni", "Due within 7 days"))
        }
    }


    private func aiuto(_ f: FiltroElencoProgetti) -> String {
        guard f.situazione else { return "" }
        let frase = dati.t("filtro_\(f.rawValue)_aiuto", "")
        guard let n = elenco.conti_situazioni?[f.rawValue], n != dati.conta(f) else { return frase }
        let tutti = dati.t("filtro_situazione_tutti", L.l("{n} in tutto, anche dentro i programmi", "{n} in all, also inside programmes"),
                           ["n": "\(n)"])
        return [frase, tutti].filter { !$0.isEmpty }.joined(separator: ". ")
    }

    private func pillola(_ f: FiltroElencoProgetti) -> some View {
        let si = dati.filtro == f
        return Button {
            scegli(f)
        } label: {

            Text(f == .tutti ? nome(f) : "\(nome(f)) \(dati.conta(f))")
                .font(Testo.secondario)
                .foregroundStyle(si ? Color(nsColor: .textBackgroundColor) : .primary)
                .padding(.horizontal, 9).padding(.vertical, 3)
                .background(Capsule().fill(si ? Color.primary : Color.clear))
                .overlay(Capsule().strokeBorder(Color.secondary.opacity(si ? 0 : 0.35)))
        }
        .buttonStyle(.plain)
        .help(aiuto(f))
    }

    private var legenda: some View {
        VStack(alignment: .leading, spacing: 8) {
            pezzo(ColoreProgetto.fatto, dati.t("leg_tappa_prova", L.l("tappa fatta con la prova", "stage done with proof")))
            pezzo(ColoreProgetto.dichiarata, dati.t("leg_tappa_dichiarata", L.l("tappa fatta, senza prova", "stage done, no proof")))
            pezzo(Superficie.traccia, dati.t("leg_tappa_da_fare", L.l("da fare", "to do")))
            HStack(spacing: 6) {
                RoundedRectangle(cornerRadius: 2).strokeBorder(Color.secondary.opacity(0.6), style: StrokeStyle(lineWidth: 1, dash: [2, 1.5]))
                    .frame(width: 16, height: 8)
                Text(dati.t("leg_tappa_esterna", L.l("dipende da altri", "depends on others")))
            }
            HStack(spacing: 6) {
                HStack(spacing: 2) {
                    ForEach(0..<6, id: \.self) { i in
                        Circle().fill(i == 3 ? ColoreProgetto.corso : (i < 3 ? Color.secondary.opacity(0.55) : Superficie.riquadroPremuto))
                            .frame(width: 6, height: 6)
                    }
                }
                Text(dati.t("leg_fase", L.l("le fasi, immaginato, analisi, to-do, in corso, verifica, chiuso", "the phases, imagined, analysis, to do, in progress, review, closed")))
                    .fixedSize(horizontal: false, vertical: true)
            }
            Text(dati.t("leg_nome", L.l("nome scritto pieno = nome dato da te", "name in bold = a name you gave")))
        }
        .font(Testo.secondario).foregroundStyle(.secondary)
    }

    private func pezzo(_ c: Color, _ testo: String) -> some View {
        HStack(spacing: 6) {
            RoundedRectangle(cornerRadius: 2).fill(c).frame(width: 16, height: 8)
            Text(testo)
        }
    }
}
