import Foundation





















enum RicercaNucleo {



    static let pesiCampo: [String: Double] = [
        "codice": 100, "numero_prima": 95, "nome": 100, "nome_passato": 90, "alias": 85, "campo": 50, "pagina": 40,
        "cartella": 40, "entita": 35, "task": 30,
    ]
    static let pesiModo: [String: Double] = [
        "parola": 1.0, "spazi": 0.9, "cifre": 0.9, "inizio": 0.85, "radice": 0.8, "sinonimo": 0.6, "refuso": 0.5,
    ]
    static let premioAltroCampo = 5.0
    static let altriCampiMax = 4
    static let premioVicine = 25.0

    static let premioUguale = 30.0
    static let campiUguali: Set<String> = ["codice", "numero_prima", "nome", "alias"]
    static let inizioPieno = 4.0
    static let refusoMin = 5
    static let refusoUno = 7
    static let radiceMin = 6
    static let domandaBreve = 2


    static let campiCorti: Set<String> = [
        "codice", "numero_prima", "nome", "nome_passato", "alias", "entita", "pagina",
    ]

    static let campiBrevi: Set<String> = ["codice", "numero_prima", "nome", "alias"]

    static let campiAttaccati: Set<String> = ["codice", "numero_prima", "alias"]

    static let numeri: [String: String] = [
        "0": "zero", "1": "uno", "2": "due", "3": "tre", "4": "quattro", "5": "cinque", "6": "sei", "7": "sette",
        "8": "otto", "9": "nove", "10": "dieci",
    ]
    static let lettere: [String: String] = [
        "a": "a", "b": "bi", "c": "ci", "d": "di", "e": "e", "f": "effe", "g": "gi", "h": "acca", "i": "i",
        "k": "cappa", "l": "elle", "m": "emme", "n": "enne", "o": "o", "p": "pi", "q": "cu", "r": "erre", "s": "esse",
        "t": "ti", "u": "u", "v": "vu", "w": "doppiavu", "x": "ics", "y": "ipsilon", "z": "zeta",
    ]



    static let sinonimiForti: [[String]] = [
        ["acquisizione", "acquisizioni", "acquisition", "acquisto", "acquisire", "rilevare", "comprare", "buyout", "m&a",
         "fusione", "merger"],
        ["contratto", "contract", "accordo", "agreement"],
        ["riservatezza", "nda", "non disclosure"],
        ["investitore", "investitori", "investor", "investors"],
        ["raccolta", "fundraising", "round", "aumento di capitale"],
        ["sito", "website", "sito web", "landing", "pagina web"],
        ["ecommerce", "e-commerce", "negozio online", "shop", "online store"],
        ["fattura", "fatture", "invoice", "fatturazione", "billing"],
        ["assunzione", "assunzioni", "hiring", "recruiting", "selezione"],
        ["prezzo", "prezzi", "pricing", "listino"],
        ["campagna", "campagne", "campaign", "inserzioni", "ads", "adv", "pubblicità"],
        ["presentazione", "deck", "slide", "pitch deck"],
        ["contenuti", "content", "editoriale"],
        ["motore", "engine", "automazione", "automation"],
        ["relazioni", "relationship", "rete", "network"],
        ["cliente", "clienti", "customer", "client"],
    ]

    static let sinonimiVicini: [String: [String]] = [
        "acquisizione": ["socio", "soci", "entrare socio", "quota", "quote", "partecipazione", "stake", "equity",
                         "term sheet", "lettera d'intenti", "loi", "due diligence", "closing", "valutazione", "cessione"],
        "investitore": ["socio", "quota", "term sheet", "equity"],
        "assunzione": ["candidato", "candidati", "colloquio", "talent"],
        "sito": ["dominio", "domain", "seo"],
        "campagna": ["lead", "contatti", "outreach"],
        "contratto": ["firma", "signature"],
        "motore": ["pipeline", "agenti"],
        "presentazione": ["artifact", "pagina"],
    ]



    private static let segniSpeciali: [Character: String] = [
        "ø": "o", "ł": "l", "đ": "d", "œ": "oe", "æ": "ae", "ß": "ss", "ı": "i",
    ]

