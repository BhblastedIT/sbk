import Foundation
import os
import Observation






@MainActor
@Observable
final class PlaudStore {
    static let condiviso = PlaudStore()

    var dati: Plaud?

    var testiSenzaDati: [String: String] = [:]
    var errore: String?
    var inLettura = false

    var modulo = "modello"
    var cerca = ""
    var soloIndizi = false

    var mostrate = PlaudStore.passo
    static let passo = 50



    static let sa = "domande,modello,tre"


    private(set) var gesti: [String: GestoDomanda] = [:]

    @ObservationIgnored private var lettoAlle: Date?
    @ObservationIgnored private var inLetturaDal: Date?

    @ObservationIgnored private var daRileggere = false
    @ObservationIgnored private var gestoDiProvaFatto = false




    func t(_ chiave: String) -> String { dati?.testi[chiave] ?? testiSenzaDati[chiave] ?? TestiMancanti.manca(chiave) }
    func t(_ chiave: String, _ altrimenti: String) -> String { dati?.t(chiave, altrimenti) ?? testiSenzaDati[chiave] ?? altrimenti }



    func carica(_ store: Store, forza: Bool = false) async {
        if dati == nil { caricaCache() }


        if inLettura, let dal = inLetturaDal, Date().timeIntervalSince(dal) > 120 { inLettura = false }
        guard !inLettura else {
            if forza { daRileggere = true }
            return
        }
        if !forza, dati != nil, let l = lettoAlle, Date().timeIntervalSince(l) < 60 { return }
        inLettura = true
        inLetturaDal = Date()
        defer { inLettura = false }
        repeat {
            daRileggere = false
            await leggi(store)
        } while daRileggere
        if store.modoIstantanea, !gestoDiProvaFatto {
            gestoDiProvaFatto = true
            await gestoDaIstantanea(store)
        }
    }

    private func leggi(_ store: Store) async {
        let r = await store.motore.chiedi(["plaud", "--sa", PlaudStore.sa], scadenza: 60)
        if let testa = try? JSONDecoder().decode(PlaudTesta.self, from: r.dati) {
            if testa.ok, let nuovo = (try? JSONDecoder().decode(Plaud.self, from: r.dati)) {
                dati = nuovo
                errore = nil
                lettoAlle = Date()
                allineaGesti()
                if !store.modoIstantanea && !Store.senzaCache { salvaCache(r.dati, lingua: r.lingua) }
                return
            }
            testiSenzaDati = testa.testi ?? [:]
            errore = testa.errore



            if !r.errori.isEmpty { PlaudStore.registro.error("plaud: \(String(r.errori.suffix(400)), privacy: .public)") }
        }
        if errore == nil {
            if dati == nil {
                errore = L.l("Le misure dei Plaud non si leggono. Il motore non ha risposto come doveva.", "The Plaud measurements cannot be read. The engine did not respond as it should.")
            } else {

                errore = L.l("Le misure non si sono rilette. Quelle che vedi sono l'ultima copia.", "The measurements were not re-read. What you see is the last copy.")
            }
            PlaudStore.registro.error("plaud: \(String(r.errori.suffix(400)), privacy: .public)")
        }
    }

    static let registro = Logger(subsystem: "local.sbk.secondbrain", category: "plaud")




    private(set) var gestiVoce: [String: EsitoDomanda] = [:]

    func esitoVoce(_ v: SpeakerModelloPlaud) -> EsitoDomanda? { v.chiave.flatMap { gestiVoce[$0] } }



    func rispondiVoce(_ v: SpeakerModelloPlaud, esito: String, nome: String? = nil, _ store: Store) async {
        await gestoVoce(v, esito: esito, nome: nome, store)
        await carica(store, forza: true)
    }


    func confermaTutte(_ voci: [SpeakerModelloPlaud], _ store: Store) async {
        for v in voci where v.puo("si") { await gestoVoce(v, esito: "si", nome: nil, store) }
        await carica(store, forza: true)
    }

