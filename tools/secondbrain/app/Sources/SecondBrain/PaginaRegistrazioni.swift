import AppKit
import SwiftUI










struct PaginaRegistrazioni: View {
    let stato: Stato
    @Environment(Store.self) private var store

    private var audio: AudioStore { AudioStore.condiviso }
    private var plaud: PlaudStore { PlaudStore.condiviso }

    var body: some View {


        PaginaScorrevole(stato: stato, titolo: audio.tSeC_e("titolo").isEmpty ? Sezione.plaud.nome : audio.t("titolo"),
                         sottotitolo: audio.aperta?.registrazione != nil ? "" : audio.tSeC_e("sottotitolo")) {
            SchedaInArrivo()
            EsitiPorta()
            RigaAggiornamento()
            if let r = audio.aperta?.registrazione {
                RegistrazioneAperta(r: r)
            } else if audio.inApertura {
                ProgressView().frame(maxWidth: .infinity).scheda()
            } else {
                if let e = audio.erroreApertura { RigaAvviso(frase: e, rileggi: "") }
                contenuto
            }
        }
        .portaFile()
        .environment(\.aperturaNellaZona, AperturaNellaZona(
            apri: { id in
                ZonaRegistrazioni.apri("plaud:\(id)", fra: plaud.dati?.modello?.registrazioni.map { "plaud:\($0.id)" } ?? [], store)
            },
            aiuto: audio.t("aiuto_apri_registrazione")))
        .task {
            audio.aVista = true
            await audio.carica(store)
            await plaud.carica(store)
        }
        .onDisappear { audio.aVista = false }

        .onChange(of: plaud.modulo) { _, m in
            if ZonaRegistrazioni.vistePlaud.contains(m), audio.vista != m { audio.vista = m }
        }
    }

    @ViewBuilder private var contenuto: some View {

        if audio.dati != nil {
            if let e = audio.errore { RigaAvviso(frase: e, rileggi: audio.t("azione_rileggi")) }
            TestaZona()
            if let a = audio.dati {
                switch audio.vistaAVista {
                case "modello":
                    ConPlaud { p in ModuloModello(p: p) }
                case "domande":
                    ConPlaud { p in ModuloDomande(p: p) }
                    if let f = a.file_da_completare, !f.isEmpty { FileDaCompletareVista(file: f) }
                case "lavoro":
                    ConPlaud { p in ModuloLavoro(p: p) }
                case "voci":
                    VistaVoci(a: a)
                case "strumenti":
                    VistaStrumenti(a: a)
                default:
                    VistaTutte(a: a)
                }
            }
        } else if let e = audio.errore {
            RigaAvviso(frase: e, rileggi: audio.t("azione_rileggi"))
        } else {
            ProgressView().frame(maxWidth: .infinity).scheda()
        }
    }
}





struct AperturaNellaZona {
    let apri: (String) -> Void
    let aiuto: String
}

private struct ChiaveAperturaNellaZona: EnvironmentKey {
    static let defaultValue: AperturaNellaZona? = nil
}

extension EnvironmentValues {
    var aperturaNellaZona: AperturaNellaZona? {
        get { self[ChiaveAperturaNellaZona.self] }
        set { self[ChiaveAperturaNellaZona.self] = newValue }
    }
}



@MainActor
enum ZonaRegistrazioni {

    static let vistePlaud: Set<String> = ["modello", "domande", "lavoro"]



    static var domandeInBarra: Int { domandeLette ?? domandeDallaCopia }



    static var domandeLette: Int? {
        guard let p = PlaudStore.condiviso.dati else { return nil }
        return p.testa?.domande ?? p.moduli.first { $0.id == "domande" }.flatMap { Int($0.conteggio) }
    }


    private static let domandeDallaCopia: Int = Store.senzaCache || Store.bancoConStatoFinto ? 0 : (AudioStore.domandeDallaCache() ?? 0)


    static var elencoAperto: [String] = []
    static var posizione: Int?



    static var gestiAperta: [String] = []

    static func ricorda(_ chiave: String) {
        if !gestiAperta.contains(chiave) { gestiAperta.append(chiave) }
    }

    static func apri(_ id: String, fra elenco: [String], _ store: Store) {
        elencoAperto = elenco
        posizione = elenco.firstIndex(of: id)
        gestiAperta = []
        Task { await AudioStore.condiviso.apri(id, store) }
    }


    static var nomeFiltroPersona = ""



    static func registrazioniDi(_ chiave: String, nome: String, _ store: Store) {
        guard !chiave.isEmpty else { return }
        let a = AudioStore.condiviso
        var f = FiltroTutte()
        f.persona = chiave
        nomeFiltroPersona = nome
        a.filtro = f
        a.vista = "tutte"
        a.applicaFiltro(store, subito: true)
    }

    static func vai(_ passo: Int, _ store: Store) {
        guard let k = posizione, elencoAperto.indices.contains(k + passo) else { return }
        posizione = k + passo
        gestiAperta = []
        Task { await AudioStore.condiviso.apri(elencoAperto[k + passo], store) }
    }



    static func tinta(grado: String) -> String {
        switch grado {
        case "da_te": "verde"
        case "letto_sicuro", "piattaforma": "blu"
        case "letto_forse": "blu-tenue"
        case "proposto": "contorno"
        case "da_chiedere": "arancio"
        default: "grigio"
        }
    }


    static func chiaveSegno(_ segno: String) -> String {
        switch segno {
        case "voci_senza_nome": "segno_senza_nome_n"
        case "domande_aperte": "segno_domanda"
        case "forse_la_stessa": "segno_forse_stessa"
        case "senza_data": "segno_senza_data"
        default: segno
        }
    }


    static func chiaveStatoCattura(_ s: String) -> String {
        s == "non_ancora_letta" ? "cattura_arrivata" : "cattura_\(s)"
    }



    private static let iso: ISO8601DateFormatter = {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime]
        return f
    }()



    private static let soloGiorno: DateFormatter = {
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = .current
        f.dateFormat = "yyyy-MM-dd"
        return f
    }()

    static func data(_ s: String?) -> Date? {
        guard let s, !s.isEmpty else { return nil }
        if s.count == 10, let d = soloGiorno.date(from: s) { return d }
        return iso.date(from: s) ?? Quando.data(s)
    }

    static func ora(_ s: String?) -> String { data(s).map(Quando.ora24) ?? "" }



    static func minuto(_ secondi: Double) -> String {
        let t = Int(abs(secondi).rounded(.down))
        let s = t >= 3600 ? String(format: "%d:%02d:%02d", t / 3600, t / 60 % 60, t % 60) : String(format: "%02d:%02d", t / 60, t % 60)
        return secondi <= -1 ? "−" + s : s
    }




    static func oraBattuta(_ b: AudioBattuta, tempi: String) -> String {
        if let stimata = b.ora_stimata {
            if stimata { return "" }
        } else if tempi == "ogni_tanto" || tempi == "nessuno" {
            return ""
        }

        if let o = b.ora { return o }
        return minuto(b.da_s)
    }


    static func giorno(_ s: String?) -> String {
        guard let d = data(s) else { return "" }
        let c = Calendar.current.dateComponents([.day, .month], from: d)
        return "\(c.day ?? 0) \(Quando.mesi[max(0, min(11, (c.month ?? 1) - 1))])"
    }



    static func numero(_ n: Int) -> String {
        let cifre = String(abs(n))
        var out = ""
        for (i, c) in cifre.enumerated() {
            if i > 0 && (cifre.count - i) % 3 == 0 { out.append(L.inglese ? "," : ".") }
            out.append(c)
        }
        return n < 0 ? "-" + out : out
    }




    static func minuti(_ m: Double?) -> String {
        guard let m, m > 0 else { return "" }
        if m < 0.5 { return AudioStore.condiviso.t("durata_meno_di_un_minuto") }
        return AudioStore.condiviso.t("durata_min", ["n": "\(Int(m.rounded()))"])
    }


    static func conta(_ radice: String, _ n: Int) -> String {
        let a = AudioStore.condiviso
        if n == 1, !a.tSeC_e(radice + "_uno").isEmpty { return a.t(radice + "_uno") }
        return a.t(radice + "_n", ["n": numero(n)])
    }


    static func etichettaVoce(_ voce: String, nome: String, altrimenti: String = "") -> String {
        let n = nome.isEmpty ? altrimenti : nome
        if n.isEmpty || n == voce { return voce }
        if voce.isEmpty { return n }
        return "\(voce), \(n)"
    }




    static func apriRegoleAudio(_ store: Store) {
        store.ricerca = ""
        store.soloDaSistemare = false
        store.vistaRegole = .audio
        store.vaiA(.regole)
    }



    static func ora(_ scritta: String, iso: String?) -> String {
        if !scritta.isEmpty { return scritta }
        guard let iso, let d = data(iso) else { return "" }
        return ora24(d, fuso: fuso(di: iso))
    }


    static func fuso(di iso: String?) -> TimeZone? {
        guard let iso, iso.count >= 19 else { return nil }
        if iso.hasSuffix("Z") { return TimeZone(secondsFromGMT: 0) }
        let coda = iso.suffix(6)
        guard coda.count == 6, coda.first == "+" || coda.first == "-", coda.dropFirst(3).first == ":" else { return nil }
        let h = Int(coda.dropFirst().prefix(2)) ?? 0, m = Int(coda.suffix(2)) ?? 0
        let segno = coda.first == "-" ? -1 : 1
        return TimeZone(secondsFromGMT: segno * (h * 3600 + m * 60))
    }


    static func ora24(_ d: Date, fuso: TimeZone?) -> String {
        guard let fuso else { return Quando.ora24(d) }
        var cal = Calendar(identifier: .gregorian)
        cal.timeZone = fuso
        let c = cal.dateComponents([.hour, .minute], from: d)
        return String(format: "%02d:%02d", c.hour ?? 0, c.minute ?? 0)
    }


    static func larghezza(_ s: String, punti: CGFloat, peso: NSFont.Weight = .regular) -> CGFloat {
        ceil((s as NSString).size(withAttributes: [.font: NSFont.systemFont(ofSize: punti, weight: peso)]).width)
    }
}



enum ColoriStrumento {
    static func colore(_ fonte: String) -> Color {
        switch fonte {
        case "attio": Color.blue
        case "tactiq": Color.purple
        case "plaud": TintaPlaud.verde
        case "gdrive": Color.yellow
        case "voicememos": Color.teal
        case "porta": Color.indigo
        default: TintaPlaud.neutro
        }
    }
}


private struct ConPlaud<Contenuto: View>: View {
    @ViewBuilder let contenuto: (Plaud) -> Contenuto
    private var plaud: PlaudStore { PlaudStore.condiviso }

    var body: some View {
        if let p = plaud.dati {
            if let e = plaud.errore { RigaAvviso(frase: e, rileggi: plaud.t("rileggi"), plaud: true) }
            contenuto(p)
        } else if let e = plaud.errore {
            RigaAvviso(frase: e, rileggi: plaud.t("rileggi"), plaud: true)
        } else {
            ProgressView().frame(maxWidth: .infinity).scheda()
        }
    }
}


private struct RigaAvviso: View {
    let frase: String
    let rileggi: String
    var plaud = false
    @Environment(Store.self) private var store

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            Image(systemName: Simbolo.attenzione).foregroundStyle(Salute.attenzione.colore)
            Text(frase).fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: Spazio.fratelli)
            if !rileggi.isEmpty {
                Button(rileggi) {
                    Task {
                        if plaud { await PlaudStore.condiviso.carica(store, forza: true) } else { await AudioStore.condiviso.rileggi(store) }
                    }
                }
                .disabled(store.modoIstantanea)
            }
        }
        .scheda()
    }
}





private struct RigaAggiornamento: View {
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        let frase = audio.fraseAggiornamento
        if !frase.isEmpty {
            HStack(alignment: .center, spacing: 8) {
                ProgressView().controlSize(.small)
                Text(frase).fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: 0)
            }
            .scheda()
        } else if let r = audio.rifiuto, let f = r.frase, !f.isEmpty {
            RigaAvviso(frase: f, rileggi: audio.t("azione_rileggi"))
        }
    }
}





private struct TestaZona: View {
    @Environment(Store.self) private var store
    private var audio: AudioStore { AudioStore.condiviso }
    private var plaud: PlaudStore { PlaudStore.condiviso }

    var body: some View {
        let scelta = Binding<String>(get: { audio.vistaAVista }, set: { scegli($0) })
        ViewThatFits(in: .horizontal) {
            HStack(spacing: Spazio.griglia) {
                segmenti(scelta)
                Spacer(minLength: Spazio.fratelli)
                lettura
            }
            VStack(alignment: .leading, spacing: 8) {
                segmenti(scelta)
                lettura
            }
            VStack(alignment: .leading, spacing: 8) {
                Picker(selection: scelta) {
                    ForEach(audio.moduli) { m in Text(etichetta(m)).tag(m.id) }
                } label: { EmptyView() }
                    .pickerStyle(.menu).labelsHidden().frame(maxWidth: 260, alignment: .leading)
                lettura
            }
        }
    }

    private func segmenti(_ scelta: Binding<String>) -> some View {
        Picker(selection: scelta) {
            ForEach(audio.moduli) { m in Text(etichetta(m)).tag(m.id).help(m.aiuto) }
        } label: { EmptyView() }
            .pickerStyle(.segmented)
            .labelsHidden()
            .fixedSize()
    }


    private func etichetta(_ m: AudioModulo) -> String {
        guard m.id == "domande", let n = ZonaRegistrazioni.domandeLette, n > 0 else { return m.nome }
        return "\(m.nome)  \(ZonaRegistrazioni.numero(n))"
    }

    private func scegli(_ id: String) {
        if ZonaRegistrazioni.vistePlaud.contains(id) { plaud.modulo = id }
        audio.vista = id
    }

    private var lettura: some View {
        let v = audio.vistaAVista
        let suPlaud = ZonaRegistrazioni.vistePlaud.contains(v)
        let frase = suPlaud ? (plaud.dati?.data(di: v) ?? "") : (audio.dati?.indice?.frase ?? "")
        return HStack(spacing: 6) {
            if !frase.isEmpty { Text(frase).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1) }
            if suPlaud ? plaud.inLettura : audio.inLettura {
                ProgressView().controlSize(.small)
            } else {
                Button {
                    Task {
                        if suPlaud { await plaud.carica(store, forza: true) } else { await audio.rileggi(store) }
                    }
                } label: { Image(systemName: Simbolo.aggiorna) }
                    .buttonStyle(.borderless)
                    .disabled(store.modoIstantanea)
                    .help(audio.t("azione_rileggi"))
            }
        }
        .fixedSize()
    }
}




private struct PillolaFonte: View {
    let parola: String
    var link = ""


    var segno = ""
    var segnoParola = ""

    var body: some View {
        if let u = URL(string: link), !link.isEmpty {
            Button { NSWorkspace.shared.open(u) } label: { testo }.buttonStyle(.plain)
        } else {
            testo
        }
    }

    private var testo: some View {
        HStack(spacing: 3) {
            Text(parola)
            if !link.isEmpty { Image(systemName: "arrow.up.right").font(.caption2) }
        }
        .font(Testo.minimo)
        .foregroundStyle(.secondary)
        .padding(.horizontal, 7)
        .padding(.vertical, 2)
        .background(Superficie.riquadro, in: RoundedRectangle(cornerRadius: 4, style: .continuous))
        .overlay(alignment: .leading) { TaccaSegno(segno: segno) }
        .fixedSize()
        .help(segnoParola)
    }
}


struct TaccaSegno: View {
    let segno: String

    var body: some View {
        if segno == "sbagliata" {
            UnevenRoundedRectangle(topLeadingRadius: 3, bottomLeadingRadius: 3).fill(TintaPlaud.arancio).frame(width: 3)
        } else if segno == "in_parte" || segno == "forse" {
            Path { p in
                p.move(to: CGPoint(x: 1.5, y: 0))
                p.addLine(to: CGPoint(x: 1.5, y: 40))
            }
            .stroke(TintaPlaud.arancio, style: StrokeStyle(lineWidth: 3, dash: [3, 2]))
            .frame(width: 3)
            .clipped()
        }
    }
}


private struct TitoloScheda<Coda: View>: View {
    let titolo: String
    var dopo = ""
    @ViewBuilder var coda: () -> Coda

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            Text(titolo).font(Testo.secondario.weight(.semibold)).fixedSize()

            if !dopo.isEmpty {
                Text(dopo).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(2).fixedSize(horizontal: false, vertical: true)
            }
            Spacer(minLength: Spazio.fratelli)
            coda()
        }
    }
}


private let tinteBarra: [Color] = [TintaPlaud.forte, TintaPlaud.piena, TintaPlaud.mezza, TintaPlaud.media, TintaPlaud.tenue,
                                   TintaPlaud.neutro, TintaPlaud.neutro.opacity(0.5)]

private func tintaBarra(_ i: Int) -> Color { tinteBarra[min(i, tinteBarra.count - 1)] }


private struct BarraPezzi: View {
    struct Pezzo: Identifiable {
        let id: String
        let n: Int
        let colore: Color

        var righe = false
    }
    let pezzi: [Pezzo]
    var altezza: CGFloat = 12

    var body: some View {
        let pieni = pezzi.filter { $0.n > 0 }
        let totale = max(1, pieni.reduce(0) { $0 + $1.n })
        GeometryReader { g in
            HStack(spacing: 2) {
                ForEach(pieni) { x in
                    Rectangle().fill(x.righe ? Color.clear : x.colore)
                        .overlay { if x.righe { RigheOblique(colore: x.colore) } }
                        .clipped()
                        .frame(width: max(3, (g.size.width - 2 * CGFloat(max(0, pieni.count - 1))) * CGFloat(x.n) / CGFloat(totale)))
                }
            }
            .clipShape(RoundedRectangle(cornerRadius: 3))
        }
        .frame(height: altezza)
        .accessibilityHidden(true)
    }
}



struct RigheOblique: View {
    let colore: Color

    var body: some View {
        Canvas { c, s in
            c.fill(Path(CGRect(origin: .zero, size: s)), with: .color(colore.opacity(0.35)))
            var p = Path()
            var x: CGFloat = -s.height
            while x < s.width {
                p.move(to: CGPoint(x: x, y: s.height))
                p.addLine(to: CGPoint(x: x + s.height, y: 0))
                x += 4
            }
            c.stroke(p, with: .color(colore), lineWidth: 1.2)
        }
    }
}



