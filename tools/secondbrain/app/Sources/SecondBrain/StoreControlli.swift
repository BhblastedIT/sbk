import AppKit











extension Store {

    nonisolated static let sonnoMassimoControlli: TimeInterval = 15 * 60

    nonisolated static let sonnoMinimoControlli: TimeInterval = 60


    nonisolated static func orologioServe(_ controlli: ControlliStato?, istantanea: Bool, senzaCache: Bool) -> Bool {
        !istantanea && !senzaCache && controlli?.acceso == true
    }



    nonisolated static func attesaControlli(sveglia: String?, adesso: Date) -> TimeInterval {
        guard let d = Quando.data(sveglia) else { return sonnoMassimoControlli }
        return min(max(d.timeIntervalSince(adesso), sonnoMinimoControlli), sonnoMassimoControlli)
    }


    nonisolated static func svegliaArrivata(_ sveglia: String?, adesso: Date) -> Bool {
        guard let d = Quando.data(sveglia) else { return false }
        return d <= adesso
    }


    func orologioControlli(_ stato: Stato) {
        let controlli = stato.controlli?.valore
        guard Store.orologioServe(controlli, istantanea: modoIstantanea, senzaCache: Store.senzaCache) else {
            fermaOrologioControlli()

            chiudiSeRestavaSoloPerIControlli()
            return
        }

        guard compitoControlli == nil else { return }
        compitoControlli = Task { [weak self] in
            while !Task.isCancelled {
                let sveglia = self?.stato?.controlli?.valore?.sveglia
                let attesa = Store.attesaControlli(sveglia: sveglia, adesso: Date())
                try? await Task.sleep(nanoseconds: UInt64(attesa * 1_000_000_000))
                guard !Task.isCancelled, let self else { return }

                guard Store.orologioServe(self.stato?.controlli?.valore, istantanea: self.modoIstantanea,
                                          senzaCache: Store.senzaCache) else {
                    self.compitoControlli = nil
                    return
                }
                if Store.svegliaArrivata(self.stato?.controlli?.valore?.sveglia, adesso: Date()) {

                    self.tocchiControlli += 1
                    _ = await self.motore.chiedi(["controlli", "tocca"], scadenza: 120)
                    await self.aggiorna(fresco: true)
                } else {

                    await self.aggiorna()
                }
            }
        }
    }



    nonisolated static func provaOrologio() -> [(String, Bool)] {
        let adesso = Date()
        let fra = { (s: TimeInterval) in Quando.parser.string(from: adesso.addingTimeInterval(s)) }
        let acceso = ControlliStato(acceso: true, sveglia: fra(300), fonti: nil)
        let spento = ControlliStato(acceso: false, sveglia: nil, fonti: nil)
        return [
            ("spento-senza-controlli", !orologioServe(nil, istantanea: false, senzaCache: false)),
            ("spento-interruttore", !orologioServe(spento, istantanea: false, senzaCache: false)),
            ("spento-istantanea", !orologioServe(acceso, istantanea: true, senzaCache: false)),
            ("spento-prove", !orologioServe(acceso, istantanea: false, senzaCache: true)),
            ("acceso", orologioServe(acceso, istantanea: false, senzaCache: false)),
            ("sveglia-5-minuti", abs(attesaControlli(sveglia: fra(300), adesso: adesso) - 300) < 2),
            ("tetto-15-minuti", attesaControlli(sveglia: fra(7200), adesso: adesso) == sonnoMassimoControlli),
            ("minimo-60-secondi", attesaControlli(sveglia: fra(-600), adesso: adesso) == sonnoMinimoControlli),
            ("senza-sveglia-tetto", attesaControlli(sveglia: nil, adesso: adesso) == sonnoMassimoControlli),
            ("sveglia-arrivata", svegliaArrivata(fra(-1), adesso: adesso) && !svegliaArrivata(fra(60), adesso: adesso)),
        ]
    }


    func fermaOrologioControlli() {
        compitoControlli?.cancel()
        compitoControlli = nil
    }










    nonisolated static func restaAFinestraChiusa(runVivo: Bool, scarichiVivi: Bool, lanciando: Bool,
                                                 controlliAccesi: Bool) -> Bool {
        runVivo || scarichiVivi || lanciando || controlliAccesi
    }


    nonisolated static func soloPerIControlli(finestraAperta: Bool, runVivo: Bool, scarichiVivi: Bool,
                                              lanciando: Bool) -> Bool {
        !finestraAperta && !runVivo && !scarichiVivi && !lanciando
    }


    var controlliAccesi: Bool {
        Store.orologioServe(stato?.controlli?.valore, istantanea: modoIstantanea, senzaCache: Store.senzaCache)
    }


    var restaAFinestraChiusa: Bool {
        Store.restaAFinestraChiusa(runVivo: runVivo != nil, scarichiVivi: !scarichiVivi.isEmpty, lanciando: lanciando,
                                   controlliAccesi: controlliAccesi)
    }


    var soloPerIControlli: Bool {
        Store.soloPerIControlli(finestraAperta: finestraAperta, runVivo: runVivo != nil,
                                scarichiVivi: !scarichiVivi.isEmpty, lanciando: lanciando)
    }



    func chiudiSeRestavaSoloPerIControlli() {
        guard !modoIstantanea, !Store.senzaCache, soloPerIControlli, !controlliAccesi else { return }

        guard !NSApp.windows.contains(where: { $0.isVisible }) else { return }
        NSApp.terminate(nil)
    }


    nonisolated static func provaFinestraChiusa() -> [(String, Bool)] {
        [
            ("chiusa-spenti-niente-vivo-si-chiude",
             !restaAFinestraChiusa(runVivo: false, scarichiVivi: false, lanciando: false, controlliAccesi: false)),
            ("chiusa-accesi-resta",
             restaAFinestraChiusa(runVivo: false, scarichiVivi: false, lanciando: false, controlliAccesi: true)),
            ("chiusa-run-vivo-resta-come-prima",
             restaAFinestraChiusa(runVivo: true, scarichiVivi: false, lanciando: false, controlliAccesi: false)),
            ("chiusa-scarico-vivo-resta-come-prima",
             restaAFinestraChiusa(runVivo: false, scarichiVivi: true, lanciando: false, controlliAccesi: false)),
            ("chiusa-lancio-resta-come-prima",
             restaAFinestraChiusa(runVivo: false, scarichiVivi: false, lanciando: true, controlliAccesi: false)),
            ("timer-salta-solo-per-i-controlli",
             soloPerIControlli(finestraAperta: false, runVivo: false, scarichiVivi: false, lanciando: false)),
            ("timer-gira-a-finestra-aperta",
             !soloPerIControlli(finestraAperta: true, runVivo: false, scarichiVivi: false, lanciando: false)),
            ("timer-gira-col-run-vivo",
             !soloPerIControlli(finestraAperta: false, runVivo: true, scarichiVivi: false, lanciando: false)),
        ]
    }
}
