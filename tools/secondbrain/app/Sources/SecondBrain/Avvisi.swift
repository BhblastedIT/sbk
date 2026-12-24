import AppKit
import UserNotifications








@MainActor
enum Avvisi {
    static var disponibili: Bool {
        Bundle.main.bundleIdentifier != nil && Bundle.main.bundleURL.pathExtension == "app"
    }


    static let chiaveFine = "avvisoFine"

    static let chiaveFasi = "avvisoFasi"
    static let chiaveMeta = "avvisoMeta"

    static let chiaveLavori = "avvisoLavori"

    static let chiaveLavoriAvvisati = "lavoriAvvisati"

    static func acceso(_ chiave: String) -> Bool {
        UserDefaults.standard.object(forKey: chiave) as? Bool ?? true
    }

    private static let delegato = Delegato()






    static var dalMotore = false

    static var primaLetturaFatta = false

    static var inViaggio: Set<String> = []

    static var consegneFine: [String: Task<Void, Never>] = [:]

    static var mandaDiProva: ((NotificaMotore) async -> Bool)? = nil
    static var segnaDiProva: ((String) async -> Void)? = nil


    static var azioniCheAprono: Set<String> {
        Set(["apri_run", "apri", "strumenti", "copie", "verifiche"]).union(RegistroSezioni.azioniCheAprono)
    }

    static var apriCosa: (@MainActor (Azione?, Oggetto?) -> Void)? {
        didSet {
            if let apriCosa, let c = clicInAttesa {
                clicInAttesa = nil
                apriCosa(c.0, c.1)
            }
        }
    }
    private static var clicInAttesa: (Azione?, Oggetto?)?



    static func assegnaDelegato() {
        guard disponibili else { return }
        UNUserNotificationCenter.current().delegate = delegato
    }


    static func clic(azione datiAzione: Data?, oggetto datiOggetto: Data?, apri: String?) {
        let decodifica = JSONDecoder()
        let azione = datiAzione.flatMap { try? decodifica.decode(Azione.self, from: $0) }
        let oggetto = datiOggetto.flatMap { try? decodifica.decode(Oggetto.self, from: $0) }

        if azione == nil, oggetto == nil, let s = apri, let url = URL(string: s), url.scheme == NomeApp.schemaIndirizzo {
            NSWorkspace.shared.open(url)
            return
        }
        if let apriCosa {
            apriCosa(azione, oggetto)
        } else {
            clicInAttesa = (azione, oggetto)
        }
    }




    @discardableResult
    static func manda(_ n: NotificaMotore) async -> Bool {
        var info: [String: Any] = [:]
        let codifica = JSONEncoder()
        if let a = n.azione, let d = try? codifica.encode(a) { info["azione"] = d }
        if let o = n.oggetto, let d = try? codifica.encode(o) { info["oggetto"] = d }
        let partita = await manda(id: n.id, titolo: n.titolo, corpo: n.corpo, gruppo: n.gruppo, segnaSeNo: n.tipo == "fine_run",
                                  sottotitolo: n.sottotitolo ?? "", info: info)
        if partita, let togli = n.togli, !togli.isEmpty {
            UNUserNotificationCenter.current().removeDeliveredNotifications(withIdentifiers: togli)
        }
        return partita
    }



    enum Permesso {
        case dato, daChiedere, negato, nonDisponibile


        var nome: String {
            switch self {
            case .dato: return "dato"
            case .daChiedere: return "daChiedere"
            case .negato: return "negato"
            case .nonDisponibile: return "nonDisponibile"
            }
        }
    }

    static func permesso() async -> Permesso {
        guard disponibili else { return .nonDisponibile }
        switch await UNUserNotificationCenter.current().notificationSettings().authorizationStatus {
        case .authorized, .provisional: return .dato
        case .notDetermined: return .daChiedere
        default: return .negato
        }
    }



    static func chiediPermesso() async {
        guard disponibili else { return }
        let centro = UNUserNotificationCenter.current()
        centro.delegate = delegato
        let impostazioni = await centro.notificationSettings()
        if impostazioni.authorizationStatus == .notDetermined {
            _ = try? await centro.requestAuthorization(options: [.alert, .sound])
        }
    }



