import Foundation












enum VistaProgetti: String, CaseIterable, Identifiable {
    case avanzamento, decidere, collegare
    var id: String { rawValue }
}









enum FiltroElencoProgetti: String, CaseIterable, Identifiable {
    case tutti, aspettano, tocca, lavoro, confermare, programmi, nomi, proposte
    case una_risposta, fermi_su_te, mossi_24, aspettano_altri, senza_obiettivo_o_tappe, scadenza_vicina
    var id: String { rawValue }


    static let situazioni: [FiltroElencoProgetti] = [.una_risposta, .fermi_su_te, .mossi_24, .aspettano_altri, .senza_obiettivo_o_tappe, .scadenza_vicina]
    var situazione: Bool { Self.situazioni.contains(self) }
}


struct EsitoProgetti: Equatable {
    var testo: String

    var annulla: [[String]] = []
    var errore = false
    var quando = Date()

    var chiave = UUID().uuidString.lowercased()
}


enum FoglioProgetti: Identifiable, Equatable {
    case chiudi(String)
    case riapri(String)

    case nuovo(CosaDaCollegare?)


    case nuovoNome(String, task: [String] = [])

    case rinomina(String)
    case sposta(String)

    case aggiungi(String, appenaNato: Bool = false, gruppo: String? = nil)


    case sessione(String)

    var id: String {
        switch self {
        case .chiudi(let i): "chiudi-" + i
        case .riapri(let i): "riapri-" + i
        case .nuovo(let c): "nuovo-" + (c?.id ?? "")
        case .nuovoNome(let n, let t): "nuovo-nome-" + n + "|" + t.joined(separator: ",")
        case .rinomina(let i): "rinomina-" + i
        case .sposta(let i): "sposta-" + i
        case .aggiungi(let i, let a, let g): "aggiungi-" + i + (a ? "-nato" : "") + (g.map { "-" + $0 } ?? "")
        case .sessione(let i): "sessione-" + i
        }
    }
}


enum SceltaDecidere: Equatable {

    case chiudi(String)

    case tieni

    case pausa

    case riprendi

    case nonSo
}



struct ScrittaDecidere: Identifiable, Equatable {
    let id: String
    let nome: String
    let parola: String
    let annulla: [[String]]
}


let tipiChiusura = ["fatto", "finito-prima", "annullato", "superato", "unito", "lasciato"]

@MainActor
extension ProgettiDati {


    func parolaTipo(_ tipo: String) -> String {
        switch tipo {
        case "fatto": t("tipo_chiusura_fatto", L.l("fatto", "done"))
        case "finito-prima": t("tipo_chiusura_finito_prima", L.l("finito prima", "finished early"))
        case "annullato": t("tipo_chiusura_annullato", L.l("annullato", "cancelled"))
        case "superato": t("tipo_chiusura_superato", L.l("superato o assorbito", "superseded or absorbed"))
        case "unito": t("tipo_chiusura_unito", L.l("unito in un altro", "merged into another"))
        case "lasciato": t("tipo_chiusura_lasciato", L.l("lasciato dopo l'analisi", "dropped after the analysis"))
        default: tipo
        }
    }



    func gesti(_ testata: TestataProgetto, _ riga: RigaProgetto?) -> [String] {
        testata.gesti ?? riga?.gesti ?? []
    }



    var scrivibile: Bool { scrivibileIndice }


    func statoS(_ testata: TestataProgetto?, _ id: String) -> String? {
        testata?.stato_s ?? riga(id)?.stato_s ?? chiusura(id)?.stato_s
    }





    var righeTutte: [RigaProgetto] { righeTutteIndice }






    func progettiNoti(tranne: String? = nil, ordinati: Bool = false) -> [ProgettoRif] {
        let base = ordinati ? notiOrdinati : notiInOrdine
        guard let t = tranne else { return base }

        let fuori = Set((riga(t)?.figli ?? []).map(\.id)).union([t])
        return base.filter { !fuori.contains($0.id) }
    }


    func chiusura(_ id: String) -> ChiusuraProposta? { indiceChiusure[id] }


    func aVista(_ id: String) -> Bool { idsAVista.contains(id) }




    nonisolated static func chiaveRicerca(_ s: String) -> String {
        s.folding(options: [.caseInsensitive, .diacriticInsensitive], locale: nil)
    }


    nonisolated static func piega(_ s: String) -> String {
        chiaveRicerca(s).lowercased().split(whereSeparator: \.isWhitespace).joined(separator: " ")
    }



    func toccaATe(_ r: RigaProgetto) -> Bool {
        if let v = r.tocca_a_te { return v }
        let chi = (r.adesso ?? r.testata.adesso)?.chi
        return chi != nil && chi == t("tocca_a_te", L.l("tocca a te", "your turn"))
    }




    var toccanoATe: Int { conta(.tocca) }

    func passa(_ r: RigaProgetto) -> Bool {

        if let a = areaFiltro {
            if let ra = r.area {
                if ra != a { return false }
            } else if !(elenco?.aree ?? []).contains(where: { $0.nome == a && $0.progetti.contains { $0.id == r.id } }) {
                return false
            }
        }
        switch filtro {
        case .tutti: break
        case .aspettano: if r.aspetta_te != true { return false }
        case .tocca: if !toccaATe(r) { return false }
        case .lavoro: if r.stato != "corso" { return false }
        case .confermare: if chiusura(r.id) == nil { return false }
        case .programmi: if r.chip == nil { return false }
        case .nomi: if r.nome_tuo != true { return false }
        case .proposte: if r.testata.priorita?.proposta != true { return false }

        case .una_risposta, .fermi_su_te, .mossi_24, .aspettano_altri, .senza_obiettivo_o_tappe, .scadenza_vicina:
            if !(r.situazioni ?? []).contains(filtro.rawValue) { return false }
        }
        return true
    }




