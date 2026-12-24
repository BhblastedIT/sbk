import Foundation











struct StatoMac: Decodable {
    let ok: Bool?
    let contratto: Int?
    let scritto: String?
    let lingua: String?

    let parole: [String: String]
    let adesso: Adesso?
    let memoria_24h: Memoria24h?
    let memoria_7g: Memoria7g?
    let fermi: Fermi?
    let successo: Successo?
    let chi_pesa: ChiPesa?
    let da_migliorare: DaMigliorare?
    let disco: DiscoMac?
    let regole: RegoleStatoMac?

    let pulizia: PuliziaMac?

    let guasti: [Guasto]

    struct Guasto: Decodable {
        let parte: String?
        let errore: String?
    }

    enum CodingKeys: String, CodingKey {
        case ok, contratto, scritto, lingua, parole, adesso, memoria_24h, memoria_7g, fermi, successo, chi_pesa
        case da_migliorare, disco, regole, pulizia, guasti
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func parte<T: Decodable>(_ k: CodingKeys) -> T? { (try? c.decodeIfPresent(Lieve<T>.self, forKey: k))?.valore }
        ok = parte(.ok)
        contratto = parte(.contratto)
        scritto = parte(.scritto)
        lingua = parte(.lingua)

        let grezze: [String: Lieve<String>] = parte(.parole) ?? [:]
        parole = grezze.compactMapValues(\.valore)
        adesso = parte(.adesso)
        memoria_24h = parte(.memoria_24h)
        memoria_7g = parte(.memoria_7g)
        fermi = parte(.fermi)
        successo = parte(.successo)
        chi_pesa = parte(.chi_pesa)
        da_migliorare = parte(.da_migliorare)
        disco = parte(.disco)
        regole = parte(.regole)
        pulizia = parte(.pulizia)
        let g: [Lieve<Guasto>] = parte(.guasti) ?? []



        var lette: [Guasto] = []
        let presenti: [(CodingKeys, Bool)] = [(.adesso, adesso != nil), (.memoria_24h, memoria_24h != nil),
                                              (.memoria_7g, memoria_7g != nil), (.fermi, fermi != nil),
                                              (.successo, successo != nil), (.chi_pesa, chi_pesa != nil),
                                              (.da_migliorare, da_migliorare != nil), (.disco, disco != nil),
                                              (.regole, regole != nil), (.pulizia, pulizia != nil)]
        for (k, letta) in presenti where !letta {
            if c.contains(k), (try? c.decodeNil(forKey: k)) == false {
                lette.append(Guasto(parte: k.stringValue, errore: "not decoded"))
            }
        }
        guasti = g.compactMap(\.valore) + lette
    }



    static func leggi(_ dati: Data) -> StatoMac? {
        guard let s = try? JSONDecoder().decode(StatoMac.self, from: dati) else { return nil }
        if s.ok == false { return nil }
        let qualcosa = s.adesso != nil || s.memoria_24h != nil || s.memoria_7g != nil || s.disco != nil
            || s.regole != nil || s.successo != nil || s.chi_pesa != nil || s.pulizia != nil || !s.parole.isEmpty
        return qualcosa ? s : nil
    }


    func p(_ chiave: String, _ it: String, _ en: String, _ valori: [String: String] = [:]) -> String {
        var t = parole[chiave] ?? L.l(it, en)
        for (k, v) in valori { t = t.replacingOccurrences(of: "{\(k)}", with: v) }
        return t
    }


    func guasta(_ parte: String) -> Bool { guasti.contains { $0.parte == parte } }
}


typealias NumeroMac = Double



struct Adesso: Decodable {
    let memoria_pct: NumeroMac?
    let compressa_gb: NumeroMac?

    let compressa_testo: String?

    let livello: String?
    let soglie: [String: NumeroMac]?
    let verdetto: Verdetto?
    let numeri: Numeri?
    let scelte_tue: ScelteTue?

    let fermo: Fermo?

    struct Verdetto: Decodable {
        let frase: String?

        let tono: String?