    @discardableResult
    static func fine(_ r: Run) async -> Bool {


        if dalMotore {
            for _ in 0..<50 where consegneFine[r.run_id] == nil {
                try? await Task.sleep(nanoseconds: 200_000_000)
            }
            if let compito = consegneFine.removeValue(forKey: r.run_id) { await compito.value }
            return true
        }
        guard acceso(chiaveFine) else { return true }
        var corpo = r.frase.map { $0.prefix(1).uppercased() + $0.dropFirst() + "." } ?? (r.motivo ?? "")


        if let racconto = r.racconto, !racconto.isEmpty { corpo = racconto }
        let fullRun = (r.comando ?? "").contains("sb-full.py")
        if fullRun && ["fermato", "interrotto", "fallito"].contains(r.esito ?? "") {
            corpo += L.l(" «Riprendi da dove eri» completa quello che manca.", " “Resume where you left off” completes what is missing.")
        }
        return await manda(id: "fine-\(r.run_id)", titolo: titolo(r), corpo: corpo, gruppo: "run", segnaSeNo: true)
    }


    static func fineTerminale(_ g: Giro?) async {
        guard !dalMotore, acceso(chiaveFine) else { return }
        let nonChiusi = (g?.non_chiusi ?? "").trimmingCharacters(in: .whitespaces)
        let titolo = g?.fermato == true ? L.l("Il full run del terminale è fermato", "The terminal full run is stopped") :
            (nonChiusi.isEmpty || nonChiusi == "nessuno" ? L.l("Il full run del terminale è finito", "The terminal full run is finished") :
                L.l("Il full run del terminale è finito, con passi non chiusi", "The terminal full run is finished, with unclosed steps"))
        let corpo = nonChiusi.isEmpty || nonChiusi == "nessuno" ? L.l("Tutti i passi hanno chiuso.", "All steps have closed.") :
            L.l("Non chiusi \(nonChiusi). «Riprendi da dove eri» completa quello che manca.", "Not closed \(nonChiusi). “Resume where you left off” completes what is missing.")
        await manda(id: "fine-terminale-\(g?.inizio ?? Quando.adesso())", titolo: titolo, corpo: corpo, gruppo: "run",
                    segnaSeNo: true)
    }


    static func fase(_ nomeFase: String, id: String, passi: [PassoRun], nome: String, av: Avanzamento,
                     chiave: String) async {
        guard !dalMotore, acceso(chiaveFasi), !passi.isEmpty else { return }
        let falliti = passi.filter { $0.stato == "fallito" }
        var corpo = L.l("\(passi.count - falliti.count) \(id == "scarico" ? "fonti" : "step") su \(passi.count) a posto", "\(passi.count - falliti.count) \(id == "scarico" ? "sources" : "steps") of \(passi.count) ok")
        if !falliti.isEmpty {
            corpo += (falliti.count == 1 ? L.l(", non è riuscito ", ", it failed ") : L.l(", non sono riusciti ", ", they failed ")) + inFila(falliti.map(\.nome))
        }
        let manca = quantoManca(av)
        corpo += manca.isEmpty ? L.l(". \(nome) va avanti.", ". \(nome) goes on.") : ". \(nome), " + manca.prefix(1).lowercased() + manca.dropFirst()
        await manda(id: "fase-\(chiave)-\(id)", titolo: L.l("Fase \(nomeFase) chiusa", "Phase \(nomeFase) closed"), corpo: corpo, gruppo: "run-\(chiave)",
                    segnaSeNo: false)
    }


