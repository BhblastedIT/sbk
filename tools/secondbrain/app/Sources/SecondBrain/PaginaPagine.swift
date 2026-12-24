import AppKit
import SwiftUI
import WebKit











struct PaginaPagine: View {
    let stato: Stato
    @Environment(Store.self) private var store

    var body: some View {
        VStack(spacing: 0) {
            if store.haFasce {
                Fasce(stato: stato)
                    .padding(.horizontal, Spazio.margine)
                    .padding(.vertical, Spazio.interno)
                Divider()
            }


            TitoloPagina(titolo: store.pagine?.t("titolo") ?? L.l("Pagine", "Pages"),
                         sottotitolo: store.pagine?.testi["sottotitolo"] ?? "")
                .padding(.horizontal, MisurePagine.testaLati)
                .padding(.top, MisurePagine.testaSopra)
                .padding(.bottom, Spazio.interno)
            Divider()
            if let p = store.pagine {
                HStack(spacing: 0) {
                    ColonnaPagine(pagine: p)
                        .frame(width: 340)
                    Divider()
                    LettoreAccanto(pagine: p)
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                }
            } else if let e = store.errorePagine {
                Text(e).foregroundStyle(.secondary).frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
            }
        }



        .task { if !store.modoIstantanea { await store.apriPagine() } }
    }
}



struct Pagine: Codable, Hashable {
    let ok: Bool
    let verdetto: String
    let spiegazione: String
    let letto: String
    let pagine: [PaginaArtifact]
    let account: [AccountPagine]
    let errori: [String]
    let testi: [String: String]

    let cartella: String?
    let registro: String?


    let organizzazioni: [OrgPagine]?
    let tag_noti: [TagNoto]?
    let nascoste: Int?
    let esito: EsitoGestoPagina?

    let ferme: FermePagine?




    func t(_ chiave: String, _ valori: [String: String] = [:]) -> String {
        var testo = testi[chiave] ?? TestiMancanti.manca(chiave)
        for (k, v) in valori { testo = testo.replacingOccurrences(of: "{\(k)}", with: v) }
        return testo
    }
}

struct PaginaArtifact: Codable, Hashable, Identifiable {
    let id: String
    let url: String
    let titolo: String
    let contesto: String
    let descrizione: String
    let quando: String
    let gruppo_data: String
    let ordine_data: Int
    let account: String
    let email: String
    let frase_account: String
    let principale: Bool
    let certezza: String
    let frase_certezza: String
    let come: String
    let copia: String?
    let frase_copia: String
    let versioni: Int

    let raccolta: String?
    let giusta: Bool?

    let progetto: String?
    let prova: Bool?

    let dove: String?

    let riga: String?
    let testa: String?
    let copia_vecchia: Bool?
    let solo_online: String?

    let famiglia: String?
    let capofamiglia: Bool?
    let versioni_famiglia: [VersioneFamiglia]?


    let organizzazione: String?
    let nome_organizzazione: String?
    let progetto_posto: String?
    let nome_progetto: String?
    let posto_da: String?
    let posto_frase: String?
    let gruppo_tempo: String?
    let ordine_tempo: Int?
    let riga_con_posto: String?
    let frase_come: String?
    let fissata: Bool?
    let nascosta: Bool?
    let tag: [String]?


    let chiusa: Bool?
    let chiusa_perche: String?
    let nessun_progetto: Bool?
    let proposta: PropostaPagina?
}


struct PropostaPagina: Codable, Hashable {
    let verso: String
    let perche: String?
    let fonte: String?
}




struct FermePagine: Codable, Hashable {
    let soglia_giorni: Int
    let denominatore: Int
    let conti: [String: Int]
    let per_pagina: [String: FermaPagina]
}

struct FermaPagina: Codable, Hashable {
    let parte: String
    let riga: String
    let giorni: Int?
}




@MainActor @Observable
final class FermeDiPagine {
    static let condivise = FermeDiPagine()
    var ultime: FermePagine?
    var inLettura = false
    var nonLette = false
}

extension Store {


    func caricaFerme() async {
        let f = FermeDiPagine.condivise
        guard !f.inLettura else { return }
        f.inLettura = true
        f.nonLette = false
        defer { f.inLettura = false }
        let r = await motore.chiedi(["pagine-gesto", "ferme"], scadenza: 90)
        if r.rifiutataNelBanco { return }
        guard let nuove = try? JSONDecoder().decode(Pagine.self, from: r.dati), nuove.ok, let fe = nuove.ferme else {
            f.nonLette = true
            return
        }
        f.ultime = fe
        pagine = nuove
        if let aperta = paginaAperta { paginaAperta = nuove.pagine.first { $0.id == aperta.id } ?? aperta }
    }
}

extension Pagine {

    @MainActor var fermeAVista: FermePagine? { ferme ?? FermeDiPagine.condivise.ultime }


    @MainActor func ferma(_ p: PaginaArtifact) -> FermaPagina? {
        guard p.chiusa != true, p.nessun_progetto != true else { return nil }
        return fermeAVista?.per_pagina[p.id]
    }
}


struct OrgPagine: Codable, Hashable, Identifiable {
    let id: String
    let nome: String
    let pagine: Int
    let progetti: [ProgettoPagine]
}

struct ProgettoPagine: Codable, Hashable, Identifiable {
    let id: String
    let nome: String
    let pagine: Int
}


struct TagNoto: Codable, Hashable, Identifiable {
    let nome: String
    let pagine: Int
    var id: String { nome }
}


struct EsitoGestoPagina: Codable, Hashable {
    let ok: Bool
    let gesto: String
    let id: String
    let frase: String
}


struct VersioneFamiglia: Codable, Hashable, Identifiable {
    let id: String
    let url: String
    let titolo: String
    let quando: String
    let account: String
    let principale: Bool
    let copia: String?
    let frase: String
}

struct AccountPagine: Codable, Hashable, Identifiable {
    let id: String
    let titolo: String
    let email: String
    let pagine: Int
}

enum VistaPagine: String, CaseIterable, Identifiable {
    case data, progetto, account
    var id: String { rawValue }
}





