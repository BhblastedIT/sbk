import AppKit
import SwiftUI







enum GruppoAggiungi: String, CaseIterable, Identifiable {
    case task, sessioni, pagine, cartelle, repo
    var id: String { rawValue }

    @MainActor var nome: String {
        let d = ProgettiDati.condiviso
        switch self {
        case .task: return d.t("aggiungi_gruppo_task", L.l("Task senza progetto", "Tasks without a project"))
        case .sessioni: return d.t("aggiungi_gruppo_sessioni", L.l("Sessioni", "Sessions"))
        case .pagine: return d.t("aggiungi_gruppo_pagine", L.l("Pagine", "Pages"))
        case .cartelle: return d.t("aggiungi_gruppo_cartelle", L.l("Cartelle", "Folders"))
        case .repo: return d.t("aggiungi_gruppo_repo", L.l("Repo", "Repos"))
        }
    }


    @MainActor var altre: String {
        let d = ProgettiDati.condiviso
        switch self {
        case .task: return d.t("aggiungi_altre_task", L.l("Le altre task senza progetto", "The other tasks without a project"))
        case .sessioni: return d.t("aggiungi_altre_sessioni", L.l("Le altre sessioni", "The other sessions"))
        case .pagine: return d.t("aggiungi_altre_pagine", L.l("Le altre pagine", "The other pages"))
        case .cartelle: return d.t("aggiungi_altre_cartelle", L.l("Le altre cartelle", "The other folders"))
        case .repo: return d.t("aggiungi_altre_repo", L.l("Gli altri repo", "The other repos"))
        }
    }


    static func di(_ chiave: String) -> GruppoAggiungi {
        switch chiave.split(separator: ":").first {
        case "sessione": return .sessioni
        case "pagina": return .pagine
        case "cartella": return .cartelle
        default: return .repo
        }
    }
}


struct RigaAggiungi: Identifiable, Hashable {
    let id: String
    let gruppo: GruppoAggiungi
    let nome: String
    let sotto: String
    let qui: Bool
    let altrove: [ProgettoRif]
    let viva: Bool

    var priorita: String? = nil
}

extension ProgettiDati {

    func altre(_ n: Int) -> String {
        ProgettiDati.riempi(tn("aggiungi_altre", n, L.l("e altre {n}", "and {n} more"), L.l("e un'altra", "and 1 more")), ["n": "\(n)"])
    }


    func fuoriElenco(_ id: String) -> Bool {
        riga(id) == nil && !(elenco?.chiusi?.progetti ?? []).contains { $0.id == id }
    }


    func nomeProgetto(_ id: String) -> String {
        schede[id]?.testata?.nome ?? riga(id)?.nome ?? elenco?.nomi_progetti?.first { $0.id == id }?.nome ?? ""
    }



    func righeAggiungi(_ g: GruppoAggiungi) -> [RigaAggiungi] {
        guard let a = aggiungiLetto else { return [] }
        if g == .task {
            return (a.task ?? []).map { v in

                let sotto = [v.area_nome, v.scadenza].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · ")
                return RigaAggiungi(id: "task:" + v.id, gruppo: .task, nome: v.titolo, sotto: sotto, qui: false, altrove: [], viva: false,
                                    priorita: v.priorita)
            }
            .enumerated().sorted { (PillolaTask.livello($0.element.priorita) ?? 4, $0.offset) < (PillolaTask.livello($1.element.priorita) ?? 4, $1.offset) }
            .map(\.element)
        }
        let voci: [VoceAggiungi]
        switch g {
        case .sessioni: voci = a.sessioni ?? []
        case .pagine: voci = a.pagine ?? []
        case .cartelle: voci = a.cartelle ?? []
        default: voci = a.repo ?? []
        }
        return voci.map { v in
            let sotto = [v.quando, v.dove].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · ")
            return RigaAggiungi(id: v.chiave, gruppo: g, nome: v.nome, sotto: sotto, qui: v.qui == true, altrove: v.in ?? [],
                                viva: v.viva == true)
        }
    }
}




struct FoglioAggiungi: View {
    let id: String
    var appenaNato = false