    static func nonRiusciti(_ falliti: [PassoRun], nome: String, av: Avanzamento, chiave: String) async {
        guard !dalMotore, acceso(chiaveFasi), !falliti.isEmpty else { return }
        let l = LetturaRun(av: av)
        let conto = L.l("\(l.fatti) di \(av.passi.count)", "\(l.fatti) of \(av.passi.count)") + (av.dentro?.first.map { d in
            L.l(", nella rilettura \(d.passi.filter { LetturaRun.chiusi.contains($0.stato) }.count) di \(d.passi.count)", ", in the re-read \(d.passi.filter { LetturaRun.chiusi.contains($0.stato) }.count) of \(d.passi.count)")
        } ?? "")
        let titolo: String
        var corpo: String
        if falliti.count == 1, let p = falliti.first {
            titolo = L.l("«\(p.nome)» non è riuscito", "“\(p.nome)” failed")
            corpo = [p.diagnosi?.causa, L.l("Il run va avanti.", "The run goes on.")].compactMap { $0 }.joined(separator: " ")
        } else {
            titolo = L.l("\(falliti.count) step non riusciti", "\(falliti.count) steps failed")
            corpo = inFila(falliti.map(\.nome)) + L.l(". Il run va avanti.", ". The run goes on.")
        }
        corpo = [corpo, "\(nome), \(conto).", quantoManca(av)].filter { !$0.isEmpty }.joined(separator: " ")
        let ultimo = falliti.map(\.id).joined(separator: "+")
        await manda(id: "fallito-\(chiave)-\(ultimo)", titolo: titolo, corpo: corpo, gruppo: "run-\(chiave)",
                    segnaSeNo: false)
    }



    static func lavori(_ voci: [VoceLavoro]) async {
        guard !dalMotore, acceso(chiaveLavori) else { return }
        let gia = Set(UserDefaults.standard.stringArray(forKey: chiaveLavoriAvvisati) ?? [])
        var tenute = gia.intersection(voci.map(\.chiave_avviso))
        for v in voci where !gia.contains(v.chiave_avviso) {
            let titolo = v.avviso?.titolo ?? v.titolo
            let corpo = v.avviso?.testo ?? v.dettaglio
            if await manda(id: "lavoro-\(v.chiave_avviso)", titolo: titolo, corpo: corpo, gruppo: "lavori",
                           segnaSeNo: true) {
                tenute.insert(v.chiave_avviso)
            }
        }
        UserDefaults.standard.set(Array(tenute), forKey: chiaveLavoriAvvisati)
    }


    private static func inFila(_ nomi: [String]) -> String {
        guard nomi.count > 1 else { return nomi.first ?? "" }
        return nomi.dropLast().joined(separator: ", ") + L.l(" e ", " and ") + (nomi.last ?? "")
    }


    static func meta(nome: String, av: Avanzamento, chiave: String) async {
        guard !dalMotore, acceso(chiaveMeta) else { return }
        let l = LetturaRun(av: av)
        let corpo = [L.l("\(l.fatti) di \(av.passi.count) passi chiusi.", "\(l.fatti) of \(av.passi.count) steps closed."), quantoManca(av)].filter { !$0.isEmpty }
            .joined(separator: " ")
        await manda(id: "meta-\(chiave)", titolo: L.l("\(nome) è a metà", "\(nome) is halfway"), corpo: corpo, gruppo: "run-\(chiave)", segnaSeNo: false)
    }


    static func quantoManca(_ av: Avanzamento) -> String {
        guard let p = av.previsione, let restano = p.restano_s, restano > 0 else { return "" }
        let ora = Quando.ora(p.fine_prevista)
        return L.l("Mancano circa \(Quando.durata(restano))", "About \(Quando.durata(restano)) left") + (ora.isEmpty ? "." : L.l(", fine prevista alle \(ora).", ", expected finish at \(ora)."))
    }




    static func consegna(_ a: CodaAvvisi.Avviso, id: String) async -> Bool {



        let inglese = L.inglese && a.en != nil
        let titolo = inglese ? (a.en?.titolo.isEmpty == false ? a.en!.titolo : a.titolo) : a.titolo
        let testo = inglese ? (a.en?.testo ?? a.testo) : a.testo
        let sotto = inglese ? (a.en?.sottotitolo ?? a.sottotitolo) : a.sottotitolo
        let gruppo = a.gruppo.isEmpty ? "altri" : a.gruppo
        var info: [String: Any] = [:]
        if !a.apri.isEmpty { info["apri"] = a.apri }
        return await manda(id: a.chiave.isEmpty ? "coda-\(id)" : "avviso-\(a.chiave)", titolo: titolo, corpo: testo,
                           gruppo: gruppo, segnaSeNo: false, sottotitolo: sotto.isEmpty ? a.da : sotto, suono: a.suono,
                           chiedi: false, soloASchermo: true, info: info)
    }