    func trovati(_ testo: String) -> (per: [String: ProgettoTrovato], ordine: [ProgettoTrovato])? {

        let q = testo.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !q.isEmpty, let cerca = AggancioRicercaProgetti.cerca else { return nil }
        if let c = trovatiCache, c.testo == q { return (c.per, c.ordine) }
        let ordine = cerca(q).sorted { $0.punti > $1.punti }
        let per = Dictionary(ordine.map { ($0.id, $0) }, uniquingKeysWith: { a, _ in a })
        trovatiCache = (q, per, ordine)
        return (per, ordine)
    }


    func trovato(_ id: String) -> ProgettoTrovato? {
        trovati(ricerca)?.per[id]
    }





    var areeFiltrate: [AreaProgetti] {
        let cerca = Self.chiaveRicerca(ricerca.trimmingCharacters(in: .whitespaces))
        let gruppi = perArea || elenco?.aree?.first?.progetti.first?.posti_lista == nil
            ? areeOrdinate : [AreaProgetti(nome: "", conta: nil, progetti: listaSola)]


        let unica = cerca.isEmpty ? nil : trovati(ricerca)
        func passaRicerca(_ riga: RigaProgetto) -> Bool {
            if cerca.isEmpty { return true }
            if let u = unica { return u.per[riga.id] != nil }
            return Self.chiaveRicerca(riga.nome).contains(cerca)
        }
        let aree: [AreaProgetti] = gruppi.compactMap { a in
            var righe: [RigaProgetto] = []
            for r in a.progetti where passa(r) {
                if passaRicerca(r) {
                    righe.append(r)
                } else if let f = r.figli?.filter({ passaRicerca($0) }), !f.isEmpty {
                    righe.append(contentsOf: f)
                }
            }
            guard !righe.isEmpty else { return nil }
            if let u = unica {
                righe = righe.enumerated().sorted { x, y in
                    let px = u.per[x.element.id]?.punti ?? 0, py = u.per[y.element.id]?.punti ?? 0
                    return px == py ? x.offset < y.offset : px > py
                }.map(\.element)
            }
            return AreaProgetti(nome: a.nome, conta: righe.count == a.progetti.count ? a.conta : nil, progetti: righe)
        }


        guard let u = unica else { return aree }
        func meglio(_ a: AreaProgetti) -> Double { a.progetti.map { u.per[$0.id]?.punti ?? 0 }.max() ?? 0 }
        return aree.enumerated().sorted { x, y in
            let px = meglio(x.element), py = meglio(y.element)
            return px == py ? x.offset < y.offset : px > py
        }.map(\.element)
    }



    var altriCercati: [ProgettoRif] {
        let cerca = Self.chiaveRicerca(ricerca.trimmingCharacters(in: .whitespaces))
        guard !cerca.isEmpty else { return [] }
        let gia = Set(righeTutte.map(\.id))

        if let u = trovati(ricerca) {
            return u.ordine.filter { !gia.contains($0.id) }.map { ProgettoRif(id: $0.id, nome: $0.nome) }
        }
        guard let tutti = elenco?.nomi_progetti else { return [] }
        return tutti.filter { !gia.contains($0.id) && Self.chiaveRicerca($0.nome).contains(cerca) }
            .map { ProgettoRif(id: $0.id, nome: $0.nome) }
            .sorted { $0.nome.localizedStandardCompare($1.nome) == .orderedAscending }
    }

    func conta(_ f: FiltroElencoProgetti) -> Int {
        let righe = (elenco?.aree ?? []).flatMap(\.progetti)
        switch f {
        case .tutti: return righe.count
        case .aspettano: return righe.filter { $0.aspetta_te == true }.count
        case .tocca: return righe.filter { toccaATe($0) }.count
        case .lavoro: return righe.filter { $0.stato == "corso" }.count
        case .confermare: return righe.filter { chiusura($0.id) != nil }.count
        case .programmi: return righe.filter { $0.chip != nil }.count
        case .nomi: return righe.filter { $0.nome_tuo == true }.count
        case .proposte: return righe.filter { $0.testata.priorita?.proposta == true }.count


        case .una_risposta, .fermi_su_te, .mossi_24, .aspettano_altri, .senza_obiettivo_o_tappe, .scadenza_vicina:
            return righe.filter { ($0.situazioni ?? []).contains(f.rawValue) }.count
        }
    }




    func idGesto(_ chiave: String) -> String {
        if let id = idGesti[chiave] { return id }
        let id = UUID().uuidString.lowercased()
        idGesti[chiave] = id
        return id
    }





