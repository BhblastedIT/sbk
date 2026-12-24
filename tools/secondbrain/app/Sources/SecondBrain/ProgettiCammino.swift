import SwiftUI











struct FiguraCarta: View {
    let carta: CartaScheda
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    private var testata: TestataProgetto? {
        let id = dati.intero ?? dati.scelto ?? ""
        return dati.schede[id]?.testata ?? dati.riga(id)?.testata
    }

    var body: some View {
        switch carta.figura {
        case "cammino":
            if let c = testata?.cammino {
                CamminoVista(cammino: c)
            } else {
                CamminoVista(cammino: CamminoProgetto(tappe: [], obiettivo: testata?.obiettivo?.testo))
            }
        case "collegamenti":
            let voci = testata?.collegati?.voci ?? Self.daRighe(carta.righe)
            if !voci.isEmpty {
                FiguraCollegamenti(centro: testata?.nome ?? "", codice: testata?.codice, voci: voci)
            }
        case "grandezza":
            if let g = testata?.grandezza { FiguraGrandezza(grandezza: g) }
        default:
            EmptyView()
        }
    }



    static func daRighe(_ righe: [RigaScheda]) -> [CollegatoProgetto] {
        righe.filter { !$0.testo.isEmpty }.map { r in
            let debole = r.tipo == "debole" || r.stato == "debole"
            return CollegatoProgetto(nome: r.testo, tipo: r.apre != nil ? "progetto" : nil, legame: r.nota,
                                     forza: debole ? "debole" : "forte", apre: r.apre)
        }
    }
}







struct CamminoVista: View {
    let cammino: CamminoProgetto