private struct EsitoInRiga: View {
    let e: EsitoDomanda
    var chiave = ""
    @Environment(Store.self) private var store

    var body: some View {
        switch e {
        case .inCorso: ProgressView().controlSize(.small)
        case .scritta(let id, let frase):
            HStack(spacing: 8) {
                if !frase.isEmpty { Label(frase, systemImage: "checkmark").font(Testo.secondario).foregroundStyle(.secondary) }
                if !id.isEmpty && !chiave.isEmpty {
                    Button(AudioStore.condiviso.t("azione_annulla_gesto")) { Task { await AudioStore.condiviso.annulla(chiave, store) } }
                        .buttonStyle(.borderless)
                        .disabled(store.modoIstantanea)
                }
            }
        case .tolta(let frase):
            if !frase.isEmpty { Label(frase, systemImage: "checkmark").font(Testo.secondario).foregroundStyle(.secondary) }
        case .nonSo(let frase), .errore(let frase):
            Label(frase, systemImage: Simbolo.attenzione).font(Testo.secondario).foregroundStyle(Salute.attenzione.colore)
        }
    }
}


private struct CampoPiccolo: View {
    let segnaposto: String
    @Binding var testo: String

    var body: some View {
        HStack(spacing: 6) {
            Image(systemName: "magnifyingglass").foregroundStyle(.secondary)
            TextField(segnaposto, text: $testo).textFieldStyle(.plain)
            if !testo.isEmpty {
                Button { testo = "" } label: { Image(systemName: "xmark.circle.fill").foregroundStyle(.secondary) }
                    .buttonStyle(.plain)
            }
        }
        .padding(.horizontal, 8)
        .padding(.vertical, 5)
        .background(Superficie.scheda, in: RoundedRectangle(cornerRadius: 6, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 6, style: .continuous).strokeBorder(Superficie.bordo, lineWidth: 1))
    }
}



private struct ChipFiltro: View {
    let testo: String
    let n: Int
    let acceso: Bool
    var arancio = false
    let azione: () -> Void

    var body: some View {
        Button(action: azione) {
            HStack(spacing: 5) {
                if arancio { RoundedRectangle(cornerRadius: 1).fill(TintaPlaud.arancio).frame(width: 3, height: 11) }
                Text(testo)
                if n > 0 { Text(ZonaRegistrazioni.numero(n)).fontWeight(.semibold).monospacedDigit() }
            }
            .font(Testo.secondario)
            .padding(.horizontal, 6)
            .padding(.vertical, 3)
            .background(acceso ? Superficie.selezione : Color.clear, in: RoundedRectangle(cornerRadius: 6, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 6, style: .continuous).strokeBorder(Superficie.bordo, lineWidth: 1))
            .contentShape(Rectangle())
            .fixedSize()
        }
        .buttonStyle(.plain)
    }
}



private struct MenuFiltro<Voci: View>: View {
    let testo: String
    var acceso = false
    @ViewBuilder let voci: () -> Voci

    var body: some View {
        Menu {
            voci()
        } label: {
            HStack(spacing: 4) {
                Text(testo)
                Image(systemName: "chevron.down").font(.system(size: 8, weight: .semibold))
            }
            .font(Testo.secondario)
        }
        .menuStyle(.borderlessButton)
        .menuIndicator(.hidden)
        .fixedSize()
        .padding(.horizontal, 6)
        .padding(.vertical, 3)
        .background(acceso ? Superficie.selezione : Color.clear, in: RoundedRectangle(cornerRadius: 6, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 6, style: .continuous).strokeBorder(Superficie.bordo, lineWidth: 1))
    }
}



struct ColonneUguali: Layout {
    var spazio: CGFloat = 24

    private func larga(_ w: CGFloat, _ n: Int) -> CGFloat { max(0, (w - spazio * CGFloat(max(0, n - 1))) / CGFloat(max(1, n))) }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let w = proposal.width ?? 600
        let l = larga(w, subviews.count)
        let h = subviews.map { $0.sizeThatFits(ProposedViewSize(width: l, height: nil)).height }.max() ?? 0
        return CGSize(width: w, height: h)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        let l = larga(bounds.width, subviews.count)
        for (i, v) in subviews.enumerated() {
            v.place(at: CGPoint(x: bounds.minX + CGFloat(i) * (l + spazio), y: bounds.minY), anchor: .topLeading,
                    proposal: ProposedViewSize(width: l, height: nil))
        }
    }
}



private struct SegmentoCompatto: View {
    let scelte: [(String, String)]
    let scelta: String
    let cambia: (String) -> Void

    var body: some View {
        HStack(spacing: 0) {
            ForEach(Array(scelte.enumerated()), id: \.offset) { i, s in
                if i > 0 { Rectangle().fill(Superficie.bordo).frame(width: 1, height: 14) }
                Button { cambia(s.0) } label: {
                    Text(s.1)
                        .font(Testo.secondario)
                        .padding(.horizontal, 6)
                        .padding(.vertical, 3)
                        .background(s.0 == scelta ? Superficie.selezione : Color.clear,
                                    in: RoundedRectangle(cornerRadius: 5, style: .continuous))
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
            }
        }
        .padding(1)
        .overlay(RoundedRectangle(cornerRadius: 6, style: .continuous).strokeBorder(Superficie.bordo, lineWidth: 1))
        .fixedSize()
    }
}



private struct FasciaLetto: View {
    let barreLette: [AudioLetto.Barra]
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(audio.tSeC_e("letto_titolo").isEmpty
                    ? L.l("Che cosa è letto adesso, di tutto quello che hai chiesto", "What is read now, of everything you asked for")
                    : audio.t("letto_titolo"))
                .font(Testo.secondario.weight(.semibold))


            ColonneUguali(spazio: 28) {
                ForEach(Array(barreLette.enumerated()), id: \.offset) { _, b in barra(b) }
            }
        }
        .scheda()
    }

    private func barra(_ b: AudioLetto.Barra) -> some View {



        VStack(alignment: .leading, spacing: 6) {
            Text(b.totale.map { "\(ZonaRegistrazioni.numero(b.fatti)) / \(ZonaRegistrazioni.numero($0))" }
                 ?? ZonaRegistrazioni.numero(b.fatti))
                .font(Testo.nome.monospacedDigit())
            GeometryReader { g in
                ZStack(alignment: .leading) {
                    Capsule().fill(Superficie.traccia)
                    if let tot = b.totale {
                        Capsule().fill(TintaPlaud.piena)
                            .frame(width: max(b.fatti > 0 ? 3 : 0, g.size.width * CGFloat(b.fatti) / CGFloat(max(1, tot))))
                    }
                }
            }
            .frame(height: 6)
            if !b.frase.isEmpty {
                Text(b.frase).font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}


private struct PillolaSegno: View {
    let testo: String
    let tinta: String

    var body: some View {
        let c = TintaPlaud.pillola(tinta)
        Text(testo)
            .lineLimit(1)
            .truncationMode(.tail)
            .font(Testo.distintivo)
            .foregroundStyle(c.testo)
            .padding(.horizontal, 8)
            .padding(.vertical, 2)
            .background(c.fondo, in: Capsule())
            .help(testo)
    }
}





private struct VistaTutte: View {
    let a: AudioRisposta
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        if (a.testa?.registrazioni ?? 0) == 0 && audio.righeTutte.isEmpty && audio.filtro.vuoto {
            VuotoZona(a: a)
        } else {
            VStack(alignment: .leading, spacing: Spazio.sezioni) {

                RigaDaFare(t: a.testa)
                if let t = a.testa { TestaTutte(a: a, t: t) }

                if let p = a.tutte?.filtri_possibili,
                   p.tipi.count > 1 || !p.stati_nomi.isEmpty || p.con_domande + p.forse_la_stessa + p.piu_strumenti > 0
                    || p.senza_di_te + p.testo_altra_lingua + p.senza_parlato > 0
                    || !FiltriTutte.persone(a).isEmpty || !audio.filtro.vuoto {
                    FiltriTutte(a: a)
                }
                ElencoTutte()
            }
        }
    }
}


private struct VuotoZona: View {
    let a: AudioRisposta
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        VStack(spacing: 14) {
            Image(systemName: "waveform").font(.system(size: 30)).foregroundStyle(.secondary)
            Text((a.testa?.frase).flatMap { $0.isEmpty ? nil : $0 } ?? audio.t("vuoto_zona"))
                .multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
            Text(audio.t("file_trascina")).font(Testo.secondario).foregroundStyle(.secondary)
            HStack(spacing: 10) {
                PulsanteAggiungiFile()
                if audio.moduli.contains(where: { $0.id == "strumenti" }) {
                    Button(audio.t("azione_collega")) { audio.vista = "strumenti" }
                }
            }
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 36)
        .scheda()
    }
}

private struct TestaTutte: View {
    let a: AudioRisposta
    let t: AudioTesta
    @Environment(Store.self) private var store
    private var audio: AudioStore { AudioStore.condiviso }
    private var plaud: PlaudStore { PlaudStore.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(t.frase).font(.title3.weight(.medium)).fixedSize(horizontal: false, vertical: true)





            if let catture = Self.pezziCatture(t) {
                BarraPezzi(pezzi: catture)
                if let f = t.frase_catture, !f.isEmpty {
                    Text(f).font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
            } else if let pezzi = Self.pezziBarra(t) {
                BarraPezzi(pezzi: pezzi)
            }

            if let si = t.con_te, let no = t.senza_di_te, si + no > 0 {
                BarraPezzi(pezzi: [.init(id: "con_te", n: si, colore: TintaPlaud.verde),
                                   .init(id: "senza_te", n: no, colore: TintaPlaud.neutro.opacity(0.6))], altezza: 6)
                HStack(spacing: 14) {
                    legendaConTe(TintaPlaud.verde, parola("testa_con_te_n", L.l("{n} con te", "{n} with you"), si))
                    legendaConTe(TintaPlaud.neutro.opacity(0.6), parola("testa_senza_te_n", L.l("{n} senza di te", "{n} without you"), no))
                }
                .font(Testo.secondario)
            }

            DisposizioneACapo(spazio: 8, fraRighe: 6) {
                let conCatture = Self.pezziCatture(t) != nil
                let conBarra = conCatture || Self.pezziBarra(t) != nil
                ForEach(Array(t.per_fonte.enumerated()), id: \.element.id) { i, f in



                    PillolaStrumento(f: f, colore: conCatture ? ColoriStrumento.colore(f.fonte) : tintaBarra(i),
                                     conColore: conBarra && t.per_fonte.count > 1,
                                     catture: conCatture ? Self.catture(di: f, t) : nil)
                }
            }

            let legendaDoppie = Self.pezziCatture(t) == nil && Self.pezziBarra(t) != nil && t.doppie > 0 && !(t.frase_doppie ?? "").isEmpty
            let righe = [t.nomi_plaud?.frase ?? t.frase_nomi ?? "", legendaDoppie ? "" : (t.frase_doppie ?? ""), t.fonti_ferme ?? ""]
                .filter { !$0.isEmpty }

            let voci = (t.voci_non_separate ?? "").isEmpty || righe.contains(where: { $0.contains(t.voci_non_separate ?? "") })
                ? "" : (t.voci_non_separate ?? "")
            if legendaDoppie || !righe.isEmpty || !voci.isEmpty {
                DisclosureGroup(perche) {
                    VStack(alignment: .leading, spacing: 6) {
                        if legendaDoppie {
                            HStack(spacing: 6) {
                                RigheOblique(colore: Self.coloreDoppie).frame(width: 9, height: 9)
                                    .clipShape(RoundedRectangle(cornerRadius: 2))
                                Text(t.frase_doppie ?? "")
                            }
                        }
                        if !righe.isEmpty { Text(righe.joined(separator: " ")).fixedSize(horizontal: false, vertical: true) }
                        if !voci.isEmpty { Text(voci).fixedSize(horizontal: false, vertical: true) }
                    }
                    .foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.top, 4)
                }
                .font(Testo.secondario)
            }
        }
        .scheda(tinta: TintaPlaud.accento)
    }


    private var perche: String {
        let n = ZonaRegistrazioni.numero(t.registrazioni)
        let s = audio.tSeC_e("testa_perche_somma")
        return s.isEmpty ? L.l("Perché gli strumenti sommano più di \(n)", "Why the tools add up to more than \(n)")
            : audio.t("testa_perche_somma", ["n": n])
    }




    static func pezziBarra(_ t: AudioTesta) -> [BarraPezzi.Pezzo]? {
        guard t.per_fonte.count > 1 else { return nil }
        let sole = t.per_fonte.compactMap(\.sole)
        guard sole.count == t.per_fonte.count, sole.reduce(0, +) + t.doppie == t.registrazioni else { return nil }
        var pezzi = t.per_fonte.enumerated().map { i, f in BarraPezzi.Pezzo(id: f.id, n: f.sole ?? 0, colore: tintaBarra(i)) }
        if t.doppie > 0 { pezzi.append(.init(id: "piu_strumenti", n: t.doppie, colore: coloreDoppie, righe: true)) }
        return pezzi
    }



    static let coloreDoppie = TintaPlaud.accento



    static func pezziCatture(_ t: AudioTesta) -> [BarraPezzi.Pezzo]? {
        guard t.catture_per_fonte.count > 1, let tot = t.catture,
              t.catture_per_fonte.reduce(0, { $0 + $1.catture }) == tot else { return nil }
        let posta = t.catture_per_fonte.filter { $0.fonte == "email" || $0.fonte == "posta" }
        let altre = t.catture_per_fonte.filter { !($0.fonte == "email" || $0.fonte == "posta") }
        return altre.map { BarraPezzi.Pezzo(id: $0.id, n: $0.catture, colore: ColoriStrumento.colore($0.fonte)) }
            + posta.map { BarraPezzi.Pezzo(id: $0.id, n: $0.catture, colore: TintaPlaud.neutro, righe: true) }
    }



    static func catture(di f: AudioFonteConto, _ t: AudioTesta) -> Int? {
        let stesse = t.catture_per_fonte.filter { $0.id == f.id }
        if !stesse.isEmpty { return stesse.reduce(0) { $0 + $1.catture } }
        guard f.canale.isEmpty else { return nil }
        let tutte = t.catture_per_fonte.filter { $0.fonte == f.fonte }
        return tutte.isEmpty ? nil : tutte.reduce(0) { $0 + $1.catture }
    }

    private func legendaConTe(_ c: Color, _ testo: String) -> some View {
        HStack(spacing: 6) {
            RoundedRectangle(cornerRadius: 2).fill(c).frame(width: 9, height: 9)
            Text(testo)
        }
    }


    private func parola(_ chiave: String, _ riserva: String, _ n: Int) -> String {
        let s = audio.tSeC_e(chiave)
        return (s.isEmpty ? riserva : s).replacingOccurrences(of: "{n}", with: ZonaRegistrazioni.numero(n))
    }
}




private struct RigaDaFare: View {
    let t: AudioTesta?
    @Environment(Store.self) private var store
    private var audio: AudioStore { AudioStore.condiviso }
    private var plaud: PlaudStore { PlaudStore.condiviso }

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 10) {
                perTe
                Spacer(minLength: Spazio.fratelli)
                CampoCerca().frame(width: 320)
            }
            VStack(alignment: .leading, spacing: 10) {
                HStack(spacing: 10) { perTe }
                CampoCerca()
            }
        }
    }

    @ViewBuilder private var perTe: some View {
        let d = ZonaRegistrazioni.domandeLette ?? 0
        if d > 0, audio.moduli.contains(where: { $0.id == "domande" }) {
            Circle().fill(TintaPlaud.arancio).frame(width: 7, height: 7)
            Text(fraseDomande(d)).fixedSize()
            Button(audio.tSeC_e("azione_rispondi").isEmpty ? L.l("Rispondi", "Answer") : audio.t("azione_rispondi")) {
                plaud.modulo = "domande"
                audio.vista = "domande"
            }
            .buttonStyle(.borderedProminent)
            .controlSize(.small)
        }
        let f = t?.file_da_completare ?? 0
        if f > 0 {
            Button(f == 1 ? audio.t("testa_file_da_completare_uno") : audio.t("testa_file_da_completare_n", ["n": ZonaRegistrazioni.numero(f)])) {
                if audio.moduli.contains(where: { $0.id == "domande" }) {
                    plaud.modulo = "domande"
                    audio.vista = "domande"
                } else {
                    audio.vista = "strumenti"
                }
            }
            .controlSize(.small)
        }
    }


    private func fraseDomande(_ d: Int) -> String {
        let n = ZonaRegistrazioni.numero(d)
        let nuova = audio.tSeC_e(d == 1 ? "testa_domande_aspettano_uno" : "testa_domande_aspettano_n")
        if !nuova.isEmpty { return audio.t(d == 1 ? "testa_domande_aspettano_uno" : "testa_domande_aspettano_n", ["n": n]) }
        return d == 1 ? audio.t("testa_domande_uno") : audio.t("testa_domande", ["d": n])
    }
}



private struct PillolaStrumento: View {
    let f: AudioFonteConto
    let colore: Color
    var conColore = true


    var catture: Int? = nil
    @Environment(Store.self) private var store
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        let scelta = audio.filtro.acceso(f)
        let registrazioni = ZonaRegistrazioni.numero(f.registrazioni)
        Button {
            audio.filtro.fonte = scelta ? "" : f.fonte
            audio.filtro.canale = scelta ? "" : f.canale
            audio.applicaFiltro(store, subito: true)
        } label: {
            HStack(spacing: 6) {
                if conColore { RoundedRectangle(cornerRadius: 2).fill(colore).frame(width: 9, height: 9) }
                Text(catture.map { ZonaRegistrazioni.numero($0) } ?? registrazioni).monospacedDigit().fontWeight(.semibold)
                Text(f.parola)
            }
            .font(Testo.secondario)
            .padding(.horizontal, 8)
            .padding(.vertical, 3)
            .background(scelta ? Superficie.selezione : Color.clear, in: RoundedRectangle(cornerRadius: 6, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 6, style: .continuous).strokeBorder(Superficie.bordo, lineWidth: 1))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .help(catture == nil ? "" : (f.registrazioni == 1 ? audio.t("strumento_registrazioni_uno")
                                     : audio.t("strumento_registrazioni", ["n": registrazioni])))
        .disabled(store.modoIstantanea)
    }
}


private struct CampoCerca: View {
    @Environment(Store.self) private var store

