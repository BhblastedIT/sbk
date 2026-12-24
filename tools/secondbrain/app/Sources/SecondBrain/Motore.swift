import Foundation
import os









struct Motore {
    let radice: String

    struct Risposta {
        let dati: Data
        let errori: String
        let codice: Int32
        let scaduto: Bool



        var rifiutataNelBanco = false




        var lingua: String? = nil
    }

    private static let coda = DispatchQueue(label: "local.sbk.secondbrain.motore", qos: .userInitiated,
                                            attributes: .concurrent)


    private static let fatte = OSAllocatedUnfairLock(initialState: [String]())
    static var chiamate: [String] { fatte.withLock { $0 } }












    static var segno: String? { segnoPronto() }


    private static let cartellaDeiSegni: URL? = {
        var buf = [CChar](repeating: 0, count: Int(PATH_MAX))
        guard confstr(_CS_DARWIN_USER_TEMP_DIR, &buf, buf.count) > 0 else { return nil }
        return URL(fileURLWithPath: String(cString: buf)).appendingPathComponent("secondbrain-segni")
    }()


    private static let valoreDelSegno: String? = {
        guard let cartella = cartellaDeiSegni else { return nil }
        let fm = FileManager.default
        let pid = ProcessInfo.processInfo.processIdentifier

        for nome in (try? fm.contentsOfDirectory(atPath: cartella.path)) ?? [] {
            if let altro = Int32(nome), altro != pid, kill(altro, 0) != 0, errno == ESRCH {
                try? fm.removeItem(at: cartella.appendingPathComponent(nome))
            }
        }
        return (UUID().uuidString + UUID().uuidString).replacingOccurrences(of: "-", with: "").lowercased()
    }()


    static var fileDelSegno: String? {
        cartellaDeiSegni?.appendingPathComponent("\(ProcessInfo.processInfo.processIdentifier)").path
    }


    private static let scritturaSegno = OSAllocatedUnfairLock()



    static func segnoPronto() -> String? {
        guard let cartella = cartellaDeiSegni, let valore = valoreDelSegno else { return nil }
        let pid = ProcessInfo.processInfo.processIdentifier
        let ok = scritturaSegno.withLock { () -> Bool in
            if fileDelSegnoGiusto(cartella: cartella, pid: pid, valore: valore) { return true }
            return scriviSegno(cartella: cartella, pid: pid, valore: valore)
        }
        return ok ? "\(pid):\(valore)" : nil
    }


    private static func fileDelSegnoGiusto(cartella: URL, pid: Int32, valore: String) -> Bool {
        var sc = stat()
        guard lstat(cartella.path, &sc) == 0, (sc.st_mode & S_IFMT) == S_IFDIR, sc.st_uid == getuid(),
              (sc.st_mode & 0o077) == 0 else { return false }
        let percorso = cartella.appendingPathComponent("\(pid)").path
        var sf = stat()
        guard lstat(percorso, &sf) == 0, (sf.st_mode & S_IFMT) == S_IFREG, sf.st_uid == getuid(),
              (sf.st_mode & 0o777) == 0o600,
              let dati = FileManager.default.contents(atPath: percorso) else { return false }
        return String(decoding: dati, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines) == valore
    }