    static func stile(_ s: UNNotificationSettings) -> String {
        if s.authorizationStatus == .provisional { return "provvisorio" }
        guard s.authorizationStatus == .authorized else { return "" }
        if s.alertSetting != .enabled { return "spenti" }
        switch s.alertStyle {
        case .banner: return "banner"
        case .alert: return "avviso"
        default: return "nessuno"
        }
    }


    static func statoCoda() async -> CodaAvvisi.Stato {
        guard disponibili else { return CodaAvvisi.Stato(permesso: Permesso.nonDisponibile.nome, stile: "") }
        let s = await UNUserNotificationCenter.current().notificationSettings()
        let p: Permesso
        switch s.authorizationStatus {
        case .authorized, .provisional: p = .dato
        case .notDetermined: p = .daChiedere
        default: p = .negato
        }
        return CodaAvvisi.Stato(permesso: p.nome, stile: stile(s))
    }

    @discardableResult
    private static func manda(id: String, titolo: String, corpo: String, gruppo: String, segnaSeNo: Bool,
                              sottotitolo: String = "", suono: Bool = false, chiedi: Bool = true,
                              soloASchermo: Bool = false, info: [String: Any] = [:]) async -> Bool {
        guard disponibili else { return false }
        let centro = UNUserNotificationCenter.current()
        centro.delegate = delegato
        var impostazioni = await centro.notificationSettings()


        if chiedi, impostazioni.authorizationStatus == .notDetermined {
            _ = try? await centro.requestAuthorization(options: [.alert, .sound])
            impostazioni = await centro.notificationSettings()
        }
        guard impostazioni.authorizationStatus == .authorized || impostazioni.authorizationStatus == .provisional else {
            if segnaSeNo {
                NSApp.dockTile.badgeLabel = "1"
                NSApp.requestUserAttention(.informationalRequest)
            }
            return false
        }


        if soloASchermo, !CodaAvvisi.Stato(permesso: Permesso.dato.nome, stile: stile(impostazioni)).consegna {
            return false
        }
        let c = UNMutableNotificationContent()
        c.title = titolo
        if !sottotitolo.isEmpty { c.subtitle = sottotitolo }
        c.body = corpo
        c.threadIdentifier = gruppo

        if !info.isEmpty { c.userInfo = info }
        if suono { c.sound = .default }
        do {
            try await centro.add(UNNotificationRequest(identifier: id, content: c, trigger: nil))
            return true
        } catch {
            if segnaSeNo { NSApp.dockTile.badgeLabel = "1" }
            return false
        }
    }

    static func titolo(_ r: Run) -> String {

        let nome = r.nomeAVista(comeLaTesta: true, altrimenti: L.l("Il run", "The run"))


        if let t = Vocabolario.voci["run"]?[r.stato_a_vista?.esito ?? r.esito ?? "sconosciuto"]?.titolo { return "\(nome) \(t)" }


        switch r.esito {
        case "ok": return L.l("\(nome) ha finito", "\(nome) finished")
        case "incompleto": return L.l("\(nome) ha finito, esito incompleto", "\(nome) finished, incomplete")

        case "fermato": return L.l("\(nome) ha smesso prima della fine", "\(nome) stopped before the end")
        case "interrotto": return L.l("\(nome) ha smesso a metà", "\(nome) interrupted")
        case "non_partito": return L.l("\(nome), il giro non è partito", "\(nome), the run didn't start")
        default: return L.l("\(nome) non ha finito", "\(nome) not finished")
        }
    }