    var body: some View {
        @Bindable var zona = AudioStore.condiviso
        CampoPiccolo(segnaposto: zona.t("cerca_segnaposto"), testo: $zona.filtro.q)
            .onChange(of: zona.filtro.q) { _, _ in zona.applicaFiltro(store) }
            .onSubmit { zona.applicaFiltro(store, subito: true) }
    }
}


private struct FiltriTutte: View {
    let a: AudioRisposta
    @Environment(Store.self) private var store
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        let p = a.tutte?.filtri_possibili
        let f = audio.filtro

        DisposizioneACapo(spazio: 4, fraRighe: 6) {



            if (p?.senza_parlato ?? 0) > 0 || !f.parlato.isEmpty {
                SegmentoCompatto(scelte: [("", parola("filtro_tutte_parlato", L.l("Tutte", "All"))),
                                          ("si", parola("filtro_col_parlato", L.l("Col parlato", "With speech"))),
                                          ("no", parola("filtro_senza_parlato", L.l("Riassunti e avvisi", "Summaries and notices")))],
                                 scelta: f.parlato) { v in metti { $0.parlato = v } }
            }
            if let tipi = p?.tipi, tipi.count > 1 {
                MenuFiltro(testo: f.tipo.isEmpty ? audio.t("filtro_tipo") : (tipi.first { $0.tipo == f.tipo }?.parola ?? audio.t("filtro_tipo")),
                           acceso: !f.tipo.isEmpty) {
                    ForEach(tipi) { x in
                        Button("\(x.parola)  \(ZonaRegistrazioni.numero(x.registrazioni))") { metti { $0.tipo = x.tipo } }
                    }
                }
            }
            if let stati = p?.stati_nomi, !stati.isEmpty {
                MenuFiltro(testo: f.statoNomi.isEmpty ? audio.t("filtro_stato_nomi") : (stati.first { $0.stato == f.statoNomi }?.parola ?? audio.t("filtro_stato_nomi")),
                           acceso: !f.statoNomi.isEmpty) {
                    ForEach(stati) { x in
                        Button("\(x.parola)  \(ZonaRegistrazioni.numero(x.registrazioni))") { metti { $0.statoNomi = x.stato } }
                    }
                }
            }

            let gente = Self.persone(a)
            if !gente.isEmpty || !f.persona.isEmpty {
                MenuFiltro(testo: f.persona.isEmpty ? audio.t("filtro_persona")
                     : (ZonaRegistrazioni.nomeFiltroPersona.isEmpty ? audio.t("filtro_persona") : ZonaRegistrazioni.nomeFiltroPersona),
                           acceso: !f.persona.isEmpty) {
                    ForEach(gente, id: \.chiave) { x in

                        Button(x.nome) {
                            ZonaRegistrazioni.nomeFiltroPersona = x.nome
                            metti { $0.persona = x.chiave }
                        }
                    }
                }
            }

            if (p?.senza_di_te ?? 0) > 0 || !f.conTe.isEmpty {
                ChipFiltro(testo: parola("filtro_senza_te", L.l("Senza di te", "Without you")), n: p?.senza_di_te ?? 0,
                           acceso: f.conTe == "no") { metti { $0.conTe = $0.conTe == "no" ? "" : "no" } }
            }
            if (p?.forse_la_stessa ?? 0) > 0 {
                ChipFiltro(testo: audio.t("filtro_forse_stessa"), n: 0, acceso: f.daVedere == "forse_la_stessa") {
                    metti { $0.daVedere = $0.daVedere == "forse_la_stessa" ? "" : "forse_la_stessa" }
                }
            }
            if (p?.testo_altra_lingua ?? 0) > 0 || f.segnoTesto {
                ChipFiltro(testo: parola("filtro_altra_lingua", L.l("Testo in un'altra lingua", "Text in another language")),
                           n: p?.testo_altra_lingua ?? 0, acceso: f.segnoTesto, arancio: true) { metti { $0.segnoTesto.toggle() } }
            }

            if (p?.con_domande ?? 0) + (p?.piu_strumenti ?? 0) > 0 {
                MenuFiltro(testo: audio.t("filtri"), acceso: f.daVedere == "domande_aperte" || f.piuStrumenti) {
                    if (p?.con_domande ?? 0) > 0 {
                        Toggle(audio.t("filtro_con_domande"), isOn: Binding(get: { f.daVedere == "domande_aperte" },
                                                                             set: { on in metti { $0.daVedere = on ? "domande_aperte" : "" } }))
                    }
                    if (p?.piu_strumenti ?? 0) > 0 {
                        Toggle(audio.t("filtro_piu_strumenti"), isOn: Binding(get: { f.piuStrumenti }, set: { on in metti { $0.piuStrumenti = on } }))
                    }
                }
            }
            if !f.vuoto {
                Button(audio.t("filtro_togli")) {
                    audio.filtro = FiltroTutte()
                    audio.applicaFiltro(store, subito: true)
                }
                .buttonStyle(.borderless)
                .fixedSize()
            }
        }
        .controlSize(.small)
        .disabled(store.modoIstantanea)
    }


    private func parola(_ chiave: String, _ riserva: String) -> String {
        let s = audio.tSeC_e(chiave)
        return s.isEmpty ? riserva : s
    }

    private func metti(_ cambia: (inout FiltroTutte) -> Void) {
        cambia(&AudioStore.condiviso.filtro)
        AudioStore.condiviso.applicaFiltro(store, subito: true)
    }



    static func persone(_ a: AudioRisposta) -> [(chiave: String, nome: String, registrazioni: Int)] {
        guard let v = a.voci else { return [] }
        var out: [(chiave: String, nome: String, registrazioni: Int)] = []
        var viste: Set<String> = []
        for p in v.persone {
            let k = p.persona_id ?? ""
            if !k.isEmpty, viste.insert(k).inserted { out.append((k, p.nome, p.registrazioni)) }
        }
        for p in v.solo_nome {
            let k = RigaVoce.chiaveFiltro(p)
            if !k.isEmpty, viste.insert(k).inserted { out.append((k, p.nome, p.registrazioni)) }
        }
        return Array(out.sorted { $0.registrazioni > $1.registrazioni }.prefix(30))
    }
}


private struct ElencoTutte: View {
    @Environment(Store.self) private var store
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        let righe = audio.righeTutte
        VStack(alignment: .leading, spacing: Spazio.griglia) {
            if righe.isEmpty && !audio.elencoInLettura {
                VStack(alignment: .leading, spacing: 8) {
                    Text(audio.filtro.q.trimmingCharacters(in: .whitespaces).isEmpty ? audio.t("vuoto_filtri")
                         : audio.t("cerca_nessuno", ["q": audio.filtro.q]))
                    Button(audio.t("filtro_togli")) {
                        audio.filtro = FiltroTutte()
                        audio.applicaFiltro(store, subito: true)
                    }
                }
                .scheda()
            }


            if !audio.filtro.vuoto && !righe.isEmpty {
                let frase = audio.filtro.q.trimmingCharacters(in: .whitespaces).isEmpty ? "" : (audio.elenco?.cerca?.frase ?? "")
                Text(frase.isEmpty ? Self.fraseTrovate(audio.totaleTutte) : frase)
                    .font(Testo.secondario.weight(.semibold))
            }
            ForEach(Self.gruppi(righe), id: \.titolo) { g in
                VStack(alignment: .leading, spacing: 8) {
                    Text(g.titolo).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                    VStack(spacing: 0) {
                        ForEach(Array(g.righe.enumerated()), id: \.element.id) { i, r in
                            if i > 0 { Separatore().padding(.leading, 14) }
                            RigaTutte(r: r, elenco: righe.map(\.id))
                        }
                    }
                    .scheda(interno: 0)
                }
            }
            if audio.elencoInLettura { ProgressView().controlSize(.small) }
            if audio.altreTutte {
                Button(audio.t("azione_mostra_altre")) { Task { await audio.altre(store) } }
                    .disabled(store.modoIstantanea || audio.elencoInLettura)
            }
        }
    }


    static func fraseTrovate(_ n: Int) -> String {
        let a = AudioStore.condiviso
        if n == 1 {
            let s = a.tSeC_e("elenco_trovate_uno")
            return s.isEmpty ? a.t("strumento_registrazioni_uno") : s
        }
        let s = a.tSeC_e("elenco_trovate_n")
        return s.isEmpty ? a.t("strumento_registrazioni", ["n": ZonaRegistrazioni.numero(n)])
            : a.t("elenco_trovate_n", ["n": ZonaRegistrazioni.numero(n)])
    }


    static func gruppi(_ righe: [AudioRiga]) -> [(titolo: String, righe: [AudioRiga])] {
        var out: [(titolo: String, righe: [AudioRiga])] = []
        for r in righe {
            let g = r.gruppo ?? ""
            if let k = out.indices.last, out[k].titolo == g { out[k].righe.append(r) } else { out.append((g, [r])) }
        }
        return out
    }
}



private struct RigaTutte: View {
    let r: AudioRiga
    let elenco: [String]
    @Environment(Store.self) private var store
    @State private var sopra = false
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        Button {
            ZonaRegistrazioni.apri(r.id, fra: elenco, store)
        } label: {
            VStack(alignment: .leading, spacing: 4) {





                ViewThatFits(in: .horizontal) {
                    unaRiga
                    dueRighe
                }
                if let x = r.trovato {
                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                        Text(x.frase).font(Testo.secondario).foregroundStyle(TintaPlaud.accento).fixedSize()
                        if !x.brano.isEmpty {

                            Text(L.inglese ? "“\(x.brano)”" : "«\(x.brano)»").font(Testo.secondario).foregroundStyle(.secondary).lineLimit(2)
                        }

                        if !x.frase_segno.isEmpty {
                            Text(x.frase_segno).font(Testo.secondario).foregroundStyle(TintaPlaud.arancio).fixedSize()
                        }
                    }
                    .padding(.leading, 52)
                }
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 9)
            .contentShape(Rectangle())
            .background(sopra ? Superficie.incasso : Color.clear)
        }
        .buttonStyle(.plain)
        .onHover { sopra = $0 }
    }



    private var ora: some View {
        Text(r.inizio_da == "data_file" ? "" : ZonaRegistrazioni.ora(r.ora, iso: r.inizio))
            .font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary)
            .frame(width: 40, alignment: .leading)
    }

    private var titolo: some View {
        Text(r.titolo).font(Testo.nome).lineLimit(1).truncationMode(.tail)
    }

    private var durata: some View {
        Text(r.durataAVista).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)
    }

    private var strumenti: some View {
        HStack(spacing: 4) {
            ForEach(r.fonti) { f in PillolaFonte(parola: f.parola, segno: f.segno ?? "", segnoParola: f.segno_parola ?? "") }
        }
        .fixedSize()
    }

    private var unaRiga: some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            ora

            titolo.frame(minWidth: 200, idealWidth: 200, maxWidth: .infinity, alignment: .leading)
            durata.frame(width: 110, alignment: .leading)
            persone.lineLimit(1).frame(width: 180, alignment: .leading)






            Group {
                if haSegno {
                    ViewThatFits(in: .horizontal) {
                        HStack(spacing: 6) { strumenti; segno.fixedSize() }
                        HStack(spacing: 6) { strumenti; segno.frame(width: 96) }
                        HStack(spacing: 6) { strumentiRidotti; segno.frame(width: 96) }
                        strumenti
                        strumentiRidotti
                    }
                } else {
                    ViewThatFits(in: .horizontal) {
                        strumenti
                        strumentiRidotti
                    }
                }
            }
            .frame(width: 270, alignment: .trailing)
        }
    }


    private var strumentiRidotti: some View {
        HStack(spacing: 4) {
            if let f = r.fonti.first { PillolaFonte(parola: f.parola, segno: f.segno ?? "", segnoParola: f.segno_parola ?? "") }
            if r.fonti.count > 1 {
                PillolaFonte(parola: "+\(r.fonti.count - 1)", segnoParola: r.fonti.dropFirst().map(\.parola).joined(separator: ", "))
            }
        }
        .fixedSize()
    }

    private var dueRighe: some View {
        VStack(alignment: .leading, spacing: 3) {
            HStack(alignment: .firstTextBaseline, spacing: 12) {
                ora
                Text(r.titolo).font(Testo.nome).lineLimit(2).fixedSize(horizontal: false, vertical: true)
                    .frame(minWidth: 80, maxWidth: .infinity, alignment: .leading)
                segno.fixedSize()
            }
            HStack(alignment: .firstTextBaseline, spacing: 12) {
                Color.clear.frame(width: 40, height: 1)
                durata.fixedSize()
                strumenti
                Spacer(minLength: 0)
            }
        }
    }


    private var persone: Text {
        var nomi = r.persone.map(\.nome)
        if r.tu { nomi.insert(audio.t("tu"), at: 0) }
        if nomi.isEmpty && r.senza_nome == 0 {
            return Text(r.stato_nomi == "nessuno" ? r.stato_nomi_parola : "").font(Testo.secondario).foregroundStyle(.secondary)
        }
        var t = Text(nomi.joined(separator: ", ")).font(Testo.secondario)
        if r.senza_nome > 0 {
            t = t + Text((nomi.isEmpty ? "" : " ") + audio.t("segno_senza_nome_n", ["n": "\(r.senza_nome)"]))
                .font(Testo.secondario).foregroundStyle(.secondary)
        }
        return t
    }





    private var haSegno: Bool {
        if r.segni_riga.contains(where: { $0.chiave == "testo_altra_lingua" && !$0.parola.isEmpty }) { return true }
        if !r.segno.isEmpty && !(r.segno == "voci_senza_nome" && r.senza_nome > 0) { return true }
        if r.segni_riga.contains(where: { $0.chiave != "testo_altra_lingua" && !$0.parola.isEmpty }) { return true }
        return r.stato_nomi == "da_finire" || (!r.stato_fonte.isEmpty && r.stato_fonte != "trascritta")
    }

    @ViewBuilder private var segno: some View {
        let lingua = r.segni_riga.first { $0.chiave == "testo_altra_lingua" }
        let doppio = r.segno == "voci_senza_nome" && r.senza_nome > 0
        let altri = r.segni_riga.first { $0.chiave != "testo_altra_lingua" && !$0.parola.isEmpty }
        if let lingua, !lingua.parola.isEmpty {
            PillolaSegno(testo: lingua.parola, tinta: "arancio")
        } else if !r.segno.isEmpty && !doppio {
            PillolaSegno(testo: r.segno_parola.flatMap { $0.isEmpty ? nil : $0 }
                            ?? audio.t(ZonaRegistrazioni.chiaveSegno(r.segno), ["n": "\(r.senza_nome)"]),
                         tinta: ["domande_aperte", "senza_data"].contains(r.segno) ? "arancio" : "grigio")
        } else if let altri {
            PillolaSegno(testo: altri.parola, tinta: "grigio")
        } else if r.stato_nomi == "da_finire" {
            PillolaSegno(testo: r.stato_nomi_parola, tinta: "blu-tenue")
        } else if !r.stato_fonte.isEmpty && r.stato_fonte != "trascritta" {
            PillolaSegno(testo: audio.t(ZonaRegistrazioni.chiaveStatoCattura(r.stato_fonte), ["fonte": r.fonti.first?.parola ?? ""]),
                         tinta: "grigio")
        }
    }
}



private struct FileDaCompletareVista: View {
    let file: [AudioFileDaCompletare]
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: audio.t("file_da_completare"), conteggio: "\(file.count)") { EmptyView() }
            ForEach(file) { f in SchedaFileDaCompletare(f: f) }
        }
    }
}

private struct SchedaFileDaCompletare: View {
    let f: AudioFileDaCompletare
    @Environment(Store.self) private var store
    @State private var quando = Date()
    @State private var scelta = false
    @State private var selettore = false
    @State private var lasciato = false
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .firstTextBaseline, spacing: 10) {
                Image(systemName: "doc").foregroundStyle(.secondary)
                Text(f.nome_origine).font(Testo.nome)
                if let p = f.fonte?.parola, !p.isEmpty { PillolaFonte(parola: p) }
                if !f.ascolta.isEmpty { LettoreZona(file: f.ascolta) }
                Spacer(minLength: Spazio.fratelli)
                if let e = audio.esito("completa:\(f.id)") { EsitoInRiga(e: e) }
            }
            if !lasciato {
                ViewThatFits(in: .horizontal) {
                    HStack(spacing: 10) { domanda }
                    VStack(alignment: .leading, spacing: 8) { domanda }
                }
                if !f.aiuto.isEmpty {
                    Text(f.aiuto).font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
            }
        }
        .scheda()


        .onAppear {
            if !selettore, let d = AudioData.istante(f.data_debole), d <= Date() {
                quando = d
                selettore = true
                scelta = true
            }
        }
    }



    @ViewBuilder private var domanda: some View {
        Text(f.frase).fixedSize()
        if f.manca.contains("data") {
            if selettore {
                DatePicker("", selection: $quando, in: ...Date()).labelsHidden().fixedSize()
                    .onChange(of: quando) { _, _ in scelta = true }
                if let fd = f.frase_data_debole, !fd.isEmpty {
                    Text(fd).font(Testo.secondario).foregroundStyle(.secondary).fixedSize()
                }
                Button(audio.t("azione_giusta")) { Task { await audio.completaData(f.id, inizio: quando, store) } }
                    .disabled(!scelta || store.modoIstantanea)
            } else {
                Button(audio.tSeC_e("azione_scegli_data").isEmpty ? audio.t("file_quando") : audio.t("azione_scegli_data")) {
                    selettore = true
                }
                .disabled(store.modoIstantanea)
            }
        }
        Button(audio.t("azione_lascia")) { lasciato = true }
            .buttonStyle(.borderless)
    }
}





private struct VistaStrumenti: View {
    let a: AudioRisposta
    @Environment(Store.self) private var store

