import Foundation
import os
import Observation









@MainActor
@Observable
final class AudioStore {
    static let condiviso = AudioStore()

    var dati: AudioRisposta?

    var testiSenzaDati: [String: String] = [:]
    var errore: String?
    var inLettura = false


    static let sa = "tutte,voci,strumenti"



    static let chiaveVista = "registrazioniVista"

    var vista: String = UserDefaults.standard.string(forKey: AudioStore.chiaveVista) ?? "tutte" {
        didSet { if !inIstantanea { UserDefaults.standard.set(vista, forKey: AudioStore.chiaveVista) } }
    }



    var vistaAVista: String {
        let ids = moduli.map(\.id)
        if ids.isEmpty || ids.contains(vista) { return vista }
        return ids.contains("tutte") ? "tutte" : ids[0]
    }


    var moduli: [AudioModulo] { dati?.moduli ?? testaSenzaDati?.moduli ?? [] }

    private var testaSenzaDati: AudioTestaRisposta?
    @ObservationIgnored private var lettoAlle: Date?
    @ObservationIgnored private var inLetturaDal: Date?
    @ObservationIgnored private var daRileggere = false
    @ObservationIgnored private var istantaneaFatta = false
    @ObservationIgnored private var inIstantanea = false

    @ObservationIgnored var aVista = false
    @ObservationIgnored private var seguoGiro = false

    static let registro = Logger(subsystem: "local.sbk.secondbrain", category: "registrazioni")






    func t(_ chiave: String) -> String { parola(chiave) ?? TestiMancanti.manca(chiave) }



    private func parola(_ chiave: String) -> String? {
        dati?.testi[chiave] ?? aperta?.testi[chiave] ?? regole?.testi[chiave] ?? testiSenzaDati[chiave]
    }




    var regole: AudioRegoleRisposta?
    var regoleInLettura = false



    func caricaRegole(_ store: Store) async {
        guard !regoleInLettura else { return }
        regoleInLettura = true
        defer { regoleInLettura = false }
        let r = await chiedi(["audio", "regole"], store)
        if let x = try? JSONDecoder().decode(AudioRegoleRisposta.self, from: r.dati), x.ok, x.audio != nil {
            regole = x
            return
        }
        if !r.errori.isEmpty { AudioStore.registro.error("audio regole: \(String(r.errori.suffix(400)), privacy: .public)") }

        let g = await chiedi(["regole"], store)
        if let x = try? JSONDecoder().decode(AudioRegoleRisposta.self, from: g.dati), x.audio != nil { regole = x }
    }


    func t(_ chiave: String, _ valori: [String: String]) -> String {
        var s = t(chiave)
        for (k, v) in valori { s = s.replacingOccurrences(of: "{\(k)}", with: v) }
        return s
    }


    func tSeC_e(_ chiave: String) -> String {
        let s = parola(chiave) ?? chiave
        return s == chiave ? "" : s
    }





    func carica(_ store: Store, forza: Bool = false) async {
        inIstantanea = store.modoIstantanea
        if dati == nil { caricaCache() }

        if inLettura, let dal = inLetturaDal, Date().timeIntervalSince(dal) > 120 { inLettura = false }
        guard !inLettura else {
            if forza { daRileggere = true }
            return
        }
        if !forza, dati != nil, let l = lettoAlle, Date().timeIntervalSince(l) < 60 { return }
        inLettura = true
        inLetturaDal = Date()
        defer { inLettura = false }
        repeat {
            daRileggere = false
            await leggi(store)
        } while daRileggere
        if store.modoIstantanea, !istantaneaFatta {
            istantaneaFatta = true
            await preparaIstantanea(store)
        }
        seguiGiro(store)
    }

    private func leggi(_ store: Store) async {
        let r = await chiedi(["audio", "--sa", AudioStore.sa], store)
        if let testa = try? JSONDecoder().decode(AudioTestaRisposta.self, from: r.dati) {
            testiSenzaDati = testa.testi ?? testiSenzaDati
            if testa.ok, let nuovo = try? JSONDecoder().decode(AudioRisposta.self, from: r.dati) {
                dati = nuovo
                errore = nil
                lettoAlle = Date()
                if !store.modoIstantanea && !Store.senzaCache { salvaCache(r.dati, lingua: r.lingua) }
                return
            }

            testaSenzaDati = testa
            dati = nil
            errore = testa.frase ?? testa.errore.map { t($0) }
            if !r.errori.isEmpty { AudioStore.registro.error("audio: \(String(r.errori.suffix(400)), privacy: .public)") }
            return
        }
        AudioStore.registro.error("audio: \(String(r.errori.suffix(400)), privacy: .public)")
        if dati == nil {


            errore = testiSenzaDati["errore_lettura"]
                ?? L.l("Non riesco a leggere le registrazioni adesso. Riprova con Rileggi.",
                       "I can't read the recordings right now. Try again with Re-read.")
        } else {
            errore = t("errore_lettura")
        }
    }



    private func seguiGiro(_ store: Store) {
        guard !seguoGiro, !store.modoIstantanea, dati?.indice?.in_aggiornamento == true else { return }
        seguoGiro = true
        Task { @MainActor in
            defer { seguoGiro = false }
            for _ in 0..<60 {
                try? await Task.sleep(nanoseconds: 10_000_000_000)
                guard aVista else { return }
                await leggi(store)
                if dati?.indice?.in_aggiornamento != true { return }
            }
        }
    }




    var filtro = FiltroTutte()

    var elenco: AudioElenco?
    var elencoInLettura = false
    @ObservationIgnored private var cercaTask: Task<Void, Never>?



    var righeTutte: [AudioRiga] {
        guard filtro.vuoto else { return elenco?.registrazioni ?? [] }
        let prime = dati?.tutte?.registrazioni ?? []
        let dopo = elenco?.registrazioni ?? []
        return prime + dopo.filter { r in !prime.contains { $0.id == r.id } }
    }


    var altreTutte: Bool {
        guard filtro.vuoto else { return elenco?.altre ?? false }
        return elenco?.altre ?? dati?.tutte?.altre ?? false
    }


    var totaleTutte: Int { filtro.vuoto ? (dati?.tutte?.totale ?? 0) : (elenco?.totale ?? 0) }


    func applicaFiltro(_ store: Store, subito: Bool = false) {
        cercaTask?.cancel()
        guard !filtro.vuoto else {
            elenco = nil
            return
        }
        cercaTask = Task { @MainActor in
            if !subito { try? await Task.sleep(nanoseconds: 300_000_000) }
            guard !Task.isCancelled else { return }
            await leggiElenco(store, dopo: nil)
        }
    }


    func altre(_ store: Store) async {
        if filtro.vuoto {

            guard let t = dati?.tutte, t.altre else { return }
            let cursore = elenco?.cursore ?? t.cursore
            await leggiElenco(store, dopo: cursore, attacca: true)
        } else {
            guard let e = elenco, e.altre else { return }
            await leggiElenco(store, dopo: e.cursore, attacca: true)
        }
    }

    private func leggiElenco(_ store: Store, dopo cursore: String?, attacca: Bool = false) async {
        elencoInLettura = true
        defer { elencoInLettura = false }
        var argomenti = ["audio", "elenco"] + filtro.argomenti
        if let cursore, !cursore.isEmpty { argomenti += ["--prima-di", cursore] }
        let r = await chiedi(argomenti, store)
        guard let nuovo = try? JSONDecoder().decode(AudioElenco.self, from: r.dati), nuovo.ok else {
            if !r.errori.isEmpty { AudioStore.registro.error("audio elenco: \(String(r.errori.suffix(400)), privacy: .public)") }
            errore = t("errore_lettura")
            return
        }
        if attacca, let vecchio = elenco {
            elenco = vecchio.conAltre(nuovo)
        } else {
            elenco = nuovo
        }
    }



    var aperta: AudioApri?
    var apertaId: String?


    var personaAperta: String?
    var inApertura = false
    var erroreApertura: String?

    var trascritti: [String: AudioTesto] = [:]
    var trascrittoInLettura: String?

    var trascrittoScelto: [String: String] = [:]



    func apri(_ id: String, _ store: Store) async {
        apertaId = id
        inApertura = true
        erroreApertura = nil
        defer { inApertura = false }
        let r = await chiedi(["audio", "apri", id], store)
        guard let a = try? JSONDecoder().decode(AudioApri.self, from: r.dati), a.ok, a.registrazione != nil else {
            if !r.errori.isEmpty { AudioStore.registro.error("audio apri: \(String(r.errori.suffix(400)), privacy: .public)") }
            let fuori = try? JSONDecoder().decode(AudioApri.self, from: r.dati)
            erroreApertura = fuori?.messaggio ?? fuori?.frase ?? t("errore_lettura")
            return
        }

        aperta = a
        apertaId = a.registrazione?.id ?? id
        if let c = trascrizioneDa(a.registrazione), trascritti[c] == nil { await leggiTrascritto(c, store) }


        if let reg = a.registrazione, let v = vociDa(reg), v != trascrizioneDa(reg), trascritti[v] == nil {
            await leggiTrascritto(v, store)
        }


        if let reg = a.registrazione {
            let doveVoci = Set([vociDa(reg) ?? "", reg.principale, reg.perche?.voci_da ?? ""].filter { !$0.isEmpty })
            var lette: Set<String> = []
            for v in reg.chi_parla where doveVoci.contains(v.cattura) && trascritti[v.cattura] == nil && lette.insert(v.cattura).inserted {
                await leggiTrascritto(v.cattura, store)
            }
        }


        for k in a.registrazione?.catture ?? [] where k.trascrizione?.inCorso == true { seguiTrascrizione(k.id, store) }
    }

    func chiudi() {
        aperta = nil
        apertaId = nil
        erroreApertura = nil
    }


    func trascrizioneDa(_ r: AudioRegistrazione?) -> String? {
        guard let r else { return nil }

        if let s = trascrittoScelto[r.id] { return s }
        if let s = r.trascrizione.scelto, !s.isEmpty { return s }
        if let t = r.trascrizione.testo_da, !t.isEmpty { return t }
        return r.trascrizione.da.isEmpty ? r.trascrizione.scelte.first : r.trascrizione.da
    }


    static func eComeScelto(_ id: String, _ r: AudioRegistrazione) -> Bool {
        id == r.id || (!(r.trascrizione.scelto ?? "").isEmpty && id == r.trascrizione.scelto)
    }




    func vociDa(_ r: AudioRegistrazione?) -> String? {
        guard let r else { return nil }
        if let t = trascrizioneDa(r), !AudioStore.eComeScelto(t, r) { return t }
        if let v = r.perche?.voci_da, !v.isEmpty { return v }
        return r.principale.isEmpty ? nil : r.principale
    }


    func scegliTrascritto(_ cattura: String, per r: AudioRegistrazione, _ store: Store) async {
        trascrittoScelto[r.id] = cattura
        if trascritti[cattura] == nil { await leggiTrascritto(cattura, store) }
    }

    func leggiTrascritto(_ cattura: String, _ store: Store) async {
        trascrittoInLettura = cattura
        defer { trascrittoInLettura = nil }
        let r = await chiedi(["audio", "testo", cattura], store)
        if let tx = try? JSONDecoder().decode(AudioTesto.self, from: r.dati) {
            trascritti[cattura] = tx
        } else if !r.errori.isEmpty {
            AudioStore.registro.error("audio testo: \(String(r.errori.suffix(400)), privacy: .public)")
        }
    }





    private(set) var gesti: [String: EsitoDomanda] = [:]

    func esito(_ chiave: String) -> EsitoDomanda? { gesti[chiave] }

    func stacca(_ cattura: String, _ store: Store) async {
        await gesto("stacca:\(cattura)", ["audio", "stacca", cattura], store)
    }


    func unisci(_ a: String, _ b: String, _ store: Store) async {
        await gesto("unisci:\(a)|\(b)", ["audio", "unisci", a, b], store)
    }


    func diverse(_ a: String, _ b: String, _ store: Store) async {
        await gesto("diverse:\(a)|\(b)", ["audio", "diverse", a, b], store)
    }


    func principale(_ registrazione: String, _ cattura: String, _ store: Store) async {
        await gesto("principale:\(registrazione)|\(cattura)", ["audio", "principale", registrazione, cattura], store)
    }


    func usaTesto(_ registrazione: String, _ cattura: String, _ store: Store) async {
        await gesto("usa_testo:\(registrazione)|\(cattura)", ["audio", "usa_testo", registrazione, cattura], store)
    }


    func usaAudio(_ registrazione: String, _ cattura: String, _ store: Store) async {
        await gesto("usa_audio:\(registrazione)|\(cattura)", ["audio", "usa_audio", registrazione, cattura], store)
    }


    func automatica(_ registrazione: String, _ store: Store) async {
        await gesto("automatica:\(registrazione)", ["audio", "automatica", registrazione], store)
    }