        let chiede: String?

        let nota: String?

        let non_si_sa: [String]?
    }

    struct Numeri: Decodable {
        let memoria: Numero?
        let fermi: Numero?
        let disco: Numero?
        let regole: Numero?

        enum CodingKeys: String, CodingKey { case memoria, fermi, disco, regole }
        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: CodingKeys.self)
            func n(_ k: CodingKeys) -> Numero? { (try? c.decodeIfPresent(Lieve<Numero>.self, forKey: k))?.valore }
            memoria = n(.memoria)
            fermi = n(.fermi)
            disco = n(.disco)
            regole = n(.regole)
        }
    }

    struct Numero: Decodable {

        let vista: String?
        let titolo: String?
        let valore: String?
        let nota: String?
        let tono: String?
    }

    struct ScelteTue: Decodable {
        let n: Int?

        let urgente: Bool?
        let frase: String?
    }

    struct Fermo: Decodable {
        let dal: NumeroMac?
        let ora: String?
        let frase: String?
    }
}




struct TrattoMac: Decodable {
    let da: NumeroMac
    let a: NumeroMac
}

struct SegnoMac: Decodable {
    let t: NumeroMac

    let tipo: String?

    let chi: String?
    let parola: String?
    let frase: String?
}

struct SogliaMemoria: Decodable {
    let pct: NumeroMac
    let nome: String?
}

struct Memoria24h: Decodable {
    let da: NumeroMac?
    let a: NumeroMac?
    let passo_s: NumeroMac?
    let punti: [Punto]
    let buchi: [TrattoMac]
    let massimo: Massimo?
    let ultima_lettura: NumeroMac?
    let vecchia: Bool?
    let frase_vecchia: String?
    let soglie: [SogliaMemoria]
    let segni: [SegnoMac]

    let fermo: [TrattoMac]
    let frase_fermo: String?

    struct Punto: Decodable {
        let t: NumeroMac
        let pct: NumeroMac?
        let gb: NumeroMac?
        let tratto: Int?
    }

    struct Massimo: Decodable {
        let pct: NumeroMac?
        let t: NumeroMac?
        let ora: String?
        let frase: String?
    }

    enum CodingKeys: String, CodingKey {
        case da, a, passo_s, punti, buchi, massimo, ultima_lettura, vecchia, frase_vecchia, soglie, segni, fermo, frase_fermo
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func v<T: Decodable>(_ k: CodingKeys) -> T? { (try? c.decodeIfPresent(Lieve<T>.self, forKey: k))?.valore }
        da = v(.da); a = v(.a); passo_s = v(.passo_s)

        punti = AsseMac.campiona(((v(.punti) as [Lieve<Punto>]?) ?? []).compactMap(\.valore), 1500)
        buchi = Array(((v(.buchi) as [Lieve<TrattoMac>]?) ?? []).compactMap(\.valore).prefix(60))
        massimo = v(.massimo)
        ultima_lettura = v(.ultima_lettura)
        vecchia = v(.vecchia)
        frase_vecchia = v(.frase_vecchia)
        soglie = Array(((v(.soglie) as [Lieve<SogliaMemoria>]?) ?? []).compactMap(\.valore).prefix(6))
        segni = Array(((v(.segni) as [Lieve<SegnoMac>]?) ?? []).compactMap(\.valore).suffix(40))
        fermo = Array(((v(.fermo) as [Lieve<TrattoMac>]?) ?? []).compactMap(\.valore).prefix(60))
        frase_fermo = v(.frase_fermo)
    }
}

struct Memoria7g: Decodable {
    let da: NumeroMac?
    let a: NumeroMac?
    let passo_s: NumeroMac?
    let punti: [Punto]
    let buchi: [TrattoMac]
    let giorni: [Giorno]
    let frase: String?
    let swap: Swap?
    let segni: [SegnoMac]

    let fermo: [TrattoMac]
    let frase_fermo: String?

    struct Punto: Decodable {
        let t: NumeroMac
        let max: NumeroMac?
        let media: NumeroMac?
        let gb: NumeroMac?
        let tratto: Int?
    }