    private final class Delegato: NSObject, UNUserNotificationCenterDelegate {
        func userNotificationCenter(
            _ center: UNUserNotificationCenter,
            willPresent notification: UNNotification
        ) async -> UNNotificationPresentationOptions {
            [.banner, .sound]
        }

        func userNotificationCenter(
            _ center: UNUserNotificationCenter,
            didReceive response: UNNotificationResponse
        ) async {
            guard response.actionIdentifier == UNNotificationDefaultActionIdentifier else { return }
            let info = response.notification.request.content.userInfo
            let azione = info["azione"] as? Data
            let oggetto = info["oggetto"] as? Data
            let apri = info["apri"] as? String
            await MainActor.run { Avvisi.clic(azione: azione, oggetto: oggetto, apri: apri) }
        }
    }
}
























@MainActor
enum CodaAvvisi {
    struct Avviso: Equatable {
        let da: String
        let titolo: String
        let testo: String
        let suono: Bool

        var sottotitolo: String = ""


        var gruppo: String = ""
        var chiave: String = ""
        var apri: String = ""
        var en: Inglese? = nil

        struct Inglese: Equatable {
            let titolo: String
            let testo: String
            let sottotitolo: String
        }
    }


    static let gruppi: Set<String> = ["run", "lavori", "mac", "abbonamenti", "app", "altri"]



    struct Stato: Equatable {
        let permesso: String
        let stile: String
        var consegna: Bool { permesso == "dato" && (stile == "banner" || stile == "avviso") }
    }

    enum Esito: Equatable { case manda(Avviso), vecchio, illeggibile, ancoraInScrittura }

    static let etaMassima: TimeInterval = 30

    static let attesaScrittura: TimeInterval = 2

    static func cartellaVera() -> URL {
        FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent(".sbk-data/system/avvisi", isDirectory: true)
    }


    static func scritto(_ quando: Any?, file: Date) -> Date {
        if let n = quando as? NSNumber { return Date(timeIntervalSince1970: n.doubleValue) }
        guard let s = quando as? String, !s.isEmpty else { return file }
        let iso = ISO8601DateFormatter()
        iso.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let d = iso.date(from: s) { return d }
        iso.formatOptions = [.withInternetDateTime]
        if let d = iso.date(from: s) { return d }
        let locale = DateFormatter()
        locale.locale = Locale(identifier: "en_US_POSIX")
        locale.dateFormat = "yyyy-MM-dd'T'HH:mm:ss"
        return locale.date(from: String(s.prefix(19))) ?? file
    }


    static func esito(dati: Data?, modificato: Date, adesso: Date) -> Esito {
        guard let dati, let j = try? JSONSerialization.jsonObject(with: dati) as? [String: Any],
              let titolo = (j["titolo"] as? String)?.trimmingCharacters(in: .whitespacesAndNewlines), !titolo.isEmpty
        else {
            return adesso.timeIntervalSince(modificato) < attesaScrittura ? .ancoraInScrittura : .illeggibile
        }
        if adesso.timeIntervalSince(scritto(j["quando"], file: modificato)) > etaMassima { return .vecchio }
        var a = Avviso(da: (j["da"] as? String) ?? "", titolo: titolo, testo: (j["testo"] as? String) ?? "",
                       suono: (j["suono"] as? Bool) ?? false,
                       sottotitolo: ((j["sottotitolo"] as? String) ?? "").trimmingCharacters(in: .whitespacesAndNewlines))

        let gruppo = (j["gruppo"] as? String) ?? ""
        a.gruppo = gruppi.contains(gruppo) ? gruppo : ""
        a.chiave = (j["chiave"] as? String) ?? ""
        a.apri = (j["apri"] as? String) ?? ""
        if let e = j["en"] as? [String: Any] {
            let t = (e["titolo"] as? String) ?? ""
            let x = (e["testo"] as? String) ?? ""
            if !t.isEmpty || !x.isEmpty {
                a.en = .init(titolo: t, testo: x, sottotitolo: (e["sottotitolo"] as? String) ?? "")
            }
        }
        return .manda(a)
    }



    private(set) static var nonPartiti: Set<String> = []

    static let suffissoPreso = ".consegna"