    private static func speciali(_ s: String) -> String {
        guard s.contains(where: { segniSpeciali[$0] != nil }) else { return s }
        var out = ""
        for c in s { out += segniSpeciali[c] ?? String(c) }
        return out
    }


    static func piega(_ s: String) -> String {
        let scomposta = speciali(s.lowercased()).decomposedStringWithCompatibilityMapping
        var senzaSegni = String.UnicodeScalarView()
        for u in scomposta.unicodeScalars where u.properties.canonicalCombiningClass == .notReordered {
            senzaSegni.append(u)
        }
        let pulita = speciali(String(senzaSegni))
        var out: [UInt8] = []
        out.reserveCapacity(pulita.utf8.count)
        var spazio = true
        for u in pulita.unicodeScalars {
            let v = u.value
            if (v >= 97 && v <= 122) || (v >= 48 && v <= 57) {
                out.append(UInt8(v))
                spazio = false
            } else if !spazio {
                out.append(32)
                spazio = true
            }
        }
        if out.last == 32 { out.removeLast() }
        return String(decoding: out, as: UTF8.self)
    }

    static func parole(_ piegata: String) -> [String] {
        piegata.split(separator: " ").map(String.init)
    }


    static func variantiCifre(_ tok: String) -> [String] {
        let b = Array(tok.utf8)
        func cifra(_ x: UInt8) -> Bool { x >= 48 && x <= 57 }
        func lettera(_ x: UInt8) -> Bool { x >= 97 && x <= 122 }
        guard b.count <= 4, b.contains(where: cifra), b.contains(where: lettera) else { return [] }
        var letta = ""
        var i = 0
        while i < b.count {
            let pezzo: String
            if cifra(b[i]) {
                var j = i
                while j < b.count && cifra(b[j]) { j += 1 }
                pezzo = String(decoding: b[i..<j], as: UTF8.self)
                i = j
            } else if lettera(b[i]) {
                pezzo = String(decoding: b[i...i], as: UTF8.self)
                i += 1
            } else {
                i += 1
                continue
            }
            guard let w = numeri[pezzo] ?? lettere[pezzo] else { return [] }
            letta += w
        }
        return [letta]
    }


    static func distanza(_ a: [UInt8], _ b: [UInt8], tetto: Int) -> Int {
        if abs(a.count - b.count) > tetto { return tetto + 1 }
        var prec2: [Int]? = nil
        var prec = Array(0...b.count)
        var i = 0
        for ca in a {
            i += 1
            var cur = [Int](repeating: 0, count: b.count + 1)
            cur[0] = i
            var minimo = i
            var j = 0
            for cb in b {
                j += 1
                cur[j] = Swift.min(prec[j] + 1, cur[j - 1] + 1, prec[j - 1] + (ca != cb ? 1 : 0))
                if let p2 = prec2, j > 1, ca == b[j - 2], a[i - 2] == cb {
                    cur[j] = Swift.min(cur[j], p2[j - 2] + 1)
                }
                minimo = Swift.min(minimo, cur[j])
            }
            if minimo > tetto { return tetto + 1 }
            prec2 = prec
            prec = cur
        }
        return prec[b.count]
    }


    static func uno(_ x: Double) -> Double {
        let y = x * 10

        let esatto = fmaErrore(x, 10, y)
        let giu = y.rounded(.down)
        var r = y.rounded(.toNearestOrEven)
        if y - giu == 0.5 {
            if esatto > 0 { r = giu + 1 } else if esatto < 0 { r = giu }
        }
        return r / 10
    }


    private static func fmaErrore(_ a: Double, _ b: Double, _ p: Double) -> Double {
        (-p).addingProduct(a, b)
    }