    func scrivi(_ argv: [String], _ store: Store, chiave: String? = nil) async -> (RispostaGesto?, Motore.Risposta?) {
        guard !store.modoIstantanea else { return (nil, nil) }
        var a = argv
        if a.first != "progetti" && a.first != "cose" { a = ["progetti"] + a }



        if let chiave, a.first == "progetti", a.count > 2 {
            let progetto = a[2]
            if let prima = chiaveUltima[progetto], prima != chiave { idGesti[prima] = nil }
            chiaveUltima[progetto] = chiave
        }
        let id = chiave.map(idGesto) ?? UUID().uuidString.lowercased()
        if a.first == "progetti" { a += ["--gesto", id] } else if chiave != nil { a += ["--una-volta", id] }


        let inizio = ContinuousClock.now
        ultimoGestoAlle = Date()
        let r = await store.motore.chiedi(a, scadenza: Self.scadenza)
        Lentezza.riga("gesto \(Lentezza.verbo(a)) scrittura_ms=\(Lentezza.ms(da: inizio))")


        if a.first == "cose" { store.coseCambiateFuori() }
        let g = try? JSONDecoder().decode(RispostaGesto.self, from: r.dati)

        if let chiave, g != nil, !r.scaduto { idGesti[chiave] = nil }
        if g?.ok != true {
            Self.registro.error("""
                gesture \(a.prefix(2).joined(separator: " "), privacy: .public) not written: code \(r.codice), \
                expired \(r.scaduto), \(g?.codice ?? "", privacy: .public) \(g?.dettaglio ?? "", privacy: .public) \
                \(String(r.errori.suffix(600)), privacy: .public)
                """)
        }
        return (g, r)
    }


    nonisolated static let esitoAVista: Duration = .seconds(60)



    func gestoAltrove() {
        guard !inScrittura else { return }
        esito = nil

        scritteAdesso = []
    }


    func fraseErrore(_ g: RispostaGesto?, _ r: Motore.Risposta?) -> String {
        if let e = g?.errore, !e.isEmpty { return e }
        if r?.scaduto == true {
            return t("gesto_scaduto", L.l("Il motore non ha risposto in tempo. Rileggo: se il gesto è passato si vede nella riga.",
                                          "The engine did not answer in time. Reading again: if the gesture went through, the row shows it."))
        }
        return t("gesto_errore", L.l("Il gesto non è passato. Il motore non ha risposto come doveva.",
                                     "The gesture did not go through. The engine did not respond as it should."))
    }



    nonisolated static func chiaveGesto(_ argv: [String]) -> String {
        argv.joined(separator: "|")
    }


    @discardableResult
    func gesto(_ argv: [String], _ store: Store, esito testo: String? = nil, chiave: String? = nil) async -> RispostaGesto? {
        guard !inScrittura else { return nil }
        inScrittura = true
        defer { inScrittura = false }

        scritteAdesso = []
        let (g, r) = await scrivi(argv, store, chiave: chiave ?? Self.chiaveGesto(argv))
        if let g, g.ok {
            esito = EsitoProgetti(testo: testo ?? g.esito ?? t("gesto_fatto", L.l("Fatto.", "Done.")),
                                  annulla: g.annulla.map { [$0] } ?? [])
            scrittoAlle = Date()
            rileggiDopo(store)
            return g
        }
        esito = EsitoProgetti(testo: fraseErrore(g, r), errore: true)

        if r?.scaduto == true { rileggiDopo(store) }
        return nil
    }




    func annullaUltimo(_ store: Store) async {
        guard let e = esito, !e.annulla.isEmpty, !inScrittura else { return }
        inScrittura = true
        defer { inScrittura = false }
        scritteAdesso = []
        let errori = await eseguiAnnulla(e.annulla, store, chiave: "annulla|\(e.chiave)")
        esito = errori.isEmpty
            ? EsitoProgetti(testo: t("annullato", L.l("Annullato.", "Undone.")))
            : EsitoProgetti(testo: errori[0], errore: true)
        scrittoAlle = Date()
        rileggiDopo(store)
    }



    func eseguiAnnulla(_ lista: [[String]], _ store: Store, chiave: String) async -> [String] {
        var errori: [String] = []
        for (i, argv) in lista.enumerated().reversed() {
            let (g, r) = await scrivi(argv, store, chiave: "\(chiave)|\(i)")
            guard let g, g.ok else {
                errori.append(fraseErrore(g, r))
                continue
            }
            let verbo = argv.first == "progetti" ? argv.dropFirst().first : argv.first
            let pid = argv.first == "progetti" ? (argv.count > 2 ? argv[2] : nil) : (argv.count > 1 ? argv[1] : nil)
            if verbo == "riapri", let sp = g.spostati, let pid {
                if let x = await rimetti(sp, qui: pid, store, chiave: "\(chiave)|\(i)") { errori.append(x) }
            } else if verbo == "chiudi", let sp = g.chiuso?.spostati {
                if let x = await rimanda(sp, store, chiave: "\(chiave)|\(i)") { errori.append(x) }
            }
        }
        return errori
    }




    func annullaScelta(_ s: ScrittaDecidere, _ store: Store) async {
        guard !inScrittura, !store.modoIstantanea, scritteAdesso.contains(s), !s.annulla.isEmpty else { return }
        inScrittura = true
        defer { inScrittura = false }
        let errori = await eseguiAnnulla(s.annulla, store, chiave: "annulla-una|\(s.id)|\(UUID().uuidString.lowercased())")
        scritteAdesso.removeAll { $0 == s }
        let testo = errori.first ?? t("scelta_annullata", L.l("Annullata la scelta su «{nome}».", "Choice on “{nome}” undone."),
                                      ["nome": s.nome])
        esito = scritteAdesso.isEmpty
            ? EsitoProgetti(testo: testo, errore: !errori.isEmpty)
            : EsitoProgetti(testo: testo, annulla: scritteAdesso.flatMap(\.annulla), errore: !errori.isEmpty)
        scrittoAlle = Date()
        rileggiDopo(store)
    }