    var gruppo: String? = nil
    @Environment(Store.self) private var store
    @State private var cerca = ""
    @State private var scelte: Set<String> = []

    @State private var sposta: Set<String> = []
    @State private var solo: GruppoAggiungi?

    @State private var aperti: [GruppoAggiungi: Int] = [:]

    @State private var cartelleMac: [String] = []
    @State private var pronto = false
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    private let primeRighe = 6

    private var nome: String { dati.nomeProgetto(id) }

    private func passa(_ riga: RigaAggiungi) -> Bool {
        let q = ProgettiDati.chiaveRicerca(cerca.trimmingCharacters(in: .whitespaces))
        return q.isEmpty || ProgettiDati.chiaveRicerca(riga.nome + " " + riga.sotto).contains(q)
    }

    private func righe(_ g: GruppoAggiungi) -> [RigaAggiungi] {
        var r = dati.righeAggiungi(g)
        if g == .cartelle {
            r = cartelleMac.map { p in
                RigaAggiungi(id: "cartella:" + p, gruppo: .cartelle, nome: (p as NSString).lastPathComponent, sotto: p, qui: false,
                             altrove: [], viva: false)
            } + r.filter { x in !cartelleMac.contains { "cartella:" + $0 == x.id } }
        }
        return r.filter(passa)
    }


    private static func parole(_ s: String) -> Set<String> {
        Set(ProgettiDati.piega(s).split(whereSeparator: { !$0.isLetter && !$0.isNumber }).map(String.init).filter { $0.count >= 4 })
    }


    private static let tettoSimili = 8



    private var somigliano: [RigaAggiungi] {
        let delNome = Self.parole(nome)
        guard appenaNato, !delNome.isEmpty else { return [] }
        let conPunti = GruppoAggiungi.allCases.flatMap { dati.righeAggiungi($0) }.enumerated().compactMap { i, riga -> (Int, Int, RigaAggiungi)? in
            guard !riga.qui else { return nil }
            let comuni = delNome.intersection(Self.parole(riga.nome + " " + riga.sotto)).count
            return comuni > 0 ? (comuni, i, riga) : nil
        }
        return conPunti.sorted { ($0.0, -$0.1) > ($1.0, -$1.1) }.prefix(Self.tettoSimili).map(\.2)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {

            TitoloFoglioProgetto(id: id, titolo: appenaNato
                ? dati.t("aggiungi_titolo_nato", L.l("«{nome}» è nato · aggiungi le sue task, sessioni e pagine", "“{nome}” is created · add its tasks, sessions and pages"), ["nome": nome])
                : dati.t("aggiungi_titolo", L.l("Aggiungi a «{nome}»", "Add to “{nome}”"), ["nome": nome]))
            TextField(dati.t("aggiungi_cerca", L.l("Cerca una task, una sessione, una pagina, una cartella o un repo",
                                                   "Search for a task, a session, a page, a folder or a repo")), text: $cerca)
                .textFieldStyle(.roundedBorder)
            figuraGruppi
            contenuto
            fondo
        }
        .padding(20)
        .frame(width: 700)
        .task {
            guard !pronto else { return }
            pronto = true
            solo = gruppo.flatMap(GruppoAggiungi.init(rawValue:))
            if dati.aggiungiLetto?.per?.id != id || !store.modoIstantanea { await dati.caricaAggiungi(id, store) }

        }
    }




    private var figuraGruppi: some View {
        FilaACapo(spazio: 6, interlinea: 6) {
            ForEach(GruppoAggiungi.allCases) { g in
                let n = righe(g).filter { !$0.qui }.count
                let s = scelte.filter { gruppoDi($0) == g }.count
                Button {
                    solo = solo == g ? nil : g
                } label: {
                    HStack(spacing: 5) {
                        Text(g.nome).lineLimit(1)
                        Text("\(n)").fontWeight(.semibold).monospacedDigit()
                        if s > 0 {
                            Text("✓ \(s)").foregroundStyle(Color.accentColor).monospacedDigit()
                        }
                    }
                    .font(Testo.secondario)
                    .foregroundStyle(n == 0 && s == 0 ? Color.secondary : Color.primary)
                    .padding(.horizontal, 10).frame(height: 24)
                    .background(Capsule().fill(solo == g ? Color.accentColor.opacity(0.14) : Superficie.scheda))
                    .overlay(Capsule().strokeBorder(solo == g ? Color.accentColor.opacity(0.6) : Superficie.bordo))
                    .contentShape(Capsule())
                }
                .buttonStyle(.plain)
                .disabled(n == 0 && s == 0 && solo != g)
            }
        }
    }