    @State private var altriAperti = false
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.sezioni) {

            ViewThatFits(in: .horizontal) {
                HStack(spacing: 10) {
                    PulsanteAggiungiFile().buttonStyle(.borderedProminent)
                    Text(audio.t("file_trascina_finestra")).font(Testo.secondario).foregroundStyle(.secondary).fixedSize()
                    Spacer(minLength: Spazio.fratelli)
                    linkRegole
                }
                VStack(alignment: .leading, spacing: 8) {
                    HStack(spacing: 10) {
                        PulsanteAggiungiFile().buttonStyle(.borderedProminent)
                        Text(audio.t("file_trascina_finestra")).font(Testo.secondario).foregroundStyle(.secondary)
                    }
                    linkRegole
                }
            }
            if let s = a.strumenti {
                if s.da_portare > 0 {
                    HStack(spacing: 10) {
                        Label(s.frase_da_portare.flatMap { $0.isEmpty ? nil : $0 }
                              ?? audio.t(s.da_portare == 1 ? "testa_file_da_portare_uno" : "testa_file_da_portare_n", ["n": "\(s.da_portare)"]),
                              systemImage: "tray.and.arrow.down")
                            .font(Testo.secondario)
                        Button(audio.t("azione_aggiungi_trascrivi")) { Task { await audio.portaDentroCartella(trascrivi: true, store) } }
                        Button(audio.t("azione_aggiungi_dopo")) { Task { await audio.portaDentroCartella(trascrivi: false, store) } }
                            .buttonStyle(.borderless)
                    }
                    .controlSize(.small)
                    .disabled(store.modoIstantanea || audio.portoDentro)
                }


                if let l = s.letto, !l.isEmpty { FasciaLetto(barreLette: l) }



                if !s.collegati.isEmpty || !(s.non_collegati ?? []).isEmpty || !s.da_collegare.isEmpty { tabella(s) }
            }

            if !audio.moduli.contains(where: { $0.id == "domande" }), let f = a.file_da_completare, !f.isEmpty {
                FileDaCompletareVista(file: f)
            }
        }
    }





    private func tabella(_ s: AudioStrumenti) -> some View {
        let massimo = max(1, s.collegati.map(\.registrazioni).max() ?? 1)
        let gruppi = Self.gruppi(s.collegati)
        return VStack(alignment: .leading, spacing: 10) {

          if !s.collegati.isEmpty {
            HStack(alignment: .firstTextBaseline, spacing: 14) {
                Text(audio.moduli.first { $0.id == "strumenti" }?.nome ?? audio.t("col_strumento"))
                    .font(Testo.secondario.weight(.semibold))
                Spacer(minLength: Spazio.fratelli)
                legenda("si", audio.t("valore_si"))
                legenda("in_parte", audio.t("valore_in_parte"))
                legenda("no", audio.t("valore_no"))
            }
            .font(Testo.secondario)
            .foregroundStyle(.secondary)
            Grid(alignment: .leadingFirstTextBaseline, horizontalSpacing: 10, verticalSpacing: 10) {

                GridRow {
                    Text(audio.t("col_strumento"))
                    Text(audio.t("col_fino_al"))
                    Text(testa("col_quante", "col_registrazioni"))
                    Text(testa("col_audio", "segno_audio")).gridColumnAlignment(.center)
                    Text(testa("col_testo", "segno_testo")).gridColumnAlignment(.center)
                    Text(testa("col_voci_separate", "segno_voci_separate")).gridColumnAlignment(.center)
                    Text(testa("col_nomi", "segno_nomi")).gridColumnAlignment(.center)
                }
                .font(Testo.secondario.weight(.semibold))
                .foregroundStyle(.secondary)
                ForEach(gruppi, id: \.id) { g in
                    if !g.id.isEmpty {
                        Divider().gridCellColumns(7)
                        GridRow {
                            Text(nomeGruppo(g.id, s.posta, g.righe.first?.gruppo_parola ?? "")).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                                .gridCellColumns(7)
                        }
                    }
                    let ultimaAttio = g.righe.last { $0.fonte == "attio" }?.id
                    ForEach(g.righe) { x in
                        Divider().gridCellColumns(7)
                        riga(x, massimo)
                        let sotto = Self.sotto(x)
                        if !sotto.isEmpty {
                            GridRow {
                                VStack(alignment: .leading, spacing: 2) {
                                    ForEach(Array(sotto.enumerated()), id: \.offset) { _, f in
                                        Text(f.testo).font(Testo.secondario)
                                            .foregroundStyle(f.arancio ? TintaPlaud.arancio : Color.secondary)
                                            .fixedSize(horizontal: false, vertical: true)
                                    }
                                }
                                .gridCellColumns(7)

                                .padding(.top, -6)
                            }
                        }

                        if x.id == ultimaAttio, let n = s.nota_attio, !n.isEmpty {
                            GridRow {
                                Label(n, systemImage: "info.circle").font(Testo.secondario).foregroundStyle(.secondary)
                                    .fixedSize(horizontal: false, vertical: true)
                                    .gridCellColumns(7)
                            }
                        }
                    }

                    if g.id == "posta", let f = s.posta?.frase_avvisi, !f.isEmpty {
                        GridRow {
                            Text(f).font(Testo.secondario).foregroundStyle(.secondary)
                                .fixedSize(horizontal: false, vertical: true)
                                .gridCellColumns(7)
                        }
                    }
                }
            }
          }
            let fuori = s.non_collegati ?? []
            if !fuori.isEmpty || !s.da_collegare.isEmpty {

                DisclosureGroup(isExpanded: Binding(get: { altriAperti || s.collegati.isEmpty }, set: { altriAperti = $0 })) {
                    VStack(alignment: .leading, spacing: 6) {
                        ForEach(fuori) { x in
                            HStack(alignment: .firstTextBaseline, spacing: 10) {
                                Text(x.parola).font(Testo.nome)
                                Text(x.frase).font(Testo.secondario).foregroundStyle(.secondary)
                                    .fixedSize(horizontal: false, vertical: true)
                            }
                        }
                        if !s.da_collegare.isEmpty {
                            if !fuori.isEmpty { Divider().padding(.vertical, 4) }
                            Text(audio.t("strumenti_da_collegare")).font(Testo.secondario.weight(.semibold))
                            ForEach(s.da_collegare) { x in daCollegare(x) }
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.top, 6)
                } label: {
                    Text(parola("strumenti_non_collegati_e_altri", L.l("Non collegati, e strumenti che puoi collegare", "Not connected, and tools you can connect")))
                }
                .font(Testo.secondario)
            }
        }
        .scheda()
    }


    private func riga(_ x: AudioStrumento, _ massimo: Int) -> some View {
        GridRow {


            VStack(alignment: .leading, spacing: 3) {


                Text(x.parola).font(Testo.nome)
                if !Self.stato(x).isEmpty { HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Circle().fill(x.fermo ? TintaPlaud.arancio : (["da_sole", "inventari"].contains(x.stato) ? TintaPlaud.verde : TintaPlaud.neutro))
                        .frame(width: 7, height: 7)
                        .alignmentGuide(.firstTextBaseline) { d in d[.bottom] + 2 }

                    Text(Self.stato(x))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                } }
            }
            .frame(minWidth: 100, alignment: .leading)

            let giorno = ZonaRegistrazioni.giorno(x.ultimo_incontro)
            Text(giorno.isEmpty ? (Self.ignoto(x) ? "" : audio.t("strumento_non_letto")) : giorno)
                .foregroundStyle(giorno.isEmpty ? .secondary : .primary)
                .fixedSize()

            VStack(alignment: .leading, spacing: 5) {

                Text(Self.ignoto(x) ? "" : (x.frase_registrazioni.isEmpty ? ZonaRegistrazioni.numero(x.registrazioni) : x.frase_registrazioni))
                    .monospacedDigit()
                    .fixedSize()
                if !Self.ignoto(x) {
                    Capsule().fill(TintaPlaud.media)
                        .frame(width: max(2, 90 * CGFloat(x.registrazioni) / CGFloat(massimo)), height: 5)
                }
            }
            .help(x.frase_legate)
            ForEach(["audio", "testo", "voci_separate", "nomi"], id: \.self) { k in
                SegnoDa(valore: x.segni[k] ?? "", parola: parola(x.segni[k] ?? "", x), tratteggiato: Self.ignoto(x))
            }
        }
    }


    static func gruppi(_ righe: [AudioStrumento]) -> [(id: String, righe: [AudioStrumento])] {
        guard righe.contains(where: { !$0.gruppo.isEmpty }) else { return [("", righe)] }
        let ordine = ["chiamate", "registratori", "google", "posta"]
        var out: [(id: String, righe: [AudioStrumento])] = []
        for g in ordine {

            let qui = righe.filter { $0.gruppo == g }.enumerated()
                .sorted { ($0.element.fonte == "attio" ? 0 : 1, $0.offset) < ($1.element.fonte == "attio" ? 0 : 1, $1.offset) }
                .map(\.element)
            if !qui.isEmpty { out.append((g, qui)) }
        }
        let altre = righe.filter { !ordine.contains($0.gruppo) }
        if !altre.isEmpty { out.append(("altri", altre)) }
        return out
    }


    private func nomeGruppo(_ id: String, _ posta: AudioPosta?, _ delMotore: String = "") -> String {
        if id != "posta", !delMotore.isEmpty { return delMotore }
        switch id {
        case "registratori": return parola("gruppo_registratori", L.l("Registratori", "Recorders"))
        case "chiamate": return parola("gruppo_chiamate", L.l("Chiamate e riunioni", "Calls and meetings"))
        case "google": return parola("gruppo_google", "Google")
        case "posta":
            let nome = delMotore.isEmpty ? parola("gruppo_posta", L.l("Per posta", "By email")) : delMotore
            let f = posta?.frase_gruppo ?? ""
            return f.isEmpty ? nome : "\(nome) · \(f)"
        default: return L.l("Altri", "Others")
        }
    }



    static func stato(_ x: AudioStrumento) -> String {
        if x.senza_conto { return "" }
        if x.senza_chiave, !x.frase_senza_chiave.isEmpty { return x.frase_senza_chiave }
        if x.fermo, !x.frase_fermo.isEmpty { return x.frase_fermo }
        if !x.stato_parola.isEmpty { return x.stato_parola }
        return !x.frase_senza_chiave.isEmpty ? x.frase_senza_chiave : (x.frase_sotto ?? "")
    }



    static func ignoto(_ x: AudioStrumento) -> Bool {
        x.senza_chiave || x.senza_conto || (x.registrazioni == 0 && x.ultimo_incontro.isEmpty)
    }



    static func sotto(_ x: AudioStrumento) -> [(testo: String, arancio: Bool)] {
        if let f = x.frase_sotto {

            var out: [(testo: String, arancio: Bool)] = f.isEmpty || f == stato(x) ? [] : [(f, !x.frase_altra_lingua.isEmpty && f == x.frase_altra_lingua)]


            if !x.frase_audio.isEmpty, x.frase_audio != f, !f.contains(x.frase_audio), x.frase_audio != stato(x) {
                out.append((x.frase_audio, false))
            }
            return out
        }
        let nuove = [(x.frase_altra_lingua, true), (x.frase_senza_di_te, false), (x.frase_audio, false), (x.frase_di_altri, false)].filter { !$0.0.isEmpty }
        if !nuove.isEmpty { return nuove.map { (testo: $0.0, arancio: $0.1) } }
        return x.manca_frasi.isEmpty ? [] : [(x.manca_frasi.joined(separator: " "), false)]
    }


    private func parola(_ chiave: String, _ riserva: String) -> String {
        let s = audio.tSeC_e(chiave)
        return s.isEmpty ? riserva : s
    }


    private var linkRegole: some View {
        Button(parola("azione_come_sceglie_strumenti", L.l("Come la zona sceglie fra gli strumenti", "How the zone chooses between tools"))) {
            ZonaRegistrazioni.apriRegoleAudio(store)
        }
        .buttonStyle(.link)
        .font(Testo.secondario)
        .fixedSize()
    }



    private func daCollegare(_ x: AudioDaCollegare) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            Circle().strokeBorder(TintaPlaud.neutro, lineWidth: 1).frame(width: 7, height: 7)

            let altro = x.altro_account == true && !(x.frase ?? "").isEmpty
            Text(altro ? (x.frase ?? "") : (x.parola ?? "")).font(Testo.nome)
            if !altro, let f = x.frase, !f.isEmpty, f != x.parola {
                Text(f).font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
            Spacer(minLength: 0)
        }
    }
    private func legenda(_ v: String, _ parola: String) -> some View {
        HStack(spacing: 5) {
            SegnoDa(valore: v, parola: parola)
            Text(parola)
        }
    }


    private func testa(_ chiave: String, _ riserva: String) -> String {
        let s = audio.tSeC_e(chiave)
        return s.isEmpty ? audio.t(riserva) : s
    }


    private func parola(_ v: String, _ x: AudioStrumento) -> String {
        switch v {
        case "si": audio.t("valore_si")
        case "in_parte": audio.t("valore_in_parte")
        case "sul_mac": audio.t("audio_sul_mac")
        case "su_fonte": audio.t("audio_su_fonte", ["fonte": x.parola])
        default: audio.t("valore_no")
        }
    }
}


private struct SegnoDa: View {
    let valore: String

    var parola = ""

    var tratteggiato = false

    var body: some View {
        let pieno = !tratteggiato && ["si", "sul_mac"].contains(valore)
        let meta = !tratteggiato && ["in_parte", "su_fonte"].contains(valore)
        ZStack {
            if pieno { RoundedRectangle(cornerRadius: 3).fill(TintaPlaud.piena) }


            if meta { Circle().fill(TintaPlaud.piena).frame(width: 5, height: 5) }
            RoundedRectangle(cornerRadius: 3).strokeBorder(pieno || meta ? TintaPlaud.piena : TintaPlaud.neutro.opacity(0.6),
                                                           style: StrokeStyle(lineWidth: 1.2, dash: tratteggiato ? [2, 2] : []))
        }
        .frame(width: 13, height: 13)
        .accessibilityLabel(parola)
    }
}