    struct Giorno: Decodable {
        let giorno: String?
        let etichetta: String?
        let max: NumeroMac?
        let campioni: NumeroMac?
        let minuti_sopra: [String: NumeroMac]?

        let minuti_fermo: [String: NumeroMac]?
    }

    struct Swap: Decodable {
        let adesso_gb: NumeroMac?
        let massimo_gb: NumeroMac?
        let frase: String?
    }

    enum CodingKeys: String, CodingKey { case da, a, passo_s, punti, buchi, giorni, frase, swap, segni, fermo, frase_fermo }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func v<T: Decodable>(_ k: CodingKeys) -> T? { (try? c.decodeIfPresent(Lieve<T>.self, forKey: k))?.valore }
        da = v(.da); a = v(.a); passo_s = v(.passo_s)

        punti = AsseMac.campiona(((v(.punti) as [Lieve<Punto>]?) ?? []).compactMap(\.valore), 1500)
        buchi = Array(((v(.buchi) as [Lieve<TrattoMac>]?) ?? []).compactMap(\.valore).prefix(60))
        giorni = Array(((v(.giorni) as [Lieve<Giorno>]?) ?? []).compactMap(\.valore).suffix(14))
        frase = v(.frase)
        swap = v(.swap)
        segni = Array(((v(.segni) as [Lieve<SegnoMac>]?) ?? []).compactMap(\.valore).suffix(40))
        fermo = Array(((v(.fermo) as [Lieve<TrattoMac>]?) ?? []).compactMap(\.valore).prefix(60))
        frase_fermo = v(.frase_fermo)
    }
}



struct VoceFermo: Decodable {
    let t: NumeroMac?
    let quando: String?
    let cosa: String?

    let tipo: String?
    let memoria_pct: NumeroMac?
    let serviva: Bool?

    let soglia_allora: NumeroMac?
    let soglia_oggi: NumeroMac?
    let frase: String?
}

struct Fermi: Decodable {

    let letti: Bool?
    let n_settimana: Int?
    let frase: String?
    let frase_vuota: String?
    let voci: [VoceFermo]?
    let piu_vecchi: [VoceFermo]?
    let ultimo_prima: String?
}

struct Successo: Decodable {
    let voci: [Voce]?
    let vuoto: String?
    let servizio_file: ServizioFile?

    struct Voce: Decodable {
        let t: NumeroMac?
        let quando: String?
        let chi: String?
        let chi_parola: String?
        let tipo: String?
        let frase: String?
    }

    struct ServizioFile: Decodable {
        let soglia_gb: NumeroMac?
        let frase_regola: String?
        let riavvii: [Riavvio]?
        let vuoto: String?
    }

    struct Riavvio: Decodable {
        let t: NumeroMac?
        let quando: String?
        let chi: String?
        let prima_gb: NumeroMac?
        let dopo_gb: NumeroMac?
        let esito: String?
        let frase: String?
    }
}

struct ChiPesa: Decodable {
    let voci: [Voce]?

    let ram_gb: NumeroMac?
    let ora: String?
    let vecchia: Bool?
    let frase_vecchia: String?

    let usata_gb: NumeroMac?
    let resto_gb: NumeroMac?
    let resto_peso: String?
    let frase_resto: String?

    let resto_primi_gb: NumeroMac?
    let resto_primi_peso: String?
    let frase_resto_primi: String?