    private func gruppoDi(_ chiave: String) -> GruppoAggiungi {
        chiave.hasPrefix("task:") ? .task : GruppoAggiungi.di(chiave)
    }

    @ViewBuilder private var contenuto: some View {
        if dati.aggiungiLetto == nil {
            HStack(spacing: 8) {
                if dati.aggiungiInLettura { ProgressView().controlSize(.small) }
                if let e = dati.aggiungiErrore { Text(e).font(Testo.secondario).foregroundStyle(.secondary) }
            }
            .frame(maxWidth: .infinity, minHeight: 120)
        } else {
            let gruppi = GruppoAggiungi.allCases.filter { solo == nil || solo == $0 }
            let vuoto = gruppi.allSatisfy { righe($0).isEmpty }
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    let simili = somigliano.filter(passa)
                    if !simili.isEmpty && solo == nil {
                        gruppoVista(titolo: dati.t("aggiungi_somiglia", L.l("Somigliano a «{nome}»", "Similar to “{nome}”"), ["nome": nome]),
                                    righe: simili, chiave: nil)
                    }
                    if vuoto {
                        Text(dati.t("aggiungi_vuoto", L.l("Niente da aggiungere con questo nome.", "Nothing to add with this name.")))
                            .font(Testo.secondario).foregroundStyle(.secondary)
                    }
                    ForEach(gruppi) { g in

                        let r = righe(g).filter { x in !simili.contains(x) || solo != nil }.sorted { !$0.qui && $1.qui }


                        let altre = solo == nil && righe(g).contains { simili.contains($0) }
                        if !r.isEmpty || g == .cartelle {
                            gruppoVista(titolo: dati.t("aggiungi_gruppo_conta", L.l("{nome} · {n}", "{nome} · {n}"),
                                                       ["nome": altre ? g.altre : g.nome, "n": "\(r.filter { !$0.qui }.count)"]),
                                        righe: r, chiave: g)
                        }
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .frame(minHeight: 260, maxHeight: 420)
        }
    }

    @ViewBuilder private func gruppoVista(titolo: String, righe r: [RigaAggiungi], chiave g: GruppoAggiungi?) -> some View {


        let limite = g.map { aperti[$0] ?? (!cerca.isEmpty || solo != nil ? 40 : primeRighe) } ?? r.count
        let tutte = r.count <= limite
        let vis = tutte ? r : Array(r.prefix(limite))
        VStack(alignment: .leading, spacing: 4) {
            Text(titolo).font(Testo.titoloGruppo)
            VStack(spacing: 0) {
                ForEach(Array(vis.enumerated()), id: \.element.id) { i, x in
                    if i > 0 { Divider() }
                    riga(x)
                }
                if g == .cartelle {
                    if !vis.isEmpty { Divider() }
                    Button(dati.t("aggiungi_scegli_cartella", L.l("Scegli una cartella sul Mac…", "Choose a folder on the Mac…"))) {
                        scegliCartella()
                    }
                    .buttonStyle(.link)
                    .font(Testo.secondario)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.horizontal, 10).padding(.vertical, 7)
                }
            }
            .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
            .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))
            if let g, !tutte {
                Button(dati.altre(r.count - limite)) {
                    aperti[g] = limite + 100
                }
                .buttonStyle(.link)
                .font(Testo.secondario)
            }
        }
    }

    private func riga(_ x: RigaAggiungi) -> some View {
        let scelta = Binding(get: { scelte.contains(x.id) }, set: { s in
            if s { scelte.insert(x.id) } else { scelte.remove(x.id) }
        })
        return HStack(alignment: .firstTextBaseline, spacing: 8) {
            Toggle(isOn: scelta) { EmptyView() }
                .toggleStyle(.checkbox)
                .labelsHidden()
                .disabled(x.qui)
            VStack(alignment: .leading, spacing: 2) {
                HStack(spacing: 6) {
                    if x.gruppo == .task { PillolaTask(id: String(x.id.dropFirst(5)), priorita: x.priorita, cambia: false) }
                    if x.viva { Circle().fill(ColoreProgetto.pallino("corso")).frame(width: 7, height: 7) }
                    Text(x.nome).font(Testo.corpo).lineLimit(1).truncationMode(.middle)
                }
                if !x.sotto.isEmpty {
                    Text(x.sotto).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle)
                }
            }
            Spacer(minLength: 8)
            if x.qui {
                Text(dati.t("aggiungi_gia_qui", L.l("già qui", "already here"))).font(Testo.secondario).foregroundStyle(.secondary)
            } else if !x.altrove.isEmpty {


                let altrove = x.altrove.map(\.nome).joined(separator: ", ")
                Text(dati.t("aggiungi_in", L.l("in «{nome}»", "in “{nome}”"), ["nome": altrove]))
                    .font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle)
                Picker("", selection: Binding(get: { sposta.contains(x.id) }, set: { s in
                    if s { sposta.insert(x.id) } else { sposta.remove(x.id) }
                    scelte.insert(x.id)
                })) {
                    Text(dati.t("aggiungi_anche_qui", L.l("Anche qui", "Also here"))).tag(false)
                    Text(dati.t("aggiungi_sposta_da", L.l("Sposta da «{nome}»", "Move from “{nome}”"), ["nome": altrove])).tag(true)
                }
                .pickerStyle(.menu)
                .labelsHidden()
                .controlSize(.small)
                .frame(width: 170)
            }
        }
        .padding(.horizontal, 10).padding(.vertical, 6)
        .contentShape(Rectangle())
        .onTapGesture { if !x.qui { scelta.wrappedValue.toggle() } }
    }

    private var fondo: some View {
        HStack {
            Spacer()
            if dati.inScrittura { ProgressView().controlSize(.small) }
            Button(appenaNato ? dati.t("aggiungi_dopo", L.l("Lo faccio dopo", "Later")) : dati.t("annulla_foglio", L.l("Annulla", "Cancel"))) {
                dati.foglio = nil
            }
            .keyboardShortcut(.cancelAction)

            Button(scelte.isEmpty ? dati.t("aggiungi", L.l("Aggiungi", "Add"))
                   : dati.t("aggiungi_conta", L.l("Aggiungi {n}", "Add {n}"), ["n": "\(scelte.count)"])) {
                let task = scelte.filter { $0.hasPrefix("task:") }.map { String($0.dropFirst(5)) }.sorted()
                let chiavi = scelte.filter { !$0.hasPrefix("task:") }.sorted()
                Task {
                    if await dati.aggiungi(task: task, chiavi: chiavi, sposta: sposta, a: id, nome: nome, store) { dati.foglio = nil }
                }
            }
            .buttonStyle(.borderedProminent)
            .keyboardShortcut(.defaultAction)
            .disabled(scelte.isEmpty || dati.inScrittura)
        }
    }


    private func scegliCartella() {
        let p = NSOpenPanel()
        p.canChooseDirectories = true
        p.canChooseFiles = false
        p.allowsMultipleSelection = false
        guard p.runModal() == .OK, let u = p.url else { return }
        if !cartelleMac.contains(u.path) { cartelleMac.insert(u.path, at: 0) }
        scelte.insert("cartella:" + u.path)
        solo = nil
    }
}