enum VoceElenco: Identifiable {
    case progetto(id: String, titolo: String, conto: Int)
    case pagina(PaginaArtifact, rientrata: Bool)

    var id: String {
        switch self {
        case .progetto(let id, _, _): "progetto|\(id)"
        case .pagina(let p, _): p.id
        }
    }
}



struct SezionePagine: Identifiable {
    let id: String
    let titolo: String
    let conto: Int
    let voci: [VoceElenco]
    let richiudibile: Bool
}

struct ColonnaPagine: View {
    let pagine: Pagine
    @Environment(Store.self) private var store
    @FocusState private var elencoAttivo: Bool
    @State private var nomeTag = ""

    var body: some View {
        @Bindable var store = store
        let righe = Self.righe(pagine, store: store)
        VStack(alignment: .leading, spacing: 0) {
            VStack(alignment: .leading, spacing: 10) {


                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Text(contoConLaParola(righe.count))
                        .font(Testo.secondario).foregroundStyle(.secondary).monospacedDigit()
                        .help(pagine.spiegazione)
                    Spacer(minLength: 0)
                    if store.pagineInLettura {
                        ProgressView().controlSize(.small)
                    }
                    Button {
                        Task { await store.caricaPagine(rileggi: true) }
                    } label: {
                        Image(systemName: Simbolo.aggiorna)
                    }
                    .buttonStyle(.borderless)
                    .disabled(store.pagineInLettura || store.modoIstantanea)
                    .help([pagine.t("aiuto_rileggi"), pagine.letto].filter { !$0.isEmpty }.joined(separator: " "))
                }
                TextField(pagine.t("cerca"), text: $store.cercaPagine)
                    .textFieldStyle(.roundedBorder)



                filaTag


                ViewThatFits(in: .horizontal) {
                    HStack(spacing: Spazio.fratelli) {
                        menuVista
                        Spacer(minLength: 0)
                        casellaProve.fixedSize()
                    }
                    VStack(alignment: .leading, spacing: 6) {
                        menuVista
                        casellaProve.fixedSize()
                    }
                }
                .font(Testo.secondario)

                if let t = store.tagPagine {
                    Button {
                        store.tagPagine = nil
                    } label: {
                        HStack(spacing: 4) {
                            Text(pagine.t("solo_filtro", ["nome": t])).lineLimit(1).truncationMode(.middle)
                            Image(systemName: "xmark.circle.fill").foregroundStyle(.secondary)
                        }
                        .font(Testo.secondario)
                        .padding(.horizontal, 8)
                        .padding(.vertical, 3)
                        .background(Superficie.riquadro, in: Capsule())
                    }
                    .buttonStyle(.plain)
                    .help(pagine.t("aiuto_solo_filtro"))
                }
            }
            .padding(.horizontal, 14)
            .padding(.top, 14)
            .padding(.bottom, 10)
            if store.pagineNonRilette {
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Image(systemName: Simbolo.attenzione).foregroundStyle(Salute.attenzione.colore)
                    Text(store.oraPagine.map { pagine.t("errore_rilettura", ["ora": $0]) }
                         ?? pagine.t("errore_rilettura_senza_ora"))
                        .fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: 0)
                    Button(pagine.t("riprova")) { Task { await store.caricaPagine() } }
                        .buttonStyle(.link)
                }
                .font(Testo.secondario)
                .padding(.horizontal, 14)
                .padding(.bottom, 8)
            }
            if let e = store.esitoPagine {
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Image(systemName: Simbolo.attenzione).foregroundStyle(Salute.attenzione.colore)
                    Text(e).fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: 0)
                }
                .font(Testo.secondario)
                .padding(.horizontal, 14)
                .padding(.bottom, 8)
            }
            Divider()


            if pagine.pagine.isEmpty {
                RigaVuotaPagine(testo: pagine.t("nessuna_qui"), simbolo: "tray")
                    .padding(14)
                    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            } else if righe.isEmpty {
                VStack(alignment: .leading, spacing: 8) {


                    if store.filtroPagine == "ferme" && store.cercaPagine.isEmpty {
                        let f = FermeDiPagine.condivise
                        if f.inLettura {
                            RigaVuotaPagine(testo: pagine.t("ferme_in_lettura"), simbolo: "hourglass")
                        } else if f.nonLette && pagine.fermeAVista == nil {
                            RigaVuotaPagine(testo: pagine.t("ferme_non_lette"), simbolo: Simbolo.attenzione)
                            Button(pagine.t("riprova")) { Task { await store.caricaFerme() } }
                                .buttonStyle(.link).font(Testo.secondario)
                        } else {
                            RigaVuotaPagine(testo: pagine.t("nessuna_ferma"), simbolo: "checkmark.circle")
                        }
                    } else {
                        RigaVuotaPagine(testo: pagine.t("nessuna_trovata"), simbolo: "magnifyingglass")
                    }
                    if store.filtroPagine != nil || store.nascondiProve || store.tagPagine != nil {
                        Button(pagine.t("tutte")) {
                            store.filtroPagine = nil
                            store.nascondiProve = false
                            store.tagPagine = nil
                        }
                        .buttonStyle(.link)
                        .font(Testo.secondario)
                    }
                }
                .padding(14)
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            } else {
                List(selection: $store.paginaScelta) {
                    ForEach(Self.sezioni(righe, pagine: pagine, vista: store.vistaPagine,
                                         ferme: store.filtroPagine == "ferme")) { s in
                        if s.richiudibile {
                            Section(isExpanded: Binding(
                                get: { !store.organizzazioniChiuse.contains(s.id) },
                                set: { aperta in
                                    if aperta { store.organizzazioniChiuse.remove(s.id) }
                                    else { store.organizzazioniChiuse.insert(s.id) }
                                })) {
                                voci(s)
                            } header: {


                                let chiusa = store.organizzazioniChiuse.contains(s.id)
                                IntestazioneSezionePagine(titolo: s.titolo, conto: s.conto,
                                                          stato: chiusa ? pagine.t("org_chiusa") : nil)
                                    .contentShape(Rectangle())
                                    .onTapGesture {
                                        if chiusa { store.organizzazioniChiuse.remove(s.id) }
                                        else { store.organizzazioniChiuse.insert(s.id) }
                                    }
                                    .help(chiusa ? pagine.t("aiuto_org_chiusa") : "")
                            }
                        } else {
                            Section {
                                voci(s)
                            } header: {
                                IntestazioneSezionePagine(titolo: s.titolo, conto: s.conto)
                            }
                        }
                    }
                }
                .listStyle(.inset)
                .focused($elencoAttivo)

                .onCopyCommand {
                    guard let p = store.paginaAperta, let u = URL(string: p.url) else { return [] }
                    return [NSItemProvider(object: u.absoluteString as NSString)]
                }
            }
            Divider()
            PiedeBiblioteca(pagine: pagine, righe: Self.righe(pagine, store: store, senzaFiltro: true))
        }
        .onAppear {
            store.leggiScelteVistaPagine()

            let ora = Self.righe(pagine, store: store)
            if store.paginaScelta == nil || !ora.contains(where: { $0.id == store.paginaScelta }) {
                store.paginaScelta = store.paginaAperta.map { $0.famiglia?.isEmpty == false ? $0.famiglia! : $0.id }
                    ?? Self.sezioni(ora, pagine: pagine, vista: store.vistaPagine).first?.voci
                        .compactMap { if case .pagina(let p, _) = $0 { p.id } else { nil } }.first
            }
            store.apriScelta(store.paginaScelta)
            store.chiediTutteLeAnteprime()
            elencoAttivo = true
        }
        .onChange(of: store.paginaScelta) { _, nuova in store.apriScelta(nuova) }
        .onChange(of: store.vistaPagine) { store.ricordaScelteVistaPagine() }
        .onChange(of: store.nascondiProve) { store.ricordaScelteVistaPagine() }
        .onChange(of: store.filtroPagine) { store.ricordaScelteVistaPagine() }

        .task(id: store.filtroPagine) {
            if store.filtroPagine == "ferme", !store.modoIstantanea { await store.caricaFerme() }
        }
        .onChange(of: store.tagPagine) { store.ricordaScelteVistaPagine() }
        .onChange(of: store.organizzazioniChiuse) { store.ricordaScelteVistaPagine() }
        .alert(pagine.t("nome_tag"), isPresented: Binding(get: { store.tagNuovoPer != nil },
                                                           set: { if !$0 { store.tagNuovoPer = nil } })) {
            TextField(pagine.t("nome_tag"), text: $nomeTag)
            Button(pagine.t("aggiungi")) {
                let nome = nomeTag
                if let id = store.tagNuovoPer { Task { await store.gestoPagina("tag", id, nome) } }
                nomeTag = ""
            }
            Button(pagine.t("annulla"), role: .cancel) { nomeTag = "" }
        } message: {
            Text(pagine.t("aiuto_menu_tag"))
        }
    }

    private var menuVista: some View {
        @Bindable var store = store
        return Picker(pagine.t("raggruppa"), selection: $store.vistaPagine) {
            Text(pagine.t("per_progetto")).tag(VistaPagine.progetto)
            Text(pagine.t("per_data")).tag(VistaPagine.data)
            Text(pagine.t("per_account")).tag(VistaPagine.account)
        }
        .pickerStyle(.menu)
        .labelsHidden()
        .fixedSize()
        .help(pagine.t(pagine.organizzazioni == nil ? "aiuto_vista" : "aiuto_vista_posto"))
    }



    @ViewBuilder private var filaTag: some View {
        if let noti = pagine.tag_noti, !noti.isEmpty {
            FilaACapo(spazio: 6, interlinea: 6) {
                tastoTag(pagine.t("tutti_i_tag"), nil, aiuto: pagine.t("aiuto_menu_tag"))
                ForEach(noti) { t in tastoTag(t.nome, t.nome, aiuto: t.nome) }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }




    private func tastoTag(_ testo: String, _ valore: String?, aiuto: String) -> some View {
        let scelto = valore.map { v in store.tagPagine?.caseInsensitiveCompare(v) == .orderedSame } ?? (store.tagPagine == nil)
        return Button {
            store.tagPagine = scelto ? nil : valore
        } label: {
            Text(testo)
                .font(Testo.distintivo)
                .lineLimit(1)
                .truncationMode(.tail)
                .frame(maxWidth: 150)
                .padding(.horizontal, MisurePagine.tagLati)
                .padding(.vertical, MisurePagine.tagSopra)

                .background(scelto ? Superficie.selezione : Superficie.riquadro, in: Capsule())
                .foregroundStyle(scelto ? Color.primary : Color.secondary)
                .contentShape(Capsule())
        }
        .buttonStyle(.plain)
        .help(aiuto)
        .accessibilityAddTraits(scelto ? [.isButton, .isSelected] : .isButton)
    }



    private func contoConLaParola(_ n: Int) -> String {
        guard let t = pagine.testi[n == 1 ? "conto_1" : "conto"] else { return "\(n)" }
        return t.replacingOccurrences(of: "{n}", with: "\(n)")
    }

    private var casellaProve: some View {
        @Bindable var store = store
        return Toggle(pagine.t("nascondi_prove"), isOn: $store.nascondiProve)
            .toggleStyle(.checkbox)
            .help(pagine.t("aiuto_prove"))
    }

    @ViewBuilder
    private func voci(_ s: SezionePagine) -> some View {
        ForEach(s.voci) { v in
            switch v {
            case .progetto(_, let titolo, let conto):
                HStack(spacing: 6) {
                    Text(titolo).font(Testo.distintivo)
                    Text("\(conto)").font(Testo.minimo).foregroundStyle(.secondary).monospacedDigit()
                    Spacer(minLength: 0)
                }
                .padding(.top, 4)
                .selectionDisabled()
            case .pagina(let p, let rientrata):
                RigaBiblioteca(pagine: pagine, pagina: p)
                    .padding(.leading, rientrata ? 12 : 0)
                    .tag(p.id)
            }
        }
    }




    static func righe(_ p: Pagine, store: Store, senzaFiltro: Bool = false) -> [PaginaArtifact] {
        let q = store.cercaPagine.trimmingCharacters(in: .whitespaces)
        return p.pagine.filter { r in
            guard r.capofamiglia != false else { return false }
            if store.nascondiProve && r.prova == true && q.isEmpty { return false }
            let soloNascoste = !senzaFiltro && store.filtroPagine == "nascoste"
            if r.nascosta == true && q.isEmpty && !soloNascoste { return false }
            if !senzaFiltro {
                switch store.filtroPagine {
                case "altri": if r.account.isEmpty || r.principale { return false }
                case "ignoti": if !r.account.isEmpty { return false }
                case "nascoste": if r.nascosta != true { return false }
                case "ferme": if p.ferma(r) == nil { return false }
                default: break
                }
                if let t = store.tagPagine,
                   !(r.tag ?? []).contains(where: { $0.caseInsensitiveCompare(t) == .orderedSame }) { return false }
            }
            guard !q.isEmpty else { return true }
            let testi = [r.titolo, r.contesto, r.email, r.descrizione, r.account, r.riga ?? "",
                         r.nome_organizzazione ?? "", r.nome_progetto ?? ""]
                + (r.tag ?? []) + (r.versioni_famiglia ?? []).map(\.titolo)
            return testi.contains { $0.range(of: q, options: [.caseInsensitive, .diacriticInsensitive]) != nil }
        }
    }


    static func sezioni(_ voci: [PaginaArtifact], pagine: Pagine, vista: VistaPagine,
                        ferme: Bool = false) -> [SezionePagine] {

        if ferme {
            return [("senza", "parte_senza"), ("progetto_fermo", "parte_fermo")].compactMap { parte, titolo in
                let g = voci.filter { pagine.ferma($0)?.parte == parte }
                return g.isEmpty ? nil : SezionePagine(id: "ferme|\(parte)", titolo: pagine.t(titolo), conto: g.count,
                                                       voci: g.map { .pagina($0, rientrata: false) }, richiudibile: false)
            }
        }
        let fissate = voci.filter { $0.fissata == true }
        let resto = voci.filter { $0.fissata != true }
        var out: [SezionePagine] = []
        if !fissate.isEmpty {
            out.append(SezionePagine(id: "fissate", titolo: pagine.t("fissate"), conto: fissate.count,
                                     voci: fissate.map { .pagina($0, rientrata: false) }, richiudibile: false))
        }
        if vista == .progetto, let orgs = pagine.organizzazioni, resto.contains(where: { $0.organizzazione != nil }) {
            out += perOrganizzazione(resto, orgs: orgs, pagine: pagine)
            return out
        }
        out += gruppi(resto, pagine: pagine, vista: vista).map { titolo, g in
            SezionePagine(id: "g|\(titolo)", titolo: titolo, conto: g.count,
                          voci: g.map { .pagina($0, rientrata: false) }, richiudibile: false)
        }
        return out
    }



    static func perOrganizzazione(_ voci: [PaginaArtifact], orgs: [OrgPagine], pagine: Pagine) -> [SezionePagine] {
        var out: [SezionePagine] = []
        var messe = Set<String>()
        for o in orgs {
            let diOrg = voci.filter { $0.organizzazione == o.id }
            guard !diOrg.isEmpty else { continue }
            var elenco: [VoceElenco] = []
            var progettiNoti = o.progetti.map(\.id)

            for p in diOrg where !progettiNoti.contains(p.progetto_posto ?? "") {
                progettiNoti.append(p.progetto_posto ?? "")
            }


            let progettiAVista = progettiNoti.filter { pid in diOrg.contains { ($0.progetto_posto ?? "") == pid } }
            var titolo = o.nome
            if progettiAVista.count == 1, let pid = progettiAVista.first, !pid.isEmpty {
                let nome = o.progetti.first { $0.id == pid }?.nome ?? diOrg.first?.nome_progetto ?? pid
                titolo = "\(o.nome) › \(nome)"
                elenco = diOrg.map { .pagina($0, rientrata: false) }
                diOrg.forEach { messe.insert($0.id) }
                out.append(SezionePagine(id: o.id, titolo: titolo, conto: diOrg.count, voci: elenco, richiudibile: true))
                continue
            }
            for pid in progettiNoti {
                let g = diOrg.filter { ($0.progetto_posto ?? "") == pid }
                guard !g.isEmpty else { continue }
                if g.count > 1 {
                    let nome = o.progetti.first { $0.id == pid }?.nome ?? g.first?.nome_progetto ?? pid
                    elenco.append(.progetto(id: "\(o.id)/\(pid)", titolo: nome, conto: g.count))
                    elenco += g.map { .pagina($0, rientrata: true) }
                } else {
                    elenco += g.map { .pagina($0, rientrata: false) }
                }
            }
            diOrg.forEach { messe.insert($0.id) }
            out.append(SezionePagine(id: o.id, titolo: o.nome, conto: diOrg.count, voci: elenco, richiudibile: true))
        }
        let senza = voci.filter { !messe.contains($0.id) }
        if !senza.isEmpty {
            out.append(SezionePagine(id: "senza-progetto", titolo: pagine.t("senza_progetto"), conto: senza.count,
                                     voci: senza.map { .pagina($0, rientrata: false) }, richiudibile: false))
        }
        return out
    }

    static func gruppi(_ voci: [PaginaArtifact], pagine: Pagine, vista: VistaPagine) -> [(String, [PaginaArtifact])] {
        switch vista {
        case .data:

            let ordine = Set(voci.map { $0.ordine_tempo ?? $0.ordine_data }).sorted()
            return ordine.map { o in
                let g = voci.filter { ($0.ordine_tempo ?? $0.ordine_data) == o }
                return (g.first.map { $0.gruppo_tempo ?? $0.gruppo_data } ?? "", g)
            }
        case .progetto:

            var gruppi: [String: [PaginaArtifact]] = [:]
            for v in voci { gruppi[v.progetto ?? "", default: []].append(v) }
            return gruppi.sorted { a, b in
                if a.key.isEmpty != b.key.isEmpty { return !a.key.isEmpty }
                return (a.value.map(\.quando).max() ?? "") > (b.value.map(\.quando).max() ?? "")
            }
            .map { ($0.key.isEmpty ? pagine.t("senza_progetto") : $0.key, $0.value) }
        case .account:
            return pagine.account.compactMap { a in
                let g = voci.filter { $0.account == a.id }
                return g.isEmpty ? nil : (a.titolo, g)
            }
        }
    }
}




struct IntestazioneSezionePagine: View {
    let titolo: String
    let conto: Int

    var stato: String? = nil

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 6) {


            Text(titolo).lineLimit(2).fixedSize(horizontal: false, vertical: true)
            Text("\(conto)").foregroundStyle(.secondary).monospacedDigit().fontWeight(.regular)
            if let stato {
                Text(stato).foregroundStyle(.secondary).fontWeight(.regular)
            }
        }
    }
}