    enum CodingKeys: String, CodingKey {
        case voci, ram_gb, ora, vecchia, frase_vecchia, usata_gb, resto_gb, resto_peso, frase_resto
        case resto_primi_gb, resto_primi_peso, frase_resto_primi
    }


    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func v<T: Decodable>(_ k: CodingKeys) -> T? { (try? c.decodeIfPresent(Lieve<T>.self, forKey: k))?.valore }
        voci = (v(.voci) as [Lieve<Voce>]?).map { Array($0.compactMap(\.valore).prefix(20)) }
        ram_gb = v(.ram_gb); ora = v(.ora); vecchia = v(.vecchia); frase_vecchia = v(.frase_vecchia)
        usata_gb = v(.usata_gb); resto_gb = v(.resto_gb); resto_peso = v(.resto_peso); frase_resto = v(.frase_resto)
        resto_primi_gb = v(.resto_primi_gb); resto_primi_peso = v(.resto_primi_peso)
        frase_resto_primi = v(.frase_resto_primi)
    }

    struct Voce: Decodable {
        let chiave: String?
        let nome: String?
        let gb: NumeroMac?

        let nostro: Bool?
        let frase: String?

        let n: NumeroMac?

        let peso: String?

        let albero_gb: NumeroMac?
        let albero_peso: String?

        enum CodingKeys: String, CodingKey { case chiave, nome, gb, nostro, frase, n, peso, albero_gb, albero_peso }

        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: CodingKeys.self)
            func v<T: Decodable>(_ k: CodingKeys) -> T? { (try? c.decodeIfPresent(Lieve<T>.self, forKey: k))?.valore }
            chiave = v(.chiave); nome = v(.nome); gb = v(.gb); nostro = v(.nostro); frase = v(.frase); n = v(.n)
            peso = v(.peso); albero_gb = v(.albero_gb); albero_peso = v(.albero_peso)
        }
    }
}

struct DaMigliorare: Decodable {
    let voci: [Voce]?
    let vuoto: String?
    let controllato_alle: String?

    let vicino: Vicino?

    enum CodingKeys: String, CodingKey { case voci, vuoto, controllato_alle, vicino }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func v<T: Decodable>(_ k: CodingKeys) -> T? { (try? c.decodeIfPresent(Lieve<T>.self, forKey: k))?.valore }
        voci = (v(.voci) as [Lieve<Voce>]?).map { Array($0.compactMap(\.valore).prefix(20)) }
        vuoto = v(.vuoto); controllato_alle = v(.controllato_alle); vicino = v(.vicino)
    }

    struct Voce: Decodable {
        let chiave: String?
        let frase: String?
        let chi: String?
        let chi_parola: String?
    }


    struct Vicino: Decodable {
        let frase: String?
        init(from decoder: Decoder) throws {
            if let s = try? decoder.singleValueContainer().decode(String.self) {
                frase = s
                return
            }
            struct Oggetto: Decodable { let frase: String? }
            frase = (try? Oggetto(from: decoder))?.frase
        }
    }
}



struct DiscoMac: Decodable {
    let libero_gb: NumeroMac?
    let totale_gb: NumeroMac?
    let percento_libero: NumeroMac?

    let ritmo_gb_giorno: NumeroMac?
    let ritmo_gb_ora: NumeroMac?
    let giorni_autonomia: NumeroMac?
    let ore_alla_fine: NumeroMac?
    let salute: String?
    let motivo: String?
    let frase: String?
    let frase_ritmo: String?
    let storia: [Punto]?
    let buchi: [TrattoMac]?
    let frase_buchi: String?
    let proiezione: Proiezione?
    let chi_riempie: String?

    let ritmo_ore_punti: NumeroMac?
    let storia_letta: Bool?


    let soglie: [String: NumeroMac]?

    let libero_testo: String?
    let giorni_testo: String?
    let frase_ritmo_ore: String?
    let frase_buchi_ore: String?
    let frase_soglie: String?
    let frase_testa: String?
    let tono_testa: String?