    func annullaVoce(_ v: SpeakerModelloPlaud, _ store: Store) async {
        guard let k = v.chiave, gestiVoce[k] != .inCorso else { return }
        gestiVoce[k] = .inCorso
        let r = await store.motore.chiedi(["plaud", "annulla", k], scadenza: 60)
        gestiVoce[k] = esitoMotore(r) { .tolta($1) }
        await carica(store, forza: true)
    }

    private func gestoVoce(_ v: SpeakerModelloPlaud, esito: String, nome: String?, _ store: Store) async {
        guard let k = v.chiave, let f = v.file_id, gestiVoce[k] != .inCorso else { return }
        gestiVoce[k] = .inCorso
        var argomenti = ["plaud", "voce", f, v.speaker, "--esito", esito]
        if let p = v.nome_pieno, !p.isEmpty { argomenti += ["--proposto", p] }
        if let n = nome { argomenti += ["--nome", n] }
        let r = await store.motore.chiedi(argomenti, scadenza: 60)
        gestiVoce[k] = esitoMotore(r) { .scritta(id: $0.id ?? k, frase: $1) }
    }

    private func esitoMotore(_ r: Motore.Risposta, _ andata: (RispostaMotorePlaud, String) -> EsitoDomanda) -> EsitoDomanda {
        let nonSo = t("domande_non_so_se_andata", L.l("Non so se è andata. Rileggo le domande.", "I don't know if it went through. I'm re-reading the questions."))
        guard let e = try? JSONDecoder().decode(RispostaMotorePlaud.self, from: r.dati), let registrata = e.registrata else {
            if !r.errori.isEmpty { FileHandle.standardError.write("plaud: \(r.errori.suffix(400))\n".data(using: .utf8)!) }
            return .nonSo(nonSo)
        }
        let frase = e.messaggio?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        if registrata && e.ok { return andata(e, frase) }
        return .errore(frase.isEmpty ? t("domande_non_andata", L.l("Non è andata. Riprova.", "It didn't go through. Try again.")) : frase)
    }






    func rispondi(_ d: DomandaPlaud, _ scelta: RispostaDomanda, _ store: Store) async {
        await gesto(d, scelta, store)
        await carica(store, forza: true)
    }


    func annulla(_ d: DomandaPlaud, _ store: Store) async {
        await gestoAnnulla(d, store)
        await carica(store, forza: true)
    }

    func inCorso(_ d: DomandaPlaud) -> Bool { gesti[d.id]?.esito == .inCorso }

    private func gesto(_ d: DomandaPlaud, _ scelta: RispostaDomanda, _ store: Store) async {
        guard !inCorso(d) else { return }
        segna(d, .inCorso)
        let r = await store.motore.chiedi(["plaud", "rispondi", d.id] + scelta.argomenti, scadenza: 60)
        segna(d, esito(r, d) { .scritta(id: $0.id ?? d.id, frase: $1) })
    }

    private func gestoAnnulla(_ d: DomandaPlaud, _ store: Store) async {
        guard !inCorso(d) else { return }

        let id: String
        if case .scritta(let i, _) = gesti[d.id]?.esito { id = i } else { id = d.risposta?.id ?? d.id }
        segna(d, .inCorso, annulla: true)
        let r = await store.motore.chiedi(["plaud", "annulla", id], scadenza: 60)
        segna(d, esito(r, d) { .tolta($1) }, annulla: true)
    }


    private func esito(_ r: Motore.Risposta, _ d: DomandaPlaud,
                       _ andata: (RispostaMotorePlaud, String) -> EsitoDomanda) -> EsitoDomanda {
        let nonSo = t("domande_non_so_se_andata", L.l("Non so se è andata. Rileggo le domande.", "I don't know if it went through. I'm re-reading the questions."))
        guard let e = try? JSONDecoder().decode(RispostaMotorePlaud.self, from: r.dati), let registrata = e.registrata else {
            if !r.errori.isEmpty { FileHandle.standardError.write("plaud: \(r.errori.suffix(400))\n".data(using: .utf8)!) }
            return .nonSo(nonSo)
        }
        let frase = e.messaggio?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        if registrata && e.ok { return andata(e, frase) }
        return .errore(frase.isEmpty ? t("domande_non_andata", L.l("Non è andata. Riprova.", "It didn't go through. Try again.")) : frase)
    }