struct RigaPiccolaPagina: View {
    let resto: String
    let coda: String?

    var body: some View {
        if let ultimo = resto.range(of: " · ", options: .backwards) {
            let posto = String(resto[..<ultimo.lowerBound])
            let fine = String(resto[ultimo.lowerBound...])


            ViewThatFits(in: .horizontal) {
                HStack(spacing: 0) {
                    Self.posto(posto)
                    Text(fine).lineLimit(1).fixedSize()
                    if let coda { Text(" · " + coda).lineLimit(1).fixedSize() }
                }
                HStack(spacing: 0) {
                    Self.posto(posto)
                    Text(fine).lineLimit(1).fixedSize()
                }
                Text(String(fine.dropFirst(3))).lineLimit(1)
            }
        } else {
            HStack(spacing: 0) {
                Text(resto).lineLimit(1).truncationMode(.middle)
                if let coda { Text(" · " + coda).lineLimit(1).layoutPriority(1) }
            }
        }
    }


    @ViewBuilder static func posto(_ p: String) -> some View {
        if p.count > 4 {
            let minimo = quattroLettere(p)
            Text(p).lineLimit(1).truncationMode(.tail).frame(minWidth: minimo, idealWidth: minimo, alignment: .leading)
        } else {
            Text(p).lineLimit(1).fixedSize()
        }
    }