    func rimetti(_ sp: SpostatiChiusura, qui id: String, _ store: Store, chiave: String) async -> String? {
        var male: EsitoCosa??
        if let task = sp.task, !task.isEmpty {
            let e = await store.gestoTask("progetto", task, [id], chiave: idGesto(chiave + "|task"), annullabile: false, aspettaRilettura: false)
            idGesti[chiave + "|task"] = nil
            if e?.ok != true { male = .some(e) }
        }
        if let chiuse = sp.chiuse, !chiuse.isEmpty {
            let e = await store.gestoTask("riapri", chiuse, chiave: idGesto(chiave + "|chiuse"), annullabile: false, aspettaRilettura: false)
            idGesti[chiave + "|chiuse"] = nil
            if e?.ok != true { male = .some(e) }
        }
        guard let m = male else { return nil }
        return t("task_non_riportate", L.l("Le task non sono tornate: {errore}", "The tasks did not come back: {errore}"),
                 ["errore": m?.errore ?? ""])
    }


    func rimanda(_ sp: SpostatiChiusura, _ store: Store, chiave: String) async -> String? {
        var male: EsitoCosa??
        if let task = sp.task, !task.isEmpty, let d = sp.in {
            let e = await store.gestoTask("progetto", task, [d], chiave: idGesto(chiave + "|task"), annullabile: false, aspettaRilettura: false)
            idGesti[chiave + "|task"] = nil
            if e?.ok != true { male = .some(e) }
        }
        if let chiuse = sp.chiuse, !chiuse.isEmpty {
            let e = await store.gestoTask("stato", chiuse, ["s-non-serve"], chiave: idGesto(chiave + "|chiuse"), annullabile: false, aspettaRilettura: false)
            idGesti[chiave + "|chiuse"] = nil
            if e?.ok != true { male = .some(e) }
        }
        guard let m = male else { return nil }
        return t("task_non_passate", L.l("Le task non sono passate: {errore}", "The tasks did not go through: {errore}"),
                 ["errore": m?.errore ?? ""])
    }






    func rileggiDopo(_ store: Store) {
        ultimoGestoAlle = Date()
        let inizio = ContinuousClock.now
        Task { @MainActor in
            let elenco = Task { @MainActor in
                await self.carica(store, dopoUnGesto: true)
                return Lentezza.ms(da: inizio)
            }
            var msScheda = -1
            if let id = self.intero {
                await self.caricaScheda(id, store, dopoUnGesto: true)
                msScheda = Lentezza.ms(da: inizio)
            }
            let msElenco = await elenco.value
            self.scrittoAlle = nil
            Lentezza.riga("riletto elenco_ms=\(msElenco) scheda_ms=\(msScheda) totale_ms=\(Lentezza.ms(da: inizio))")
        }
    }





    func cerchioTask(_ task: TaskDelProgetto, chiusa: Bool, progetto id: String, _ store: Store) async {
        let prima = schede[id]
        spostaTask(task.id, chiusa: !chiusa, in: id)
        let e = await store.gestoTask(chiusa ? "riapri" : "fatta", [task.id], aspettaRilettura: false)
        if e?.ok == true {
            rileggiDopo(store)
        } else if let prima, schede[id]?.task != nil {
            schede[id]?.task = prima.task
        }
    }


    func spostaTask(_ tid: String, chiusa: Bool, in id: String) {
        guard var tt = schede[id]?.task else { return }
        var aperte = tt.aperte ?? []
        var chiuse = tt.chiuse ?? []
        if chiusa, let i = aperte.firstIndex(where: { $0.id == tid }) {
            chiuse.insert(aperte.remove(at: i), at: 0)
        } else if !chiusa, let i = chiuse.firstIndex(where: { $0.id == tid }) {
            aperte.insert(chiuse.remove(at: i), at: 0)
        } else {
            return
        }
        tt.aperte = aperte
        tt.chiuse = chiuse

        if let c = tt.conti {
            tt.conti?.aperte = c.aperte.map { max(0, $0 + (chiusa ? -1 : 1)) }
            tt.conti?.chiuse = c.chiuse.map { max(0, $0 + (chiusa ? 1 : -1)) }
        }
        schede[id]?.task = tt
    }



    func pausa(_ id: String, _ store: Store) async {
        await gesto(["pausa", id] + era(id), store)
    }

    func riprendi(_ id: String, _ store: Store) async {
        await gesto(["riprendi", id] + era(id), store)
    }


    func tieni(_ id: String, _ store: Store) async {
        await gesto(["tieni", id] + era(id), store)
    }



    func riapri(_ id: String, riporta: Bool = false, _ store: Store) async {
        guard let g = await gesto(["riapri", id] + (riporta ? ["--riporta"] : []) + era(id), store, chiave: "riapri|\(id)")
        else { return }
        guard riporta, let sp = g.spostati else { return }

        let n = (sp.task?.count ?? 0) + (sp.chiuse?.count ?? 0)
        guard n > 0 else { return }
        let errore = await rimetti(sp, qui: id, store, chiave: "riapri|\(id)")
        if let testo = esito?.testo {
            esito?.testo = testo + " " + (errore ?? t("task_riportate", L.l("Riportate {n} task.", "{n} tasks brought back."), ["n": "\(n)"]))
        }
    }


    func era(_ id: String) -> [String] {
        let s = statoS(schede[id]?.testata ?? riga(id)?.testata, id)
        return s.map { ["--era", $0] } ?? []
    }




