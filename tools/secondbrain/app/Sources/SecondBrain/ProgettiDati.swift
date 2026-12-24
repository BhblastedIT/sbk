import Foundation
import Observation
import os
















struct ElencoProgetti: Codable, Equatable {
    let ok: Bool
    var letto_alle: String?
    let testi: [String: String]?
    let aspettano_te: Int?

    var tocchi_a_te: Int? = nil

    let aiuto_numero: String?
    let progetti: Int?


    var conta_tutti: String? = nil
    let aree: [AreaProgetti]?

    var domande_senza_progetto: DomandeSenzaProgetto? = nil
    let guasti: String?
    let errore: String?

    let dettaglio: String?


    var chiusure_proposte: [ChiusuraProposta]? = nil

    var da_collegare: [CosaDaCollegare]? = nil

    var chiusi: AreaProgetti? = nil

    var riservati: AreaProgetti? = nil

    var scartate: [CosaScartata]? = nil


    var nomi_progetti: [NomeProgetto]? = nil


    var task_senza_progetto: TaskSenzaProgetto? = nil



    var ordini: [OrdineProgetti]? = nil
    var ordine_di_partenza: String? = nil
    var conti_priorita: [String: Int]? = nil



    var conti_situazioni: [String: Int]? = nil

    var indice_firma: String? = nil


    func t(_ chiave: String, _ ripiego: String, _ valori: [String: String] = [:]) -> String {
        ProgettiDati.riempi(testi?[chiave] ?? ripiego, valori)
    }
}



struct VoceTaskSfusa: Codable, Hashable, Identifiable {
    struct Stato: Codable, Hashable {
        var chiave: String? = nil
        var nome: String? = nil
    }
    let id: String
    let titolo: String
    var area: String? = nil
    var area_nome: String? = nil
    var personale: Bool? = nil
    var stato: Stato? = nil
    var priorita: String? = nil
    var scadenza: String? = nil
}


struct TaskSenzaProgetto: Codable, Hashable {
    struct PerArea: Codable, Hashable {
        let area: String
        let nome: String
        let n: Int
    }
    let conta: Int
    var per_area: [PerArea]? = nil
    var voci: [VoceTaskSfusa]? = nil
}



struct VoceAggiungi: Codable, Hashable, Identifiable {
    let chiave: String
    let nome: String
    var quando: String? = nil
    var dove: String? = nil
    var viva: Bool? = nil
    var `in`: [ProgettoRif]? = nil
    var qui: Bool? = nil
    var id: String { chiave }
}


struct RispostaAggiungi: Codable {
    let ok: Bool
    var letto_alle: String? = nil
    var lettura_riusata: Bool? = nil
    var per: ProgettoRif? = nil
    var task: [VoceTaskSfusa]? = nil
    var sessioni: [VoceAggiungi]? = nil
    var pagine: [VoceAggiungi]? = nil
    var cartelle: [VoceAggiungi]? = nil
    var repo: [VoceAggiungi]? = nil
    var errore: String? = nil
}


struct DomandeSenzaProgetto: Codable, Hashable {
    let titolo: String
    let aiuto: String?
    let conta: String?
    let voci: [DomandaSenzaProgetto]

    var riservate: String? = nil
}


struct DomandaSenzaProgetto: Codable, Hashable {
    let domanda: String
    let da_dove: String?
    let dal: String?

    var chiave: String? = nil

    var progetti_possibili: [ProgettoRif]? = nil

    var forte_su: [ProgettoRif]? = nil
}


struct ProgettoRif: Codable, Hashable, Identifiable {
    let id: String
    let nome: String
}



struct SegnaleChiusura: Codable, Hashable {
    let testo: String
    var tipo: String? = nil
    var quando: String? = nil
    var prova: String? = nil
}



struct PropostaChiusura: Codable, Hashable {
    var tipo: String? = nil
    var residuo: String? = nil
    var superato_da: ProgettoRif? = nil
    var da_rileggere: Bool? = nil

    var superato_testo: String? = nil

    var letta: String? = nil
}



struct NomeProgetto: Codable, Hashable {
    let id: String
    let nome: String
    var piegato: String? = nil
}

struct CosaScartata: Codable, Hashable, Identifiable {
    var tipo: String? = nil
    let nome: String
    var quando: String? = nil
    var chiavi: [String]? = nil
    var id: String { (chiavi ?? []).joined(separator: ",") + "|" + nome }
}



struct SpostatiChiusura: Codable, Hashable {
    struct Mossa: Codable, Hashable {
        var chiave: String? = nil
        var forte: Bool? = nil
    }
    var chiavi: [Mossa]? = nil

    var task: [String]? = nil
    var `in`: String? = nil
    var chiuse: [String]? = nil
}


struct ChiusuraDetta: Codable, Hashable {
    var tipo: String? = nil
    var parola: String? = nil
    var prova: String? = nil
    var residuo: String? = nil
    var `in`: ProgettoRif? = nil
    var quando: String? = nil
    var spostati: SpostatiChiusura? = nil
}


struct ChiusuraProposta: Codable, Hashable, Identifiable {
    let id: String
    let nome: String
    var area: String? = nil
    var padre: ProgettoRif? = nil
    var percentuale: Int? = nil
    var di_che_cosa: String? = nil
    var ultima: TestataProgetto.Ultima? = nil
    var segnali: [SegnaleChiusura]? = nil
    var proposta: PropostaChiusura? = nil
    var stato_s: String? = nil

    var dove_si_arriva: String? = nil
    var segmenti: [SegmentoTappa]? = nil

    var fermo: Bool? = nil

    var rimesso_a_vista: Bool? = nil

    var da_misurare: Bool? = nil
    var parola: String? = nil


    var priorita: PrioritaProgetto? = nil


    var cifra: String? {
        if let p = percentuale { return "\(p)%" }
        if da_misurare == true { return parola ?? L.l("da misurare", "not measured yet") }
        return nil
    }


    var ferma: Bool { fermo ?? (segnali?.contains { $0.tipo == "fermo" } == true) }

    var maiPartita: Bool { ferma && padre != nil && ultima == nil }

    var rimessoFermo: Bool { rimesso_a_vista == true && ferma && !maiPartita }
}



struct CosaDaCollegare: Codable, Hashable, Identifiable {
    struct Anche: Codable, Hashable {
        var tipo: String? = nil
        let nome: String
    }
    struct Proposta: Codable, Hashable, Identifiable {
        let id: String
        let nome: String
        var perche: String? = nil
    }
    var chiavi: [String]? = nil
    let tipo: String
    let nome: String
    var quando: String? = nil
    var prova: String? = nil
    var da_confermare: Bool? = nil
    var anche: [Anche]? = nil
    var proposta: [Proposta]? = nil

    var chiavi_scarta: [String]? = nil


    var apre: String? = nil

    var riassunto: String? = nil


    var parere: String? = nil
    var id: String { (chiavi?.first ?? tipo) + "|" + nome + "|" + (quando ?? "") }



    var genere: String {
        let k = chiavi?.first ?? ""
        for g in ["sessione", "pagina", "cartella", "tema"] where k.hasPrefix(g + ":") { return g }
        return "richiesta"
    }
}



struct AdessoProgetto: Codable, Hashable {
    var testo: String
    var chi: String? = nil
    var altre: Int? = nil
    var da_rileggere: Bool? = nil

    var tocca_a_te: Bool? = nil

    var tocca_a_te_task: TaskToccaATe? = nil

    init(from decoder: Decoder) throws {
        if let s = try? decoder.singleValueContainer().decode(String.self) {
            testo = s
            return
        }
        let c = try decoder.container(keyedBy: CodingKeys.self)
        testo = try c.decode(String.self, forKey: .testo)
        chi = try c.decodeIfPresent(String.self, forKey: .chi)
        altre = try c.decodeIfPresent(Int.self, forKey: .altre)
        da_rileggere = try c.decodeIfPresent(Bool.self, forKey: .da_rileggere)
        tocca_a_te = try c.decodeIfPresent(Bool.self, forKey: .tocca_a_te)
        tocca_a_te_task = try c.decodeIfPresent(TaskToccaATe.self, forKey: .tocca_a_te_task)
    }
}