    static func quattroLettere(_ p: String) -> CGFloat {
        let f = NSFont.preferredFont(forTextStyle: .caption1)
        return ceil((String(p.prefix(4)) + "…" as NSString).size(withAttributes: [.font: f]).width) + 1
    }
}





struct RigaBiblioteca: View {
    let pagine: Pagine
    let pagina: PaginaArtifact
    @Environment(Store.self) private var store
    @State private var sopra = false
    @State private var copiato = false

    var body: some View {
        let piccola = store.vistaPagine == .progetto
            ? (pagina.riga ?? pagina.contesto) : (pagina.riga_con_posto ?? pagina.riga ?? pagina.contesto)
        let tag = pagina.tag ?? []

        AltezzaSenzaBarra {
        HStack(alignment: .top, spacing: 10) {
            Anteprima(pagina: pagina)
                .frame(width: 64, height: 40)
                .padding(.top, 2)
            VStack(alignment: .leading, spacing: 2) {





                Text(pagina.titolo).font(Testo.nome).lineLimit(2)
                    .fixedSize(horizontal: false, vertical: true)
                if !pagina.descrizione.isEmpty {
                    Text(pagina.descrizione)
                        .font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)
                        .help(pagina.descrizione)
                }
                HStack(spacing: 6) {



                    let coda = pagina.dove ?? ""
                    let conCoda = !coda.isEmpty && piccola.hasSuffix(" · " + coda)
                    let resto = conCoda ? String(piccola.dropLast(coda.count + 3)) : piccola





                    RigaPiccolaPagina(resto: resto, coda: conCoda ? coda : nil)
                    .font(Testo.minimo).foregroundStyle(.secondary)
                    .help(piccola)


                    if pagina.nascosta == true && store.filtroPagine != "nascoste" {
                        Text(pagine.t("nascosta_riga"))
                            .font(Testo.minimo).foregroundStyle(.secondary).lineLimit(1)
                            .padding(.horizontal, 6)
                            .padding(.vertical, 1)
                            .overlay(Capsule().stroke(Superficie.separatore))
                            .layoutPriority(1)
                    }
                }


                if store.filtroPagine == "ferme", let f = pagine.ferma(pagina), !f.riga.isEmpty {
                    Text(f.riga)
                        .font(Testo.minimo).foregroundStyle(.secondary).lineLimit(1).truncationMode(.tail)
                        .help(f.riga)
                }
                if pagina.chiusa == true || pagina.nessun_progetto == true {
                    Text(pagine.t(pagina.chiusa == true ? "chiusa_riga" : "senza_apposta_riga"))
                        .font(Testo.minimo).foregroundStyle(.secondary).lineLimit(1)
                        .padding(.horizontal, 6)
                        .padding(.vertical, 1)
                        .overlay(Capsule().stroke(Superficie.separatore))
                        .help([pagina.chiusa_perche ?? "", pagine.t("aiuto_chiusa")].filter { !$0.isEmpty }
                            .joined(separator: ". "))
                }


                if !tag.isEmpty {
                    HStack(spacing: 6) {
                        ForEach(tag.prefix(2), id: \.self) { t in
                            Text(t)
                                .font(Testo.minimo)
                                .lineLimit(1)
                                .truncationMode(.tail)
                                .padding(.horizontal, 6)
                                .padding(.vertical, 1)
                                .background(Superficie.riquadro, in: Capsule())
                                .help(t)
                        }
                        if tag.count > 2 {
                            Text("+\(tag.count - 2)").font(Testo.minimo).foregroundStyle(.secondary)
                                .fixedSize()
                                .help(tag.dropFirst(2).joined(separator: ", "))
                        }
                    }
                    .padding(.top, 2)
                }
            }
            Spacer(minLength: 0)
            if sopra || copiato {
                Button {
                    copiaLink(pagina)
                    copiato = true
                    Task {
                        try? await Task.sleep(nanoseconds: 1_800_000_000)
                        copiato = false
                    }
                } label: {
                    Image(systemName: copiato ? "checkmark" : "link")
                }
                .buttonStyle(.borderless)
                .help(copiato ? pagine.t("copiato") : pagine.t("aiuto_copia_link"))
            }
        }
        }
        .padding(.vertical, 6)
        .contentShape(Rectangle())
        .onHover { sopra = $0 }