    func chiudi(_ id: String, tipo: String, prova: String, residuo: String, dentro: String?,
                task: [String], perTask: String, sessioni: [String] = [], figli: [String: String] = [:],
                _ store: Store) async -> Bool {
        var argv = ["chiudi", id, tipo, "--prova", prova, "--residuo", residuo]
        if let d = dentro { argv += ["--in", d] }

        if dentro != nil { for k in sessioni { argv += ["--sposta-chiave", k] } }

        let sp: SpostatiChiusura? = task.isEmpty ? nil
            : perTask == "sposta" && dentro != nil ? SpostatiChiusura(task: task, in: dentro)
            : perTask == "non_serve" ? SpostatiChiusura(chiuse: task) : nil
        if let sp, let j = try? JSONEncoder().encode(sp), let s = String(data: j, encoding: .utf8) {
            argv += ["--spostati", s]
        }
        argv += era(id)

        guard !inScrittura else { return false }
        inScrittura = true
        defer { inScrittura = false }
        scritteAdesso = []
        let (g, r) = await scrivi(argv, store, chiave: "chiudi|\(id)")
        guard let g, g.ok else {
            esito = EsitoProgetti(testo: fraseErrore(g, r), errore: true)
            if r?.scaduto == true { rileggiDopo(store) }
            return false
        }
        var frase = g.esito ?? t("chiuso", L.l("Chiuso.", "Closed."))
        if let sp, let x = await rimanda(sp, store, chiave: "chiudi|\(id)") {
            frase += " " + x
        } else if sp != nil {
            frase += " " + t("task_passate", L.l("Anche le task, {n} su {n}.", "The tasks too, {n} of {n}."), ["n": "\(task.count)"])
        }


        var annullaFigli: [[String]] = []
        var chiusi = 0, fuori = 0, nonPassati = 0
        let nome = riga(id)?.nome ?? schede[id]?.testata?.nome ?? ""
        for (f, scelta) in figli.sorted(by: { $0.key < $1.key }) {
            var a: [String]
            switch scelta {
            case "chiudi":
                a = ["chiudi", f, tipo, "--prova", t("prova_col_programma", L.l("chiuso insieme al programma «{nome}»", "closed together with the programme “{nome}”"), ["nome": nome]),
                     "--residuo", residuo]
                if let d = dentro { a += ["--in", d] }
                a += era(f)
            case "fuori": a = ["dice", f, "padre", "null"]
            default: continue
            }
            let (gf, _) = await scrivi(a, store, chiave: "chiudi|\(id)|\(scelta)|\(f)")
            if let gf, gf.ok {
                if scelta == "chiudi" { chiusi += 1 } else { fuori += 1 }
                if let u = gf.annulla { annullaFigli.append(u) }
            } else {
                nonPassati += 1
            }
        }
        if chiusi + fuori + nonPassati > 0 {
            frase += " " + t("figli_fatti", L.l("Dentro il programma {chiusi} chiusi e {fuori} tirati fuori.", "Inside the programme {chiusi} closed and {fuori} taken out."),
                             ["chiusi": "\(chiusi)", "fuori": "\(fuori)"])
            if nonPassati > 0 {
                frase += " " + t("figli_non_passati", L.l("{n} non sono passati, si rifanno dalla loro scheda.", "{n} did not go through, redo them from their card."),
                                 ["n": "\(nonPassati)"])
            }
        }



        let annulla = annullaFigli + (g.annulla.map { [$0] } ?? [])
        esito = EsitoProgetti(testo: frase, annulla: annulla, errore: nonPassati > 0)
        scrittoAlle = Date()
        rileggiDopo(store)
        return true
    }


    func lega(_ chiavi: [String], a id: String, debole: Bool = false, sposta: Bool = false, nome: String,
              _ store: Store) async {
        guard !chiavi.isEmpty, !inScrittura else { return }
        inScrittura = true
        defer { inScrittura = false }
        scritteAdesso = []
        var annulla: [[String]] = []
        var errore: String?
        for k in chiavi {
            var argv = ["lega", id, k]
            if debole { argv.append("--debole") }
            if sposta { argv.append("--sposta") }
            let (g, r) = await scrivi(argv, store, chiave: argv.joined(separator: "|"))
            if let g, g.ok {
                if let a = g.annulla { annulla.append(a) }
            } else {
                errore = fraseErrore(g, r)
                break
            }
        }
        esito = errore.map { EsitoProgetti(testo: $0, annulla: annulla, errore: true) }
            ?? EsitoProgetti(testo: t("legato", L.l("Legato a «{nome}».", "Linked to “{nome}”."), ["nome": nome]), annulla: annulla)
        scrittoAlle = Date()
        rileggiDopo(store)
    }


    func scarta(_ c: CosaDaCollegare, _ store: Store) async {
        guard let k = c.chiavi_scarta ?? c.chiavi, !k.isEmpty else { return }
        await gesto(["scarta"] + k, store, esito: t("scartato", L.l("«{nome}» non torna fra le cose da collegare.",
                                                                    "“{nome}” will not come back among the things to link."),
                                                     ["nome": c.nome]),
                    chiave: "scarta|" + k.joined(separator: ","))
    }


    func ripesca(_ c: CosaScartata, _ store: Store) async {
        guard let k = c.chiavi, !k.isEmpty else { return }
        await gesto(["ripesca"] + k, store, esito: t("ripescato", L.l("«{nome}» è di nuovo fra le cose da collegare.",
                                                                     "“{nome}” is back among the things to link."),
                                                      ["nome": c.nome]),
                    chiave: "ripesca|" + k.joined(separator: ","))
    }



    func nasce(nome: String, padre: String?, area: String?, dove: String?, chiavi: [String], chiave: String,
               _ store: Store) async -> String? {
        var argv = ["nasce", nome]
        if let p = padre { argv += ["--padre", p] }
        if let a = area, !a.isEmpty { argv += ["--area", a] }
        if let d = dove, !d.isEmpty { argv += ["--dove", d] }
        for k in chiavi { argv += ["--da", k] }
        let g = await gesto(argv, store, esito: t("nato", L.l("Nato «{nome}».", "Created “{nome}”."), ["nome": nome]), chiave: chiave)
        if let id = g?.id {
            scelto = id
            vista = .avanzamento
        }
        return g?.id
    }