struct TaskToccaATe: Codable, Hashable {
    let id: String
    let titolo: String
    var priorita: String? = nil
    var scadenza: String? = nil
}


struct RispostaGesto: Codable {
    let ok: Bool
    var id: String? = nil
    var fatto: String? = nil
    var cambiato: Bool? = nil
    var stato_s: String? = nil
    var stato: TestataProgetto.StatoP? = nil
    var annulla: [String]? = nil
    var esito: String? = nil
    var errore: String? = nil
    var codice: String? = nil
    var forte_su: [ProgettoRif]? = nil
    var dettaglio: String? = nil

    var spostati: SpostatiChiusura? = nil

    var chiuso: Chiuso? = nil
    struct Chiuso: Codable {
        var spostati: SpostatiChiusura? = nil
        var `in`: String? = nil
    }
}


struct TaskDelProgetto: Codable, Hashable, Identifiable {
    struct Stato: Codable, Hashable {
        var chiave: String? = nil
        var nome: String? = nil
        var tipo: String? = nil
        var colore: String? = nil
        var segno: String? = nil
    }
    let id: String
    let titolo: String
    var stato: Stato? = nil
    var priorita: String? = nil
    var scadenza: String? = nil
    var ereditato: Bool? = nil
    var chiusa_il: String? = nil

    var progetto_nome: String? = nil

    var personale: Bool? = nil
}

struct TaskDellaScheda: Codable, Hashable {
    struct Conti: Codable, Hashable {
        var aperte: Int? = nil
        var chiuse: Int? = nil
    }
    var aperte: [TaskDelProgetto]? = nil
    var chiuse: [TaskDelProgetto]? = nil
    var conti: Conti? = nil

    var filtro: String? = nil

    var per_figlio: [PerFiglio]? = nil
    struct PerFiglio: Codable, Hashable, Identifiable {
        let id: String
        let nome: String
        var aperte: Int? = nil
    }
}


struct FattoStoria: Codable, Hashable {
    var quando: String? = nil
    let testo: String

    var tipo: String? = nil

    var chi: String? = nil
    var link: String? = nil

    var iso: String? = nil

    var giorno: String? = nil
}

struct AreaProgetti: Codable, Identifiable, Hashable {
    let nome: String
    let conta: String?
    let progetti: [RigaProgetto]
    var id: String { nome }
}

struct RigaProgetto: Codable, Identifiable, Hashable {
    let id: String
    let vecchio_id: String?
    let nome: String
    let nome_tuo: Bool?

    let stato: String
    let stato_parola: String
    let stato_dal: String?

    let aspetta_te: Bool?

    let dettaglio: String?
    let dettaglio_tipo: String?
    let percentuale: Int?
    let di_che_cosa: String?
    let segmenti: [SegmentoTappa]?
    let fase: String?
    let chip: String?
    let testata: TestataProgetto

    var stato_s: String? = nil

    var gesti: [String]? = nil
    var adesso: AdessoProgetto? = nil
    var task_aperte: Int? = nil
    var padre: ProgettoRif? = nil

    var figli: [RigaProgetto]? = nil

    var tocca_a_te: Bool? = nil

    var tocca_a_te_task: TaskToccaATe? = nil


    var da_misurare: Bool? = nil




    var priorita_ordine: Int? = nil
    var p0_dentro: P0Dentro? = nil
    var scadenza_vicina: ScadenzaVicina? = nil
    var task_scadute: Int? = nil
    var posti: [String: Int]? = nil
    var area: String? = nil


    var posti_lista: [String: Int]? = nil

    var in_corso: String? = nil


    var codice: String? = nil
    var movimento: MovimentoProgetto? = nil
    var riparte_con: RiparteCon? = nil
    var situazioni: [String]? = nil


    var cifra: String {
        if let p = percentuale { return "\(p)%" }
        if da_misurare == true || testata.percentuale.da_misurare == true {
            return testata.percentuale.parola ?? L.l("da misurare", "not measured yet")
        }
        return "·"
    }
}


struct OrdineProgetti: Codable, Hashable, Identifiable {
    let id: String
    let nome: String
    var aiuto: String? = nil
}



struct P0Dentro: Codable, Hashable {
    var task: Int? = nil
    var progetti: [ProgettoRif]? = nil
    var testo: String? = nil
}



struct ScadenzaVicina: Codable, Hashable {
    let giorno: String
    var testo: String? = nil
    var cosa: String? = nil
    var da: String? = nil
}




struct PrioritaProgetto: Codable, Hashable {
    struct Diversa: Codable, Hashable {
        let livello: Int
        var nome: String? = nil
        var parola: String? = nil
        var perche: String? = nil
        var fatto: String? = nil
        var quando: String? = nil
    }
    let livello: Int
    let nome: String
    var parola: String? = nil
    var voce: String? = nil
    var strato: String? = nil
    var tua: Bool? = nil
    var proposta: Bool? = nil
    var perche: String? = nil
    var fatto: String? = nil
    var quando: String? = nil
    var da_rileggere: Bool? = nil
    var proposta_diversa: Diversa? = nil
}




struct SegmentoTappa: Codable, Hashable {
    let peso: Double
    let quota: Double
    let tipo: String
    let esterna: Bool?
    let titolo: String?
}

struct TestataProgetto: Codable, Hashable {
    struct Dove: Codable, Hashable {
        let testo: String
        let parole_tue: Bool
        let manca: Bool?
        let da_rileggere: Bool?
    }
    struct Fase: Codable, Hashable {
        let passi: [String]

        let passi_corti: [String]?
        let indice: Int
        let parola: String
        let parola_corta: String?
        let da_rileggere: Bool?
    }
    struct StatoP: Codable, Hashable {
        let chiave: String
        let parola: String
        let dal: String?
        let perche: String?

        var ci_e_passata_dopo: Passata? = nil

        var su_chi: SuChiProgetto? = nil

        var altri_da: String? = nil
    }
    struct Passata: Codable, Hashable {
        let frase: String
        var quando: String? = nil
    }
    struct Misura: Codable, Hashable {
        var fatti: Int? = nil
        var su: Int? = nil
        var da: String? = nil
        var testo: String? = nil
    }
    struct ContiTask: Codable, Hashable {
        var aperte: Int? = nil
        var per_tipo: [String: Int]? = nil
    }
    struct Attesa: Codable, Hashable {

        let tipo: String?
        let etichetta: String
        let testo: String
        let quando: String?
        let fonte: String?
        let nota: String?
        let forse: Bool?
    }
    struct Ultima: Codable, Hashable {
        let testo: String
        let quando: String?
    }
    struct Chi: Codable, Hashable {
        let testo: String
        let vive: Bool?

        let chiuse: String?
        let passate: String?
    }
    struct Percentuale: Codable, Hashable {
        let valore: Int?
        let di_che_cosa: String
        let come: String?

        let analisi: String?
        let nota: String?


        var segmenti: [SegmentoTappa]? = nil

        var in_corso: String? = nil

        var solo_con_prova: Int? = nil

        var da_misurare: Bool? = nil
        var parola: String? = nil
    }
    struct Link: Codable, Hashable {
        let etichetta: String
        let titolo: String
        let dove: String
        let web: Bool?
        let cartella: Bool?
    }
    struct Chiusura: Codable, Hashable {
        let titolo: String
        let testo: String

        let nota: String?

        var segnali: [SegnaleChiusura]? = nil
        var proposta: PropostaChiusura? = nil
    }