    func annulla(_ chiaveGesto: String, _ store: Store) async {
        guard case .scritta(let riga, _)? = gesti[chiaveGesto], !riga.isEmpty else { return }
        await gesto(chiaveGesto, ["audio", "annulla", riga], store, annulla: true)
    }


    func faiTask(_ registrazione: String, titolo: String, _ store: Store) async {
        let t = titolo.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !t.isEmpty else { return }
        await gesto("task:\(registrazione)", ["audio", "task", registrazione, t], store)
    }



    func faiTaskImpegno(_ registrazione: String, _ impegno: String, _ store: Store) async {
        await gesto("impegno:\(registrazione)|\(impegno)", ["audio", "impegno", registrazione, impegno], store)
    }



    func trascrivi(_ cattura: String, _ store: Store) async {
        await gesto("trascrivi:\(cattura)", ["audio", "trascrivi", cattura], store)
        if case .scritta? = gesti["trascrivi:\(cattura)"] { seguiTrascrizione(cattura, store) }
    }


    func completaData(_ file: String, inizio: Date, _ store: Store) async {
        let iso = ISO8601DateFormatter.string(from: inizio, timeZone: .current, formatOptions: [.withInternetDateTime])
        await gesto("completa:\(file)", ["audio", "completa", file, "--inizio", iso], store)
    }



    func rileggi(_ store: Store) async {
        let prima = statoIndice?.aggiornato
        let dal = Date()
        let r = await chiedi(["audio", "rileggi"], store)
        let g = try? JSONDecoder().decode(AudioGesto.self, from: r.dati)
        await carica(store, forza: true)
        dopoIlGiro(g, store, dal: dal, aggiornatoPrima: prima, ancheSenzaBlocco: true)
    }

    private func gesto(_ chiave: String, _ argomenti: [String], _ store: Store, annulla: Bool = false) async {
        if case .inCorso? = gesti[chiave] { return }
        gesti[chiave] = .inCorso
        let prima = statoIndice?.aggiornato
        let dal = Date()
        let r = await chiedi(argomenti, store)
        let esito = esitoGesto(r, annulla: annulla)
        gesti[chiave] = esito
        await dopoIlGesto(store)



        switch esito {
        case .scritta, .tolta:
            guard !chiave.hasPrefix("task:"), !chiave.hasPrefix("impegno:"), !chiave.hasPrefix("trascrivi:") else { break }
            let g = try? JSONDecoder().decode(AudioGesto.self, from: r.dati)
            dopoIlGiro(g, store, dal: dal, aggiornatoPrima: prima, ancheSenzaBlocco: true)
        case .errore:

            if let rf = (try? JSONDecoder().decode(AudioGesto.self, from: r.dati))?.indice?.rifiutato { rifiutoGesto = rf }
        default: break
        }
    }




    private func dopoIlGiro(_ g: AudioGesto?, _ store: Store, dal: Date, aggiornatoPrima prima: String?, ancheSenzaBlocco: Bool) {
        if let ix = g?.indice {
            rifiutoGesto = ix.rifiutato
            fraseGiro = ix.frase ?? ""
            let parte = ix.in_aggiornamento == true || ix.partito == true || ix.dopo_il_giro == true
            if parte { seguiAggiornamento(store, dal: dal, aggiornatoPrima: prima, giri: ix.dopo_il_giro == true ? 2 : 1) }
        } else if ancheSenzaBlocco, g?.ok == true || g?.avviato == true {
            seguiAggiornamento(store, dal: dal, aggiornatoPrima: prima)
        }
    }


    private func dopoIlGesto(_ store: Store) async {
        await carica(store, forza: true)
        await rileggiIntorno(store)
    }


    private func rileggiIntorno(_ store: Store) async {
        if filtro.vuoto { elenco = nil } else { await leggiElenco(store, dopo: nil) }
        if let id = apertaId { await apri(id, store) }
    }






    private(set) var aggiornando = false

    private(set) var fraseGiro = ""

    private(set) var rifiutoGesto: AudioRifiuto?
    @ObservationIgnored private var seguoAggiornamento = false

    @ObservationIgnored private var seguito = AudioSeguitoGiro(ultimo: nil, giri: 1, dal: Date())

    @ObservationIgnored private var trascrittiDopoIlGiro: Set<String> = []


    var statoIndice: AudioIndice? { aperta?.registrazione?.indice ?? aperta?.indice ?? dati?.indice }




    var fraseAggiornamento: String {
        guard aggiornando || statoIndice?.in_aggiornamento == true else { return "" }
        if aggiornando, !fraseGiro.isEmpty { return fraseGiro }
        return t("indice_aggiorno")
    }




    var rifiuto: AudioRifiuto? {
        guard !aggiornando, statoIndice?.in_aggiornamento != true else { return nil }
        let candidati = [rifiutoGesto, statoIndice?.rifiutato].compactMap { $0 }
            .filter { !($0.frase ?? "").isEmpty || !($0.quando ?? "").isEmpty }
        return candidati.max { (AudioData.istante($0.quando) ?? .distantPast) < (AudioData.istante($1.quando) ?? .distantPast) }
    }








    func seguiAggiornamento(_ store: Store, dal: Date = Date(), aggiornatoPrima prima: String?, giri: Int = 1) {
        seguito = AudioSeguitoGiro(ultimo: prima, giri: giri, dal: dal)
        aggiornando = true
        guard !store.modoIstantanea, !seguoAggiornamento else { return }
        seguoAggiornamento = true
        Task { @MainActor in
            defer {
                seguoAggiornamento = false
                aggiornando = false
                fraseGiro = ""
            }
            for _ in 0..<200 {
                try? await Task.sleep(nanoseconds: 3_000_000_000)
                await leggi(store)
                guard let ix = dati?.indice else { continue }
                switch seguito.passo(aggiornato: ix.aggiornato, inCorso: ix.in_aggiornamento,
                                     rifiutatoAlle: AudioData.istante(ix.rifiutato?.quando), adesso: Date()) {
                case .aspetta:
                    continue
                case .rifiutato:
                    rifiutoGesto = ix.rifiutato
                    return
                case .finito, .nonPartito, .fermo:
                    for c in trascrittiDopoIlGiro { trascritti[c] = nil }
                    trascrittiDopoIlGiro = []
                    await rileggiIntorno(store)
                    return
                }
            }
        }
    }





    private(set) var trascrizioniSeguite: Set<String> = []

    private(set) var statiTrascrizione: [String: AudioStatoTrascrizione] = [:]
    @ObservationIgnored private var seguoTrascrizioni = false


    func trascrizioneDi(_ cattura: String) -> AudioStatoTrascrizione? {
        aperta?.registrazione?.cattura(cattura)?.trascrizione ?? statiTrascrizione[cattura]
    }





    func seguiTrascrizione(_ cattura: String, _ store: Store) {
        guard !cattura.isEmpty else { return }
        trascrizioniSeguite.insert(cattura)
        guard !store.modoIstantanea, !seguoTrascrizioni else { return }
        seguoTrascrizioni = true
        Task { @MainActor in
            defer { seguoTrascrizioni = false }
            for _ in 0..<360 where !trascrizioniSeguite.isEmpty {
                try? await Task.sleep(nanoseconds: 5_000_000_000)
                for c in trascrizioniSeguite {
                    let r = await chiedi(["audio", "apri", c], store)
                    guard let a = try? JSONDecoder().decode(AudioApri.self, from: r.dati), a.ok,
                          let k = a.registrazione?.cattura(c) else { continue }
                    if let st = k.trascrizione { statiTrascrizione[c] = st }
                    guard AudioStatoTrascrizione.finita(k.trascrizione, statoFonte: k.stato_fonte) else { continue }
                    trascrizioniSeguite.remove(c)
                    trascritti[c] = nil
                    trascrittiDopoIlGiro.insert(c)
                    let prima = statoIndice?.aggiornato
                    if let id = apertaId { await apri(id, store) }
                    seguiAggiornamento(store, aggiornatoPrima: prima)
                }
            }
        }
    }

    private func esitoGesto(_ r: Motore.Risposta, annulla: Bool) -> EsitoDomanda {
        let nonSo = tSeC_e("gesto_non_so").isEmpty ? t("errore_lettura") : t("gesto_non_so")
        guard let e = try? JSONDecoder().decode(AudioGesto.self, from: r.dati) else {
            if !r.errori.isEmpty { AudioStore.registro.error("audio gesto: \(String(r.errori.suffix(400)), privacy: .public)") }
            return .nonSo(nonSo)
        }
        let frase = e.messaggio?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        if e.ok, e.registrata == true {
            return annulla ? .tolta(frase) : .scritta(id: e.annulla ?? "", frase: frase)
        }

        if !e.ok, e.errore != nil || e.registrata == false {
            return .errore(frase.isEmpty ? t(e.errore ?? "errore_lettura") : frase)
        }

        return .nonSo(nonSo)
    }





    var inArrivo: [URL] = []

    var esitiPorta: [AudioEsitoFile] = []
    var fraseEsitoPorta = ""
    var portoDentro = false

    var fileSopra = false



    func accetta(_ urls: [URL]) {
        for u in urls where u.isFileURL {
            var cartella: ObjCBool = false
            guard FileManager.default.fileExists(atPath: u.path, isDirectory: &cartella), !cartella.boolValue else { continue }
            if !inArrivo.contains(u) { inArrivo.append(u) }
        }
    }

    func lascia(_ url: URL? = nil) {
        if let url { inArrivo.removeAll { $0 == url } } else { inArrivo = [] }
    }


    var cartellaDaPortare: URL {
        if let c = dati?.strumenti?.cartella_da_portare, !c.isEmpty { return URL(fileURLWithPath: c, isDirectory: true) }
        let dato = ProcessInfo.processInfo.environment["SBK_DATA"].flatMap { $0.isEmpty ? nil : $0 }
            ?? (NSHomeDirectory() + "/.sbk-data")
        return URL(fileURLWithPath: dato, isDirectory: true).appendingPathComponent("audio/porta/da-portare", isDirectory: true)
    }




    func portaDentro(trascrivi: Bool, _ store: Store) async {
        guard !inArrivo.isEmpty, !portoDentro else { return }
        portoDentro = true
        defer { portoDentro = false }
        let file = inArrivo
        var copie: [String] = []
        var nonCopiati: [AudioEsitoFile] = []
        if store.modoIstantanea {

            copie = file.map { cartellaDaPortare.appendingPathComponent($0.lastPathComponent).path }
        } else {
            let cartella = cartellaDaPortare
            let esito = await Task.detached(priority: .userInitiated) { AudioStore.copia(file, in: cartella) }.value
            copie = esito.copie
            nonCopiati = esito.nonCopiati.map { AudioEsitoFile(nome: $0, esito: "non_trovato") }
        }
        guard !copie.isEmpty else {
            esitiPorta = nonCopiati
            fraseEsitoPorta = t("errore_lettura")
            return
        }
        let prima = statoIndice?.aggiornato
        let dal = Date()
        let r = await chiedi(["audio", "aggiungi"] + copie + (trascrivi ? ["--trascrivi"] : []), store)
        let e = try? JSONDecoder().decode(AudioGesto.self, from: r.dati)
        if e == nil, !r.errori.isEmpty { AudioStore.registro.error("audio aggiungi: \(String(r.errori.suffix(400)), privacy: .public)") }
        esitiPorta = (e?.esiti ?? []) + nonCopiati
        fraseEsitoPorta = e?.messaggio ?? (e == nil ? t("errore_lettura") : "")
        if e?.registrata == true || e?.ok == true { inArrivo = [] }
        await dopoIlGesto(store)
        dopoLaPorta(e, trascrivi: trascrivi, store, dal: dal, aggiornatoPrima: prima)
    }


    func portaDentroCartella(trascrivi: Bool, _ store: Store) async {
        guard !portoDentro else { return }
        portoDentro = true
        defer { portoDentro = false }
        let prima = statoIndice?.aggiornato
        let dal = Date()
        let r = await chiedi(["audio", "porta_dentro"] + (trascrivi ? ["--trascrivi"] : []), store)
        let e = try? JSONDecoder().decode(AudioGesto.self, from: r.dati)
        esitiPorta = e?.esiti ?? []
        fraseEsitoPorta = e?.messaggio ?? (e == nil ? t("errore_lettura") : "")
        await dopoIlGesto(store)
        dopoLaPorta(e, trascrivi: trascrivi, store, dal: dal, aggiornatoPrima: prima)
    }



    private func dopoLaPorta(_ e: AudioGesto?, trascrivi: Bool, _ store: Store, dal: Date, aggiornatoPrima prima: String?) {
        let entrati = (e?.esiti ?? []).filter { $0.esito == "entrato" }
        guard !entrati.isEmpty else { return }
        dopoIlGiro(e, store, dal: dal, aggiornatoPrima: prima, ancheSenzaBlocco: true)
        guard trascrivi else { return }
        for x in entrati where x.trascrizione != "non_serve" { if let id = x.id, !id.isEmpty { seguiTrascrizione(id, store) } }
    }






