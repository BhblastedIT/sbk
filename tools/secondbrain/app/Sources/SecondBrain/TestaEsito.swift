import AppKit
import SwiftUI







struct PaginaRunMotore: Codable, Hashable {
    let schema: Int?
    let testa: TestaMotore?
    let barra: BarraMotore?
    let corsie: CorsieMotore?
    let passi_run_id: String?
    let passi: [String: CodaPasso]?
    let stadi: [String: StadioPagina]?
    let sottotitolo_pipeline: String?
    let pulsanti: [String: PulsanteMotore]?
    let foglio: FoglioRunMotore?
    let conti_nomi: [String: NomeConto]?
}

struct RigaTestaRun: Codable, Hashable {
    let segno: String
    let etichetta: String
    let testo: String
}

struct TestaMotore: Codable, Hashable {
    let simbolo: String
    let salute: String
    let titolo: String
    let destra: String
    let righe: [RigaTestaRun]
    let azione: Azione?
    let perche_niente: String?
    let niente: String?
    let run_id: String?
    let vivo: Bool?

    var livelli: [RigaTestaRun]? = nil
    var livelli_titolo: String? = nil


    var in_pausa: Bool? = nil
    var pausa_chiesta: Bool? = nil
}

struct TrattoFase: Codable, Hashable, Identifiable {
    let id: String
    let nome: String
    let peso: Double
    let stato: String
    let sotto: String
    let aiuto: String


    var parte: Double? = nil
}

struct BarraMotore: Codable, Hashable {
    let nome: String?
    let tratti: [TrattoFase]
    let adesso: Int?
    let vivo: Bool?
    let testa: String?
    let fine: String?

    var passo: String? = nil
}

struct CorsiaVista: Codable, Hashable, Identifiable {
    let id: String
    let nome: String
    let frazione: Double
    let adesso: String
    let fine: String
    let decide: Bool
    let aiuto: String
}

struct CorsieMotore: Codable, Hashable {
    let titolo: String
    let insieme: String
    let fine: String
    let voci: [CorsiaVista]
}

struct CodaPasso: Codable, Hashable {
    let testo: String
    let niente: Bool
    let aiuto: String?
}

struct StadioPagina: Codable, Hashable {
    let posizione: String?
    let fermo_per: String?
    let fermo_per_aiuto: String?
    let senza_fonte: String?
    let senza_fonte_aiuto: String?
}

struct PulsanteMotore: Codable, Hashable {
    let possibile: Bool
    let perche: String?
}

struct NomeConto: Codable, Hashable {
    let nome: String
    let aiuto: String
}

struct PassoFoglio: Codable, Hashable {
    let nome: String
    let durata: String
    let misure: String
    let aiuto: String?
}

struct RigaFoglio: Codable, Hashable, Identifiable {
    let numero: Int
    let id: String
    let nome: String
    let etichetta: String
    let durata: String
    let misure: String
    let poche: Bool
    let aiuto: String?
    let nota: String
    let sotto: String
    let dettaglio: [PassoFoglio]
}

struct ConfermaFoglio: Codable, Hashable {
    let titolo: String
    let messaggio: String
    let si: String
}

struct FoglioRunMotore: Codable, Hashable {
    let tipo: String
    let arg: String
    let titolo: String
    let sottotitolo: String
    let cifra: String
    let fine: String
    let nessuna_stima: String
    let tratti: [TrattoFase]
    let righe: [RigaFoglio]
    let fuori_titolo: String
    let fuori: [String]
    let senza_abbonamento: String
    let avvia: String
    let annulla: String
    let mostra_step: String
    let nascondi_step: String
    let doppia_conferma: Bool
    let conferma: ConfermaFoglio

    var modelli_riga: String? = nil
}