struct TaskSenzaProgettoVista: View {
    let sfuse: TaskSenzaProgetto
    @Environment(Store.self) private var store
    @State private var area: String?
    @State private var scelte: Set<String> = []
    @State private var tutte = false
    private var dati: ProgettiDati { ProgettiDati.condiviso }
    private let primeRighe = 12





    private static let toni: [Color] = [
        Color(red: 0.40, green: 0.30, blue: 0.20), Color(red: 0.50, green: 0.39, blue: 0.27), Color(red: 0.60, green: 0.49, blue: 0.36),
        Color(red: 0.69, green: 0.59, blue: 0.46), Color(red: 0.77, green: 0.69, blue: 0.57), Color(red: 0.84, green: 0.78, blue: 0.68),
    ]
    private static let grigio = Color(red: 0.78, green: 0.78, blue: 0.78)


    private func posto(_ a: String) -> Int? {
        guard !a.isEmpty, let i = (sfuse.per_area ?? []).filter({ !$0.area.isEmpty }).firstIndex(where: { $0.area == a }),
              i < Self.toni.count else { return nil }
        return i
    }

    private func tono(_ a: String) -> Color { posto(a).map { Self.toni[$0] } ?? Self.grigio }


    private func inchiostro(_ a: String) -> Color { (posto(a) ?? 9) < 3 ? .white : Color(red: 0.2, green: 0.17, blue: 0.13) }