    func caricaAggiungi(_ id: String?, _ store: Store) async {
        aggiungiErrore = nil
        if store.modoIstantanea {
            let f = store.radice + "/tools/secondbrain/banco/progetti-aggiungi.\(L.inglese ? "en" : "it").json"
            if let d = FileManager.default.contents(atPath: f) { aggiungiLetto = try? JSONDecoder().decode(RispostaAggiungi.self, from: d) }
            return
        }
        aggiungiInLettura = true
        defer { aggiungiInLettura = false }
        let r = await store.motore.chiedi(["progetti", "aggiungi"] + (id.map { [$0] } ?? []), scadenza: Self.scadenza)
        let letto = try? JSONDecoder().decode(RispostaAggiungi.self, from: r.dati)
        if let letto, letto.ok {
            aggiungiLetto = letto
        } else {
            aggiungiErrore = letto?.errore ?? t("aggiungi_non_letto", L.l("Adesso non si legge che cosa si può aggiungere.",
                                                                          "What can be added can't be read right now."))
            Self.registro.error("aggiungi not read: code \(r.codice), expired \(r.scaduto)")
        }
    }


    func fraseAggiunte(task: Int, sessioni: Int, pagine: Int, cartelle: Int, repo: Int, nome: String) -> String {
        let pezzi: [(String, Int, String, String)] = [
            ("aggiunte_task", task, L.l("{n} task", "{n} tasks"), L.l("1 task", "1 task")),
            ("aggiunte_sessioni", sessioni, L.l("{n} sessioni", "{n} sessions"), L.l("1 sessione", "1 session")),
            ("aggiunte_pagine", pagine, L.l("{n} pagine", "{n} pages"), L.l("1 pagina", "1 page")),
            ("aggiunte_cartelle", cartelle, L.l("{n} cartelle", "{n} folders"), L.l("1 cartella", "1 folder")),
            ("aggiunte_repo", repo, L.l("{n} repo", "{n} repos"), L.l("1 repo", "1 repo")),
        ]
        let parti = pezzi.filter { $0.1 > 0 }.map { ProgettiDati.riempi(tn($0.0, $0.1, $0.2, $0.3), ["n": "\($0.1)"]) }
        let tot = task + sessioni + pagine + cartelle + repo
        let e = " " + t("e", L.l("e", "and")) + " "
        let cose = parti.count > 1 ? parti.dropLast().joined(separator: ", ") + e + (parti.last ?? "") : (parti.first ?? "")
        return tot == 1
            ? t("esito_aggiungi_uno", L.l("{cose} ora è in «{nome}».", "{cose} is now in “{nome}”."), ["cose": cose, "nome": nome])
            : t("esito_aggiungi", L.l("{cose} ora sono in «{nome}».", "{cose} are now in “{nome}”."), ["cose": cose, "nome": nome])
    }




    func aggiungi(task: [String], chiavi: [String], sposta: Set<String> = [], a id: String, nome: String,
                  _ store: Store) async -> Bool {
        guard !inScrittura, !store.modoIstantanea, !(task.isEmpty && chiavi.isEmpty) else { return false }
        inScrittura = true
        defer { inScrittura = false }
        var annulla: [[String]] = []
        var errore: String?
        var fatte = (task: 0, sessioni: 0, pagine: 0, cartelle: 0, repo: 0)
        if !task.isEmpty {

            let ck = "aggiungi|task|\(id)|" + task.joined(separator: ",")
            let k = idGesto(ck)
            ultimoGestoAlle = Date()
            let r = await store.motore.chiedi(["cose", "progetto", task.joined(separator: ","), id, "--una-volta", k], scadenza: Self.scadenza)
            store.coseCambiateFuori()
            let e = try? JSONDecoder().decode(EsitoCosa.self, from: r.dati)
            if e != nil, !r.scaduto { idGesti[ck] = nil }
            if e?.ok == true {
                fatte.task = task.count
                annulla.append(["cose", "annulla", "--gruppo", k])
            } else {
                errore = t("task_non_messe", L.l("Le task non sono entrate in «{nome}».", "The tasks did not go into “{nome}”."), ["nome": nome])
            }
        }
        for k in chiavi where errore == nil {
            var argv = ["lega", id, k]


            if inAltri(k) { argv.append(sposta.contains(k) ? "--sposta" : "--debole") }
            let (g, r) = await scrivi(argv, store, chiave: argv.joined(separator: "|"))
            guard let g, g.ok else {
                errore = fraseErrore(g, r)
                break
            }
            if let a = g.annulla { annulla.append(a) }
            switch k.split(separator: ":").first {
            case "sessione": fatte.sessioni += 1
            case "pagina": fatte.pagine += 1
            case "cartella": fatte.cartelle += 1
            default: fatte.repo += 1
            }
        }
        let testo = fraseAggiunte(task: fatte.task, sessioni: fatte.sessioni, pagine: fatte.pagine, cartelle: fatte.cartelle,
                                  repo: fatte.repo, nome: nome)
        esito = EsitoProgetti(testo: errore.map { (annulla.isEmpty ? "" : testo + " ") + $0 } ?? testo, annulla: annulla,
                              errore: errore != nil)
        scrittoAlle = Date()
        rileggiDopo(store)
        return errore == nil
    }