private struct VistaVoci: View {
    let a: AudioRisposta
    @State private var soloVoce = true
    @State private var cerca = ""
    @State private var mostrate = 30
    @Environment(Store.self) private var store
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        if let v = a.voci {
            VStack(alignment: .leading, spacing: Spazio.sezioni) {

                if let tv = v.tua_voce { TuaVoce(tv: tv) }
                testa(v)
                HStack(spacing: 10) {
                    Picker(selection: $soloVoce) {
                        Text(audio.t("voci_filtro_voce")).tag(true)
                        Text(audio.t("voci_filtro_tutte")).tag(false)
                    } label: { EmptyView() }
                        .pickerStyle(.segmented).labelsHidden().fixedSize()
                    CampoPiccolo(segnaposto: audio.t("voci_cerca"), testo: $cerca).frame(maxWidth: 260)
                    Spacer(minLength: 0)
                }
                if v.persone.isEmpty && soloVoce {
                    Text(audio.t("vuoto_voci")).foregroundStyle(.secondary).frame(maxWidth: .infinity, alignment: .leading).scheda()
                } else {
                    elenco(v)
                }
            }
        } else {
            Text(audio.t("voci_avviso_illeggibili")).foregroundStyle(.secondary).frame(maxWidth: .infinity, alignment: .leading).scheda()
        }
    }

    private func testa(_ v: AudioVoci) -> some View {
        let conTe = v.persone.filter(\.da_te).count
        let nelKb = v.persone.filter(\.nel_kb).count
        let n = v.libreria?.persone ?? v.persone.count
        return VStack(alignment: .leading, spacing: 10) {

            let frase = [v.libreria?.frase_persone ?? "", v.libreria?.frase_impronte ?? ""].filter { !$0.isEmpty }.joined(separator: " · ")
            Text(frase.isEmpty ? ZonaRegistrazioni.numero(n) : frase).font(.title3.weight(.medium))
            if let g = v.libreria?.frase_giro, !g.isEmpty {
                Label(g, systemImage: "clock").font(Testo.secondario).foregroundStyle(.secondary)
            }
            if !v.persone.isEmpty {
                BarraPezzi(pezzi: [.init(id: "te", n: conTe, colore: TintaPlaud.verde),
                                   .init(id: "plaud", n: v.persone.count - conTe, colore: TintaPlaud.tenue)])
                HStack(spacing: 14) {
                    voceLegenda(TintaPlaud.verde, audio.t("voci_con_risposta_n", ["n": "\(conTe)"]))
                    voceLegenda(TintaPlaud.tenue, audio.t("voci_da_etichetta_n", ["n": "\(v.persone.count - conTe)"]))
                }

                let piu = v.persone.filter { !$0.nel_kb && $0.piu_schede }.count
                let no = v.persone.count - nelKb - piu
                BarraPezzi(pezzi: [.init(id: "kb", n: nelKb, colore: TintaPlaud.neutro),
                                   .init(id: "piu", n: piu, colore: TintaPlaud.neutro.opacity(0.7), righe: true),
                                   .init(id: "no", n: no, colore: TintaPlaud.neutro.opacity(0.4))], altezza: 6)
                HStack(spacing: 14) {
                    voceLegenda(TintaPlaud.neutro, audio.t("voci_una_persona_n", ["n": "\(nelKb)"]))
                    if piu > 0 {
                        HStack(spacing: 6) {
                            RigheOblique(colore: TintaPlaud.neutro.opacity(0.7)).frame(width: 9, height: 9)
                                .clipShape(RoundedRectangle(cornerRadius: 2))
                            Text(audio.t("voci_piu_persone_n", ["n": "\(piu)"]))
                        }
                        .font(Testo.secondario)
                    }
                    voceLegenda(TintaPlaud.neutro.opacity(0.4), audio.t("voci_non_in_second_brain_n", ["n": "\(no)"]))
                }
            }
            if !v.fuori.isEmpty {
                DisclosureGroup(v.fuori.count == 1 && !audio.tSeC_e("voci_messe_da_parte_uno").isEmpty ? audio.t("voci_messe_da_parte_uno")
                                : audio.t("voci_messe_da_parte_n", ["n": "\(v.fuori.count)"])) {
                    VStack(alignment: .leading, spacing: 6) {
                        ForEach(v.fuori) { x in
                            HStack(alignment: .firstTextBaseline, spacing: 10) {
                                Text(x.nome).font(Testo.nome)
                                Text(x.perche).font(Testo.secondario).foregroundStyle(.secondary)
                            }

                            ImpronteTolte(tolte: x.tolte)
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.top, 6)
                }
                .font(Testo.secondario)
            }


            if !v.tolte_senza_persona.isEmpty {
                let n = v.tolte_senza_persona.reduce(0) { $0 + $1.tolte.count }
                DisclosureGroup(ZonaRegistrazioni.conta("voci_tolte", n)) {
                    VStack(alignment: .leading, spacing: 6) {
                        ForEach(v.tolte_senza_persona) { x in
                            Text(x.nome).font(Testo.nome)
                            ImpronteTolte(tolte: x.tolte)
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.top, 6)
                }
                .font(Testo.secondario)
            }

        }
        .scheda()
    }

    private func voceLegenda(_ c: Color, _ frase: String) -> some View {
        HStack(spacing: 6) {
            RoundedRectangle(cornerRadius: 2).fill(c).frame(width: 9, height: 9)
            Text(frase)
        }
        .font(Testo.secondario)
    }



    private func righe(_ v: AudioVoci) -> [RigaVoce] {
        let q = cerca.trimmingCharacters(in: .whitespaces)
        var out = v.persone.map { RigaVoce.libreria($0) }
        if !soloVoce || !q.isEmpty { out += v.solo_nome.map { RigaVoce.soloNome($0) } }
        return q.isEmpty ? out : out.filter { $0.nome.localizedStandardContains(q) }
    }



    private func cella(_ s: String) -> Text { Text(s.isEmpty ? " " : s) }



    private func aperta(_ r: RigaVoce) -> Bool { r.apribile && audio.personaAperta == r.idPersona }

    private func elenco(_ v: AudioVoci) -> some View {
        let tutte = righe(v)
        let massimo = max(1, v.persone.map(\.minuti).max() ?? 1)
        return VStack(alignment: .leading, spacing: 0) {
            Grid(alignment: .leadingFirstTextBaseline, horizontalSpacing: 16, verticalSpacing: 0) {
                GridRow {
                    Text(audio.t("col_persona"))
                    Text(audio.t("col_minuti_voce"))
                    Text(audio.t("col_impronte"))
                    Text(audio.t("col_da_dove"))
                    Text(audio.t("col_ultima_volta"))
                }
                .font(Testo.secondario.weight(.semibold))
                .foregroundStyle(.secondary)
                .padding(.bottom, 8)
                ForEach(tutte.prefix(mostrate)) { r in
                    Divider().gridCellColumns(5)
                    GridRow {


                        Button {
                            if r.apribile {
                                audio.personaAperta = aperta(r) ? nil : r.idPersona
                            } else {
                                ZonaRegistrazioni.registrazioniDi(r.chiaveFiltro, nome: r.nome, store)
                            }
                        } label: {
                            HStack(spacing: 7) {
                                Circle().fill(r.daTe ? TintaPlaud.verde : (r.impronte > 0 ? TintaPlaud.tenue : TintaPlaud.neutro.opacity(0.5)))
                                    .frame(width: 7, height: 7)
                                Text(r.nome).font(Testo.nome)
                                if r.apribile {
                                    Image(systemName: "chevron.right").font(.caption2).foregroundStyle(.secondary)
                                        .rotationEffect(.degrees(aperta(r) ? 90 : 0))
                                } else if !r.chiaveFiltro.isEmpty {
                                    Image(systemName: "arrow.right").font(.caption2).foregroundStyle(.secondary)
                                }
                            }
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .disabled(!r.apribile && r.chiaveFiltro.isEmpty)
                        .help(r.apribile ? "" : audio.t("voci_sue_registrazioni"))
                        if r.minuti > 0 {
                            HStack(spacing: 6) {
                                Capsule().fill(r.daTe ? TintaPlaud.verde : TintaPlaud.tenue)
                                    .frame(width: max(3, 200 * CGFloat(r.minuti / massimo)), height: 8)
                                Text(ZonaRegistrazioni.numero(Int(r.minuti.rounded()))).monospacedDigit().font(Testo.secondario)
                            }



                            .fixedSize()
                        } else {
                            cella("")
                        }
                        cella(r.impronte > 0 ? "\(r.impronte)" : "").monospacedDigit()
                        cella(r.daDove).font(Testo.secondario).foregroundStyle(.secondary)
                        cella(r.ultima).font(Testo.secondario)
                    }
                    .padding(.vertical, 7)
                    if aperta(r), case .libreria(let p) = r {
                        GridRow {
                            PersonaAperta(p: p).gridCellColumns(5)
                        }
                        .padding(.bottom, 10)
                    }
                }
            }
            if tutte.count > mostrate {

                HStack(spacing: 10) {
                    Button(audio.t("azione_mostra_altre")) { mostrate += 30 }
                    let resto = tutte.count - mostrate
                    let chiave = resto == 1 ? "voci_altre_uno" : "voci_altre_n"
                    if !audio.tSeC_e(chiave).isEmpty {
                        Text(audio.t(chiave, ["n": ZonaRegistrazioni.numero(resto)]))
                            .font(Testo.secondario).foregroundStyle(.secondary)
                    }
                }
                .padding(.top, 10)
            }
        }
        .scheda()
    }
}


private enum RigaVoce: Identifiable {
    case libreria(AudioPersonaVoce)
    case soloNome(AudioSoloNome)

    var id: String {
        switch self {
        case .libreria(let p): "l:\(p.id)"
        case .soloNome(let p): "n:\(p.id)"
        }
    }
    var nome: String {
        switch self {
        case .libreria(let p): p.nome
        case .soloNome(let p): p.nome
        }
    }
    var apribile: Bool { if case .libreria(let p) = self { !p.impronte_elenco.isEmpty } else { false } }

    var idPersona: String {
        switch self {
        case .libreria(let p): p.id
        case .soloNome(let p): p.id
        }
    }


    var chiaveFiltro: String {
        switch self {
        case .libreria(let p): p.persona_id ?? ""
        case .soloNome(let p): Self.chiaveFiltro(p)
        }
    }


    static func chiaveFiltro(_ p: AudioSoloNome) -> String { p.chiave.isEmpty ? p.persona_id : p.chiave }
    var daTe: Bool { if case .libreria(let p) = self { p.da_te } else { false } }
    var minuti: Double { if case .libreria(let p) = self { p.minuti } else { 0 } }
    var impronte: Int { if case .libreria(let p) = self { p.impronte } else { 0 } }


    @MainActor var daDove: String {
        switch self {
        case .libreria(let p):
            let chiavi = Set(p.impronte_elenco.map(\.provenienza).filter { !$0.isEmpty })
            if chiavi == ["provenienza_da_te", "provenienza_etichetta"] {
                let s = AudioStore.condiviso.tSeC_e("provenienza_da_te_e_etichetta")
                if !s.isEmpty { return s }
            }
            var visti: [String] = []

            let ordinate = p.impronte_elenco.sorted { ($0.provenienza == "provenienza_da_te" ? 0 : 1) < ($1.provenienza == "provenienza_da_te" ? 0 : 1) }
            for i in ordinate where !i.provenienza_parola.isEmpty && !visti.contains(i.provenienza_parola) {
                visti.append(i.provenienza_parola)
            }
            return visti.joined(separator: ", ")
        case .soloNome(let p):
            return p.fonti.map(\.parola).joined(separator: ", ")
        }
    }


    @MainActor var ultima: String {

        if case .libreria(let p) = self, let f = p.frase_ultima, !f.isEmpty { return f }
        return ZonaRegistrazioni.giorno(ultimaInizio)
    }


    var ultimaInizio: String? {
        guard case .libreria(let p) = self else { return nil }
        return p.impronte_elenco.map(\.inizio).filter { !$0.isEmpty }.max()
    }
}




private struct TuaVoce: View {
    let tv: AudioTuaVoce
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        let strumenti = tv.per_strumento.filter { ($0.registrazioni ?? 0) > 0 }
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Circle().fill(TintaPlaud.verde).frame(width: 9, height: 9)
                Text((tv.titolo ?? "").isEmpty ? audio.t("voci_tua_voce") : (tv.titolo ?? "")).font(Testo.nome.weight(.semibold))
                if let f = tv.frase, !f.isEmpty {
                    Text(f).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
            }
            if strumenti.count > 1 {
                BarraPezzi(pezzi: strumenti.enumerated().map { i, s in .init(id: s.id, n: s.registrazioni ?? 0, colore: tintaBarra(i)) },
                           altezza: 8)
            }
            if !strumenti.isEmpty {
                DisposizioneACapo(spazio: 14, fraRighe: 6) {
                    ForEach(Array(strumenti.enumerated()), id: \.element.id) { i, s in
                        HStack(spacing: 6) {
                            if strumenti.count > 1 { RoundedRectangle(cornerRadius: 2).fill(tintaBarra(i)).frame(width: 9, height: 9) }
                            Text(ZonaRegistrazioni.numero(s.registrazioni ?? 0)).monospacedDigit().fontWeight(.semibold)
                            Text(s.parola ?? "")
                        }
                        .font(Testo.secondario)
                    }
                }
            }


            ForEach([tv.frase_da ?? "", tv.frase_simili ?? ""].filter { !$0.isEmpty }, id: \.self) { f in
                Text(f).font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .scheda(tinta: TintaPlaud.verde)
    }
}



private struct ImpronteTolte: View {
    let tolte: [AudioTolta]
    @Environment(Store.self) private var store
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        if !tolte.isEmpty {
            DisclosureGroup(ZonaRegistrazioni.conta("voci_tolte", tolte.count)) {
                VStack(alignment: .leading, spacing: 4) {
                    ForEach(Array(tolte.enumerated()), id: \.offset) { _, t in
                        HStack(alignment: .firstTextBaseline, spacing: 10) {

                            if let c = t.cattura, !c.isEmpty {
                                Button {
                                    ZonaRegistrazioni.apri(c, fra: tolte.compactMap(\.cattura).filter { !$0.isEmpty }, store)
                                } label: {
                                    Text(t.voce ?? "").font(Testo.secondario).foregroundStyle(TintaPlaud.accento)
                                }
                                .buttonStyle(.plain)
                            } else {
                                Text(t.voce ?? "").font(Testo.secondario)
                            }
                            Text(t.perche ?? "").font(Testo.secondario).foregroundStyle(.secondary)
                                .fixedSize(horizontal: false, vertical: true)
                            Spacer(minLength: 0)
                        }
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.top, 4)
            }
            .font(Testo.secondario)
            .foregroundStyle(.secondary)
        }
    }
}



private struct PersonaAperta: View {
    let p: AudioPersonaVoce
    @Environment(Store.self) private var store
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 10) {
                Text(audio.t("sezione_impronte")).font(Testo.secondario.weight(.semibold))
                Text([p.frase_impronte, p.frase_minuti].filter { !$0.isEmpty }.joined(separator: " · "))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                if p.poca_voce { Text(audio.t("poca_voce")).font(Testo.secondario).foregroundStyle(TintaPlaud.arancio) }
                Spacer(minLength: 0)
                Text(p.nel_kb ? audio.t("resto_persona_si") : audio.t("resto_persona_no"))
                    .font(Testo.secondario).foregroundStyle(.secondary)

                if let k = p.persona_id, !k.isEmpty {
                    Button(audio.t("voci_sue_registrazioni")) { ZonaRegistrazioni.registrazioniDi(k, nome: p.nome, store) }
                        .controlSize(.small)
                        .disabled(store.modoIstantanea)
                }
            }
            ForEach(p.impronte_elenco) { i in
                HStack(alignment: .firstTextBaseline, spacing: 10) {
                    Circle().fill(i.provenienza == "provenienza_da_te" ? TintaPlaud.verde : TintaPlaud.tenue).frame(width: 7, height: 7)
                    Text((i.giorno ?? "").isEmpty ? ZonaRegistrazioni.giorno(i.inizio) : (i.giorno ?? ""))

                        .font(Testo.secondario.monospacedDigit()).frame(width: 124, alignment: .leading)
                    Button {
                        ZonaRegistrazioni.apri(i.registrazione, fra: p.impronte_elenco.map(\.registrazione), store)
                    } label: {
                        Text(i.titolo).lineLimit(1).foregroundStyle(TintaPlaud.accento)
                    }
                    .buttonStyle(.plain)
                    .disabled(i.registrazione.isEmpty)
                    Text(i.voci.joined(separator: ", ")).font(Testo.secondario).foregroundStyle(.secondary)
                    Text(ZonaRegistrazioni.minuti(i.minuti)).font(Testo.secondario).foregroundStyle(.secondary)
                    Spacer(minLength: 0)
                    Text(i.provenienza_parola).font(Testo.secondario).foregroundStyle(.secondary)
                    PillolaFonte(parola: i.parola)
                }
            }

            ImpronteTolte(tolte: p.tolte)
        }
        .padding(12)
        .background(Superficie.incasso, in: RoundedRectangle(cornerRadius: Raggio.piccolo, style: .continuous))
    }
}






private struct RegistrazioneAperta: View {
    let r: AudioRegistrazione
    @Environment(Store.self) private var store
    private var audio: AudioStore { AudioStore.condiviso }



    private var conFigura: Bool { r.catture.count > 1 || !r.candidati.isEmpty || !r.chi_parla.isEmpty }

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.griglia) {
            barra
            VStack(alignment: .leading, spacing: 6) {
                Text(r.titolo).font(.title2.weight(.semibold)).fixedSize(horizontal: false, vertical: true)



                Text([r.quando, r.durata_parlato.isEmpty ? r.durata : r.durata_parlato, r.tipo_parola].filter { !$0.isEmpty }.joined(separator: " · "))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
                if !r.catture.isEmpty {
                    DisposizioneACapo(spazio: 6, fraRighe: 6) {
                        ForEach(r.catture) { c in PillolaFonte(parola: c.parola, link: c.link_fuori, segno: c.segno_testo, segnoParola: c.segno_parola) }
                    }
                }

                if r.temi == nil, let tema = r.catture.map(\.tema).first(where: { !$0.isEmpty }) {
                    (Text(audio.t("sezione_di_cosa") + " · ").foregroundStyle(.secondary) + Text(tema))
                        .font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
                }
                if !r.il_giorno.isEmpty {
                    DisclosureGroup(audio.t("sezione_il_giorno")) {
                        VStack(alignment: .leading, spacing: 3) {
                            Text(audio.t("giorno_calendario")).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                            ForEach(Array(r.il_giorno.enumerated()), id: \.offset) { _, g in
                                Text(g.titolo).font(Testo.secondario)
                            }
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(.top, 4)
                    }
                    .font(Testo.secondario)
                    .help(audio.t("aiuto_il_giorno"))
                }

                if !conFigura { RigheAncheIn(r: r) }


                if !conFigura { RigheRiassunti(r: r) }
            }

            let chiavi = ZonaRegistrazioni.gestiAperta + r.catture.map { "stacca:\($0.id)" }.filter { !ZonaRegistrazioni.gestiAperta.contains($0) }
            ForEach(chiavi, id: \.self) { k in
                if let e = audio.esito(k) { EsitoInRiga(e: e, chiave: k) }
            }

            if let p = r.perche, !p.riga.isEmpty { RigaPerche(r: r, p: p) }
            if conFigura { RegistrataDa(r: r) } else { RiquadroSoloSegnato(r: r) }
            if ChiParlaAperta.serve(r) { ChiParlaAperta(r: r) }
            if let temi = r.temi, !temi.elenco.isEmpty { TemiAperti(r: r, temi: temi) }
            if let resto = r.resto { RestoDiSecondBrain(r: r, resto: resto) }
            TrascrizioneAperta(r: r)
        }
    }



    private var barra: some View {
        let k = ZonaRegistrazioni.posizione
        let n = ZonaRegistrazioni.elencoAperto.count
        let vista = audio.moduli.first { $0.id == audio.vistaAVista }?.nome ?? audio.t("vista_tutte")
        return HStack(spacing: 12) {
            Button { audio.chiudi() } label: { Label(vista, systemImage: "chevron.left") }
                .buttonStyle(.borderless)
                .keyboardShortcut(.cancelAction)
            Spacer(minLength: Spazio.fratelli)
            Button { ZonaRegistrazioni.vai(-1, store) } label: { Image(systemName: "chevron.left") }
                .buttonStyle(.borderless)
                .disabled((k ?? 0) == 0)
            Button { ZonaRegistrazioni.vai(1, store) } label: { Image(systemName: "chevron.right") }
                .buttonStyle(.borderless)
                .disabled(k == nil || k! >= n - 1)
            Menu(audio.t("azione_di_piu")) {
                ForEach(r.catture) { c in
                    if let u = URL(string: c.link_fuori), !c.link_fuori.isEmpty {
                        Button(audio.t("azione_apri_fonte", ["fonte": c.parola])) { NSWorkspace.shared.open(u) }
                    }
                }
                if !conFigura {
                    ForEach(r.catture) { c in GestiCattura(r: r, c: c) }
                }
            }
            .fixedSize()
            .disabled(store.modoIstantanea)
        }
    }
}



private struct GestiCattura: View {
    let r: AudioRegistrazione
    let c: AudioCattura
    @Environment(Store.self) private var store
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        if c.tuttiIGesti.contains("usa_testo") {
            Button(parola("azione_usa_testo", L.l("Usa questo testo", "Use this text"))) {
                ZonaRegistrazioni.ricorda("usa_testo:\(r.id)|\(c.id)")
                Task { await audio.usaTesto(r.id, c.id, store) }
            }
        }
        if c.tuttiIGesti.contains("usa_audio") {
            Button(parola("azione_usa_audio", L.l("Usa questo audio", "Use this audio"))) {
                ZonaRegistrazioni.ricorda("usa_audio:\(r.id)|\(c.id)")
                Task { await audio.usaAudio(r.id, c.id, store) }
            }
        }
        if c.gesti.contains("principale") {
            Button(audio.t("azione_principale")) {
                ZonaRegistrazioni.ricorda("principale:\(r.id)|\(c.id)")
                Task { await audio.principale(r.id, c.id, store) }
            }
        }
        if c.gesti.contains("stacca") {
            Button(audio.t("azione_stacca_fonte", ["fonte": c.parola])) {
                ZonaRegistrazioni.ricorda("stacca:\(c.id)")
                Task { await audio.stacca(c.id, store) }
            }
            .help(audio.t("aiuto_stacca"))
        }
    }

    private func parola(_ chiave: String, _ riserva: String) -> String {
        let s = audio.tSeC_e(chiave)
        return s.isEmpty ? riserva : s
    }
}




private struct RigaPerche: View {
    let r: AudioRegistrazione
    let p: AudioPerche
    @Environment(Store.self) private var store
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            Image(systemName: "doc.text").foregroundStyle(TintaPlaud.accento)
            VStack(alignment: .leading, spacing: 6) {
                Text(p.riga).fixedSize(horizontal: false, vertical: true)
                if let f = p.frase_da_confermare, !f.isEmpty, !(p.da_confermare ?? []).isEmpty {
                    Text(f).font(Testo.secondario).foregroundStyle(TintaPlaud.arancio)
                        .padding(.horizontal, 7).padding(.vertical, 1)
                        .overlay(Capsule().strokeBorder(TintaPlaud.arancio, style: StrokeStyle(lineWidth: 1, dash: [3, 2])))
                        .fixedSize()
                }
            }
            Spacer(minLength: Spazio.fratelli)