        .help([pagina.posto_frase ?? "",
               [pagina.frase_account, pagina.frase_certezza].filter { !$0.isEmpty }.joined(separator: ". ")]
              .filter { !$0.isEmpty }.joined(separator: " "))
        .contextMenu { MenuPagina(pagine: pagine, pagina: pagina) }
    }
}






struct AltezzaSenzaBarra: Layout {
    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        guard let v = subviews.first else { return .zero }
        let s = v.sizeThatFits(proposal)
        guard let w = proposal.width, w.isFinite, w > 0 else { return s }
        let barra = NSScroller.scrollerWidth(for: .regular, scrollerStyle: .legacy) + 4
        let stretta = v.sizeThatFits(ProposedViewSize(width: max(0, w - barra), height: proposal.height))
        return CGSize(width: s.width, height: max(s.height, stretta.height))
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        subviews.first?.place(at: bounds.origin, anchor: .topLeading,
                              proposal: ProposedViewSize(width: bounds.width, height: nil))
    }
}


struct MenuPagina: View {
    let pagine: Pagine
    let pagina: PaginaArtifact
    @Environment(Store.self) private var store

    var body: some View {
        Button(pagine.t("apri_online")) { apriOnline(pagina) }
        Button(pagine.t("copia_link")) { copiaLink(pagina) }
        if let c = pagina.copia {
            Button(pagine.t("mostra_finder")) {
                NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: c)])
            }
        }
        if let vers = pagina.versioni_famiglia, vers.count > 1 {
            Menu(pagine.t("versioni")) {
                ForEach(vers) { v in
                    Button(v.frase) {
                        store.paginaScelta = pagina.id
                        store.apriVersione(v.id)
                    }
                }
            }
        }
        if pagine.organizzazioni != nil {
            Divider()
            let fissata = pagina.fissata == true
            Button(pagine.t(fissata ? "sfissa" : "fissa")) {
                Task { await store.gestoPagina(fissata ? "sfissa" : "fissa", pagina.id) }
            }
            Menu(pagine.t("tag")) {
                let suoi = pagina.tag ?? []
                ForEach(pagine.tag_noti ?? []) { t in
                    let ha = suoi.contains { $0.caseInsensitiveCompare(t.nome) == .orderedSame }
                    Button {
                        Task { await store.gestoPagina(ha ? "togli-tag" : "tag", pagina.id, t.nome) }
                    } label: {
                        if ha { Label(t.nome, systemImage: "checkmark") } else { Text(t.nome) }
                    }
                }

                ForEach(suoi.filter { s in !(pagine.tag_noti ?? []).contains { $0.nome.caseInsensitiveCompare(s) == .orderedSame } },
                        id: \.self) { s in
                    Button {
                        Task { await store.gestoPagina("togli-tag", pagina.id, s) }
                    } label: {
                        Label(s, systemImage: "checkmark")
                    }
                }
                if !(pagine.tag_noti ?? []).isEmpty || !suoi.isEmpty { Divider() }
                Button(pagine.t("nuovo_tag")) { store.tagNuovoPer = pagina.id }
            }
            let nascosta = pagina.nascosta == true
            Button(pagine.t(nascosta ? "mostra" : "nascondi")) {
                Task { await store.gestoPagina(nascosta ? "mostra" : "nascondi", pagina.id) }
            }


            if pagine.testi["chiudi_pagina"] != nil {
                Divider()
                if pagina.chiusa == true || pagina.nessun_progetto == true {
                    Button(pagine.t("riapri_pagina")) { Task { await store.gestoPagina("riapri", pagina.id) } }
                } else {
                    Button(pagine.t("chiudi_pagina")) { Task { await store.gestoPagina("chiudi", pagina.id) } }
                    Button(pagine.t("nessun_progetto_pagina")) {
                        Task { await store.gestoPagina("nessun-progetto", pagina.id) }
                    }
                }
            }
        }
    }
}


