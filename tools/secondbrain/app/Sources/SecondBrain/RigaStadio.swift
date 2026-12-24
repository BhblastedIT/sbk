import SwiftUI





enum ParoleDati {
    static func frase(_ chiave: String, _ valori: [String: String] = [:]) -> String? {
        guard var t = ParoleCornice.frase("pagine_dati", chiave) else { return nil }
        for (k, v) in valori { t = t.replacingOccurrences(of: "{\(k)}", with: v) }
        return t
    }
}



struct Lieve<T: Decodable>: Decodable {
    let valore: T?
    init(from decoder: Decoder) throws { valore = try? T(from: decoder) }
}
