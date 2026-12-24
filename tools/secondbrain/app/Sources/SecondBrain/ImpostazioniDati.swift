import SwiftUI










struct SogliaTutta: Decodable, Identifiable {
    let soglia: Soglia
    let nome_en: String?
    let spiegazione_en: String?
    let unita_en: String?
    let avanzata: Bool?
    let sezione_nome: String?
    let sezione_nome_en: String?


    let valori_a_parole: [String: String]?
    let valori_a_parole_en: [String: String]?



    let frase: String?

    let vale: String?
    let vale_parola: String?
    let vale_frase: String?

    let controllo: String?
    let passo: Int?

    let dietro: String?
    let posto: PostoSoglia?
    let da_chi_quando: String?
    let effetto: String?

    let effetto_salto: String?





    let titolo: String?
    let titolo_en: String?
    let come_funziona: String?
    let come_funziona_en: String?
    let gruppo: String?
    let riga_con: RigaCon?

    let haRigaCon: Bool
    let torna_a: String?
    var id: String { soglia.id }

    private enum Chiavi: String, CodingKey {
        case nome_en, spiegazione_en, unita_en, avanzata, sezione_nome, sezione_nome_en, valori_a_parole, valori_a_parole_en
        case frase, vale, vale_parola, vale_frase, controllo, passo, dietro, posto, da_chi_quando, effetto, effetto_salto
        case titolo, titolo_en, come_funziona, come_funziona_en, gruppo, riga_con, torna_a
    }

    init(from decoder: Decoder) throws {
        soglia = try Soglia(from: decoder)
        let c = try decoder.container(keyedBy: Chiavi.self)
        nome_en = (try? c.decodeIfPresent(String.self, forKey: .nome_en)) ?? nil
        spiegazione_en = (try? c.decodeIfPresent(String.self, forKey: .spiegazione_en)) ?? nil
        unita_en = (try? c.decodeIfPresent(String.self, forKey: .unita_en)) ?? nil
        avanzata = (try? c.decodeIfPresent(Bool.self, forKey: .avanzata)) ?? nil
        sezione_nome = (try? c.decodeIfPresent(String.self, forKey: .sezione_nome)) ?? nil
        sezione_nome_en = (try? c.decodeIfPresent(String.self, forKey: .sezione_nome_en)) ?? nil
        valori_a_parole = (try? c.decodeIfPresent([String: String].self, forKey: .valori_a_parole)) ?? nil
        valori_a_parole_en = (try? c.decodeIfPresent([String: String].self, forKey: .valori_a_parole_en)) ?? nil

        frase = Self.pieno((try? c.decodeIfPresent(String.self, forKey: .frase)) ?? nil)
        vale = Self.pieno((try? c.decodeIfPresent(String.self, forKey: .vale)) ?? nil)
        vale_parola = Self.pieno((try? c.decodeIfPresent(String.self, forKey: .vale_parola)) ?? nil)
        vale_frase = Self.pieno((try? c.decodeIfPresent(String.self, forKey: .vale_frase)) ?? nil)
        controllo = Self.pieno((try? c.decodeIfPresent(String.self, forKey: .controllo)) ?? nil)
        passo = (try? c.decodeIfPresent(Int.self, forKey: .passo)) ?? nil
        dietro = (try? c.decodeIfPresent(String.self, forKey: .dietro)) ?? nil
        posto = (try? c.decodeIfPresent(PostoSoglia.self, forKey: .posto)) ?? nil
        da_chi_quando = Self.pieno((try? c.decodeIfPresent(String.self, forKey: .da_chi_quando)) ?? nil)
        effetto = Self.pieno((try? c.decodeIfPresent(String.self, forKey: .effetto)) ?? nil)
        effetto_salto = Self.pieno((try? c.decodeIfPresent(String.self, forKey: .effetto_salto)) ?? nil)
        titolo = Self.pieno((try? c.decodeIfPresent(String.self, forKey: .titolo)) ?? nil)
        titolo_en = Self.pieno((try? c.decodeIfPresent(String.self, forKey: .titolo_en)) ?? nil)
        come_funziona = Self.pieno((try? c.decodeIfPresent(String.self, forKey: .come_funziona)) ?? nil)
        come_funziona_en = Self.pieno((try? c.decodeIfPresent(String.self, forKey: .come_funziona_en)) ?? nil)

        gruppo = (try? c.decodeIfPresent(String.self, forKey: .gruppo)) ?? nil
        riga_con = (try? c.decodeIfPresent(RigaCon.self, forKey: .riga_con)) ?? nil
        haRigaCon = c.contains(.riga_con)
        torna_a = Self.pieno((try? c.decodeIfPresent(String.self, forKey: .torna_a)) ?? nil)
    }