    private func segna(_ d: DomandaPlaud, _ esito: EsitoDomanda, annulla: Bool = false) {
        let posto = gesti[d.id]?.posto ?? domandeAVista.firstIndex { $0.id == d.id } ?? 0
        gesti[d.id] = GestoDomanda(domanda: d, posto: posto, annulla: annulla, esito: esito)
    }


    private func allineaGesti() {
        guard let righe = dati?.domande?.righe else { return }
        for (id, g) in gesti {
            guard let nuova = righe.first(where: { $0.id == id }) else { continue }
            guard case .nonSo = g.esito else { continue }
            let esito: EsitoDomanda = switch (nuova.risposta, g.annulla) {
            case (let s?, false): .scritta(id: s.id, frase: s.frase)


            case (nil, false): .nonSo(t("domande_non_so_riletta", L.l("Non so se è andata. Ho riletto, la domanda è ancora aperta.", "I don't know if it went through. I re-read, the question is still open.")))
            case (_?, true): .nonSo(t("domande_non_so_annulla", L.l("Non so se è andata. Ho riletto, la risposta c'è ancora.", "I don't know if it went through. I re-read, the answer is still there.")))
            case (nil, true): .tolta("")
            }
            gesti[id] = GestoDomanda(domanda: nuova, posto: g.posto, annulla: g.annulla, esito: esito)
        }
    }



    var domandeAVista: [DomandaPlaud] {
        var righe = dati?.domande?.righe ?? []
        for g in gesti.values.sorted(by: { $0.posto < $1.posto }) where !righe.contains(where: { $0.id == g.domanda.id }) {
            righe.insert(g.domanda, at: min(g.posto, righe.count))
        }
        return righe
    }


    var domandeGiaRisposte: [DomandaPlaud] { domandeAVista.filter { $0.risposta != nil && gesti[$0.id] == nil } }



    func domandeInElenco(_ n: Int) -> (righe: [DomandaPlaud], altre: Int) {
        var aperte = 0
        var altre = 0
        let righe = domandeAVista.filter { d in
            if d.risposta != nil && gesti[d.id] == nil { return false }
            if case .scritta = gesti[d.id]?.esito { return true }
            aperte += 1


            if aperte <= n || gesti[d.id] != nil { return true }
            altre += 1
            return false
        }
        return (righe, altre)
    }




    private func gestoDaIstantanea(_ store: Store) async {
        guard store.modoIstantanea, let gesti = ProcessInfo.processInfo.environment["SB_PLAUD_GESTO"],
              FileManager.default.fileExists(atPath: store.radice + "/RADICE-FINTA") else { return }
        for g in gesti.split(separator: ";") {
            let p = g.split(separator: "|").map(String.init)
            guard p.count > 1, let d = domandeAVista.first(where: { $0.id == p[0] }) else { continue }
            if p[1] == "annulla" {
                await gestoAnnulla(d, store)
            } else {
                await gesto(d, RispostaDomanda(esito: p[1], scelta: p[1] == "scelta" ? Int(p.last ?? "") : nil,
                                               nome: p[1] == "altro" ? p.last : nil), store)
            }
            await leggi(store)
        }
    }



    private var fileCache: URL {
        let base = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("local.sbk.secondbrain", isDirectory: true)
        try? FileManager.default.createDirectory(at: base, withIntermediateDirectories: true)
        return base.appendingPathComponent("ultimo-plaud.json")
    }

    private func caricaCache() {



        guard !Store.senzaCache, !Store.bancoConStatoFinto, Store.copiaInLingua(fileCache, L.corrente),
              let d = try? Data(contentsOf: fileCache),
              let vecchio = try? JSONDecoder().decode(Plaud.self, from: d), vecchio.ok else { return }
        dati = vecchio
    }


