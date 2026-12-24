import Foundation













struct ControlliStato: Codable, Hashable {
    let acceso: Bool?
    let sveglia: String?
    let fonti: [ControlloFonte]?
    let impostazioni: [ControlloSoglia]?
    let parole: [String: String]?

    init(acceso: Bool?, sveglia: String?, fonti: [ControlloFonte]?,
         impostazioni: [ControlloSoglia]? = nil, parole: [String: String]? = nil) {
        self.acceso = acceso
        self.sveglia = sveglia
        self.fonti = fonti
        self.impostazioni = impostazioni
        self.parole = parole
    }

    private enum Chiavi: String, CodingKey { case acceso, sveglia, fonti, impostazioni, parole }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: Chiavi.self)
        acceso = (try? c.decodeIfPresent(Bool.self, forKey: .acceso)) ?? nil
        sveglia = (try? c.decodeIfPresent(String.self, forKey: .sveglia)) ?? nil
        fonti = ((try? c.decodeIfPresent([Lieve<ControlloFonte>].self, forKey: .fonti)) ?? nil)?.compactMap(\.valore)
        impostazioni = ((try? c.decodeIfPresent([Lieve<ControlloSoglia>].self, forKey: .impostazioni)) ?? nil)?
            .compactMap(\.valore)
        parole = (try? c.decodeIfPresent([String: String].self, forKey: .parole)) ?? nil
    }

    func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: Chiavi.self)
        try c.encodeIfPresent(acceso, forKey: .acceso)
        try c.encodeIfPresent(sveglia, forKey: .sveglia)
        try c.encodeIfPresent(fonti, forKey: .fonti)
        try c.encodeIfPresent(impostazioni, forKey: .impostazioni)
        try c.encodeIfPresent(parole, forKey: .parole)
    }


    func parola(_ chiave: String) -> String? {
        guard let p = parole?[chiave], !p.isEmpty else { return nil }
        return p
    }


    func nomeSoglia(_ chiave: String) -> String? {
        guard let n = impostazioni?.first(where: { $0.chiave == chiave })?.nome, !n.isEmpty else { return nil }
        return n
    }
}



struct ControlloFonte: Codable, Hashable {
    let fonte: String
    let stato: String?
    let riga: String?
    let ultima_lettura: String?
    let prossimo: String?
    let nota: String?
    let nuovi: Int?
    let parola_stato: String?
    let parola_nota: String?

    let dettaglio: [CoppiaInParole]?

    let fin_dove: String?


    var id: String { fonte }
    var frase: String? { riga }


    var vociDettaglio: [Voce] {
        (dettaglio ?? []).map { Voce(etichetta: $0.etichetta, valore: $0.valore) }
    }

    private enum Chiavi: String, CodingKey {
        case fonte, id, stato, riga, frase, ultima_lettura, prossimo, nota, nuovi, parola_stato, parola_nota
        case dettaglio, fin_dove
    }

    init(fonte: String, stato: String? = nil, riga: String? = nil, ultima_lettura: String? = nil, prossimo: String? = nil,
         nota: String? = nil, nuovi: Int? = nil, parola_stato: String? = nil, parola_nota: String? = nil,
         dettaglio: [CoppiaInParole]? = nil, fin_dove: String? = nil) {
        self.fonte = fonte
        self.stato = stato
        self.riga = riga
        self.ultima_lettura = ultima_lettura
        self.prossimo = prossimo
        self.nota = nota
        self.nuovi = nuovi
        self.parola_stato = parola_stato
        self.parola_nota = parola_nota
        self.dettaglio = dettaglio
        self.fin_dove = fin_dove
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: Chiavi.self)
        func s(_ k: Chiavi) -> String? { (try? c.decodeIfPresent(String.self, forKey: k)) ?? nil }
        guard let f = s(.fonte) ?? s(.id), !f.isEmpty else {
            throw DecodingError.keyNotFound(Chiavi.fonte, .init(codingPath: c.codingPath, debugDescription: "fonte"))
        }
        fonte = f
        stato = s(.stato)
        riga = s(.riga) ?? s(.frase)
        ultima_lettura = s(.ultima_lettura)
        prossimo = s(.prossimo)
        nota = s(.nota)
        nuovi = (try? c.decodeIfPresent(Int.self, forKey: .nuovi)) ?? nil
        parola_stato = s(.parola_stato)
        parola_nota = s(.parola_nota)
        dettaglio = ((try? c.decodeIfPresent([Lieve<CoppiaInParole>].self, forKey: .dettaglio)) ?? nil)?
            .compactMap(\.valore)
        fin_dove = s(.fin_dove)
    }

    func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: Chiavi.self)
        try c.encode(fonte, forKey: .fonte)
        try c.encodeIfPresent(stato, forKey: .stato)
        try c.encodeIfPresent(riga, forKey: .riga)
        try c.encodeIfPresent(ultima_lettura, forKey: .ultima_lettura)
        try c.encodeIfPresent(prossimo, forKey: .prossimo)
        try c.encodeIfPresent(nota, forKey: .nota)
        try c.encodeIfPresent(nuovi, forKey: .nuovi)
        try c.encodeIfPresent(parola_stato, forKey: .parola_stato)
        try c.encodeIfPresent(parola_nota, forKey: .parola_nota)
        try c.encodeIfPresent(dettaglio, forKey: .dettaglio)
        try c.encodeIfPresent(fin_dove, forKey: .fin_dove)
    }
}




struct CoppiaInParole: Codable, Hashable, Identifiable {
    let etichetta: String
    let valore: String
    var id: String { etichetta + "\u{1F}" + valore }
}



struct ControlloSoglia: Codable, Hashable {
    let chiave: String
    let nome: String?
}


struct FontiPagina: Codable, Hashable {
    let titolo: String?
    let sottotitolo: String?
}