    static func svuota(_ base: URL, adesso: Date = Date(), permesso: () async -> Bool,
                       manda: (Avviso, String) async -> Bool) async -> Bool {
        let fm = FileManager.default
        let coda = base.appendingPathComponent("coda", isDirectory: true)
        guard let voci = try? fm.contentsOfDirectory(at: coda, includingPropertiesForKeys: [.contentModificationDateKey])
        else { return false }
        var ripassa = false

        var puoPartire: Bool?

        for f in voci where f.lastPathComponent.hasPrefix(".") && f.lastPathComponent.hasSuffix(suffissoPreso) {
            let modificato = (try? f.resourceValues(forKeys: [.contentModificationDateKey]))?.contentModificationDate ?? adesso
            if adesso.timeIntervalSince(modificato) > etaMassima { try? fm.removeItem(at: f) }
        }
        for f in voci.sorted(by: { $0.lastPathComponent < $1.lastPathComponent })
        where f.pathExtension == "json" && !f.lastPathComponent.hasPrefix(".") {
            let nome = f.deletingPathExtension().lastPathComponent
            let modificato = (try? f.resourceValues(forKeys: [.contentModificationDateKey]))?.contentModificationDate ?? adesso
            let cosa = esito(dati: try? Data(contentsOf: f), modificato: modificato, adesso: adesso)
            if case .manda = cosa, nonPartiti.contains(nome) { continue }
            switch cosa {
            case .manda(let a):
                if puoPartire == nil { puoPartire = await permesso() }

                guard puoPartire == true else {
                    nonPartiti.insert(nome)
                    continue
                }
                let preso = coda.appendingPathComponent(".\(f.lastPathComponent)\(suffissoPreso)")
                try? fm.removeItem(at: preso)

                guard (try? fm.moveItem(at: f, to: preso)) != nil else { continue }
                if await manda(a, nome) {
                    try? fm.removeItem(at: preso)
                } else {
                    try? fm.moveItem(at: preso, to: f)
                    nonPartiti.insert(nome)
                }
            case .vecchio:
                try? fm.removeItem(at: f)
                nonPartiti.remove(nome)
            case .illeggibile:
                let scartati = base.appendingPathComponent("scartati", isDirectory: true)
                try? fm.createDirectory(at: scartati, withIntermediateDirectories: true)
                let dove = scartati.appendingPathComponent(f.lastPathComponent)
                try? fm.removeItem(at: dove)
                if (try? fm.moveItem(at: f, to: dove)) == nil { try? fm.removeItem(at: f) }
            case .ancoraInScrittura:
                ripassa = true
            }
        }
        return ripassa
    }



    static let nomeSegno = "secondbrain-consegna"



    static var intervalloStato: TimeInterval = 60
    static let slittamentoStato = 15

    private static var base: URL?
    private static var versione = "?"
    private static var sorgente: DispatchSourceFileSystemObject?

    private(set) static var inodeGuardato: UInt64?
    private static var orologio: DispatchSourceTimer?
    private static var mandaAvviso: ((Avviso, String) async -> Bool)?

    private static var statoAvvisi: (() async -> Stato)?

    private(set) static var statoScritto: Stato?
    private static var inCorso = false
    private static var ancora = false



    static func testoSegno(versione: String, pid: Int32, stato: Stato, adesso: Date = Date()) -> String {
        let ora = ISO8601DateFormatter()
        ora.timeZone = .current
        ora.formatOptions = [.withInternetDateTime]
        let dati: [String: Any] = ["versione": versione, "pid": Int(pid), "permesso": stato.permesso,
                                   "stile": stato.stile, "consegna": stato.consegna,
                                   "aggiornato": ora.string(from: adesso)]
        guard let d = try? JSONSerialization.data(withJSONObject: dati, options: [.sortedKeys]),
              let s = String(data: d, encoding: .utf8) else { return versione + "\n" }
        return s + "\n"
    }


