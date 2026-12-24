import SwiftUI








struct FiguraAssorbe: View {
    let nome: String
    let percentuale: Int?
    let arrivo: ProgettoRif
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        HStack(spacing: 0) {
            VStack(alignment: .leading, spacing: 2) {
                Text(dati.t("si_chiude", L.l("✖ si chiude", "✖ closes"))).font(Testo.secondario).foregroundStyle(ColoreProgetto.ics)
                Text(nome).font(Testo.secondario.weight(.semibold)).lineLimit(2)
                if let p = percentuale { Text("\(p)%").font(Testo.secondario).foregroundStyle(.secondary) }
            }
            .padding(6)
            .frame(width: 150, alignment: .leading)
            .overlay(RoundedRectangle(cornerRadius: 5).strokeBorder(ColoreProgetto.ics.opacity(0.7),
                                                                    style: StrokeStyle(lineWidth: 1, dash: [3, 2])))
            Canvas { ctx, size in
                var l = Path()
                l.move(to: CGPoint(x: 2, y: size.height / 2))
                l.addLine(to: CGPoint(x: size.width - 8, y: size.height / 2))
                ctx.stroke(l, with: .color(.secondary), lineWidth: 1.2)
                var p = Path()
                p.move(to: CGPoint(x: size.width - 2, y: size.height / 2))
                p.addLine(to: CGPoint(x: size.width - 9, y: size.height / 2 - 4))
                p.addLine(to: CGPoint(x: size.width - 9, y: size.height / 2 + 4))
                p.closeSubpath()
                ctx.fill(p, with: .color(.secondary))
            }
            .frame(width: 44, height: 30)
            Button {
                dati.apriIntera(arrivo.id, store)
            } label: {
                VStack(alignment: .leading, spacing: 2) {
                    Text(dati.t("va_in", L.l("il lavoro va in", "the work goes to"))).font(Testo.secondario).foregroundStyle(.secondary)
                    Text(arrivo.nome).font(Testo.secondario.weight(.semibold)).lineLimit(2).foregroundStyle(.primary)
                }
                .padding(6)
                .frame(maxWidth: 230, alignment: .leading)
                .background(RoundedRectangle(cornerRadius: 5).fill(ColoreProgetto.corso.opacity(0.08)))
                .overlay(RoundedRectangle(cornerRadius: 5).strokeBorder(ColoreProgetto.corso.opacity(0.5)))
            }
            .buttonStyle(.plain)
        }
        .accessibilityElement(children: .combine)
    }
}












struct FiguraProgramma: View {
    let grafo: GrafoProgramma


    var ordine: [String: Int] = [:]
    @Environment(Store.self) private var store
    @State private var larghezza: CGFloat = 1000
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    private let wN: CGFloat = 212, hN: CGFloat = 48, gx: CGFloat = 44, gy: CGFloat = 16, fascia: CGFloat = 36


    private func posizioni(_ w: CGFloat) -> (pos: [String: CGPoint], livello: [String: Int], banda: [String: Int], altezza: CGFloat) {
        let perFascia = max(1, Int((w + gx) / (wN + gx)))
        var pos: [String: CGPoint] = [:]
        var livello: [String: Int] = [:]
        var banda: [String: Int] = [:]
        var y0: CGFloat = 0
        var i = 0
        let livelli = grafo.colonne.map { col in
            ordine.isEmpty ? col : col.enumerated().sorted { (ordine[$0.element.id] ?? 10_000 + $0.offset) < (ordine[$1.element.id] ?? 10_000 + $1.offset) }.map(\.element)
        }
        while i < livelli.count {
            let gruppo = Array(livelli[i..<min(i + perFascia, livelli.count)])
            let alta = CGFloat(gruppo.map(\.count).max() ?? 1) * (hN + gy) - gy
            for (c, col) in gruppo.enumerated() {
                let hCol = CGFloat(col.count) * (hN + gy) - gy
                for (r, n) in col.enumerated() {
                    pos[n.id] = CGPoint(x: CGFloat(c) * (wN + gx), y: y0 + (alta - hCol) / 2 + CGFloat(r) * (hN + gy))
                    livello[n.id] = i + c
                    banda[n.id] = i / perFascia
                }
            }
            y0 += alta + fascia
            i += perFascia
        }
        return (pos, livello, banda, max(y0 - fascia, hN))
    }

