import AppKit
import Foundation
import Observation














@MainActor
enum ProvaLentezza {

    final class Banco: @unchecked Sendable {
        let lucchetto = NSLock()
        var elencoMs = 600
        var schedaMs = 200
        var gestoMs = 80

        var cambia = false

        var schedaEta: TimeInterval = 0
        var giro = 0
        var elenco = Data()
        var scheda = Data()

        func con<T>(_ f: (Banco) -> T) -> T {
            lucchetto.lock()
            defer { lucchetto.unlock() }
            return f(self)
        }
    }

    static func fai() async -> Bool {
        setvbuf(stdout, nil, _IONBF, 0)
        guard Bundle.main.bundleIdentifier != "local.sbk.secondbrain" else {
            print(L.l("RIFIUTO: la prova non gira dentro l'app installata", "REFUSE: the test does not run inside the installed app"))
            return false
        }
        Store.senzaCache = true
        if CommandLine.arguments.contains("--motore-vero") { return await misuraVera() }
        let store = Store()
        let lingua = L.inglese ? "en" : "it"
        let cartella = store.radice + "/tools/secondbrain/banco/"
        guard let elenco = FileManager.default.contents(atPath: cartella + "progetti-elenco.\(lingua).json"),
              let scheda = FileManager.default.contents(atPath: cartella + "progetti-scheda.\(lingua).json"),
              let sid = (try? JSONDecoder().decode(SchedaProgetto.self, from: scheda))?.id else {
            print(L.l("NO   i file del banco dei progetti non si leggono", "NO   the project bench files can't be read"))
            return false
        }
        let banco = Banco()
        banco.elenco = elenco
        banco.scheda = scheda
        Motore.finto = { argomenti in rispondi(argomenti, banco) }
        defer { Motore.finto = nil }

        var ok = true
        func controlla(_ nome: String, _ cond: Bool) { print(cond ? "OK  " : "NO  ", nome); if !cond { ok = false } }
        func conta(_ verbo: String) -> Int { Motore.chiamate.filter { $0 == verbo }.count }
        func aspetta(_ massimo: Double = 5, _ cond: () -> Bool) async -> Int {
            let inizio = ContinuousClock.now
            while !cond(), Lentezza.ms(da: inizio) < Int(massimo * 1000) { try? await Task.sleep(for: .milliseconds(5)) }
            return Lentezza.ms(da: inizio)
        }
        let dati = ProgettiDati.condiviso


        await dati.carica(store, dopoUnGesto: true)
        controlla(L.l("l'elenco del banco letto dal motore finto", "the bench list read from the fake engine"), dati.elenco?.ok == true)


        controlla("verbo: progetti scheda <id>", Lentezza.verbo(["progetti", "scheda", "b000000001"]) == "progetti scheda")
        controlla("verb: cose nuova <title>", Lentezza.verbo(["cose", "nuova", "Un titolo qualsiasi", "progetto=x"]) == "cose nuova")
        controlla("verb: progetti <id> without an id", Lentezza.verbo(["progetti", "b000000001"]) == "progetti")
        controlla("verb: a free text does not pass", Lentezza.verbo(["inspiration", "A sentence with spaces"]) == "inspiration")


        banco.con { $0.elencoMs = 800; $0.schedaMs = 200 }
        dati.schede = [:]
        let elencoInCorso = Task { await dati.carica(store, dopoUnGesto: true) }
        try? await Task.sleep(for: .milliseconds(100))
        dati.intero = nil
        dati.apriIntera(sid, store)
        let msScheda = await aspetta { dati.schede[sid] != nil }
        controlla(L.l("C2 la scheda arriva in \(msScheda) ms con l'elenco da 800 ms in corso (prima: il resto dell'elenco più la scheda, circa 900)",
                      "C2 the card arrives in \(msScheda) ms with an 800 ms list running (before: the rest of the list plus the card, about 900)"),
                  dati.schede[sid] != nil && msScheda < 600)
        await elencoInCorso.value


        let prima = conta("progetti scheda")
        dati.apriIntera(sid, store)
        try? await Task.sleep(for: .milliseconds(350))
        controlla(L.l("C4 riaperta subito: nessun motore in più", "C4 reopened at once: no extra engine"), conta("progetti scheda") == prima)
        dati.ultimoGestoAlle = Date()
        dati.apriIntera(sid, store)
        _ = await aspetta { conta("progetti scheda") > prima && dati.schedaInLettura == nil }
        controlla(L.l("C4 dopo un gesto: la scheda si rilegge", "C4 after a gesture: the card is read again"), conta("progetti scheda") == prima + 1)


        dati.ultimoGestoAlle = nil
        banco.con { $0.schedaEta = 130 }
        await dati.caricaScheda(sid, store, dopoUnGesto: true)
        let primaS1 = conta("progetti scheda")
        dati.apriIntera(sid, store)
        _ = await aspetta(2) { conta("progetti scheda") > primaS1 && dati.schedaInLettura == nil }
        controlla(L.l("VP S1 una scheda con la lettura di 130 s prima si rilegge", "VP S1 a card with a reading from 130 s before is read again"),
                  conta("progetti scheda") == primaS1 + 1)
        banco.con { $0.schedaEta = 30 }
        await dati.caricaScheda(sid, store, dopoUnGesto: true)
        let primaS1b = conta("progetti scheda")
        dati.apriIntera(sid, store)
        try? await Task.sleep(for: .milliseconds(350))
        controlla(L.l("VP S1 una scheda con la lettura di 30 s prima no", "VP S1 a card with a reading from 30 s before is not"),
                  conta("progetti scheda") == primaS1b)
        banco.con { $0.schedaEta = 0 }


        func cose() -> Int { Motore.chiamate.filter { $0.hasPrefix("cose") }.count }
        let coseS = cose()
        store.coseCambiateFuori()
        _ = await aspetta(2) { cose() > coseS }
        controlla(L.l("VP-D4 «Nuova task qui» e «Riprendi»: Attività si rilegge", "VP-D4 “New task here” and “Pick up”: Tasks is read again"),
                  cose() == coseS + 1)
        let coseA = cose()
        _ = await dati.scrivi(["cose", "annulla", "--gruppo", "prova"], store)
        _ = await aspetta(2) { cose() >= coseA + 2 }
        controlla(L.l("VP-D4 l'annulla di una task da Progetti rilegge Attività", "VP-D4 undoing a task from Projects reads Tasks again"),
                  cose() == coseA + 2)


        banco.con { $0.elencoMs = 600; $0.schedaMs = 300 }
        let elenchiPrima = conta("progetti"), schedePrima = conta("progetti scheda")
        let vecchio = Task { await dati.carica(store) }
        try? await Task.sleep(for: .milliseconds(100))
        dati.schede[sid] = nil
        dati.scrittoAlle = Date()
        let inizio = ContinuousClock.now
        dati.rileggiDopo(store)
        let msSchedaGesto = await aspetta { dati.schede[sid] != nil }
        let msTotale = await aspetta { dati.scrittoAlle == nil } + msSchedaGesto
        await vecchio.value
        controlla(L.l("C1 dopo il gesto la scheda arriva in \(msSchedaGesto) ms, senza aspettare l'elenco (prima: resto dell'elenco + elenco + scheda, circa 1.400)",
                      "C1 after the gesture the card arrives in \(msSchedaGesto) ms, without waiting for the list (before: rest of the list + list + card, about 1,400)"),
                  msSchedaGesto < 500)
        controlla(L.l("C1 l'elenco in corso più uno dopo la scrittura (\(conta("progetti") - elenchiPrima) letture), una scheda (\(conta("progetti scheda") - schedePrima))",
                      "C1 the running list plus one after the write (\(conta("progetti") - elenchiPrima) reads), one card (\(conta("progetti scheda") - schedePrima))"),
                  conta("progetti") - elenchiPrima == 2 && conta("progetti scheda") - schedePrima == 1)
        print(L.l("     C1 tutto riletto in \(Lentezza.ms(da: inizio)) ms (\(msTotale) ms dal gesto)", "     C1 everything read again in \(Lentezza.ms(da: inizio)) ms (\(msTotale) ms from the gesture)"))


        banco.con { $0.elencoMs = 50 }
        var elencoToccato = false, testiToccati = false
        withObservationTracking { _ = dati.elenco } onChange: { elencoToccato = true }
        withObservationTracking { _ = dati.testi } onChange: { testiToccati = true }
        let oraPrima = dati.lettoAlle
        await dati.carica(store, dopoUnGesto: true)
        controlla(L.l("C9 rilettura uguale: l'elenco non si rimpiazza", "C9 identical reread: the list is not replaced"), !elencoToccato)
        controlla(L.l("C9 rilettura uguale: l'ora a vista è quella nuova (\(dati.lettoAlle ?? "-"))", "C9 identical reread: the time shown is the new one (\(dati.lettoAlle ?? "-"))"),
                  dati.lettoAlle != nil && dati.lettoAlle != oraPrima)


        controlla(L.l("VP-D3 la frase con l'ora vecchia dell'elenco dice l'ora vecchia", "VP-D3 the sentence with the list's old time says the old time"),
                  dati.frase(lettoAlle: dati.elenco?.letto_alle) != dati.frase(lettoAlle: dati.lettoAlle))
        let mezzOraFa = ISO8601DateFormatter().string(from: Date().addingTimeInterval(-1800))
        controlla(L.l("VP-D3 il pallino guarda l'ora che gli si dà (scheda di mezz'ora fa: non fresca)",
                      "VP-D3 the dot looks at the time it is given (card from half an hour ago: not fresh)"),
                  !dati.fresca(mezzOraFa) && dati.fresca(ISO8601DateFormatter().string(from: Date())))
        banco.con { $0.cambia = true }
        await dati.carica(store, dopoUnGesto: true)
        controlla(L.l("C9 rilettura con una novità: l'elenco si rimpiazza", "C9 reread with something new: the list is replaced"), elencoToccato)
        controlla(L.l("C10 le parole uguali non si rimpiazzano", "C10 identical words are not replaced"), !testiToccati)
        banco.con { $0.cambia = false }


        let righe = (dati.elenco?.aree ?? []).flatMap(\.progetti)
        let figlio = righe.compactMap { $0.figli?.first }.first
        controlla(L.l("C11 ogni riga dall'indice", "C11 every row from the index"), righe.allSatisfy { dati.riga($0.id)?.id == $0.id })
        controlla(L.l("C11 un progetto dentro un programma dall'indice", "C11 a project inside a programme from the index"),
                  figlio.map { dati.riga($0.id)?.id == $0.id && dati.aVista($0.id) } ?? true)
        controlla(L.l("C11 le chiusure proposte dall'indice", "C11 the proposed closures from the index"),
                  (dati.elenco?.chiusure_proposte ?? []).allSatisfy { dati.chiusura($0.id)?.id == $0.id })
        let ordinati = dati.progettiNoti(ordinati: true).map(\.nome)
        controlla(L.l("C11 i progetti noti già in ordine di nome (\(ordinati.count))", "C11 the known projects already in name order (\(ordinati.count))"),
                  ordinati == ordinati.sorted { $0.localizedStandardCompare($1) == .orderedAscending } && !ordinati.isEmpty)
        if let r = righe.first {
            controlla(L.l("C11 «tranne» toglie il progetto stesso", "C11 “except” removes the project itself"),
                      !dati.progettiNoti(tranne: r.id).contains { $0.id == r.id })
        }


        if let t = dati.schede[sid]?.task?.aperte?.first {
            let chiuse = dati.schede[sid]?.task?.chiuse?.count ?? 0
            dati.spostaTask(t.id, chiusa: true, in: sid)
            controlla(L.l("C5 la task passa subito fra le chiuse", "C5 the task moves at once among the closed ones"),
                      dati.schede[sid]?.task?.chiuse?.first?.id == t.id && (dati.schede[sid]?.task?.chiuse?.count ?? 0) == chiuse + 1)
            dati.spostaTask(t.id, chiusa: false, in: sid)
            controlla(L.l("C5 e torna fra le aperte", "C5 and goes back among the open ones"), dati.schede[sid]?.task?.aperte?.first?.id == t.id)
        } else {
            controlla(L.l("C5 la scheda del banco ha una task aperta", "C5 the bench card has an open task"), false)
        }


        Sorvegliante.condiviso.avvia()
        try? await Task.sleep(for: .milliseconds(1300))
        let primaFermi = Sorvegliante.condiviso.fermi.volte
        Thread.sleep(forTimeInterval: 0.45)
        try? await Task.sleep(for: .milliseconds(300))
        let dopo = Sorvegliante.condiviso.fermi
        controlla(L.l("§4.6 il sorvegliante vede il filo fermo (\(dopo.peggiore) ms)", "§4.6 the watchdog sees the stalled thread (\(dopo.peggiore) ms)"),
                  dopo.volte > primaFermi && dopo.peggiore >= 300)


        Sorvegliante.condiviso.attivo(false)
        try? await Task.sleep(for: .milliseconds(200))
        let fermiCoperta = Sorvegliante.condiviso.fermi.volte
        Thread.sleep(forTimeInterval: 0.45)
        try? await Task.sleep(for: .milliseconds(300))
        controlla(L.l("VP S2 a finestra coperta il sorvegliante è sospeso", "VP S2 with the window covered the watchdog is suspended"),
                  Sorvegliante.condiviso.sospeso && Sorvegliante.condiviso.fermi.volte == fermiCoperta)
        Sorvegliante.condiviso.attivo(true)
        try? await Task.sleep(for: .milliseconds(300))
        Thread.sleep(forTimeInterval: 0.45)
        try? await Task.sleep(for: .milliseconds(300))
        controlla(L.l("VP S2 tornando visibile riparte", "VP S2 when visible again it restarts"),
                  !Sorvegliante.condiviso.sospeso && Sorvegliante.condiviso.fermi.volte > fermiCoperta)

        print(ok ? L.l("TUTTO OK", "ALL OK") : L.l("QUALCOSA NON VA", "SOMETHING IS WRONG"))
        return ok
    }