    static func mappaSinonimi(forti: [[String]] = [], vicini: [String: [String]] = [:]) -> [String: [String]] {
        var out: [String: Set<String>] = [:]
        for gruppo in sinonimiForti + forti {
            let pieghe = gruppo.map(piega).filter { !$0.isEmpty }
            for a in pieghe { out[a, default: []].formUnion(pieghe.filter { $0 != a }) }
        }
        for fonte in [sinonimiVicini, vicini] {
            for (da, verso) in fonte {
                let k = piega(da)
                guard !k.isEmpty else { continue }
                out[k, default: []].formUnion(verso.map(piega).filter { !$0.isEmpty && $0 != k })
            }
        }
        var fine: [String: [String]] = [:]
        for (k, v) in out where !v.isEmpty { fine[k] = v.sorted() }
        return fine
    }



    struct Voce {
        let campo: String
        let testo: String
        let etichetta: String?
    }

    struct Progetto {
        let id: String
        let nome: String
        var codice: String? = nil
        var padre: String? = nil
        var riservato = false
        var voci: [Voce] = []
    }

    struct Perche: Hashable {
        let campo: String
        let modo: String
        let forma: String
        let dove: String
        let campi: [String]
    }

    struct Risultato: Hashable {
        let id: String
        let nome: String
        let codice: String?
        let punti: Double
        let perche: Perche
    }

    private struct Posto {
        let p: Int
        let campo: String
        let etichetta: String
    }


    private struct Visto: Hashable {
        let quale: Character
        let chiave: String
        let campo: String
    }


    static func riservati(_ progetti: [Progetto]) -> Set<String> {
        var padre: [String: String] = [:]
        for p in progetti { if let x = p.padre { padre[p.id] = x } }
        let segnati = Set(progetti.filter(\.riservato).map(\.id))
        var out = Set<String>()
        for p in progetti {
            var x: String? = p.id
            var visti = Set<String>()
            while let y = x, !visti.contains(y) {
                if segnati.contains(y) {
                    out.insert(p.id)
                    break
                }
                visti.insert(y)
                x = padre[y]
            }
        }
        return out
    }



    final class Indice: @unchecked Sendable {
        let progetti: [Progetto]
        let sinonimi: [String: [String]]


        let nomiVoci: [String: [String: String]]
        private var inv: [String: [Posto]] = [:]
        private var pinv: [String: [Posto]] = [:]
        private var cinv: [String: [Posto]] = [:]
        private var chiavi: [String] = []

        private var pchiavi: [String] = []
        private var cchiavi: [String] = []
        private var secchi: [String: [String]] = [:]
        private var nomiPiegati: [String] = []


        private var uguali: [String: Set<String>] = [:]

        init(progetti tutti: [Progetto], sinonimiForti: [[String]] = [], sinonimiVicini: [String: [String]] = [:],
             nomiVoci: [String: [String: String]] = [:]) {
            self.nomiVoci = nomiVoci
            let via = RicercaNucleo.riservati(tutti)
            progetti = tutti.filter { !$0.id.isEmpty && !via.contains($0.id) }
            sinonimi = RicercaNucleo.mappaSinonimi(forti: sinonimiForti, vicini: sinonimiVicini)
            nomiPiegati = progetti.map { RicercaNucleo.piega($0.nome) }
            for (ri, p) in progetti.enumerated() {
                var voci = p.voci
                if !p.nome.isEmpty && !voci.contains(where: { $0.campo == "nome" }) {
                    voci.insert(Voce(campo: "nome", testo: p.nome, etichetta: nil), at: 0)
                }
                if let c = p.codice, !c.isEmpty, !voci.contains(where: { $0.campo == "codice" }) {
                    voci.insert(Voce(campo: "codice", testo: c, etichetta: nil), at: 0)
                }
                var visti = Set<Visto>()
                func metti(_ quale: Character, _ chiave: String, _ f: String, _ et: String) {
                    guard visti.insert(Visto(quale: quale, chiave: chiave, campo: f)).inserted else { return }
                    let posto = Posto(p: ri, campo: f, etichetta: et)
                    switch quale {
                    case "i": inv[chiave, default: []].append(posto)
                    case "c": cinv[chiave, default: []].append(posto)
                    default: pinv[chiave, default: []].append(posto)
                    }
                }
                for v in voci {
                    let f = v.campo
                    guard RicercaNucleo.pesiCampo[f] != nil else { continue }
                    let et = (v.etichetta?.isEmpty == false ? v.etichetta! : v.testo)
                    let toks = RicercaNucleo.parole(RicercaNucleo.piega(v.testo))
                    if toks.isEmpty { continue }
                    if RicercaNucleo.campiUguali.contains(f) { uguali[p.id, default: []].insert(toks.joined()) }
                    for t in Set(toks) {
                        metti("i", t, f, et)
                        for c in RicercaNucleo.variantiCifre(t) { metti("c", c, f, et) }
                    }
                    for n in 2...3 where toks.count >= n {
                        for i in 0...(toks.count - n) { metti("p", toks[i..<(i + n)].joined(), f, et) }
                    }
                    if RicercaNucleo.campiAttaccati.contains(f) && toks.count > 1 {
                        metti("i", toks.joined(), f, et)
                    }
                }
            }
            chiavi = inv.keys.sorted()
            pchiavi = pinv.keys.sorted()
            cchiavi = cinv.keys.sorted()
            for t in chiavi { secchi["\(t.prefix(1))|\(t.utf8.count)", default: []].append(t) }
        }