struct FoglioRunK4: Codable, Hashable {
    struct Passo: Codable, Hashable { let id: String?; let nome: String?; let durata: String?; let nota: String? }
    struct FaseK4: Codable, Hashable {
        let id: String
        let numero: Int?
        let nome: String?
        let etichetta: String?
        let durata: String?
        let s: Double?
        let nota: String?
        let poco_misurata: Bool?
        let senza_misura: Int?
        let step: [Passo]?
    }
    struct Quota: Codable, Hashable { let id: String; let quota: Double? }
    struct Modelli: Codable, Hashable { let documenti: String?; let quota: String?; let n_documenti: Int? }
    struct Fuori: Codable, Hashable { let tipo: String?; let id: String?; let testo: String? }
    struct Conferma: Codable, Hashable { let titolo: String?; let frase: String?; let si: String?; let annulla: String? }

    let titolo: String?
    let sottotitolo: String?
    let cifra: String?
    let fine: String?
    let totale_s: Double?
    let barra: [Quota]?
    let fasi: [FaseK4]?
    let modelli: Modelli?
    let fuori_titolo: String?
    let fuori: [Fuori]?
    let senza_abbonamento: String?
    let doppia_conferma: Bool?
    let conferma: Conferma?
    let avvia: String?
    let annulla: String?
    let da_contare: Bool?




    func comeFoglio(voce: VoceMenu?) -> FoglioRunMotore {
        let fasi = self.fasi ?? []
        let nomi = Dictionary(fasi.map { ($0.id, $0) }, uniquingKeysWith: { a, _ in a })
        let tratti = (barra ?? []).map { q in
            TrattoFase(id: q.id, nome: nomi[q.id]?.nome ?? q.id, peso: max(q.quota ?? 0, 0),
                       stato: "in_corso", sotto: "", aiuto: nomi[q.id]?.durata ?? "")
        }
        let righe = fasi.enumerated().map { i, f in
            RigaFoglio(numero: f.numero ?? i + 1, id: f.id, nome: f.nome ?? f.id, etichetta: f.etichetta ?? "",
                       durata: f.durata ?? "", misure: "", poche: f.poco_misurata ?? false, aiuto: nil,
                       nota: f.nota ?? "", sotto: "",
                       dettaglio: (f.step ?? []).map { p in
                           PassoFoglio(nome: p.nome ?? p.id ?? "", durata: p.durata ?? "", misure: p.nota ?? "", aiuto: nil)
                       })
        }
        let riga = [modelli?.documenti, modelli?.quota].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: ", ")
        return FoglioRunMotore(
            tipo: voce?.tipo ?? "run", arg: voce?.arg ?? "",
            titolo: titolo ?? "", sottotitolo: sottotitolo ?? "",
            cifra: cifra ?? "", fine: fine ?? "", nessuna_stima: "",
            tratti: tratti.contains { $0.peso > 0 } ? tratti : [],
            righe: righe,
            fuori_titolo: fuori_titolo ?? "",
            fuori: (fuori ?? []).compactMap { $0.testo }.filter { !$0.isEmpty },
            senza_abbonamento: senza_abbonamento ?? "",
            avvia: avvia ?? "", annulla: annulla ?? conferma?.annulla ?? "",
            mostra_step: ParoleDati.frase("foglio_mostra_step") ?? "",
            nascondi_step: ParoleDati.frase("foglio_nascondi_step") ?? "",
            doppia_conferma: doppia_conferma ?? true,
            conferma: ConfermaFoglio(titolo: conferma?.titolo ?? "", messaggio: conferma?.frase ?? "", si: conferma?.si ?? ""),
            modelli_riga: riga.isEmpty ? nil : riga)
    }
}

extension Stato {

    var paginaRun: PaginaRunMotore? { pagina_run?.valore }
}



extension Store {


    func fermoS1(_ azione: Azione) -> String? {
        if lanciando || daCache { return fermo(azione) }
        if let p = stato?.paginaRun?.pulsanti?[azione.tipo] {
            if p.possibile { return nil }
            let perche = p.perche ?? ""
            return perche.isEmpty ? (stato?.azioni.perche ?? "") : perche
        }

        if azione.tipo == "run" { return fermo(Azione(tipo: "full", arg: azione.arg, etichetta: azione.etichetta)) }
        return fermo(azione)
    }


