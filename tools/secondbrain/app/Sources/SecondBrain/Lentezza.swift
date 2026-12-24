import Foundation
import os



















enum Lentezza {
    static let sottosistema = "local.sbk.secondbrain"
    static let firma = OSSignposter(subsystem: sottosistema, category: .pointsOfInterest)
    static let log = Logger(subsystem: sottosistema, category: "lentezza")

    static func ms(_ d: Duration) -> Int {
        Int(d.components.seconds * 1000 + d.components.attoseconds / 1_000_000_000_000_000)
    }

    static func ms(da inizio: ContinuousClock.Instant) -> Int { ms(ContinuousClock.now - inizio) }


    static func riga(_ testo: String) {
        log.notice("\(testo, privacy: .public)")
    }




    static func verbo(_ argomenti: [String]) -> String {
        guard let primo = argomenti.first else { return "?" }
        guard argomenti.count > 1 else { return primo }
        let secondo = argomenti[1]
        let corta = secondo.count <= 24 && secondo.range(of: #"^(--)?[a-z][a-z-]*$"#, options: .regularExpression) != nil
        return corta ? "\(primo) \(secondo)" : primo
    }


    static func decodifica<T: Decodable>(_ tipo: T.Type, _ dati: Data, _ cosa: String) -> T? {
        let inizio = ContinuousClock.now
        let v = try? JSONDecoder().decode(tipo, from: dati)
        riga("decodifica \(cosa) ms=\(ms(da: inizio)) byte=\(dati.count) principale=\(Thread.isMainThread ? "si" : "no")")
        return v
    }



    static func fuori<T>(_ lavoro: @escaping @Sendable () -> T) async -> T {


        await Task.detached(priority: .userInitiated) { Pacco(valore: lavoro()) }.value.valore
    }

    struct Pacco<T>: @unchecked Sendable {
        let valore: T
    }


    static func impronta(_ dati: Data) -> Int {
        var h = Hasher()
        dati.withUnsafeBytes { h.combine(bytes: $0) }
        return h.finalize()
    }
}










@MainActor
enum MisuraProgetti {
    private static var entrata: ContinuousClock.Instant?
    private static var corpi: [String: Int] = [:]

    private static var clicInCorso = false

    static func entra() { entrata = .now }

    static func primoDisegno() {
        guard let e = entrata else { return }
        entrata = nil
        quandoLibero { Lentezza.riga("progetti primo_disegno ms=\(Lentezza.ms(da: e)) corpi=\(svuota())") }
    }

    static func elencoMesso() {
        let inizio = ContinuousClock.now
        quandoLibero { Lentezza.riga("progetti elenco_messo filo_libero_ms=\(Lentezza.ms(da: inizio)) corpi=\(svuota())") }
    }


    static func clic(_ cosa: String) {
        guard !clicInCorso else { return }
        clicInCorso = true
        svuota()
        let inizio = ContinuousClock.now
        quandoLibero {
            clicInCorso = false
            Lentezza.riga("progetti clic \(cosa) filo_libero_ms=\(Lentezza.ms(da: inizio)) corpi=\(svuota())")
        }
    }

    static func corpo(_ nome: StaticString) {
        Lentezza.firma.emitEvent("corpo", "\(nome)")
        corpi["\(nome)", default: 0] += 1
    }


    @discardableResult
    private static func svuota() -> String {
        let s = corpi.sorted { $0.key < $1.key }.map { "\($0.key):\($0.value)" }.joined(separator: ",")
        corpi = [:]
        return s.isEmpty ? "0" : s
    }


    private static func quandoLibero(_ fatto: @escaping @MainActor () -> Void) {
        guard let o = CFRunLoopObserverCreateWithHandler(nil, CFRunLoopActivity.beforeWaiting.rawValue, false, CFIndex.max, { _, _ in
            MainActor.assumeIsolated { fatto() }
        }) else { return }
        CFRunLoopAddObserver(CFRunLoopGetMain(), o, .commonModes)
    }
}





final class Sorvegliante: @unchecked Sendable {
    static let condiviso = Sorvegliante()

    static let soglia: UInt64 = 250
    static let passo: DispatchTimeInterval = .milliseconds(100)

    private let coda = DispatchQueue(label: "local.sbk.secondbrain.sorvegliante", qos: .utility)
    private var timer: DispatchSourceTimer?

    private var inViaggio = false
    private let stato = OSAllocatedUnfairLock(initialState: (attivo: true, fermi: 0, peggiore: UInt64(0)))

    @MainActor static var sezione: () -> String = { "?" }


    var fermi: (volte: Int, peggiore: UInt64) { stato.withLock { ($0.fermi, $0.peggiore) } }


    func attivo(_ si: Bool) {
        coda.async { [self] in
            let era = stato.withLock { s -> Bool in
                let e = s.attivo
                s.attivo = si
                return e
            }
            guard let t = timer, era != si else { return }
            if si { t.resume() } else { t.suspend() }
        }
    }


    var sospeso: Bool { stato.withLock { !$0.attivo } }

    func avvia() {
        coda.async { [self] in
            guard timer == nil else { return }
            let t = DispatchSource.makeTimerSource(queue: coda)
            t.schedule(deadline: .now() + 1, repeating: Self.passo, leeway: .milliseconds(30))
            t.setEventHandler { [weak self] in self?.giro() }
            t.resume()
            timer = t

            if !stato.withLock({ $0.attivo }) { t.suspend() }
        }
    }

    private func giro() {
        guard !inViaggio, stato.withLock({ $0.attivo }) else { return }
        inViaggio = true
        let partito = DispatchTime.now().uptimeNanoseconds
        DispatchQueue.main.async { [self] in
            let attesa = (DispatchTime.now().uptimeNanoseconds - partito) / 1_000_000
            if attesa > Self.soglia {
                let sezione = MainActor.assumeIsolated { Sorvegliante.sezione() }
                stato.withLock {
                    $0.fermi += 1
                    $0.peggiore = max($0.peggiore, attesa)
                }
                Lentezza.firma.emitEvent("filo_fermo", "\(attesa) ms \(sezione, privacy: .public)")
                Lentezza.riga("filo_fermo ms=\(attesa) sezione=\(sezione)")
            }
            coda.async { self.inViaggio = false }
        }
    }
}