    let meta: String?
    let nome: String
    let dove: Dove?
    let fase: Fase?
    let alla_scoperta: Bool?
    let stato: StatoP
    let attesa: Attesa?
    let altre: String?
    let hai_risposto: String?
    let proposta: String?
    let ultima: Ultima?
    let chi: Chi?
    let percentuale: Percentuale
    let link: [Link]?
    let link_altri: String?
    let rileggere: String?
    let chiusura: Chiusura?

    var stato_s: String? = nil
    var gesti: [String]? = nil
    var padre: ProgettoRif? = nil
    var adesso: AdessoProgetto? = nil
    var misura: Misura? = nil
    var task: ContiTask? = nil

    var chiusura_detta: ChiusuraDetta? = nil
    var chiusura_rifiutata: Rifiutata? = nil

    var sessioni_forti: [SessioneForte]? = nil

    var fuori_campione: Bool? = nil


    var scopo: Frase? = nil
    var obiettivo: Frase? = nil
    var esce: Breve? = nil
    var chiuso: Breve? = nil

    var priorita: PrioritaProgetto? = nil



    var codice: String? = nil
    var codici_passati: [String]? = nil
    var cammino: CamminoProgetto? = nil
    var movimento: MovimentoProgetto? = nil
    var grandezza: GrandezzaProgetto? = nil
    var autonomia: [VoceAutonomia]? = nil
    var riparte_con: RiparteCon? = nil
    var collegati: CollegatiProgetto? = nil
    struct Frase: Codable, Hashable {
        let testo: String
        var strato: String? = nil
        var parole_tue: Bool? = nil
        var proposto: Bool? = nil
        var manca: Bool? = nil
    }
    struct Breve: Codable, Hashable {
        let righe: [String]

        var n: Int? = nil
        var altre: String? = nil
        var strato: String? = nil
        var parole_tue: Bool? = nil
        var proposto: Bool? = nil
    }
    struct SessioneForte: Codable, Hashable, Identifiable {
        let chiave: String
        var nome: String? = nil
        var id: String { chiave }
    }
    struct Rifiutata: Codable, Hashable {
        var quando: String? = nil
    }
}

struct SchedaProgetto: Codable {
    let ok: Bool
    let id: String?
    let letto_alle: String?
    let testata: TestataProgetto?
    let sezioni: [SezioneScheda]?
    let errore: String?
    let dettaglio: String?

    var task: TaskDellaScheda? = nil
    var storia: [FattoStoria]? = nil


    var lettura_riusata: Bool? = nil
}

struct SezioneScheda: Codable, Identifiable, Hashable {
    let titolo: String

    let grafo: GrafoProgramma?
    let carte: [CartaScheda]
    var id: String { titolo }
}



struct GrafoProgramma: Codable, Hashable {
    struct Nodo: Codable, Hashable {
        let id: String
        let nome: String
        let fase: String?
        let fase_chiave: String?
        let valore: Int?
        let stato: String?
        let fuori: Bool?

        var da_misurare: Bool? = nil

        var task_aperte: Int? = nil
        var task_tue: Int? = nil
        var codice: String? = nil
    }
    struct Linea: Codable, Hashable {
        let da: String
        let a: String
    }
    let titolo: String
    let nota: String?
    let colonne: [[Nodo]]
    let linee: [Linea]
}

struct CartaScheda: Codable, Identifiable, Hashable {
    let titolo: String
    let righe: [RigaScheda]
    let nota: String?
    let da_rileggere: Bool?
    let larga: Bool?


    var aggiungi: String? = nil


    var in_testata: String? = nil


    var figura: String? = nil
    var id: String { titolo }


    var gruppoAggiungi: GruppoAggiungi? {
        if let a = aggiungi { return GruppoAggiungi(rawValue: a) }
        guard let k = righe.lazy.compactMap(\.slega).first, k.contains(":") else { return nil }


        if k.hasPrefix("tema:") { return nil }
        return GruppoAggiungi.di(k)
    }
}

struct RigaScheda: Codable, Hashable {
    let testo: String
    let nota: String?
    let link: String?

    let segno: String?
    let quota: Double?
    let peso: Double?
    let stato: String?
    let tipo: String?
    let valore: Int?

    let apre: String?
    let citazione: Bool?

    let colore: String?

    var slega: String? = nil


    var lega: String? = nil

    var audio: String? = nil
}






extension KeyedDecodingContainer {

    func morbido<T: Decodable>(_ k: Key) -> T? {
        (try? decodeIfPresent(T.self, forKey: k)) ?? nil
    }


    func intero(_ k: Key) -> Int? {
        if let i: Int = morbido(k) { return i }
        if let d: Double = morbido(k), d.isFinite { return Int(d.rounded()) }
        return nil
    }


    func numero(_ k: Key) -> Double? {
        if let d: Double = morbido(k) { return d }
        if let i: Int = morbido(k) { return Double(i) }
        return nil
    }


    func parole(_ k: Key) -> [String]? {
        if let l: [String] = morbido(k) { return l }
        if let v: [VoceFlessibile] = morbido(k) { return v.compactMap(\.nome) }
        if let s: String = morbido(k) { return [s] }
        return nil
    }
}


struct VoceFlessibile: Codable, Hashable {
    var nome: String?
    var peso: Double?
    private enum K: String, CodingKey { case nome, testo, titolo, peso }
    init(from d: Decoder) throws {
        if let s = try? d.singleValueContainer().decode(String.self) {
            nome = s
            peso = nil
            return
        }
        let c = try? d.container(keyedBy: K.self)
        nome = c?.morbido(.nome) ?? c?.morbido(.testo) ?? c?.morbido(.titolo)
        peso = c?.numero(.peso)
    }
    func encode(to e: Encoder) throws {
        var c = e.container(keyedBy: K.self)
        try c.encodeIfPresent(nome, forKey: .nome)
        try c.encodeIfPresent(peso, forKey: .peso)
    }
}



struct TappaCammino: Codable, Hashable {
    var nome: String
    var stato: String
    var peso: Double?
    var quota: Double?
    var presa_il: String?
    var entro: String?
    var prova: Bool?
    private enum K: String, CodingKey { case nome, stato, peso, quota, presa_il, entro, prova }
    init(from d: Decoder) throws {
        let c = try? d.container(keyedBy: K.self)
        nome = c?.morbido(.nome) ?? ""
        stato = c?.morbido(.stato) ?? "da_prendere"
        peso = c?.numero(.peso)
        quota = c?.numero(.quota)
        presa_il = c?.morbido(.presa_il)
        entro = c?.morbido(.entro)
        prova = c?.morbido(.prova)
    }
    init(nome: String, stato: String, peso: Double? = nil, quota: Double? = nil, presa_il: String? = nil, entro: String? = nil, prova: Bool? = nil) {
        (self.nome, self.stato, self.peso, self.quota, self.presa_il, self.entro, self.prova) = (nome, stato, peso, quota, presa_il, entro, prova)
    }
    func encode(to e: Encoder) throws {
        var c = e.container(keyedBy: K.self)
        try c.encode(nome, forKey: .nome)
        try c.encode(stato, forKey: .stato)
        try c.encodeIfPresent(peso, forKey: .peso)
        try c.encodeIfPresent(quota, forKey: .quota)
        try c.encodeIfPresent(presa_il, forKey: .presa_il)
        try c.encodeIfPresent(entro, forKey: .entro)
        try c.encodeIfPresent(prova, forKey: .prova)
    }
    var presa: Bool { stato == "presa" }
    var avviata: Bool { stato == "avviata" }
}



