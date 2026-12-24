import Foundation
import Observation
import os






@MainActor
enum RicercaProgetti {


    struct Trovato: Hashable, Identifiable {
        let id: String
        let nome: String
        var codice: String? = nil
        let punti: Double
        let perche: RicercaNucleo.Perche


        var frase: String { RicercaProgetti.frase(perche) }
    }


    @Observable
    final class Segno {
        var versione = 0
        var conIndice = false
    }

    static let segno = Segno()
    private static var indice: RicercaNucleo.Indice?
    private static var firmaIndice: String?
    private static var inViaggio: String?

    private static var nomi: [(id: String, nome: String)] = []
    private static let registro = Logger(subsystem: "local.sbk.secondbrain", category: "ricerca-progetti")
    private static let scadenza: TimeInterval = 30

    static var conIndice: Bool { indice != nil }
    static var firma: String? { firmaIndice }





    @discardableResult
    static func aggiorna(firma: String?, motore: Motore? = nil) -> Task<Void, Never>? {
        guard let firma, !firma.isEmpty else { return nil }


        guard firma != firmaIndice, firma != inViaggio, firma != firmaRifiutata else { return nil }
        let m = motore ?? motoreDiPartenza ?? Motore(radice: UserDefaults.standard.string(forKey: "radice")
                                                       ?? Store.radiceTrovata)
        inViaggio = firma
        chieste += 1
        return Task { @MainActor in
            let r = await m.chiedi(["progetti", "indice"], scadenza: scadenza)
            defer { if inViaggio == firma { inViaggio = nil } }
            guard !r.rifiutataNelBanco, r.codice == 0, !r.scaduto else {
                registro.notice("index not read, code \(r.codice), the previous search stays")
                if !r.scaduto { firmaRifiutata = firma }
                return
            }
            let dati = r.dati
            let ind = await Task.detached(priority: .userInitiated) { () -> RicercaNucleo.Indice? in
                RicercaNucleo.leggi(dati)?.indice()
            }.value
            guard let ind else {
                registro.notice("index not readable, the previous search stays")
                firmaRifiutata = firma
                return
            }

            metti(ind, firma: firma)
        }
    }


    static var motoreDiPartenza: Motore?
    private static var firmaRifiutata: String?

    private(set) static var chieste = 0


    static func metti(_ ind: RicercaNucleo.Indice?, firma: String?) {
        indice = ind
        firmaIndice = ind == nil ? nil : firma
        segno.versione += 1
        segno.conIndice = ind != nil
    }




    @discardableResult
    static func mettiDalBanco(_ percorso: String) -> Bool {
        guard let dati = FileManager.default.contents(atPath: percorso), let letto = RicercaNucleo.leggi(dati) else {
            return false
        }
        metti(letto.indice(), firma: letto.firma ?? "banco")
        return true
    }


    static func nomiDiRipiego(_ v: [(id: String, nome: String)]) {
        nomi = v
    }





    static func cerca(_ testo: String, nomi altri: [(id: String, nome: String)]? = nil) -> [Trovato] {
        _ = segno.versione
        let q = testo.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !RicercaNucleo.piega(q).isEmpty else { return [] }
        if let indice {
            let nomiVoci = indice.nomiVoci[L.corrente] ?? [:]
            let trovati = indice.cerca(q).map {
                Trovato(id: $0.id, nome: $0.nome, codice: $0.codice, punti: $0.punti,
                        perche: leggibile($0.perche, nomiVoci))
            }



            let visti = Set(trovati.map(\.id))
            return trovati + soloNome(q, altri ?? nomi).filter { !visti.contains($0.id) }.map {
                Trovato(id: $0.id, nome: $0.nome, codice: $0.codice, punti: 1, perche: $0.perche)
            }
        }
        return soloNome(q, altri ?? nomi)
    }




    nonisolated static func leggibile(_ p: RicercaNucleo.Perche, _ nomi: [String: String]) -> RicercaNucleo.Perche {
        guard p.campo == "campo" else { return p }
        let nome = nomi[p.dove] ?? p.dove.replacingOccurrences(of: "_", with: " ")
        return RicercaNucleo.Perche(campo: p.campo, modo: p.modo, forma: p.forma, dove: nome, campi: p.campi)
    }


    static func soloNome(_ q: String, _ elenco: [(id: String, nome: String)]) -> [Trovato] {
        let pq = RicercaNucleo.piega(q)
        guard !pq.isEmpty else { return [] }
        return elenco.filter { RicercaNucleo.piega($0.nome).contains(pq) }
            .sorted { $0.nome.localizedStandardCompare($1.nome) == .orderedAscending }
            .map {
                Trovato(id: $0.id, nome: $0.nome, punti: 100,
                        perche: RicercaNucleo.Perche(campo: "nome", modo: "parola", forma: pq, dove: $0.nome, campi: ["nome"]))
            }
    }



    nonisolated static func frase(_ p: RicercaNucleo.Perche) -> String {
        if p.campo == "nome" && ["parola", "inizio", "tutte le parole"].contains(p.modo) { return "" }
        let dove = p.dove
        let base: String
        switch p.campo {
        case "nome": base = L.l("Nel nome «\(dove)»", "In the name “\(dove)”")
        case "nome_passato": base = L.l("Si chiamava «\(dove)»", "Previously called “\(dove)”")
        case "alias": base = L.l("Detto anche «\(dove)»", "Also called “\(dove)”")
        case "codice": base = L.l("Codice \(dove)", "Code \(dove)")

        case "numero_prima": base = L.l("Numero di prima \(dove)", "Former number \(dove)")
        case "pagina": base = L.l("Nella pagina «\(dove)»", "In the page “\(dove)”")
        case "cartella": base = L.l("Nella cartella «\(dove)»", "In the folder “\(dove)”")
        case "task": base = L.l("Nella task «\(dove)»", "In the task “\(dove)”")
        case "entita": base = L.l("Legato a «\(dove)»", "Linked to “\(dove)”")
        default: base = L.l("Nella voce «\(dove)»", "Under “\(dove)”")
        }
        switch p.modo {
        case "sinonimo": return base + " · " + L.l("vicino a «\(p.forma)»", "close to “\(p.forma)”")
        case "refuso": return base + " · " + L.l("trovato «\(p.forma)»", "found “\(p.forma)”")
        case "cifre": return base + " · " + L.l("letto come «\(p.forma)»", "read as “\(p.forma)”")
        case "parole vicine", "spazi": return base + " · " + L.l("parole vicine", "words together")
        case "alcune parole": return base + " · " + L.l("con una parte delle parole", "with some of the words")
        default: return base
        }
    }






    nonisolated static func prova(casi: String) -> Int32 {
        ProvaRicercaCasi.esegui(percorso: casi, stampa: { print($0) })
    }
}