    enum CodingKeys: String, CodingKey {
        case libero_gb, totale_gb, percento_libero, ritmo_gb_giorno, ritmo_gb_ora, giorni_autonomia, ore_alla_fine
        case salute, motivo, frase, frase_ritmo, storia, buchi, frase_buchi, proiezione, chi_riempie, ritmo_ore_punti
        case storia_letta, soglie, libero_testo, giorni_testo, frase_ritmo_ore, frase_buchi_ore, frase_soglie
        case frase_testa, tono_testa
    }



    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func v<T: Decodable>(_ k: CodingKeys) -> T? { (try? c.decodeIfPresent(Lieve<T>.self, forKey: k))?.valore }
        libero_gb = v(.libero_gb); totale_gb = v(.totale_gb); percento_libero = v(.percento_libero)
        ritmo_gb_giorno = v(.ritmo_gb_giorno); ritmo_gb_ora = v(.ritmo_gb_ora); giorni_autonomia = v(.giorni_autonomia)
        ore_alla_fine = v(.ore_alla_fine); salute = v(.salute); motivo = v(.motivo); frase = v(.frase)
        frase_ritmo = v(.frase_ritmo)


        storia = (v(.storia) as [Lieve<Punto>]?).map { AsseMac.campiona($0.compactMap(\.valore).sorted { $0.t < $1.t }, 1500) }
        buchi = (v(.buchi) as [Lieve<TrattoMac>]?).map { Array($0.compactMap(\.valore).prefix(60)) }
        frase_buchi = v(.frase_buchi); proiezione = v(.proiezione); chi_riempie = v(.chi_riempie)
        ritmo_ore_punti = v(.ritmo_ore_punti); storia_letta = v(.storia_letta)
        soglie = (v(.soglie) as [String: Lieve<NumeroMac>]?)?.compactMapValues(\.valore)
        libero_testo = v(.libero_testo); giorni_testo = v(.giorni_testo); frase_ritmo_ore = v(.frase_ritmo_ore)
        frase_buchi_ore = v(.frase_buchi_ore); frase_soglie = v(.frase_soglie); frase_testa = v(.frase_testa)
        tono_testa = v(.tono_testa)
    }

    struct Punto: Decodable {
        let t: NumeroMac
        let gb: NumeroMac?
        let tratto: Int?
    }

    struct Proiezione: Decodable {
        let giorni: NumeroMac?
        let fine_t: NumeroMac?
    }
}

struct RegoleStatoMac: Decodable {
    let scritto: String?
    let vecchia: Bool?
    let frase_vecchia: String?
    let totale: Int?
    let a_posto: Int?
    let frase_conto: String?
    let da_scegliere: [DaScegliere]?
    let sistemate: [Sistemata]?
    let sistemate_vuoto: String?
    let striscia: Striscia?
    let sempre_a_posto: [String]?
    let frase_sempre: String?

    enum CodingKeys: String, CodingKey {
        case scritto, vecchia, frase_vecchia, totale, a_posto, frase_conto, da_scegliere, sistemate, sistemate_vuoto
        case striscia, sempre_a_posto, frase_sempre
    }



    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func v<T: Decodable>(_ k: CodingKeys) -> T? { (try? c.decodeIfPresent(Lieve<T>.self, forKey: k))?.valore }
        scritto = v(.scritto); vecchia = v(.vecchia); frase_vecchia = v(.frase_vecchia)
        totale = v(.totale); a_posto = v(.a_posto); frase_conto = v(.frase_conto)