struct CamminoProgetto: Codable, Hashable {
    var tappe: [TappaCammino]
    var oggi: Int?
    var obiettivo: String?
    var con_date: Bool?
    var nota: String?
    private enum K: String, CodingKey { case tappe, oggi, obiettivo, con_date, nota }
    init(from d: Decoder) throws {
        let c = try? d.container(keyedBy: K.self)
        tappe = c?.morbido(.tappe) ?? []
        oggi = c?.intero(.oggi)
        obiettivo = c?.morbido(.obiettivo)
        con_date = c?.morbido(.con_date)
        nota = c?.morbido(.nota)
    }
    init(tappe: [TappaCammino], oggi: Int? = nil, obiettivo: String? = nil, con_date: Bool? = nil, nota: String? = nil) {
        (self.tappe, self.oggi, self.obiettivo, self.con_date, self.nota) = (tappe, oggi, obiettivo, con_date, nota)
    }
    func encode(to e: Encoder) throws {
        var c = e.container(keyedBy: K.self)
        try c.encode(tappe, forKey: .tappe)
        try c.encodeIfPresent(oggi, forKey: .oggi)
        try c.encodeIfPresent(obiettivo, forKey: .obiettivo)
        try c.encodeIfPresent(con_date, forKey: .con_date)
        try c.encodeIfPresent(nota, forKey: .nota)
    }

    var indiceOggi: Int {
        if let o = oggi { return min(max(o, 0), tappe.count) }
        return (tappe.lastIndex(where: \.presa).map { $0 + 1 }) ?? 0
    }
}



struct MovimentoProgetto: Codable, Hashable {
    var finestra: String?
    var quando: String?
    var cosa: String?
    var tipo: String?
    var da_ore: Double?
    var testo: String?
    private enum K: String, CodingKey { case finestra, quando, cosa, tipo, da_ore, testo }
    init(from d: Decoder) throws {
        let c = try? d.container(keyedBy: K.self)
        finestra = c?.morbido(.finestra)
        quando = c?.morbido(.quando)
        cosa = c?.morbido(.cosa)
        tipo = c?.morbido(.tipo)
        da_ore = c?.numero(.da_ore)
        testo = c?.morbido(.testo)
    }
    func encode(to e: Encoder) throws {
        var c = e.container(keyedBy: K.self)
        try c.encodeIfPresent(finestra, forKey: .finestra)
        try c.encodeIfPresent(quando, forKey: .quando)
        try c.encodeIfPresent(cosa, forKey: .cosa)
        try c.encodeIfPresent(tipo, forKey: .tipo)
        try c.encodeIfPresent(da_ore, forKey: .da_ore)
        try c.encodeIfPresent(testo, forKey: .testo)
    }
    var nelle12: Bool { finestra == "12h" }
    var nelle24: Bool { finestra == "12h" || finestra == "24h" }
}


struct SuChiProgetto: Codable, Hashable {
    var chi: String?
    var ruolo: String?
    var dal: String?
    var giorni: Double?
    var cosa: String?
    var testo: String?
    private enum K: String, CodingKey { case chi, ruolo, dal, giorni, cosa, testo }
    init(from d: Decoder) throws {
        let c = try? d.container(keyedBy: K.self)
        chi = c?.morbido(.chi)
        ruolo = c?.morbido(.ruolo)
        dal = c?.morbido(.dal)
        giorni = c?.numero(.giorni)
        cosa = c?.morbido(.cosa)
        testo = c?.morbido(.testo)
    }
    func encode(to e: Encoder) throws {
        var c = e.container(keyedBy: K.self)
        try c.encodeIfPresent(chi, forKey: .chi)
        try c.encodeIfPresent(ruolo, forKey: .ruolo)
        try c.encodeIfPresent(dal, forKey: .dal)
        try c.encodeIfPresent(giorni, forKey: .giorni)
        try c.encodeIfPresent(cosa, forKey: .cosa)
        try c.encodeIfPresent(testo, forKey: .testo)
    }
}



struct MancanoProgetto: Codable, Hashable {
    var punti: Double?
    var tappe: [String]?
    var figli: [String]?
    var criteri: [String]?
    private enum K: String, CodingKey { case punti, tappe, figli, criteri }
    init(from d: Decoder) throws {
        let c = try? d.container(keyedBy: K.self)
        punti = c?.numero(.punti)
        tappe = c?.parole(.tappe)
        figli = c?.parole(.figli)
        criteri = c?.parole(.criteri)
    }
    func encode(to e: Encoder) throws {
        var c = e.container(keyedBy: K.self)
        try c.encodeIfPresent(punti, forKey: .punti)
        try c.encodeIfPresent(tappe, forKey: .tappe)
        try c.encodeIfPresent(figli, forKey: .figli)
        try c.encodeIfPresent(criteri, forKey: .criteri)
    }
}



struct GrandezzaProgetto: Codable, Hashable {
    var punti: Double?
    var tappe: Int?
    var figli: Int?
    var task: Int?
    var taglia: String?
    var taglia_parola: String?
    var come: String?
    var testo: String?
    var mancano: MancanoProgetto?
    private enum K: String, CodingKey { case punti, tappe, figli, task, taglia, taglia_parola, come, testo, mancano }
    init(from d: Decoder) throws {
        let c = try? d.container(keyedBy: K.self)
        punti = c?.numero(.punti)
        tappe = c?.intero(.tappe)
        figli = c?.intero(.figli)
        task = c?.intero(.task)
        taglia = c?.morbido(.taglia)
        taglia_parola = c?.morbido(.taglia_parola)
        come = c?.morbido(.come)
        testo = c?.morbido(.testo)
        mancano = c?.morbido(.mancano)
    }
    func encode(to e: Encoder) throws {
        var c = e.container(keyedBy: K.self)
        try c.encodeIfPresent(punti, forKey: .punti)
        try c.encodeIfPresent(tappe, forKey: .tappe)
        try c.encodeIfPresent(figli, forKey: .figli)
        try c.encodeIfPresent(task, forKey: .task)
        try c.encodeIfPresent(taglia, forKey: .taglia)
        try c.encodeIfPresent(taglia_parola, forKey: .taglia_parola)
        try c.encodeIfPresent(come, forKey: .come)
        try c.encodeIfPresent(testo, forKey: .testo)
        try c.encodeIfPresent(mancano, forKey: .mancano)
    }
}


struct VoceAutonomia: Codable, Hashable {
    var cosa: String
    var da: String?
    var ruolo: String?
    var perche: String?
    private enum K: String, CodingKey { case cosa, da, ruolo, perche }
    init(from d: Decoder) throws {
        if let s = try? d.singleValueContainer().decode(String.self) {
            (cosa, da, ruolo, perche) = (s, nil, nil, nil)
            return
        }
        let c = try? d.container(keyedBy: K.self)
        cosa = c?.morbido(.cosa) ?? ""
        da = c?.morbido(.da)
        ruolo = c?.morbido(.ruolo)
        perche = c?.morbido(.perche)
    }
    func encode(to e: Encoder) throws {
        var c = e.container(keyedBy: K.self)
        try c.encode(cosa, forKey: .cosa)
        try c.encodeIfPresent(da, forKey: .da)
        try c.encodeIfPresent(ruolo, forKey: .ruolo)
        try c.encodeIfPresent(perche, forKey: .perche)
    }
}


struct RiparteCon: Codable, Hashable {
    var tipo: String?
    var testo: String
    private enum K: String, CodingKey { case tipo, testo }
    init(from d: Decoder) throws {
        if let s = try? d.singleValueContainer().decode(String.self) {
            (tipo, testo) = (nil, s)
            return
        }
        let c = try? d.container(keyedBy: K.self)
        tipo = c?.morbido(.tipo)
        testo = c?.morbido(.testo) ?? ""
    }
    func encode(to e: Encoder) throws {
        var c = e.container(keyedBy: K.self)
        try c.encodeIfPresent(tipo, forKey: .tipo)
        try c.encode(testo, forKey: .testo)
    }
}