            ViewThatFits(in: .horizontal) {
                HStack(spacing: 12) { azioni }
                VStack(alignment: .trailing, spacing: 6) { azioni }
            }
            .fixedSize()
        }
        .font(Testo.secondario)
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(TintaPlaud.accento.opacity(0.08), in: RoundedRectangle(cornerRadius: Raggio.piccolo, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo, style: .continuous).strokeBorder(TintaPlaud.accento.opacity(0.35), lineWidth: 1))
    }

    @ViewBuilder private var azioni: some View {
        if let t = p.torna_automatica, !t.isEmpty, (p.gesti ?? []).contains("automatica") || !(p.scelte_di_owner ?? []).isEmpty {
            Button(t) {
                ZonaRegistrazioni.ricorda("automatica:\(r.id)")
                Task { await audio.automatica(r.id, store) }
            }
            .buttonStyle(.link)
            .disabled(store.modoIstantanea)
        }
        Button((p.come_sceglie ?? "").isEmpty ? (audio.tSeC_e("azione_come_sceglie").isEmpty ? L.l("Come sceglie", "How it chooses")
                                                  : audio.t("azione_come_sceglie")) : (p.come_sceglie ?? "")) {
            ZonaRegistrazioni.apriRegoleAudio(store)
        }
        .buttonStyle(.link)
    }
}




struct RiquadroSoloSegnato: View {
    let r: AudioRegistrazione
    private var audio: AudioStore { AudioStore.condiviso }



    static func vale(_ r: AudioRegistrazione) -> Bool {
        if !(r.perche?.riquadro ?? []).isEmpty || r.perche?.caso == "solo_tactiq_altra_lingua" { return true }
        let conTesto = r.catture.filter { !$0.senza_parlato && ["trascritta", "solo_appunti"].contains($0.stato_fonte) }
        guard conTesto.count == 1, let c = conTesto.first else { return false }
        return c.segno_testo == "sbagliata" && r.catture.allSatisfy { $0.audio.isEmpty || $0.audio == "mai" }
    }


    private var frasi: [String] {
        let delMotore = (r.perche?.riquadro ?? []).map(\.frase).filter { !$0.isEmpty }
        if !delMotore.isEmpty { return delMotore }
        return [
            parola("solo_tactiq_nessuna_altra", L.l("Nessun'altra registrazione ha questa chiamata, e il suo audio non c'è.",
                                                     "No other recording has this call, and its audio isn't anywhere.")),
            parola("solo_tactiq_chi_parla", L.l("Chi parla e quando è giusto, viene da Meet. Le parole no.",
                                                 "Who speaks and when is right, it comes from Meet. The words aren't.")),
            parola("solo_tactiq_ricerca", L.l("Nella ricerca queste battute vengono dopo le altre, col segno.",
                                               "In search these lines come after the others, with the mark.")),
        ]
    }

    var body: some View {
        if Self.vale(r) {
            VStack(alignment: .leading, spacing: 4) {
                ForEach(frasi, id: \.self) { f in
                    Text(f).fixedSize(horizontal: false, vertical: true)
                }
            }
            .font(Testo.secondario)
            .padding(10)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(TintaPlaud.arancio.opacity(0.10), in: RoundedRectangle(cornerRadius: Raggio.piccolo, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo, style: .continuous).strokeBorder(TintaPlaud.arancio.opacity(0.6), lineWidth: 1))
        }
    }

    private func parola(_ chiave: String, _ riserva: String) -> String {
        let s = audio.tSeC_e(chiave)
        return s.isEmpty ? riserva : s
    }
}


private struct RigheAncheIn: View {
    let r: AudioRegistrazione
    @Environment(Store.self) private var store
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        let altre = r.anche_in.compactMap { $0.registrazione ?? $0.conversazione }.filter { !$0.isEmpty }
        ForEach(Array(r.anche_in.enumerated()), id: \.offset) { _, x in
            let frase = x.frase.flatMap { $0.isEmpty ? nil : $0 }
                ?? ((x.titolo ?? "").isEmpty ? nil : audio.t("anche_in", ["titolo": x.titolo ?? ""]))
            if let frase {
                if let id = x.registrazione ?? x.conversazione, !id.isEmpty {
                    Button { ZonaRegistrazioni.apri(id, fra: altre, store) } label: {
                        Label(frase, systemImage: "arrow.right.circle").font(Testo.secondario)
                            .multilineTextAlignment(.leading)
                    }
                    .buttonStyle(.borderless)
                    .help(audio.t("aiuto_apri_registrazione"))
                } else {
                    Text(frase).font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
            }
        }
    }
}




private struct RigheRiassunti: View {
    let r: AudioRegistrazione

    var body: some View {
        let frasi = r.riassunti.compactMap(\.frase).filter { !$0.isEmpty }
        ForEach(Array(frasi.enumerated()), id: \.offset) { _, f in
            Label(f, systemImage: "diamond").font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
        }

        if let a = r.ascolto, a.documento, !ChiParlaAperta.serve(r), let u = URL(string: a.link), !a.link.isEmpty, !a.frase.isEmpty {
            Button { NSWorkspace.shared.open(u) } label: { Label(a.frase, systemImage: "doc.text") }
                .buttonStyle(.borderless)
                .font(Testo.secondario)
        }
    }
}









private struct RegistrataDa: View {
    let r: AudioRegistrazione
    @Environment(Store.self) private var store
    private var audio: AudioStore { AudioStore.condiviso }


    struct Corsia: Identifiable {
        let id: String
        let fonte: String
        let nome: String
        let dentro: String
        let da: Date
        let a: Date
        let forse: Bool
        let senzaParlato: Bool
        let segno: String

        let segnati: [(Date, Date)]
        let cattura: AudioCattura?

        var nonUsata = false
    }


    struct Asse {
        let inizio: Date
        let fine: Date
        let chiamataDa: Date?
        let chiamataA: Date?
        var spezzato: Bool {
            guard let c = chiamataDa else { return false }
            return c.timeIntervalSince(inizio) > 1200
        }
        static let moncone: CGFloat = 96
        static let stacco: CGFloat = 10


        func x(_ t: Date, _ w: CGFloat) -> CGFloat {
            if spezzato, let c = chiamataDa {
                if t <= c { return Asse.moncone * CGFloat(max(0, t.timeIntervalSince(inizio)) / max(1, c.timeIntervalSince(inizio))) }
                let resto = max(1, w - Asse.moncone - Asse.stacco)
                return Asse.moncone + Asse.stacco + resto * CGFloat(t.timeIntervalSince(c) / max(60, fine.timeIntervalSince(c)))
            }
            return w * CGFloat(t.timeIntervalSince(inizio) / max(60, fine.timeIntervalSince(inizio)))
        }
    }



    private var larghezzaMinuti: CGFloat {
        r.chi_parla.contains { ($0.minuti ?? 1) > 0 && ($0.minuti ?? 1) < 0.5 } ? 132 : 56
    }


    private func larghezzaNomi(_ corsie: [Corsia], _ voci: [AudioVoceParla]) -> CGFloat {


        let nomi = corsie.map { ZonaRegistrazioni.larghezza($0.nome, punti: 13, peso: .semibold) + 56 }
        let etichette = voci.map {
            ZonaRegistrazioni.larghezza(ZonaRegistrazioni.etichettaVoce($0.voce, nome: $0.nome, altrimenti: $0.grado_parola), punti: 11)
        }
        let testo = ZonaRegistrazioni.larghezza(striscia, punti: 13, peso: .semibold)
        return min(260, max(96, (nomi + etichette + [testo]).max() ?? 96))
    }


    private var fuso: TimeZone? {
        if !r.fuso.isEmpty, let f = ZonaRegistrazioni.fuso(di: "2026-01-01T00:00:00" + r.fuso) { return f }
        return ZonaRegistrazioni.fuso(di: r.inizio)
    }

    private var striscia: String {
        let s = audio.tSeC_e("striscia_testo")
        return s.isEmpty ? L.l("Testo", "Text") : s
    }

    var body: some View {
        let principale = r.catture.first { $0.ruolo == "principale" } ?? r.catture.first
        let altre = r.catture.filter { $0.id != principale?.id }

        let perche = (r.perche?.unione ?? nil).nonVuota ?? altre.map(\.perche_parola).first { !$0.isEmpty } ?? ""
        VStack(alignment: .leading, spacing: 12) {
            TitoloScheda(titolo: audio.t("sezione_registrata_da"), dopo: perche) {

                if (r.perche?.riga ?? "").isEmpty, let p = principale, r.catture.count > 1 {
                    Text(audio.t("registrata_voci_da", ["fonte": p.parola])).font(Testo.secondario).foregroundStyle(.secondary)
                }
            }
            figura
            legenda
            righeSotto
            RiquadroSoloSegnato(r: r)
            ForEach(r.candidati) { c in candidato(c) }
        }
        .scheda()
    }



    @ViewBuilder private var legenda: some View {
        let (righe, asse) = corsie()
        let lingua = righe.contains { $0.segno == "sbagliata" || !$0.segnati.isEmpty } || pezzi().contains(where: \.segnato)
        let fuori = asse.spezzato && righe.contains { !$0.forse && !$0.senzaParlato && $0.da < (asse.chiamataDa ?? $0.da) }
        let forse = righe.contains(where: \.forse)
        let nonUsate = righe.contains(where: \.nonUsata)
        if lingua || fuori || forse || nonUsate {
            DisposizioneACapo(spazio: 16, fraRighe: 6) {
                if lingua {
                    voceLegenda(parola("legenda_altra_lingua", L.l("testo in un'altra lingua", "text in another language"))) {
                        RigheOblique(colore: TintaPlaud.arancio)
                    }
                }
                if fuori {
                    voceLegenda(parola("legenda_fuori_chiamata", L.l("registrato fuori dalla chiamata", "recorded outside the call"))) {
                        RigheOblique(colore: TintaPlaud.neutro.opacity(0.7))
                    }
                }
                if forse {
                    voceLegenda(parola("legenda_forse", L.l("forse la stessa, da confermare", "maybe the same, to confirm"))) {
                        RoundedRectangle(cornerRadius: 3).strokeBorder(TintaPlaud.neutro, style: StrokeStyle(lineWidth: 1, dash: [3, 2]))
                    }
                }
                if nonUsate {
                    voceLegenda(parola("legenda_non_usata", L.l("registrato, non usato qui", "recorded, not used here"))) {
                        RoundedRectangle(cornerRadius: 3).strokeBorder(TintaPlaud.neutro.opacity(0.7), lineWidth: 1)
                    }
                }
            }
            .font(Testo.secondario)
            .foregroundStyle(.secondary)
        }
    }

    private func voceLegenda<Segno: View>(_ testo: String, @ViewBuilder _ segno: () -> Segno) -> some View {
        HStack(spacing: 6) {
            segno().frame(width: 18, height: 10).clipShape(RoundedRectangle(cornerRadius: 3))
            Text(testo)
        }
        .fixedSize()
    }

    private func parola(_ chiave: String, _ riserva: String) -> String {
        let s = audio.tSeC_e(chiave)
        return s.isEmpty ? riserva : s
    }



    private func corsie() -> (righe: [Corsia], asse: Asse) {
        var righe: [Corsia] = []
        for c in r.catture {
            guard let d0 = ZonaRegistrazioni.data(c.inizio) else { continue }
            let da = d0.addingTimeInterval(c.scarto_s ?? 0)
            let durata = c.senza_parlato ? 0 : (c.durata_s ?? r.durata_s ?? 0)
            let segnati = c.finestre_segnate.compactMap { f -> (Date, Date)? in
                guard f.count == 2 else { return nil }
                return (da.addingTimeInterval(f[0]), da.addingTimeInterval(f[1]))
            }
            righe.append(Corsia(id: c.id, fonte: c.fonte, nome: c.parola, dentro: dentro(c), da: da, a: da.addingTimeInterval(durata),
                                forse: false, senzaParlato: c.senza_parlato, segno: c.segno_testo, segnati: segnati, cattura: c,
                                nonUsata: r.perche != nil && !c.senza_parlato && c.ruoli.isEmpty && c.ruoli_parola.isEmpty))
        }
        for c in r.candidati {
            guard let d = ZonaRegistrazioni.data(c.inizio) else { continue }


            righe.append(Corsia(id: "forse:" + c.cattura, fonte: c.fonte, nome: c.parola, dentro: audio.t("segno_forse_stessa"),
                                da: d, a: d.addingTimeInterval(c.durata_s ?? 0), forse: true, senzaParlato: false, segno: "",
                                segnati: [], cattura: nil))
        }
        let piene = righe.filter { !$0.senzaParlato }
        let inizio = (piene.isEmpty ? righe : piene).map(\.da).min() ?? Date()
        var fine = (piene.isEmpty ? righe : piene).map(\.a).max() ?? inizio

        for p in pezzi() { fine = max(fine, p.a) }
        let online = r.catture.filter { ["attio", "tactiq", "gdrive"].contains($0.fonte) && !$0.senza_parlato }.map(\.id)
        let chiamata = righe.filter { online.contains($0.id) }
        return (righe, Asse(inizio: min(inizio, pezzi().map(\.da).min() ?? inizio), fine: max(fine, inizio.addingTimeInterval(60)),
                            chiamataDa: chiamata.map(\.da).min(), chiamataA: chiamata.map(\.a).max()))
    }


    struct Pezzo {
        let fonte: String
        let etichetta: String
        let da: Date
        let a: Date
        let segnato: Bool
    }

    private func pezzi() -> [Pezzo] {
        guard !r.testo_pezzi.isEmpty else { return [] }
        let zero = ZonaRegistrazioni.data(r.testo_partenza_inizio)
            ?? r.cattura(r.perche?.testo_da ?? "").flatMap { c in ZonaRegistrazioni.data(c.inizio).map { $0.addingTimeInterval(c.scarto_s ?? 0) } }
        guard let zero else { return [] }
        return r.testo_pezzi.map { p in
            let nome = (p.etichetta ?? "").isEmpty ? (p.parola ?? "") : (p.etichetta ?? "")
            return Pezzo(fonte: p.fonte ?? r.cattura(p.cattura)?.fonte ?? "", etichetta: nome, da: zero.addingTimeInterval(p.da_s),
                         a: zero.addingTimeInterval(p.a_s), segnato: p.segnato ?? false)
        }
    }


    private func dentro(_ c: AudioCattura) -> String {
        if c.senza_parlato {


            if !c.stato_parola.isEmpty { return c.stato_parola }
            let s = audio.tSeC_e("cattura_solo_riassunto")
            return s.isEmpty ? L.l("riassunto, senza parlato", "summary, no speech") : s
        }


        return c.ruoli_parola
    }






    static func senzaTempo(_ righe: [Corsia], _ pezzi: [Pezzo]) -> Bool {
        pezzi.isEmpty && !righe.isEmpty && righe.allSatisfy { $0.senzaParlato || $0.a <= $0.da }
    }

    @ViewBuilder private var figura: some View {
        let (righe, _) = corsie()
        if Self.senzaTempo(righe, pezzi()) {
            elencoSenzaTempo(righe)
        } else {
            figuraSulTempo
        }
    }



