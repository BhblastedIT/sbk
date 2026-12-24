import AppKit
import Foundation





@MainActor
enum ProvaCucitura {
    private static var fallite = 0

    private static func controlla(_ nome: String, _ ok: Bool) {
        print("\(ok ? "OK  " : "FAIL") \(nome)")
        if !ok { fallite += 1 }
    }

    private struct FileDelBanco: Decodable {
        let avvisi_per_scena: [String: BancoAvvisi.Variante]?
    }

    static func fai(stato: Stato, dati: Data) async -> Bool {
        let store = Store()
        store.modoIstantanea = true
        store.stato = stato
        foglioDelRun(store, stato)
        menu(store, stato)
        await notifiche(store, stato, dati)

        for (nome, ok) in await store.provaNotificheDelRun() { controlla(nome, ok) }
        tetti(stato)
        controlli(stato)

        for prova in RegistroSezioni.proveCucitura { prova(store, controlla) }
        print(fallite == 0 ? L.l("tutto OK", "all OK") : L.l("\(fallite) controlli falliti", "\(fallite) checks failed"))
        return fallite == 0
    }



    private static func foglioDelRun(_ store: Store, _ stato: Stato) {
        let k4 = stato.azioni.foglio_run?.valore
        controlla(L.l("foglio del run: `azioni.foglio_run` (forma K4 §6.6) si legge", "run sheet: the run sheet field in the K4 form (§6.6) can be read"), k4 != nil)
        guard let k4 else { return }
        let f = k4.comeFoglio(voce: stato.azioni.vocePrincipale)
        controlla(L.l("foglio del run: parte la voce principale `run`", "run sheet: the main item run starts"), f.tipo == "run" && f.arg.isEmpty)
        controlla(L.l("foglio del run: sette fasi, ognuna col suo nome", "run sheet: seven phases, each with its name"), f.righe.count == 7 && f.righe.allSatisfy { !$0.nome.isEmpty })
        controlla(L.l("foglio del run: titolo, cifra e pulsanti dal motore", "run sheet: title, figure and buttons from the engine"), !f.titolo.isEmpty && !f.cifra.isEmpty && !f.avvia.isEmpty && !f.annulla.isEmpty)
        controlla(L.l("foglio del run: le parole della freccia degli step dal motore", "run sheet: the words of the step arrow from the engine"), !f.mostra_step.isEmpty && !f.nascondi_step.isEmpty)

        controlla(L.l("due conferme: `doppia_conferma` accesa nel foglio", "two confirmations: the double confirmation is on in the sheet"), f.doppia_conferma)
        controlla(L.l("due conferme: la seconda ha titolo, frase e sì", "two confirmations: the second one has a title, a sentence and a yes"), !f.conferma.titolo.isEmpty && !f.conferma.messaggio.isEmpty && !f.conferma.si.isEmpty)
        let cifre = CharacterSet.decimalDigits.union(CharacterSet(charactersIn: "$€%"))
        controlla(L.l("due conferme: il pulsante non porta prezzo né cifre", "two confirmations: the button carries no price and no digits"), f.avvia.rangeOfCharacter(from: cifre) == nil
            && f.conferma.si.rangeOfCharacter(from: cifre) == nil)

        let senza = try? JSONDecoder().decode(FoglioRunK4.self, from: Data(#"{"titolo": "x"}"#.utf8))
        controlla(L.l("due conferme: senza il campo la doppia conferma resta accesa", "two confirmations: without the field the double confirmation stays on"), senza?.comeFoglio(voce: nil).doppia_conferma == true)

        let storto = try? JSONDecoder().decode(CampoLieve<FoglioRunK4>.self, from: Data(#"{"fasi": 3}"#.utf8))
        controlla(L.l("foglio del run: una forma storta lascia il campo vuoto", "run sheet: a broken shape leaves the field empty"), storto != nil && storto?.valore == nil)
    }



    private static func menu(_ store: Store, _ stato: Stato) {
        let az = stato.azioni
        controlla(L.l("menu: la voce principale è `run`", "menu: the main item is run"), az.vocePrincipale?.id == "run")
        let ids = az.vociVisibili.map(\.id)
        controlla(L.l("menu: `rileggi` si mostra e `ingest` no", "menu: the reread item shows and ingest does not"), ids.contains("rileggi") && !ids.contains("ingest"))
        controlla(L.l("menu: senza `rileggi` restano tutte le voci", "menu: without the reread item all the items stay"), Azioni(possibile: true, perche: "", menu: az.menu.filter { $0.id != "rileggi" },
                                                                         conferma_full: az.conferma_full).vociVisibili.contains { $0.id == "ingest" })
        if let run = az.vocePrincipale {
            store.foglio = nil
            store.apri(run)
            if case .fullRun = store.foglio { controlla(L.l("menu: la voce `run` apre il foglio del run unico", "menu: the run item opens the single run sheet"), true) }
            else { controlla(L.l("menu: la voce `run` apre il foglio del run unico", "menu: the run item opens the single run sheet"), false) }
        }
        if let full = az.menu.first(where: { $0.id == "full" }) {
            store.foglio = nil
            store.apri(full)
            if case .altroRun(let v) = store.foglio { controlla(L.l("menu: la vecchia `full` apre il suo foglio, non quello del run", "menu: the old full item opens its own sheet, not the run one"), v.id == "full") }
            else { controlla(L.l("menu: la vecchia `full` apre il suo foglio, non quello del run", "menu: the old full item opens its own sheet, not the run one"), false) }
        }
        store.foglio = nil
    }



    private static func notifiche(_ store: Store, _ stato: Stato, _ dati: Data) async {
        controlla(L.l("notifiche: con `notifiche` nello stato la strada è il motore", "notifications: with notifications in the state the path is the engine"),
                  Store.stradaNotifiche(stato, mandante: true) == .motore)
        var senza = stato
        senza.notifiche = nil
        let varianti = (try? JSONDecoder().decode(FileDelBanco.self, from: dati))?.avvisi_per_scena ?? [:]
        senza.avvisi = varianti["46-generale-guasto"]?.avvisi
        controlla(L.l("notifiche: senza `notifiche`, col registro e un mandante, la strada è il registro", "notifications: without notifications, with the registry and a sender, the path is the registry"),
                  Store.stradaNotifiche(senza, mandante: true) == .registro)
        controlla(L.l("notifiche: senza mandante nessuna strada (restano quelle della fascia)", "notifications: without a sender no path (the ones of the band stay)"),
                  Store.stradaNotifiche(senza, mandante: false) == .nessuna)

        let attese = store.vociDaNotificare(senza).map(\.id)
        controlla(L.l("notifiche: il registro finto ha almeno una voce da notificare", "notifications: the fake registry has at least one item to notify"), !attese.isEmpty)
        final class Registro: @unchecked Sendable { var ids: [String] = [] }
        let visti = Registro()
        let prima = Store.mandaNotificaAvviso
        Store.mandaNotificaAvviso = { voce in visti.ids.append(voce.id); return false }
        defer { Store.mandaNotificaAvviso = prima }

        store.statoNuovoAvvisi(senza)
        try? await Task.sleep(for: .milliseconds(300))
        controlla(L.l("notifiche: nel banco (modo istantanea) il mandante non è chiamato", "notifications: on the bench (snapshot mode) the sender is not called"), visti.ids.isEmpty)
        store.modoIstantanea = false
        store.statoNuovoAvvisi(senza)
        try? await Task.sleep(for: .milliseconds(500))
        store.modoIstantanea = true
        controlla(L.l("notifiche: fuori dal banco il registro passa dal mandante, una volta per voce", "notifications: off the bench the registry goes through the sender, once per item"), visti.ids.sorted() == attese.sorted())
        controlla(L.l("notifiche: `notificheDalloStore` acceso col mandante e il registro", "notifications: notifications from the store on with the sender and the registry"), {
            store.stato = senza
            defer { store.stato = stato }
            return store.notificheDalloStore
        }())
    }



    private static func tetti(_ stato: Stato) {
        let t = stato.tetti?.valore ?? [:]
        controlla(L.l("tetti: il campo `tetti` di K1 si legge", "caps: the caps field of K1 can be read"), !t.isEmpty)
        controlla(L.l("tetti: ogni tetto dice una frase", "caps: every cap says a sentence"), t.values.allSatisfy { !($0.frase ?? "").isEmpty })
        controlla(L.l("tetti: l'etichetta «Tempo massimo» dal motore", "caps: the max time label from the engine"), !(TettoStep.etichetta ?? "").isEmpty)
    }



    private static func controlli(_ stato: Stato) {
        let c = stato.controlli?.valore
        controlla(L.l("controlli: il campo `controlli` di M5 si legge (prima un `id` mancante lo faceva cadere)", "checks: the checks field of M5 can be read (a missing id used to make it fall)"), c != nil)
        let fonti = c?.fonti ?? []
        controlla(L.l("controlli: le fonti si leggono per `fonte` e `riga`", "checks: the sources are read by source and by row"), !fonti.isEmpty && fonti.allSatisfy { !$0.fonte.isEmpty })
    }
}
