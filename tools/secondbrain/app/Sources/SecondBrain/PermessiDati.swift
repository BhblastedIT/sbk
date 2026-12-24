import AppKit
import AVFoundation
import Foundation













private extension KeyedDecodingContainer {
    func lieve<T: Decodable>(_ tipo: T.Type, _ chiave: Key) -> T? {
        (try? decodeIfPresent(tipo, forKey: chiave)) ?? nil
    }


    func elencoLieve<T: Decodable>(_ tipo: T.Type, _ chiave: Key) -> [T] {
        (lieve([Lieve<T>].self, chiave) ?? []).compactMap(\.valore)
    }
}



struct PannelloPermesso: Decodable, Equatable {
    let url: String
    let url_seconda: String?
    let url_ripiego: String?
    let nome_pulsante: String
    let percorso: String
    let piu: String?
    let certezza: String?

    private enum K: String, CodingKey { case url, url_seconda, url_ripiego, nome_pulsante, percorso, piu, certezza }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: K.self)
        url = try c.decode(String.self, forKey: .url)
        url_seconda = c.lieve(String.self, .url_seconda)
        url_ripiego = c.lieve(String.self, .url_ripiego)
        nome_pulsante = c.lieve(String.self, .nome_pulsante) ?? ""
        percorso = c.lieve(String.self, .percorso) ?? ""
        piu = c.lieve(String.self, .piu).flatMap { $0.isEmpty ? nil : $0 }
        certezza = c.lieve(String.self, .certezza)
    }


    var indirizzi: [URL] {
        [url, url_seconda, url_ripiego].compactMap { $0 }.filter { !$0.isEmpty }.compactMap(URL.init(string:))
    }
}


struct VocePermessoGuidato: Decodable, Identifiable, Equatable {
    let id: String
    let gruppo: String
    let nome: String
    let serve: String
    let se_manca: String
    let stato: String
    let stato_testo: String
    let serve_qui: Bool
    let conta: Bool
    let scelta_tua: Bool
    let scelta_quando: String?
    let da_riaprire: Bool
    let eta_s: Int?
    let dato_il: String?
    let ordine: Int
    let nota: String?
    let testo_attivo: String?
    let pannello: PannelloPermesso?

    let percorso: String?


    let quando: String?
    let data: String
    let ora: String


    let titolo_guida: String?

    private enum K: String, CodingKey {
        case id, gruppo, nome, serve, se_manca, stato, stato_testo, serve_qui, conta, scelta_tua, scelta_quando
        case da_riaprire, eta_s, dato_il, ordine, nota, testo_attivo, pannello, percorso
        case quando, data, ora, titolo_guida
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: K.self)
        id = try c.decode(String.self, forKey: .id)
        gruppo = c.lieve(String.self, .gruppo) ?? ""
        nome = c.lieve(String.self, .nome) ?? id
        serve = c.lieve(String.self, .serve) ?? ""
        se_manca = c.lieve(String.self, .se_manca) ?? ""
        stato = c.lieve(String.self, .stato) ?? ""
        stato_testo = c.lieve(String.self, .stato_testo) ?? ""
        serve_qui = c.lieve(Bool.self, .serve_qui) ?? false
        conta = c.lieve(Bool.self, .conta) ?? false
        scelta_tua = c.lieve(Bool.self, .scelta_tua) ?? false
        scelta_quando = c.lieve(String.self, .scelta_quando)
        da_riaprire = c.lieve(Bool.self, .da_riaprire) ?? false
        eta_s = c.lieve(Int.self, .eta_s)
        dato_il = c.lieve(String.self, .dato_il)
        ordine = c.lieve(Int.self, .ordine) ?? 50
        nota = c.lieve(String.self, .nota).flatMap { $0.isEmpty ? nil : $0 }
        testo_attivo = c.lieve(String.self, .testo_attivo).flatMap { $0.isEmpty ? nil : $0 }
        pannello = c.lieve(PannelloPermesso.self, .pannello)
        percorso = c.lieve(String.self, .percorso).flatMap { $0.isEmpty ? nil : $0 }
        quando = c.lieve(String.self, .quando)
        data = c.lieve(String.self, .data) ?? ""
        ora = c.lieve(String.self, .ora) ?? ""
        titolo_guida = c.lieve(String.self, .titolo_guida).flatMap { $0.isEmpty ? nil : $0 }
    }



    var eta: String? {
        let quando = (eta_s ?? 0) >= 86_400 || ora.isEmpty ? data : ora
        return quando.isEmpty ? nil : quando
    }


    var dove: String? { pannello?.percorso.isEmpty == false ? pannello?.percorso : percorso }

    var saltata: Bool { scelta_quando != nil }
}