    nonisolated static func copia(_ file: [URL], in cartella: URL) -> (copie: [String], nonCopiati: [String]) {
        let fm = FileManager.default
        try? fm.createDirectory(at: cartella, withIntermediateDirectories: true)
        var copie: [String] = []
        var no: [String] = []
        for u in file {
            let base = u.deletingPathExtension().lastPathComponent
            let est = u.pathExtension
            var dest = cartella.appendingPathComponent(u.lastPathComponent)
            var n = 2
            while fm.fileExists(atPath: dest.path) {
                dest = cartella.appendingPathComponent(est.isEmpty ? "\(base) (\(n))" : "\(base) (\(n)).\(est)")
                n += 1
            }
            do {
                try fm.copyItem(at: u, to: dest)
                tieniLeDate(da: u, a: dest)
                copie.append(dest.path)
            } catch {
                no.append(u.lastPathComponent)
            }
        }
        return (copie, no)
    }


    nonisolated static func tieniLeDate(da originale: URL, a copia: URL) {
        let fm = FileManager.default
        guard let a = try? fm.attributesOfItem(atPath: originale.path) else { return }
        var date: [FileAttributeKey: Any] = [:]
        if let m = a[.modificationDate] { date[.modificationDate] = m }
        if let c = a[.creationDate] { date[.creationDate] = c }
        guard !date.isEmpty else { return }
        try? fm.setAttributes(date, ofItemAtPath: copia.path)
    }





    static func domandeDallaCache() -> Int? {
        let f = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("local.sbk.secondbrain/ultimo-plaud.json")
        struct Solo: Decodable {
            struct Testa: Decodable { let domande: Int? }
            let testa: Testa?
        }
        guard let d = try? Data(contentsOf: f), let s = try? JSONDecoder().decode(Solo.self, from: d) else { return nil }
        return s.testa?.domande
    }



    private var fileCache: URL {
        let base = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("local.sbk.secondbrain", isDirectory: true)
        try? FileManager.default.createDirectory(at: base, withIntermediateDirectories: true)
        return base.appendingPathComponent("ultimo-audio.json")
    }

    private func caricaCache() {


        guard !Store.senzaCache, !inIstantanea, Store.copiaInLingua(fileCache, L.corrente), let d = try? Data(contentsOf: fileCache),
              let vecchio = try? JSONDecoder().decode(AudioRisposta.self, from: d), vecchio.ok else { return }
        dati = vecchio
    }


    private func salvaCache(_ d: Data, lingua: String? = nil) {
        guard (try? d.write(to: fileCache, options: .atomic)) != nil else { return }
        Store.scriviLingua(accantoA: fileCache, lingua ?? L.corrente)
    }





    private func chiedi(_ argomenti: [String], _ store: Store) async -> Motore.Risposta {
        if store.modoIstantanea, let cartella = ProcessInfo.processInfo.environment["SB_AUDIO_FINTO"], !cartella.isEmpty {
            return AudioFinto.risposta(argomenti, cartella: cartella)
        }
        if store.modoIstantanea, AudioStore.gestoVietatoInIstantanea(argomenti) {


            let frase = L.l("istantanea: gesto \(argomenti.prefix(2).joined(separator: " ")) non mandato al motore vero",
                            "snapshot: gesture \(argomenti.prefix(2).joined(separator: " ")) not sent to the real engine")
            AudioStore.registro.error("\(frase, privacy: .public)")
            return Motore.Risposta(dati: Data(#"{"ok": false, "registrata": false, "errore": "istantanea"}"#.utf8),
                                   errori: "", codice: 0, scaduto: false)
        }
        return await store.motore.chiedi(argomenti, scadenza: 60)
    }


    static let verbiCheScrivono: Set<String> = ["stacca", "unisci", "diverse", "principale", "annulla", "task", "aggiungi",
                                                 "porta_dentro", "trascrivi", "completa", "rileggi",

                                                 "usa_testo", "usa_audio", "automatica"]




    static func gestoVietatoInIstantanea(_ argomenti: [String]) -> Bool {
        guard argomenti.first == "audio", let verbo = argomenti.dropFirst().first, verbiCheScrivono.contains(verbo) else {
            return false
        }
        let env = ProcessInfo.processInfo.environment
        let dato = env["SBK_DATA"] ?? ""
        let vero = NSHomeDirectory() + "/.sbk-data"
        let finta = env["SB_AUDIO_RADICE_FINTA"] == "1" && !dato.isEmpty && !(env["SB_ATTIVITA_DIR"] ?? "").isEmpty
            && URL(fileURLWithPath: dato).standardizedFileURL.path != URL(fileURLWithPath: vero).standardizedFileURL.path
        return !finta
    }



    private func preparaIstantanea(_ store: Store) async {
        let env = ProcessInfo.processInfo.environment
        if let v = env["SB_AUDIO_VISTA"], !v.isEmpty { vista = v }
        if let q = env["SB_AUDIO_CERCA"], !q.isEmpty {
            filtro.q = q
            await leggiElenco(store, dopo: nil)
        }
        if let f = env["SB_AUDIO_FONTE"], !f.isEmpty {
            filtro.fonte = f
            await leggiElenco(store, dopo: nil)
        }
        if let id = env["SB_AUDIO_APRI"], !id.isEmpty { await apri(id, store) }

        if let p = env["SB_AUDIO_PERSONA"], !p.isEmpty {
            personaAperta = p == "prima" ? dati?.voci?.persone.first?.id : p
        }
        if let g = env["SB_AUDIO_GESTO"], !g.isEmpty {
            let p = g.split(separator: "|").map(String.init)
            switch p.first ?? "" {
            case "stacca" where p.count > 1: await stacca(p[1], store)
            case "unisci" where p.count > 2: await unisci(p[1], p[2], store)
            case "diverse" where p.count > 2: await diverse(p[1], p[2], store)
            case "principale" where p.count > 2: await principale(p[1], p[2], store)
            case "usa_testo" where p.count > 2: await usaTesto(p[1], p[2], store)
            case "usa_audio" where p.count > 2: await usaAudio(p[1], p[2], store)
            case "automatica" where p.count > 1: await automatica(p[1], store)
            case "task" where p.count > 2: await faiTask(p[1], titolo: p[2], store)
            case "trascrivi" where p.count > 1: await trascrivi(p[1], store)
            case "rileggi": await rileggi(store)
            default: break
            }
        }

        if env["SB_AUDIO_AGGIORNANDO"] == "1" { aggiornando = true }
        if let a = env["SB_AUDIO_ARRIVO"], !a.isEmpty {

            inArrivo = a.split(separator: ",").map { URL(fileURLWithPath: "/nessun-file/" + String($0)) }
        }
        if env["SB_AUDIO_FILE_SOPRA"] == "1" { fileSopra = true }

        if env["SB_AUDIO_PORTA"] == "1" { await portaDentro(trascrivi: false, store) }
    }
}





struct AudioSeguitoGiro {
    enum Esito: Equatable {

        case aspetta

        case finito

        case rifiutato

        case nonPartito

        case fermo
    }



    var ultimo: String?

    let giri: Int

    let dal: Date
    var cambi = 0
    var vistoInCorso = false
    var fermoDal: Date?

    init(ultimo: String?, giri: Int, dal: Date) {
        self.ultimo = ultimo
        self.giri = max(1, giri)
        self.dal = dal
    }

    mutating func passo(aggiornato: String, inCorso: Bool, rifiutatoAlle: Date?, adesso: Date) -> Esito {
        if !aggiornato.isEmpty {
            if let u = ultimo {
                if aggiornato != u {
                    cambi += 1
                    ultimo = aggiornato
                }
            } else {

                ultimo = aggiornato
            }
        }
        if inCorso {
            vistoInCorso = true
            fermoDal = nil
            return .aspetta
        }
        if let q = rifiutatoAlle, q >= dal.addingTimeInterval(-2) { return .rifiutato }
        if cambi >= giri { return .finito }
        if !vistoInCorso {
            return adesso.timeIntervalSince(dal) > 20 ? .nonPartito : .aspetta
        }
        let f = fermoDal ?? adesso
        fermoDal = f
        return adesso.timeIntervalSince(f) > 20 ? .fermo : .aspetta
    }
}






enum AudioData {
    private static let conFuso: ISO8601DateFormatter = {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime]
        return f
    }()

    private static let conFusoEFrazioni: ISO8601DateFormatter = {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return f
    }()

    private static let soloGiorno: DateFormatter = {
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = .current
        f.dateFormat = "yyyy-MM-dd"
        return f
    }()

    static func istante(_ s: String?) -> Date? {
        guard let s, !s.isEmpty else { return nil }
        if let d = conFuso.date(from: s) ?? conFusoEFrazioni.date(from: s) { return d }
        if let d = Quando.data(s) { return d }
        if s.count == 10 { return soloGiorno.date(from: s) }
        return nil
    }
}





struct FiltroTutte: Hashable {
    var fonte = ""
    var canale = ""
    var tipo = ""
    var persona = ""
    var statoNomi = ""
    var daVedere = ""
    var piuStrumenti = false
    var q = ""

    var conTe = ""
    var segnoTesto = false
    var senzaParlato = ""

    var parlato = ""

    var vuoto: Bool {
        fonte.isEmpty && canale.isEmpty && tipo.isEmpty && persona.isEmpty && statoNomi.isEmpty && daVedere.isEmpty
            && !piuStrumenti && q.trimmingCharacters(in: .whitespaces).isEmpty && conTe.isEmpty && !segnoTesto
            && senzaParlato.isEmpty && parlato.isEmpty
    }

    var argomenti: [String] {
        var a: [String] = []
        if !parlato.isEmpty { a += ["--parlato", parlato] }
        if !conTe.isEmpty { a += ["--con-te", conTe] }
        if segnoTesto { a += ["--segno-testo"] }
        if !senzaParlato.isEmpty { a += ["--senza-parlato", senzaParlato] }
        if !fonte.isEmpty { a += ["--fonte", fonte] }
        if !canale.isEmpty { a += ["--canale", canale] }
        if !tipo.isEmpty { a += ["--tipo", tipo] }
        if !persona.isEmpty { a += ["--persona", persona] }
        if !statoNomi.isEmpty { a += ["--stato-nomi", statoNomi] }
        if !daVedere.isEmpty { a += ["--da-vedere", daVedere] }
        if piuStrumenti { a += ["--piu-strumenti"] }
        let testo = q.trimmingCharacters(in: .whitespaces)
        if !testo.isEmpty { a += ["--q", testo] }
        return a
    }


    func acceso(_ f: AudioFonteConto) -> Bool { fonte == f.fonte && canale == f.canale }
}