    @discardableResult
    static func registraStato(_ stato: Stato) -> Bool {
        guard let base else { return false }
        let segno = base.appendingPathComponent(nomeSegno)
        guard stato != statoScritto || !FileManager.default.fileExists(atPath: segno.path) else { return false }
        try? FileManager.default.createDirectory(at: base, withIntermediateDirectories: true)
        let testo = testoSegno(versione: versione, pid: ProcessInfo.processInfo.processIdentifier, stato: stato)
        guard (try? testo.write(to: segno, atomically: true, encoding: .utf8)) != nil else { return false }
        statoScritto = stato
        return true
    }



    static func aggiornaStato() async {
        guard base != nil, let statoAvvisi else { return }
        controllaCartella()
        registraStato(await statoAvvisi())
    }




    static func controllaCartella() {
        guard let base else { return }
        let coda = base.appendingPathComponent("coda", isDirectory: true)
        let oggi = (try? FileManager.default.attributesOfItem(atPath: coda.path))?[.systemFileNumber] as? NSNumber
        if sorgente != nil, let oggi, oggi.uint64Value == inodeGuardato { return }
        guarda(coda)
    }

    private static func guarda(_ coda: URL) {
        sorgente?.cancel()
        sorgente = nil
        inodeGuardato = nil
        try? FileManager.default.createDirectory(at: coda, withIntermediateDirectories: true)
        let fd = open(coda.path, O_EVTONLY)
        guard fd >= 0 else { return }
        var info = stat()
        if fstat(fd, &info) == 0 { inodeGuardato = UInt64(info.st_ino) }

        let s = DispatchSource.makeFileSystemObjectSource(fileDescriptor: fd, eventMask: [.write, .delete, .rename, .revoke],
                                                          queue: .main)
        s.setEventHandler {
            Task { @MainActor in
                CodaAvvisi.controllaCartella()
                await CodaAvvisi.passa()
            }
        }
        s.setCancelHandler { close(fd) }
        s.resume()
        sorgente = s
    }




    static func avvia(in base: URL, versione: String, stato: @escaping () async -> Stato,
                      manda: @escaping (Avviso, String) async -> Bool) {
        self.base = base
        self.versione = versione
        statoScritto = nil
        mandaAvviso = manda
        statoAvvisi = stato
        guarda(base.appendingPathComponent("coda", isDirectory: true))
        orologio?.cancel()
        let t = DispatchSource.makeTimerSource(queue: .main)
        t.schedule(deadline: .now() + intervalloStato, repeating: intervalloStato, leeway: .seconds(slittamentoStato))
        t.setEventHandler { Task { @MainActor in await CodaAvvisi.aggiornaStato() } }
        t.resume()
        orologio = t
        Task { @MainActor in
            await CodaAvvisi.aggiornaStato()
            await CodaAvvisi.passa()
        }
    }



    static func avvia(in base: URL, versione: String, permesso: @escaping () async -> Bool,
                      manda: @escaping (Avviso, String) async -> Bool) {
        avvia(in: base, versione: versione, stato: {
            await permesso() ? Stato(permesso: "dato", stile: "banner") : Stato(permesso: "negato", stile: "")
        }, manda: manda)
    }


    static func ferma() {
        sorgente?.cancel()
        sorgente = nil
        orologio?.cancel()
        orologio = nil
        if let base { try? FileManager.default.removeItem(at: base.appendingPathComponent(nomeSegno)) }
        base = nil
        statoScritto = nil
    }

    static func passa() async {
        guard let base, let mandaAvviso, let statoAvvisi else { return }
        if inCorso {
            ancora = true
            return
        }
        inCorso = true


        let permesso: () async -> Bool = {
            let s = await statoAvvisi()
            CodaAvvisi.registraStato(s)
            return s.consegna
        }
        var ripassa = await svuota(base, permesso: permesso, manda: mandaAvviso)
        while ancora {
            ancora = false
            ripassa = await svuota(base, permesso: permesso, manda: mandaAvviso) || ripassa
        }
        inCorso = false
        if ripassa {
            DispatchQueue.main.asyncAfter(deadline: .now() + 2.5) { Task { @MainActor in await CodaAvvisi.passa() } }
        }
    }
}

