import SwiftUI











struct VistaCollegare: View {
    let elenco: ElencoProgetti
    @State private var genere: String?
    private var dati: ProgettiDati { ProgettiDati.condiviso }



    @MainActor static func contaLinguetta(_ e: ElencoProgetti?) -> Int {
        (e?.da_collegare?.count ?? 0) + domandeConGesto(e) + (e?.task_senza_progetto?.conta ?? 0)
    }

    @MainActor static func domandeConGesto(_ e: ElencoProgetti?) -> Int {
        e?.domande_senza_progetto?.voci.filter { $0.chiave != nil }.count ?? 0
    }


    private func pezziTesta(cose: Int, proposte: Int) -> [(id: String, n: Int, testo: String, colore: Color)] {
        let d = Self.domandeConGesto(elenco)
        let t = elenco.task_senza_progetto?.conta ?? 0
        var pezzi: [(id: String, n: Int, testo: String, colore: Color)] = []
        if cose > 0 {
            pezzi.append((id: "cose", n: cose, testo: ProgettiDati.riempi(dati.tn("collegare_parte_cose", cose, L.l("{n} nuove, {p} con un progetto proposto", "{n} new, {p} with a proposed project"),
                                                     L.l("una nuova, {p} con un progetto proposto", "1 new, {p} with a proposed project")),
                                             ["n": "\(cose)", "p": "\(proposte)"]), colore: ColoreProgetto.corso))
        }
        if t > 0 {
            pezzi.append((id: "task-sfuse", n: t, testo: ProgettiDati.riempi(dati.tn("collegare_parte_task", t, L.l("{n} task senza progetto", "{n} tasks without a project"),
                                                     L.l("una task senza progetto", "1 task without a project")), ["n": "\(t)"]), colore: ColoreProgetto.tocca))
        }
        if d > 0 {
            pezzi.append((id: "domande", n: d, testo: ProgettiDati.riempi(dati.tn("collegare_parte_domande", d, L.l("{n} domande senza progetto", "{n} questions without a project"),
                                                     L.l("una domanda senza progetto", "1 question without a project")), ["n": "\(d)"]), colore: ColoreProgetto.viola))
        }
        return pezzi
    }



    private func barraTesta(_ pezzi: [(id: String, n: Int, testo: String, colore: Color)], _ lettore: ScrollViewProxy) -> some View {
        let tot = max(pezzi.reduce(0) { $0 + $1.n }, 1)
        return VStack(alignment: .leading, spacing: 6) {
            GeometryReader { g in
                HStack(spacing: 2) {
                    ForEach(pezzi, id: \.id) { p in
                        Button {
                            withAnimation { lettore.scrollTo(p.id, anchor: .top) }
                        } label: {
                            RoundedRectangle(cornerRadius: 2).fill(p.colore.opacity(0.85))
                                .frame(width: max((g.size.width - CGFloat(pezzi.count - 1) * 2) * CGFloat(p.n) / CGFloat(tot), 6))
                        }
                        .buttonStyle(.plain)
                        .help(p.testo)
                    }
                }
            }
            .frame(height: 10)
            FilaACapo(spazio: 14, interlinea: 4) {
                ForEach(pezzi, id: \.id) { p in
                    Button {
                        withAnimation { lettore.scrollTo(p.id, anchor: .top) }
                    } label: {
                        HStack(spacing: 5) {
                            RoundedRectangle(cornerRadius: 2).fill(p.colore).frame(width: 10, height: 10)
                            Text(p.testo + " ›").foregroundStyle(.secondary)
                        }
                    }
                    .buttonStyle(.plain)
                }
            }
            .font(Testo.secondario)
        }
    }