struct CollegatoProgetto: Codable, Hashable, Identifiable {
    var verso: String?
    var nome: String
    var tipo: String?
    var legame: String?
    var legame_parola: String?
    var forza: String?
    var apre: String?
    var fonte: String?
    var perche: String?
    private enum K: String, CodingKey { case verso, nome, tipo, legame, legame_parola, forza, apre, id, fonte, perche, ancora, testo }
    private enum A: String, CodingKey { case nome, tipo }
    init(from d: Decoder) throws {
        let c = try? d.container(keyedBy: K.self)
        let ancora = try? c?.nestedContainer(keyedBy: A.self, forKey: .ancora)
        verso = c?.morbido(.verso)
        nome = c?.morbido(.nome) ?? ancora?.morbido(.nome) ?? c?.morbido(.testo) ?? verso ?? ""
        tipo = c?.morbido(.tipo) ?? ancora?.morbido(.tipo)
        legame = c?.morbido(.legame)
        legame_parola = c?.morbido(.legame_parola)
        forza = c?.morbido(.forza)
        apre = c?.morbido(.apre) ?? c?.morbido(.id)
        fonte = c?.morbido(.fonte)
        perche = c?.morbido(.perche)
        if apre == nil, let v = verso, v.hasPrefix("progetto:") { apre = String(v.dropFirst("progetto:".count)) }
    }
    init(nome: String, tipo: String? = nil, legame: String? = nil, forza: String? = nil, apre: String? = nil) {
        (self.nome, self.tipo, self.legame, self.forza, self.apre) = (nome, tipo, legame, forza, apre)
    }
    func encode(to e: Encoder) throws {
        var c = e.container(keyedBy: K.self)
        try c.encodeIfPresent(verso, forKey: .verso)
        try c.encode(nome, forKey: .nome)
        try c.encodeIfPresent(tipo, forKey: .tipo)
        try c.encodeIfPresent(legame, forKey: .legame)
        try c.encodeIfPresent(legame_parola, forKey: .legame_parola)
        try c.encodeIfPresent(forza, forKey: .forza)
        try c.encodeIfPresent(apre, forKey: .apre)
        try c.encodeIfPresent(fonte, forKey: .fonte)
        try c.encodeIfPresent(perche, forKey: .perche)
    }
    var id: String { (verso ?? apre ?? nome) + "|" + (legame ?? "") }
    var debole: Bool { forza == "debole" }
}



struct CollegatiProgetto: Codable, Hashable {
    var voci: [CollegatoProgetto]
    private struct Chiave: CodingKey {
        var stringValue: String
        var intValue: Int? { nil }
        init?(stringValue: String) { self.stringValue = stringValue }
        init?(intValue: Int) { nil }
    }
    init(from d: Decoder) throws {
        if let l = try? d.singleValueContainer().decode([CollegatoProgetto].self) {
            voci = l
            return
        }
        var tutte: [CollegatoProgetto] = []
        if let c = try? d.container(keyedBy: Chiave.self) {
            for k in c.allKeys.sorted(by: { $0.stringValue < $1.stringValue }) {
                guard let l = try? c.decode([CollegatoProgetto].self, forKey: k) else { continue }

                tutte += l.map { v in
                    var v = v
                    if v.forza == nil, k.stringValue.hasPrefix("debol") { v.forza = "debole" }
                    if v.forza == nil, k.stringValue.hasPrefix("fort") { v.forza = "forte" }
                    return v
                }
            }
        }
        voci = tutte
    }
    init(voci: [CollegatoProgetto]) { self.voci = voci }
    func encode(to e: Encoder) throws {
        var c = e.singleValueContainer()
        try c.encode(voci)
    }
}


struct ProgettoTrovato: Hashable {
    let id: String
    let nome: String
    var punti: Double = 0
    var perche: String? = nil
}





@MainActor
enum AggancioRicercaProgetti {
    static var cerca: ((String) -> [ProgettoTrovato])?
    static var aggiorna: ((String?) -> Void)?


    static var nomi: (([(id: String, nome: String)]) -> Void)?
}



@MainActor
@Observable
final class ProgettiDati {
    static let condiviso = ProgettiDati()



    var elenco: ElencoProgetti? { didSet { rifaiIndici() } }


    var lettoAlle: String?

    var testi: [String: String] = [:]


    private(set) var indiceRighe: [String: RigaProgetto] = [:]
    private(set) var righeTutteIndice: [RigaProgetto] = []
    private(set) var idsAVista: Set<String> = []
    private(set) var indiceChiusure: [String: ChiusuraProposta] = [:]
    private(set) var notiInOrdine: [ProgettoRif] = []
    private(set) var scrivibileIndice = false


    private(set) var areeOrdinate: [AreaProgetti] = []
    private(set) var chiusiOrdinati: AreaProgetti?
    private(set) var riservatiOrdinati: AreaProgetti?


    private(set) var listaSola: [RigaProgetto] = []
    var inLettura = false

    var nonRiletto = false

    var errore: String?

    var scelto: String?


    var pila: [String] = []

    var intero: String? {
        get { pila.last }
        set { pila = newValue.map { [$0] } ?? [] }
    }

    var daAttivita: String?


    var linguette: [String: String] = [:]

    var vista: VistaProgetti = .avanzamento

    var ricerca = ""
    var filtro: FiltroElencoProgetti = .tutti


    @ObservationIgnored var trovatiCache: (testo: String, per: [String: ProgettoTrovato], ordine: [ProgettoTrovato])?




    var ordine: String = UserDefaults.standard.string(forKey: ProgettiDati.chiaveOrdine) ?? "" {
        didSet {
            guard ordine != oldValue else { return }
            if !Self.senzaPreferenze { UserDefaults.standard.set(ordine, forKey: Self.chiaveOrdine) }
            rifaiIndici()
        }
    }





    var perAreaScelto: Bool? = UserDefaults.standard.object(forKey: ProgettiDati.chiavePerArea) as? Bool {
        didSet {
            guard perAreaScelto != oldValue else { return }
            if !Self.senzaPreferenze, let v = perAreaScelto { UserDefaults.standard.set(v, forKey: Self.chiavePerArea) }
            rifaiIndici()
        }
    }

    var perArea: Bool {
        get { perAreaScelto ?? (ordineAVista != "priorita") }
        set { perAreaScelto = newValue }
    }
    var areaFiltro: String?
    var mostraChiusi = false

    var programmiAperti: Set<String> = []


    var menuPriorita: String?

    var listaScorsa = false




    var formaDentro = "sequenza"

    var esito: EsitoProgetti?

    var scrittoAlle: Date?

    var inScrittura = false

    var foglio: FoglioProgetti?

    var scelte: [String: SceltaDecidere] = [:]

    var ritornoDaAttivita: ProgettoRif?

    var vistaAttivitaPrima: String?


    var idGesti: [String: String] = [:]


    var chiaveUltima: [String: String] = [:]

    var tipoChiesto: String?

    var confermateSparite: Set<String> = []


    var taskDecidere: [String: String] = [:]

    var scritteAdesso: [ScrittaDecidere] = []
    var schede: [String: SchedaProgetto] = [:]


    var aggiungiLetto: RispostaAggiungi?
    var aggiungiInLettura = false

    var collegareVai: String?
    var aggiungiErrore: String?
    var schedaInLettura: String?
    var erroreScheda: String?
    private var avviato = false
    private var lettaIl: Date?


    @ObservationIgnored private var schedaLettaIl: [String: Date] = [:]
    @ObservationIgnored var ultimoGestoAlle: Date?

    @ObservationIgnored private var letturaElenco: Task<Void, Never>?
    @ObservationIgnored private var richiesteElenco = 0
    @ObservationIgnored private var servitaElenco = 0


    static let ogni: TimeInterval = 600
    static let vecchiaEntrando: TimeInterval = 120

    static let scadenza: TimeInterval = 180

    static let registro = Logger(subsystem: "local.sbk.secondbrain", category: "progetti")



    var aspettanoTe: Int { elenco?.aspettano_te ?? 0 }