    nonisolated static func larghezze(_ n: [Int], spazio: CGFloat, minimo: CGFloat) -> [CGFloat] {
        guard !n.isEmpty, spazio > 0 else { return n.map { _ in 0 } }
        if CGFloat(n.count) * minimo >= spazio { return n.map { _ in spazio / CGFloat(n.count) } }
        var fissi = Set<Int>()
        while true {
            let resto = spazio - CGFloat(fissi.count) * minimo
            let somma = n.indices.filter { !fissi.contains($0) }.reduce(0) { $0 + max(n[$1], 0) }
            let nuovi = n.indices.filter { !fissi.contains($0) && (somma == 0 || resto * CGFloat(max(n[$0], 0)) / CGFloat(somma) < minimo) }
            if nuovi.isEmpty || fissi.count + nuovi.count == n.count {
                if !nuovi.isEmpty { fissi.formUnion(nuovi) }
                let resto2 = spazio - CGFloat(fissi.count) * minimo
                let somma2 = n.indices.filter { !fissi.contains($0) }.reduce(0) { $0 + max(n[$1], 0) }
                return n.indices.map { i in
                    fissi.contains(i) ? (fissi.count == n.count ? spazio / CGFloat(n.count) : minimo)
                        : resto2 * CGFloat(max(n[i], 0)) / CGFloat(max(somma2, 1))
                }
            }
            fissi.formUnion(nuovi)
        }
    }

    private func nomeArea(_ p: TaskSenzaProgetto.PerArea) -> String {
        p.nome.isEmpty ? dati.t("task_sfuse_senza_area", L.l("senza area", "no area")) : p.nome
    }

    var body: some View {
        let per = sfuse.per_area ?? []

        let voci = (sfuse.voci ?? []).filter { v in area.map { (v.area ?? "") == $0 } ?? true }.enumerated().sorted {
            (PillolaTask.livello($0.element.priorita) ?? 4, $0.element.scadenza ?? "~", $0.offset)
                < (PillolaTask.livello($1.element.priorita) ?? 4, $1.element.scadenza ?? "~", $1.offset)
        }.map(\.element)
        let vis = tutte ? voci : Array(voci.prefix(primeRighe))
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text(dati.t("task_sfuse_titolo", L.l("Le task senza progetto, per area", "Tasks without a project, by area")))
                    .font(Testo.titoloGruppo)
                Text("\(sfuse.conta)").font(Testo.titoloGruppo).foregroundStyle(.secondary).monospacedDigit()
                if area != nil {
                    Button(dati.t("tutte_le_cose", L.l("Mostra tutte", "Show all"))) { area = nil }
                        .buttonStyle(.link).font(Testo.secondario)
                }
            }

