import AppKit
import Foundation









@MainActor
enum ProvaDecidere {
    static func fai() async -> Bool {
        setvbuf(stdout, nil, _IONBF, 0)
        guard Bundle.main.bundleIdentifier != "local.sbk.secondbrain" else {
            print(L.l("RIFIUTO: la prova non gira dentro l'app installata", "REFUSE: the test does not run inside the installed app"))
            return false
        }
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
        Store.senzaCache = true
        let store = Store()
        let dati = ProgettiDati.condiviso
        var ok = true
        func controlla(_ nome: String, _ cond: Bool) { print(cond ? "OK  " : "NO  ", nome); if !cond { ok = false } }
        func nasce(_ nome: String) async -> String? {
            let r = await store.motore.chiedi(["progetti", "nasce", nome], scadenza: 60)
            return (try? JSONDecoder().decode(RispostaGesto.self, from: r.dati))?.id
        }
        func nuovaTask(_ titolo: String, _ progetto: String) async -> Bool {
            let r = await store.motore.chiedi(["cose", "nuova", titolo, "progetto=\(progetto)"], scadenza: 30)
            return (try? JSONDecoder().decode(EsitoCosa.self, from: r.dati))?.ok == true
        }

        func aspettaRilettura() async {
            for _ in 0..<1200 where dati.scrittoAlle != nil || dati.inLettura { try? await Task.sleep(for: .milliseconds(50)) }
        }
        func scheda(_ id: String) async -> SchedaProgetto? {
            dati.schede[id] = nil
            await dati.caricaScheda(id, store, anche: true, dopoUnGesto: true)
            return dati.schede[id]
        }


        guard let a = await nasce("To close with the tasks"), let b = await nasce("Da lasciare fermo") else {
            print(L.l("NO   i progetti di prova non sono nati", "NO   the test projects were not created"))
            return false
        }
        let taskNate = await nuovaTask("First test task", a)
        let taskNate2 = await nuovaTask("Second test task", a)
        controlla(L.l("D21 due task nate nel progetto", "D21 two tasks created in the project"), taskNate && taskNate2)
        await dati.carica(store, dopoUnGesto: true)
        controlla(L.l("D21 il progetto ha due task aperte", "D21 the project has two open tasks"),
                  (await scheda(a))?.task?.aperte?.count == 2)


        dati.scelte = [a: .chiudi("annullato"), b: .pausa]
        dati.confermateSparite = [a, b]
        dati.taskDecidere[a] = "non_serve"
        controlla(L.l("D21 la barra non conta le task di cui si è scelto («\(dati.taskNeiChiusi)»)",
                      "D21 the bar does not count the tasks already decided (“\(dati.taskNeiChiusi)”)"), dati.taskNeiChiusi == 0)
        await dati.confermaScelte(store)
        controlla(L.l("D21 conferma senza errori «\(dati.esito?.testo ?? "")»", "D21 confirm without errors “\(dati.esito?.testo ?? "")”"),
                  dati.esito?.errore != true)
        controlla(L.l("D21 «Scritte adesso» ha le due scelte (\(dati.scritteAdesso.count))", "D21 “Just written” has the two choices (\(dati.scritteAdesso.count))"),
                  Set(dati.scritteAdesso.map(\.id)) == [a, b] && dati.scritteAdesso.allSatisfy { !$0.annulla.isEmpty })
        controlla(L.l("D21 l'Annulla della riga d'esito le ha tutte e due", "D21 the outcome line's Undo has both"),
                  (dati.esito?.annulla.count ?? 0) == dati.scritteAdesso.flatMap(\.annulla).count)
        await aspettaRilettura()
        let dopoChiusura = await scheda(a)
        controlla(L.l("D21 il progetto è chiuso (\(dopoChiusura?.testata?.stato_s ?? "-"))", "D21 the project is closed (\(dopoChiusura?.testata?.stato_s ?? "-"))"),
                  dopoChiusura?.testata?.stato_s?.hasPrefix("chiuso:") == true)
        controlla(L.l("D21 le sue task non servono più, nella stessa conferma (aperte \(dopoChiusura?.task?.aperte?.count ?? -1))",
                      "D21 its tasks are no longer needed, in the same confirm (open \(dopoChiusura?.task?.aperte?.count ?? -1))"),
                  (dopoChiusura?.task?.aperte ?? []).isEmpty)
        controlla(L.l("D21 l'altro è in pausa", "D21 the other one is paused"), (await scheda(b))?.testata?.stato_s == "pausa")


        if let sa = dati.scritteAdesso.first(where: { $0.id == a }) {
            await dati.annullaScelta(sa, store)
            controlla(L.l("D21 Annulla della sola chiusura «\(dati.esito?.testo ?? "")»", "D21 Undo of the closing only “\(dati.esito?.testo ?? "")”"),
                      dati.esito?.errore != true)
            controlla(L.l("D21 nel riquadro resta solo la pausa", "D21 only the pause stays in the box"), dati.scritteAdesso.map(\.id) == [b])
            controlla(L.l("D21 l'Annulla della riga d'esito ha solo la pausa", "D21 the outcome line's Undo has only the pause"),
                      (dati.esito?.annulla ?? []) == (dati.scritteAdesso.first?.annulla ?? [["-"]]))
            await aspettaRilettura()
            let riaperto = await scheda(a)
            controlla(L.l("D21 il progetto è di nuovo aperto (\(riaperto?.testata?.stato_s ?? "-"))", "D21 the project is open again (\(riaperto?.testata?.stato_s ?? "-"))"),
                      riaperto?.testata?.stato_s == "aperto")
            controlla(L.l("D21 le sue due task sono di nuovo aperte (\(riaperto?.task?.aperte?.count ?? -1))",
                          "D21 its two tasks are open again (\(riaperto?.task?.aperte?.count ?? -1))"),
                      riaperto?.task?.aperte?.count == 2)
            controlla(L.l("D21 la pausa è rimasta", "D21 the pause stayed"), (await scheda(b))?.testata?.stato_s == "pausa")
        } else {
            controlla(L.l("D21 la chiusura ha il suo Annulla", "D21 the closing has its Undo"), false)
        }
        await dati.annullaUltimo(store)
        await aspettaRilettura()
        controlla(L.l("D21 l'Annulla della riga d'esito toglie la pausa", "D21 the outcome line's Undo removes the pause"),
                  (await scheda(b))?.testata?.stato_s == "aperto")
        controlla(L.l("D21 dopo l'Annulla il riquadro è vuoto", "D21 after Undo the box is empty"), dati.scritteAdesso.isEmpty)


        await dati.carica(store, dopoUnGesto: true)
        store.ricerca = ""
        store.sezione = .progetti
        dati.intero = nil
        controlla(L.l("D19 Progetti con l'elenco a vista: ⌘F alla ricerca della sezione", "D19 Projects with the list in view: ⌘F to the section search"),
                  RicercaBarra.cedeAProgetti(store))
        dati.intero = a
        controlla(L.l("D19 nella scheda intera: ⌘F alla barra laterale", "D19 in the full card: ⌘F to the sidebar"), !RicercaBarra.cedeAProgetti(store))
        dati.intero = nil
        store.sezione = .cose
        controlla(L.l("D19 in Attività: ⌘F alla barra laterale", "D19 in Tasks: ⌘F to the sidebar"), !RicercaBarra.cedeAProgetti(store))
        print(ok ? L.l("TUTTO OK", "ALL OK") : L.l("QUALCOSA NON VA", "SOMETHING IS WRONG"))
        return ok
    }
}