    func codaPasso(run: String?, passo: String) -> CodaPasso? {
        guard let run else { return nil }
        if let p = stato?.paginaRun, p.passi_run_id == run, let c = p.passi?[passo] { return c }
        return codePassi[run]?[passo]
    }

    func caricaCodePassi(_ run: String) async {
        guard codePassi[run] == nil, stato?.paginaRun != nil else { return }
        struct Risposta: Decodable { let ok: Bool?; let passi: [String: CodaPasso]? }
        let r = await motore.chiedi(["coda-passi", run])
        if let e = try? JSONDecoder().decode(Risposta.self, from: r.dati), e.ok == true {
            codePassi[run] = e.passi ?? [:]
        }
    }
}





struct TestaEsito: View {
    let pagina: PaginaRunMotore


    var accanto: AnyView? = nil
    @Environment(Store.self) private var store
    @State private var livelliAperti = false

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            if let t = pagina.testa {
                HStack(alignment: .firstTextBaseline, spacing: 10) {


                    let saluteTesta = Salute(motore: t.salute)
                    Image(systemName: Simbolo.da(t.simbolo) ?? Simbolo.ok)
                        .foregroundStyle(saluteTesta == .ok ? Salute.neutra.colore : saluteTesta.colore)
                    Text(t.titolo).font(.headline).fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: Spazio.fratelli)
                    Text(t.destra).font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary).lineLimit(1)
                    if let accanto { accanto }
                }
                if !t.righe.isEmpty {
                    Grid(alignment: .leading, horizontalSpacing: 12, verticalSpacing: 8) {
                        ForEach(Array(t.righe.enumerated()), id: \.offset) { _, r in
                            GridRow(alignment: .firstTextBaseline) {
                                HStack(spacing: 6) {
                                    Pallino(segno: r.segno)
                                    Text(r.etichetta).font(Testo.secondario.weight(.semibold))
                                }
                                riga(r, testa: t)
                                    .gridColumnAlignment(.leading)

                                    .help(r.segno == "ok" ? (pagina.conti_nomi?["step_run"]?.aiuto ?? "") : "")
                            }
                        }
                    }
                }
                if let niente = t.niente, !niente.isEmpty {
                    Text(niente).font(Testo.secondario).foregroundStyle(.secondary)
                }



                if let livelli = t.livelli, !livelli.isEmpty {
                    ApribileSulTitolo(titolo: t.livelli_titolo ?? "", aperto: $livelliAperti, font: Testo.secondario) {
                        Grid(alignment: .leading, horizontalSpacing: 12, verticalSpacing: 6) {
                            ForEach(Array(livelli.enumerated()), id: \.offset) { _, r in
                                GridRow(alignment: .firstTextBaseline) {
                                    HStack(spacing: 6) {
                                        Pallino(segno: r.segno)
                                        Text(r.etichetta).font(Testo.secondario)
                                    }
                                    Text(r.testo).font(Testo.secondario).foregroundStyle(.secondary)
                                        .fixedSize(horizontal: false, vertical: true)
                                }
                            }
                        }
                        .padding(.top, 4)
                    }
                }
            }
            if let b = pagina.barra {
                if b.vivo == true, (b.testa ?? "").isEmpty == false || (b.fine ?? "").isEmpty == false {
                    HStack(alignment: .firstTextBaseline) {
                        Text(b.testa ?? "").font(Testo.nome).lineLimit(1).minimumScaleFactor(0.85)
                        Spacer(minLength: Spazio.fratelli)
                        Text(b.fine ?? "").font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary)
                    }
                }
                BarraSetteFasi(tratti: b.tratti, adesso: b.adesso, nome: b.nome ?? "")
            }
        }
    }


    @ViewBuilder private func riga(_ r: RigaTestaRun, testa t: TestaMotore) -> some View {
        if r.segno == "vuoto", let a = t.azione {
            HStack(alignment: .firstTextBaseline, spacing: 10) {
                if let fermo = store.fermoS1(a) {
                    Text(fermo.isEmpty ? r.testo : fermo).font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                } else {
                    Button(a.etichetta) { store.esegui(a) }
                        .buttonStyle(.borderedProminent)
                    Text(r.testo).font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
        } else {
            Text(r.testo).font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
        }
    }
}


struct Pallino: View {
    let segno: String

    var body: some View {
        Group {
            switch segno {
            case "ok": Circle().fill(Salute.ok.colore)
            case "attenzione": Circle().fill(Salute.attenzione.colore.opacity(0.7))
            case "errore": Circle().fill(Salute.errore.colore)
            default: Circle().strokeBorder(Color.secondary, lineWidth: 1.5)
            }
        }
        .frame(width: 9, height: 9)
        .accessibilityHidden(true)
    }
}





struct BarraSetteFasi: View {
    let tratti: [TrattoFase]
    let adesso: Int?
    let nome: String
    var minimo: CGFloat = 84

    var conNomi = true

    var body: some View {
        if conNomi { conIScritti } else { soloTratti }
    }

    private var soloTratti: some View {
        GeometryReader { g in
            let larghe = BarraSetteFasi.larghezze(tratti.map(\.peso), totale: g.size.width, minimo: minimo, spazio: 3)
            HStack(spacing: 3) {
                ForEach(Array(tratti.enumerated()), id: \.element.id) { i, t in
                    TrattoDisegnato(stato: t.stato, parte: t.parte)
                        .frame(width: larghe[i])
                        .help(t.aiuto)
                }
            }
        }
        .frame(height: 10)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(tratti.map(\.aiuto).joined(separator: " "))
    }

    private var conIScritti: some View {
        GeometryReader { g in
            let larghe = BarraSetteFasi.larghezze(tratti.map(\.peso), totale: g.size.width, minimo: minimo, spazio: 3)
            HStack(alignment: .top, spacing: 3) {
                ForEach(Array(tratti.enumerated()), id: \.element.id) { i, t in
                    VStack(alignment: .leading, spacing: 4) {
                        ZStack(alignment: .leading) {
                            TrattoDisegnato(stato: t.stato, parte: t.parte)
                            if i == adesso {

                                Image(systemName: "arrowtriangle.down.fill")
                                    .font(.system(size: 8))
                                    .foregroundStyle(Salute.inCorso.colore)
                                    .offset(y: -11)
                            }
                        }
                        .frame(height: 10)
                        Text(t.nome).font(.caption.weight(.semibold)).lineLimit(2)
                            .fixedSize(horizontal: false, vertical: true)
                        Text(t.sotto).font(.caption.monospacedDigit())
                            .foregroundStyle(t.stato == "non_chiuso" ? Salute.attenzione.colore : .secondary)
                            .lineLimit(1)
                    }
                    .frame(width: larghe[i], alignment: .leading)
                    .help(t.aiuto)
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel(t.aiuto)
                }
            }
        }
        .frame(height: 64)
        .accessibilityElement(children: .contain)
        .accessibilityLabel(nome)
    }



    static func larghezze(_ pesi: [Double], totale: CGFloat, minimo: CGFloat, spazio: CGFloat) -> [CGFloat] {
        let n = pesi.count
        guard n > 0 else { return [] }
        let utile = max(0, totale - spazio * CGFloat(n - 1))
        let minimo = min(minimo, utile / CGFloat(n))
        var fissi = Set<Int>()
        while true {
            let liberi = (0..<n).filter { !fissi.contains($0) }
            let resto = utile - minimo * CGFloat(fissi.count)
            let somma = liberi.map { max(0, pesi[$0]) }.reduce(0, +)
            guard somma > 0 else { return (0..<n).map { fissi.contains($0) ? minimo : resto / CGFloat(max(1, liberi.count)) } }
            let nuovi = liberi.filter { CGFloat(pesi[$0] / somma) * resto < minimo }
            if nuovi.isEmpty {
                return (0..<n).map { fissi.contains($0) ? minimo : CGFloat(pesi[$0] / somma) * resto }
            }
            fissi.formUnion(nuovi)
        }
    }
}







struct TrattoDisegnato: View {
    let stato: String
    let parte: Double?

    var body: some View {
        GeometryReader { g in
            let w = g.size.width
            ZStack(alignment: .leading) {
                Rectangle().fill(fondo)
                if stato == "saltato" {

                    Tratteggio().stroke(Color.secondary.opacity(0.45), lineWidth: 1.2)
                } else if let p = parte, stato == "in_corso" || stato == "non_chiuso" {

                    let fatta = p > 0 ? max(3, w * min(1, p)) : (stato == "in_corso" ? 3 : 0)
                    Rectangle()
                        .fill(stato == "in_corso" ? Salute.inCorso.colore : Salute.ok.colore.opacity(0.75))
                        .frame(width: fatta)
                }
            }
            .clipShape(RoundedRectangle(cornerRadius: 3, style: .continuous))
        }
    }


    private var fondo: Color {
        switch stato {
        case "fatto": Salute.ok.colore.opacity(0.75)
        case "non_chiuso": Salute.attenzione.colore.opacity(0.45)
        case "in_corso": parte == nil ? Salute.inCorso.colore : Salute.inCorso.colore.opacity(0.18)
        case "saltato": Superficie.traccia.opacity(0.35)
        default: Superficie.traccia
        }
    }
}


struct Tratteggio: Shape {
    func path(in r: CGRect) -> Path {
        var p = Path()
        var x = r.minX - r.height
        while x < r.maxX {
            p.move(to: CGPoint(x: x, y: r.maxY))
            p.addLine(to: CGPoint(x: x + r.height, y: r.minY))
            x += 6
        }
        return p
    }
}





struct CorsieConFine: View {
    let corsie: CorsieMotore

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .firstTextBaseline) {
                Text(corsie.insieme.isEmpty ? corsie.titolo : "\(corsie.titolo) · \(corsie.insieme)").font(.headline)
                Spacer(minLength: Spazio.fratelli)
                Text(corsie.fine).font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary)
            }


            Grid(alignment: .leading, horizontalSpacing: 12, verticalSpacing: 10) {
                ForEach(corsie.voci) { c in
                    GridRow {
                        Text(c.nome)
                            .font(c.decide ? Testo.nome : Testo.corpo)
                            .lineLimit(1)
                            .frame(maxWidth: 170, alignment: .leading)
                        BarraEta(frazione: max(0.02, c.frazione), colore: c.frazione >= 1 ? Salute.ok.colore : Salute.inCorso.colore)
                            .frame(minWidth: 80)
                            .help(c.aiuto)
                        Text([c.adesso, c.fine].filter { !$0.isEmpty }.joined(separator: " · "))
                            .font(Testo.secondario.monospacedDigit())
                            .foregroundStyle(.secondary)
                            .lineLimit(1)
                            .frame(minWidth: 150, alignment: .trailing)
                            .gridColumnAlignment(.trailing)
                            .help(c.aiuto)
                    }
                }
            }
        }
        .scheda(interno: 18)
    }
}