            GeometryReader { g in


                let ww = Self.larghezze(per.map(\.n), spazio: g.size.width - CGFloat(max(per.count - 1, 0)) * 2, minimo: 24)
                HStack(spacing: 2) {
                    ForEach(Array(per.enumerated()), id: \.element.area) { i, p in
                        let w = ww[i]
                        Button {
                            area = area == p.area ? nil : p.area
                        } label: {
                            RoundedRectangle(cornerRadius: 3)
                                .fill(tono(p.area).opacity(area == nil || area == p.area ? 0.85 : 0.25))
                                .overlay(Text("\(p.n)").font(Testo.secondario.weight(.semibold)).foregroundStyle(inchiostro(p.area)))
                                .frame(width: w)
                        }
                        .buttonStyle(.plain)
                        .help(nomeArea(p))
                    }
                }
            }
            .frame(height: 20)
            FilaACapo(spazio: 14, interlinea: 4) {
                ForEach(per, id: \.area) { p in
                    Button {
                        area = area == p.area ? nil : p.area
                    } label: {
                        HStack(spacing: 5) {
                            RoundedRectangle(cornerRadius: 2).fill(tono(p.area)).frame(width: 10, height: 10)
                            Text("\(p.n)").fontWeight(.semibold).foregroundStyle(.primary)
                            Text(nomeArea(p)).foregroundStyle(area == p.area ? Color.primary : Color.secondary)
                        }
                    }
                    .buttonStyle(.plain)
                }
            }
            .font(Testo.secondario)
            VStack(spacing: 0) {
                ForEach(Array(vis.enumerated()), id: \.element.id) { i, v in
                    if i > 0 { Divider().padding(.leading, 32) }
                    riga(v)
                }
            }
            .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
            .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))
            if !tutte, voci.count > primeRighe {
                Button(dati.altre(voci.count - primeRighe)) { tutte = true }
                    .buttonStyle(.link).font(Testo.secondario)
            }
            if dati.scrivibile { gesti }
        }
    }

    private func riga(_ v: VoceTaskSfusa) -> some View {
        let scelta = Binding(get: { scelte.contains(v.id) }, set: { s in
            if s { scelte.insert(v.id) } else { scelte.remove(v.id) }
        })
        let sotto = [v.area_nome, v.stato?.nome, v.scadenza].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · ")
        return HStack(alignment: .firstTextBaseline, spacing: 8) {
            Toggle(isOn: scelta) { EmptyView() }.toggleStyle(.checkbox).labelsHidden()

            PillolaTask(id: v.id, priorita: v.priorita)
            VStack(alignment: .leading, spacing: 2) {
                Text(v.titolo).font(Testo.corpo).lineLimit(1).truncationMode(.tail)
                if !sotto.isEmpty { Text(sotto).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1) }
            }
            Spacer(minLength: 0)
        }
        .padding(.horizontal, 10).padding(.vertical, 6)
        .contentShape(Rectangle())
        .onTapGesture { scelta.wrappedValue.toggle() }
    }

    private var gesti: some View {
        let ids = (sfuse.voci ?? []).map(\.id).filter { scelte.contains($0) }
        return HStack(spacing: 10) {
            ScegliProgettoCerca(proposte: [], titolo: ids.isEmpty
                                ? dati.t("mettile_in_progetto", L.l("Mettile in un progetto", "Put them in a project"))
                                : dati.t("mettile_conta", L.l("Mettine {n} in un progetto", "Put {n} in a project"), ["n": "\(ids.count)"])) { p in
                Task {
                    if await dati.aggiungi(task: ids, chiavi: [], a: p.id, nome: p.nome, store) { scelte = [] }
                }
            }
            .disabled(ids.isEmpty || dati.inScrittura)
            Button(dati.t("nuovo_con_task", L.l("Nuovo progetto con queste task", "New project with these tasks"))) {
                dati.foglio = .nuovoNome("", task: ids)
            }
            .disabled(ids.isEmpty || dati.inScrittura)
        }
        .controlSize(.small)
    }
}



struct MettiInElenco: View {
    let id: String
    let nome: String
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        Button(dati.t("metti_in_elenco", L.l("Mettilo nell'elenco", "Show in the list"))) {
            Task { await dati.mettiInElenco(id, nome: nome, store) }
        }
        .controlSize(.small)
        .disabled(dati.inScrittura)
        .help(dati.t("metti_in_elenco_aiuto", L.l("Lo mostra fra i progetti dell'elenco. Si toglie con Annulla.",
                                                 "Shows it among the projects in the list. Undo takes it out again.")))
    }
}


