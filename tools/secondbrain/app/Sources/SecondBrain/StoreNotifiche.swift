import AppKit











struct NotificaMotore: Codable, Hashable {
    let id: String
    let chiave: String
    let impronta: String
    let tipo: String
    let gruppo: String
    let interruttore: String
    let titolo: String
    let sottotitolo: String?
    let corpo: String
    let azione: Azione?
    let oggetto: Oggetto?
    let togli: [String]?
    let origine: String?

    enum CodingKeys: String, CodingKey {
        case id, chiave, impronta, tipo, gruppo, interruttore, titolo, sottotitolo, corpo, azione, oggetto, togli, origine
    }


    var valida: Bool { !id.isEmpty && !chiave.isEmpty && !titolo.isEmpty }
}


extension NotificaMotore {



    init(from decoder: Decoder) throws {
        let c = try? decoder.container(keyedBy: CodingKeys.self)
        func testo(_ k: CodingKeys) -> String { ((try? c?.decodeIfPresent(String.self, forKey: k)) ?? nil) ?? "" }
        id = testo(.id)
        chiave = testo(.chiave)
        impronta = testo(.impronta)
        tipo = testo(.tipo)
        gruppo = testo(.gruppo)
        interruttore = testo(.interruttore)
        titolo = testo(.titolo)
        sottotitolo = (try? c?.decodeIfPresent(String.self, forKey: .sottotitolo)) ?? nil
        corpo = testo(.corpo)
        azione = (try? c?.decodeIfPresent(Azione.self, forKey: .azione)) ?? nil
        oggetto = (try? c?.decodeIfPresent(Oggetto.self, forKey: .oggetto)) ?? nil
        togli = (try? c?.decodeIfPresent([String].self, forKey: .togli)) ?? nil
        origine = (try? c?.decodeIfPresent(String.self, forKey: .origine)) ?? nil
    }
}


struct RigaModifiche: Codable, Hashable {
    let versione: String
    let data: String
    let conto: Int
    let ultima: String?


    var frase: String? = nil
    var recente: Bool? = nil



    static let chiaveVersioneVista = "modificheVersioneVista"
}

extension Store {




    func consegnaNotificheDelMotore(_ stato: Stato) {

        guard !modoIstantanea, let campo = stato.notifiche else { return }

        Avvisi.dalMotore = campo.valore != nil
        consegnaVoci(campo.valore)
    }






    func consegnaNotificheDelRun(_ campo: CampoLieve<[NotificaMotore]>?) {
        guard !modoIstantanea, let voci = campo?.valore else { return }
        Avvisi.dalMotore = true
        consegnaVoci(voci)
    }

    private func consegnaVoci(_ lette: [NotificaMotore]?) {

        if Avvisi.apriCosa == nil {
            Avvisi.apriCosa = { [weak self] azione, oggetto in self?.apriDaNotifica(azione: azione, oggetto: oggetto) }
        }
        let voci = (lette ?? []).filter(\.valida)
        guard !voci.isEmpty else {
            Avvisi.primaLetturaFatta = true
            return
        }
        let prima = !Avvisi.primaLetturaFatta
        Avvisi.primaLetturaFatta = true

        let nuove = voci.filter { !Avvisi.inViaggio.contains($0.chiave + "|" + $0.impronta) }
        guard !nuove.isEmpty else { return }
        for v in nuove { Avvisi.inViaggio.insert(v.chiave + "|" + v.impronta) }
        let motore = self.motore
        let compito = Task { @MainActor () -> Void in
            var dette: [[String: String]] = []
            for v in nuove {



                var esito = "prima-lettura"
                if !prima {
                    if Avvisi.acceso(v.interruttore) {
                        let partita: Bool
                        if let finta = Avvisi.mandaDiProva { partita = await finta(v) } else { partita = await Avvisi.manda(v) }
                        esito = partita ? "mandata" : "non-uscita"
                    } else {
                        esito = "spenta"
                    }
                }
                var d = ["chiave": v.chiave, "impronta": v.impronta, "tipo": v.tipo, "gruppo": v.gruppo,
                         "titolo": v.titolo, "sottotitolo": v.sottotitolo ?? "", "corpo": v.corpo, "esito": esito]

                if v.origine == "avvisi" { d["avviso"] = v.chiave }
                dette.append(d)
            }
            if let dati = try? JSONSerialization.data(withJSONObject: dette),
               let testo = String(data: dati, encoding: .utf8) {
                if let finto = Avvisi.segnaDiProva { await finto(testo) } else {
                    _ = await motore.chiedi(["notifiche", "dette", testo], scadenza: 20)
                }
            }
        }
        for v in nuove where v.tipo == "fine_run" {
            if let rid = v.azione?.arg { Avvisi.consegneFine[rid] = compito }
        }
    }