    private func salvaCache(_ d: Data, lingua: String? = nil) {
        guard (try? d.write(to: fileCache, options: .atomic)) != nil else { return }
        Store.scriviLingua(accantoA: fileCache, lingua ?? L.corrente)
    }


    var righeFiltrate: [RegistrazionePlaud] {
        guard let righe = dati?.da_nominare.righe else { return [] }
        let q = cerca.trimmingCharacters(in: .whitespaces)
        return righe.filter { r in
            (!soloIndizi || r.con_indizi)
                && (q.isEmpty || r.titolo.localizedStandardContains(q) || r.contesto.localizedStandardContains(q)
                    || r.indizi.localizedStandardContains(q) || r.data.localizedStandardContains(q))
        }
    }
}




struct PlaudTesta: Codable {
    let ok: Bool
    let errore: String?
    let testi: [String: String]?
}

struct Plaud: Codable, Hashable {
    let ok: Bool
    let generato: String
    let letto: String
    let obiettivo: ObiettivoPlaud
    let moduli: [ModuloPlaud]
    let numeri: [NumeroPlaud]
    let livelli: [LivelloPlaud]

    let indizi: [IndizioPlaud]?
    let fiducia: [FasciaFiduciaPlaud]?
    let mesi: [MesePlaud]
    let storia: [GiroPlaud]

    let storia_giri: Int?
    let storia_altri: String?
    let da_nominare: DaNominarePlaud
    let fuori: FuoriPlaud
    let perche: PerchePlaud

    let metodo: MetodoPlaud?
    let attivita: [AttivitaPlaud]

    let modello: ModelloPlaud?

    let lavoro: LavoroPlaud?

    let domande: DomandePlaud?

    let attivita_aggiornato: String?
    let testi: [String: String]

    let testa: TestaChiParla?
    let dentro_lavoro: [String]?



    func t(_ chiave: String) -> String { testi[chiave] ?? TestiMancanti.manca(chiave) }

    func t(_ chiave: String, _ altrimenti: String) -> String {
        testi[chiave].flatMap { $0.isEmpty ? nil : $0 } ?? altrimenti
    }



    func data(di modulo: String) -> String {
        if let d = moduli.first(where: { $0.id == modulo })?.letto, !d.isEmpty { return d }
        switch modulo {
        case "metodo": return metodo?.aggiornato ?? ""
        case "perche": return perche.aggiornato
        case "attivita": return attivita_aggiornato ?? ""
        case "modello": return modello?.aggiornato ?? ""
        case "lavoro": return lavoro?.aggiornato ?? ""
        case "domande": return domande?.aggiornato ?? ""
        default: return letto
        }
    }
}


struct Tollerante<T: Codable & Hashable>: Codable, Hashable {
    let valore: T?

    init(from decoder: Decoder) throws { valore = try? T(from: decoder) }

    func encode(to encoder: Encoder) throws { try valore?.encode(to: encoder) }
}

extension KeyedDecodingContainer {

    func decodeIfPresent(_ tipo: DomandePlaud.Type, forKey chiave: Key) throws -> DomandePlaud? {
        try? decode(tipo, forKey: chiave)
    }
}


struct DomandePlaud: Codable, Hashable {
    let frase: String
    let aggiornato: String

    let totale: Int?

    let altre: String
    let righe: [DomandaPlaud]

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        frase = (try? c.decode(String.self, forKey: .frase)) ?? ""
        aggiornato = (try? c.decode(String.self, forKey: .aggiornato)) ?? ""
        totale = try? c.decode(Int.self, forKey: .totale)
        altre = (try? c.decode(String.self, forKey: .altre)) ?? ""
        righe = try c.decode([Tollerante<DomandaPlaud>].self, forKey: .righe).compactMap(\.valore)
    }
}

struct DomandaPlaud: Codable, Hashable, Identifiable {
    let id: String

    let tipo: String
    let domanda: String
    let titolo: String
    let data: String
    let speaker: String
    let minuti: String