enum AudioFinto {
    static func risposta(_ argomenti: [String], cartella: String) -> Motore.Risposta {
        let env = ProcessInfo.processInfo.environment
        let scena = env["SB_AUDIO_SCENA"] ?? "pieno"
        let verbo = argomenti.dropFirst().first ?? ""
        func file(_ nome: String) -> Data? { FileManager.default.contents(atPath: cartella + "/" + nome) }
        var dati: Data?
        switch verbo {
        case "--sa", "":
            if scena == "pieno" { dati = unisci(file("prima.json"), pezzi: [(file("voci.json"), "voci"), (file("strumenti.json"), "strumenti")]) }
            else if scena == "senza-indice" { dati = file("senza-indice.json") }
            else { dati = file("prima-\(scena).json") }
            dati = ritocca(dati, registrazione: false)
        case "elenco": dati = argomenti.contains("--q") ? file("cerca.json") : file("elenco.json")

        case "apri": dati = ritocca(file(env["SB_AUDIO_FILE_APRI"].flatMap { $0.isEmpty ? nil : $0 } ?? "apri.json"), registrazione: true)
        case "testo": dati = file("testo.json")
        case "task": dati = file("gesto-task.json")
        case "rileggi": dati = Data(#"{"ok": true, "avviato": true, "gia_in_corso": false}"#.utf8)
        case "aggiungi", "porta_dentro":

            let nomi = argomenti.dropFirst(2).filter { !$0.hasPrefix("--") }.map { ($0 as NSString).lastPathComponent }
            let esiti = nomi.map { #"{"id": "", "nome": "\#($0)", "esito": "entrato", "trascrizione": "da_fare", "messaggio": ""}"# }
            dati = Data(#"{"ok": true, "registrata": true, "gesto": "aggiungi", "id": "", "messaggio": "", "annulla": "", "rileggi": true, "esiti": [\#(esiti.joined(separator: ","))]}"#.utf8)
        default: dati = env["SB_AUDIO_GESTO_ERRORE"] == "1" ? file("gesto-errore.json") : file("gesto.json")
        }
        return Motore.Risposta(dati: dati ?? Data(), errori: dati == nil ? "risposta finta mancante per \(verbo)" : "",
                               codice: dati == nil ? 1 : 0, scaduto: false)
    }







    private static func ritocca(_ dati: Data?, registrazione: Bool) -> Data? {
        let env = ProcessInfo.processInfo.environment
        let rifiuto = env["SB_AUDIO_RIFIUTATO"] == "1"
        let trascrive = env["SB_AUDIO_TRASCRIVE"] ?? ""
        guard rifiuto || (registrazione && !trascrive.isEmpty) else { return dati }
        guard let dati, var d = (try? JSONSerialization.jsonObject(with: dati)) as? [String: Any] else { return dati }
        let testi = d["testi"] as? [String: String] ?? [:]
        let adesso = ISO8601DateFormatter.string(from: Date(), timeZone: .current, formatOptions: [.withInternetDateTime])

        let ora = { () -> String in
            let f = DateFormatter()
            f.dateFormat = "HH:mm"
            return f.string(from: Date())
        }()
        func conRifiuto(_ ix: Any?) -> [String: Any] {
            var i = ix as? [String: Any] ?? ["aggiornato": "", "in_aggiornamento": false, "da_rileggere": true]
            let frase = (testi["indice_rifiutato"] ?? "indice_rifiutato").replacingOccurrences(of: "{ora}", with: ora)
            i["rifiutato"] = ["quando": adesso, "frase": frase]
            return i
        }
        if registrazione, var r = d["registrazione"] as? [String: Any] {
            if rifiuto { r["indice"] = conRifiuto(r["indice"] ?? d["indice"]) }
            if !trascrive.isEmpty, var catture = r["catture"] as? [[String: Any]], !catture.isEmpty {
                let chiave = ["in_coda": "file_in_coda", "in_corso": "file_in_corso", "rimandata": "file_rimandata",
                              "pronta": "file_fatto", "non_riuscita": "file_non_riuscita", "da_fare": "file_da_trascrivere"][trascrive]
                var st: [String: Any] = ["stato": trascrive, "parola": chiave.flatMap { testi[$0] } ?? trascrive]
                if trascrive == "in_corso" {
                    st["pezzo"] = 2
                    st["di"] = 5
                    st["frase_pezzo"] = (testi["file_pezzo"] ?? "{n}/{tot}")
                        .replacingOccurrences(of: "{n}", with: "2").replacingOccurrences(of: "{tot}", with: "5")
                }
                catture[0]["trascrizione"] = st
                if trascrive == "da_fare" {
                    var g = catture[0]["gesti"] as? [String] ?? []
                    if !g.contains("trascrivi") { g.append("trascrivi") }
                    catture[0]["gesti"] = g
                }
                r["catture"] = catture
            }
            d["registrazione"] = r
        } else if rifiuto {
            d["indice"] = conRifiuto(d["indice"])
        }
        return (try? JSONSerialization.data(withJSONObject: d)) ?? dati
    }


    private static func unisci(_ prima: Data?, pezzi: [(Data?, String)]) -> Data? {
        guard let prima, var d = (try? JSONSerialization.jsonObject(with: prima)) as? [String: Any] else { return prima }
        for (dati, chiave) in pezzi {
            guard let dati, let p = (try? JSONSerialization.jsonObject(with: dati)) as? [String: Any], let v = p[chiave] else { continue }
            d[chiave] = v
        }
        return try? JSONSerialization.data(withJSONObject: d)
    }
}




struct AudioTestaRisposta: Codable {
    let ok: Bool
    let errore: String?
    let frase: String?
    let rileggi: Bool?
    let moduli: [AudioModulo]?
    let testi: [String: String]?
}



struct AudioRisposta: Codable, Hashable {
    let ok: Bool
    let versione_risposta: Int?
    let generato: String
    let indice: AudioIndice?
    let moduli: [AudioModulo]?
    let testa: AudioTesta?
    let tutte: AudioTutte?
    let voci: AudioVoci?
    let strumenti: AudioStrumenti?
    let file_da_completare: [AudioFileDaCompletare]?

    let pezzi_non_letti: [String]?
    let errore: String?
    let frase: String?
    let rileggi: Bool?
    let testi: [String: String]

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        ok = try c.decode(Bool.self, forKey: .ok)
        versione_risposta = try? c.decodeIfPresent(Int.self, forKey: .versione_risposta)
        generato = (try? c.decodeIfPresent(String.self, forKey: .generato)) ?? ""
        indice = try? c.decodeIfPresent(AudioIndice.self, forKey: .indice)
        moduli = (try? c.decodeIfPresent([Tollerante<AudioModulo>].self, forKey: .moduli))?.compactMap(\.valore)
        testa = try? c.decodeIfPresent(AudioTesta.self, forKey: .testa)
        tutte = try? c.decodeIfPresent(AudioTutte.self, forKey: .tutte)
        voci = try? c.decodeIfPresent(AudioVoci.self, forKey: .voci)
        strumenti = try? c.decodeIfPresent(AudioStrumenti.self, forKey: .strumenti)
        file_da_completare = (try? c.decodeIfPresent([Tollerante<AudioFileDaCompletare>].self, forKey: .file_da_completare))?
            .compactMap(\.valore)
        pezzi_non_letti = try? c.decodeIfPresent([String].self, forKey: .pezzi_non_letti)
        errore = try? c.decodeIfPresent(String.self, forKey: .errore)
        frase = try? c.decodeIfPresent(String.self, forKey: .frase)
        rileggi = try? c.decodeIfPresent(Bool.self, forKey: .rileggi)
        testi = (try? c.decodeIfPresent([String: String].self, forKey: .testi)) ?? [:]
    }
}

struct AudioIndice: Codable, Hashable {
    let aggiornato: String
    let in_aggiornamento: Bool
    let da_rileggere: Bool
    let frase: String?

    let rifiutato: AudioRifiuto?
}


struct AudioRifiuto: Codable, Hashable {
    let quando: String?
    let frase: String?
}


struct AudioModulo: Codable, Hashable, Identifiable {
    let id: String
    let verbo: String
    let nome: String
    let aiuto: String
    let conteggio: String?


    var etichetta: String { (conteggio ?? "").isEmpty ? nome : "\(nome)  \(conteggio ?? "")" }
}


struct AudioTesta: Codable, Hashable {
    let registrazioni: Int
    let strumenti: Int
    let ultima: String
    let frase: String
    let per_fonte: [AudioFonteConto]
    let doppie: Int
    let frase_doppie: String?
    let file_da_completare: Int
    let fonti_ferme: String?
    let nomi_plaud: AudioNomiPlaud?

    let frase_nomi: String?
    let voci_non_separate: String?

    let aspettano_testo: Int?

    let pezzi: Int?
    let frase_pezzi: String?


    let catture: Int?
    let catture_per_fonte: [AudioCattureFonte]
    let frase_catture: String?
    let con_te: Int?
    let senza_di_te: Int?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        catture = (try? c.decodeIfPresent(Int.self, forKey: .catture)) ?? nil
        catture_per_fonte = ((try? c.decodeIfPresent([Tollerante<AudioCattureFonte>].self, forKey: .catture_per_fonte)) ?? nil)?
            .compactMap(\.valore) ?? []
        frase_catture = (try? c.decodeIfPresent(String.self, forKey: .frase_catture)) ?? nil
        con_te = (try? c.decodeIfPresent(Int.self, forKey: .con_te)) ?? nil
        senza_di_te = (try? c.decodeIfPresent(Int.self, forKey: .senza_di_te)) ?? nil
        pezzi = try? c.decodeIfPresent(Int.self, forKey: .pezzi)
        frase_pezzi = try? c.decodeIfPresent(String.self, forKey: .frase_pezzi)
        registrazioni = (try? c.decodeIfPresent(Int.self, forKey: .registrazioni)) ?? 0
        strumenti = (try? c.decodeIfPresent(Int.self, forKey: .strumenti)) ?? 0
        ultima = (try? c.decodeIfPresent(String.self, forKey: .ultima)) ?? ""
        frase = (try? c.decodeIfPresent(String.self, forKey: .frase)) ?? ""
        per_fonte = ((try? c.decodeIfPresent([Tollerante<AudioFonteConto>].self, forKey: .per_fonte)) ?? []).compactMap(\.valore)
        doppie = (try? c.decodeIfPresent(Int.self, forKey: .doppie)) ?? 0
        frase_doppie = try? c.decodeIfPresent(String.self, forKey: .frase_doppie)
        file_da_completare = (try? c.decodeIfPresent(Int.self, forKey: .file_da_completare)) ?? 0
        fonti_ferme = try? c.decodeIfPresent(String.self, forKey: .fonti_ferme)
        nomi_plaud = try? c.decodeIfPresent(AudioNomiPlaud.self, forKey: .nomi_plaud)
        frase_nomi = try? c.decodeIfPresent(String.self, forKey: .frase_nomi)
        voci_non_separate = try? c.decodeIfPresent(String.self, forKey: .voci_non_separate)
        aspettano_testo = try? c.decodeIfPresent(Int.self, forKey: .aspettano_testo)
    }
}


struct AudioCattureFonte: Codable, Hashable, Identifiable {
    let fonte: String
    let canale: String?
    let parola: String
    let catture: Int

    var id: String { (canale ?? "").isEmpty ? fonte : "\(fonte)/\(canale ?? "")" }
}


struct AudioFonteConto: Codable, Hashable, Identifiable {
    let fonte: String
    let canale: String
    let parola: String
    let registrazioni: Int

    let sole: Int?

    var id: String { canale.isEmpty ? fonte : "\(fonte)/\(canale)" }
}


struct AudioNomiPlaud: Codable, Hashable {
    let con_nomi: Int
    let su: Int
    let frase: String

    let da_finire: Int?
}


struct AudioTutte: Codable, Hashable {
    let registrazioni: [AudioRiga]
    let altre: Bool
    let cursore: String
    let totale: Int
    let filtri_possibili: AudioFiltriPossibili?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        registrazioni = ((try? c.decodeIfPresent([Tollerante<AudioRiga>].self, forKey: .registrazioni)) ?? []).compactMap(\.valore)
        altre = (try? c.decodeIfPresent(Bool.self, forKey: .altre)) ?? false
        cursore = (try? c.decodeIfPresent(String.self, forKey: .cursore)) ?? ""
        totale = (try? c.decodeIfPresent(Int.self, forKey: .totale)) ?? registrazioni.count
        filtri_possibili = try? c.decodeIfPresent(AudioFiltriPossibili.self, forKey: .filtri_possibili)
    }
}


struct AudioRiga: Codable, Hashable, Identifiable {
    let id: String
    let titolo: String
    let titolo_da: String?
    let inizio: String
    let inizio_da: String
    let quando: String

    let gruppo: String?
    let durata_s: Double?
    let durata: String
    let tipo: String
    let tipo_grado: String
    let tipo_parola: String
    let persone: [AudioPersona]
    let tu: Bool
    let senza_nome: Int
    let fonti: [AudioFonte]
    let legame: String
    let audio: String
    let stato_nomi: String
    let stato_nomi_parola: String
    let da_vedere: [String]
    let segno: String

    let segno_parola: String?
    let stato_fonte: String

    let trovato: AudioTrovato?

    let quando_debole: String?



    let con_te: String
    let segni_riga: [AudioSegnoRiga]
    let ora: String
    let giorno: String
    let fuso: String
    let durata_parlato_s: Double?
    let durata_da: String


    let durata_parlato: String


    var durataAVista: String { durata_parlato.isEmpty ? durata : durata_parlato }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func s(_ k: CodingKeys) -> String { ((try? c.decodeIfPresent(String.self, forKey: k)) ?? nil) ?? "" }
        durata_parlato = s(.durata_parlato)
        con_te = s(.con_te)
        segni_riga = ((try? c.decodeIfPresent([Tollerante<AudioSegnoRiga>].self, forKey: .segni_riga)) ?? nil)?.compactMap(\.valore) ?? []
        ora = s(.ora)
        giorno = s(.giorno)
        fuso = s(.fuso)
        durata_parlato_s = (try? c.decodeIfPresent(Double.self, forKey: .durata_parlato_s)) ?? nil
        durata_da = s(.durata_da)
        id = try c.decode(String.self, forKey: .id)
        titolo = s(.titolo)
        titolo_da = try? c.decodeIfPresent(String.self, forKey: .titolo_da)
        inizio = s(.inizio)
        inizio_da = s(.inizio_da)
        quando = s(.quando)
        gruppo = try? c.decodeIfPresent(String.self, forKey: .gruppo)
        durata_s = try? c.decodeIfPresent(Double.self, forKey: .durata_s)
        durata = s(.durata)
        tipo = s(.tipo)
        tipo_grado = s(.tipo_grado)
        tipo_parola = s(.tipo_parola)
        persone = ((try? c.decodeIfPresent([Tollerante<AudioPersona>].self, forKey: .persone)) ?? []).compactMap(\.valore)
        tu = (try? c.decodeIfPresent(Bool.self, forKey: .tu)) ?? false
        senza_nome = (try? c.decodeIfPresent(Int.self, forKey: .senza_nome)) ?? 0
        fonti = ((try? c.decodeIfPresent([Tollerante<AudioFonte>].self, forKey: .fonti)) ?? []).compactMap(\.valore)
        legame = s(.legame)
        audio = s(.audio)
        stato_nomi = s(.stato_nomi)
        stato_nomi_parola = s(.stato_nomi_parola)
        da_vedere = (try? c.decodeIfPresent([String].self, forKey: .da_vedere)) ?? []
        segno = s(.segno)
        segno_parola = try? c.decodeIfPresent(String.self, forKey: .segno_parola)
        stato_fonte = s(.stato_fonte)
        trovato = try? c.decodeIfPresent(AudioTrovato.self, forKey: .trovato)
        quando_debole = try? c.decodeIfPresent(String.self, forKey: .quando_debole)
    }
}