struct FoglioRunUnico: View {
    let foglio: FoglioRunMotore
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var chiudi
    @State private var aperta: String?
    @State private var conferma = false

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.griglia) {
            TitoloFoglio(simbolo: Simbolo.fullRun, tinta: .blue, titolo: foglio.titolo, sottotitolo: foglio.sottotitolo)
            if !foglio.cifra.isEmpty {
                HStack(alignment: .firstTextBaseline) {
                    Cifra(testo: foglio.cifra, dimensione: 24)
                    Spacer(minLength: Spazio.fratelli)
                    Text(foglio.fine).font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary)
                }
            } else if !foglio.nessuna_stima.isEmpty {
                Text(foglio.nessuna_stima).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }

            if let m = foglio.modelli_riga {
                Label(m, systemImage: Simbolo.aPagamento).font(Testo.secondario).foregroundStyle(.secondary)
            }
            if !foglio.tratti.isEmpty {
                BarraSetteFasi(tratti: foglio.tratti.map { TrattoFase(id: $0.id, nome: $0.nome, peso: $0.peso, stato: "in_corso", sotto: "", aiuto: $0.aiuto) },
                               adesso: nil, nome: foglio.titolo, minimo: 8, conNomi: false)
            }
            if !foglio.righe.isEmpty {
                VStack(spacing: 0) {
                    ForEach(foglio.righe) { r in
                        if r.numero > 1 { Separatore() }
                        rigaFase(r)
                    }
                }
                .padding(.horizontal, 12)
                .background(Superficie.incasso, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
            }
            if !foglio.fuori.isEmpty {
                VStack(alignment: .leading, spacing: 6) {
                    Text(foglio.fuori_titolo).font(Testo.nome)
                    ForEach(foglio.fuori, id: \.self) { f in
                        Label(f, systemImage: Simbolo.saltato).font(Testo.secondario)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
            PrimaDiPartire()
            AvvisoSonno()
            if !foglio.senza_abbonamento.isEmpty {
                Text(foglio.senza_abbonamento).font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            HStack {
                Spacer()

                Button(foglio.annulla, role: .cancel) { chiudi() }
                    .keyboardShortcut(.cancelAction)
                Button(foglio.avvia) {
                    if foglio.doppia_conferma { conferma = true } else { avvia() }
                }
                .buttonStyle(.borderedProminent)
                .disabled(store.fermoS1(Azione(tipo: foglio.tipo, arg: foglio.arg, etichetta: "")) != nil)
            }
        }
        .secondaConferma($conferma, titolo: foglio.conferma.titolo, messaggio: foglio.conferma.messaggio,
                         pulsante: foglio.conferma.si) {
            avvia()
        }
    }

    private func avvia() {
        chiudi()
        Task { await store.lancia(tipo: foglio.tipo, arg: foglio.arg) }
    }

    @ViewBuilder private func rigaFase(_ r: RigaFoglio) -> some View {
        let aperto = aperta == r.id
        VStack(alignment: .leading, spacing: 4) {
            Button {
                aperta = aperto ? nil : r.id
            } label: {
                HStack(alignment: .firstTextBaseline, spacing: 10) {
                    Text("\(r.numero)").font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary)
                        .frame(width: 14, alignment: .trailing)
                    Text(r.nome).font(Testo.nome).lineLimit(1)
                    Text(r.etichetta).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)
                    Spacer(minLength: Spazio.fratelli)
                    Text(r.durata).font(Testo.cifreInColonna)
                        .foregroundStyle(r.poche ? .secondary : .primary)
                    if !r.misure.isEmpty {
                        Text(r.misure).font(Testo.secondario).foregroundStyle(.secondary)
                    }
                    Image(systemName: aperto ? "chevron.down" : "chevron.right")
                        .font(.caption.weight(.semibold)).foregroundStyle(.secondary)
                        .accessibilityLabel(aperto ? foglio.nascondi_step : foglio.mostra_step)
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .help(r.aiuto ?? "")
            if !r.nota.isEmpty || !r.sotto.isEmpty {


                Text([r.sotto, r.nota].filter { !$0.isEmpty }.joined(separator: " · "))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.leading, 24)
            }
            if aperto {
                ForEach(Array(r.dettaglio.enumerated()), id: \.offset) { _, p in
                    HStack(spacing: 10) {
                        Text(p.nome).font(Testo.secondario).lineLimit(1)
                        Spacer(minLength: Spazio.fratelli)
                        Text(p.durata).font(Testo.secondario.monospacedDigit())
                        Text(p.misure).font(Testo.secondario).foregroundStyle(.secondary)
                    }
                    .padding(.leading, 24)
                    .help(p.aiuto ?? "")
                }
            }
        }
        .padding(.vertical, 8)
    }
}