    var body: some View {
        let _ = MisuraProgetti.corpo("collegare")
        let cose = elenco.da_collegare ?? []
        let conProposta = cose.filter { !($0.proposta ?? []).isEmpty && !($0.chiavi ?? []).isEmpty }
        let senza = cose.filter { ($0.proposta ?? []).isEmpty || ($0.chiavi ?? []).isEmpty }
        let ordinate = conProposta + senza
        let filtrate = genere.map { g in ordinate.filter { $0.genere == g && senza.contains($0) } } ?? ordinate
        ScrollViewReader { lettore in
        ScrollView {
            Color.clear.frame(height: 0).id("cima")
            VStack(alignment: .leading, spacing: Spazio.sezioni) {



                if elenco.da_collegare == nil {
                    Text(dati.t("collegare_non_arriva", L.l("Le cose da collegare non arrivano ancora dal motore.", "The things to link don't come from the engine yet.")))
                        .foregroundStyle(.secondary)
                } else if !cose.isEmpty {
                    VStack(alignment: .leading, spacing: 12) {


                        HStack(alignment: .firstTextBaseline, spacing: 8) {
                            Text("\(Self.contaLinguetta(elenco))").font(.system(size: 28, weight: .bold).monospacedDigit())
                            Text(dati.t("collegare_totale", L.l("da collegare", "to link")))
                                .font(Testo.corpo).foregroundStyle(.secondary)
                        }

                        barraTesta(pezziTesta(cose: cose.count, proposte: conProposta.count), lettore)
                        if !conProposta.isEmpty {
                            FiguraCollegare(cose: conProposta)
                        }
                        if !senza.isEmpty {
                            BarraSenzaProposta(cose: senza, genere: $genere)
                        }
                    }
                    .padding(14)
                    .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
                    .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))
                    VStack(alignment: .leading, spacing: 8) {
                        HStack(alignment: .firstTextBaseline) {
                            Text(genere.map { g in dati.t("cose_del_genere", L.l("{genere} senza proposta · {n}", "{genere} without a proposal · {n}"),
                                                          ["genere": BarraSenzaProposta.nomeGenere(g, dati), "n": "\(filtrate.count)"]) }
                                 ?? dati.t("cose_nuove", L.l("Da collegare · {n}", "To link · {n}"), ["n": "\(cose.count)"]))
                                .font(Testo.titoloGruppo)
                            if genere != nil {
                                Button(dati.t("tutte_le_cose", L.l("Mostra tutte", "Show all"))) { genere = nil }
                                    .buttonStyle(.link).font(Testo.secondario)
                            }
                        }

                        LazyVStack(spacing: 0) {
                            ForEach(Array(filtrate.enumerated()), id: \.element.id) { i, c in
                                if i > 0 { Divider().padding(.leading, 28) }
                                RigaDaCollegare(cosa: c)
                            }
                        }
                        .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
                        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))
                    }
                    .id("cose")
                } else {
                    Text(dati.t("collegare_vuoto", L.l("Nessuna cosa nuova da collegare.", "Nothing new to link."))).foregroundStyle(.secondary)
                }

                if let s = elenco.task_senza_progetto, s.conta > 0 {
                    TaskSenzaProgettoVista(sfuse: s).id("task-sfuse")
                }
                if let d = elenco.domande_senza_progetto, !d.voci.isEmpty || d.riservate != nil {
                    DomandeSenzaProgettoVista(domande: d).id("domande")
                }
                if let s = elenco.scartate, !s.isEmpty {
                    Scartate(voci: s)
                }
            }
            .padding(Spazio.margine)
            .frame(maxWidth: 1100, alignment: .leading)
            .frame(maxWidth: .infinity, alignment: .leading)
        }

        .onChange(of: dati.collegareVai) { _, v in
            if let v { withAnimation { lettore.scrollTo(v, anchor: .top) } }
        }
        .onAppear {
            if let v = dati.collegareVai { DispatchQueue.main.async { lettore.scrollTo(v, anchor: .top) } }
        }
        }
    }
}



struct BarraSenzaProposta: View {
    let cose: [CosaDaCollegare]
    @Binding var genere: String?
    private var dati: ProgettiDati { ProgettiDati.condiviso }


    static func nomeGenere(_ g: String, _ dati: ProgettiDati, _ n: Int = 2) -> String {
        switch g {
        case "sessione": dati.tn("generi_sessioni", n, L.l("Sessioni", "Sessions"), L.l("Sessione", "Session"))
        case "pagina": dati.tn("generi_pagine", n, L.l("Pagine", "Pages"), L.l("Pagina", "Page"))
        case "cartella": dati.tn("generi_cartelle", n, L.l("Cartelle", "Folders"), L.l("Cartella", "Folder"))
        case "tema": dati.tn("generi_temi", n, L.l("Temi di riunioni", "Meeting topics"), L.l("Tema di una riunione", "Meeting topic"))
        default: dati.tn("generi_richieste", n, L.l("Richieste", "Requests"), L.l("Richiesta", "Request"))
        }
    }