        var quanti: Int { progetti.count }
        var parole: Int { inv.count }

        private func conPrefisso(_ p: String) -> ArraySlice<String> { conPrefisso(p, in: chiavi) }

        private func conPrefisso(_ p: String, in chiavi: [String]) -> ArraySlice<String> {
            var lo = 0
            var hi = chiavi.count
            while lo < hi {
                let m = (lo + hi) / 2
                if chiavi[m] < p { lo = m + 1 } else { hi = m }
            }
            var fine = lo
            while fine < chiavi.count && chiavi[fine].hasPrefix(p) { fine += 1 }
            return chiavi[lo..<fine]
        }

        private func refusi(_ q: String) -> [String] {
            let qb = Array(q.utf8)
            let tetto = qb.count <= RicercaNucleo.refusoUno ? 1 : 2
            var out: [String] = []
            for n in (qb.count - tetto)...(qb.count + tetto) {
                for w in secchi["\(q.prefix(1))|\(n)"] ?? [] where w != q {
                    if RicercaNucleo.distanza(qb, Array(w.utf8), tetto: tetto) <= tetto { out.append(w) }
                }
            }
            return out
        }

        private struct Colpo {
            var punti: Double
            var campo: String
            var modo: String
            var forma: String
            var etichetta: String
            var campi: Set<String>
        }