extension VocePermessoGuidato {

    var microfonoMaiChiesto: Bool { id == "microfono" && gruppo == "app" && stato == "da-dare" }
}


struct SchedaAppPermessi: Decodable, Identifiable, Equatable {
    let id: String
    let nome: String
    let quando: String?
    let eta_s: Int?
    let vecchia: Bool

    let data: String
    let ora: String
    let misurata: Bool

    let si_rimisura: String
    let richiesta_aperta: Bool
    let mancano: Int
    let nessun_permesso: Bool
    let voci: [VocePermessoGuidato]


    let stato_testo: String


    let su_richiesta: Bool?

    private enum K: String, CodingKey {
        case id, nome, quando, eta_s, vecchia, data, ora, misurata, si_rimisura, richiesta_aperta, mancano
        case nessun_permesso, voci, stato_testo, su_richiesta
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: K.self)
        id = try c.decode(String.self, forKey: .id)
        nome = c.lieve(String.self, .nome) ?? id
        quando = c.lieve(String.self, .quando)
        eta_s = c.lieve(Int.self, .eta_s)
        vecchia = c.lieve(Bool.self, .vecchia) ?? false
        data = c.lieve(String.self, .data) ?? ""
        ora = c.lieve(String.self, .ora) ?? ""
        misurata = c.lieve(Bool.self, .misurata) ?? false
        si_rimisura = c.lieve(String.self, .si_rimisura) ?? ""
        richiesta_aperta = c.lieve(Bool.self, .richiesta_aperta) ?? false
        mancano = c.lieve(Int.self, .mancano) ?? 0
        nessun_permesso = c.lieve(Bool.self, .nessun_permesso) ?? false
        voci = c.elencoLieve(VocePermessoGuidato.self, .voci)
        stato_testo = c.lieve(String.self, .stato_testo) ?? ""
        su_richiesta = c.lieve(Bool.self, .su_richiesta)
    }




    var siMisuraDaFuori: Bool { si_rimisura != "da-" + NomeApp.siglaRipiego.lowercased() }




    var rimisuraSuRichiesta: Bool { si_rimisura != "mai" && (su_richiesta ?? true) }
}


struct ProssimoPermesso: Decodable, Equatable {
    let app: String
    let voce: String
    let posizione: Int
    let di: Int
}


struct RispostaPermessi: Decodable, Equatable {
    let ok: Bool
    let versione: Int
    let ora: String?
    let mancano: Int
    let fatti_oggi: Int
    let prossimo: ProssimoPermesso?
    let app: [SchedaAppPermessi]
    let parole: [String: String]


    let da_controllare: [String]?