    var corta = false
    private var dati: ProgettiDati { ProgettiDati.condiviso }
    private let margine: CGFloat = 10
    private let bandiera: CGFloat = 26

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            if cammino.tappe.isEmpty {
                senzaTappe
            } else {
                GeometryReader { g in figura(g.size.width) }
                    .frame(height: corta ? 30 : 78)
                if !corta, cammino.con_date != true {
                    Text(dati.t("cammino_senza_date", L.l("Le tappe sono in ordine, senza date. Il registro non ne ha.",
                                                          "The stages are in order, without dates. The register has none.")))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                }
                if !corta, let n = cammino.nota, !n.isEmpty {
                    Text(n).font(Testo.secondario).foregroundStyle(.secondary)
                }
            }
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel(dati.t("carta_cammino", L.l("Il cammino verso l'obiettivo", "The way to the goal")))
    }


    private var senzaTappe: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 8) {
                Circle().fill(ColoreProgetto.corso).frame(width: 9, height: 9)
                Text(dati.t("cammino_oggi", L.l("oggi", "today"))).font(Testo.secondario).foregroundStyle(.secondary)
                if let o = cammino.obiettivo, !o.isEmpty {
                    Image(systemName: "flag.fill").font(.caption).foregroundStyle(ColoreProgetto.fatto)
                    Text(o).font(Testo.secondario).lineLimit(2)
                }
            }
            Text(dati.t("cammino_nessuna", L.l("Nessuna tappa scritta. La prossima lettura le propone.",
                                               "No stages written. The next reading proposes them.")))
                .font(Testo.secondario).foregroundStyle(.secondary)
        }
    }

    private func lato(_ t: TappaCammino) -> CGFloat {
        switch t.peso ?? 1 {
        case ..<1.5: corta ? 8 : 10
        case ..<2.5: corta ? 10 : 13
        default: corta ? 12 : 16
        }
    }

    private func figura(_ w: CGFloat) -> some View {
        let n = cammino.tappe.count
        let utile = max(w - 2 * margine - bandiera, 40)
        let passo = n > 1 ? utile / CGFloat(n) : utile
        let x: (Int) -> CGFloat = { i in margine + passo * (CGFloat(i) + 0.5) }
        let y: CGFloat = corta ? 15 : 14
        let oggi = cammino.indiceOggi

        let xOggi: CGFloat = oggi <= 0 ? margine : (oggi >= n ? x(n - 1) + passo / 2 : (x(oggi - 1) + x(oggi)) / 2)
        let fine = w - margine - bandiera / 2
        return ZStack(alignment: .topLeading) {
            Canvas { ctx, _ in

                var fatta = Path()
                fatta.move(to: CGPoint(x: margine, y: y))
                fatta.addLine(to: CGPoint(x: xOggi, y: y))
                ctx.stroke(fatta, with: .color(ColoreProgetto.fatto.opacity(0.8)), lineWidth: 2)
                var resta = Path()
                resta.move(to: CGPoint(x: xOggi, y: y))
                resta.addLine(to: CGPoint(x: fine, y: y))
                ctx.stroke(resta, with: .color(Color.secondary.opacity(0.5)), style: StrokeStyle(lineWidth: 1.5, dash: [4, 3]))

                var segno = Path()
                segno.move(to: CGPoint(x: xOggi, y: y - 9))
                segno.addLine(to: CGPoint(x: xOggi, y: y + 9))
                ctx.stroke(segno, with: .color(ColoreProgetto.corso), lineWidth: 2)
            }
            ForEach(Array(cammino.tappe.enumerated()), id: \.offset) { i, t in
                nodo(t).position(x: x(i), y: y)
                if !corta {
                    sotto(t)
                        .frame(width: max(passo - 6, 30))
                        .position(x: x(i), y: y + 34)
                }
            }
            Text(dati.t("cammino_oggi", L.l("oggi", "today")))
                .font(.caption2).foregroundStyle(ColoreProgetto.corso)
                .fixedSize()
                .position(x: xOggi, y: corta ? y + 13 : y - 12)
                .opacity(corta ? 0 : 1)
            Image(systemName: "flag.fill")
                .font(corta ? .caption2 : .caption)
                .foregroundStyle(ColoreProgetto.fatto)
                .position(x: fine, y: y)
                .help(cammino.obiettivo ?? dati.t("cammino_obiettivo", L.l("l'obiettivo", "the goal")))
        }
    }

    private func nodo(_ t: TappaCammino) -> some View {
        let l = lato(t)
        let pieno = t.prova == true ? ColoreProgetto.fatto : ColoreProgetto.dichiarata
        return ZStack {
            Circle().fill(Superficie.scheda)
            if t.presa {
                Circle().fill(pieno)
            } else if t.avviata {

                Circle().trim(from: 0.25, to: 0.75).fill(ColoreProgetto.corso.opacity(0.7))
            }
            Circle().strokeBorder(t.presa ? pieno : Color.secondary.opacity(0.7), lineWidth: 1.2)
        }
        .frame(width: l, height: l)
        .help(aiuto(t))
    }


    private func sotto(_ t: TappaCammino) -> some View {
        VStack(spacing: 1) {
            Text(t.nome).font(.caption).foregroundStyle(t.presa ? .secondary : .primary)
                .lineLimit(2).multilineTextAlignment(.center)
            if let d = data(t) {
                Text(d).font(.caption2).foregroundStyle(.secondary).lineLimit(1)
            }
        }
        .help(aiuto(t))
    }

    private func data(_ t: TappaCammino) -> String? {
        if t.presa, let p = t.presa_il, !p.isEmpty {
            return dati.t("cammino_presa_il", L.l("segnata presa il {giorno}", "marked done on {giorno}"), ["giorno": p])
        }
        if !t.presa, let e = t.entro, !e.isEmpty {
            return dati.t("cammino_entro", L.l("entro il {giorno}", "by {giorno}"), ["giorno": e])
        }
        return nil
    }

    private func aiuto(_ t: TappaCammino) -> String {
        let stato = switch t.stato {
        case "presa": dati.t("cammino_stato_presa", L.l("presa", "done"))
        case "avviata": dati.t("cammino_stato_avviata", L.l("avviata", "started"))
        default: dati.t("cammino_stato_da_prendere", L.l("da prendere", "to do"))
        }
        return [t.nome, stato, data(t)].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · ")
    }
}





