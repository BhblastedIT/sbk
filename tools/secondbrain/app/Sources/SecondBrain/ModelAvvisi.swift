import Foundation









struct ElencoLieve<T: Codable & Hashable>: Codable, Hashable {
    let voci: [T]
    init(_ voci: [T]) { self.voci = voci }
    init(from decoder: Decoder) throws {
        var c = try decoder.unkeyedContainer()
        var out: [T] = []
        while !c.isAtEnd {

            guard let campo = try? c.decode(CampoLieve<T>.self) else { break }
            if let v = campo.valore { out.append(v) }
        }
        voci = out
    }
    func encode(to encoder: Encoder) throws { try voci.encode(to: encoder) }
}


struct AvvisiRegistro: Codable, Hashable {
    let schema: Int?
    let letto_alle: String?

    let voci: ElencoLieve<VoceAvviso>?

    let passati: ElencoLieve<AvvisoPassato>?
    let conti: CampoLieve<ContiAvvisi>?

    let testa: String?


    var testa_conto: String? = nil
    var testa_coda: String? = nil

    let file: String?

    var tutte: [VoceAvviso] { voci?.voci ?? [] }
    var chiusi: [AvvisoPassato] { passati?.voci ?? [] }
}


struct VoceAvviso: Codable, Hashable, Identifiable {

    let id: String
    let tipo: String?

    let area: String?

    let gravita: String?
    let titolo: String?
    let testo: String?
    let oggetto: CampoLieve<Oggetto>?
    let nome_oggetto: String?
    let azione: CampoLieve<Azione>?

    let dove: [String]?

    let notifica_da: String?
    let nascondibile: Bool?

    let stato: String?
    let serie: String?
    let primo_visto: String?
    let nascosto_il: String?
    let notificato_il: String?
    let da_notificare: Bool?

    var aperta: Bool { (stato ?? "aperto") == "aperto" }
    var nascosta: Bool { stato == "nascosto" }
    var salute: Salute { gravita == "info" ? .neutra : Salute(motore: gravita ?? "attenzione") }
    func sta(_ posto: String) -> Bool { dove?.contains(posto) ?? false }
}


struct AvvisoPassato: Codable, Hashable, Identifiable {
    let id: String
    let tipo: String?
    let area: String?
    let titolo: String?
    let gravita: String?
    let serie: String?
    let primo_visto: String?
    let chiuso_il: String?
    let era_nascosto: Bool?
    let nome_oggetto: String?
}




struct ContiAvvisi: Codable, Hashable {
    let pillola: Int?
    let generale: Int?
    let per_sezione: [String: Int]?
    let per_area: [String: Int]?
    let peggiore: String?
    let nascosti: Int?
    let da_notificare: Int?
}


struct CellaAreaAvvisi: Codable, Hashable, Identifiable {
    let area: String

    let sezione: String?
    let nome: String?
    let salute: String?
    let conto: Int?
    let nascosti: Int?
    let frase: String?
    let frase_nascosti: String?
    var id: String { area }
}


struct PaginaGeneraleMotore: Codable, Hashable {
    let schema: Int?

    let ultimo_run: CampoLieve<UltimoRunGenerale>?

    let passati: [String: String]?

    let nascosti: [String: String]?

    let muto: String?
}

struct UltimoRunGenerale: Codable, Hashable {
    let titolo: String
    let testo: String?
    let salute: String?
    let simbolo: String?
    let azione: CampoLieve<Azione>?
}






@MainActor
enum BancoAvvisi {
    struct Variante: Decodable {
        let avvisi: CampoLieve<AvvisiRegistro>?
        let avvisi_conti: CampoLieve<ContiAvvisi>?
        let aree: CampoLieve<ElencoLieve<CellaAreaAvvisi>>?
        let pagina_generale: CampoLieve<PaginaGeneraleMotore>?
    }

    private struct FileDelBanco: Decodable {
        let avvisi_per_scena: [String: Variante]?
    }

    private static var originale: Stato?
    private static var letteVarianti: [String: Variante]?

    private static var varianti: [String: Variante] {
        if let v = letteVarianti { return v }
        let argomenti = CommandLine.arguments
        let file = argomenti.firstIndex(of: "--stato").flatMap { $0 + 1 < argomenti.count ? argomenti[$0 + 1] : nil }
        let v = file.flatMap { FileManager.default.contents(atPath: $0) }
            .flatMap { try? JSONDecoder().decode(FileDelBanco.self, from: $0) }?.avvisi_per_scena ?? [:]
        letteVarianti = v
        return v
    }



    static func prepara(_ s: Store, scena: String, muto: Bool = false, aperti: Set<String> = []) {
        if originale == nil { originale = s.stato }
        guard var st = originale else { return }
        if let v = varianti[scena] {
            st.avvisi = v.avvisi
            st.avvisi_conti = v.avvisi_conti
            st.aree = v.aree
            st.pagina_generale = v.pagina_generale
        }
        if muto {

            st.avvisi = nil
            st.avvisi_conti = nil
            st.aree = nil
            if varianti[scena] == nil { st.pagina_generale = nil }
        }
        s.stato = st
        s.generaleAperti = aperti
    }
}