    static func misuraVera() async -> Bool {
        let env = ProcessInfo.processInfo.environment
        func diProva(_ nome: String, _ vera: String) -> Bool {
            ProvaProgetti.percorsoDiProva((env[nome] ?? "").trimmingCharacters(in: .whitespaces), vera)
        }
        guard diProva("SB_PROGETTI_DIR", NSHomeDirectory() + "/.sbk-data/progetti"),
              diProva("SB_ATTIVITA_DIR", NSHomeDirectory() + "/.sbk-data/attivita") else {
            print(L.l("RIFIUTO: servono SB_PROGETTI_DIR e SB_ATTIVITA_DIR su cartelle di prova",
                      "REFUSE: SB_PROGETTI_DIR and SB_ATTIVITA_DIR must point to test folders"))
            return false
        }
        let a = CommandLine.arguments
        let giri = a.firstIndex(of: "--giri").flatMap { Int(a[min($0 + 1, a.count - 1)]) } ?? 3
        let store = Store()
        let dati = ProgettiDati.condiviso
        func mediana(_ v: [Int]) -> Int { v.isEmpty ? -1 : v.sorted()[v.count / 2] }
        func aspetta(_ cond: () -> Bool) async -> Int {
            let inizio = ContinuousClock.now
            while !cond(), Lentezza.ms(da: inizio) < 180_000 { try? await Task.sleep(for: .milliseconds(5)) }
            return Lentezza.ms(da: inizio)
        }

        await dati.carica(store, dopoUnGesto: true)
        guard dati.elenco?.ok == true, let righe = dati.elenco?.aree?.flatMap(\.progetti), !righe.isEmpty else {
            print(L.l("NO   l'elenco del motore della copia non si legge", "NO   the copy engine's list can't be read"))
            return false
        }
        let sid = a.firstIndex(of: "--scheda").map { a[min($0 + 1, a.count - 1)] } ?? righe[0].id
        dati.intero = sid
        var elenco: [Int] = [], scheda: [Int] = [], primaScheda: [Int] = [], dopoScheda: [Int] = [], dopoTutto: [Int] = []
        var scritture: [Int] = [], nonScritte = 0


        var pausa = true
        func scrivi() async {
            let t = ContinuousClock.now
            let (g, _) = await dati.scrivi([pausa ? "pausa" : "riprendi", sid], store)
            scritture.append(Lentezza.ms(da: t))
            if g?.ok != true { nonScritte += 1 }
            pausa.toggle()
        }
        for _ in 0..<giri {

            var t = ContinuousClock.now
            await dati.carica(store, dopoUnGesto: true)
            elenco.append(Lentezza.ms(da: t))
            t = ContinuousClock.now
            await dati.caricaScheda(sid, store, dopoUnGesto: true)
            scheda.append(Lentezza.ms(da: t))

            await scrivi()
            t = ContinuousClock.now
            await dati.carica(store, dopoUnGesto: true)
            await dati.caricaScheda(sid, store, dopoUnGesto: true)
            primaScheda.append(Lentezza.ms(da: t))

            await scrivi()
            dati.schede[sid] = nil
            dati.scrittoAlle = Date()
            t = ContinuousClock.now
            dati.rileggiDopo(store)
            dopoScheda.append(await aspetta { dati.schede[sid] != nil })
            _ = await aspetta { dati.scrittoAlle == nil }
            dopoTutto.append(Lentezza.ms(da: t))
        }
        print("scrittura_ms mediana=\(mediana(scritture)) non_scritte=\(nonScritte)")
        let prima = Motore.chiamate.filter { $0 == "progetti scheda" }.count
        dati.ultimoGestoAlle = nil
        dati.apriIntera(sid, store)
        try? await Task.sleep(for: .milliseconds(300))
        let riaperta = Motore.chiamate.filter { $0 == "progetti scheda" }.count - prima
        print("misura_vera giri=\(giri)")
        print("elenco_ms mediana=\(mediana(elenco)) tutti=\(elenco)")
        print("scheda_ms mediana=\(mediana(scheda)) tutti=\(scheda)")
        print("prima_dopo_gesto_scheda_ms mediana=\(mediana(primaScheda)) tutti=\(primaScheda)")
        print("dopo_gesto_scheda_ms mediana=\(mediana(dopoScheda)) tutti=\(dopoScheda)")
        print("dopo_gesto_tutto_ms mediana=\(mediana(dopoTutto)) tutti=\(dopoTutto)")
        print("scheda_riaperta_motori=\(riaperta)")
        return true
    }