    private func elencoSenzaTempo(_ righe: [Corsia]) -> some View {
        let nomi = larghezzaNomi(righe, [])
        return VStack(alignment: .leading, spacing: 10) {
            ForEach(righe) { c in
                HStack(alignment: .center, spacing: 12) {
                    testaCorsia(c).frame(width: nomi, alignment: .leading)
                    HStack(spacing: 8) {
                        if c.senzaParlato {
                            Rectangle().fill(TintaPlaud.neutro).frame(width: 8, height: 8).rotationEffect(.degrees(45))
                                .frame(width: 18)
                        } else if c.forse {
                            RoundedRectangle(cornerRadius: 3)
                                .strokeBorder(TintaPlaud.neutro, style: StrokeStyle(lineWidth: 1, dash: [3, 2]))
                                .frame(width: 18, height: 10)
                        } else if c.segno == "sbagliata" {
                            RigheOblique(colore: TintaPlaud.arancio).frame(width: 18, height: 10)
                                .clipShape(RoundedRectangle(cornerRadius: 3))
                        } else {
                            RoundedRectangle(cornerRadius: 3).fill(ColoriStrumento.colore(c.fonte).opacity(c.nonUsata ? 0 : 0.28))
                                .overlay(RoundedRectangle(cornerRadius: 3).strokeBorder(ColoriStrumento.colore(c.fonte).opacity(c.nonUsata ? 0.45 : 1), lineWidth: 1))
                                .frame(width: 18, height: 10)
                        }
                        if !c.dentro.isEmpty {
                            Text(c.dentro).font(Testo.secondario).foregroundStyle(.secondary)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                    }
                    Spacer(minLength: Spazio.fratelli)
                    Text(ZonaRegistrazioni.ora24(c.da, fuso: fuso)).font(Testo.secondario.monospacedDigit())
                        .foregroundStyle(.secondary).fixedSize()
                }
            }
        }
    }

    private var figuraSulTempo: some View {
        let (righe, asse) = corsie()
        let pz = pezzi()
        let vociDa = audio.vociDa(r) ?? r.principale



        let doveVoci = Set([vociDa, r.principale, r.perche?.voci_da ?? ""].filter { !$0.isEmpty })
        let voci = r.chi_parla.filter { doveVoci.contains($0.cattura) }
        func battuteDi(_ v: AudioVoceParla) -> [AudioBattuta] {
            audio.trascritti[v.cattura.isEmpty ? vociDa : v.cattura]?.battute ?? []
        }
        func zeroDi(_ v: AudioVoceParla) -> Date {
            r.cattura(v.cattura.isEmpty ? vociDa : v.cattura)
                .flatMap { c in ZonaRegistrazioni.data(c.inizio).map { $0.addingTimeInterval(c.scarto_s ?? 0) } } ?? asse.inizio
        }
        let nomi = larghezzaNomi(righe, voci)
        let minuti = larghezzaMinuti
        return VStack(alignment: .leading, spacing: 8) {

            HStack(spacing: 12) {
                Spacer().frame(width: nomi)
                GeometryReader { g in scritteSopra(pz, asse, g.size.width) }.frame(height: 16)
                Spacer().frame(width: minuti)
            }
            if !pz.isEmpty {
                HStack(spacing: 12) {
                    Text(striscia).font(Testo.nome).frame(width: nomi, alignment: .leading)
                    GeometryReader { g in strisciaTesto(pz, asse, g.size.width) }.frame(height: 18)
                    Spacer().frame(width: minuti)
                }
                Divider()
            }
            ForEach(righe) { c in
                HStack(spacing: 12) {
                    testaCorsia(c).frame(width: nomi, alignment: .leading)
                    GeometryReader { g in barra(c, asse, g.size.width) }.frame(height: 20)
                    Spacer().frame(width: minuti)
                }
            }
            if !voci.isEmpty {
                Divider().padding(.vertical, 2)
                ForEach(Array(voci.enumerated()), id: \.element.id) { i, v in
                    HStack(spacing: 12) {
                        Text(ZonaRegistrazioni.etichettaVoce(v.voce, nome: v.nome, altrimenti: v.grado_parola))
                            .font(Testo.secondario).lineLimit(1).frame(width: nomi, alignment: .leading)
                        GeometryReader { g in
                            let w = g.size.width
                            let colore = [TintaPlaud.forte, TintaPlaud.media, TintaPlaud.verde, TintaPlaud.tenue, TintaPlaud.neutro][i % 5]
                            let mie = Self.tratti(battuteDi(v), voce: v.voce, nome: v.nome)
                            let zeroVoci = zeroDi(v)


                            ZStack(alignment: .leading) {
                                Capsule().fill(Superficie.traccia).frame(height: 4)
                                ForEach(Array(mie.enumerated()), id: \.offset) { _, t in
                                    let a = asse.x(zeroVoci.addingTimeInterval(t.0), w)
                                    let b = asse.x(zeroVoci.addingTimeInterval(t.1), w)
                                    RoundedRectangle(cornerRadius: 2).fill(colore)
                                        .frame(width: max(3, b - a), height: 12)
                                        .offset(x: a)
                                }
                            }
                            .frame(height: 14)
                        }
                        .frame(height: 14)
                        Text(ZonaRegistrazioni.minuti(v.minuti))
                            .font(Testo.secondario.weight(.semibold)).monospacedDigit().lineLimit(1)
                            .frame(width: minuti, alignment: .leading)
                    }
                }
            }

            HStack(spacing: 12) {
                Spacer().frame(width: nomi)
                GeometryReader { g in tacche(asse, g.size.width) }.frame(height: 16)
                Spacer().frame(width: minuti)
            }
        }

        .background(alignment: .topLeading) {
            GeometryReader { g in
                let w = max(1, g.size.width - nomi - minuti - 24)
                if let a = asse.chiamataDa, let b = asse.chiamataA, b > a {
                    let xa = asse.x(a, w), xb = asse.x(b, w)
                    Rectangle().fill(Superficie.traccia.opacity(0.6))
                        .frame(width: max(0, xb - xa), height: max(0, g.size.height - 16))
                        .offset(x: nomi + 12 + xa)
                }
            }
        }
    }


    @ViewBuilder private func testaCorsia(_ c: Corsia) -> some View {
        HStack(spacing: 6) {
            if c.forse {
                Text(c.nome).font(Testo.nome).foregroundStyle(.secondary).lineLimit(1).padding(.leading, 15)
            } else {
                RoundedRectangle(cornerRadius: 2).fill(ColoriStrumento.colore(c.fonte)).frame(width: 9, height: 9)
                Text(c.nome).font(Testo.nome).lineLimit(1)
                if let k = c.cattura, !k.tuttiIGesti.filter({ ["usa_testo", "usa_audio", "principale", "stacca"].contains($0) }).isEmpty {
                    Menu {
                        GestiCattura(r: r, c: k)
                    } label: {
                        Image(systemName: "ellipsis")
                    }
                    .menuStyle(.borderlessButton)
                    .menuIndicator(.hidden)
                    .fixedSize()
                    .help(audio.tSeC_e("menu_cattura").isEmpty ? L.l("Che cosa fare con \(k.parola)", "What to do with \(k.parola)")
                          : audio.t("menu_cattura", ["fonte": k.parola]))
                    .disabled(store.modoIstantanea)
                }
            }
        }
    }



    @ViewBuilder private func barra(_ c: Corsia, _ asse: Asse, _ w: CGFloat) -> some View {
        let colore = ColoriStrumento.colore(c.fonte)
        let xa = asse.x(c.da, w)
        let xb = max(xa, asse.x(c.a, w))
        let lw = ZonaRegistrazioni.larghezza(c.dentro, punti: 12) + 14
        ZStack(alignment: .topLeading) {
            if c.senzaParlato {

                let xr = min(max(0, xa), w - 12)
                Rectangle().fill(TintaPlaud.neutro).frame(width: 9, height: 9).rotationEffect(.degrees(45))
                    .offset(x: xr, y: 5)
                Text(c.dentro).font(Font.callout).foregroundStyle(.secondary).fixedSize()
                    .offset(x: xr + 16 + lw <= w ? xr + 16 : max(0, xr - lw), y: 2)
            } else if c.forse {
                RoundedRectangle(cornerRadius: 4)
                    .strokeBorder(TintaPlaud.neutro, style: StrokeStyle(lineWidth: 1, dash: [4, 3]))
                    .frame(width: max(3, xb - xa), height: 20)
                    .offset(x: xa)
                let scritta = [c.dentro, orario(c)].filter { !$0.isEmpty }.joined(separator: " · ")
                scrittaCorsia(scritta, xa, xb, w, colore: Color.secondary)
            } else {

                let c0 = asse.spezzato ? asse.chiamataDa : nil
                if let c0, c.da < c0 {
                    let xm = asse.x(min(c.a, c0), w)
                    RigheOblique(colore: TintaPlaud.neutro.opacity(0.7))
                        .frame(width: max(3, xm - xa), height: 20)
                        .clipShape(RoundedRectangle(cornerRadius: 4))
                        .offset(x: xa)

                    let prima = Int((min(c.a, c0).timeIntervalSince(c.da) / 60).rounded())
                    let scritta = audio.tSeC_e("tratto_prima").isEmpty ? L.l("\(prima) min prima", "\(prima) min before")
                        : audio.t("tratto_prima", ["durata": ZonaRegistrazioni.minuti(Double(prima))])
                    if prima > 0, xm - xa >= ZonaRegistrazioni.larghezza(scritta, punti: 12) + 10 {
                        Text(scritta).font(Font.callout).foregroundStyle(.secondary).fixedSize()
                            .padding(.horizontal, 3)
                            .background(Superficie.scheda, in: RoundedRectangle(cornerRadius: 3))
                            .offset(x: xa + 3, y: 3)
                    }
                }
                let xc = c0.map { max(xa, asse.x(max(c.da, $0), w)) } ?? xa
                if xb > xc {
                    Group {
                        if c.segno == "sbagliata" {
                            RigheOblique(colore: TintaPlaud.arancio)
                        } else {
                            colore.opacity(c.nonUsata ? 0 : 0.28)
                        }
                    }
                    .frame(width: max(3, xb - xc), height: 20)
                    .clipShape(RoundedRectangle(cornerRadius: 4))
                    .overlay(RoundedRectangle(cornerRadius: 4)
                        .strokeBorder(c.nonUsata ? colore.opacity(0.45) : (c.segno.isEmpty || c.segno == "in_parte" ? colore : TintaPlaud.arancio),
                                      style: StrokeStyle(lineWidth: 1, dash: c.segno == "forse" ? [4, 3] : [])))
                    .offset(x: xc)
                }

                ForEach(Array(c.segnati.enumerated()), id: \.offset) { _, t in
                    let sa = asse.x(t.0, w), sb = asse.x(t.1, w)
                    RigheOblique(colore: TintaPlaud.arancio).frame(width: max(3, sb - sa), height: 20).offset(x: sa)
                }
                scrittaCorsia(c.dentro, xc, xb, w, colore: Color.primary, sopraRighe: !c.segno.isEmpty && c.segno != "forse")
            }
        }
        .frame(width: w, height: 20, alignment: .topLeading)
    }





    @ViewBuilder private func scrittaCorsia(_ s: String, _ xa: CGFloat, _ xb: CGFloat, _ w: CGFloat, colore: Color,
                                            sopraRighe: Bool = false) -> some View {
        if !s.isEmpty {
            let lw = ZonaRegistrazioni.larghezza(s, punti: 12)
            let dentro = xb - xa >= lw + 14
            let x: CGFloat = dentro ? xa + 7 : (xb + 8 + lw <= w ? xb + 8 : max(0, xa - 8 - lw))
            Text(s).font(Font.callout).foregroundStyle(colore).fixedSize()
                .padding(.horizontal, dentro && sopraRighe ? 4 : 0)
                .background { if dentro && sopraRighe { RoundedRectangle(cornerRadius: 3).fill(Superficie.scheda) } }
                .offset(x: dentro && sopraRighe ? x - 4 : x, y: 2)
        }
    }


    private func orario(_ c: Corsia) -> String {
        let a = ZonaRegistrazioni.ora24(c.da, fuso: fuso)
        return c.a > c.da ? "\(a)–\(ZonaRegistrazioni.ora24(c.a, fuso: fuso))" : a
    }


    private func strisciaTesto(_ pz: [Pezzo], _ asse: Asse, _ w: CGFloat) -> some View {
        ZStack(alignment: .topLeading) {
            ForEach(Array(pz.enumerated()), id: \.offset) { _, p in
                let xa = asse.x(p.da, w), xb = max(xa + 2, asse.x(p.a, w))
                let colore = ColoriStrumento.colore(p.fonte)
                Group {
                    if p.segnato { RigheOblique(colore: TintaPlaud.arancio) } else { colore.opacity(0.55) }
                }
                .frame(width: xb - xa - 1, height: 18)
                .clipShape(RoundedRectangle(cornerRadius: 3))
                .help(p.etichetta)
                .offset(x: xa)
                if xb - xa >= ZonaRegistrazioni.larghezza(p.etichetta, punti: 12, peso: .semibold) + 12 {

                    Text(p.etichetta).font(Font.callout.weight(.semibold)).foregroundStyle(.primary).fixedSize()
                        .padding(.horizontal, p.segnato ? 4 : 0)
                        .background { if p.segnato { RoundedRectangle(cornerRadius: 3).fill(Superficie.scheda) } }
                        .offset(x: xa + (p.segnato ? 3 : 6), y: 1)
                }
            }
        }
        .frame(width: w, height: 18, alignment: .topLeading)
    }


    private func scritteSopra(_ pz: [Pezzo], _ asse: Asse, _ w: CGFloat) -> some View {
        let chiamata = audio.tSeC_e("la_chiamata").isEmpty ? L.l("la chiamata", "the call") : audio.t("la_chiamata")
        let lc = ZonaRegistrazioni.larghezza(chiamata, punti: 12)
        return ZStack(alignment: .topLeading) {
            if let b = asse.chiamataA, asse.chiamataDa != nil {
                Text(chiamata).font(Font.callout).foregroundStyle(.secondary).fixedSize()
                    .offset(x: max(0, min(w - lc, asse.x(b, w) - lc)))
            }




            ForEach(Array(Self.postiSopra(pz, asse, w, lc).enumerated()), id: \.offset) { _, x in
                HStack(spacing: Self.staccoQuadretto) {
                    RoundedRectangle(cornerRadius: 2).fill(ColoriStrumento.colore(x.1.fonte)).frame(width: 8, height: 8)
                    Text(x.1.etichetta).font(Font.callout.weight(.semibold)).foregroundStyle(.primary)
                }
                .fixedSize()
                .offset(x: x.0)
            }
        }
        .frame(width: w, height: 16, alignment: .topLeading)
    }

    static let staccoQuadretto: CGFloat = 4



    static func postiSopra(_ pz: [Pezzo], _ asse: Asse, _ w: CGFloat, _ chiamata: CGFloat) -> [(CGFloat, Pezzo)] {
        var out: [(CGFloat, Pezzo)] = []
        var fine: CGFloat = -1
        let limite = asse.chiamataA.map { asse.x($0, w) - chiamata - 6 } ?? w
        for p in pz {
            let xa = asse.x(p.da, w), xb = asse.x(p.a, w)
            let scritta = ZonaRegistrazioni.larghezza(p.etichetta, punti: 12, peso: .semibold)
            guard xb - xa < scritta + 12 else { continue }

            let l = scritta + 8 + staccoQuadretto
            let x = max(max(0, xa), fine + 6)
            guard x + l <= min(w, limite) else { continue }
            out.append((x, p))
            fine = x + l
        }
        return out
    }


    private func tacche(_ asse: Asse, _ w: CGFloat) -> some View {
        let da = asse.spezzato ? (asse.chiamataDa ?? asse.inizio) : asse.inizio
        let posti = Self.postiTacche(asse, w, fuso: fuso)
        return ZStack(alignment: .topLeading) {
            if asse.spezzato {
                Text(ZonaRegistrazioni.ora24(asse.inizio, fuso: fuso)).font(Font.callout).monospacedDigit().foregroundStyle(.secondary)
                    .fixedSize()
                Text("//").font(Font.callout.weight(.semibold)).foregroundStyle(.secondary).fixedSize()
                    .offset(x: Asse.moncone + 1)
            }
            ForEach(posti, id: \.secondi) { p in
                Text(ZonaRegistrazioni.ora24(da.addingTimeInterval(p.secondi), fuso: fuso)).font(Font.callout).monospacedDigit()
                    .foregroundStyle(.secondary)
                    .fixedSize()
                    .offset(x: p.x)
            }
        }
        .frame(width: w, height: 16, alignment: .topLeading)
    }




    static func postiTacche(_ asse: Asse, _ w: CGFloat, fuso: TimeZone?) -> [(secondi: Double, x: CGFloat)] {
        let da = asse.spezzato ? (asse.chiamataDa ?? asse.inizio) : asse.inizio
        let durata = asse.fine.timeIntervalSince(da)
        let lw = ZonaRegistrazioni.larghezza("00:00", punti: 12) + 2
        let base: Double = durata > 1800 ? 900 : 300
        let passi: [Double] = [300, 600, 900, 1800, 3600, 7200, 14400, 28800].filter { $0 >= base }
        let passo = passi.first { p in asse.x(da.addingTimeInterval(p), w) - asse.x(da, w) >= lw + 10 } ?? passi.last ?? base
        var out: [(secondi: Double, x: CGFloat)] = []

        var fine: CGFloat = asse.spezzato ? Asse.moncone + 4 : -100
        var primaSpinta = false
        for s in tacche(da, durata, fuso: fuso, passo: passo) {
            let vera = asse.x(da.addingTimeInterval(s), w) - lw / 2
            let x = max(asse.spezzato ? Asse.moncone + 14 : 0, vera)
            guard x + lw <= w else { continue }
            if x < fine + 10 {


                guard primaSpinta, out.count == 1 else { continue }
                out.removeAll()
            }
            primaSpinta = out.isEmpty && x > vera
            out.append((s, x))
            fine = x + lw
        }
        return out
    }


    @ViewBuilder private var righeSotto: some View {
        let tempo = r.righe_tempo.compactMap(\.frase).filter { !$0.isEmpty }
        let riassunti = r.riassunti.compactMap(\.frase).filter { !$0.isEmpty }
        if !tempo.isEmpty || !r.anche_in.isEmpty || !riassunti.isEmpty || r.ascolto?.documento == true {
            VStack(alignment: .leading, spacing: 5) {
                ForEach(Array(tempo.enumerated()), id: \.offset) { _, f in
                    Label(f, systemImage: "clock").font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                RigheAncheIn(r: r)
                RigheRiassunti(r: r)
            }
        }
    }





    static func tratti(_ b: [AudioBattuta], voce: String, nome: String = "") -> [(Double, Double)] {
        let perEtichetta = b.contains { $0.voce == voce }
        let n = nome.trimmingCharacters(in: .whitespaces)
        func sua(_ x: AudioBattuta) -> Bool {
            if perEtichetta { return x.voce == voce }
            return !n.isEmpty && (x.voce == n || x.nome == n)
        }
        var out: [(Double, Double)] = []
        for (i, x) in b.enumerated() where sua(x) {
            let fine = max(x.a_s ?? (i + 1 < b.count ? b[i + 1].da_s : x.da_s + 5), x.da_s + 1)
            if let u = out.last, x.da_s - u.1 < 20 { out[out.count - 1].1 = max(u.1, fine) } else { out.append((x.da_s, fine)) }
        }
        return out
    }


    static func tacche(_ inizio: Date, _ durata: Double, fuso: TimeZone? = nil, passo scelto: Double? = nil) -> [Double] {
        let passo: Double = scelto ?? (durata > 1800 ? 900 : 300)
        let ora = inizio.timeIntervalSinceReferenceDate + Double((fuso ?? .current).secondsFromGMT(for: inizio))
        var s = (ora / passo).rounded(.up) * passo - ora
        var out: [Double] = []
        while s <= durata {
            out.append(s)
            s += passo
        }
        return out
    }

    private func candidato(_ c: AudioCandidato) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                PillolaStato(testo: audio.t("segno_forse_stessa"), tinta: "grigio")
                Text([c.parola, c.titolo, ZonaRegistrazioni.ora("", iso: c.inizio)].filter { !$0.isEmpty }.joined(separator: " · "))
                    .font(Testo.secondario)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if !c.frase.isEmpty {
                Text(c.frase).font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }

            HStack(spacing: 10) {
                Text(audio.t("domanda_stessa")).font(Testo.secondario)
                Spacer(minLength: 0)
                if c.gesti.contains("unisci") {
                    Button(audio.t("azione_unisci")) {
                        ZonaRegistrazioni.ricorda("unisci:\(c.cattura)|\(r.principale)")
                        Task { await audio.unisci(c.cattura, r.principale, store) }
                    }
                }
                if c.gesti.contains("diverse") {
                    Button(audio.t("azione_diverse")) {
                        ZonaRegistrazioni.ricorda("diverse:\(c.cattura)|\(r.principale)")
                        Task { await audio.diverse(c.cattura, r.principale, store) }
                    }
                        .buttonStyle(.borderless)
                }
            }
            .disabled(store.modoIstantanea)
        }
        .padding(10)
        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo)
            .strokeBorder(TintaPlaud.neutro.opacity(0.6), style: StrokeStyle(lineWidth: 1, dash: [4, 3])))
    }
}



