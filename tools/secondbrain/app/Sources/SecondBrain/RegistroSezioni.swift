import AppKit
import SwiftUI
















@objc protocol EstensionePersonal: AnyObject {
    @MainActor static func registra()
}



struct PostoInBarra {
    let parte: Int
    var prima: Sezione? = nil
}


struct SchedaSezione {
    let sezione: Sezione

    let nome: () -> String

    let aiuto: () -> String

    let simbolo: String

    var tasto: (KeyEquivalent, EventModifiers)? = nil

    let pagina: @MainActor (Stato) -> AnyView

    var conto: (@MainActor (Store, Stato?) -> Int)? = nil

    var barra: PostoInBarra? = nil


    var indirizzo: (@MainActor (Store, [String], String?) -> Void)? = nil
}



struct ScenaDiEstensione {
    let nome: String
    let dopo: String

    var soloLaSua = false

    let prepara: (Store) -> Void
}




struct RimandoAPagina {
    let sezione: Sezione

    var nome: (@MainActor (Store) -> String)? = nil

    let cosa: () -> String

    var apri: (@MainActor (Store) -> Void)? = nil
}






struct TrattoCorsia: Hashable, Identifiable {
    let id: String
    let da: Date
    let a: Date
    var tono: String = Tono.neutro.rawValue
    var aiuto: String = ""
    var chiuso = false
    var nascosto = false



    static let minimo: TimeInterval = 2 * 3600
}





struct RigaParte {
    let id: String
    let dati: DatiTessera
    var vecchio = false
    var corsia: [TrattoCorsia]? = nil
    var dal: (frase: String, giorno: Date)? = nil
    var apri: (@MainActor (Store) -> Void)? = nil
}


enum RegistroSezioni {
    nonisolated(unsafe) private static var pronto = false
    nonisolated(unsafe) private static var schede: [String: SchedaSezione] = [:]
    nonisolated(unsafe) private static var ordine: [Sezione] = []
    nonisolated(unsafe) private static var diEstensioni: [Sezione] = []



    nonisolated(unsafe) static var azioni: [String: @MainActor (Store, Azione, Oggetto?) -> Void] = [:]

    nonisolated(unsafe) static var apriPrima: [@MainActor (Store, Oggetto, String?) -> Bool] = []

    nonisolated(unsafe) static var tipiCheSiAprono: Set<String> = []

    nonisolated(unsafe) static var ruoli: [String: Sezione] = [:]

    nonisolated(unsafe) static var inStatoDelMac: [@MainActor (Stato, [Automatismo]) -> AnyView] = []



    nonisolated(unsafe) static var automatismiAltrove: (@MainActor () -> String)? = nil



    nonisolated(unsafe) static var schedaRegoleMac: (@MainActor (RegoleMac, Bool, Set<String>, Bool) -> AnyView)? = nil


    nonisolated(unsafe) static var pagineSpesa: [String: @MainActor (Stato) -> AnyView] = [:]


    nonisolated(unsafe) static var inOverviewParti: [@MainActor (Stato) -> RigaParte?] = []


    nonisolated(unsafe) static var inOverviewVerdetto: [@MainActor (Stato, Store) -> RigaVerdetto?] = []

    nonisolated(unsafe) static var campiDelloStato: Set<String> = []

    nonisolated(unsafe) static var prove: [(opzione: String, fai: @MainActor () -> Bool)] = []

    nonisolated(unsafe) static var proveCucitura: [@MainActor (Store, (String, Bool) -> Void) -> Void] = []

    nonisolated(unsafe) static var scene: [ScenaDiEstensione] = []

    nonisolated(unsafe) static var caricaPerScene: [@MainActor (Store, (String) -> Bool) async -> Void] = []


    nonisolated(unsafe) static var misure: [String: [@MainActor (Store, Stato, (String, AnyView) -> Void) async -> Void]] = [:]


    nonisolated(unsafe) static var dalBanco: [@MainActor (Data) -> Void] = []


    nonisolated(unsafe) static var primaDellaScena: [@MainActor (String) -> @MainActor () -> Void] = []

    nonisolated(unsafe) static var azioniCheAprono: Set<String> = []


    nonisolated(unsafe) static var rimandiAPagine: [RimandoAPagina] = []


    static var rimandiDelleEstensioni: [RimandoAPagina] {
        prepara()
        return rimandiAPagine.filter { schede[$0.sezione.rawValue] != nil }
    }


    static func prepara() {
        guard !pronto else { return }
        pronto = true
        for s in SezioniProdotto.schede() { aggiungi(s, diEstensione: false) }
        MainActor.assumeIsolated { cercaEstensioni() }
    }


