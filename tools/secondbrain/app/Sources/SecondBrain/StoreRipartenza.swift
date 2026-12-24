import Foundation













extension Store {

    nonisolated static let sonnoMinimoRipartenza: TimeInterval = 60

    nonisolated static let sonnoPredefinitoRipartenza: TimeInterval = 10 * 60


    nonisolated static func orologioRipartenzaServe(_ r: RipartenzaStato?, istantanea: Bool, senzaCache: Bool) -> Bool {
        !istantanea && !senzaCache && r?.stato == "aspetta"
    }



    nonisolated static func attesaRipartenza(prossimo: String?, ogniS: Double?, adesso: Date) -> TimeInterval {
        let tetto = max(ogniS ?? sonnoPredefinitoRipartenza, sonnoMinimoRipartenza)
        guard let d = Quando.data(prossimo) else { return tetto }
        return min(max(d.timeIntervalSince(adesso), sonnoMinimoRipartenza), tetto)
    }


    nonisolated static func ripartenzaChiedeLoStato(lettoAlle: Date?, dormitoDa: Date) -> Bool {
        guard let l = lettoAlle else { return true }
        return l <= dormitoDa
    }


    func orologioRipartenza(_ stato: Stato) {
        guard Store.orologioRipartenzaServe(stato.ripartenza?.valore, istantanea: modoIstantanea,
                                            senzaCache: Store.senzaCache) else {
            fermaOrologioRipartenza()
            return
        }

        guard compitoRipartenza == nil else { return }
        compitoRipartenza = Task { [weak self] in
            while !Task.isCancelled {
                let r = self?.stato?.ripartenza?.valore
                let dormitoDa = Date()
                let attesa = Store.attesaRipartenza(prossimo: r?.prossimo_sguardo, ogniS: r?.ogni_s, adesso: dormitoDa)
                try? await Task.sleep(nanoseconds: UInt64(attesa * 1_000_000_000))
                guard !Task.isCancelled, let self else { return }

                guard Store.orologioRipartenzaServe(self.stato?.ripartenza?.valore, istantanea: self.modoIstantanea,
                                                    senzaCache: Store.senzaCache) else {
                    self.compitoRipartenza = nil
                    return
                }
                if Store.ripartenzaChiedeLoStato(lettoAlle: self.lettoAlle, dormitoDa: dormitoDa) {
                    self.sguardiRipartenza += 1
                    await self.aggiorna()
                }
            }
        }
    }


    func fermaOrologioRipartenza() {
        compitoRipartenza?.cancel()
        compitoRipartenza = nil
    }



    nonisolated static func provaRipartenza() -> [(String, Bool)] {
        let adesso = Date()
        let fra = { (s: TimeInterval) in Quando.parser.string(from: adesso.addingTimeInterval(s)) }
        let aspetta = RipartenzaStato(stato: "aspetta", ogni_s: 600, prossimo_sguardo: fra(300))
        let righe: [(String, Bool)] = [
            ("ripartenza-spenta-senza-campo", !orologioRipartenzaServe(nil, istantanea: false, senzaCache: false)),
            ("ripartenza-spenta-se-non-aspetta",
             ["spenta", "niente", "lanciata", "in_corso", "finita", "tetto", "scaduta", "fermata"].allSatisfy {
                 !orologioRipartenzaServe(RipartenzaStato(stato: $0), istantanea: false, senzaCache: false)
             }),
            ("ripartenza-spenta-istantanea", !orologioRipartenzaServe(aspetta, istantanea: true, senzaCache: false)),
            ("ripartenza-spenta-prove", !orologioRipartenzaServe(aspetta, istantanea: false, senzaCache: true)),
            ("ripartenza-accesa-se-aspetta", orologioRipartenzaServe(aspetta, istantanea: false, senzaCache: false)),
            ("ripartenza-dorme-fino-al-prossimo-sguardo",
             abs(attesaRipartenza(prossimo: fra(300), ogniS: 600, adesso: adesso) - 300) < 2),
            ("ripartenza-mai-oltre-ogni-s", attesaRipartenza(prossimo: fra(7200), ogniS: 600, adesso: adesso) == 600),
            ("ripartenza-minimo-60-secondi",
             attesaRipartenza(prossimo: fra(-600), ogniS: 600, adesso: adesso) == sonnoMinimoRipartenza),
            ("ripartenza-senza-prossimo-ogni-s", attesaRipartenza(prossimo: nil, ogniS: 900, adesso: adesso) == 900),
            ("ripartenza-senza-ogni-s-dieci-minuti",
             attesaRipartenza(prossimo: nil, ogniS: nil, adesso: adesso) == sonnoPredefinitoRipartenza),
            ("ripartenza-chiede-se-nessuno-ha-letto",
             ripartenzaChiedeLoStato(lettoAlle: adesso.addingTimeInterval(-30), dormitoDa: adesso)),
            ("ripartenza-non-chiede-se-ha-letto-il-timer",
             !ripartenzaChiedeLoStato(lettoAlle: adesso.addingTimeInterval(30), dormitoDa: adesso)),
        ]
        return righe
    }
}
