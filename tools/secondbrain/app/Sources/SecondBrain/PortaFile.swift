import AppKit
import AVFoundation
import SwiftUI
import UniformTypeIdentifiers








extension View {

    func portaFile() -> some View { modifier(PortaFileModificatore()) }
}

struct PortaFileModificatore: ViewModifier {
    @State private var sopra = false

    func body(content: Content) -> some View {
        let audio = AudioStore.condiviso
        content

            .dropDestination(for: URL.self) { urls, _ in
                let file = urls.filter(\.isFileURL)
                guard !file.isEmpty else { return false }
                audio.accetta(file)
                return true
            } isTargeted: { dentro in
                sopra = dentro
                audio.fileSopra = dentro
            }
            .overlay {
                if sopra || audio.fileSopra { RiquadroRilascia() }
            }
    }
}


struct RiquadroRilascia: View {
    var body: some View {
        let audio = AudioStore.condiviso
        RoundedRectangle(cornerRadius: Raggio.riquadro)
            .strokeBorder(Color.accentColor, style: StrokeStyle(lineWidth: 2, dash: [6, 4]))
            .background(RoundedRectangle(cornerRadius: Raggio.riquadro).fill(Superficie.selezione))
            .overlay {
                Label(audio.tSeC_e("file_rilascia").isEmpty ? audio.t("file_trascina") : audio.t("file_rilascia"),
                      systemImage: "square.and.arrow.down")
                    .font(Testo.nome)
                    .foregroundStyle(Color.accentColor)
            }
            .padding(Spazio.fratelli)
            .allowsHitTesting(false)
    }
}



struct PulsanteAggiungiFile: View {
    @Environment(Store.self) private var store

    var body: some View {
        let audio = AudioStore.condiviso
        Button {
            guard !store.modoIstantanea else { return }
            let pannello = NSOpenPanel()
            pannello.canChooseFiles = true
            pannello.canChooseDirectories = false
            pannello.allowsMultipleSelection = true
            pannello.allowedContentTypes = PulsanteAggiungiFile.tipi
            pannello.message = audio.tSeC_e("file_trascina")
            if pannello.runModal() == .OK { audio.accetta(pannello.urls) }
        } label: {
            Label(audio.t("azione_aggiungi_file"), systemImage: "plus")
        }
        .help(audio.tSeC_e("file_trascina"))
    }

    static let tipi: [UTType] = [.audio, .movie, .plainText] + ["srt", "vtt", "opus", "m4a", "caf"].compactMap {
        UTType(filenameExtension: $0)
    }
}



struct SchedaInArrivo: View {
    @Environment(Store.self) private var store

    var body: some View {
        let audio = AudioStore.condiviso
        if !audio.inArrivo.isEmpty {
            VStack(alignment: .leading, spacing: Spazio.fratelli) {
                Text(audio.inArrivo.count == 1 ? audio.t("file_in_arrivo_uno")
                     : audio.t("file_in_arrivo_n", ["n": "\(audio.inArrivo.count)"]))
                    .font(Testo.titoloGruppo)
                ForEach(audio.inArrivo, id: \.self) { u in
                    HStack(spacing: Spazio.simboloTesto) {
                        Image(systemName: SchedaInArrivo.simbolo(u))
                            .foregroundStyle(.secondary)
                            .frame(width: Spazio.colonnaSimbolo)
                        Text(u.lastPathComponent).font(Testo.corpo).lineLimit(1).truncationMode(.middle)
                        Spacer(minLength: Spazio.fratelli)
                        Button {
                            audio.lascia(u)
                        } label: {
                            Image(systemName: "xmark.circle.fill").foregroundStyle(.tertiary)
                        }
                        .buttonStyle(.plain)
                        .help(audio.tSeC_e("azione_lascia"))
                    }
                }
                Text(audio.tSeC_e("file_cosa_avrai").isEmpty ? audio.t("voci_non_separate") : audio.t("file_cosa_avrai"))
                    .font(Testo.secondario)
                    .foregroundStyle(.secondary)
                HStack(spacing: Spazio.fratelli) {
                    Button(audio.t("azione_aggiungi_trascrivi")) {
                        Task { await audio.portaDentro(trascrivi: true, store) }
                    }
                    .buttonStyle(.borderedProminent)
                    Button(audio.t("azione_aggiungi_dopo")) {
                        Task { await audio.portaDentro(trascrivi: false, store) }
                    }
                    Button(audio.t("azione_lascia")) { audio.lascia() }
                        .buttonStyle(.borderless)
                    if audio.portoDentro { ProgressView().controlSize(.small) }
                }
                .disabled(audio.portoDentro)
            }
            .padding(Spazio.interno)
            .background(RoundedRectangle(cornerRadius: Raggio.riquadro).fill(Superficie.riquadro))
        }
    }


    static func simbolo(_ u: URL) -> String {
        guard let t = UTType(filenameExtension: u.pathExtension.lowercased()) else { return "doc" }
        if t.conforms(to: .movie) { return "film" }
        if t.conforms(to: .audio) { return "waveform" }
        return "doc.text"
    }
}