    var aiutoBarra: String {
        let n = elenco?.aiuto_numero ?? L.l("I tuoi progetti, a che punto è ognuno e che cosa aspetta te.",
                                            "Your projects, where each one stands and what is waiting for you.")
        guard let f = frase(lettoAlle: lettoAlle) else { return n }
        return "\(n) \(f.prefix(1).uppercased() + f.dropFirst())."
    }


    var fresco: Bool { fresca(lettoAlle) }



    func fresca(_ iso: String?) -> Bool {
        guard let d = Self.data(iso) else { return false }
        return Store.adesso.timeIntervalSince(d) < 2 * Self.ogni
    }





    @ObservationIgnored private var ultimaScheda: Task<Void, Never>?

    private func inFilaSchede<T: Sendable>(_ lavoro: @escaping @MainActor () async -> T) async -> T {
        let prima = ultimaScheda
        let chiesta = ContinuousClock.now
        let t = Task { @MainActor in
            await prima?.value

            Lentezza.riga("fila scheda attesa_ms=\(Lentezza.ms(da: chiesta))")
            return await lavoro()
        }
        ultimaScheda = Task { _ = await t.value }
        return await t.value
    }








    private func rifaiIndici() {


        let o = ordineAVista
        let aree = (elenco?.aree ?? []).map { Self.inOrdine($0, o) }
        if aree != areeOrdinate { areeOrdinate = aree }
        let chiusi = elenco?.chiusi.map { Self.inOrdine($0, o) }
        if chiusi != chiusiOrdinati { chiusiOrdinati = chiusi }
        let riservati = elenco?.riservati.map { Self.inOrdine($0, o) }
        if riservati != riservatiOrdinati { riservatiOrdinati = riservati }

        let lista = perArea ? [] : Self.inOrdine(aree.flatMap(\.progetti), o, lista: true)
        if lista != listaSola { listaSola = lista }
        var visti = Set<String>()
        var tutte: [RigaProgetto] = []

        func metti(_ r: RigaProgetto) {
            if visti.insert(r.id).inserted { tutte.append(r) }
            r.figli?.forEach(metti)
        }
        let cima = areeOrdinate.flatMap(\.progetti)
        cima.forEach(metti)

        var indice: [String: RigaProgetto] = [:]
        let altre = [chiusiOrdinati, riservatiOrdinati].compactMap { $0?.progetti }.flatMap { $0 }
        for r in cima + tutte + altre where indice[r.id] == nil { indice[r.id] = r }
        if indice != indiceRighe { indiceRighe = indice }
        if tutte != righeTutteIndice {
            righeTutteIndice = tutte

            let chiusi = chiusiOrdinati?.progetti ?? []
            AggancioRicercaProgetti.nomi?((tutte + chiusi).map { (id: $0.id, nome: $0.nome) })
        }
        if visti != idsAVista { idsAVista = visti }
        let chiusure = Dictionary((elenco?.chiusure_proposte ?? []).map { ($0.id, $0) }, uniquingKeysWith: { a, _ in a })
        if chiusure != indiceChiusure { indiceChiusure = chiusure }
        let scrivibile = (elenco?.aree ?? []).contains { $0.progetti.contains { $0.gesti != nil } }
        if scrivibile != scrivibileIndice { scrivibileIndice = scrivibile }

        var notiVisti = Set<String>()
        var noti: [ProgettoRif] = []
        func nota(_ id: String, _ nome: String) {
            guard !id.isEmpty, notiVisti.insert(id).inserted else { return }
            noti.append(ProgettoRif(id: id, nome: nome))
        }
        for riga in tutte where riga.stato != "chiuso" { nota(riga.id, riga.nome) }
        for c in elenco?.chiusure_proposte ?? [] { nota(c.id, c.nome) }
        for c in elenco?.da_collegare ?? [] { for p in c.proposta ?? [] { nota(p.id, p.nome) } }
        if noti != notiInOrdine { notiInOrdine = noti }
        let ordinati = noti.sorted { $0.nome.localizedStandardCompare($1.nome) == .orderedAscending }
        if ordinati != notiOrdinati { notiOrdinati = ordinati }
    }


    private(set) var notiOrdinati: [ProgettoRif] = []




    nonisolated static let chiaveOrdine = "progettiOrdine"

    nonisolated static let chiavePerArea = "progettiPerArea"

    static var senzaPreferenze: Bool {
        CommandLine.arguments.contains("--istantanea") || Store.senzaCache
    }




    var ordineAVista: String {
        let ids = (elenco?.ordini ?? []).map(\.id)
        if !ordine.isEmpty, ids.contains(ordine) { return ordine }
        return elenco?.ordine_di_partenza ?? ids.first ?? ""
    }



    nonisolated static func inOrdine(_ a: AreaProgetti, _ ordine: String) -> AreaProgetti {
        AreaProgetti(nome: a.nome, conta: a.conta, progetti: inOrdine(a.progetti, ordine))
    }


    nonisolated static func inOrdine(_ righe: [RigaProgetto], _ ordine: String, lista: Bool = false) -> [RigaProgetto] {
        let ordinate = ordine.isEmpty ? righe : righe.enumerated().sorted { x, y in
            let px = (lista ? x.element.posti_lista : x.element.posti)?[ordine]
            let py = (lista ? y.element.posti_lista : y.element.posti)?[ordine]
            switch (px, py) {
            case let (a?, b?): return a == b ? x.offset < y.offset : a < b
            case (.some, .none): return true
            case (.none, .some): return false
            case (.none, .none): return x.offset < y.offset
            }
        }.map(\.element)
        return ordinate.map { r in
            guard let f = r.figli, !f.isEmpty else { return r }
            var c = r
            c.figli = inOrdine(f, ordine)
            return c
        }
    }



    nonisolated static var registroDelBanco: Bool {
        !(ProcessInfo.processInfo.environment["SB_PROGETTI_DIR"] ?? "").trimmingCharacters(in: .whitespaces).isEmpty
    }



    func riga(_ id: String?) -> RigaProgetto? {
        guard let id else { return nil }
        return indiceRighe[id]
    }



    func segmenti(_ t: TestataProgetto?, _ id: String?) -> [SegmentoTappa] {
        t?.percentuale.segmenti ?? riga(id)?.segmenti ?? []
    }



    func t(_ chiave: String, _ ripiego: String, _ valori: [String: String] = [:]) -> String {
        Self.riempi(testi[chiave] ?? ripiego, valori)
    }


    private func metti(_ e: ElencoProgetti) {

        MisuraProgetti.elencoMesso()
        elenco = e

        AggancioRicercaProgetti.aggiorna?(e.indice_firma)
        trovatiCache = nil
        lettoAlle = e.letto_alle
        if let tt = e.testi, tt != testi { testi = tt }
    }

    nonisolated static func riempi(_ testo: String, _ valori: [String: String]) -> String {
        var out = testo
        for (k, v) in valori { out = out.replacingOccurrences(of: "{\(k)}", with: v) }
        return out
    }





    func avvia(_ store: Store, dopo attesa: Task<Void, Never>? = nil) {
        guard !avviato, !store.modoIstantanea else { return }
        avviato = true
        Task { [weak store] in
            await self.caricaCopia()
            await attesa?.value
            while !Task.isCancelled {
                guard let store else { return }


                let fresca = self.lettaIl.map { Date().timeIntervalSince($0) < Self.vecchiaEntrando } ?? false
                if !fresca && !store.coperta { await self.carica(store) }
                try? await Task.sleep(for: .seconds(Self.ogni))
            }
        }
    }


    func entra(_ store: Store) async {
        guard !store.modoIstantanea else { return }
        if let l = lettaIl, Date().timeIntervalSince(l) < Self.vecchiaEntrando, elenco != nil { return }
        await carica(store)
    }