private struct ChiParlaAperta: View {
    let r: AudioRegistrazione
    private var audio: AudioStore { AudioStore.condiviso }
    private var plaud: PlaudStore { PlaudStore.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            TitoloScheda(titolo: audio.t("sezione_chi_parla")) {
                if let a = r.ascolto {


                    if let f = a.file, !f.isEmpty, a.dove == "sul_mac" || a.dove == "mac" {
                        LettoreZona(file: f)
                    } else if a.documento, let u = URL(string: a.link), !a.link.isEmpty {

                        Button { NSWorkspace.shared.open(u) } label: { Label(a.frase, systemImage: "doc.text") }
                            .buttonStyle(.borderless)
                            .help(a.frase_altrove ?? "")
                    } else if let u = URL(string: a.link), !a.link.isEmpty, !a.senzaAudio(in: r), !a.documento {


                        Button { NSWorkspace.shared.open(u) } label: { Label(a.frase, systemImage: "arrow.up.right") }
                            .buttonStyle(.borderless)
                            .help(a.frase_altrove.flatMap { $0.isEmpty ? nil : $0 }
                                  ?? audio.t("ascolto_altrove", ["fonte": r.catture.first { $0.fonte == a.fonte }?.parola ?? a.fonte]))
                    }
                }
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 10)

            if !r.voci_separate && Self.conParlato(r) {
                Text(audio.t("voci_non_separate")).font(Testo.secondario).foregroundStyle(.secondary)
                    .padding(.horizontal, 14).padding(.bottom, 8)
            }
            let sinistra = colonnaSinistra
            ForEach(r.chi_parla) { v in
                Separatore().padding(.leading, 14)
                if let p = plaud.dati, let s = Self.speaker(v) {
                    VoceChiParla(p: p, v: s)
                } else {
                    rigaSenzaPulsanti(v, sinistra)
                }
            }
            if !r.cerano_anche.isEmpty {
                Separatore().padding(.leading, 14)
                DisclosureGroup(r.cerano_anche.count == 1 ? audio.t("cerano_anche_uno")
                                : audio.t("cerano_anche_n", ["n": "\(r.cerano_anche.count)"])) {
                    Text(r.cerano_anche.compactMap(\.nome).joined(separator: ", ")).font(Testo.secondario)
                        .frame(maxWidth: .infinity, alignment: .leading).padding(.top, 4)
                }
                .font(Testo.secondario)
                .padding(.horizontal, 14)
                .padding(.vertical, 9)
            }
        }
        .scheda(interno: 0)
    }


    static func conParlato(_ r: AudioRegistrazione) -> Bool {
        r.catture.isEmpty || r.catture.contains { !$0.senza_parlato }
    }




    static func serve(_ r: AudioRegistrazione) -> Bool {
        if !r.chi_parla.isEmpty || !r.cerano_anche.isEmpty || conParlato(r) { return true }
        guard let a = r.ascolto, !a.documento, !a.senzaAudio(in: r) else { return false }
        return a.sulMac || !a.link.isEmpty
    }




    static func speaker(_ v: AudioVoceParla) -> SpeakerModelloPlaud? {
        guard v.azioni == "plaud", let chiave = v.chiave, !chiave.isEmpty, let file = v.file_id, !file.isEmpty,
              let gesti = v.gesti_voce else { return nil }
        return SpeakerModelloPlaud(id: v.voce, speaker: v.voce, minuti: ZonaRegistrazioni.minuti(v.minuti), nome: v.nome,
                                   corsia: v.grado_parola, tinta: ZonaRegistrazioni.tinta(grado: v.grado), perche: v.perche ?? "",
                                   segni: v.segni, nome_pieno: v.nome, file_id: file, chiave: chiave, azioni: gesti,
                                   annullabile: v.annullabile)
    }



    private var colonnaSinistra: CGFloat {
        let scritte = r.chi_parla.flatMap { v in [v.voce != v.nome ? v.voce : "", ZonaRegistrazioni.minuti(v.minuti)] }
        return min(220, max(60, (scritte.map { ZonaRegistrazioni.larghezza($0, punti: 11) + 4 }).max() ?? 60))
    }

    private func rigaSenzaPulsanti(_ v: AudioVoceParla, _ sinistra: CGFloat) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            VStack(alignment: .leading, spacing: 2) {

                if v.voce != v.nome { Text(v.voce).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1) }
                let m = ZonaRegistrazioni.minuti(v.minuti)
                if !m.isEmpty { Text(m).font(Testo.secondario).monospacedDigit().foregroundStyle(.secondary).lineLimit(1) }
            }
            .frame(width: sinistra, alignment: .leading)
            VStack(alignment: .leading, spacing: 4) {
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    if !v.nome.isEmpty { Text(v.nome).font(Testo.nome) }
                    if !v.grado_parola.isEmpty { PillolaStato(testo: v.grado_parola, tinta: ZonaRegistrazioni.tinta(grado: v.grado)) }
                }
                if !v.segni.isEmpty {
                    Text(v.segni.joined(separator: " · ")).font(Testo.secondario).foregroundStyle(.secondary)
                }
            }
            Spacer(minLength: 0)
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 8)
    }
}





private struct TemiAperti: View {
    let r: AudioRegistrazione
    let temi: AudioTemi
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloScheda(titolo: audio.t("sezione_temi")) {
                Text(temi.frase).font(Testo.secondario).foregroundStyle(.secondary)
            }
            if !temi.avviso.isEmpty {
                Text(temi.avviso).font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            VStack(alignment: .leading, spacing: 6) {
                ForEach(temi.elenco) { t in
                    TemaAperto(r: r, t: t)
                    if t.id != temi.elenco.last?.id { Divider() }
                }
            }
        }
        .scheda()
    }
}


private struct TemaAperto: View {
    let r: AudioRegistrazione
    let t: AudioTema
    @Environment(Store.self) private var store


    @State private var aperto: Bool
    private var audio: AudioStore { AudioStore.condiviso }

    init(r: AudioRegistrazione, t: AudioTema) {
        self.r = r
        self.t = t
        _aperto = State(initialValue: Store.bancoConStatoFinto && ProgettiDati.bancoVar("SB_AUDIO_TEMA_APERTO") == t.id)
    }

    var body: some View {
        if t.delicato {
            testa.padding(.leading, 18)
        } else {
            DisclosureGroup(isExpanded: $aperto) {
                VStack(alignment: .leading, spacing: 8) {
                    if !t.riassunto.isEmpty {
                        Text(t.riassunto).font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
                    }
                    if !t.decisioni.isEmpty {
                        Text(audio.t("tema_decisioni")).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                        ForEach(Array(t.decisioni.enumerated()), id: \.offset) { _, d in
                            Text(d.testo).font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
                        }
                    }
                    if !t.impegni.isEmpty {
                        Text(audio.t("tema_impegni")).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                        ForEach(t.impegni) { i in riga(i) }
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.top, 4)
            } label: {
                testa
            }
            .font(Testo.secondario)
        }
    }

    private var testa: some View {
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            Text(t.titolo).font(Testo.secondario.weight(.semibold)).fixedSize(horizontal: false, vertical: true)
            if !t.tratti.isEmpty { Text(t.tratti).font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary) }
            if t.delicato, !t.nota.isEmpty { Text(t.nota).font(Testo.secondario).foregroundStyle(.secondary) }
            Spacer(minLength: Spazio.fratelli)
            if !t.progetti.isEmpty {


                let tutti = t.progetti.map { [$0.nome, $0.parola ?? ""].filter { !$0.isEmpty }.joined(separator: " · ") }
                let altri = tutti.count > 2 ? ", +\(tutti.count - 2)" : ""
                Text(tutti.prefix(2).joined(separator: ", ") + altri)
                    .font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)
                    .fixedSize(horizontal: true, vertical: false)
                    .layoutPriority(1)
                    .help(tutti.joined(separator: "\n"))
            }
        }
    }

    private func riga(_ i: AudioImpegno) -> some View {
        let chiave = "impegno:\(r.id)|\(i.id)"
        return HStack(alignment: .firstTextBaseline, spacing: 10) {
            VStack(alignment: .leading, spacing: 2) {
                Text(i.che_cosa).font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
                if let n = i.nota, !n.isEmpty { Text(n).font(Testo.secondario).foregroundStyle(.secondary) }
            }
            Spacer(minLength: Spazio.fratelli)
            if let e = audio.esito(chiave) { EsitoInRiga(e: e) }
            if let task = i.task {
                Label(task.titolo, systemImage: "checkmark.circle.fill").font(Testo.secondario).foregroundStyle(.secondary)
                    .lineLimit(1)
            } else if i.gesto == "fai_task" {
                Button { Task { await audio.faiTaskImpegno(r.id, i.id, store) } } label: {
                    Label(audio.t("azione_fai_task"), systemImage: "plus")
                }
                .buttonStyle(.link)
                .disabled(store.modoIstantanea)
            }
        }
    }
}



private struct RestoDiSecondBrain: View {
    let r: AudioRegistrazione
    let resto: AudioResto
    @Environment(Store.self) private var store
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloScheda(titolo: audio.t("sezione_resto")) {
                if let e = audio.esito("task:\(r.id)") { EsitoInRiga(e: e) }
                if r.gesti.contains("fai_task") {
                    Button { Task { await audio.faiTask(r.id, titolo: r.titolo, store) } } label: {
                        Label(audio.t("azione_fai_task"), systemImage: "plus")
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(store.modoIstantanea)
                }
            }
            Grid(alignment: .leadingFirstTextBaseline, horizontalSpacing: 16, verticalSpacing: 8) {
                GridRow {


                    let etichetta = resto.incontro?.etichetta ?? ""
                    let dettaglio = resto.incontro?.dettaglio ?? ""
                    Text(etichetta.isEmpty ? audio.t("resto_incontro") : etichetta).font(Testo.secondario).foregroundStyle(.secondary)
                    if resto.incontro?.esiste == true {
                        siNo(true, dettaglio.isEmpty ? audio.t("resto_incontro_dettaglio") : dettaglio)
                    } else {
                        siNo(false, resto.incontro?.frase ?? audio.t("resto_incontro_no"))
                    }
                }
                if !resto.persone.isEmpty {
                    Divider().gridCellColumns(2)
                    GridRow {
                        Text(audio.t("resto_persone")).font(Testo.secondario).foregroundStyle(.secondary)
                        DisposizioneACapo(spazio: 14, fraRighe: 6) {
                            ForEach(Array(resto.persone.enumerated()), id: \.offset) { _, p in
                                siNo(p.nel_kb, p.nome, dopo: p.nel_kb ? "" : p.frase)
                            }
                        }
                    }
                }
                Divider().gridCellColumns(2)
                GridRow {
                    Text(audio.t("resto_task")).font(Testo.secondario).foregroundStyle(.secondary)
                    if let elenco = resto.task?.elenco, !elenco.isEmpty {
                        VStack(alignment: .leading, spacing: 4) {
                            ForEach(elenco) { x in siNo(true, x.titolo) }
                        }
                    } else {
                        Text(resto.task?.frase ?? audio.t("resto_task_nessuna")).font(Testo.secondario).foregroundStyle(.secondary)
                    }
                }
            }
        }
        .scheda()
    }

    private func siNo(_ si: Bool, _ testo: String, dopo: String = "") -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 6) {
            if si {
                Image(systemName: "checkmark.circle.fill").foregroundStyle(TintaPlaud.verde)
            } else {
                Text(audio.t("valore_no")).font(Testo.minimo).padding(.horizontal, 5).padding(.vertical, 1)
                    .background(Superficie.riquadro, in: Capsule())
            }
            Text(testo).font(Testo.secondario)
            if !dopo.isEmpty { Text(dopo).font(Testo.secondario).foregroundStyle(.secondary) }
        }
        .fixedSize()
    }
}



private struct TrascrizioneAperta: View {
    let r: AudioRegistrazione
    @Environment(Store.self) private var store
    @State private var cerca = ""
    @State private var tutto = false
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        let scelte = r.trascrizione.linguette
        let attuale = audio.trascrizioneDa(r) ?? ""
        let testo = audio.trascritti[attuale]
        let q = cerca.trimmingCharacters(in: .whitespaces)
        let tutte = testo?.battute ?? []
        let battute = q.isEmpty ? tutte : tutte.filter { $0.testo.localizedStandardContains(q) || $0.nome.localizedStandardContains(q) }
        let voci = Set(tutte.map(\.voce)).count
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 8) {
                Text([audio.t("sezione_trascrizione"), r.durata_parlato.isEmpty ? r.durata : r.durata_parlato,
                      voci == 1 ? audio.t("trascrizione_voci_uno") : (voci > 1 ? audio.t("trascrizione_voci_n", ["n": "\(voci)"]) : "")]
                    .filter { !$0.isEmpty }.joined(separator: " · "))
                    .font(Testo.secondario.weight(.semibold))
                    .fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: Spazio.fratelli)
                pulsantiECerca(r, tutte: !(testo?.battute ?? []).isEmpty)
            }


            if scelte.count > 1 {
                DisposizioneACapo(spazio: 8, fraRighe: 6) {
                    ForEach(scelte, id: \.self) { c in
                        let su = c == attuale


                        Button(etichetta(c)) { Task { await audio.scegliTrascritto(c, per: r, store) } }
                            .buttonStyle(.plain)
                            .font(Testo.secondario)
                            .padding(.horizontal, 10).padding(.vertical, 2)
                            .background(su ? Color.primary : Color.clear, in: Capsule())
                            .foregroundStyle(su ? Color(nsColor: .textBackgroundColor) : Color.primary)
                            .overlay(Capsule().strokeBorder(Superficie.bordo, lineWidth: 1))
                            .overlay(alignment: .leading) { TaccaSegno(segno: r.cattura(c)?.segno_testo ?? "").padding(.vertical, 3) }
                            .help(r.cattura(c)?.segno_parola ?? "")
                            .fixedSize()
                    }
                }
            }


            ForEach(r.catture.filter { audio.trascrizioneDi($0.id) != nil }) { c in
                if let s = audio.trascrizioneDi(c.id), let p = s.parola, !p.isEmpty {
                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                        if s.inCorso { ProgressView().controlSize(.small) }
                        if r.catture.count > 1 { PillolaFonte(parola: c.parola) }
                        Text([p, s.frase_pezzo ?? ""].filter { !$0.isEmpty }.joined(separator: " · "))
                            .font(Testo.secondario).foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
            if let t = testo {
                if let f = t.frase, !f.isEmpty { Text(f).font(Testo.secondario).foregroundStyle(.secondary) }
                Grid(alignment: .leadingFirstTextBaseline, horizontalSpacing: 16, verticalSpacing: 6) {
                    ForEach(Array((tutto || !q.isEmpty ? battute : Array(battute.prefix(10))).enumerated()), id: \.offset) { _, b in
                        GridRow {


                            HStack(spacing: 6) {
                                if let f = b.fonte, !f.isEmpty, AudioStore.eComeScelto(attuale, r) {
                                    RoundedRectangle(cornerRadius: 1).fill(ColoriStrumento.colore(f)).frame(width: 3, height: 12)
                                        .help(b.parola ?? "")
                                }
                                Text(ZonaRegistrazioni.oraBattuta(b, tempi: b.cattura.flatMap { r.cattura($0)?.tempi } ?? t.tempi))
                                    .font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary)
                            }
                            Text(b.nome.isEmpty ? b.voce : b.nome).font(Testo.secondario).lineLimit(1)

                            if b.segnata == true {
                                (Text(altraLingua + "  ").foregroundStyle(TintaPlaud.arancio) + Text(b.testo))
                                    .font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
                            } else {
                                Text(b.testo).font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
                            }
                        }
                    }
                }
                if !tutto && q.isEmpty && battute.count > 10 {
                    Button(audio.t("azione_mostra_tutto")) { tutto = true }
                }
            } else if audio.trascrittoInLettura == attuale && !attuale.isEmpty {
                ProgressView().controlSize(.small)
            } else {
                Text(r.trascrizione.frase_senza_testo.flatMap { $0.isEmpty ? nil : $0 }
                     ?? audio.t("senza_testo", ["fonte": r.catture.first?.parola ?? ""]))
                    .font(Testo.secondario).foregroundStyle(.secondary)
            }
        }
        .scheda()
    }


    @ViewBuilder private func pulsantiECerca(_ r: AudioRegistrazione, tutte: Bool) -> some View {


        ForEach(r.catture.filter { $0.gesti.contains("trascrivi") }) { c in
            if let e = audio.esito("trascrivi:\(c.id)") { EsitoInRiga(e: e) }
            Button(r.catture.count > 1 ? audio.t("azione_trascrivi") + " · " + c.parola : audio.t("azione_trascrivi")) {
                Task { await audio.trascrivi(c.id, store) }
            }
            .disabled(store.modoIstantanea || Self.partito(audio.esito("trascrivi:\(c.id)")))
        }

        if tutte {
            CampoPiccolo(segnaposto: audio.t("cerca_trascrizione"), testo: $cerca).frame(maxWidth: 240)
        }
    }



    private func etichetta(_ c: String) -> String {
        if AudioStore.eComeScelto(c, r) {
            if let e = r.trascrizione.etichetta_scelto, !e.isEmpty { return e }
            let s = audio.tSeC_e("linguetta_come_scelto")
            return s.isEmpty ? L.l("Come scelto", "As chosen") : s
        }
        guard let k = r.cattura(c) else { return c }
        if k.senza_parlato {
            let s = audio.tSeC_e("linguetta_riassunto")
            return s.isEmpty ? L.l("Riassunto di \(k.parola)", "\(k.parola) summary") : audio.t("linguetta_riassunto", ["fonte": k.parola])
        }

        let gemelle = r.trascrizione.linguette.filter { $0 != c && r.cattura($0)?.parola == k.parola }
        if !gemelle.isEmpty, let d = k.durata_s, d > 0 {
            let m = ZonaRegistrazioni.minuti(d / 60)
            if !m.isEmpty { return "\(k.parola) · \(m)" }
        }
        return k.parola
    }


    private var altraLingua: String {
        if let p = audio.trascritti[audio.trascrizioneDa(r) ?? ""]?.parola_battuta_segnata, !p.isEmpty { return p }
        let s = audio.tSeC_e("segno_battuta")
        return s.isEmpty ? L.l("un'altra lingua", "another language") : s
    }


    static func partito(_ e: EsitoDomanda?) -> Bool {
        switch e {
        case .inCorso?, .scritta?: true
        default: false
        }
    }
}