    let proposto: String
    let scelte: [String]
    let scena: String
    let frase: String
    let minuto: String

    let da: String
    let link: String

    let esiti: [String]?
    let risposta: RispostaDataPlaud?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func s(_ k: CodingKeys) -> String { (try? c.decodeIfPresent(String.self, forKey: k)) ?? "" }
        id = try c.decode(String.self, forKey: .id)
        domanda = try c.decode(String.self, forKey: .domanda)
        tipo = s(.tipo).isEmpty ? "voce" : s(.tipo)
        titolo = s(.titolo)
        data = s(.data)
        speaker = s(.speaker)
        minuti = s(.minuti)
        proposto = s(.proposto)
        scelte = (try? c.decodeIfPresent([String].self, forKey: .scelte)) ?? []
        scena = s(.scena)
        frase = s(.frase)
        minuto = s(.minuto)
        da = s(.da)
        link = s(.link)
        esiti = try? c.decodeIfPresent([String].self, forKey: .esiti)
        risposta = try? c.decodeIfPresent(RispostaDataPlaud.self, forKey: .risposta)
    }
}


struct RispostaDataPlaud: Codable, Hashable {
    let id: String
    let frase: String
}


struct RispostaDomanda: Hashable {
    let esito: String
    var scelta: Int?
    var nome: String?

    var argomenti: [String] {
        ["--esito", esito] + (scelta.map { ["--scelta", "\($0)"] } ?? []) + (nome.map { ["--nome", $0] } ?? [])
    }
}


struct RispostaMotorePlaud: Codable {
    let ok: Bool
    let registrata: Bool?
    let id: String?
    let messaggio: String?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        ok = (try? c.decode(Bool.self, forKey: .ok)) ?? false
        registrata = try? c.decodeIfPresent(Bool.self, forKey: .registrata)
        id = try? c.decodeIfPresent(String.self, forKey: .id)
        messaggio = try? c.decodeIfPresent(String.self, forKey: .messaggio)
    }
}

enum EsitoDomanda: Hashable {
    case inCorso

    case scritta(id: String, frase: String)
    case tolta(String)
    case nonSo(String)
    case errore(String)
}

struct GestoDomanda: Hashable {
    let domanda: DomandaPlaud

    let posto: Int

    let annulla: Bool
    let esito: EsitoDomanda
}



struct ModelloPlaud: Codable, Hashable {
    let in_breve: String
    let aggiornato: String
    let passi: [PassoModelloPlaud]
    let misure: [MisuraModelloPlaud]
    let limiti: [String]
    let registrazioni: [RegistrazioneModelloPlaud]
}

struct PassoModelloPlaud: Codable, Hashable, Identifiable {
    let n: Int
    let passo: String
    let dettaglio: String
    var id: Int { n }
}

struct MisuraModelloPlaud: Codable, Hashable, Identifiable {
    let id: String
    let cosa: String
    let prima: String
    let dopo: String

    let esito: String?
}

struct RegistrazioneModelloPlaud: Codable, Hashable, Identifiable {
    let id: String
    let titolo: String
    let data: String
    let link: String
    let voci: [SpeakerModelloPlaud]

    let ricordo: RicordoPlaud?
}


struct RicordoPlaud: Codable, Hashable {
    let quando: String
    let dove: String
    let giornata: [ImpegnoPlaud]
    let periodo: String
    let viaggio: String
}

struct ImpegnoPlaud: Codable, Hashable {
    let ora: String
    let testo: String

    let durante: Bool
}

struct SpeakerModelloPlaud: Codable, Hashable, Identifiable {
    let id: String
    let speaker: String
    let minuti: String
    let nome: String
    let corsia: String
    let tinta: String
    let perche: String
    let segni: [String]


    let nome_pieno: String?
    let file_id: String?
    let chiave: String?
    let azioni: [String]?
    let annullabile: Bool?

    func puo(_ esito: String) -> Bool { azioni?.contains(esito) == true }
}

struct ObiettivoPlaud: Codable, Hashable {
    let frase: String
    let parole_di_owner: String
    let metodo: String
}