    var body: some View {
        let (pos, livello, banda, altezza) = posizioni(larghezza)
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text(grafo.titolo).font(Testo.titoloGruppo)
                if let n = grafo.nota { Text(n).font(Testo.secondario).foregroundStyle(.secondary) }
            }
            legenda
            ZStack(alignment: .topLeading) {
                Canvas { ctx, _ in disegnaLinee(ctx, pos, livello, banda) }
                    .frame(height: altezza)
                ForEach(grafo.colonne.flatMap { $0 }, id: \.id) { n in
                    if let p = pos[n.id] {
                        nodo(n).offset(x: p.x, y: p.y)
                    }
                }
            }
            .frame(maxWidth: .infinity, minHeight: altezza, maxHeight: altezza, alignment: .topLeading)
            .background(GeometryReader { g in
                Color.clear.onAppear { larghezza = g.size.width }.onChange(of: g.size.width) { _, w in larghezza = w }
            })
            Text(dati.t("programma_nota_ritorno", L.l("Un clic su un progetto apre la sua scheda, che in alto ha il programma per tornare qui.",
                                                      "One click on a project opens its card, which has the programme at the top to come back here.")))
                .font(Testo.secondario).foregroundStyle(.secondary)
        }
        .padding(12)
        .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))
        .accessibilityElement(children: .contain)
        .accessibilityLabel(grafo.titolo)
    }

    private var legenda: some View {
        FilaACapo(spazio: 12, interlinea: 4) {

            if grafo.nota == nil {
                Text(dati.t("programma_leg_linea", L.l("linea = va da un progetto a quello che lo aspetta", "line = from a project to the one waiting for it")))
            }
            Text(dati.t("programma_leg_pallino", L.l("pallino = stato, come nell'elenco", "dot = status, as in the list")))
            Text(dati.t("programma_leg_ics", L.l("✖ = chiusura proposta", "✖ = closure proposed")))
            Text(dati.t("programma_leg_mai", L.l("bordo tratteggiato = mai partito", "dashed border = never started")))

            if grafo.colonne.joined().contains(where: { ($0.task_aperte ?? 0) > 0 }) {
                Text(dati.t("programma_leg_task", L.l("☑ = task aperte, in arancio se ce n'è una tua", "☑ = open tasks, orange if one is yours")))
            }
        }
        .font(Testo.secondario).foregroundStyle(.secondary)
    }

    private func disegnaLinee(_ ctx: GraphicsContext, _ pos: [String: CGPoint], _ livello: [String: Int], _ banda: [String: Int]) {
        for l in grafo.linee {
            guard let a = pos[l.da], let b = pos[l.a] else { continue }
            let salto = (livello[l.a] ?? 0) - (livello[l.da] ?? 0)
            let tinta = GraphicsContext.Shading.color(Color.secondary.opacity(salto > 1 ? 0.4 : 0.75))
            var linea = Path()
            if banda[l.da] == banda[l.a] {

                let p0 = CGPoint(x: a.x + wN, y: a.y + hN / 2)
                let p1 = CGPoint(x: b.x - 2, y: b.y + hN / 2)
                let mx = (p0.x + p1.x) / 2
                linea.move(to: p0)
                linea.addCurve(to: p1, control1: CGPoint(x: mx, y: p0.y), control2: CGPoint(x: mx, y: p1.y))
                ctx.stroke(linea, with: tinta, lineWidth: 1.2)
                punta(ctx, p1, tinta)
            } else {

                let p0 = CGPoint(x: a.x + wN / 2, y: a.y + hN)
                let p1 = CGPoint(x: b.x + wN / 2, y: b.y - 2)
                let yc = p1.y - fascia / 2
                linea.move(to: p0)
                linea.addLine(to: CGPoint(x: p0.x, y: yc))
                linea.addLine(to: CGPoint(x: p1.x, y: yc))
                linea.addLine(to: p1)
                ctx.stroke(linea, with: tinta, lineWidth: 1.2)
                var t = Path()
                t.move(to: p1)
                t.addLine(to: CGPoint(x: p1.x - 3.5, y: p1.y - 6))
                t.addLine(to: CGPoint(x: p1.x + 3.5, y: p1.y - 6))
                t.closeSubpath()
                ctx.fill(t, with: tinta)
            }
        }
    }

    private func punta(_ ctx: GraphicsContext, _ p: CGPoint, _ tinta: GraphicsContext.Shading) {
        var t = Path()
        t.move(to: p)
        t.addLine(to: CGPoint(x: p.x - 6, y: p.y - 3.5))
        t.addLine(to: CGPoint(x: p.x - 6, y: p.y + 3.5))
        t.closeSubpath()
        ctx.fill(t, with: tinta)
    }

    private func nodo(_ n: GrafoProgramma.Nodo) -> some View {
        let q = CGFloat(min(max(Double(n.valore ?? 0) / 100, 0), 1))
        let proposta = dati.chiusura(n.id)
        let mai = proposta?.maiPartita == true || n.stato == "non_partito"

        let daMisurare = n.da_misurare == true && n.valore == nil


        let task = n.task_aperte ?? 0
        let wTask: CGFloat = task > 0 ? 40 : 0
        let wBarra: CGFloat = (daMisurare ? wN - 132 : wN - 64) - wTask
        return Button {
            dati.apriIntera(n.id, store)
        } label: {
            VStack(alignment: .leading, spacing: 5) {
                HStack(spacing: 5) {
                    if let r = dati.riga(n.id), !(r.stato_s ?? "").hasPrefix("chiuso") {
                        PillolaPrioritaProgetto(priorita: r.testata.priorita)
                    }
                    PallinoProgetto(chiave: n.stato ?? "nessuno", lato: 8)
                    Text(n.nome).font(Testo.secondario.weight(.semibold)).foregroundStyle(.primary).lineLimit(1)
                    Spacer(minLength: 0)
                    if proposta != nil {
                        Text("✖").font(Testo.secondario).foregroundStyle(ColoreProgetto.ics)
                    }
                }
                HStack(spacing: 6) {
                    ZStack(alignment: .leading) {
                        if daMisurare {


                            Capsule().strokeBorder(Color.secondary.opacity(0.35), style: StrokeStyle(lineWidth: 1, dash: [3, 2]))
                        } else {
                            Capsule().fill(Superficie.traccia)

                            Capsule().fill(q >= 1 ? ColoreProgetto.fatto : ColoreProgetto.dichiarata).frame(width: wBarra * q)
                        }
                    }
                    .frame(width: wBarra, height: 5)
                    if daMisurare {
                        Text(dati.t("da_misurare", L.l("da misurare", "not measured yet")))
                            .font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1).fixedSize()
                    } else {
                        Text(n.valore.map { "\($0)%" } ?? "").font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary)
                    }
                    if task > 0 {
                        Spacer(minLength: 0)

                        Text(dati.t("nodo_task", "☑ {n}", ["n": "\(task)"]))
                            .font(Testo.secondario.monospacedDigit())
                            .foregroundStyle((n.task_tue ?? 0) > 0 ? ColoreProgetto.pallino("attesa") : Color.secondary)
                            .lineLimit(1).fixedSize()
                            .help(dati.t("nodo_task_aiuto", L.l("{n} task aperte, {t} tue", "{n} open tasks, {t} yours"),
                                         ["n": "\(task)", "t": "\(n.task_tue ?? 0)"]))
                    }
                }
            }
            .padding(.horizontal, 8).padding(.vertical, 7)
            .frame(width: wN, height: hN, alignment: .topLeading)
            .background(RoundedRectangle(cornerRadius: 6).fill(Superficie.scheda))
            .overlay(RoundedRectangle(cornerRadius: 6).strokeBorder(
                n.stato == "attesa" ? ColoreProgetto.pallino("attesa") : Color.secondary.opacity(0.45),
                style: StrokeStyle(lineWidth: n.stato == "attesa" ? 1.5 : 1, dash: mai ? [3, 2] : [])))
            .opacity(n.fuori == true ? 0.5 : 1)
        }
        .buttonStyle(.plain)
        .help([n.nome, n.fase ?? ""].filter { !$0.isEmpty }.joined(separator: " · "))
    }
}