    private enum K: String, CodingKey { case ok, versione, ora, mancano, fatti_oggi, prossimo, app, parole, da_controllare }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: K.self)
        ok = c.lieve(Bool.self, .ok) ?? false
        versione = c.lieve(Int.self, .versione) ?? 0
        ora = c.lieve(String.self, .ora)
        mancano = c.lieve(Int.self, .mancano) ?? 0
        fatti_oggi = c.lieve(Int.self, .fatti_oggi) ?? 0
        prossimo = c.lieve(ProssimoPermesso.self, .prossimo)
        app = c.elencoLieve(SchedaAppPermessi.self, .app)
        parole = c.lieve([String: String].self, .parole) ?? [:]
        da_controllare = c.lieve([String].self, .da_controllare)
    }




    var nonControllate: [SchedaAppPermessi] {
        if let ids = da_controllare { return app.filter { ids.contains($0.id) } }
        return app.filter { !$0.misurata && !$0.nessun_permesso }
    }




    var parolaNonControllata: String {
        p("stato_app_da_controllare") ?? p("non_controllata") ?? p("da_controllare")
            ?? L.l("non ancora controllata", "not checked yet")
    }




    func fraseNonControllate(_ s: [SchedaAppPermessi]) -> String {
        let nomi = s.map(\.nome).joined(separator: ", ")
        if let f = p("verdetto_da_controllare", ["app": nomi]) { return f }
        if let parola = p("stato_app_da_controllare") {
            return "\(nomi) \(parola.prefix(1).lowercased() + parola.dropFirst())."
        }

        if s.count > 1 { return L.l("\(nomi) non ancora controllate.", "\(nomi) not checked yet.") }
        let parola = parolaNonControllata
        return "\(nomi) \(parola.prefix(1).lowercased() + parola.dropFirst())."
    }


    static func leggi(_ dati: Data) -> RispostaPermessi? {
        guard let r = try? JSONDecoder().decode(RispostaPermessi.self, from: dati), r.ok, r.versione >= 2 else { return nil }
        return r
    }


    func p(_ chiave: String, _ campi: [String: String] = [:]) -> String? {
        guard var t = parole[chiave], !t.isEmpty else { return nil }
        for (k, v) in campi { t = t.replacingOccurrences(of: "{\(k)}", with: v) }
        return t
    }

    func scheda(_ id: String) -> SchedaAppPermessi? { app.first { $0.id == id } }

    func voce(_ app: String, _ voce: String) -> VocePermessoGuidato? {
        scheda(app)?.voci.first { $0.id == voce }
    }
}



enum FaseGuida: Equatable {
    case normale
    case aspetto(app: String, voce: String, tornato: Bool)
    case esito(app: String, voce: String, testo: String)
    case ancoraSpento(app: String, voce: String)
}


@MainActor
@Observable
final class GuidaPermessi {

    var risposta: RispostaPermessi?

    var nonDisponibile = false

    var errore: String?
    var fase: FaseGuida = .normale

    var inCorso = false

    var elencoAperto = false

    var fisso = false

    var richiestaDal: Date?



    func avanza(dopoMisura: Bool) {
        guard let r = risposta else { return }
        switch fase {
        case .aspetto(let a, let v, let tornato):
            guard let voce = r.voce(a, v) else { fase = .normale; return }
            if !voce.conta {
                fase = .esito(app: a, voce: v, testo: Self.testoEsito(voce, scheda: r.scheda(a), r))
            } else if r.scheda(a)?.siMisuraDaFuori == true {
                fase = .aspetto(app: a, voce: v, tornato: tornato || dopoMisura)
            } else if dopoMisura {
                fase = .ancoraSpento(app: a, voce: v)
            }
        case .ancoraSpento(let a, let v):
            guard let voce = r.voce(a, v) else { fase = .normale; return }
            if !voce.conta { fase = .esito(app: a, voce: v, testo: Self.testoEsito(voce, scheda: r.scheda(a), r)) }
        default:
            break
        }
    }


    static func testoEsito(_ v: VocePermessoGuidato, scheda: SchedaAppPermessi?, _ r: RispostaPermessi) -> String {
        if v.da_riaprire, let t = r.p("vale_dopo_riaprire", ["app": scheda?.nome ?? ""]) { return t }
        return v.testo_attivo ?? v.stato_testo
    }
}



extension Store {


    func statiPermessiDellApp() async -> (avvisi: String, microfono: String) {
        if modoIstantanea {
            let env = ProcessInfo.processInfo.environment
            return (env["SB_PERMESSO_AVVISI"] ?? "dato", env["SB_PERMESSO_MICROFONO"] ?? "dato")
        }
        await aggiornaPermesso()
        let avvisi = switch permessoAvvisi {
        case .dato: "dato"
        case .daChiedere: "da-dare"
        case .negato: "negato"
        case .nonDisponibile: "non-misurabile"
        }
        let microfono = switch AVCaptureDevice.authorizationStatus(for: .audio) {
        case .authorized: "dato"
        case .notDetermined: "da-dare"
        default: "negato"
        }
        return (avvisi, microfono)
    }