struct FoglioRinomina: View {
    let id: String
    @Environment(Store.self) private var store
    @State private var nuovo = ""
    @State private var pronto = false
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    private var doppione: String? {
        let k = ProgettiDati.piega(nuovo)
        guard !k.isEmpty else { return nil }
        return dati.elenco?.nomi_progetti?.first { $0.id != id && ($0.piegato ?? ProgettiDati.piega($0.nome)) == k }?.nome
    }

    var body: some View {
        let vecchio = dati.nomeProgetto(id)
        VStack(alignment: .leading, spacing: 12) {
            TitoloFoglioProgetto(id: id, titolo: dati.t("rinomina_titolo", L.l("Rinomina «{nome}»", "Rename “{nome}”"), ["nome": vecchio]))
            VStack(alignment: .leading, spacing: 4) {
                Text(dati.t("rinomina_campo", L.l("Nome nuovo, con le tue parole", "New name, in your words")))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                TextField("", text: $nuovo).textFieldStyle(.roundedBorder)
                if let d = doppione {
                    Text(dati.t("doppione", L.l("C'è già «{nome}». È quello?", "“{nome}” already exists. Is it that one?"), ["nome": d]))
                        .font(Testo.secondario).foregroundStyle(ColoreProgetto.parola("attesa"))
                }
            }
            HStack {
                Spacer()
                if dati.inScrittura { ProgressView().controlSize(.small) }
                Button(dati.t("annulla_foglio", L.l("Annulla", "Cancel"))) { dati.foglio = nil }.keyboardShortcut(.cancelAction)
                Button(dati.t("rinomina_conferma", L.l("Rinomina", "Rename"))) {
                    Task { if await dati.rinomina(id, nome: nuovo, store) { dati.foglio = nil } }
                }
                .buttonStyle(.borderedProminent)
                .keyboardShortcut(.defaultAction)
                .disabled(nuovo.trimmingCharacters(in: .whitespaces).isEmpty || nuovo == vecchio || dati.inScrittura)
            }
        }
        .padding(20)
        .frame(width: 460)
        .onAppear {
            guard !pronto else { return }
            pronto = true
            nuovo = vecchio
        }
    }
}



struct FoglioSposta: View {
    let id: String
    @Environment(Store.self) private var store
    @State private var padre: ProgettoRif?
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let nome = dati.nomeProgetto(id)
        let attuale = dati.schede[id]?.testata?.padre ?? dati.riga(id)?.padre
        VStack(alignment: .leading, spacing: 12) {
            TitoloFoglioProgetto(id: id, titolo: dati.t("sposta_dentro_titolo", L.l("Sposta «{nome}» dentro un altro progetto",
                                                                                    "Move “{nome}” inside another project"), ["nome": nome]))
            HStack(spacing: 8) {
                ScegliProgettoCerca(proposte: [], titolo: padre?.nome, tranne: id) { p in padre = p }
                if let a = attuale {
                    Button(dati.t("sposta_fuori", L.l("Togli dal progetto «{padre}»", "Take out of “{padre}”"), ["padre": a.nome])) {
                        Task { if await dati.togliDalPadre(id, nome: nome, store) { dati.foglio = nil } }
                    }
                    .buttonStyle(.link)
                    .font(Testo.secondario)
                }
            }
            HStack {
                Spacer()
                if dati.inScrittura { ProgressView().controlSize(.small) }
                Button(dati.t("annulla_foglio", L.l("Annulla", "Cancel"))) { dati.foglio = nil }.keyboardShortcut(.cancelAction)
                Button(dati.t("sposta_conferma", L.l("Sposta", "Move"))) {
                    guard let p = padre else { return }
                    Task { if await dati.spostaDentro(id, nome: nome, in: p, store) { dati.foglio = nil } }
                }
                .buttonStyle(.borderedProminent)
                .keyboardShortcut(.defaultAction)
                .disabled(padre == nil || padre?.id == attuale?.id || dati.inScrittura)
            }
        }
        .padding(20)
        .frame(width: 480)
    }
}