        func una(_ pq: String, prefissoOk: Bool = true) -> [String: Risultato] {
            var colpi: [Int: Colpo] = [:]
            func segna(_ posti: [Posto]?, _ modo: String, _ molt: Double, _ forma: String, _ ammessi: Set<String>?) {
                guard let posti else { return }
                for x in posti {
                    if let ammessi, !ammessi.contains(x.campo) { continue }
                    let pt = (RicercaNucleo.pesiCampo[x.campo] ?? 0) * molt
                    if var c = colpi[x.p] {
                        c.campi.insert(x.campo)
                        if pt > c.punti {
                            c.punti = pt
                            c.campo = x.campo
                            c.modo = modo
                            c.forma = forma
                            c.etichetta = x.etichetta
                        }
                        colpi[x.p] = c
                    } else {
                        colpi[x.p] = Colpo(punti: pt, campo: x.campo, modo: modo, forma: forma, etichetta: x.etichetta,
                                           campi: [x.campo])
                    }
                }
            }
            let pm = RicercaNucleo.pesiModo
            var forme: [(String, String, Double, Set<String>?)] = [(pq, "parola", 1.0, nil)]
            for tok in RicercaNucleo.parole(pq) {
                for v in RicercaNucleo.variantiCifre(tok) { forme.append((v, "cifre", pm["cifre"]!, nil)) }
            }
            for s in sinonimi[pq] ?? [] { forme.append((s, "sinonimo", pm["sinonimo"]!, RicercaNucleo.campiCorti)) }
            for (forma, modo, molt, solo) in forme {
                let comp = forma.replacingOccurrences(of: " ", with: "")
                var ammessi = solo
                if comp.utf8.count <= RicercaNucleo.domandaBreve {
                    ammessi = solo.map { $0.intersection(RicercaNucleo.campiBrevi) } ?? RicercaNucleo.campiBrevi
                }
                if forma.contains(" ") {
                    segna(pinv[comp], modo, molt, forma, ammessi)
                    continue
                }
                segna(inv[forma], modo, molt, forma, ammessi)
                segna(pinv[forma], modo == "parola" ? "spazi" : modo, molt * 0.9, forma, ammessi)
                segna(cinv[forma], modo == "parola" ? "cifre" : modo, molt * 0.9, forma, ammessi)
                let n = forma.utf8.count


                if prefissoOk && modo != "sinonimo" {
                    let peso = molt * pm["inizio"]! * Swift.min(1.0, Double(n) / RicercaNucleo.inizioPieno)
                    for k in conPrefisso(forma) where k != forma {
                        segna(inv[k], modo == "parola" ? "inizio" : modo, peso, forma, ammessi)
                    }
                }



                if prefissoOk && modo == "parola" && Double(n) >= RicercaNucleo.inizioPieno {
                    let peso = molt * 0.9 * pm["inizio"]!
                    for k in conPrefisso(forma, in: pchiavi) where k != forma {
                        segna(pinv[k], "spazi", peso, k, RicercaNucleo.campiCorti)
                    }
                    for k in conPrefisso(forma, in: cchiavi) where k != forma { segna(cinv[k], "cifre", peso, k, nil) }
                }
                if modo == "parola" && n >= RicercaNucleo.radiceMin, let ultima = forma.last, "aeiou".contains(ultima) {
                    let rad = String(forma.dropLast())
                    for k in conPrefisso(rad) where k != forma && !k.hasPrefix(forma) {
                        segna(inv[k], "radice", molt * pm["radice"]!, rad, ammessi)
                    }
                }
            }
            if colpi.isEmpty && !pq.contains(" ") && pq.utf8.count >= RicercaNucleo.refusoMin {
                for w in refusi(pq) { segna(inv[w], "refuso", pm["refuso"]!, w, nil) }
            }
            var out: [String: Risultato] = [:]
            for (ri, c) in colpi {
                let pt = c.punti + RicercaNucleo.premioAltroCampo * Double(Swift.min(RicercaNucleo.altriCampiMax,
                                                                                   c.campi.count - 1))
                let p = progetti[ri]
                out[p.id] = Risultato(
                    id: p.id, nome: p.nome, codice: p.codice, punti: RicercaNucleo.uno(pt),
                    perche: Perche(campo: c.campo, modo: c.modo, forma: c.forma,
                                   dove: String(String.UnicodeScalarView(c.etichetta.unicodeScalars.prefix(90))),
                                   campi: c.campi.sorted()))
            }
            return out
        }