    func carica(_ store: Store, dopoUnGesto: Bool = false) async {
        if !dopoUnGesto, letturaElenco != nil { return }
        richiesteElenco += 1
        let mia = richiesteElenco
        while servitaElenco < mia {
            if let corrente = letturaElenco {

                let chiesta = ContinuousClock.now
                await corrente.value
                Lentezza.riga("fila elenco attesa_ms=\(Lentezza.ms(da: chiesta))")
                continue
            }


            let copre = richiesteElenco
            let t = Task { @MainActor in
                await self.leggiElenco(store)
                self.servitaElenco = max(self.servitaElenco, copre)
                self.letturaElenco = nil
                self.inLettura = false
            }
            letturaElenco = t
            inLettura = true
            await t.value
        }
    }

    private func leggiElenco(_ store: Store) async {

        if store.modoIstantanea && !Store.bancoConStatoFinto && !Self.registroDelBanco {
            Self.registro.notice("bench: projects not read, SB_PROGETTI_DIR is missing (the real register is not touched)")
            return
        }
        let motore = store.motore
        let r = await motore.chiedi(["progetti"], scadenza: Self.scadenza)
        guard !r.rifiutataNelBanco else { return }


        let prima = elenco
        let dati = r.dati
        let (letto, uguale) = await Lentezza.fuori { () -> (ElencoProgetti?, Bool) in
            let l = Lentezza.decodifica(ElencoProgetti.self, dati, "progetti")
            guard var x = l, let p = prima else { return (l, false) }
            x.letto_alle = p.letto_alle
            return (l, x == p)
        }
        if let letto, letto.ok {
            if uguale {
                lettoAlle = letto.letto_alle
                Lentezza.riga("salto elenco_uguale byte=\(dati.count)")
            } else {
                metti(letto)
            }
            if errore != nil { errore = nil }
            if nonRiletto { nonRiletto = false }
            lettaIl = Date()

            if !uguale, !store.modoIstantanea, !Store.senzaCache { Store.scriviCacheDietro(dati, Self.fileCopia, lingua: r.lingua) }
            return
        }

        Self.registro.error("""
            projects not read: code \(r.codice), expired \(r.scaduto), \(letto?.dettaglio ?? "", privacy: .public) \
            \(String(r.errori.suffix(600)), privacy: .public)
            """)
        if elenco == nil {
            errore = letto?.errore
                ?? (r.scaduto ? L.l("I progetti non si leggono adesso, il motore ci ha messo troppo. Si riprova alla prossima lettura.",
                                    "The projects can't be read now, the engine took too long. It tries again at the next reading.")
                    : L.l("I progetti non si leggono. Il motore non ha risposto come doveva.",
                          "The projects can't be read. The engine did not respond as it should."))
        } else {
            nonRiletto = true
        }
    }





    func apriIntera(_ id: String, _ store: Store) {


        if pila.last != id {
            if let i = pila.firstIndex(of: id) { pila = Array(pila.prefix(i + 1)) } else { pila.append(id) }
        }
        scelto = riga(id) != nil ? id : scelto
        guard !store.modoIstantanea else { return }
        Task { await caricaSchedaSeServe(id, store) }
    }


    func schedaFresca(_ id: String) -> Bool {
        guard schede[id] != nil, let l = schedaLettaIl[id] else { return false }
        if let g = ultimoGestoAlle, g >= l { return false }
        return Date().timeIntervalSince(l) < Self.vecchiaEntrando
    }


    func caricaSchedaSeServe(_ id: String, _ store: Store) async {
        if schedaFresca(id) {
            let eta = Int(Date().timeIntervalSince(schedaLettaIl[id] ?? Date()))
            Lentezza.riga("salto scheda_fresca eta_s=\(eta)")
            return
        }
        await caricaScheda(id, store)
    }



    func rileggiTutto(_ store: Store) async {
        let id = intero
        let elenco = Task { @MainActor in await self.carica(store, dopoUnGesto: true) }

        if let id { await caricaScheda(id, store, dopoUnGesto: true, fresca: true) }
        await elenco.value
    }



    func rileggiSeVecchia(_ store: Store) async {
        guard avviato, !store.modoIstantanea else { return }
        if let l = lettaIl, Date().timeIntervalSince(l) < Self.ogni { return }
        await carica(store)
    }



    func caricaScheda(_ id: String, _ store: Store, anche: Bool = false, dopoUnGesto: Bool = false,
                      fresca: Bool = false) async {
        if store.modoIstantanea && !Store.bancoConStatoFinto && !Self.registroDelBanco { return }

        guard dopoUnGesto || schedaInLettura != id else { return }
        schedaInLettura = id
        erroreScheda = nil
        let motore = store.motore

        let letta: (Motore.Risposta, Date)? = await inFilaSchede { [weak self] in


            guard let self, self.intero == id || anche || store.modoIstantanea else { return nil }
            let partita = Date()
            let argomenti = ["progetti", "scheda", id] + (fresca ? ["--fresca"] : [])
            return (await motore.chiedi(argomenti, scadenza: Self.scadenza), partita)
        }
        defer { if schedaInLettura == id { schedaInLettura = nil } }
        guard let letta, !letta.0.rifiutataNelBanco else { return }
        let (r, partita) = letta

        let dati = r.dati
        let s = await Lentezza.fuori { Lentezza.decodifica(SchedaProgetto.self, dati, "scheda") }
        if let s, s.ok {
            schede[id] = s


            schedaLettaIl[id] = min(partita, Self.data(s.letto_alle) ?? partita)
            if s.lettura_riusata == true { Lentezza.riga("scheda lettura_riusata=si") }
        } else {
            Self.registro.error("""
                card \(id, privacy: .public) not read: code \(r.codice), \(s?.dettaglio ?? "", privacy: .public) \
                \(String(r.errori.suffix(600)), privacy: .public)
                """)
            if schede[id] == nil {
                erroreScheda = s?.errore ?? t("scheda_errore", L.l("La scheda di questo progetto non si legge adesso.",
                                                                   "The card of this project can't be read right now."))
            }
        }
    }