    func provaNotificheDelRun() async -> [(String, Bool)] {
        var esiti: [(String, Bool)] = []
        let voce = { (id: String, chiave: String, tipo: String, extra: String) in
            #"{"id": "\#(id)", "chiave": "\#(chiave)", "impronta": "i", "tipo": "\#(tipo)", "gruppo": "run", "interruttore": "x5-acceso", "titolo": "T \#(chiave)", "sottotitolo": "", "corpo": "C", "togli": [], "origine": "run"\#(extra)}"#
        }
        let voci = [
            voce("run-r7", "run-r7-fase-scarico", "fase_chiusa", #", "azione": {"tipo": "apri_run", "arg": "r7", "etichetta": ""}"#),
            voce("run-r7", "run-r7-meta", "meta_run", ""),

            voce("run-r7-fermi", "run-r7-fermi", "step_fermi", #", "azione": {"tipo": "apri_run", "arg": "r7"}"#),
            #"{"id": "run-r7", "chiave": "senza-titolo", "impronta": "i"}"#,
            "null",
        ]
        let json = #"{"ok": true, "run": null, "avanzamento": null, "notifiche": [\#(voci.joined(separator: ", "))]}"#
        guard let esito = try? JSONDecoder().decode(Esito.self, from: Data(json.utf8)) else {
            return [(L.l("notifiche del run: il verbo `run` col campo `notifiche` si legge", "run notifications: the run verb with the notifications field can be read"), false)]
        }
        let lette = esito.notifiche?.valore ?? []
        esiti.append((L.l("notifiche del run: una voce storta non fa cadere il campo (5 lette, 3 da mandare)", "run notifications: a broken item does not make the field fall (5 read, 3 to send)"),
                      lette.count == 5 && lette.filter(\.valida).count == 3))
        esiti.append((L.l("notifiche del run: un'azione che non si legge resta vuota, la voce resta", "run notifications: an action that can't be read stays empty, the item stays"),
                      lette.first { $0.chiave == "run-r7-fermi" }.map { $0.azione == nil } == true))

        let primaMotore = Avvisi.dalMotore, primaLettura = Avvisi.primaLetturaFatta, primaViaggio = Avvisi.inViaggio
        let primaIstantanea = modoIstantanea
        final class Visti: @unchecked Sendable { var mandate: [String] = []; var segnate: [String] = [] }
        let visti = Visti()
        Avvisi.mandaDiProva = { v in visti.mandate.append(v.chiave); return true }
        Avvisi.segnaDiProva = { testo in visti.segnate.append(testo) }
        defer {
            Avvisi.mandaDiProva = nil
            Avvisi.segnaDiProva = nil
            Avvisi.dalMotore = primaMotore
            Avvisi.primaLetturaFatta = primaLettura
            Avvisi.inViaggio = primaViaggio
            modoIstantanea = primaIstantanea
        }
        modoIstantanea = false
        Avvisi.dalMotore = false
        Avvisi.inViaggio = []

        Avvisi.primaLetturaFatta = false
        esitoDelRun(esito, id: "r7")
        try? await Task.sleep(for: .milliseconds(300))
        esiti.append((L.l("notifiche del run: alla prima lettura si segnano dette e non partono", "run notifications: on the first read they are marked as told and do not start"),
                      visti.mandate.isEmpty && visti.segnate.count == 1))
        Avvisi.inViaggio = []
        visti.segnate = []

        esitoDelRun(esito, id: "r7")
        try? await Task.sleep(for: .milliseconds(300))
        esiti.append((L.l("notifiche del run: a finestra coperta fase, metà e step partono dal verbo `run`", "run notifications: with the window covered, phase, half and step start from the run verb"),
                      visti.mandate.sorted() == ["run-r7-fase-scarico", "run-r7-fermi", "run-r7-meta"]))
        esiti.append((L.l("notifiche del run: segnate dette al motore, una volta", "run notifications: marked as told to the engine, once"), visti.segnate.count == 1))
        esiti.append((L.l("notifiche del run: con il campo le strade di prima tacciono", "run notifications: with the field the earlier paths stay quiet"), Avvisi.dalMotore))

        esitoDelRun(esito, id: "r7")
        try? await Task.sleep(for: .milliseconds(200))
        esiti.append((L.l("notifiche del run: due letture ravvicinate non la rimandano", "run notifications: two close reads do not send it again"), visti.mandate.count == 3))

        let storto = try? JSONDecoder().decode(Esito.self, from: Data(#"{"ok": true, "notifiche": "x"}"#.utf8))
        Avvisi.dalMotore = false
        esitoDelRun(storto ?? esito, id: "r7")
        esiti.append((L.l("notifiche del run: un campo illeggibile non accende la strada del motore", "run notifications: an unreadable field does not turn on the engine path"),
                      storto != nil && Avvisi.dalMotore == false))
        if var s = stato {
            s.notifiche = CampoLieve(nil)
            Avvisi.dalMotore = true
            consegnaNotificheDelMotore(s)
            esiti.append((L.l("notifiche dello stato: un campo illeggibile lascia accese le strade di prima", "state notifications: an unreadable field leaves the earlier paths on"), Avvisi.dalMotore == false))
        }
        return esiti
    }



    func apriDaNotifica(azione: Azione?, oggetto: Oggetto?) {
        NSApp.activate()
        if let azione, Avvisi.azioniCheAprono.contains(azione.tipo) {
            esegui(azione, oggetto: oggetto)
        } else if let oggetto {
            apri(oggetto)
        } else {
            vaiA(.generale)
        }
    }
}
