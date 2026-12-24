import AppKit
import Foundation








@MainActor
enum ProvaProgetti {



    nonisolated static func percorsoDiProva(_ prova: String, _ vera: String) -> Bool {
        guard !prova.isEmpty else { return false }
        let pezzi = { (p: String) in URL(fileURLWithPath: p).resolvingSymlinksInPath().standardized.pathComponents }
        let p = pezzi(prova), v = pezzi(vera)
        let dentro = p.count >= v.count && Array(p.prefix(v.count)) == v
        let sopra = v.count > p.count && Array(v.prefix(p.count)) == p
        return !dentro && !sopra
    }

    static func fai() async -> Bool {
        setvbuf(stdout, nil, _IONBF, 0)
        guard Bundle.main.bundleIdentifier != "local.sbk.secondbrain" else {
            print(L.l("RIFIUTO: la prova non gira dentro l'app installata", "REFUSE: the test does not run inside the installed app"))
            return false
        }
        let env = ProcessInfo.processInfo.environment
        func diProva(_ nome: String, _ vera: String) -> Bool {
            percorsoDiProva((env[nome] ?? "").trimmingCharacters(in: .whitespaces), vera)
        }


        var okPercorsi = true
        for (p, v, atteso, cosa) in [("/x/dati/progetti", "/x/dati/progetti", false, "the real folder"),
                                     ("/x/dati/progetti/sotto", "/x/dati/progetti", false, "a subfolder of the real one"),
                                     ("/x/dati/progetti/a/../sotto", "/x/dati/progetti", false, "a subfolder written with “..”"),
                                     ("/x/dati", "/x/dati/progetti", false, "a folder that contains the real one"),
                                     ("", "/x/dati/progetti", false, "no folder"),
                                     ("/x/dati/progetti-prova", "/x/dati/progetti", true, "a folder next to it, with a name that starts the same"),
                                     ("/y/prova/progetti", "/x/dati/progetti", true, "a folder elsewhere")] {
            let r = percorsoDiProva(p, v)
            print(r == atteso ? "OK  " : "NO  ", L.l("percorsi: \(cosa) \(atteso ? "passa" : "si rifiuta")", "paths: \(cosa) \(atteso ? "passes" : "is refused")"))
            if r != atteso { okPercorsi = false }
        }
        guard okPercorsi else { return false }
        guard diProva("SB_PROGETTI_DIR", NSHomeDirectory() + "/.sbk-data/progetti"),
              diProva("SB_ATTIVITA_DIR", NSHomeDirectory() + "/.sbk-data/attivita") else {
            print(L.l("RIFIUTO: servono SB_PROGETTI_DIR e SB_ATTIVITA_DIR su cartelle di prova",
                      "REFUSE: SB_PROGETTI_DIR and SB_ATTIVITA_DIR must point to test folders"))
            return false
        }

        Store.senzaCache = true
        let store = Store()
        let dati = ProgettiDati.condiviso
        var ok = true
        func controlla(_ nome: String, _ cond: Bool) { print(cond ? "OK  " : "NO  ", nome); if !cond { ok = false } }
        func nasce(_ nome: String, padre: String? = nil) async -> String? {
            var a = ["progetti", "nasce", nome]
            if let padre { a += ["--padre", padre] }
            let r = await store.motore.chiedi(a, scadenza: 60)
            return (try? JSONDecoder().decode(RispostaGesto.self, from: r.dati))?.id
        }

        func rileggi() async {
            for _ in 0..<1200 where dati.scrittoAlle != nil || dati.inLettura { try? await Task.sleep(for: .milliseconds(50)) }
            await dati.carica(store)
        }
        func testata(_ id: String) async -> TestataProgetto? {
            dati.schede[id] = nil
            await dati.caricaScheda(id, store, anche: true)
            return dati.schede[id]?.testata
        }


        guard let pr = await nasce("Test programme"), let f1 = await nasce("Dentro, da tirare fuori", padre: pr),
              let f2 = await nasce("Dentro, da chiudere insieme", padre: pr) else {
            print(L.l("NO   i progetti di prova non sono nati", "NO   the test projects were not created"))
            return false
        }
        await rileggi()
        _ = await testata(pr)
        let chiuso = await dati.chiudi(pr, tipo: "fatto", prova: "prova N2", residuo: "niente", dentro: nil, task: [],
                                       perTask: "restano", figli: [f1: "fuori", f2: "chiudi"], store)
        controlla(L.l("N2 il programma si chiude dal foglio «\(dati.esito?.testo ?? "")»", "N2 the programme closes from the sheet “\(dati.esito?.testo ?? "")”"), chiuso)
        let lista = dati.esito?.annulla ?? []
        controlla(L.l("N2 nella lista dell'Annulla la riapertura del programma è in fondo (si fa per prima)",
                      "N2 in the Undo list the programme's reopening is last (it runs first)"),
                  lista.count == 3 && lista.last?.contains(pr) == true && lista.last?.contains("riapri") == true)
        await rileggi()
        controlla(L.l("N2 dopo la chiusura il programma è chiuso", "N2 after closing the programme is closed"),
                  (await testata(pr))?.stato_s?.hasPrefix("chiuso:") == true)
        controlla(L.l("N2 dopo la chiusura il tirato fuori non ha più il programma", "N2 after closing the one taken out has no programme"),
                  (await testata(f1))?.padre == nil)
        await dati.annullaUltimo(store)
        controlla(L.l("N2 Annulla senza errori «\(dati.esito?.testo ?? "")»", "N2 Undo without errors “\(dati.esito?.testo ?? "")”"),
                  dati.esito?.errore != true)
        await rileggi()
        controlla(L.l("N2 il programma è di nuovo aperto", "N2 the programme is open again"), (await testata(pr))?.stato_s == "aperto")
        controlla(L.l("N2 il tirato fuori è di nuovo dentro il programma", "N2 the one taken out is inside the programme again"),
                  (await testata(f1))?.padre?.id == pr)
        controlla(L.l("N2 il chiuso insieme è di nuovo aperto", "N2 the one closed together is open again"), (await testata(f2))?.stato_s == "aperto")


        guard let x = await nasce("Pause project") else {
            print(L.l("NO   il progetto della pausa non è nato", "NO   the pause project was not created"))
            return false
        }
        await rileggi()
        _ = await testata(x)
        let pausa = ["pausa", x] + dati.era(x)
        let chiave = ProgettiDati.chiaveGesto(pausa)
        let u = UUID().uuidString.lowercased()

        dati.chiaveUltima[x] = chiave
        dati.idGesti[chiave] = u
        let r = await store.motore.chiedi(["progetti"] + pausa + ["--gesto", u], scadenza: 60)
        controlla(L.l("N3 la prima Pausa la scrive il motore", "N3 the engine writes the first Pause"),
                  (try? JSONDecoder().decode(RispostaGesto.self, from: r.dati))?.ok == true)
        controlla(L.l("N3 l'uuid della Pausa resta all'app, come dopo uno scaduto", "N3 the Pause's uuid stays in the app, as after a timeout"),
                  dati.idGesti[chiave] == u)
        controlla(L.l("N3 il progetto è in pausa", "N3 the project is paused"), (await testata(x))?.stato_s == "pausa")
        await dati.riprendi(x, store)
        await rileggi()
        controlla(L.l("N3 Riprendi butta l'uuid della Pausa", "N3 Resume drops the Pause's uuid"), dati.idGesti[chiave] == nil)
        controlla(L.l("N3 dopo Riprendi è aperto", "N3 after Resume it is open"), (await testata(x))?.stato_s == "aperto")
        await dati.pausa(x, store)
        let detto = dati.esito?.testo ?? ""
        await rileggi()
        controlla(L.l("N3 la seconda Pausa scrive «\(detto)»", "N3 the second Pause writes “\(detto)”"), (await testata(x))?.stato_s == "pausa")



        guard let pa = await nasce("Priority test A"), let pb = await nasce("Priority test B") else {
            print(L.l("NO   i progetti della priorità non sono nati", "NO   the priority projects were not created"))
            return false
        }
        await rileggi()
        let fatto = await dati.priorita(pb, 0, store)
        let esitoP = dati.esito?.testo ?? ""
        controlla(L.l("P il gesto della priorità passa «\(esitoP)»", "P the priority gesture goes through “\(esitoP)”"),
                  fatto && esitoP.contains("P0") && dati.esito?.annulla.isEmpty == false)
        await rileggi()
        let pr0 = dati.riga(pb)?.testata.priorita
        controlla(L.l("P la testata dice P0, detta da te", "P the header says P0, said by you"),
                  pr0?.nome == "P0" && pr0?.tua == true && pr0?.proposta == false)



        let nOrdini = dati.elenco?.ordini?.count ?? -1
        controlla(L.l("P la riga porta i campi d'ordine e gli otto ordini ci sono", "P the row carries the order fields and the eight orders are there"),
                  dati.riga(pb)?.priorita_ordine == 0 && nOrdini == 8 && dati.riga(pb)?.posti?.count == nOrdini
                  && dati.riga(pb)?.posti_lista?.count == nOrdini && dati.elenco?.conti_priorita?["0"] == 1)

        controlla(L.l("P la riga della figura viene dall'ordine della priorità", "P the figure row comes from the priority order"),
                  dati.riga(pb).map(FiguraPuntiProgetti.livello) == 0 && dati.riga(pa).map(FiguraPuntiProgetti.livello) == 4)
        func posto(_ id: String) -> Int? {
            for a in dati.areeOrdinate { if let i = a.progetti.firstIndex(where: { $0.id == id }) { return i } }
            return nil
        }
        controlla(L.l("P di partenza la P0 sta sopra quella senza priorità", "P by default the P0 is above the one without priority"),
                  (posto(pb) ?? 99) < (posto(pa) ?? -1))
        dati.ordine = "nome"
        controlla(L.l("P in ordine di nome A sta sopra B, senza rileggere", "P by name A is above B, without reading again"),
                  dati.ordineAVista == "nome" && (posto(pa) ?? 99) < (posto(pb) ?? -1))


        dati.ordine = ""


        dati.perAreaScelto = nil
        let soloConPriorita = dati.ordineAVista == "priorita" && !dati.perArea
        dati.ordine = "nome"
        let perAreaConNome = dati.perArea
        dati.perAreaScelto = false
        let sceltaVince = !dati.perArea
        dati.ordine = ""
        controlla(L.l("P senza scelta: con Priorità una lista sola, con Nome per area; la scelta vince",
                      "P without a choice: one list with Priority, by area with Name; the choice wins"),
                  soloConPriorita && perAreaConNome && sceltaVince)
        let unaLista = dati.areeFiltrate



        let righeLista = unaLista.first?.progetti ?? []
        let postoP0 = righeLista.firstIndex { $0.id == pb }
        let sopra = postoP0.map { i in righeLista[..<i].allSatisfy { ($0.priorita_ordine ?? 4) <= 0 } } ?? false
        controlla(L.l("P senza aree una lista sola, la P0 sopra tutte le righe con una priorità più bassa",
                      "P without areas one single list, the P0 above every row with a lower priority"),
                  unaLista.count == 1 && unaLista.first?.nome == "" && sopra
                  && unaLista.first?.progetti.count == dati.areeOrdinate.flatMap(\.progetti).count)
        dati.perArea = true
        controlla(L.l("P di nuovo per area", "P by area again"), dati.areeFiltrate.allSatisfy { !$0.nome.isEmpty })
        var toccato = false
        withObservationTracking { _ = dati.riga(pb) } onChange: { toccato = true }
        dati.elenco = dati.elenco
        controlla(L.l("P lo stesso elenco non riscrive gli indici", "P the same list does not rewrite the indexes"), !toccato)
        dati.ordine = "nome"
        dati.ordine = "non-esiste"
        controlla(L.l("P un ordine che il comando non manda torna a quello di partenza", "P an order the command does not send goes back to the default"),
                  dati.ordineAVista == (dati.elenco?.ordine_di_partenza ?? "") && (posto(pb) ?? 99) < (posto(pa) ?? -1))
        dati.ordine = ""
        await dati.annullaUltimo(store)
        await rileggi()
        controlla(L.l("P Annulla toglie la priorità", "P Undo removes the priority"), dati.riga(pb)?.testata.priorita == nil)


        if let f = Motore.fileDelSegno {
            let fm = FileManager.default
            try? fm.removeItem(atPath: f)
            let tolto = !fm.fileExists(atPath: f)
            let passa = await dati.priorita(pa, 1, store)
            await rileggi()
            let tua = dati.riga(pa)?.testata.priorita?.tua == true
            let rimesso = fm.fileExists(atPath: f)
            chmod(f, 0o644)
            await dati.annullaUltimo(store)
            await rileggi()
            let modo = (try? fm.attributesOfItem(atPath: f)[.posixPermissions] as? Int) ?? 0
            controlla(L.l("P il segno tolto o aperto si riscrive prima del lancio: il gesto passa e l'Annulla anche",
                          "P the sign removed or opened is rewritten before the launch: the gesture and the Undo go through"),
                      tolto && passa && tua && rimesso && modo == 0o600 && dati.riga(pa)?.testata.priorita == nil)
        } else {
            controlla(L.l("P il file del segno ha un posto", "P the sign file has a place"), false)
        }


        let nomiP0 = ["First project with a long name · P0 inside", "Secondo · P1 · P0 dentro",
                      "Terzo progetto · P1 · P0 dentro", "Quarto progetto col nome · P0 dentro"]

        let xsP0: [CGFloat] = [10, 20, 30, 40]
        let ppP0 = FiguraPuntiProgetti.piani(xsP0, passo: 13)
        let postiP0 = FiguraPuntiProgetti.postiScritte(nomiP0, xsP0, ppP0, tutte: true, larghezza: 700, colonna: 84)
        let rr = postiP0.indices.map { i -> ClosedRange<CGFloat> in
            let w = FiguraPuntiProgetti.largaScritta(nomiP0[i])
            return postiP0[i].lato == 1 ? (xsP0[i] + 12)...(xsP0[i] + 12 + w) : (xsP0[i] - 12 - w)...(xsP0[i] - 12)
        }
        let siToccano = postiP0.indices.contains { i in postiP0.indices.contains { j in
            j > i && postiP0[i].piano == postiP0[j].piano && rr[i].overlaps(rr[j]) } }
        let senzaPosto = FiguraPuntiProgetti.postiScritte(nomiP0, xsP0, ppP0, tutte: false, larghezza: 700, colonna: 84)
        controlla(L.l("P nella riga P0 i quattro nomi si vedono e non si toccano (prima \(senzaPosto.filter { $0.lato != 0 }.count) su 4)",
                      "P in the P0 row the four names show and do not touch (before \(senzaPosto.filter { $0.lato != 0 }.count) of 4)"),
                  postiP0.allSatisfy { $0.lato != 0 } && !siToccano)

        controlla(L.l("P la testa prende il numero dalla frase di tutti i progetti", "P the head takes the number from the all-projects sentence"),
                  PaginaProgetti.numero("52 projects, including those inside programmes") == "52"
                  && PaginaProgetti.numero("one project") == nil
                  && dati.elenco?.conta_tutti.flatMap(PaginaProgetti.numero) != nil)

        let xs = (0..<233).map { CGFloat(($0 * 37) % 101) * 7 }
        let pp = FiguraPuntiProgetti.piani(xs, passo: 13)
        let coperti = xs.indices.contains { i in xs.indices.contains { j in j > i && pp[i] == pp[j] && abs(xs[i] - xs[j]) < 13 } }
        controlla(L.l("P i punti della figura non si coprono", "P the figure's dots never overlap"), !coperti && pp.count == 233)

        let ww = TaskSenzaProgettoVista.larghezze([40, 3, 1, 1, 1, 1, 1, 1], spazio: 300, minimo: 24)
        controlla(L.l("P la barra per area sta nel riquadro e nessun pezzo scende sotto 24", "P the by-area bar fits its box and no piece goes under 24"),
                  ww.reduce(0, +) <= 300.5 && ww.allSatisfy { $0 >= 23.99 } && ww[0] > ww[1])
        print(ok ? L.l("TUTTO OK", "ALL OK") : L.l("QUALCOSA NON VA", "SOMETHING IS WRONG"))
        return ok
    }
}