struct Anteprima: View {
    let pagina: PaginaArtifact
    @Environment(Store.self) private var store

    var body: some View {
        let forma = RoundedRectangle(cornerRadius: Raggio.piccolo, style: .continuous)
        let iniziale = String((pagina.nome_organizzazione ?? pagina.titolo).trimmingCharacters(in: .whitespaces).prefix(1))
            .uppercased()

        forma.fill(pagina.copia == nil ? Color.accentColor.opacity(0.10) : Superficie.riquadro)
            .overlay {
                if let img = store.anteprima(pagina) {
                    Image(nsImage: img).resizable().aspectRatio(contentMode: .fill)
                } else if pagina.copia == nil {
                    ZStack(alignment: .bottomTrailing) {
                        Text(iniziale)
                            .font(.system(size: MisurePagine.iniziale, weight: .semibold))
                            .foregroundStyle(Color.accentColor.opacity(0.75))
                            .frame(maxWidth: .infinity, maxHeight: .infinity)
                        Image(systemName: "globe")
                            .font(.system(size: MisurePagine.globoPiccolo))
                            .foregroundStyle(.secondary)
                            .padding(4)
                    }
                } else {
                    Image(systemName: "doc.richtext").foregroundStyle(.secondary)
                }
            }
            .clipShape(forma)
        .overlay(forma.strokeBorder(Superficie.separatore, lineWidth: 0.5))
        .accessibilityHidden(true)
    }
}



struct PiedeBiblioteca: View {
    let pagine: Pagine
    let righe: [PaginaArtifact]
    @Environment(Store.self) private var store