    private static func scriviSegno(cartella: URL, pid: Int32, valore: String) -> Bool {
        let fm = FileManager.default
        do {
            try fm.createDirectory(at: cartella, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
        } catch {
            return false
        }
        var sc = stat()
        guard lstat(cartella.path, &sc) == 0, (sc.st_mode & S_IFMT) == S_IFDIR, sc.st_uid == getuid() else { return false }
        if (sc.st_mode & 0o077) != 0, chmod(cartella.path, 0o700) != 0 { return false }
        let finale = cartella.appendingPathComponent("\(pid)").path
        let accanto = cartella.appendingPathComponent(".\(pid).nuovo").path
        unlink(accanto)
        let fd = open(accanto, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0o600)
        guard fd >= 0 else { return false }
        let byte = Array(valore.utf8)
        let scritti = byte.withUnsafeBytes { write(fd, $0.baseAddress, $0.count) }

        let ok = scritti == byte.count && fchmod(fd, 0o600) == 0
        close(fd)
        guard ok, rename(accanto, finale) == 0 else {
            unlink(accanto)
            return false
        }
        return true
    }

    var esiste: Bool {
        FileManager.default.fileExists(atPath: radice + "/tools/secondbrain/sb-app.py")
    }

    func chiedi(_ argomenti: [String], scadenza: TimeInterval = 60) async -> Risposta {

        let chiesta = ContinuousClock.now
        return await withCheckedContinuation { cont in
            Motore.coda.async {
                cont.resume(returning: esegui(argomenti, scadenza: scadenza, chiesta: chiesta))
            }
        }
    }



    func chiediSubito(_ argomenti: [String], scadenza: TimeInterval = 8) -> Risposta {
        esegui(argomenti, scadenza: scadenza, chiesta: ContinuousClock.now)
    }






    nonisolated(unsafe) static var finto: (@Sendable ([String]) -> Risposta?)?










    static let verbiAmmessiNelBanco: Set<String> = []


    private static let scenaInCorso = OSAllocatedUnfairLock(initialState: "before the scenes")
    static func scenaDelBanco(_ nome: String) { scenaInCorso.withLock { $0 = nome } }


    static let cartellaDelBanco: String? = {
        let a = CommandLine.arguments
        guard let i = a.firstIndex(of: "--istantanea"), i + 1 < a.count else { return nil }
        return a[i + 1]
    }()





    static func rifiutoNelBanco(_ argomenti: [String]) -> Risposta? {
        guard Store.bancoConStatoFinto, !verbiAmmessiNelBanco.contains(argomenti.first ?? "") else { return nil }
        let verbo = argomenti.prefix(2).joined(separator: " ")
        if let cartella = cartellaDelBanco {
            let f = DateFormatter()
            f.dateFormat = "HH:mm:ss"
            f.locale = Locale(identifier: "en_US_POSIX")
            scenaInCorso.withLock { scena in
                let riga = Data("\(f.string(from: Date()))\t\(verbo)\t\(scena)\n".utf8)
                let url = URL(fileURLWithPath: cartella).appendingPathComponent("verbi-rifiutati.txt")
                if let h = try? FileHandle(forWritingTo: url) {
                    _ = try? h.seekToEnd()
                    try? h.write(contentsOf: riga)
                    try? h.close()
                } else {
                    try? riga.write(to: url)
                }
            }
        }
        return Risposta(dati: Data(), errori: "bench: \(verbo) doesn't go to the engine", codice: 75, scaduto: false,
                        rifiutataNelBanco: true)
    }

    private func esegui(_ argomenti: [String], scadenza: TimeInterval, chiesta: ContinuousClock.Instant) -> Risposta {
        if let rifiuto = Motore.rifiutoNelBanco(argomenti) { return rifiuto }
        Motore.fatte.withLock { $0.append(argomenti.prefix(2).joined(separator: " ")) }


        let verbo = Lentezza.verbo(argomenti)
        let partenza = ContinuousClock.now
        let idFirma = Lentezza.firma.makeSignpostID()
        let intervallo = Lentezza.firma.beginInterval("motore", id: idFirma, "\(verbo, privacy: .public)")
        func misura(_ r: Risposta) -> Risposta {
            Lentezza.firma.endInterval("motore", intervallo)
            Lentezza.riga("motore \(verbo) attesa_coda_ms=\(Lentezza.ms(partenza - chiesta)) durata_ms=\(Lentezza.ms(da: partenza)) "
                + "byte=\(r.dati.count) codice=\(r.codice) scaduto=\(r.scaduto ? "si" : "no")")
            return r
        }
        if let finto = Motore.finto, let r = finto(argomenti) { return misura(r) }
        return misura(lancia(argomenti, scadenza: scadenza))
    }

    private func lancia(_ argomenti: [String], scadenza: TimeInterval) -> Risposta {
        let p = Process()
        let venv = radice + "/.venv/bin/python"

        let script = FileManager.default.fileExists(atPath: radice + "/tools/secondbrain/sb-motore.py")
            ? "tools/secondbrain/sb-motore.py" : "tools/secondbrain/sb-app.py"
        let conVenv = FileManager.default.isExecutableFile(atPath: venv)
        if conVenv {
            p.executableURL = URL(fileURLWithPath: venv)
            p.arguments = [script] + argomenti
        } else {
            p.executableURL = URL(fileURLWithPath: "/usr/bin/env")
            p.arguments = ["uv", "run", "python", script] + argomenti
        }
        p.currentDirectoryURL = URL(fileURLWithPath: radice)
        var env = ProcessInfo.processInfo.environment
        let casa = NSHomeDirectory()

        env["PATH"] = "\(casa)/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
        env["LANG"] = env["LANG"] ?? "en_US.UTF-8"



        let lingua = L.corrente

        env["SB_LINGUA"] = L.corrente


        env["SB_APP_RUN_UNICO"] = "1"


        env["SB_APP_FRASE_CODICE"] = "1"



        if conVenv, let segno = Motore.segno { env["SB_APP_SEGNO"] = segno } else { env.removeValue(forKey: "SB_APP_SEGNO") }
        p.environment = env
        let out = Pipe()
        let err = Pipe()
        p.standardOutput = out
        p.standardError = err
        p.standardInput = FileHandle.nullDevice
        do {
            try p.run()
        } catch {

            let perche = error.localizedDescription
            return Risposta(dati: Data(), errori: L.l("il motore non parte: \(perche)", "the engine does not start: \(perche)"), codice: -1,
                            scaduto: false)
        }
        var dati = Data()
        var errori = Data()
        let gruppo = DispatchGroup()
        gruppo.enter()
        DispatchQueue.global(qos: .userInitiated).async {
            dati = out.fileHandleForReading.readDataToEndOfFile()
            gruppo.leave()
        }
        gruppo.enter()
        DispatchQueue.global(qos: .utility).async {
            errori = err.fileHandleForReading.readDataToEndOfFile()
            gruppo.leave()
        }
        let scaduto = gruppo.wait(timeout: .now() + scadenza) == .timedOut
        if scaduto {
            p.terminate()
            _ = gruppo.wait(timeout: .now() + 5)
        }
        p.waitUntilExit()
        return Risposta(dati: dati, errori: String(data: errori, encoding: .utf8) ?? "", codice: p.terminationStatus,
                        scaduto: scaduto, lingua: lingua)
    }
}



final class Osservatore {
    private var sorgenti: [DispatchSourceFileSystemObject] = []
    private let quando: () -> Void