struct AudioSegnoRiga: Codable, Hashable {
    let chiave: String
    let parola: String
}


struct AudioPersona: Codable, Hashable {
    let nome: String
    let persona_id: String
    let grado: String
}


struct AudioFonte: Codable, Hashable, Identifiable {
    let fonte: String
    let canale: String
    let parola: String


    let account: String?


    var segno: String? = nil
    var segno_parola: String? = nil

    var id: String {
        let base = canale.isEmpty ? fonte : "\(fonte)/\(canale)"
        return (account ?? "").isEmpty ? base : "\(base)#\(account ?? "")"
    }
}


struct AudioFiltriPossibili: Codable, Hashable {
    let fonti: [AudioFonteConto]
    let tipi: [AudioFiltroTipo]
    let stati_nomi: [AudioFiltroStatoNomi]
    let forse_la_stessa: Int
    let piu_strumenti: Int
    let con_domande: Int

    let senza_di_te: Int
    let testo_altra_lingua: Int
    let solo_riassunto: Int
    let solo_avviso: Int

    let col_parlato: Int
    let senza_parlato: Int

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func n(_ k: CodingKeys) -> Int { ((try? c.decodeIfPresent(Int.self, forKey: k)) ?? nil) ?? 0 }
        col_parlato = n(.col_parlato)
        senza_parlato = n(.senza_parlato)
        senza_di_te = n(.senza_di_te)
        testo_altra_lingua = n(.testo_altra_lingua)
        solo_riassunto = n(.solo_riassunto)
        solo_avviso = n(.solo_avviso)
        fonti = ((try? c.decodeIfPresent([Tollerante<AudioFonteConto>].self, forKey: .fonti)) ?? []).compactMap(\.valore)
        tipi = ((try? c.decodeIfPresent([Tollerante<AudioFiltroTipo>].self, forKey: .tipi)) ?? []).compactMap(\.valore)
        stati_nomi = ((try? c.decodeIfPresent([Tollerante<AudioFiltroStatoNomi>].self, forKey: .stati_nomi)) ?? [])
            .compactMap(\.valore)
        forse_la_stessa = (try? c.decodeIfPresent(Int.self, forKey: .forse_la_stessa)) ?? 0
        piu_strumenti = (try? c.decodeIfPresent(Int.self, forKey: .piu_strumenti)) ?? 0
        con_domande = (try? c.decodeIfPresent(Int.self, forKey: .con_domande)) ?? 0
    }
}

struct AudioFiltroTipo: Codable, Hashable, Identifiable {
    let tipo: String
    let parola: String
    let registrazioni: Int

    var id: String { tipo }
}

struct AudioFiltroStatoNomi: Codable, Hashable, Identifiable {
    let stato: String
    let parola: String
    let registrazioni: Int

    var id: String { stato }
}


struct AudioFileDaCompletare: Codable, Hashable, Identifiable {
    let id: String
    let registrazione: String
    let nome_origine: String
    let arrivato: String
    let manca: [String]
    let frase: String
    let aiuto: String

    let ascolta: String
    let fonte: AudioFonte?

    let data_debole: String?
    let frase_data_debole: String?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func s(_ k: CodingKeys) -> String { ((try? c.decodeIfPresent(String.self, forKey: k)) ?? nil) ?? "" }
        id = try c.decode(String.self, forKey: .id)
        registrazione = s(.registrazione)
        nome_origine = s(.nome_origine)
        arrivato = s(.arrivato)
        manca = (try? c.decodeIfPresent([String].self, forKey: .manca)) ?? []
        frase = s(.frase)
        aiuto = s(.aiuto)
        ascolta = s(.ascolta)
        fonte = try? c.decodeIfPresent(AudioFonte.self, forKey: .fonte)
        data_debole = try? c.decodeIfPresent(String.self, forKey: .data_debole)
        frase_data_debole = try? c.decodeIfPresent(String.self, forKey: .frase_data_debole)
    }
}


struct AudioStrumenti: Codable, Hashable {
    let collegati: [AudioStrumento]
    let non_collegati: [AudioNonCollegato]?

    let da_portare: Int
    let frase_da_portare: String?
    let voci_non_separate: String

    let cartella_da_portare: String?

    let da_portare_formato: Int?
    let frase_formato: String?

    let da_collegare: [AudioDaCollegare]

    let posta: AudioPosta?


    let letto: [AudioLetto.Barra]?
    let nota_attio: String?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        posta = try? c.decodeIfPresent(AudioPosta.self, forKey: .posta)
        letto = (try? c.decodeIfPresent(AudioLetto.self, forKey: .letto))?.barre
        nota_attio = (try? c.decodeIfPresent(String.self, forKey: .nota_attio)) ?? nil
        collegati = ((try? c.decodeIfPresent([Tollerante<AudioStrumento>].self, forKey: .collegati)) ?? []).compactMap(\.valore)
        non_collegati = (try? c.decodeIfPresent([Tollerante<AudioNonCollegato>].self, forKey: .non_collegati))?.compactMap(\.valore)
        da_portare = (try? c.decodeIfPresent(Int.self, forKey: .da_portare)) ?? 0
        frase_da_portare = try? c.decodeIfPresent(String.self, forKey: .frase_da_portare)
        voci_non_separate = ((try? c.decodeIfPresent(String.self, forKey: .voci_non_separate)) ?? nil) ?? ""
        cartella_da_portare = try? c.decodeIfPresent(String.self, forKey: .cartella_da_portare)
        da_portare_formato = try? c.decodeIfPresent(Int.self, forKey: .da_portare_formato)
        frase_formato = try? c.decodeIfPresent(String.self, forKey: .frase_formato)
        da_collegare = ((try? c.decodeIfPresent([Tollerante<AudioDaCollegare>].self, forKey: .da_collegare)) ?? nil)?
            .compactMap(\.valore) ?? []
    }
}



struct AudioLetto: Codable, Hashable {
    struct Barra: Codable, Hashable {
        let chiave: String
        let fatti: Int

        let totale: Int?
        let frase: String

        private enum Chiavi: String, CodingKey { case chiave, letti, lette, sul_mac, fatti, totale, frase }

        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: Chiavi.self)
            func n(_ k: Chiavi) -> Int? { (try? c.decodeIfPresent(Int.self, forKey: k)) ?? nil }
            chiave = ((try? c.decodeIfPresent(String.self, forKey: .chiave)) ?? nil) ?? ""
            fatti = n(.letti) ?? n(.lette) ?? n(.sul_mac) ?? n(.fatti) ?? 0
            totale = n(.totale)
            frase = ((try? c.decodeIfPresent(String.self, forKey: .frase)) ?? nil) ?? ""
        }

        func encode(to encoder: Encoder) throws {
            var c = encoder.container(keyedBy: Chiavi.self)
            try c.encode(chiave, forKey: .chiave)
            try c.encode(fatti, forKey: .fatti)
            try c.encodeIfPresent(totale, forKey: .totale)
            try c.encode(frase, forKey: .frase)
        }
    }
    let barre: [Barra]
    let titolo: String?

    private enum Chiavi: String, CodingKey { case drive, caselle, audio_attio, titolo }



    init(from decoder: Decoder) throws {
        if let l = try? decoder.singleValueContainer().decode([Tollerante<Barra>].self) {
            barre = l.compactMap(\.valore)
            titolo = nil
            return
        }
        let c = try decoder.container(keyedBy: Chiavi.self)
        barre = [Chiavi.drive, .caselle, .audio_attio].compactMap { (try? c.decodeIfPresent(Barra.self, forKey: $0)) ?? nil }
        titolo = (try? c.decodeIfPresent(String.self, forKey: .titolo)) ?? nil
    }

    func encode(to encoder: Encoder) throws {
        var c = encoder.singleValueContainer()
        try c.encode(barre)
    }
}



struct AudioPosta: Codable, Hashable {
    let caselle_lette: Int?
    let caselle: Int?
    let riassunti: Int?
    let avvisi: Int?
    let frase_gruppo: String?
    let frase_avvisi: String?
}





struct AudioDaCollegare: Codable, Hashable, Identifiable {
    let id: String
    let fonte: String?
    let canale: String?
    let parola: String?
    let frase: String?
    let come_entra: String?
    let altro_account: Bool?

    let segni: [String: String]
    let stato: String?
    let stato_parola: String?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        fonte = try? c.decodeIfPresent(String.self, forKey: .fonte)
        canale = try? c.decodeIfPresent(String.self, forKey: .canale)
        parola = try? c.decodeIfPresent(String.self, forKey: .parola)
        frase = try? c.decodeIfPresent(String.self, forKey: .frase)
        come_entra = try? c.decodeIfPresent(String.self, forKey: .come_entra)
        altro_account = try? c.decodeIfPresent(Bool.self, forKey: .altro_account)
        segni = ((try? c.decodeIfPresent([String: String].self, forKey: .segni)) ?? nil) ?? [:]
        stato = try? c.decodeIfPresent(String.self, forKey: .stato)
        stato_parola = try? c.decodeIfPresent(String.self, forKey: .stato_parola)
        let i = ((try? c.decodeIfPresent(String.self, forKey: .id)) ?? nil) ?? ""
        id = i.isEmpty ? [fonte ?? "", canale ?? "", altro_account == true ? "altro" : ""].joined(separator: "/") : i
    }
}



struct AudioStrumento: Codable, Hashable, Identifiable {
    let fonte: String
    let canale: String
    let parola: String
    let stato: String
    let stato_parola: String
    let fermo: Bool
    let frase_fermo: String
    let ultimo_incontro: String
    let frase_ultimo: String
    let registrazioni: Int
    let frase_registrazioni: String
    let legate: Int
    let frase_legate: String

    let segni: [String: String]
    let manca: [String]
    let manca_frasi: [String]
    let conti_giro: AudioContiGiro?

    let numero: Int?
    let unita: String?


    let come_entra: String?
    let ultimo_arrivo: String?
    let passo: String?
    let ultimo_incontro_debole: Bool?



    let gruppo: String
    let riga: String?
    let spazio: String
    let senza_chiave: Bool
    let frase_senza_chiave: String
    let senza_di_te: Int
    let frase_senza_di_te: String
    let altra_lingua: Int
    let in_parte: Int
    let frase_altra_lingua: String
    let audio_sul_mac: Int?
    let audio_da_prendere: Int?
    let frase_audio: String

    let frase_sotto: String?
    let servizio: String?
    let riassunti: Int?
    let avvisi: Int?

    let gruppo_parola: String


    let senza_conto: Bool
    let frase_di_altri: String

    var id: String { (riga ?? "").isEmpty ? (canale.isEmpty ? fonte : "\(fonte)/\(canale)") : (riga ?? "") }