    nonisolated(unsafe) private static let isoSemplice: ISO8601DateFormatter = {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime]
        return f
    }()
    nonisolated(unsafe) private static let isoFrazioni: ISO8601DateFormatter = {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return f
    }()
    nonisolated(unsafe) static let formatoOra: DateFormatter = {
        let f = DateFormatter()
        f.dateFormat = "HH:mm"
        return f
    }()

    nonisolated(unsafe) private static let giornoIt = giornoCorto("it_IT")
    nonisolated(unsafe) private static let giornoEn = giornoCorto("en_GB")
    nonisolated private static func giornoCorto(_ lingua: String) -> DateFormatter {
        let f = DateFormatter()
        f.locale = Locale(identifier: lingua)
        f.setLocalizedDateFormatFromTemplate("dMMM")
        return f
    }
    static var formatoGiorno: DateFormatter { L.inglese ? giornoEn : giornoIt }

    nonisolated static func data(_ iso: String?) -> Date? {
        guard let iso else { return nil }
        return isoSemplice.date(from: iso) ?? isoFrazioni.date(from: iso)
    }




    func frase(lettoAlle iso: String?) -> String? {



        guard let d = Self.data(iso) else { return nil }
        let ora = Self.formatoOra
        if Calendar.current.isDate(d, inSameDayAs: Store.adesso) {
            return t("letto_alle", L.l("dal motore, letto alle {ora}", "from the engine, read at {ora}"), ["ora": ora.string(from: d)])
        }
        let giorno = Self.formatoGiorno
        let frase = t("letto_il", L.l("dal motore, letto il {giorno} alle {ora}", "from the engine, read on {giorno} at {ora}"),
                      ["giorno": giorno.string(from: d), "ora": ora.string(from: d)])

        return L.inglese ? frase : frase.replacingOccurrences(of: #"\bil (1|8|11) "#, with: "l'$1 ", options: .regularExpression)
    }



    var quandoLettura: String {
        guard let d = Self.data(lettoAlle) else { return "" }
        let ora = Self.formatoOra
        if Calendar.current.isDate(d, inSameDayAs: Store.adesso) {
            return t("quando_alle", L.l("alle {ora}", "at {ora}"), ["ora": ora.string(from: d)])
        }
        let giorno = Self.formatoGiorno
        let frase = t("quando_il", L.l("il {giorno} alle {ora}", "on {giorno} at {ora}"),
                      ["giorno": giorno.string(from: d), "ora": ora.string(from: d)])
        return L.inglese ? frase : frase.replacingOccurrences(of: #"\bil (1|8|11) "#, with: "l'$1 ", options: .regularExpression)
    }



    static var fileCopia: URL {
        let base = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("local.sbk.secondbrain", isDirectory: true)
        try? FileManager.default.createDirectory(at: base, withIntermediateDirectories: true)
        return base.appendingPathComponent("ultimi-progetti.json")
    }



    private func caricaCopia() async {
        guard elenco == nil, !Store.senzaCache else { return }
        let file = Self.fileCopia


        let lingua = L.corrente
        let letta = await Lentezza.fuori { () -> ElencoProgetti? in
            guard Store.copiaInLingua(file, lingua), let d = try? Data(contentsOf: file) else { return nil }
            return Lentezza.decodifica(ElencoProgetti.self, d, "copia_progetti")
        }
        guard elenco == nil, let e = letta, e.ok else { return }


        guard e.testi?["titolo"] == L.l("Progetti", "Projects") else { return }

        metti(e)
    }











    nonisolated static func bancoVar(_ nome: String) -> String? {
        let v = (ProcessInfo.processInfo.environment[nome] ?? "").trimmingCharacters(in: .whitespaces)
        return v.isEmpty ? nil : v
    }

    func banco(_ store: Store, pannello: Bool, intero: Bool, programma: Bool = false, vista v: String? = nil,
               linguetta: String? = nil, foglio f: String? = nil, scelto s: String? = nil) -> Bool {
        nonRiletto = false
        errore = nil
        self.intero = nil
        esito = nil
        scelte = [:]
        daAttivita = nil

        let vistaVoluta = Self.bancoVar("SB_PROGETTI_VISTA") ?? v
        let linguettaVoluta = Self.bancoVar("SB_PROGETTI_LINGUETTA") ?? linguetta
        let foglioVoluto = Self.bancoVar("SB_PROGETTI_FOGLIO") ?? f
        let sceltoVoluto = Self.bancoVar("SB_PROGETTI_SCELTO") ?? s
        vista = vistaVoluta.flatMap(VistaProgetti.init(rawValue:)) ?? .avanzamento
        let lingua = L.inglese ? "en" : "it"
        let cartella = store.radice + "/tools/secondbrain/banco/"
        if Store.bancoConStatoFinto {
            guard let d = FileManager.default.contents(atPath: cartella + "progetti-elenco.\(lingua).json"),
                  let e = try? JSONDecoder().decode(ElencoProgetti.self, from: d) else { return false }
            metti(e)


            RicercaProgetti.mettiDalBanco(cartella + "progetti-indice.json")
        }
        guard let righe = elenco?.aree?.flatMap(\.progetti), !righe.isEmpty else { return elenco != nil }


        let conChiusura = righe.first { r in elenco?.chiusure_proposte?.contains { $0.id == r.id } == true }
        let voluto = sceltoVoluto == "chiusura" ? conChiusura : sceltoVoluto.flatMap { id in righe.first { $0.id == id } }
        let primo = voluto ?? (programma ? (righe.first { $0.chip != nil } ?? righe[0]) : (righe.first { $0.aspetta_te == true } ?? righe[0]))
        scelto = pannello || intero ? primo.id : nil

        if foglioVoluto == "chiudi", Store.bancoConStatoFinto {
            for f in ["progetti-scheda", "progetti-programma"] {
                if let d = FileManager.default.contents(atPath: cartella + "\(f).\(lingua).json"),
                   let s = try? JSONDecoder().decode(SchedaProgetto.self, from: d), s.id == primo.id { schede[primo.id] = s }
            }
        }
        switch foglioVoluto {
        case "chiudi": foglio = .chiudi(primo.id)
        case "riapri": foglio = .riapri(primo.id)
        case "nuovo": foglio = .nuovo(elenco?.da_collegare?.first)


        case "aggiungi": foglio = .aggiungi(primo.id, gruppo: Self.bancoVar("SB_PROGETTI_GRUPPO"))
        case "nato": foglio = .aggiungi(primo.id, appenaNato: true)
        case "rinomina": foglio = .rinomina(primo.id)
        case "sposta": foglio = .sposta(primo.id)

        case "nuovo-nome": foglio = .nuovoNome(Self.bancoVar("SB_PROGETTI_NOME") ?? "Alfa")

        case "sessione": foglio = .sessione(primo.id)
        default: foglio = nil
        }
        if case .aggiungi(let id, _, _) = foglio { Task { await caricaAggiungi(id, store) } }

        if let c = Self.bancoVar("SB_PROGETTI_CERCA") { ricerca = c }

        collegareVai = Self.bancoVar("SB_PROGETTI_VAI")
        bancoElenco()
        guard intero, let id = scelto else { return true }
        if Store.bancoConStatoFinto {

            let file = Self.bancoVar("SB_PROGETTI_SCHEDA") == "fuori" ? "progetti-fuori" : programma ? "progetti-programma" : "progetti-scheda"
            guard let d = FileManager.default.contents(atPath: cartella + "\(file).\(lingua).json"),
                  let s = try? JSONDecoder().decode(SchedaProgetto.self, from: d), let sid = s.id else { return false }
            schede[sid] = s
            scelto = sid
            self.intero = sid
            linguette[sid] = linguettaVoluta
        } else {
            self.intero = id
        }
        return schede[self.intero ?? ""] != nil
    }





    private func bancoElenco() {
        if let o = Self.bancoVar("SB_PROGETTI_ORDINE") { ordine = o } else { ordine = "" }
        formaDentro = Self.bancoVar("SB_PROGETTI_FORMA") == "elenco" ? "elenco" : "sequenza"

        filtro = Self.bancoVar("SB_PROGETTI_FILTRO").flatMap(FiltroElencoProgetti.init(rawValue:)) ?? .tutti

        perAreaScelto = Self.bancoVar("SB_PROGETTI_PER_AREA").map { $0 != "0" }
        let cima = areeOrdinate.flatMap(\.progetti)
        switch Self.bancoVar("SB_PROGETTI_APERTI") {
        case nil: programmiAperti = []

        case "auto":
            let p = cima.first { $0.p0_dentro?.progetti?.isEmpty == false && ($0.figli ?? []).count > 1 }
                ?? cima.first { ($0.figli ?? []).count > 1 }
            programmiAperti = Set(p.map { [$0.id] } ?? [])
        case let ids?: programmiAperti = Set(ids.split(separator: ",").map { String($0) })
        }
        if Self.bancoVar("SB_PROGETTI_MENU") == "priorita" {

            let aVista = cima.flatMap { r in [r] + (programmiAperti.contains(r.id) ? (r.figli ?? []) : []) }
            menuPriorita = (aVista.first { $0.testata.priorita?.proposta == true } ?? aVista.first)?.id
        } else if Self.bancoVar("SB_PROGETTI_MENU") == "testata", let s = scelto {

            menuPriorita = "t:" + s
        } else {
            menuPriorita = nil
        }
    }




    func bancoPrima(_ store: Store) async {
        guard !Store.bancoConStatoFinto else { return }
        await carica(store)
        guard let righe = elenco?.aree?.flatMap(\.progetti), !righe.isEmpty else { return }
        let id = (righe.first { $0.aspetta_te == true } ?? righe[0]).id
        await caricaScheda(id, store)

        if let p = righe.first(where: { $0.chip != nil }), p.id != id { await caricaScheda(p.id, store) }
    }
}