    init(percorsi: [String], quando: @escaping () -> Void) {
        self.quando = quando
        for percorso in percorsi {
            let fd = open(percorso, O_EVTONLY)
            guard fd >= 0 else { continue }
            let s = DispatchSource.makeFileSystemObjectSource(fileDescriptor: fd,
                                                              eventMask: [.write, .extend, .rename, .delete],
                                                              queue: .main)
            s.setEventHandler { [weak self] in self?.quando() }
            s.setCancelHandler { close(fd) }
            s.resume()
            sorgenti.append(s)
        }
    }

    deinit { ferma() }

    func ferma() {
        sorgenti.forEach { $0.cancel() }
        sorgenti.removeAll()
    }
}



final class CodaFile {
    struct Riga: Identifiable, Hashable {
        let id: Int
        let testo: String
    }

    private(set) var righe: [Riga] = []
    private var letti: UInt64 = 0
    private var resto = Data()
    private var numero = 0
    let percorso: String
    private let tetto = 3000

    init(percorso: String) {
        self.percorso = percorso
    }


    @discardableResult
    func leggi() -> Bool {
        guard let fh = FileHandle(forReadingAtPath: percorso) else { return false }
        defer { try? fh.close() }
        let fine = (try? fh.seekToEnd()) ?? 0
        if fine < letti {

            letti = 0
            resto = Data()
            righe = []
        }
        if letti == 0 && fine > 256 * 1024 {
            letti = fine - 256 * 1024
        }
        try? fh.seek(toOffset: letti)
        let nuovo = (try? fh.readToEnd()) ?? Data()
        guard !nuovo.isEmpty else { return false }
        letti += UInt64(nuovo.count)
        resto.append(nuovo)
        guard let ultimoACapo = resto.lastIndex(of: 0x0A) else { return false }
        let intere = resto[resto.startIndex...ultimoACapo]
        resto = Data(resto[resto.index(after: ultimoACapo)...])
        let testo = String(decoding: intere, as: UTF8.self)
        var nuove: [Riga] = []
        for linea in testo.split(separator: "\n", omittingEmptySubsequences: false).dropLast() {
            numero += 1
            nuove.append(Riga(id: numero, testo: Pulizia.riga(String(linea))))
        }
        righe.append(contentsOf: nuove)
        if righe.count > tetto { righe.removeFirst(righe.count - tetto) }
        return !nuove.isEmpty
    }
}




enum Pulizia {
    private static let regole: [(NSRegularExpression, String)] = [
        (#"eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]*"#, "<jwt>"),
        (#"eyJ[A-Za-z0-9_\-\.]{6,}"#, "<jwt>"),
        (#"(?i)(bearer\s+)[^\s)"']{6,}"#, "$1<x>"),
        (#"xox[abposr]-[A-Za-z0-9\-]+"#, "<slack-token>"),
        (#"(gh[pousr]_|github_pat_)[A-Za-z0-9_]+"#, "<gh-token>"),
        (#"sk-[A-Za-z0-9_\-]{10,}"#, "<sk-key>"),
        (#"(?i)(token|key|secret|password|cookie|authorization|api[_-]?key)(\s*[=:]\s*)(["']?)[^\s"',;}]{8,}"#, "$1$2$3<x>"),
        (#"\b[A-Za-z0-9_\-]{40,}\b"#, L.l("<lungo>", "<long>")),
    ].compactMap { modello, sost in
        (try? NSRegularExpression(pattern: modello)).map { ($0, sost) }
    }

    static func riga(_ s: String) -> String {
        var out = s
        for (rx, sost) in regole {
            out = rx.stringByReplacingMatches(in: out, range: NSRange(out.startIndex..., in: out), withTemplate: sost)
        }
        return out
    }
}