    var body: some View {
        let altri = righe.filter { !$0.account.isEmpty && !$0.principale }.count
        let ignoti = righe.filter { $0.account.isEmpty }.count
        let nascoste = pagine.pagine.filter { $0.capofamiglia != false && $0.nascosta == true }.count
        let pezzi: [(String, String, String)] = [
            altri > 0 ? ("altri", pagine.t("su_altri", ["n": "\(altri)"]), pagine.t("aiuto_su_altri")) : nil,
            ignoti > 0 ? ("ignoti", pagine.t("senza_account", ["n": "\(ignoti)"]), pagine.t("aiuto_senza_account")) : nil,
            nascoste > 0 || store.filtroPagine == "nascoste"
                ? ("nascoste", pagine.t("nascoste", ["n": "\(nascoste)"]), pagine.t("aiuto_nascoste")) : nil,
            fermePezzo,
        ].compactMap { $0 }
        HStack(spacing: 6) {
            ForEach(Array(pezzi.enumerated()), id: \.element.0) { i, p in
                if i > 0 { Text("·").foregroundStyle(.tertiary) }
                pezzo(p.0, p.1, aiuto: p.2)
            }
            Spacer(minLength: 0)
        }
        .font(Testo.minimo)
        .padding(.horizontal, 14)
        .padding(.vertical, 8)
    }



    private var fermePezzo: (String, String, String)? {
        guard pagine.testi["ferme"] != nil else { return nil }
        let f = pagine.fermeAVista
        let testo = f.map { _ in
            pagine.t("ferme_n", ["n": "\(righe.filter { pagine.ferma($0) != nil }.count)"])
        } ?? pagine.t("ferme")
        return ("ferme", testo, pagine.t("aiuto_ferme", ["giorni": "\(f?.soglia_giorni ?? 7)"]))
    }

    private func pezzo(_ id: String, _ testo: String, aiuto: String) -> some View {
        let acceso = store.filtroPagine == id
        return Button(testo) { store.filtroPagine = acceso ? nil : id }
            .buttonStyle(.plain)
            .foregroundStyle(acceso ? Color.accentColor : Color.secondary)
            .fontWeight(acceso ? .semibold : .regular)
            .help(aiuto)
    }
}





struct LettoreAccanto: View {
    let pagine: Pagine
    @Environment(Store.self) private var store

    var body: some View {
        if let p = store.paginaAperta {
            VStack(spacing: 0) {
                TestaLettore(pagine: pagine, pagina: p)
                Divider()
                if p.copia != nil, p.copia_vecchia == true, !p.frase_copia.isEmpty {
                    HStack(spacing: 6) {
                        Image(systemName: "clock.arrow.circlepath").foregroundStyle(.secondary)
                        Text(p.frase_copia)
                        Spacer(minLength: 0)
                    }
                    .font(Testo.secondario)
                    .padding(.horizontal, 16)
                    .padding(.vertical, 6)
                    .background(Superficie.riquadro)
                    Divider()
                }
                if let c = p.copia {
                    if store.modoIstantanea {

                        Color(nsColor: .textBackgroundColor)
                    } else {
                        VistaWeb(file: URL(fileURLWithPath: c))
                    }
                } else {
                    VStack(spacing: 14) {
                        Image(systemName: "globe").font(.system(size: MisurePagine.globoGrande)).foregroundStyle(.secondary)
                        Text(p.solo_online ?? p.frase_copia)
                            .multilineTextAlignment(.center)
                            .foregroundStyle(.secondary)
                            .frame(maxWidth: 360)
                        Button(pagine.t("apri_online")) { apriOnline(p) }
                            .buttonStyle(.borderedProminent)
                            .controlSize(.large)
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                }
            }
        } else if pagine.pagine.isEmpty {


            Color.clear.frame(maxWidth: .infinity, maxHeight: .infinity)
        } else {
            RigaVuotaPagine(testo: pagine.t("scegli"), simbolo: "sidebar.left")
                .padding(.horizontal, 16)
                .padding(.vertical, 14)
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        }
    }
}




enum MisurePagine {
    static let testaLati: CGFloat = 28
    static let testaSopra: CGFloat = 18
    static let tagLati: CGFloat = 9
    static let tagSopra: CGFloat = 4
    static let iniziale: CGFloat = 17
    static let globoPiccolo: CGFloat = 9
    static let globoGrande: CGFloat = 34
}



struct RigaVuotaPagine: View {
    let testo: String
    let simbolo: String

    var body: some View {
        Label {
            Text(testo).fixedSize(horizontal: false, vertical: true)
        } icon: {
            Image(systemName: simbolo)
        }
        .font(Testo.secondario)
        .foregroundStyle(.secondary)
    }
}

struct TestaLettore: View {
    let pagine: Pagine
    let pagina: PaginaArtifact
    @Environment(Store.self) private var store
    @State private var copiato = false

    var body: some View {

        let capo = pagina.capofamiglia == false
            ? pagine.pagine.first { $0.id == pagina.famiglia } : pagina
        let versioni = capo?.versioni_famiglia ?? []
        HStack(alignment: .center, spacing: 12) {
            VStack(alignment: .leading, spacing: 2) {
                Text(pagina.titolo).font(Testo.nome).lineLimit(1)
                HStack(spacing: 6) {
                    Text(pagina.testa ?? pagina.frase_account)
                        .font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)


                        .help(pagina.frase_come.flatMap { $0.isEmpty ? nil : $0 } ?? pagina.frase_certezza)
                    if versioni.count > 1, let k = versioni.firstIndex(where: { $0.id == pagina.id }) {
                        Menu {
                            ForEach(versioni) { v in
                                Button {
                                    store.apriVersione(v.id)
                                } label: {
                                    if v.id == pagina.id {
                                        Label(v.frase, systemImage: "checkmark")
                                    } else {
                                        Text(v.frase)
                                    }
                                }
                            }
                        } label: {
                            Text(pagine.t("versione_di", ["k": "\(versioni.count - k)", "n": "\(versioni.count)"]))
                                .font(Testo.secondario)
                        }
                        .menuStyle(.borderlessButton)
                        .fixedSize()
                        .help(pagine.t("aiuto_versioni"))
                    }
                }
            }
            Spacer(minLength: Spazio.fratelli)
            Button(pagine.t("apri_online")) { apriOnline(pagina) }
                .keyboardShortcut("o", modifiers: .command)
                .help("\(pagine.t("aiuto_apri_online")) \(pagina.frase_account). (⌘O)")
            Button {
                copiaLink(pagina)
                copiato = true
                Task {
                    try? await Task.sleep(nanoseconds: 1_800_000_000)
                    copiato = false
                }
            } label: {
                Image(systemName: copiato ? "checkmark" : "link")
            }
            .help(copiato ? pagine.t("copiato") : pagine.t("aiuto_copia_link"))
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 10)
        .background(Superficie.pagina)
    }
}



