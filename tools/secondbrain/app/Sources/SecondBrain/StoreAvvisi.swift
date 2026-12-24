import SwiftUI














extension Store {



    func registro(_ stato: Stato?) -> AvvisiRegistro? { stato?.avvisi?.valore }


    func avvisiAperti(_ stato: Stato) -> [VoceAvviso] {
        registro(stato)?.tutte.filter { $0.aperta && $0.sta("generale") } ?? []
    }


    func avvisiNascosti(_ stato: Stato) -> [VoceAvviso] {
        registro(stato)?.tutte.filter(\.nascosta) ?? []
    }


    func avvisiDelSegnoDalRegistro(_ stato: Stato) -> [VoceAvviso] {
        registro(stato)?.tutte.filter { $0.aperta && $0.sta("pillola") } ?? []
    }



    func contoOverview(_ stato: Stato?) -> Int? {
        guard let stato, registro(stato) != nil else { return nil }
        return stato.avvisi_conti?.valore?.generale ?? avvisiAperti(stato).count
    }


    func contoSezioneDalRegistro(_ sezione: Sezione, _ stato: Stato?) -> Int? {
        guard let stato, registro(stato) != nil else { return nil }
        return stato.avvisi_conti?.valore?.per_sezione?[sezione.rawValue] ?? 0
    }


    static var overviewInBarra: Bool { !Sezione.nonAncoraInBarra.contains(.generale) }



    static func parolaAvvisi(_ chiave: String, _ valori: [String: String] = [:]) -> String {
        var t = ParoleCornice.frase("generale", chiave) ?? ParoleCornice.frase("avvisi", chiave) ?? ""
        for (k, v) in valori { t = t.replacingOccurrences(of: "{\(k)}", with: v) }
        return t
    }




    func nascondiAvviso(_ id: String) async {
        await gestoAvviso(id, gesto: "nascondi", seNo: "nascondi_non_riuscito")
    }


    func mostraAvviso(_ id: String) async {
        await gestoAvviso(id, gesto: "mostra", seNo: "mostra_non_riuscito")
    }

    private struct EsitoGesto: Decodable { let ok: Bool }

    private func gestoAvviso(_ id: String, gesto: String, seNo: String) async {

        guard !modoIstantanea, !avvisiInGesto.contains(id) else { return }
        avvisiInGesto.insert(id)
        defer { avvisiInGesto.remove(id) }
        let r: Motore.Risposta
        switch gesto {
        case "nascondi": r = await motore.chiedi(["avvisi", "nascondi", id])
        default: r = await motore.chiedi(["avvisi", "mostra", id])
        }
        let riga = String(data: r.dati, encoding: .utf8)?.split(separator: "\n").last { $0.hasPrefix("{") }
        let ok = riga.flatMap { try? JSONDecoder().decode(EsitoGesto.self, from: Data($0.utf8)) }?.ok ?? false
        if !ok {
            let frase = Store.parolaAvvisi(seNo)
            if !frase.isEmpty { avviso = frase }
        }
        await aggiorna()
    }














    func apri(_ oggetto: Oggetto, filtro: String? = nil) {
        for apre in RegistroSezioni.apriPrima where apre(self, oggetto, filtro) { return }
        switch oggetto.tipo {
        case "run": apriRun(oggetto.id.isEmpty ? nil : oggetto.id)
        case "strumenti", "regola_mac":




            let scheda: String? = oggetto.tipo == "regola_mac" || oggetto.id == "regole" ? "regole"
                : (oggetto.id == "disco" ? "disco" : (oggetto.id == "memoria" ? "memoria" : nil))
            schedaStrumenti = nil
            vaiA(.strumenti)
            if let scheda { DispatchQueue.main.async { self.schedaStrumenti = scheda } }
        case "copie": foglio = .copie
        default: scegli(oggetto)
        }
    }



    func apriAvviso(_ id: String) {
        let voce = registro(stato)?.tutte.first { $0.id == id }
        if let voce, let azione = voce.azione?.valore {
            esegui(azione, oggetto: voce.oggetto?.valore)
        } else if let oggetto = voce?.oggetto?.valore {
            apri(oggetto)
        } else if Store.overviewInBarra {
            vaiA(.generale)
        }
    }










    func statoNuovoAvvisi(_ stato: Stato) {
        guard !modoIstantanea else { return }
        switch Store.stradaNotifiche(stato, mandante: Store.mandaNotificaAvviso != nil) {
        case .motore: consegnaNotificheDelMotore(stato)
        case .registro: notificaDalRegistro(stato)
        case .nessuna: return
        }
    }



    enum StradaNotifiche: Equatable { case motore, registro, nessuna }