struct ModuloPlaud: Codable, Hashable, Identifiable {
    let id: String
    let nome: String
    let conteggio: String
    let aiuto: String

    let letto: String?


    var etichetta: String { conteggio.isEmpty ? nome : "\(nome)  \(conteggio)" }
}

struct NumeroPlaud: Codable, Hashable, Identifiable {
    let id: String
    let cifra: String
    let parola: String
    let aiuto: String

    let segnale: Bool?
}

struct LivelloPlaud: Codable, Hashable, Identifiable {
    let id: String
    let nome: String
    let minuti: Int
    let voci: Int
    let frazione: Double
    let cifre: String
    let pct: String
    let aiuto: String
}

struct IndizioPlaud: Codable, Hashable, Identifiable {
    let id: String
    let indizio: String
    let perche: String
    let partenza: String
    let giusti: String
    let sbagliati: String
    let peso: String
    let valore: Double
    let verificato: Bool
}

struct FasciaFiduciaPlaud: Codable, Hashable, Identifiable {
    let id: String
    let fascia: String
    let speaker: String
    let frazione: Double

    let livello: Int
}

struct TestaChiParla: Codable, Hashable {
    let frase: String
    let totale: Int
    let pezzi: [PezzoTesta]
    let domande: Int
    let domande_frase: String
    let domande_in_tutto: String
}

struct PezzoTesta: Codable, Hashable, Identifiable {
    let id: String
    let etichetta: String
    let n: Int
    let cifra: String
    let tinta: String
}

struct MesePlaud: Codable, Hashable, Identifiable {
    let id: String
    let etichetta: String
    let pct_senza_nome: Double
    let pct_solidi: Double

    let pct_letti: Double?
    let aiuto: String
}

struct GiroPlaud: Codable, Hashable, Identifiable {
    let id: String
    let quando: String
    let senza_nome: String
    let solidi: String
    let sospetti: String
    let verificate: String
    let fuori: String
    let confronto: String
}

struct RegistrazionePlaud: Codable, Hashable, Identifiable {
    let id: String
    let titolo: String
    let data: String
    let durata: String
    let numeri: String
    let contesto: String

    let indizi: String
    let con_indizi: Bool
    let fonte: String
    let link: String

    let una_voce_sola: Bool

    let stato: String
    let stato_tinta: String

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decode(String.self, forKey: .id)
        titolo = try c.decode(String.self, forKey: .titolo)
        data = try c.decode(String.self, forKey: .data)
        durata = try c.decode(String.self, forKey: .durata)
        numeri = try c.decode(String.self, forKey: .numeri)
        contesto = try c.decode(String.self, forKey: .contesto)
        link = try c.decode(String.self, forKey: .link)

        indizi = try c.decodeIfPresent(String.self, forKey: .indizi) ?? ""
        con_indizi = try c.decodeIfPresent(Bool.self, forKey: .con_indizi) ?? false
        fonte = try c.decodeIfPresent(String.self, forKey: .fonte) ?? ""
        una_voce_sola = try c.decodeIfPresent(Bool.self, forKey: .una_voce_sola) ?? false
        stato = (try? c.decodeIfPresent(String.self, forKey: .stato)) ?? ""
        stato_tinta = (try? c.decodeIfPresent(String.self, forKey: .stato_tinta)) ?? ""
    }
}


struct GruppoPianoPlaud: Codable, Hashable, Identifiable {
    let id: String
    let gruppo: String
    let come: String
    let voci: String
    let ore: String
}

struct TotalePianoPlaud: Codable, Hashable {
    let voci: String
    let ore: String
}

struct DaNominarePlaud: Codable, Hashable {

    let piano: [GruppoPianoPlaud]?
    let piano_totale: TotalePianoPlaud?
    let totale: Int
    let con_indizi: Int
    let frase: String
    let contesto: String

    let frase_lavoro: String?
    let righe: [RegistrazionePlaud]
}

struct FuoriPlaud: Codable, Hashable {
    let numeri: [NumeroPlaud]
    let frase: String
    let righe: [RegistrazionePlaud]
}