        func cerca(_ testo: String, limite: Int? = nil) -> [Risultato] {
            let pq = RicercaNucleo.piega(testo)
            guard !pq.isEmpty else { return [] }
            let toks = RicercaNucleo.parole(pq)
            var out: [String: Risultato]
            if toks.count == 1 {
                out = una(pq)
            } else {
                out = sinonimi[pq] != nil ? una(pq) : [:]
                let per = toks.enumerated().map { i, t in una(t, prefissoOk: i == toks.count - 1) }
                for trovato in una(toks.joined()).values {
                    let p = trovato.perche
                    let v = Risultato(id: trovato.id, nome: trovato.nome, codice: trovato.codice,
                                      punti: RicercaNucleo.uno(trovato.punti + RicercaNucleo.premioVicine),
                                      perche: Perche(campo: p.campo, modo: "parole vicine", forma: p.forma, dove: p.dove,
                                                     campi: p.campi))
                    if out[v.id] == nil || v.punti > out[v.id]!.punti { out[v.id] = v }
                }
                var comuni = Set(per[0].keys)
                for d in per.dropFirst() { comuni.formIntersection(d.keys) }
                for pid in comuni {
                    var somma = 0.0
                    for d in per { somma += d[pid]!.punti }
                    let media = somma / Double(per.count)
                    if out[pid] == nil || media > out[pid]!.punti {
                        let primo = per[0][pid]!
                        let p = primo.perche
                        out[pid] = Risultato(id: pid, nome: primo.nome, codice: primo.codice, punti: RicercaNucleo.uno(media),
                                             perche: Perche(campo: p.campo, modo: "tutte le parole", forma: p.forma,
                                                            dove: p.dove, campi: p.campi))
                    }
                }


                let vuote = per.filter(\.isEmpty).count
                if out.isEmpty && vuote == 1 {
                    let altre = per.filter { !$0.isEmpty }
                    var insieme = Set(altre[0].keys)
                    for d in altre.dropFirst() { insieme.formIntersection(d.keys) }
                    for pid in insieme {
                        var somma = 0.0
                        for d in altre { somma += d[pid]!.punti }
                        let primo = altre[0][pid]!
                        let p = primo.perche
                        out[pid] = Risultato(id: pid, nome: primo.nome, codice: primo.codice,
                                             punti: RicercaNucleo.uno(somma / Double(per.count)),
                                             perche: Perche(campo: p.campo, modo: "alcune parole", forma: p.forma,
                                                            dove: p.dove, campi: p.campi))
                    }
                }
            }
            let attaccata = toks.joined()
            for (pid, uguale) in out where uguali[pid]?.contains(attaccata) == true {
                out[pid] = Risultato(id: uguale.id, nome: uguale.nome, codice: uguale.codice,
                                     punti: RicercaNucleo.uno(uguale.punti + RicercaNucleo.premioUguale),
                                     perche: uguale.perche)
            }
            let piegati = Dictionary(uniqueKeysWithValues: progetti.indices.map { (progetti[$0].id, nomiPiegati[$0]) })
            let res = out.values.sorted { a, b in
                if a.punti != b.punti { return a.punti > b.punti }
                let na = piegati[a.id] ?? "", nb = piegati[b.id] ?? ""
                if na != nb { return na < nb }
                return a.id < b.id
            }
            if let limite, limite > 0 { return Array(res.prefix(limite)) }
            return res
        }
    }






    struct Letto {
        let firma: String?
        let progetti: [Progetto]
        let sinonimiForti: [[String]]
        let sinonimiVicini: [String: [String]]
        var nomiVoci: [String: [String: String]] = [:]

        func indice() -> Indice {
            Indice(progetti: progetti, sinonimiForti: sinonimiForti, sinonimiVicini: sinonimiVicini, nomiVoci: nomiVoci)
        }
    }

    static func leggi(_ dati: Data) -> Letto? {
        guard let radice = (try? JSONSerialization.jsonObject(with: dati)) as? [String: Any] else { return nil }
        return leggi(radice)
    }

    static func leggi(_ radice: [String: Any]) -> Letto? {
        let corpo = (radice["indice"] as? [String: Any]) ?? radice
        guard let lista = corpo["progetti"] as? [[String: Any]] else { return nil }
        func testo(_ x: Any?) -> String? {
            if let s = x as? String { return s }
            if let n = x as? NSNumber { return n.stringValue }
            return nil
        }
        func voce(_ d: [String: Any]) -> Voce? {
            guard let campo = testo(d["f"]) ?? testo(d["campo"]), let t = testo(d["t"]) ?? testo(d["testo"]) else {
                return nil
            }
            return Voce(campo: campo, testo: t, etichetta: testo(d["e"]) ?? testo(d["etichetta"]))
        }
        var progetti: [Progetto] = []
        var perId: [String: Int] = [:]
        for d in lista {
            guard let id = testo(d["id"]), !id.isEmpty else { continue }
            var p = Progetto(id: id, nome: testo(d["nome"]) ?? "")
            p.codice = testo(d["codice"])
            p.padre = testo(d["padre"])
            p.riservato = (d["riservato"] as? Bool) ?? false
            p.voci = ((d["voci"] as? [[String: Any]]) ?? []).compactMap(voce)
            perId[id] = progetti.count
            progetti.append(p)
        }

        var perPosizione: [Int: Int] = [:]
        for (k, d) in lista.enumerated() {
            guard let id = testo(d["id"]), let dove = perId[id] else { continue }
            perPosizione[(d["i"] as? Int) ?? k] = dove
        }
        for d in (corpo["fonti"] as? [[String: Any]]) ?? [] {
            let dove: Int?
            if let n = d["p"] as? Int { dove = perPosizione[n] } else if let s = testo(d["id"]) { dove = perId[s] } else {
                dove = nil
            }
            if let dove, let v = voce(d) { progetti[dove].voci.append(v) }
        }
        let forti = (corpo["sinonimi_forti"] as? [[String]]) ?? []
        let vicini = (corpo["sinonimi_vicini"] as? [String: [String]]) ?? [:]


        var nomi: [String: [String: String]] = [:]
        for (lingua, tab) in (corpo["nomi_voci"] as? [String: Any]) ?? [:] {
            if let t = tab as? [String: String] { nomi[lingua] = t }
        }
        return Letto(firma: testo(corpo["firma"]) ?? testo(radice["firma"]), progetti: progetti, sinonimiForti: forti,
                     sinonimiVicini: vicini, nomiVoci: nomi)
    }
}