    private enum ChiaviNuove: String, CodingKey { case id }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func s(_ k: CodingKeys) -> String { ((try? c.decodeIfPresent(String.self, forKey: k)) ?? nil) ?? "" }
        func n(_ k: CodingKeys) -> Int { ((try? c.decodeIfPresent(Int.self, forKey: k)) ?? nil) ?? 0 }
        riga = ((try? decoder.container(keyedBy: ChiaviNuove.self).decodeIfPresent(String.self, forKey: .id)) ?? nil)
        gruppo = s(.gruppo)
        spazio = s(.spazio)
        senza_chiave = ((try? c.decodeIfPresent(Bool.self, forKey: .senza_chiave)) ?? nil) ?? false
        frase_senza_chiave = s(.frase_senza_chiave)
        senza_di_te = n(.senza_di_te)
        frase_senza_di_te = s(.frase_senza_di_te)
        altra_lingua = n(.altra_lingua)
        in_parte = n(.in_parte)
        frase_altra_lingua = s(.frase_altra_lingua)
        audio_sul_mac = (try? c.decodeIfPresent(Int.self, forKey: .audio_sul_mac)) ?? nil
        audio_da_prendere = (try? c.decodeIfPresent(Int.self, forKey: .audio_da_prendere)) ?? nil
        frase_audio = s(.frase_audio)
        frase_sotto = (try? c.decodeIfPresent(String.self, forKey: .frase_sotto)) ?? nil
        servizio = (try? c.decodeIfPresent(String.self, forKey: .servizio)) ?? nil
        gruppo_parola = s(.gruppo_parola)
        senza_conto = ((try? c.decodeIfPresent(Bool.self, forKey: .senza_conto)) ?? nil) ?? false
        frase_di_altri = s(.frase_di_altri)
        riassunti = (try? c.decodeIfPresent(Int.self, forKey: .riassunti)) ?? nil
        avvisi = (try? c.decodeIfPresent(Int.self, forKey: .avvisi)) ?? nil
        come_entra = try? c.decodeIfPresent(String.self, forKey: .come_entra)
        ultimo_arrivo = try? c.decodeIfPresent(String.self, forKey: .ultimo_arrivo)
        passo = try? c.decodeIfPresent(String.self, forKey: .passo)
        ultimo_incontro_debole = try? c.decodeIfPresent(Bool.self, forKey: .ultimo_incontro_debole)
        fonte = try c.decode(String.self, forKey: .fonte)
        canale = s(.canale)
        parola = s(.parola)
        stato = s(.stato)
        stato_parola = s(.stato_parola)
        fermo = (try? c.decodeIfPresent(Bool.self, forKey: .fermo)) ?? false
        frase_fermo = s(.frase_fermo)
        ultimo_incontro = s(.ultimo_incontro)
        frase_ultimo = s(.frase_ultimo)
        registrazioni = n(.registrazioni)
        frase_registrazioni = s(.frase_registrazioni)
        legate = n(.legate)
        frase_legate = s(.frase_legate)
        segni = (try? c.decodeIfPresent([String: String].self, forKey: .segni)) ?? [:]
        manca = (try? c.decodeIfPresent([String].self, forKey: .manca)) ?? []
        manca_frasi = (try? c.decodeIfPresent([String].self, forKey: .manca_frasi)) ?? []
        conti_giro = try? c.decodeIfPresent(AudioContiGiro.self, forKey: .conti_giro)
        numero = try? c.decodeIfPresent(Int.self, forKey: .numero)
        unita = try? c.decodeIfPresent(String.self, forKey: .unita)
    }
}


struct AudioContiGiro: Codable, Hashable {
    let nuove: Int
    let cambiate: Int
    let uguali: Int
    let sparite: Int
    let saltate: Int
}


struct AudioNonCollegato: Codable, Hashable, Identifiable {
    let fonte: String
    let canale: String
    let parola: String
    let numero: Int
    let frase: String

    var id: String { canale.isEmpty ? fonte : "\(fonte)/\(canale)" }
}



struct AudioVoci: Codable, Hashable {
    let libreria: AudioLibreria?
    let persone: [AudioPersonaVoce]
    let fuori: [AudioFuori]
    let solo_nome: [AudioSoloNome]


    let tolte_senza_persona: [AudioTolteNome]

    let tua_voce: AudioTuaVoce?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        libreria = try? c.decodeIfPresent(AudioLibreria.self, forKey: .libreria)
        persone = ((try? c.decodeIfPresent([Tollerante<AudioPersonaVoce>].self, forKey: .persone)) ?? []).compactMap(\.valore)
        fuori = ((try? c.decodeIfPresent([Tollerante<AudioFuori>].self, forKey: .fuori)) ?? []).compactMap(\.valore)
        solo_nome = ((try? c.decodeIfPresent([Tollerante<AudioSoloNome>].self, forKey: .solo_nome)) ?? []).compactMap(\.valore)
        tolte_senza_persona = ((try? c.decodeIfPresent([Tollerante<AudioTolteNome>].self, forKey: .tolte_senza_persona)) ?? nil)?
            .compactMap(\.valore) ?? []
        tua_voce = try? c.decodeIfPresent(AudioTuaVoce.self, forKey: .tua_voce)
    }
}




struct AudioTuaVoce: Codable, Hashable {
    let titolo: String?
    let registrazioni: Int?
    let voci: Int?
    let minuti: Double?
    let frase: String?
    let per_grado: [AudioTuaVoceGrado]
    let per_strumento: [AudioTuaVoceStrumento]
    let impronte_simili_tolte: Int?
    let frase_simili: String?


    let registro_plaud: Int?
    let registro_aggiornato: String?
    let voci_confermate: Int?
    let registrazioni_confermate: [AudioTuaVoceConferma]
    let frase_da: String?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        registro_plaud = try? c.decodeIfPresent(Int.self, forKey: .registro_plaud)
        registro_aggiornato = try? c.decodeIfPresent(String.self, forKey: .registro_aggiornato)
        voci_confermate = try? c.decodeIfPresent(Int.self, forKey: .voci_confermate)
        registrazioni_confermate = ((try? c.decodeIfPresent([Tollerante<AudioTuaVoceConferma>].self,
                                                            forKey: .registrazioni_confermate)) ?? nil)?.compactMap(\.valore) ?? []
        frase_da = try? c.decodeIfPresent(String.self, forKey: .frase_da)
        titolo = try? c.decodeIfPresent(String.self, forKey: .titolo)
        registrazioni = try? c.decodeIfPresent(Int.self, forKey: .registrazioni)
        voci = try? c.decodeIfPresent(Int.self, forKey: .voci)
        minuti = try? c.decodeIfPresent(Double.self, forKey: .minuti)
        frase = try? c.decodeIfPresent(String.self, forKey: .frase)
        per_grado = ((try? c.decodeIfPresent([Tollerante<AudioTuaVoceGrado>].self, forKey: .per_grado)) ?? nil)?
            .compactMap(\.valore) ?? []
        per_strumento = ((try? c.decodeIfPresent([Tollerante<AudioTuaVoceStrumento>].self, forKey: .per_strumento)) ?? nil)?
            .compactMap(\.valore) ?? []
        impronte_simili_tolte = try? c.decodeIfPresent(Int.self, forKey: .impronte_simili_tolte)
        frase_simili = try? c.decodeIfPresent(String.self, forKey: .frase_simili)
    }
}


struct AudioTuaVoceConferma: Codable, Hashable, Identifiable {
    let cattura: String?
    let registrazione: String?
    let file_id: String?
    let titolo: String?
    let inizio: String?
    let giorno: String?
    let voci: [String]?

    var id: String { cattura ?? registrazione ?? file_id ?? "" }
}


struct AudioTuaVoceGrado: Codable, Hashable, Identifiable {
    let grado: String
    let parola: String?
    let voci: Int?

    var id: String { grado }
}


struct AudioTuaVoceStrumento: Codable, Hashable, Identifiable {
    let fonte: String
    let canale: String?
    let parola: String?
    let registrazioni: Int?

    var id: String { (canale ?? "").isEmpty ? fonte : "\(fonte)/\(canale ?? "")" }
}



struct AudioTolta: Codable, Hashable {
    let file_id: String?
    let voce: String?

    let cattura: String?
    let perche: String?
    let perche_plaud: String?

    let famiglia: String?
}


struct AudioTolteNome: Codable, Hashable, Identifiable {
    let nome: String
    let tolte: [AudioTolta]

    var id: String { nome }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        nome = try c.decode(String.self, forKey: .nome)
        tolte = ((try? c.decodeIfPresent([Tollerante<AudioTolta>].self, forKey: .tolte)) ?? nil)?.compactMap(\.valore) ?? []
    }
}

struct AudioLibreria: Codable, Hashable {
    let scritto: String
    let modello: String
    let versione: Int

    let vecchia: Bool
    let frase_giro: String?
    let persone: Int
    let frase_persone: String
    let impronte: Int
    let frase_impronte: String
    let fatta_con: String
}


struct AudioPersonaVoce: Codable, Hashable, Identifiable {
    let nome: String
    let chiave: String
    let persona_id: String?
    let nel_kb: Bool
    let impronte: Int
    let frase_impronte: String
    let minuti: Double
    let frase_minuti: String
    let da_te: Bool
    let poca_voce: Bool
    let registrazioni: Int
    let impronte_elenco: [AudioImpronta]

    let ultima: String?
    let frase_ultima: String?

    let tolte: [AudioTolta]

    let piu_schede: Bool

    let schede_col_nome: Int?

    var id: String { chiave.isEmpty ? nome : chiave }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func s(_ k: CodingKeys) -> String { ((try? c.decodeIfPresent(String.self, forKey: k)) ?? nil) ?? "" }
        func b(_ k: CodingKeys) -> Bool { ((try? c.decodeIfPresent(Bool.self, forKey: k)) ?? nil) ?? false }
        piu_schede = b(.piu_schede)
        schede_col_nome = (try? c.decodeIfPresent(Int.self, forKey: .schede_col_nome)) ?? nil
        nome = try c.decode(String.self, forKey: .nome)
        chiave = s(.chiave)
        persona_id = try? c.decodeIfPresent(String.self, forKey: .persona_id)
        nel_kb = b(.nel_kb)
        impronte = ((try? c.decodeIfPresent(Int.self, forKey: .impronte)) ?? nil) ?? 0
        frase_impronte = s(.frase_impronte)
        minuti = ((try? c.decodeIfPresent(Double.self, forKey: .minuti)) ?? nil) ?? 0
        frase_minuti = s(.frase_minuti)
        da_te = b(.da_te)
        poca_voce = b(.poca_voce)
        registrazioni = ((try? c.decodeIfPresent(Int.self, forKey: .registrazioni)) ?? nil) ?? 0
        impronte_elenco = ((try? c.decodeIfPresent([Tollerante<AudioImpronta>].self, forKey: .impronte_elenco)) ?? [])
            .compactMap(\.valore)
        ultima = try? c.decodeIfPresent(String.self, forKey: .ultima)
        frase_ultima = try? c.decodeIfPresent(String.self, forKey: .frase_ultima)
        tolte = ((try? c.decodeIfPresent([Tollerante<AudioTolta>].self, forKey: .tolte)) ?? nil)?.compactMap(\.valore) ?? []
    }
}



struct AudioImpronta: Codable, Hashable, Identifiable {
    let file_id: String
    let cattura: String
    let registrazione: String
    let voci: [String]
    let da: String
    let provenienza: String
    let provenienza_parola: String
    let fonte: String
    let canale: String
    let parola: String
    let da_fonte: String
    let canale_voce: String
    let canale_parola: String
    let titolo: String
    let inizio: String
    let minuti: Double

    let giorno: String?

    var id: String { file_id + ":" + voci.joined(separator: ",") }
}


struct AudioFuori: Codable, Hashable, Identifiable {
    let nome: String
    let perche: String
    let impronte_tolte: Int

    let perche_plaud: String?

    let famiglia: String?

    let tolte: [AudioTolta]

    var id: String { nome }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        nome = try c.decode(String.self, forKey: .nome)
        perche = try c.decode(String.self, forKey: .perche)
        impronte_tolte = try c.decode(Int.self, forKey: .impronte_tolte)
        perche_plaud = try? c.decodeIfPresent(String.self, forKey: .perche_plaud)
        famiglia = try? c.decodeIfPresent(String.self, forKey: .famiglia)
        tolte = ((try? c.decodeIfPresent([Tollerante<AudioTolta>].self, forKey: .tolte)) ?? nil)?.compactMap(\.valore) ?? []
    }
}


struct AudioSoloNome: Codable, Hashable, Identifiable {
    let nome: String
    let persona_id: String
    let nel_kb: Bool
    let registrazioni: Int
    let fonti: [AudioFonte]


    let chiave: String

    var id: String { persona_id.isEmpty ? nome : persona_id }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        nome = try c.decode(String.self, forKey: .nome)
        persona_id = try c.decode(String.self, forKey: .persona_id)
        nel_kb = try c.decode(Bool.self, forKey: .nel_kb)
        registrazioni = try c.decode(Int.self, forKey: .registrazioni)
        fonti = try c.decode([AudioFonte].self, forKey: .fonti)
        chiave = ((try? c.decodeIfPresent(String.self, forKey: .chiave)) ?? nil) ?? ""
    }
}


struct AudioApri: Codable, Hashable {
    let ok: Bool
    let versione_risposta: Int?
    let generato: String?
    let registrazione: AudioRegistrazione?
    let errore: String?
    let messaggio: String?
    let frase: String?
    let testi: [String: String]

    let indice: AudioIndice?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        ok = (try? c.decodeIfPresent(Bool.self, forKey: .ok)) ?? false
        versione_risposta = try? c.decodeIfPresent(Int.self, forKey: .versione_risposta)
        generato = try? c.decodeIfPresent(String.self, forKey: .generato)
        indice = try? c.decodeIfPresent(AudioIndice.self, forKey: .indice)
        registrazione = try? c.decodeIfPresent(AudioRegistrazione.self, forKey: .registrazione)
        errore = try? c.decodeIfPresent(String.self, forKey: .errore)
        messaggio = try? c.decodeIfPresent(String.self, forKey: .messaggio)
        frase = try? c.decodeIfPresent(String.self, forKey: .frase)
        testi = (try? c.decodeIfPresent([String: String].self, forKey: .testi)) ?? [:]
    }
}