    nonisolated static func rispondi(_ argomenti: [String], _ banco: Banco) -> Motore.Risposta? {
        let vuota = Motore.Risposta(dati: Data(), errori: "prova: verbo finto", codice: 1, scaduto: false)
        guard argomenti.first == "progetti" else { return vuota }
        if argomenti.count == 1 {
            let (ms, dati) = banco.con { b -> (Int, Data) in
                b.giro += 1
                return (b.elencoMs, conOra(b.elenco, giro: b.giro, cambia: b.cambia))
            }
            Thread.sleep(forTimeInterval: Double(ms) / 1000)
            return Motore.Risposta(dati: dati, errori: "", codice: 0, scaduto: false)
        }
        if argomenti[1] == "scheda" {
            let (ms, dati, eta) = banco.con { ($0.schedaMs, $0.scheda, $0.schedaEta) }
            Thread.sleep(forTimeInterval: Double(ms) / 1000)

            var j = (try? JSONSerialization.jsonObject(with: dati)) as? [String: Any] ?? [:]
            j["letto_alle"] = ISO8601DateFormatter().string(from: Date().addingTimeInterval(-eta))
            let conOra = (try? JSONSerialization.data(withJSONObject: j)) ?? dati
            return Motore.Risposta(dati: conOra, errori: "", codice: 0, scaduto: false)
        }
        let ms = banco.con { $0.gestoMs }
        Thread.sleep(forTimeInterval: Double(ms) / 1000)
        return Motore.Risposta(dati: Data(#"{"ok": true, "esito": "ok"}"#.utf8), errori: "", codice: 0, scaduto: false)
    }


    nonisolated static func conOra(_ dati: Data, giro: Int, cambia: Bool) -> Data {
        guard var j = (try? JSONSerialization.jsonObject(with: dati)) as? [String: Any] else { return dati }


        j["letto_alle"] = String(format: "2026-12-12T%02d:%02d:00+00:00", 8 + (giro / 60) % 12, giro % 60)
        if cambia { j["aspettano_te"] = ((j["aspettano_te"] as? Int) ?? 0) + 100 + giro }
        return (try? JSONSerialization.data(withJSONObject: j)) ?? dati
    }
}