struct FattoPlaud: Codable, Hashable {
    let cosa: String
    let prova: String
}

struct PerchePlaud: Codable, Hashable {
    let aggiornato: String
    let in_breve: String
    let fatti: [FattoPlaud]
    let aperto: [String]
    let conseguenza: String
}

struct PassoMetodoPlaud: Codable, Hashable, Identifiable {
    let id: String
    let n: Int
    let passo: String
    let parole: String
    let quando: String
}

struct MetodoPlaud: Codable, Hashable {
    let aggiornato: String
    let in_breve: String
    let passi: [PassoMetodoPlaud]
    let scoperte: [String]
}

struct AttivitaPlaud: Codable, Hashable, Identifiable {
    let id: String
    let n: Int
    let cosa: String
    let stato: String
    let tinta: String
    let quando: String
    let esito: String
}



struct LavoroPlaud: Codable, Hashable {
    let in_breve: String
    let aggiornato: String
    let obiettivo: Int
    let da_fare: Int

    let fatto: [NumeroPlaud]?
    let mesi: [MeseLavoroPlaud]

    let frase_mesi: String?
    let fatica: [FaticaPlaud]
    let frase_fatica: String
    let giorni: [GiornoLavoroPlaud]
    let prossimo: [ProssimaPlaud]
}

struct MeseLavoroPlaud: Codable, Hashable, Identifiable {
    let id: String
    let etichetta: String
    let nomi: Int
    let in_parte: Int
    let lette: Int
    let da_fare: Int

    let vuote: Int?
    let aiuto: String
}

struct FaticaPlaud: Codable, Hashable, Identifiable {
    let id: String
    let chi: String
    let tipo: String
    let giuste: Int
    let sbagliate: Int
    let senza_nome: Int
    let aiuto: String
}

struct GiornoLavoroPlaud: Codable, Hashable, Identifiable {
    let id: String
    let etichetta: String
    let partite: Int
    let lette: Int
}

struct ProssimaPlaud: Codable, Hashable, Identifiable {
    let id: String
    let titolo: String
    let data: String
    let tipo: String
    let durata: String
    let voci: Int
    let link: String
}





enum TempoPlaud {
    private static let nomiIt = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]

    private static let nomiEn = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    private static var nomi: [String] { L.inglese ? nomiEn : nomiIt }


    static func mesi(_ ids: [String]) -> [String] {
        let numeri = ids.compactMap(mese)
        guard numeri.count == ids.count, let a = numeri.min(), let b = numeri.max(), b - a < 600 else { return ids }
        return (a...b).map { String(format: "%04d-%02d", $0 / 12, $0 % 12 + 1) }
    }


    static func etichettaMese(_ id: String) -> String {
        guard let n = mese(id) else { return id }
        return "\(nomi[n % 12]) \(String(format: "%02d", n / 12 % 100))"
    }


    static func giorni(_ ids: [String]) -> [String] {
        let date = ids.compactMap { forma.date(from: $0) }
        guard date.count == ids.count, let a = date.min(), let b = date.max() else { return ids }
        let quanti = Int((b.timeIntervalSince(a) / 86_400).rounded())
        guard quanti < 800 else { return ids }
        return (0...quanti).map { forma.string(from: a.addingTimeInterval(Double($0) * 86_400)) }
    }


    static func etichettaGiorno(_ id: String) -> String {
        guard forma.date(from: id) != nil else { return id }
        return "\(id.suffix(2))/\(id.dropFirst(5).prefix(2))"
    }

    private static func mese(_ id: String) -> Int? {
        let p = id.split(separator: "-")
        guard p.count == 2, p[0].count == 4, let a = Int(p[0]), let m = Int(p[1]), (1...12).contains(m) else { return nil }
        return a * 12 + m - 1
    }


    private static let forma: DateFormatter = {
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = TimeZone(identifier: "UTC")
        f.dateFormat = "yyyy-MM-dd"
        f.isLenient = false
        return f
    }()
}