struct EsitiPorta: View {
    var body: some View {
        let audio = AudioStore.condiviso
        if !audio.esitiPorta.isEmpty || !audio.fraseEsitoPorta.isEmpty {
            VStack(alignment: .leading, spacing: Spazio.righeTesto) {
                if !audio.fraseEsitoPorta.isEmpty { Text(audio.fraseEsitoPorta).font(Testo.corpo) }
                ForEach(audio.esitiPorta, id: \.chiave) { e in
                    HStack(spacing: Spazio.simboloTesto) {
                        Image(systemName: EsitiPorta.simbolo(e.esito ?? ""))
                            .foregroundStyle(EsitiPorta.tinta(e.esito ?? ""))
                            .frame(width: Spazio.colonnaSimbolo)
                        Text(e.nome ?? "").font(Testo.corpo).lineLimit(1).truncationMode(.middle)
                        if let m = e.messaggio, !m.isEmpty {
                            Text(m).font(Testo.secondario).foregroundStyle(.secondary)
                        } else if let parola = EsitiPorta.chiave(e.esito ?? "") {
                            Text(audio.t(parola)).font(Testo.secondario).foregroundStyle(.secondary)
                        }
                    }
                }
            }
        }
    }

    static func simbolo(_ esito: String) -> String {
        switch esito {
        case "entrato": "checkmark.circle.fill"
        case "gia_c_era": "equal.circle"
        default: "exclamationmark.circle"
        }
    }

    static func tinta(_ esito: String) -> Color {
        switch esito {
        case "entrato": .green
        case "gia_c_era": .secondary
        default: .orange
        }
    }


    static func chiave(_ esito: String) -> String? {
        switch esito {
        case "formato": "file_formato"
        default: nil
        }
    }
}



struct ProvaPortaFile: View {
    var body: some View {
        let audio = AudioStore.condiviso
        ScrollView {
            VStack(alignment: .leading, spacing: Spazio.sezioni) {
                HStack(spacing: Spazio.fratelli) {
                    PulsanteAggiungiFile()
                    Text(audio.t("file_trascina")).font(Testo.secondario).foregroundStyle(.secondary)
                }
                SchedaInArrivo()
                EsitiPorta()
                LettoreZona(file: ProcessInfo.processInfo.environment["SB_AUDIO_LETTORE"] ?? "/nessun-file/memo.m4a")
                RoundedRectangle(cornerRadius: Raggio.riquadro)
                    .fill(Superficie.riquadro)
                    .frame(height: 120)
                    .overlay { RiquadroRilascia() }
            }
            .frame(maxWidth: 640, alignment: .leading)
            .padding(Spazio.margine)
        }
    }
}




struct LettoreZona: View {
    let file: String
    var da: Double? = nil
    @State private var lettore: AVPlayer?
    @State private var suona = false
    @State private var secondi: Double = 0
    @State private var durata: Double = 0
    @State private var osservatore: Any?

    var body: some View {
        let audio = AudioStore.condiviso
        let c_e = FileManager.default.fileExists(atPath: file)
        HStack(spacing: Spazio.fratelli) {
            Button {
                suona ? ferma() : parti()
            } label: {
                let pausa = audio.tSeC_e("azione_pausa")
                if suona {
                    if pausa.isEmpty { Image(systemName: "pause.fill") } else { Label(pausa, systemImage: "pause.fill") }
                } else {
                    Label(audio.t("azione_ascolta"), systemImage: "play.fill")
                }
            }
            .disabled(!c_e)
            if durata > 0 {
                Text("\(LettoreZona.minuti(secondi)) / \(LettoreZona.minuti(durata))")
                    .font(Testo.cifreInColonna)
                    .foregroundStyle(.secondary)
            }
        }
        .onReceive(NotificationCenter.default.publisher(for: AVPlayerItem.didPlayToEndTimeNotification)) { nota in
            if (nota.object as? AVPlayerItem) === lettore?.currentItem { suona = false }
        }
        .onDisappear { ferma() }
    }

    private func parti() {
        if lettore == nil {
            let l = AVPlayer(url: URL(fileURLWithPath: file))
            lettore = l
            osservatore = l.addPeriodicTimeObserver(forInterval: CMTime(seconds: 0.5, preferredTimescale: 10), queue: .main) { t in
                MainActor.assumeIsolated {
                    secondi = t.seconds.isFinite ? t.seconds : 0
                    if let d = l.currentItem?.duration.seconds, d.isFinite { durata = d }
                }
            }
            if let da { l.seek(to: CMTime(seconds: da, preferredTimescale: 10)) }
        }
        if let l = lettore, let fine = l.currentItem?.duration, fine.isNumeric, l.currentTime().seconds >= fine.seconds - 0.1 {
            l.seek(to: .zero)
        }
        lettore?.play()
        suona = true
    }

    private func ferma() {
        lettore?.pause()
        suona = false
    }


    static func minuti(_ s: Double) -> String {
        let t = Int(s.rounded(.down))
        return t >= 3600 ? String(format: "%d:%02d:%02d", t / 3600, t / 60 % 60, t % 60) : String(format: "%d:%02d", t / 60, t % 60)
    }
}