struct AudioRegistrazione: Codable, Hashable, Identifiable {
    let id: String
    let titolo: String
    let titolo_da: String
    let inizio: String
    let inizio_da: String
    let quando: String
    let durata_s: Double?
    let durata: String
    let tipo: String
    let tipo_grado: String
    let tipo_parola: String
    let stato_nomi: String
    let stato_nomi_parola: String
    let da_vedere: [String]
    let legame: String
    let audio: String
    let principale: String
    let chi_parla: [AudioVoceParla]
    let cerano_anche: [AudioPresente]
    let il_giorno: [AudioGiorno]
    let catture: [AudioCattura]
    let candidati: [AudioCandidato]
    let anche_in: [AudioAncheIn]
    let trascrizione: AudioTrascrizione
    let ascolto: AudioAscolto?
    let voci_separate: Bool
    let resto: AudioResto?
    let gesti: [String]

    let indice: AudioIndice?

    let perche: AudioPerche?

    let testo_pezzi: [AudioPezzoTesto]
    let testo_partenza_inizio: String

    let righe_tempo: [AudioRigaTempo]

    let riassunti: [AudioRiassunto]

    let ora: String
    let giorno: String
    let fuso: String

    let durata_parlato: String

    let temi: AudioTemi?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func s(_ k: CodingKeys) -> String { ((try? c.decodeIfPresent(String.self, forKey: k)) ?? nil) ?? "" }
        func l<T: Codable & Hashable>(_ k: CodingKeys, _: T.Type) -> [T] {
            ((try? c.decodeIfPresent([Tollerante<T>].self, forKey: k)) ?? nil)?.compactMap(\.valore) ?? []
        }
        durata_parlato = s(.durata_parlato)
        temi = try? c.decodeIfPresent(AudioTemi.self, forKey: .temi)
        perche = try? c.decodeIfPresent(AudioPerche.self, forKey: .perche)
        testo_pezzi = l(.testo_pezzi, AudioPezzoTesto.self)
        testo_partenza_inizio = s(.testo_partenza_inizio)
        righe_tempo = l(.righe_tempo, AudioRigaTempo.self)
        riassunti = l(.riassunti, AudioRiassunto.self)
        ora = s(.ora)
        giorno = s(.giorno)
        fuso = s(.fuso)
        id = try c.decode(String.self, forKey: .id)
        titolo = s(.titolo)
        titolo_da = s(.titolo_da)
        inizio = s(.inizio)
        inizio_da = s(.inizio_da)
        quando = s(.quando)
        durata_s = try? c.decodeIfPresent(Double.self, forKey: .durata_s)
        durata = s(.durata)
        tipo = s(.tipo)
        tipo_grado = s(.tipo_grado)
        tipo_parola = s(.tipo_parola)
        stato_nomi = s(.stato_nomi)
        stato_nomi_parola = s(.stato_nomi_parola)
        da_vedere = (try? c.decodeIfPresent([String].self, forKey: .da_vedere)) ?? []
        legame = s(.legame)
        audio = s(.audio)
        principale = s(.principale)
        chi_parla = l(.chi_parla, AudioVoceParla.self)
        cerano_anche = l(.cerano_anche, AudioPresente.self)
        il_giorno = l(.il_giorno, AudioGiorno.self)
        catture = l(.catture, AudioCattura.self)
        candidati = l(.candidati, AudioCandidato.self)
        anche_in = l(.anche_in, AudioAncheIn.self)
        trascrizione = ((try? c.decodeIfPresent(AudioTrascrizione.self, forKey: .trascrizione)) ?? nil)
            ?? AudioTrascrizione(da: "", scelte: [], frase_senza_testo: nil)
        ascolto = try? c.decodeIfPresent(AudioAscolto.self, forKey: .ascolto)
        voci_separate = ((try? c.decodeIfPresent(Bool.self, forKey: .voci_separate)) ?? nil) ?? false
        resto = try? c.decodeIfPresent(AudioResto.self, forKey: .resto)
        gesti = (try? c.decodeIfPresent([String].self, forKey: .gesti)) ?? []
        indice = try? c.decodeIfPresent(AudioIndice.self, forKey: .indice)
    }


    func cattura(_ id: String) -> AudioCattura? { catture.first { $0.id == id } }


    var staTrascrivendo: Bool { catture.contains { $0.trascrizione?.inCorso == true } }
}




struct AudioPerche: Codable, Hashable {
    let testo_da: String?
    let testo_motivo: String?
    let testo_scelto_da: String?
    let voci_da: String?
    let voci_motivo: String?
    let audio_da: String?
    let audio_motivo: String?
    let audio_scelto_da: String?
    let da_confermare: [String]?
    let sicura: Bool?
    let frasi: [AudioFrasePerche]?
    let frase: String?
    let frase_da_confermare: String?
    let come_sceglie: String?
    let scelte_di_owner: [AudioSceltaDiOwner]?
    let torna_automatica: String?
    let gesti: [String]?


    let unione: String?
    let caso: String?
    let riquadro: [AudioFrasePerche]?


    var riga: String {
        if let f = frase, !f.isEmpty { return f }
        return (frasi ?? []).map(\.frase).filter { !$0.isEmpty }.joined(separator: " ")
    }
}

struct AudioFrasePerche: Codable, Hashable {
    let chiave: String
    let frase: String
}


struct AudioSceltaDiOwner: Codable, Hashable {
    let tipo: String?
    let cattura: String?
    let riga: String?
}



struct AudioPezzoTesto: Codable, Hashable {
    let cattura: String
    let fonte: String?
    let canale: String?
    let parola: String?
    let da_s: Double
    let a_s: Double
    let minuti: Double?
    let motivo: String?
    let segnato: Bool?
    let etichetta: String?
}


struct AudioRigaTempo: Codable, Hashable {
    let cattura: String?
    let fonte: String?
    let parola: String?
    let chiave: String?
    let secondi: Double?
    let frase: String?
}


struct AudioRiassunto: Codable, Hashable {
    let cattura: String?
    let fonte: String?
    let canale: String?
    let parola: String?
    let stato_fonte: String?
    let frase: String?
}



struct AudioVoceParla: Codable, Hashable, Identifiable {
    let cattura: String
    let voce: String
    let nome: String
    let tu: Bool
    let persona_id: String


    let minuti: Double?
    let grado: String
    let grado_da: String
    let grado_parola: String

    let segni: [String]
    let segni_chiavi: [String]

    let nome_altrove: AudioNomeAltrove?
    let domanda: String?
    let azioni: String


    let file_id: String?
    let chiave: String?
    let gesti_voce: [String]?
    let annullabile: Bool?
    let perche: String?

    var id: String { cattura + "|" + voce }


    func puo(_ esito: String) -> Bool { gesti_voce?.contains(esito) == true }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func s(_ k: CodingKeys) -> String { ((try? c.decodeIfPresent(String.self, forKey: k)) ?? nil) ?? "" }
        cattura = s(.cattura)
        voce = try c.decode(String.self, forKey: .voce)
        nome = s(.nome)
        tu = ((try? c.decodeIfPresent(Bool.self, forKey: .tu)) ?? nil) ?? false
        persona_id = s(.persona_id)
        minuti = (try? c.decodeIfPresent(Double.self, forKey: .minuti)) ?? nil
        grado = s(.grado)
        grado_da = s(.grado_da)
        grado_parola = s(.grado_parola)
        segni = (try? c.decodeIfPresent([String].self, forKey: .segni)) ?? []
        segni_chiavi = ((try? c.decodeIfPresent([String].self, forKey: .segni_chiavi)) ?? nil) ?? []
        nome_altrove = try? c.decodeIfPresent(AudioNomeAltrove.self, forKey: .nome_altrove)
        domanda = try? c.decodeIfPresent(String.self, forKey: .domanda)
        azioni = s(.azioni)
        file_id = try? c.decodeIfPresent(String.self, forKey: .file_id)
        chiave = try? c.decodeIfPresent(String.self, forKey: .chiave)
        gesti_voce = try? c.decodeIfPresent([String].self, forKey: .gesti_voce)
        annullabile = try? c.decodeIfPresent(Bool.self, forKey: .annullabile)
        perche = try? c.decodeIfPresent(String.self, forKey: .perche)
    }
}



struct AudioNomeAltrove: Codable, Hashable {
    let cattura: String?
    let fonte: String?
    let parola: String?
    let nome: String?
    let frase: String?
}



struct AudioPresente: Codable, Hashable {
    let nome: String?
    let persona_id: String?
    let da: String?
    let grado: String?
}


struct AudioGiorno: Codable, Hashable {
    let titolo: String
    let invitati: Int
    let da: String
}


struct AudioCattura: Codable, Hashable, Identifiable {
    let id: String
    let fonte: String
    let canale: String
    let parola: String

    let account: String?
    let titolo: String
    let ruolo: String
    let motivo: String
    let perche_parola: String
    let come_registrata: String
    let come_registrata_parola: String
    let inizio: String
    let durata_s: Double?
    let audio: String
    let tempi: String
    let voci_separate: Bool
    let stato_fonte: String
    let stato_parola: String
    let link_fuori: String
    let tema: String
    let episodio_kb: String
    let legame: AudioLegame?

    let gesti: [String]

    let trascrizione: AudioStatoTrascrizione?


    let segno_testo: String
    let segno_parola: String
    let finestre_segnate: [[Double]]
    let lingua_letta: String


    let minuti_parlati: Double?
    let parlato_da_s: Double?
    let parlato_a_s: Double?
    let scarto_s: Double?
    let allineata: String

    let ruoli: [String]
    let ruoli_parola: String

    let con_te: String

    let senza_parlato: Bool
    let di_altri: Bool


    let gesti_ruoli: [String]


    var tuttiIGesti: [String] { gesti + gesti_ruoli.filter { !gesti.contains($0) } }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func s(_ k: CodingKeys) -> String { ((try? c.decodeIfPresent(String.self, forKey: k)) ?? nil) ?? "" }
        func d(_ k: CodingKeys) -> Double? { (try? c.decodeIfPresent(Double.self, forKey: k)) ?? nil }
        gesti_ruoli = ((try? c.decodeIfPresent([String].self, forKey: .gesti_ruoli)) ?? nil) ?? []
        segno_testo = s(.segno_testo)
        segno_parola = s(.segno_parola)
        finestre_segnate = ((try? c.decodeIfPresent([[Double]].self, forKey: .finestre_segnate)) ?? nil) ?? []
        lingua_letta = s(.lingua_letta)
        minuti_parlati = d(.minuti_parlati)
        parlato_da_s = d(.parlato_da_s)
        parlato_a_s = d(.parlato_a_s)
        scarto_s = d(.scarto_s)
        allineata = s(.allineata)
        ruoli = ((try? c.decodeIfPresent([String].self, forKey: .ruoli)) ?? nil) ?? []
        ruoli_parola = s(.ruoli_parola)
        con_te = s(.con_te)
        senza_parlato = ((try? c.decodeIfPresent(Bool.self, forKey: .senza_parlato)) ?? nil) ?? false
        di_altri = ((try? c.decodeIfPresent(Bool.self, forKey: .di_altri)) ?? nil) ?? false
        id = try c.decode(String.self, forKey: .id)
        fonte = s(.fonte)
        canale = s(.canale)
        parola = s(.parola)
        account = try? c.decodeIfPresent(String.self, forKey: .account)
        titolo = s(.titolo)
        ruolo = s(.ruolo)
        motivo = s(.motivo)
        perche_parola = s(.perche_parola)
        come_registrata = s(.come_registrata)
        come_registrata_parola = s(.come_registrata_parola)
        inizio = s(.inizio)
        durata_s = try? c.decodeIfPresent(Double.self, forKey: .durata_s)
        audio = s(.audio)
        tempi = s(.tempi)
        voci_separate = ((try? c.decodeIfPresent(Bool.self, forKey: .voci_separate)) ?? nil) ?? false
        stato_fonte = s(.stato_fonte)
        stato_parola = s(.stato_parola)
        link_fuori = s(.link_fuori)
        tema = s(.tema)
        episodio_kb = s(.episodio_kb)
        legame = try? c.decodeIfPresent(AudioLegame.self, forKey: .legame)
        gesti = (try? c.decodeIfPresent([String].self, forKey: .gesti)) ?? []
        trascrizione = try? c.decodeIfPresent(AudioStatoTrascrizione.self, forKey: .trascrizione)
    }
}



struct AudioStatoTrascrizione: Codable, Hashable {
    let stato: String?
    let parola: String?
    let pezzo: Int?
    let di: Int?
    let riprova_alle: String?
    let motivo: String?

    let frase_pezzo: String?


    var inCorso: Bool { ["in_coda", "in_corso", "rimandata"].contains(stato ?? "") }



    static func finita(_ t: AudioStatoTrascrizione?, statoFonte: String) -> Bool {
        guard let t else { return statoFonte == "trascritta" }
        return !t.inCorso && (t.stato ?? "") != "da_fare"
    }
}