    nonisolated static func stradaNotifiche(_ stato: Stato, mandante: Bool) -> StradaNotifiche {
        if stato.notifiche != nil { return .motore }
        if mandante && stato.avvisi?.valore != nil { return .registro }
        return .nessuna
    }



    func vociDaNotificare(_ stato: Stato) -> [VoceAvviso] {
        registro(stato)?.tutte.filter {
            $0.aperta && ($0.da_notificare ?? false) && ($0.notifica_da ?? "app") == "app" && !avvisiInNotifica.contains($0.id)
        } ?? []
    }

    private func notificaDalRegistro(_ stato: Stato) {
        guard let manda = Store.mandaNotificaAvviso else { return }
        for voce in vociDaNotificare(stato) {
            avvisiInNotifica.insert(voce.id)
            Task {
                if await manda(voce) {
                    _ = await motore.chiedi(["avvisi", "notificato", voce.id])
                }
                avvisiInNotifica.remove(voce.id)
            }
        }
    }



    static var mandaNotificaAvviso: ((VoceAvviso) async -> Bool)?





    static func mandaAvvisoDelRegistro(_ voce: VoceAvviso) async -> Bool {
        guard let titolo = voce.titolo, !titolo.isEmpty else { return false }
        guard Avvisi.acceso(Avvisi.chiaveLavori) else { return true }

        let gruppi = ["lavori": "lavori", "mac": "mac", "dati": "run", "abbonamenti": "abbonamenti", "app": "app"]
        let n = NotificaMotore(id: "avviso-\(voce.id)", chiave: voce.id, impronta: voce.serie ?? "", tipo: "avviso",
                               gruppo: gruppi[voce.area ?? ""] ?? "altri", interruttore: Avvisi.chiaveLavori,
                               titolo: titolo, sottotitolo: nil, corpo: voce.testo ?? "", azione: voce.azione?.valore,
                               oggetto: voce.oggetto?.valore, togli: nil, origine: "avvisi")
        return await Avvisi.manda(n)
    }




    var notificheDalloStore: Bool {
        stato?.notifiche != nil || (Store.mandaNotificaAvviso != nil && registro(stato) != nil)
    }




    func avvisiDelSegno(_ stato: Stato) -> [Fasce.Avviso]? {
        guard registro(stato) != nil else { return nil }
        let dalRegistro = avvisiDelSegnoDalRegistro(stato).map {
            Fasce.Avviso(salute: $0.salute, frase: $0.titolo ?? "", corto: ($0.titolo ?? "").isEmpty ? nil : $0.titolo)
        }

        let giaDette = Set(stato.lavori?.errori.map(\.chiave_avviso) ?? [])
        return dalRegistro + Fasce.avvisi(stato, self, nascoste: giaDette)
    }


    func segnoApreLaPagina() -> Bool {
        guard Store.overviewInBarra else { return false }
        vaiA(.generale)
        return true
    }


    var avvisiInteriDalRegistro: Bool? { Store.overviewInBarra ? (sezione == .generale) : nil }



    func fasceDelRegistro(_ stato: Stato, quali: Fasce.Quali, pulsantiSotto: Bool) -> AnyView? {
        guard registro(stato) != nil else { return nil }
        if paginaAVista == .generale && quali != .segno { return AnyView(EmptyView()) }
        return AnyView(FasceRegistro(voci: avvisiDelSegnoDalRegistro(stato), pulsantiSotto: pulsantiSotto))
    }
}



struct FasceRegistro: View {
    let voci: [VoceAvviso]
    let pulsantiSotto: Bool
    @Environment(Store.self) private var store

    var body: some View {
        ForEach(voci) { voce in
            Fascia(salute: voce.salute, testo: voce.titolo ?? "",
                   dettaglio: (voce.testo ?? "").isEmpty ? nil : voce.testo, pulsantiSotto: pulsantiSotto) {
                PulsantiAvviso(voce: voce)
            }
        }
    }
}


struct PulsantiAvviso: View {
    let voce: VoceAvviso
    @Environment(Store.self) private var store

    var body: some View {
        let vedi = voce.azione?.valore
        let etichettaVedi = vedi?.etichetta.nonVuoto ?? Store.parolaAvvisi("vedi")
        if let vedi, !etichettaVedi.isEmpty {
            Button(etichettaVedi) { store.esegui(vedi, oggetto: voce.oggetto?.valore) }
        } else if let oggetto = voce.oggetto?.valore, !etichettaVedi.isEmpty {
            Button(etichettaVedi) { store.apri(oggetto) }
        }
        let nascondi = Store.parolaAvvisi("nascondi")
        if voce.nascondibile ?? true, !nascondi.isEmpty {
            Button(nascondi) { Task { await store.nascondiAvviso(voce.id) } }
                .disabled(store.avvisiInGesto.contains(voce.id))
                .help(Store.parolaAvvisi("nascondi_aiuto"))
        }
    }
}