    var body: some View {
        let ordine = ordineDeiGeneri
        let conti = ordine.map { g in (g, cose.filter { $0.genere == g }.count) }.filter { $0.1 > 0 }
        let tot = max(cose.count, 1)
        VStack(alignment: .leading, spacing: 6) {
            Text(dati.t("senza_proposta", L.l("{n} senza un progetto proposto, per genere", "{n} without a proposed project, by kind"),
                        ["n": "\(cose.count)"]))
                .font(Testo.titoloGruppo)
            GeometryReader { g in
                HStack(spacing: 2) {
                    ForEach(conti, id: \.0) { c in
                        let w = max((g.size.width - CGFloat(conti.count - 1) * 2) * CGFloat(c.1) / CGFloat(tot), 24)
                        Button {
                            genere = genere == c.0 ? nil : c.0
                        } label: {
                            RoundedRectangle(cornerRadius: 3)
                                .fill(colorePerGenere(c.0).opacity(genere == nil || genere == c.0 ? 0.85 : 0.25))
                                .overlay(Text("\(c.1)").font(Testo.secondario.weight(.semibold)).foregroundStyle(.white))
                                .frame(width: w)
                        }
                        .buttonStyle(.plain)
                        .help(Self.nomeGenere(c.0, dati))
                    }
                }
            }
            .frame(height: 20)
            FilaACapo(spazio: 14, interlinea: 4) {
                ForEach(conti, id: \.0) { c in
                    Button {
                        genere = genere == c.0 ? nil : c.0
                    } label: {
                        HStack(spacing: 5) {
                            RoundedRectangle(cornerRadius: 2).fill(colorePerGenere(c.0)).frame(width: 10, height: 10)
                            Text("\(c.1)").fontWeight(.semibold).foregroundStyle(.primary)
                            Text(Self.nomeGenere(c.0, dati, c.1)).foregroundStyle(genere == c.0 ? Color.primary : Color.secondary)
                        }
                    }
                    .buttonStyle(.plain)
                }
            }
            .font(Testo.secondario)
        }
    }
}


struct Scartate: View {
    let voci: [CosaScartata]
    @Environment(Store.self) private var store
    @State private var aperte = false
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        DisclosureGroup(isExpanded: $aperte) {
            VStack(spacing: 0) {
                ForEach(voci) { v in
                    HStack(spacing: 10) {
                        VStack(alignment: .leading, spacing: 1) {
                            Text(v.nome).font(Testo.corpo).foregroundStyle(.secondary).lineLimit(1)
                            Text([v.tipo ?? "", v.quando ?? ""].filter { !$0.isEmpty }.joined(separator: " · "))
                                .font(Testo.secondario).foregroundStyle(.secondary)
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        Button(dati.t("rimetti", L.l("Rimetti", "Put back"))) { Task { await dati.ripesca(v, store) } }
                            .controlSize(.small)
                            .disabled((v.chiavi ?? []).isEmpty || dati.inScrittura)
                    }
                    .padding(.vertical, 6)
                    Divider()
                }
            }
            .padding(.top, 4)
        } label: {
            Text(dati.t("scartate", L.l("Scartate · {n}", "Discarded · {n}"), ["n": "\(voci.count)"])).font(Testo.titoloGruppo)
        }
    }
}



let ordineDeiGeneri = ["sessione", "pagina", "cartella", "tema", "richiesta"]

func colorePerGenere(_ g: String) -> Color {
    switch g {
    case "sessione": ColoreProgetto.pallino("altri")
    case "pagina": ColoreProgetto.corso
    case "cartella": Color(red: 0.42, green: 0.45, blue: 0.5)

    case "tema": Color(red: 0.62, green: 0.42, blue: 0.16)
    default: ColoreProgetto.viola
    }
}


struct RigaDaCollegare: View {
    let cosa: CosaDaCollegare
    @Environment(Store.self) private var store
    @State private var dettaglio = false
    private var dati: ProgettiDati { ProgettiDati.condiviso }