struct AudioLegame: Codable, Hashable {
    let riga: String
    let tipo: String
    let parole_rare: Int
    let quando: String
    let da: String
}


struct AudioCandidato: Codable, Hashable, Identifiable {
    let cattura: String
    let registrazione: String
    let fonte: String
    let canale: String
    let parola: String

    let account: String?
    let titolo: String
    let inizio: String
    let motivo: String
    let frase: String
    let punteggio: Double?
    let gesti: [String]


    let durata_s: Double?
    let frase_intera: String?

    var id: String { cattura }
}


struct AudioAncheIn: Codable, Hashable {
    let conversazione: String?
    let titolo: String?
    let motivo: String?
    let in_comune_s: Double?

    let registrazione: String?

    let fonti: String?
    let quando: String?

    let frase: String?

    let parola: String?
    let parola_s: Double?
}


struct AudioTrascrizione: Codable, Hashable {
    let da: String
    let scelte: [String]


    let frase_senza_testo: String?


    var scelto: String? = nil
    var etichetta_scelto: String? = nil


    var testo_da: String? = nil


    var linguette: [String] {
        guard let s = scelto, !s.isEmpty, !scelte.contains(s) else { return scelte }
        return [s] + scelte
    }
}




struct AudioAscolto: Codable, Hashable {
    let dove: String
    let fonte: String
    let link: String
    let file: String?
    let frase: String


    let frase_altrove: String?

    var cattura: String? = nil


    var azione: String? = nil
    var ha_audio: Bool? = nil


    var sulMac: Bool { (dove == "sul_mac" || dove == "mac") && !(file ?? "").isEmpty }


    var documento: Bool { azione == "apri" }



    func senzaAudio(in r: AudioRegistrazione) -> Bool {
        guard azione == nil, !sulMac, let k = r.cattura(cattura ?? "") else { return false }
        return k.senza_parlato && (k.audio.isEmpty || k.audio == "mai")
    }
}



struct AudioTemi: Codable, Hashable {
    let n: Int
    let frase: String
    let avviso: String
    let unita: String?
    let elenco: [AudioTema]

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        n = ((try? c.decodeIfPresent(Int.self, forKey: .n)) ?? nil) ?? 0
        frase = ((try? c.decodeIfPresent(String.self, forKey: .frase)) ?? nil) ?? ""
        avviso = ((try? c.decodeIfPresent(String.self, forKey: .avviso)) ?? nil) ?? ""
        unita = try? c.decodeIfPresent(String.self, forKey: .unita)
        elenco = ((try? c.decodeIfPresent([Tollerante<AudioTema>].self, forKey: .elenco)) ?? nil)?.compactMap(\.valore) ?? []
    }
}


struct AudioTema: Codable, Hashable, Identifiable {
    let id: String
    let titolo: String
    let tratti: String
    let delicato: Bool
    let nota: String
    let riassunto: String
    let decisioni: [AudioDecisioneTema]
    let impegni: [AudioImpegno]
    let progetti: [AudioProgettoTema]

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func s(_ k: CodingKeys) -> String { ((try? c.decodeIfPresent(String.self, forKey: k)) ?? nil) ?? "" }
        func l<T: Codable & Hashable>(_ k: CodingKeys, _: T.Type) -> [T] {
            ((try? c.decodeIfPresent([Tollerante<T>].self, forKey: k)) ?? nil)?.compactMap(\.valore) ?? []
        }
        id = try c.decode(String.self, forKey: .id)
        titolo = s(.titolo)
        tratti = s(.tratti)
        delicato = ((try? c.decodeIfPresent(Bool.self, forKey: .delicato)) ?? nil) ?? false
        nota = s(.nota)
        riassunto = s(.riassunto)
        decisioni = l(.decisioni, AudioDecisioneTema.self)
        impegni = l(.impegni, AudioImpegno.self)
        progetti = l(.progetti, AudioProgettoTema.self)
    }
}

struct AudioDecisioneTema: Codable, Hashable {
    let testo: String
    let chi: String?
}



struct AudioImpegno: Codable, Hashable, Identifiable {
    let id: String
    let che_cosa: String
    let nota: String?
    let gesto: String?
    let task: AudioTaskRiga?
}


struct AudioProgettoTema: Codable, Hashable {
    let id: String?
    let nome: String
    let confermato: Bool
    let parola: String?
}


struct AudioResto: Codable, Hashable {
    let incontro: AudioIncontro?
    let persone: [AudioPersonaResto]
    let task: AudioTask?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        incontro = try? c.decodeIfPresent(AudioIncontro.self, forKey: .incontro)
        persone = ((try? c.decodeIfPresent([Tollerante<AudioPersonaResto>].self, forKey: .persone)) ?? []).compactMap(\.valore)
        task = try? c.decodeIfPresent(AudioTask.self, forKey: .task)
    }
}

struct AudioIncontro: Codable, Hashable {
    let episodio: String
    let esiste: Bool
    let frase: String


    let etichetta: String?
    let dettaglio: String?
}

struct AudioPersonaResto: Codable, Hashable {
    let nome: String
    let persona_id: String
    let nel_kb: Bool
    let frase: String
}

struct AudioTask: Codable, Hashable {
    let n: Int
    let frase: String
    let elenco: [AudioTaskRiga]?
}

struct AudioTaskRiga: Codable, Hashable, Identifiable {
    let id: String
    let titolo: String
    let stato: String
}


struct AudioTesto: Codable, Hashable {
    let ok: Bool
    let versione_risposta: Int?
    let cattura: String
    let fonte: String
    let canale: String
    let parola: String

    let tempi: String
    let voci_separate: Bool
    let battute: [AudioBattuta]
    let da_file: Bool
    let frase: String?
    let testi: [String: String]

    let segno_testo: String
    let segno_parola: String

    let parola_battuta_segnata: String

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func s(_ k: CodingKeys) -> String { ((try? c.decodeIfPresent(String.self, forKey: k)) ?? nil) ?? "" }
        segno_testo = s(.segno_testo)
        segno_parola = s(.segno_parola)
        parola_battuta_segnata = s(.parola_battuta_segnata)
        ok = ((try? c.decodeIfPresent(Bool.self, forKey: .ok)) ?? nil) ?? false
        versione_risposta = try? c.decodeIfPresent(Int.self, forKey: .versione_risposta)
        cattura = s(.cattura)
        fonte = s(.fonte)
        canale = s(.canale)
        parola = s(.parola)
        tempi = s(.tempi)
        voci_separate = ((try? c.decodeIfPresent(Bool.self, forKey: .voci_separate)) ?? nil) ?? false
        battute = ((try? c.decodeIfPresent([Tollerante<AudioBattuta>].self, forKey: .battute)) ?? []).compactMap(\.valore)
        da_file = ((try? c.decodeIfPresent(Bool.self, forKey: .da_file)) ?? nil) ?? false
        frase = try? c.decodeIfPresent(String.self, forKey: .frase)
        testi = (try? c.decodeIfPresent([String: String].self, forKey: .testi)) ?? [:]
    }
}


struct AudioBattuta: Codable, Hashable {
    let voce: String
    let nome: String
    let tu: Bool
    let da_s: Double
    let a_s: Double?
    let testo: String


    var segnata: Bool? = nil
    var cattura: String? = nil
    var fonte: String? = nil
    var parola: String? = nil


    var ora: String? = nil
    var ora_stimata: Bool? = nil
}


struct AudioElenco: Codable, Hashable {
    let ok: Bool
    let versione_risposta: Int?
    let generato: String
    let filtri: AudioFiltriElenco?
    let registrazioni: [AudioRiga]
    let altre: Bool
    let cursore: String
    let totale: Int
    let testi: [String: String]

    let cerca: AudioCercaConto?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        ok = ((try? c.decodeIfPresent(Bool.self, forKey: .ok)) ?? nil) ?? false
        versione_risposta = try? c.decodeIfPresent(Int.self, forKey: .versione_risposta)
        generato = ((try? c.decodeIfPresent(String.self, forKey: .generato)) ?? nil) ?? ""
        filtri = try? c.decodeIfPresent(AudioFiltriElenco.self, forKey: .filtri)
        registrazioni = ((try? c.decodeIfPresent([Tollerante<AudioRiga>].self, forKey: .registrazioni)) ?? []).compactMap(\.valore)
        altre = ((try? c.decodeIfPresent(Bool.self, forKey: .altre)) ?? nil) ?? false
        cursore = ((try? c.decodeIfPresent(String.self, forKey: .cursore)) ?? nil) ?? ""
        totale = ((try? c.decodeIfPresent(Int.self, forKey: .totale)) ?? nil) ?? registrazioni.count
        testi = (try? c.decodeIfPresent([String: String].self, forKey: .testi)) ?? [:]
        cerca = try? c.decodeIfPresent(AudioCercaConto.self, forKey: .cerca)
    }

    private init(_ a: AudioElenco, righe: [AudioRiga], altre: Bool, cursore: String) {
        ok = a.ok
        versione_risposta = a.versione_risposta
        generato = a.generato
        filtri = a.filtri
        registrazioni = righe
        self.altre = altre
        self.cursore = cursore
        totale = a.totale
        testi = a.testi
        cerca = a.cerca
    }


    func conAltre(_ dopo: AudioElenco) -> AudioElenco {
        let nuove = dopo.registrazioni.filter { r in !registrazioni.contains { $0.id == r.id } }
        return AudioElenco(self, righe: registrazioni + nuove, altre: dopo.altre, cursore: dopo.cursore)
    }
}


struct AudioCercaConto: Codable, Hashable {

    let q: String?
    let totale: Int?
    let frase: String?


    let errore: String?
    let frase_errore: String?
}


struct AudioFiltriElenco: Codable, Hashable {
    let fonte: String
    let canale: String
    let tipo: String
    let persona: String
    let stato_nomi: String
    let q: String
    let da_vedere: String
    let piu_strumenti: Bool
    let prima_di: String
    let quante: Int
}


struct AudioTrovato: Codable, Hashable {
    let dove: String
    let cattura: String


    let secondo: Double?
    let minuto: String
    let frase: String
    let brano: String


    let segnata: Bool
    let segno: String
    let scelta: Bool
    let frase_segno: String

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func s(_ k: CodingKeys) -> String { ((try? c.decodeIfPresent(String.self, forKey: k)) ?? nil) ?? "" }
        segnata = ((try? c.decodeIfPresent(Bool.self, forKey: .segnata)) ?? nil) ?? false
        segno = s(.segno)
        scelta = ((try? c.decodeIfPresent(Bool.self, forKey: .scelta)) ?? nil) ?? false
        frase_segno = s(.frase_segno)
        dove = s(.dove)
        cattura = s(.cattura)
        secondo = (try? c.decodeIfPresent(Double.self, forKey: .secondo)) ?? nil
        minuto = s(.minuto)
        frase = s(.frase)
        brano = s(.brano)
    }
}



struct AudioGesto: Codable, Hashable {
    let ok: Bool
    let registrata: Bool?
    let gesto: String?
    let id: String?
    let messaggio: String?
    let annulla: String?
    let rileggi: Bool?
    let errore: String?
    let esiti: [AudioEsitoFile]?
    let avviato: Bool?
    let gia_in_corso: Bool?


    let indice: AudioIndiceGesto?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        ok = ((try? c.decodeIfPresent(Bool.self, forKey: .ok)) ?? nil) ?? false
        registrata = try? c.decodeIfPresent(Bool.self, forKey: .registrata)
        gesto = try? c.decodeIfPresent(String.self, forKey: .gesto)
        id = try? c.decodeIfPresent(String.self, forKey: .id)
        messaggio = try? c.decodeIfPresent(String.self, forKey: .messaggio)
        annulla = try? c.decodeIfPresent(String.self, forKey: .annulla)
        rileggi = try? c.decodeIfPresent(Bool.self, forKey: .rileggi)
        errore = try? c.decodeIfPresent(String.self, forKey: .errore)
        esiti = (try? c.decodeIfPresent([Tollerante<AudioEsitoFile>].self, forKey: .esiti))?.compactMap(\.valore)
        avviato = try? c.decodeIfPresent(Bool.self, forKey: .avviato)
        gia_in_corso = try? c.decodeIfPresent(Bool.self, forKey: .gia_in_corso)
        indice = try? c.decodeIfPresent(AudioIndiceGesto.self, forKey: .indice)
    }
}



struct AudioIndiceGesto: Codable, Hashable {
    let partito: Bool?
    let dopo_il_giro: Bool?
    let in_aggiornamento: Bool?
    let frase: String?
    let rifiutato: AudioRifiuto?
}



struct AudioEsitoFile: Codable, Hashable, Identifiable {
    let id: String?
    let nome: String?
    let esito: String?
    let trascrizione: String?
    let messaggio: String?

    var chiave: String { (id ?? "").isEmpty ? (nome ?? "") : (id ?? "") }

    init(nome: String, esito: String) {
        id = nil
        self.nome = nome
        self.esito = esito
        trascrizione = nil
        messaggio = nil
    }
}