func apriOnline(_ p: PaginaArtifact) {
    if let u = URL(string: p.url) { NSWorkspace.shared.open(u) }
}

func copiaLink(_ p: PaginaArtifact) {
    NSPasteboard.general.clearContents()
    NSPasteboard.general.setString(p.url, forType: .string)
}



struct VistaWeb: NSViewRepresentable {
    let file: URL



    @MainActor static let archivio = WKWebsiteDataStore.nonPersistent()

    func makeCoordinator() -> Coordinatore { Coordinatore() }

    func makeNSView(context: Context) -> WKWebView {
        let conf = WKWebViewConfiguration()
        conf.websiteDataStore = Self.archivio
        let web = WKWebView(frame: .zero, configuration: conf)
        web.navigationDelegate = context.coordinator
        web.uiDelegate = context.coordinator
        carica(web, context.coordinator)
        return web
    }

    func updateNSView(_ web: WKWebView, context: Context) {
        if context.coordinator.caricato != file { carica(web, context.coordinator) }
    }

    private func carica(_ web: WKWebView, _ c: Coordinatore) {
        c.caricato = file
        web.loadFileURL(file, allowingReadAccessTo: file.deletingLastPathComponent())
    }

    @MainActor
    final class Coordinatore: NSObject, WKNavigationDelegate, WKUIDelegate {
        var caricato: URL?

        func webView(_ webView: WKWebView, decidePolicyFor azione: WKNavigationAction) async -> WKNavigationActionPolicy {
            if azione.navigationType == .linkActivated, let u = azione.request.url, Coordinatore.fuori(u) {
                NSWorkspace.shared.open(u)
                return .cancel
            }
            return .allow
        }


        func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                     for azione: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
            if let u = azione.request.url, Coordinatore.fuori(u) { NSWorkspace.shared.open(u) }
            return nil
        }

        private static func fuori(_ u: URL) -> Bool {
            ["http", "https", "mailto"].contains(u.scheme?.lowercased() ?? "")
        }
    }
}






@MainActor
final class Anteprime: NSObject, WKNavigationDelegate {
    private var coda: [URL] = []
    private var inCorso: URL?
    private var finestra: NSWindow?
    private var web: WKWebView?
    private var scadenza: DispatchWorkItem?


    private var fallite: [URL: Int] = [:]
    static let proveMassime = 3

    var cartella: URL?

    var dopo: (URL, Bool) -> Void = { _, _ in }

    static func file(per copia: URL, in cartella: URL?) -> URL {
        if let cartella {
            return cartella.appendingPathComponent(copia.deletingLastPathComponent().lastPathComponent + ".png")
        }
        return copia.deletingLastPathComponent().appendingPathComponent("_anteprima.png")
    }

    func chiedi(_ copia: URL) {
        guard inCorso != copia, !coda.contains(copia), fallite[copia, default: 0] < Self.proveMassime else { return }
        coda.append(copia)
    }


    func prossima(permesso: Bool) {
        guard inCorso == nil else { return }
        guard permesso, !coda.isEmpty else {
            if coda.isEmpty { chiudi() }
            return
        }
        let copia = coda.removeFirst()
        inCorso = copia
        let w = web ?? apri()
        let lavoro = DispatchWorkItem { [weak self] in self?.finita(copia, immagine: nil) }
        scadenza = lavoro
        DispatchQueue.main.asyncAfter(deadline: .now() + 20, execute: lavoro)
        w.loadFileURL(copia, allowingReadAccessTo: copia.deletingLastPathComponent())
    }

    private func apri() -> WKWebView {
        let rett = NSRect(x: 0, y: 0, width: 1280, height: 800)
        let f = NSWindow(contentRect: rett, styleMask: [.borderless], backing: .buffered, defer: false)
        f.isReleasedWhenClosed = false
        let conf = WKWebViewConfiguration()
        conf.websiteDataStore = VistaWeb.archivio
        let w = WKWebView(frame: rett, configuration: conf)
        w.navigationDelegate = self
        f.contentView = w
        finestra = f
        web = w
        return w
    }

    private func chiudi() {
        web?.navigationDelegate = nil
        web = nil
        finestra?.close()
        finestra = nil
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        Task { @MainActor in

            try? await Task.sleep(nanoseconds: 700_000_000)
            guard let copia = self.inCorso, let w = self.web else { return }
            let conf = WKSnapshotConfiguration()
            conf.snapshotWidth = 256
            w.takeSnapshot(with: conf) { [weak self] img, _ in
                Task { @MainActor in self?.finita(copia, immagine: img) }
            }
        }
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        if let c = inCorso { finita(c, immagine: nil) }
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        if let c = inCorso { finita(c, immagine: nil) }
    }

    private func finita(_ copia: URL, immagine: NSImage?) {
        guard inCorso == copia else { return }
        scadenza?.cancel()
        scadenza = nil
        inCorso = nil
        var riuscita = false
        if let immagine, let tiff = immagine.tiffRepresentation, let rep = NSBitmapImageRep(data: tiff),
           let png = rep.representation(using: .png, properties: [:]) {
            let dest = Self.file(per: copia, in: cartella)
            try? FileManager.default.createDirectory(at: dest.deletingLastPathComponent(), withIntermediateDirectories: true)
            riuscita = (try? png.write(to: dest, options: .atomic)) != nil
        }
        if !riuscita { fallite[copia, default: 0] += 1 }
        dopo(copia, riuscita)
    }
}