    private func vistaAnche(_ n: Int) -> String {
        if n == 0 { return "" }
        if n == 1 { return " · " + dati.t("vista_anche_uno", L.l("vista anche in un altro posto", "also seen in one other place")) }
        return " · " + dati.t("vista_anche", L.l("vista anche in altri {n} posti", "also seen in {n} other places"), ["n": "\(n)"])
    }



    private var apre: String? {
        if let a = cosa.apre, ApriLink.apribile(a) { return a }
        if let p = cosa.prova, ApriLink.apribile(p) { return p }
        return nil
    }

    var body: some View {
        let chiavi = cosa.chiavi ?? []


        let prima = chiavi.isEmpty ? nil : cosa.proposta?.first
        HStack(spacing: 10) {
            Circle().fill(colorePerGenere(cosa.genere)).frame(width: 8, height: 8)
            VStack(alignment: .leading, spacing: 1) {
                Button {
                    if let a = apre { ApriLink.apri(a, store) } else { dettaglio = true }
                } label: {

                    Text(cosa.nome).font(Testo.corpo).foregroundStyle(.primary).lineLimit(1)
                }
                .buttonStyle(.plain)
                .help(apre ?? dati.t("cosa_riassunto_aiuto", L.l("Un clic mostra che cosa è", "One click shows what it is")))
                .popover(isPresented: $dettaglio, arrowEdge: .bottom) { riquadro }
                Text([cosa.tipo, cosa.quando ?? ""].filter { !$0.isEmpty }.joined(separator: " · ")
                     + vistaAnche(cosa.anche?.count ?? 0))
                    .font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)

                if let p = cosa.parere, !p.isEmpty {
                    Text(p).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1).help(p)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            if let p = prima {

                HStack(spacing: 6) {
                    if let r = dati.riga(p.id) { PillolaPrioritaProgetto(priorita: r.testata.priorita).help(r.testata.priorita?.voce ?? "") }
                    Button(dati.t("lega_a", L.l("Lega a «{nome}»", "Link to “{nome}”"), ["nome": p.nome])) {
                        Task { await dati.lega(chiavi, a: p.id, nome: p.nome, store) }
                    }
                    .buttonStyle(.bordered)
                    .help((p.perche ?? "") + (cosa.da_confermare == true ? " · " + dati.t("da_confermare", L.l("da confermare", "to confirm")) : ""))
                }
                .frame(maxWidth: 320, alignment: .trailing)
            } else {
                Button(dati.t("nuovo_progetto_piu", L.l("+ Nuovo progetto", "+ New project"))) { dati.foglio = .nuovo(cosa) }
            }
            if !chiavi.isEmpty {
                ScegliProgettoCerca(proposte: (cosa.proposta ?? []).map { ProgettoRif(id: $0.id, nome: $0.nome) }) { p in
                    Task { await dati.lega(chiavi, a: p.id, nome: p.nome, store) }
                }
            }
            Menu {
                Button(dati.t("nuovo_da_qui", L.l("Nuovo progetto da qui", "New project from here"))) { dati.foglio = .nuovo(cosa) }
                Button(dati.t("non_progetto", L.l("Non è un progetto", "Not a project"))) { Task { await dati.scarta(cosa, store) } }
                    .help(dati.t("non_progetto_aiuto", L.l("Non torna fra le cose da collegare.", "It won't come back among the things to link.")))
            } label: {
                Text("···")
            }
            .menuIndicator(.hidden).fixedSize()
        }
        .controlSize(.small)
        .disabled(dati.inScrittura)
        .padding(.horizontal, 10).padding(.vertical, 7)
    }