enum ProvaRicercaCasi {
    static func esegui(percorso: String, stampa: (String) -> Void) -> Int32 {
        guard let dati = FileManager.default.contents(atPath: percorso),
              let radice = (try? JSONSerialization.jsonObject(with: dati)) as? [String: Any],
              let letto = RicercaNucleo.leggi(radice),
              let casi = radice["casi"] as? [[String: Any]]
        else {
            stampa("search: the cases file cannot be read (\(percorso))")
            return 2
        }
        var progetti = letto.progetti
        for d in (radice["fuori_indice"] as? [[String: Any]]) ?? [] {
            guard let id = d["id"] as? String else { continue }
            var p = RicercaNucleo.Progetto(id: id, nome: d["nome"] as? String ?? "")
            p.padre = d["padre"] as? String
            p.riservato = (d["riservato"] as? Bool) ?? false
            p.voci = ((d["fonti"] as? [[String: Any]]) ?? []).compactMap { f in
                guard let c = f["campo"] as? String, let t = f["testo"] as? String else { return nil }
                return RicercaNucleo.Voce(campo: c, testo: t, etichetta: f["etichetta"] as? String)
            }
            progetti.append(p)
        }
        let inizio = Date()
        let indice = RicercaNucleo.Indice(progetti: progetti, sinonimiForti: letto.sinonimiForti,
                                          sinonimiVicini: letto.sinonimiVicini)
        let msIndice = Date().timeIntervalSince(inizio) * 1000
        var falliti = 0
        for (n, caso) in casi.enumerated() {
            guard let q = caso["q"] as? String else { continue }
            let res = indice.cerca(q)
            var problemi: [String] = []
            if let atteso = caso["atteso"] as? String {
                let entro = (caso["entro"] as? Int) ?? 3
                if let pos = res.firstIndex(where: { $0.id == atteso }) {
                    if pos + 1 > entro { problemi.append("expected at position \(pos + 1), within \(entro)") }
                    if let campo = caso["campo"] as? String, res[pos].perche.campo != campo {
                        problemi.append("reason \(res[pos].perche.campo), expected \(campo)")
                    }
                } else {
                    problemi.append("expected result missing")
                }
            }
            for id in (caso["mai"] as? [String]) ?? [] where res.contains(where: { $0.id == id }) {
                problemi.append("came out \(id), which must not come out")
            }
            if (caso["vuoto"] as? Bool) == true && !res.isEmpty { problemi.append("expected empty, came out \(res.count)") }
            let primi = res.prefix(3).map { "\($0.id) \($0.punti) \($0.perche.campo) \($0.perche.modo)" }
                .joined(separator: " ; ")
            if problemi.isEmpty {
                stampa("ok   \(n + 1) «\(q)» \(primi)")
            } else {
                falliti += 1
                stampa("NO   \(n + 1) «\(q)» \(problemi.joined(separator: ", ")) | \(primi)")
            }
        }
        stampa("search: \(casi.count - falliti) of \(casi.count) cases passed, index in \(String(format: "%.1f", msIndice)) ms")
        return falliti == 0 ? 0 : 1
    }
}