    func inAltri(_ k: String) -> Bool {
        let tutte = (aggiungiLetto?.sessioni ?? []) + (aggiungiLetto?.pagine ?? []) + (aggiungiLetto?.cartelle ?? []) + (aggiungiLetto?.repo ?? [])
        return !(tutte.first { $0.chiave == k }?.in ?? []).isEmpty
    }




    nonisolated static func valoreJSON(_ s: String) -> String {
        (try? String(data: JSONEncoder().encode(s), encoding: .utf8)) ?? "\"\(s)\""
    }


    func mettiInElenco(_ id: String, nome: String, _ store: Store) async {
        await gesto(["dice", id, "fuori_campione", "false"], store,
                    esito: t("esito_in_elenco", L.l("«{nome}» ora è nell'elenco.", "“{nome}” is now in the list."), ["nome": nome]))
    }





    @discardableResult
    func priorita(_ id: String, _ livello: Int?, _ store: Store) async -> Bool {
        guard livello.map({ (0...3).contains($0) }) ?? true else { return false }
        return await gesto(["dice", id, "priorita", livello.map(String.init) ?? "null"], store) != nil
    }


    func rinomina(_ id: String, nome: String, _ store: Store) async -> Bool {
        let n = nome.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !n.isEmpty else { return false }
        return await gesto(["dice", id, "nome", Self.valoreJSON(n)], store,
                           esito: t("esito_rinomina", L.l("Ora si chiama «{nome}».", "Now it is called “{nome}”."), ["nome": n])) != nil
    }


    func spostaDentro(_ id: String, nome: String, in padre: ProgettoRif, _ store: Store) async -> Bool {
        await gesto(["dice", id, "padre", Self.valoreJSON(padre.id)], store,
                    esito: t("esito_sposta_dentro", L.l("«{nome}» ora è dentro «{padre}».", "“{nome}” is now inside “{padre}”."),
                             ["nome": nome, "padre": padre.nome])) != nil
    }


    func togliDalPadre(_ id: String, nome: String, _ store: Store) async -> Bool {
        await gesto(["dice", id, "padre", "null"], store) != nil
    }




    func tipoProposto(_ c: ChiusuraProposta) -> String {
        if let t = c.proposta?.tipo, tipiChiusura.contains(t) { return t }
        return c.ferma ? "lasciato" : "fatto"
    }



    func vaNelFoglio(_ c: ChiusuraProposta, _ tipo: String) -> Bool {
        tipo == "unito" && c.proposta?.superato_da?.id == nil
            || tipo == "superato" && c.proposta?.superato_da?.id == nil && !(c.proposta?.superato_testo ?? "").isEmpty
    }


    var sceltePerse: [String] {
        let ci = Set((elenco?.chiusure_proposte ?? []).map(\.id))
        return scelte.keys.filter { !ci.contains($0) }.sorted()
    }



    var taskNeiChiusi: Int {
        scelte.reduce(0) { n, s in
            if case .chiudi(let tipo) = s.value, taskScelta(s.key, tipo) == nil { return n + (riga(s.key)?.task_aperte ?? 0) }
            return n
        }
    }


    func arrivoTask(_ id: String, _ tipo: String) -> ProgettoRif? {
        ["superato", "unito"].contains(tipo) ? chiusura(id)?.proposta?.superato_da : nil
    }



    func taskScelta(_ id: String, _ tipo: String) -> String? {
        switch taskDecidere[id] {
        case "non_serve": "non_serve"
        case "sposta" where arrivoTask(id, tipo) != nil: "sposta"
        default: nil
        }
    }



    func taskDaDecidere(_ id: String, _ store: Store) async -> [String] {
        if schede[id]?.task == nil { await caricaScheda(id, store, anche: true) }
        return (schede[id]?.task?.aperte ?? []).filter { $0.personale != true }.map(\.id)
    }




    func scelteInOrdine() -> [(key: String, value: SceltaDecidere)] {
        var verso: [(String, String)] = []
        for (id, s) in scelte {
            if case .chiudi(let tipo) = s, ["superato", "unito"].contains(tipo),
               let d = chiusura(id)?.proposta?.superato_da?.id, d != id, case .chiudi = scelte[d] {
                verso.append((id, d))
            }
        }
        var rango: [String: Int] = [:]
        for _ in 0..<max(1, verso.count) {
            for (da, a) in verso { rango[a] = max(rango[a] ?? 0, (rango[da] ?? 0) + 1) }
        }
        return scelte.sorted { (rango[$0.key] ?? 0, $0.key) < (rango[$1.key] ?? 0, $1.key) }
    }