    private var riquadro: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(cosa.nome).font(Testo.nome)
            Text([cosa.tipo, cosa.quando ?? ""].filter { !$0.isEmpty }.joined(separator: " · "))
                .font(Testo.secondario).foregroundStyle(.secondary)
            if let p = cosa.parere, !p.isEmpty {
                Text(p).font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
            if let r = cosa.riassunto, !r.isEmpty {
                Text(r).font(Testo.corpo).fixedSize(horizontal: false, vertical: true).textSelection(.enabled)
            } else {
                Text(dati.t("cosa_senza_riassunto", L.l("Di questa sessione non c'è ancora un riassunto.", "No summary of this session yet.")))
                    .font(Testo.secondario).foregroundStyle(.secondary)
            }
            ForEach(Array((cosa.anche ?? []).enumerated()), id: \.offset) { _, a in
                Text([a.tipo ?? "", a.nome].filter { !$0.isEmpty }.joined(separator: " · ")).font(Testo.secondario).foregroundStyle(.secondary)
            }
        }
        .padding(14)
        .frame(width: 380, alignment: .leading)
    }
}



struct ScegliProgettoCerca: View {
    let proposte: [ProgettoRif]
    var titolo: String? = nil
    var tranne: String? = nil
    let scegli: (ProgettoRif) -> Void
    @State private var aperto = false
    @State private var cerca = ""
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {

        Button {
            aperto = true
        } label: {
            Label(titolo ?? dati.t("scegli_progetto", L.l("Scegli un progetto", "Choose a project")), systemImage: "magnifyingglass")
        }
            .popover(isPresented: $aperto, arrowEdge: .bottom) { riquadro }
    }





    private func posizioni(_ elenco: [ProgettoRif]) -> [String: (posto: Int, frase: String)]? {
        let q = cerca.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !RicercaNucleo.piega(q).isEmpty else { return nil }
        var pos: [String: (posto: Int, frase: String)] = [:]
        for (n, t) in RicercaProgetti.cerca(q, nomi: elenco.map { (id: $0.id, nome: $0.nome) }).enumerated()
        where pos[t.id] == nil {
            pos[t.id] = (n, t.frase)
        }
        let pq = RicercaNucleo.piega(q)
        for (n, p) in elenco.enumerated() where pos[p.id] == nil && RicercaNucleo.piega(p.nome).contains(pq) {
            pos[p.id] = (100_000 + n, "")
        }
        return pos
    }

    private var riquadro: some View {

        let noti = dati.progettiNoti(tranne: tranne, ordinati: true).filter { p in !proposte.contains { $0.id == p.id } }
        let pos = posizioni(proposte + noti)
        let inOrdine: ([ProgettoRif]) -> [ProgettoRif] = { v in
            guard let pos else { return v }
            return v.filter { pos[$0.id] != nil }.sorted { pos[$0.id]!.posto < pos[$1.id]!.posto }
        }
        let proposti = inOrdine(proposte)
        let altri = inOrdine(noti)
        let frasi = (pos ?? [:]).mapValues(\.frase)
        return VStack(alignment: .leading, spacing: 8) {
            TextField(dati.t("scegli_cerca", L.l("Cerca un progetto", "Search for a project")), text: $cerca)
                .textFieldStyle(.roundedBorder)
                .onSubmit {
                    if let p = proposti.first ?? altri.first { aperto = false; scegli(p) }
                }
            ScrollView {
                VStack(alignment: .leading, spacing: 2) {
                    if !proposti.isEmpty {
                        Text(dati.t("proposti", L.l("Proposti", "Proposed"))).font(Testo.secondario).foregroundStyle(.secondary)
                        ForEach(proposti) { p in voce(p, frasi[p.id]) }
                    }
                    if !altri.isEmpty {
                        Text(dati.t("tutti_progetti", L.l("Tutti i progetti", "All projects"))).font(Testo.secondario).foregroundStyle(.secondary)
                            .padding(.top, proposti.isEmpty ? 0 : 6)
                        ForEach(altri) { p in voce(p, frasi[p.id]) }
                    }
                    if proposti.isEmpty && altri.isEmpty {
                        Text(dati.t("scegli_niente", L.l("Nessun progetto con questo nome", "No project with this name")))
                            .font(Testo.secondario).foregroundStyle(.secondary)
                    }
                }
            }
            .frame(maxHeight: 340)
        }
        .padding(12)
        .frame(width: 360)
    }


