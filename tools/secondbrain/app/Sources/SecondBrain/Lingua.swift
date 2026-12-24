import Foundation




enum L {
    static let chiave = "lingua"




    static var corrente: String {
        if let env = ProcessInfo.processInfo.environment["SB_LINGUA"], env == "it" || env == "en" { return env }


        return UserDefaults.standard.string(forKey: chiave) ?? NomeApp.linguaDiPartenza
    }
    static var inglese: Bool { corrente == "en" }



    static func dalMac(_ preferite: [String]) -> String {
        guard let prima = preferite.first?.lowercased() else { return "en" }
        return prima == "it" || prima.hasPrefix("it-") || prima.hasPrefix("it_") ? "it" : "en"
    }

    static func l(_ it: String, _ en: String) -> String { inglese ? en : it }
}