    func caricaPermessiGuida(rimisura: Bool = false, solo: [String] = [], azione: [String] = []) async {
        let g = guidaPermessi
        if g.fisso { return }
        if modoIstantanea {
            if g.risposta == nil { g.nonDisponibile = true }
            return
        }




        if g.inCorso {
            if azione.isEmpty && !rimisura { return }
            while g.inCorso { try? await Task.sleep(for: .milliseconds(200)) }
        }
        g.inCorso = true
        defer { g.inCorso = false }
        let (avvisi, microfono) = await statiPermessiDellApp()
        var argomenti = ["permessi"] + azione
        if rimisura {
            argomenti.append("--rimisura")
            if !solo.isEmpty { argomenti += ["--solo", solo.joined(separator: ",")] }
        }
        argomenti += ["--avvisi", avvisi, "--microfono", microfono]
        let r = await motore.chiedi(argomenti, scadenza: 90)
        g.inCorso = false
        if let nuova = RispostaPermessi.leggi(r.dati) {
            g.risposta = nuova
            g.nonDisponibile = false
            g.errore = nil
            g.avanza(dopoMisura: rimisura)
        } else if g.risposta == nil {

            g.nonDisponibile = true
        } else {
            struct Caduto: Decodable { let errore: String? }
            g.errore = (try? JSONDecoder().decode(Caduto.self, from: r.dati))?.errore
                ?? g.risposta?.p("errore_strumento")
        }
    }



    func rimisuraPermessi() async {
        let g = guidaPermessi
        if g.fisso || modoIstantanea { return await caricaPermessiGuida() }

        if let r = g.risposta, let p = r.prossimo, r.scheda(p.app)?.siMisuraDaFuori == true,
           r.scheda(p.app)?.rimisuraSuRichiesta == true {
            g.richiestaDal = Date()
            await caricaPermessiGuida(rimisura: true, azione: ["richiedi", p.app, p.voce])
        } else {
            await caricaPermessiGuida(rimisura: true)
        }
    }






    func permettiMicrofono() async {
        guard !modoIstantanea, AVCaptureDevice.authorizationStatus(for: .audio) == .notDetermined else { return }
        _ = await AVCaptureDevice.requestAccess(for: .audio)
    }



    func apriPannelloPermesso(app: SchedaAppPermessi, voce: VocePermessoGuidato) {
        let g = guidaPermessi
        if voce.conta { g.fase = .aspetto(app: app.id, voce: voce.id, tornato: false) }
        guard !modoIstantanea, let p = voce.pannello else { return }
        _ = p.indirizzi.first { NSWorkspace.shared.open($0) }

        if app.siMisuraDaFuori, app.rimisuraSuRichiesta {
            g.richiestaDal = Date()
            Task { await caricaPermessiGuida(azione: ["richiedi", app.id, voce.id]) }
        }
    }



    func ricontrollaPermesso(app: SchedaAppPermessi, voce: VocePermessoGuidato) async {
        let g = guidaPermessi
        if case .normale = g.fase { g.fase = .aspetto(app: app.id, voce: voce.id, tornato: false) }
        if app.siMisuraDaFuori {


            if app.rimisuraSuRichiesta { g.richiestaDal = Date() }
            await caricaPermessiGuida(azione: app.rimisuraSuRichiesta ? ["richiedi", app.id, voce.id] : [])
            g.avanza(dopoMisura: true)
        } else if voce.gruppo == "app" {
            await caricaPermessiGuida()
            g.avanza(dopoMisura: true)
        } else {
            await caricaPermessiGuida(rimisura: true, solo: [voce.id])
        }
    }


    func saltaPermesso(app: String, voce: String, rimetti: Bool = false) async {
        guard !modoIstantanea else { return }
        if case .aspetto(let a, let v, _) = guidaPermessi.fase, a == app, v == voce { guidaPermessi.fase = .normale }
        if case .ancoraSpento(let a, let v) = guidaPermessi.fase, a == app, v == voce { guidaPermessi.fase = .normale }
        await caricaPermessiGuida(azione: [rimetti ? "rimetti" : "salta", app, voce])
    }


    var permessiCheMancano: Int {
        guidaPermessi.risposta?.mancano ?? strumenti?.permessi?.mancano ?? 0
    }



    var permessiDaControllare: [SchedaAppPermessi] {
        guidaPermessi.risposta?.nonControllate ?? []
    }
}