    private func voce(_ p: ProgettoRif, _ frase: String? = nil) -> some View {
        Button {
            aperto = false
            scegli(p)
        } label: {
            VStack(alignment: .leading, spacing: 1) {
                Text(p.nome).font(Testo.corpo)
                if let frase, !frase.isEmpty {
                    Text(frase).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading).padding(.vertical, 3)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }
}



struct DomandaSenzaProgettoRiga: View {
    let voce: DomandaSenzaProgetto
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            Image(systemName: "questionmark.bubble")
                .font(.system(size: 12)).foregroundStyle(ColoreProgetto.parola("attesa"))
                .frame(width: 11)
            VStack(alignment: .leading, spacing: 2) {
                Text(voce.domanda).font(Testo.nome).lineLimit(3)
                    .fixedSize(horizontal: false, vertical: true)
                Text([voce.da_dove, voce.dal].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · "))
                    .font(Testo.secondario).foregroundStyle(.secondary).lineLimit(2)
                    .fixedSize(horizontal: false, vertical: true)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .textSelection(.enabled)
            if let k = voce.chiave {
                menu(k)
            }
        }
        .padding(.horizontal, 10).padding(.vertical, 8)
    }

    @ViewBuilder private func menu(_ k: String) -> some View {
        let forte = voce.forte_su ?? []
        let titolo = dati.t("di_quale", L.l("Di quale progetto è", "Which project is it"))
        if forte.isEmpty {
            ScegliProgettoCerca(proposte: voce.progetti_possibili ?? [], titolo: titolo) { p in
                Task { await dati.lega([k], a: p.id, nome: p.nome, store) }
            }
            .controlSize(.small)
            .disabled(dati.inScrittura)
        } else {
            let da = forte.map(\.nome).joined(separator: ", ")
            Menu(titolo) {
                ForEach(voce.progetti_possibili ?? []) { p in
                    Menu(p.nome) {
                        Button(dati.t("sposta_da", L.l("Sposta la sessione da «{da}» a «{a}»", "Move the session from “{da}” to “{a}”"),
                                      ["da": da, "a": p.nome])) {
                            Task { await dati.lega([k], a: p.id, sposta: true, nome: p.nome, store) }
                        }
                        Button(dati.t("anche_in", L.l("Anche in «{a}»", "Also in “{a}”"), ["a": p.nome])) {
                            Task { await dati.lega([k], a: p.id, debole: true, nome: p.nome, store) }
                        }
                    }
                }
            }
            .fixedSize().controlSize(.small)
            .help(dati.t("forte_su", L.l("La sessione è già di «{da}».", "The session already belongs to “{da}”."), ["da": da]))
            .disabled(dati.inScrittura)
        }
    }
}




struct FiguraCollegare: View {
    let cose: [CosaDaCollegare]
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }
    private let h: CGFloat = 24, wP: CGFloat = 240


    private var sinistra: CGFloat {
        min(300, max(120, CGFloat(cose.map(\.nome.count).max() ?? 10) * 6.6 + 24))
    }

    var body: some View {
        let progetti = arrivi
        let sinistra = sinistra
        let righe = max(cose.count, progetti.count)
        let altezza = CGFloat(righe) * h + 4
        let y0 = (altezza - CGFloat(progetti.count) * h) / 2
        let yC = (altezza - CGFloat(cose.count) * h) / 2
        VStack(alignment: .leading, spacing: 8) {
            Text(dati.t("collegare_figura", L.l("Dove andrebbero le cose con un progetto proposto", "Where the things with a proposed project would go")))
                .font(Testo.titoloGruppo)
            legenda
            GeometryReader { g in
                let xP = max(g.size.width - wP - 120, sinistra + 140)
                ZStack(alignment: .topLeading) {
                    Canvas { ctx, _ in
                        for (i, c) in cose.enumerated() {
                            let p0 = CGPoint(x: sinistra + 8, y: yC + CGFloat(i) * h + h / 2)
                            guard let j = c.proposta?.first.flatMap({ p in progetti.firstIndex { $0.id == p.id } }) else { continue }
                            let p1 = CGPoint(x: xP - 2, y: y0 + CGFloat(j) * h + h / 2)
                            var l = Path()
                            l.move(to: p0)
                            let mx = (p0.x + p1.x) / 2
                            l.addCurve(to: p1, control1: CGPoint(x: mx, y: p0.y), control2: CGPoint(x: mx, y: p1.y))
                            ctx.stroke(l, with: .color(colorePerGenere(c.genere).opacity(0.8)),
                                       style: StrokeStyle(lineWidth: 1.4, dash: c.da_confermare == true ? [4, 3] : []))
                        }
                    }
                    ForEach(Array(cose.enumerated()), id: \.element.id) { i, c in
                        HStack(spacing: 6) {
                            Text(c.nome).font(Testo.secondario).lineLimit(1).truncationMode(.tail)
                            Circle().fill(colorePerGenere(c.genere)).frame(width: 8, height: 8)
                        }
                        .frame(width: sinistra + 12, height: h, alignment: .trailing)
                        .help(c.tipo)
                        .offset(y: yC + CGFloat(i) * h)
                    }
                    ForEach(Array(progetti.enumerated()), id: \.element.id) { j, p in
                        let si = dati.aVista(p.id)
                        HStack(spacing: 8) {
                            Button {
                                dati.apriIntera(p.id, store)
                            } label: {
                                HStack(spacing: 6) {
                                    if let r = dati.riga(p.id) { PillolaPrioritaProgetto(priorita: r.testata.priorita) }
                                    Text(p.nome).font(Testo.secondario.weight(.medium)).foregroundStyle(.primary).lineLimit(1)
                                }
                                    .padding(.horizontal, 7)
                                    .frame(width: wP, height: h - 4, alignment: .leading)
                                    .background(RoundedRectangle(cornerRadius: 4).fill(si ? ColoreProgetto.corso.opacity(0.12) : Color.clear))
                                    .overlay(RoundedRectangle(cornerRadius: 4).strokeBorder(ColoreProgetto.corso.opacity(0.6),
                                                                                            style: StrokeStyle(lineWidth: 1, dash: si ? [] : [3, 2])))
                            }
                            .buttonStyle(.plain)
                            if !si {
                                Text(dati.t("non_nella_sezione", L.l("non ancora nella sezione", "not yet in the section"))).font(Testo.secondario).foregroundStyle(.secondary)
                            }
                        }
                        .offset(x: xP, y: y0 + CGFloat(j) * h + 2)
                    }
                }
            }
            .frame(height: altezza)
        }
    }

    private var arrivi: [ProgettoRif] {
        var visti = Set<String>()
        return cose.compactMap { $0.proposta?.first }.map { ProgettoRif(id: $0.id, nome: $0.nome) }.filter { visti.insert($0.id).inserted }
    }

    private var legenda: some View {
        FilaACapo(spazio: 14, interlinea: 4) {
            ForEach(ordineDeiGeneri.filter { g in cose.contains { $0.genere == g } }, id: \.self) { g in
                HStack(spacing: 5) {
                    Circle().fill(colorePerGenere(g)).frame(width: 8, height: 8)
                    Text(nomeGenere(g))
                }
            }
            if cose.contains(where: { !dati.aVista($0.proposta?.first?.id ?? "") }) {
                HStack(spacing: 5) {
                    RoundedRectangle(cornerRadius: 2).strokeBorder(ColoreProgetto.corso.opacity(0.6), style: StrokeStyle(lineWidth: 1, dash: [3, 2]))
                        .frame(width: 14, height: 8)
                    Text(dati.t("leg_non_sezione", L.l("progetto del registro non ancora nella sezione", "register project not yet in the section")))
                }
            }
            if cose.contains(where: { $0.da_confermare == true }) {
                Text(dati.t("leg_linee", L.l("linea piena = proposta sicura · tratteggiata = da confermare", "solid line = sure proposal · dashed = to confirm")))
            }
        }
        .font(Testo.secondario).foregroundStyle(.secondary)
    }

    private func nomeGenere(_ g: String) -> String {
        switch g {
        case "sessione": dati.t("genere_sessione", L.l("sessione col nome dato da te", "session with a name you gave"))
        case "pagina": dati.t("genere_pagina", L.l("pagina nuova", "new page"))
        case "cartella": dati.t("genere_cartella", L.l("cartella con un passaggio di consegne", "folder with a handover"))
        case "tema": dati.t("genere_tema", L.l("tema di una riunione", "meeting topic"))
        default: dati.t("genere_richiesta", L.l("richiesta nuova", "new request"))
        }
    }
}