        da_scegliere = (v(.da_scegliere) as [Lieve<DaScegliere>]?).map { Array($0.compactMap(\.valore).prefix(20)) }
        sistemate = (v(.sistemate) as [Lieve<Sistemata>]?).map { Array($0.compactMap(\.valore).prefix(20)) }
        sistemate_vuoto = v(.sistemate_vuoto)
        striscia = v(.striscia)
        sempre_a_posto = (v(.sempre_a_posto) as [Lieve<String>]?)?.compactMap(\.valore)
        frase_sempre = v(.frase_sempre)
    }

    struct DaScegliere: Decodable {
        let chiave: String?
        let nome: String?
        let dal: String?
        let dal_frase: String?

        let gravita: String?
        let frase: String?

        enum CodingKeys: String, CodingKey { case chiave, nome, dal, dal_frase, gravita, frase }


        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: CodingKeys.self)
            func v<T: Decodable>(_ k: CodingKeys) -> T? { (try? c.decodeIfPresent(Lieve<T>.self, forKey: k))?.valore }
            chiave = v(.chiave); nome = v(.nome); dal = v(.dal); dal_frase = v(.dal_frase); gravita = v(.gravita)
            frase = v(.frase)
        }
    }

    struct Sistemata: Decodable {
        let t: NumeroMac?
        let quando: String?
        let frase: String?
    }

    struct Striscia: Decodable {
        let inizio: NumeroMac?
        let ore: Int?
        let da: NumeroMac?
        let frase_inizio: String?
        let legenda: [String: String]?
        let regole: [Riga]?

        enum CodingKeys: String, CodingKey { case inizio, ore, da, frase_inizio, legenda, regole }

        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: CodingKeys.self)
            func v<T: Decodable>(_ k: CodingKeys) -> T? { (try? c.decodeIfPresent(Lieve<T>.self, forKey: k))?.valore }
            inizio = v(.inizio); ore = v(.ore); da = v(.da); frase_inizio = v(.frase_inizio)
            legenda = (v(.legenda) as [String: Lieve<String>]?)?.compactMapValues(\.valore)
            regole = (v(.regole) as [Lieve<Riga>]?).map { Array($0.compactMap(\.valore).prefix(30)) }
        }

        struct Riga: Decodable {
            let chiave: String?
            let nome: String?

            let celle: [Int]?
            let giri_da_guardare: Int?
            let giri: Int?

            enum CodingKeys: String, CodingKey { case chiave, nome, celle, giri_da_guardare, giri }

            init(from decoder: Decoder) throws {
                let c = try decoder.container(keyedBy: CodingKeys.self)
                func v<T: Decodable>(_ k: CodingKeys) -> T? { (try? c.decodeIfPresent(Lieve<T>.self, forKey: k))?.valore }
                chiave = v(.chiave); nome = v(.nome); giri_da_guardare = v(.giri_da_guardare); giri = v(.giri)

                celle = (v(.celle) as [Lieve<Int>]?).map { Array($0.prefix(24 * 8)).map { $0.valore ?? 0 } }
            }
        }
    }
}






enum VistaStatoMac: String, CaseIterable, Identifiable {
    case dashboard, memoria, disco, regole, pulizia
    var id: String { rawValue }


    init?(salto: String?) {
        switch salto {
        case "memoria": self = .memoria
        case "disco": self = .disco
        case "regole": self = .regole
        case "pulizia": self = .pulizia
        case "dashboard": self = .dashboard
        default: return nil
        }
    }
}



extension Store {




    func caricaStatoMac(forza: Bool = false) async {
        if statoMacFisso { return }
        if modoIstantanea && statoMac != nil { return }
        if !forza, let ultima = statoMacChiestoAlle, Date().timeIntervalSince(ultima) < 60 { return }
        statoMacChiestoAlle = Date()
        let r = await motore.chiedi(["stato-mac"])
        if let nuovo = StatoMac.leggi(r.dati) {
            statoMac = nuovo
            statoMacLettoAlle = Date()
            erroreStatoMac = nil
        } else {
            erroreStatoMac = StatoMac.fraseNonLetta(r.dati, scaduto: r.scaduto, parole: statoMac?.parole ?? [:])
        }
    }
}

extension StatoMac {


    static func fraseNonLetta(_ dati: Data, scaduto: Bool, parole: [String: String]) -> String {
        if scaduto {
            return parole["non_risponde"] ?? L.l("Lo stato del Mac non ha risposto entro un minuto.",
                                                 "Mac status didn't answer within a minute.")
        }

        struct Caduto: Decodable { let ok: Bool?; let frase: String? }
        if let c = try? JSONDecoder().decode(Caduto.self, from: dati), c.ok == false {
            return c.frase ?? parole["stato_non_si_legge"]
                ?? L.l("Lo stato del Mac adesso non si legge.", "Mac status can't be read right now.")
        }
        return fraseManca
    }



    static var fraseManca: String {
        L.l("Questa pagina non c'è ancora. Qui sotto quello che dicono le altre letture.",
            "This page isn't available yet. Below is what the other readings show.")
    }
}