struct FiguraCollegamenti: View {
    let centro: String
    var codice: String?
    let voci: [CollegatoProgetto]
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }
    private let massimo = 12
    private let altezza: CGFloat = 230

    var body: some View {
        let mostrate = Array(voci.prefix(massimo))
        VStack(alignment: .leading, spacing: 6) {
            GeometryReader { g in
                let c = CGPoint(x: g.size.width / 2, y: altezza / 2)
                let rx = max(g.size.width / 2 - 90, 60), ry = altezza / 2 - 22
                let punti = mostrate.indices.map { i -> CGPoint in
                    let a = -Double.pi / 2 + 2 * Double.pi * Double(i) / Double(max(mostrate.count, 1))
                    return CGPoint(x: c.x + rx * CGFloat(cos(a)), y: c.y + ry * CGFloat(sin(a)))
                }
                ZStack(alignment: .topLeading) {
                    Canvas { ctx, _ in
                        for (i, v) in mostrate.enumerated() {
                            var p = Path()
                            p.move(to: c)
                            p.addLine(to: punti[i])
                            ctx.stroke(p, with: .color(Color.secondary.opacity(v.debole ? 0.45 : 0.8)),
                                       style: StrokeStyle(lineWidth: v.debole ? 1 : 1.6, dash: v.debole ? [4, 3] : []))
                        }
                    }
                    ForEach(Array(mostrate.enumerated()), id: \.offset) { i, v in
                        voce(v).position(punti[i])
                    }
                    nodoCentro.position(c)
                }
            }
            .frame(height: altezza)
            if voci.count > massimo {
                Text(dati.t("collegamenti_altri", L.l("e altri {n}", "and {n} more"), ["n": "\(voci.count - massimo)"])
                     + " · " + voci.dropFirst(massimo).map(\.nome).joined(separator: ", "))
                    .font(Testo.secondario).foregroundStyle(.secondary).lineLimit(2)
            }
            FilaACapo(spazio: 12, interlinea: 4) {
                Text(dati.t("collegamenti_leg_forte", L.l("linea piena = legame forte", "solid line = strong link")))
                Text(dati.t("collegamenti_leg_debole", L.l("a tratti = legame debole", "dashed = weak link")))
            }
            .font(Testo.secondario).foregroundStyle(.secondary)
        }
        .accessibilityElement(children: .contain)
        .accessibilityLabel(dati.t("carta_collegamenti", L.l("Collegamenti", "Links")))
    }

    private var nodoCentro: some View {
        VStack(spacing: 1) {
            if let k = codice, !k.isEmpty {
                Text(k).font(.caption2.monospaced()).foregroundStyle(.secondary)
            }
            Text(centro).font(Testo.secondario.weight(.semibold)).lineLimit(2).multilineTextAlignment(.center)
        }
        .padding(.horizontal, 10).padding(.vertical, 6)
        .frame(maxWidth: 170)
        .background(RoundedRectangle(cornerRadius: 6).fill(Superficie.scheda))
        .overlay(RoundedRectangle(cornerRadius: 6).strokeBorder(ColoreProgetto.corso, lineWidth: 1.5))
    }

    private func simbolo(_ v: CollegatoProgetto) -> String {
        let t = (v.tipo ?? "").lowercased()
        if t.contains("person") { return "person" }
        if t.contains("azienda") || t.contains("org") || t.contains("compan") { return "building.2" }
        if t.contains("progett") || v.apre != nil { return "folder" }
        return "link"
    }

    @ViewBuilder private func voce(_ v: CollegatoProgetto) -> some View {
        let etichetta = VStack(spacing: 1) {
            HStack(spacing: 4) {
                Image(systemName: simbolo(v)).font(.caption2).foregroundStyle(.secondary)
                Text(v.nome).font(.caption).lineLimit(1)
            }
            if let l = v.legame_parola ?? v.legame, !l.isEmpty {
                Text(l).font(.caption2).foregroundStyle(.secondary).lineLimit(1)
            }
        }
        .padding(.horizontal, 7).padding(.vertical, 3)
        .frame(maxWidth: 150)
        .background(RoundedRectangle(cornerRadius: 5).fill(Superficie.scheda))
        .overlay(RoundedRectangle(cornerRadius: 5).strokeBorder(Color.secondary.opacity(v.debole ? 0.35 : 0.6),
                                                                style: StrokeStyle(lineWidth: 1, dash: v.debole ? [3, 2] : [])))
        .help([v.nome, v.legame_parola ?? v.legame, v.debole ? dati.t("collegamenti_debole", L.l("legame debole", "weak link")) : nil,
               v.perche].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · "))
        if let id = v.apre {
            Button { dati.apriIntera(id, store) } label: { etichetta }.buttonStyle(.plain)
        } else {
            etichetta
        }
    }
}




struct FiguraGrandezza: View {
    let grandezza: GrandezzaProgetto
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let tot = grandezza.punti ?? 0
        let manca = min(grandezza.mancano?.punti ?? 0, tot)
        let fatta = tot > 0 ? CGFloat((tot - manca) / tot) : 0
        HStack(spacing: 8) {
            if tot > 0 {
                GeometryReader { g in
                    ZStack(alignment: .leading) {
                        Capsule().fill(Superficie.traccia)
                        Capsule().fill(ColoreProgetto.fatto).frame(width: g.size.width * fatta)
                    }
                }
                .frame(height: 6)
                .help(dati.t("grandezza_punti", L.l("{fatti} punti fatti su {tot}", "{fatti} points done of {tot}"),
                             ["fatti": Self.cifra(tot - manca), "tot": Self.cifra(tot)]))
            }
            if let t = grandezza.taglia_parola ?? grandezza.taglia, !t.isEmpty {
                Text(t).font(Testo.secondario.weight(.semibold)).fixedSize()
            }
        }
    }

    static func cifra(_ d: Double) -> String {
        d.rounded() == d ? String(Int(d)) : String(format: "%.1f", d)
    }
}