    func confermaScelte(_ store: Store) async {
        guard !inScrittura, !scelte.isEmpty, !store.modoIstantanea else { return }
        inScrittura = true
        defer { inScrittura = false }
        let ora = DateFormatter()
        ora.locale = Locale(identifier: L.inglese ? "en_GB" : "it_IT")
        ora.setLocalizedDateFormatFromTemplate("dMMMHHmm")
        let prova = t("prova_decidere", L.l("scelta tua nella vista Da decidere, {ora}", "your choice in the To decide view, {ora}"),
                      ["ora": ora.string(from: Date())])
        let perse = Set(sceltePerse)
        let ordine = scelteInOrdine()


        var taskDi: [String: [String]] = [:]
        for (id, s) in ordine {
            guard case .chiudi(let tipo) = s, taskScelta(id, tipo) != nil else { continue }
            if perse.contains(id) && !confermateSparite.contains(id) { continue }
            taskDi[id] = await taskDaDecidere(id, store)
        }
        var fatte = 0
        var taskFatte = 0
        var scritte: [ScrittaDecidere] = []
        var errore: String?
        for (id, s) in ordine {
            if perse.contains(id) && !confermateSparite.contains(id) { continue }
            let c = chiusura(id)
            let nome = c?.nome ?? riga(id)?.nome ?? ""
            let chiave = "decidere|\(id)|\(s)"

            var mie: [[String]] = []
            var argv: [String]?
            var spostati: SpostatiChiusura?
            var parola = ""
            switch s {
            case .chiudi(let tipo):


                parola = t("scritta_chiudi_tipo", L.l("progetto chiuso, {tipo}", "project closed, {tipo}"), ["tipo": parolaTipo(tipo)])
                let residuo = c?.proposta?.residuo.flatMap { $0.isEmpty ? nil : $0 }
                    ?? t("residuo_decidere", L.l("le tappe non fatte restano scritte nella scheda", "the steps not done stay written in the card"))
                argv = ["chiudi", id, tipo, "--prova", prova, "--residuo", residuo]
                if let d = c?.proposta?.superato_da?.id, ["superato", "unito"].contains(tipo) { argv! += ["--in", d] }


                if let ids = taskDi[id], !ids.isEmpty {
                    switch taskScelta(id, tipo) {
                    case "sposta": spostati = arrivoTask(id, tipo).map { SpostatiChiusura(task: ids, in: $0.id) }
                    case "non_serve": spostati = SpostatiChiusura(chiuse: ids)
                    default: break
                    }
                }
                if let sp = spostati, let j = try? JSONEncoder().encode(sp), let js = String(data: j, encoding: .utf8) {
                    argv! += ["--spostati", js]
                }

            case .tieni:
                parola = t("scritta_tieni", L.l("progetto tenuto aperto", "project kept open"))
                argv = ["tieni", id]
            case .pausa:
                parola = t("scritta_pausa", L.l("progetto in pausa", "project paused"))
                argv = ["pausa", id]
            case .riprendi:
                parola = t("scritta_riprendi", L.l("progetto ripreso con una task", "project picked up with a task"))


                let titolo = t("task_riprendere", L.l("Riprendere «{nome}»", "Pick up “{nome}” again"), ["nome": nome])
                let k = idGesto(chiave + "|task")
                let r = await store.motore.chiedi(["cose", "nuova", titolo, "progetto=\(id)", "--una-volta", k], scadenza: 30)

                store.coseCambiateFuori()
                let e = try? JSONDecoder().decode(EsitoCosa.self, from: r.dati)
                if e != nil, !r.scaduto { idGesti[chiave + "|task"] = nil }
                if e?.ok == true {
                    mie.append(["cose", "annulla", "--gruppo", k])
                } else {
                    errore = t("task_non_nata", L.l("La task per riprendere «{nome}» non è nata.", "The task to pick up “{nome}” was not created."),
                               ["nome": nome])
                }
                argv = ["tieni", id]
            case .nonSo: argv = nil
            }
            guard var a = argv else { continue }
            if let s = c?.stato_s { a += ["--era", s] }
            let (g, r) = await scrivi(a, store, chiave: chiave)
            if let g, g.ok {
                fatte += 1
                if let u = g.annulla { mie.append(u) }
                scelte[id] = nil
                taskDecidere[id] = nil
                confermateSparite.remove(id)

                if let sp = spostati {
                    if let x = await rimanda(sp, store, chiave: chiave) {
                        if errore == nil { errore = (nome.isEmpty ? "" : "«\(nome)»: ") + x }
                    } else {
                        taskFatte += (sp.task?.count ?? 0) + (sp.chiuse?.count ?? 0)
                    }
                }
            } else if errore == nil {
                errore = (nome.isEmpty ? "" : "«\(nome)»: ") + fraseErrore(g, r)
            }
            if !mie.isEmpty { scritte.append(ScrittaDecidere(id: id, nome: nome, parola: parola, annulla: mie)) }
        }
        var testo = t("scelte_scritte", L.l("Scritte {n} scelte.", "{n} choices written."), ["n": "\(fatte)"])
        if taskFatte > 0 {
            testo += " " + t("task_anche", L.l("Anche le task, {n}.", "The tasks too, {n}."), ["n": "\(taskFatte)"])
        }
        esito = EsitoProgetti(testo: errore.map { testo + " " + $0 } ?? testo, annulla: scritte.flatMap(\.annulla),
                              errore: errore != nil)
        scritteAdesso = scritte
        scrittoAlle = Date()
        rileggiDopo(store)
    }





    func apriInAttivita(_ id: String, nome: String, _ store: Store) {
        ritornoDaAttivita = ProgettoRif(id: id, nome: nome)
        vistaAttivitaPrima = store.coseVista
        if store.cose?.schede?.contains(where: { $0.id == "tutte" }) == true { store.coseVista = "tutte" }
        store.coseFiltroAlVolo = ["progetto": [id]]
        store.vaiA(.cose)
    }


    func tornaDaAttivita(_ store: Store) {
        guard let p = ritornoDaAttivita else { return }
        ritornoDaAttivita = nil
        store.coseFiltroAlVolo["progetto"] = nil
        if let v = vistaAttivitaPrima { store.coseVista = v }
        vistaAttivitaPrima = nil
        linguette[p.id] = "task"
        store.vaiA(.progetti)
        apriIntera(p.id, store)
    }


    func apriDaTask(progetto id: String, task: String, _ store: Store) {
        daAttivita = task
        linguette[id] = "task"
        vista = .avanzamento
        intero = id
        scelto = riga(id) != nil ? id : scelto
        store.vaiA(.progetti)
        guard !store.modoIstantanea else { return }

        Task { await caricaSchedaSeServe(id, store) }
    }
}