    func aParole(_ n: Int) -> String? {
        let it = Self.pieno(valori_a_parole?[String(n)])
        return L.inglese ? (Self.pieno(valori_a_parole_en?[String(n)]) ?? it) : it
    }

    private static func pieno(_ s: String?) -> String? { (s?.isEmpty ?? true) ? nil : s }


    var nome: String {
        L.inglese ? (titolo_en ?? Self.pieno(nome_en) ?? titolo ?? soglia.nome) : (titolo ?? soglia.nome)
    }

    var spiegazione: String {
        L.inglese ? (come_funziona_en ?? Self.pieno(spiegazione_en) ?? come_funziona ?? soglia.spiegazione)
            : (come_funziona ?? soglia.spiegazione)
    }
    var unita: String { L.inglese ? (Self.pieno(unita_en) ?? soglia.unita) : soglia.unita }
    var nomeSezione: String? { L.inglese ? (Self.pieno(sezione_nome_en) ?? Self.pieno(sezione_nome)) : Self.pieno(sezione_nome) }
}



struct EsitoSoglieTutte: Decodable {
    let soglie_tutte: [Lieve<SogliaTutta>]?

    let parole: [String: String]?

    private enum Chiavi: String, CodingKey { case soglie_tutte, parole }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: Chiavi.self)
        soglie_tutte = try c.decodeIfPresent([Lieve<SogliaTutta>].self, forKey: .soglie_tutte)
        parole = (try? c.decodeIfPresent([String: String].self, forKey: .parole)) ?? nil
    }
}


struct PostoSoglia: Decodable {
    let sezione: String?
    let foglio: String?
    let sezione_nome: String?
    let foglio_nome: String?

    let dietro_nome: String?
}



struct RigaCon: Decodable {
    let chiave: String
    let prima: Bool
    let parola: String?
    let davanti: String?
}


struct RifiutoSoglia: Equatable {
    let id: String
    let testo: String
}

extension Store {


    nonisolated static let ordineSezioniNuove = ["run", "modelli", "controlli"]

    func caricaSoglieTutte() async {
        let r = await motore.chiedi(["impostazioni"])
        leggiSoglieTutte(r.dati)
    }


    func leggiSoglie(_ dati: Data) {
        if let e = try? JSONDecoder().decode(EsitoSoglie.self, from: dati), e.ok, let s = e.soglie { soglie = s }
    }

    func leggiSoglieTutte(_ dati: Data) {
        if let e = try? JSONDecoder().decode(EsitoSoglieTutte.self, from: dati), let s = e.soglie_tutte {
            soglieTutte = s.compactMap(\.valore)

            paroleImpostazioni = e.parole ?? [:]
        }
    }






    func impostaTutta(_ s: SogliaTutta, _ valore: ValoreSoglia) async {
        await impostaRiga(s.soglia, valore)
    }


    var sezioniNuove: [String] {
        let vecchie = Set(soglie.map(\.sezione))
        var viste: [String] = []
        for s in soglieTutte where !vecchie.contains(s.soglia.sezione) && !viste.contains(s.soglia.sezione) {
            viste.append(s.soglia.sezione)
        }
        let note = Store.ordineSezioniNuove.filter { viste.contains($0) }
        return note + viste.filter { !note.contains($0) }
    }
}


struct SchedeSoglieNuove: View {
    @Environment(Store.self) private var store

    var body: some View {
        ForEach(store.sezioniNuove, id: \.self) { sezione in
            SchedaSezioneSoglie(sezione: sezione, soglie: store.soglieTutte.filter { $0.soglia.sezione == sezione })
        }
    }
}



struct SchedaSezioneSoglie: View {
    let sezione: String
    let soglie: [SogliaTutta]

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.fratelli) {
            TitoloGruppo(titolo: titolo)


            RigheSoglie(voci: soglie.map { .tutta($0) })
                .scheda(interno: 0)

        }
    }


    private var titolo: String {
        if let n = soglie.lazy.compactMap(\.nomeSezione).first { return n }
        if let n = ParoleDati.frase("sezione_\(sezione)") { return n }
        return sezione.prefix(1).uppercased() + sezione.dropFirst()
    }
}