    static func aggiungi(_ scheda: SchedaSezione, diEstensione: Bool = true) {
        let k = scheda.sezione.rawValue
        if schede[k] == nil {
            ordine.append(scheda.sezione)
            if diEstensione { diEstensioni.append(scheda.sezione) }
        }
        schede[k] = scheda
    }






    @MainActor private static func cercaEstensioni() {
        var info = Dl_info()
        guard dladdr(#dsohandle, &info) != 0, let immagine = info.dli_fname else { return }
        var n: UInt32 = 0
        guard let nomi = objc_copyClassNamesForImage(immagine, &n) else { return }
        defer { free(UnsafeMutableRawPointer(mutating: nomi)) }
        let protocollo: Protocol = EstensionePersonal.self
        var trovate: [String] = []
        for i in 0..<Int(n) {
            let nome = String(cString: nomi[i])
            if let c = NSClassFromString(nome), class_conformsToProtocol(c, protocollo) { trovate.append(nome) }
        }
        for nome in trovate.sorted() {
            (NSClassFromString(nome) as? EstensionePersonal.Type)?.registra()
        }
    }

    static func scheda(_ s: Sezione) -> SchedaSezione? {
        prepara()
        return schede[s.rawValue]
    }

    static func conosce(_ rawValue: String) -> Bool {
        prepara()
        return schede[rawValue] != nil
    }


    static var tutte: [Sezione] {
        prepara()
        return ordine
    }


    static var estensioni: [Sezione] {
        prepara()
        return diEstensioni
    }


    static func perRuolo(_ ruolo: String) -> Sezione? {
        prepara()
        return ruoli[ruolo]
    }


    static func paginaSpesa(_ modo: String) -> (@MainActor (Stato) -> AnyView)? {
        prepara()
        return pagineSpesa[modo]
    }


    static func parti(_ delProdotto: [[Sezione]]) -> [[Sezione]] {
        var fuori = delProdotto
        for s in estensioni {
            guard let posto = schede[s.rawValue]?.barra, posto.parte >= 0, posto.parte < fuori.count else { continue }
            if let prima = posto.prima, let i = fuori[posto.parte].firstIndex(of: prima) {
                fuori[posto.parte].insert(s, at: i)
            } else {
                fuori[posto.parte].append(s)
            }
        }
        return fuori
    }


    @MainActor static func pagina(_ s: Sezione, _ stato: Stato) -> AnyView {
        scheda(s)?.pagina(stato) ?? AnyView(EmptyView())
    }


    static func conScene<T>(_ elenco: [T], nome: (T) -> String, crea: (ScenaDiEstensione) -> T) -> [T] {
        prepara()
        var fuori = elenco
        var rimaste = scene
        var giro = 0
        while !rimaste.isEmpty, giro <= scene.count {
            giro += 1
            var ancora: [ScenaDiEstensione] = []
            for s in rimaste {
                if let i = fuori.firstIndex(where: { nome($0) == s.dopo }) {
                    fuori.insert(crea(s), at: i + 1)
                } else {
                    ancora.append(s)
                }
            }
            rimaste = ancora
        }
        return fuori + rimaste.map(crea)
    }


    @MainActor static func misura(_ punto: String, _ store: Store, _ stato: Stato, _ minima: (String, AnyView) -> Void) async {
        prepara()
        for m in misure[punto] ?? [] { await m(store, stato, minima) }
    }
}




struct CampiInPiu: Codable {
    let campi: [String: Data]


    func campo<T: Decodable>(_ chiave: String, _ tipo: T.Type = T.self) -> T? {
        campi[chiave].flatMap { try? JSONDecoder().decode(T.self, from: $0) }
    }
}

extension Stato {


    static func leggi(_ dati: Data) throws -> Stato {
        var s = try JSONDecoder().decode(Stato.self, from: dati)
        s.prendiCampiInPiu(dati)
        return s
    }


    mutating func prendiCampiInPiu(_ dati: Data) {


        RegistroSezioni.prepara()
        guard !RegistroSezioni.campiDelloStato.isEmpty, campiInPiu == nil else { return }
        guard let radice = (try? JSONSerialization.jsonObject(with: dati)) as? [String: Any] else { return }
        prendiCampiInPiu(radice)
    }

    mutating func prendiCampiInPiu(_ radice: [String: Any]) {
        RegistroSezioni.prepara()
        let chiavi = RegistroSezioni.campiDelloStato
        guard !chiavi.isEmpty, campiInPiu == nil else { return }
        var campi: [String: Data] = [:]
        for k in chiavi {
            if let v = radice[k], let d = try? JSONSerialization.data(withJSONObject: v, options: [.fragmentsAllowed]) {
                campi[k] = d
            }
        }
        campiInPiu = CampiInPiu(campi: campi)
    }
}
