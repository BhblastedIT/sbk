import SwiftUI














enum Tono: String, Codable, Sendable {
    case neutro, attenzione, errore

    init(parola: String?) {
        self = Tono(rawValue: parola ?? "") ?? .neutro
    }


    static func colore(_ tono: String) -> Color {
        switch tono {
        case "attenzione": Salute.attenzione.colore
        case "errore": Salute.errore.colore
        default: Salute.neutra.colore
        }
    }

    var colore: Color { Tono.colore(rawValue) }
}


enum MisureQuadro {

    static let pallino: CGFloat = 9

    static let tesseraMinima: CGFloat = 170
}





struct RigaVerdetto {
    let testo: String
    var tono: String = Tono.neutro.rawValue
    var simbolo: String? = nil
    var azione: (@MainActor () -> Void)? = nil
}






struct VerdettoPagina<Destra: View>: View {
    let frase: String
    var tono: String = Tono.neutro.rawValue
    var righe: [RigaVerdetto] = []

    var aiuto: String? = nil
    private let destra: Destra?

    init(frase: String, tono: String = Tono.neutro.rawValue, righe: [RigaVerdetto] = [], aiuto: String? = nil,
         @ViewBuilder destra: () -> Destra) {
        self.frase = frase
        self.tono = tono
        self.righe = righe
        self.aiuto = aiuto
        self.destra = destra()
    }

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.simboloTesto) {
            HStack(alignment: .firstTextBaseline, spacing: Spazio.fratelli) {
                Circle().fill(Tono.colore(tono)).frame(width: MisureQuadro.pallino, height: MisureQuadro.pallino)
                    .alignmentGuide(.firstTextBaseline) { d in d[VerticalAlignment.center] + Spazio.simboloTesto }
                    .aiutoSeCe(aiuto)
                Text(frase)
                    .font(Testo.titoloSezione)
                    .fixedSize(horizontal: false, vertical: true)
                    .aiutoSeCe(aiuto)
                if let destra {
                    Spacer(minLength: Spazio.fratelli)
                    destra
                }
            }
            if !righe.isEmpty {
                Group {
                    ForEach(Array(righe.enumerated()), id: \.offset) { _, r in riga(r) }
                }
                .font(Testo.secondario)
                .padding(.leading, MisureQuadro.pallino + Spazio.fratelli)
                .fixedSize(horizontal: false, vertical: true)
            }
        }
    }

    @ViewBuilder private func riga(_ r: RigaVerdetto) -> some View {
        let stile: AnyShapeStyle = r.tono == Tono.neutro.rawValue ? AnyShapeStyle(.secondary) : AnyShapeStyle(Tono.colore(r.tono))
        if let azione = r.azione {
            Button(action: azione) {
                Text(r.testo + " ›").foregroundStyle(stile)
            }
            .buttonStyle(.plain)
        } else if let s = r.simbolo {
            Label(r.testo, systemImage: s).foregroundStyle(stile)
        } else {
            Text(r.testo).foregroundStyle(stile)
        }
    }
}

extension VerdettoPagina where Destra == EmptyView {
    init(frase: String, tono: String = Tono.neutro.rawValue, righe: [RigaVerdetto] = [], aiuto: String? = nil) {
        self.frase = frase
        self.tono = tono
        self.righe = righe
        self.aiuto = aiuto
        self.destra = nil
    }
}






struct DatiTessera: Codable, Identifiable, Hashable {
    struct Azione: Codable, Hashable {
        let tipo: String
        var arg: String = ""
    }

    let id: String
    let titolo: String
    let valore: String
    var nota: String? = nil
    var tono: String = Tono.neutro.rawValue
    var aiuto: String? = nil
    var azione: Azione? = nil
    var simbolo: String? = nil

    enum CodingKeys: String, CodingKey { case id, titolo, valore, nota, tono, aiuto, azione }

    init(id: String, titolo: String, valore: String, nota: String? = nil, tono: String = Tono.neutro.rawValue,
         aiuto: String? = nil, azione: Azione? = nil, simbolo: String? = nil) {
        self.id = id
        self.titolo = titolo
        self.valore = valore
        self.nota = nota
        self.tono = tono
        self.aiuto = aiuto
        self.azione = azione
        self.simbolo = simbolo
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decode(String.self, forKey: .id)
        titolo = try c.decode(String.self, forKey: .titolo)
        valore = try c.decode(String.self, forKey: .valore)
        nota = try c.decodeIfPresent(String.self, forKey: .nota)
        tono = try c.decodeIfPresent(String.self, forKey: .tono) ?? Tono.neutro.rawValue
        aiuto = try c.decodeIfPresent(String.self, forKey: .aiuto)
        azione = try? c.decodeIfPresent(Azione.self, forKey: .azione)
        simbolo = nil
    }
}

extension DatiTessera.Azione {
    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        tipo = try c.decode(String.self, forKey: .tipo)
        arg = try c.decodeIfPresent(String.self, forKey: .arg) ?? ""
    }
}






struct TesseraNumero: View {
    let dati: DatiTessera
    var tingi: Bool = true
    var alClic: (@MainActor () -> Void)? = nil


    var suggerimento: String? = nil


    var righeNota: Int = 1
    var alta: Bool = false

    private var neutro: Bool { dati.tono == Tono.neutro.rawValue }

    var body: some View {
        if let alClic {
            Button(action: alClic) { scheda }
                .buttonStyle(.plain)
                .accessibilityElement(children: .combine)
                .accessibilityHint(Text(suggerimento ?? ""))
                .help(dati.aiuto ?? "")
        } else {
            scheda
                .accessibilityElement(children: .combine)
                .help(dati.aiuto ?? "")
        }
    }

    private var scheda: some View {
        VStack(alignment: .leading, spacing: Spazio.righeTesto) {
            Text(dati.titolo).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)
            HStack(spacing: Spazio.simboloTesto) {
                if let s = dati.simbolo { Image(systemName: s) }
                Text(dati.valore).monospacedDigit()
            }
            .font(Testo.titoloSezione)
            .foregroundStyle(neutro ? Color.primary : Tono.colore(dati.tono))
            .lineLimit(1).minimumScaleFactor(0.8)
            if let n = dati.nota, !n.isEmpty {

                Text(n).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(righeNota)
                    .accessibilityHidden(n.trimmingCharacters(in: .whitespaces).isEmpty)
            }
        }
        .frame(maxWidth: .infinity, maxHeight: alta ? .infinity : nil, alignment: alta ? .topLeading : .leading)
        .contentShape(Rectangle())
        .scheda(interno: Spazio.interno, tinta: tingi && !neutro ? Tono.colore(dati.tono) : nil)
    }
}






struct FilaTessere: View {
    let tessere: [DatiTessera]
    var tingi: Bool = true

    var suggerimento: String? = nil




    var noteACapo: Bool = false
    var alClic: (DatiTessera) -> (@MainActor () -> Void)? = { _ in nil }

    var body: some View {
        ViewThatFits(in: .horizontal) {
            if noteACapo {
                HStack(alignment: .top, spacing: Spazio.interno) {
                    ForEach(tessere) { x in tessera(x, compagne: tessere, alta: true).frame(minWidth: MisureQuadro.tesseraMinima) }
                }
                .fixedSize(horizontal: false, vertical: true)
            } else {
                HStack(alignment: .top, spacing: Spazio.interno) {
                    ForEach(tessere) { x in tessera(x, compagne: tessere).frame(minWidth: MisureQuadro.tesseraMinima) }
                }
            }
            LazyVGrid(columns: [GridItem(.flexible(), spacing: Spazio.interno, alignment: .top),
                                GridItem(.flexible(), spacing: Spazio.interno, alignment: .top)],
                      alignment: .leading, spacing: Spazio.interno) {
                ForEach(Array(tessere.enumerated()), id: \.element.id) { i, x in
                    tessera(x, compagne: Self.rigaDellaGriglia(i, tessere))
                }
            }
        }
    }







    private func tessera(_ x: DatiTessera, compagne: [DatiTessera], alta: Bool = false) -> TesseraNumero {
        var d = x
        let unaHaLaNota = compagne.contains { $0.id != x.id && !($0.nota ?? "").isEmpty }
        if unaHaLaNota, (d.nota ?? "").isEmpty { d.nota = " " }
        return TesseraNumero(dati: d, tingi: tingi, alClic: alClic(x), suggerimento: suggerimento,
                             righeNota: noteACapo ? 2 : 1, alta: alta)
    }


    static func rigaDellaGriglia(_ i: Int, _ tessere: [DatiTessera]) -> [DatiTessera] {
        let primo = i - i % 2
        return Array(tessere[primo..<min(primo + 2, tessere.count)])
    }
}




struct VocePillola: Identifiable, Hashable {
    let id: String
    let nome: String
    let simbolo: String
    var numero: Int? = nil
    var aiuto: String? = nil
}





struct RigaPillole: View {
    let voci: [VocePillola]
    @Binding var scelta: String

    var body: some View {
        ViewThatFits(in: .horizontal) {
            riga
            ScrollView(.horizontal, showsIndicators: false) { riga }
        }
    }

    private var riga: some View {
        HStack(spacing: 2) {
            ForEach(voci) { v in pillola(v) }
            Spacer(minLength: 0)
        }
    }

    private func pillola(_ v: VocePillola) -> some View {
        let accesa = scelta == v.id
        return Button {
            scelta = v.id
        } label: {
            HStack(spacing: Spazio.simboloTesto) {
                Image(systemName: v.simbolo)
                Text(v.nome).lineLimit(1).fixedSize()
                if let n = v.numero, n > 0 {
                    Text("\(n)")
                        .font(.caption.weight(.semibold).monospacedDigit())
                        .padding(.horizontal, 5)
                        .padding(.vertical, 1)
                        .background(Color.secondary.opacity(0.22), in: Capsule())
                }
            }
            .font(.subheadline.weight(.medium))
            .padding(.horizontal, 9)
            .padding(.vertical, 6)
            .background(accesa ? Color.accentColor.opacity(0.18) : Color.clear, in: Capsule())
            .foregroundStyle(accesa ? Color.primary : Color.secondary)
            .contentShape(Capsule())
        }
        .buttonStyle(.plain)
        .help(v.aiuto ?? "")
        .accessibilityLabel(v.nome)
        .accessibilityAddTraits(accesa ? [.isButton, .isSelected] : .isButton)
    }
}


typealias PilloleImpostazioni = RigaPillole







struct RigaNonSiLegge: View {
    let testo: String

    var body: some View {
        Text(testo).font(Testo.secondario).foregroundStyle(.secondary)
    }
}




struct RigaNonAggiornato: View {
    let testo: String
    var aiuto: String = ""

    var body: some View {
        Label {
            Text(testo).fixedSize(horizontal: false, vertical: true)
        } icon: {
            Image(systemName: "clock.badge.exclamationmark")
        }
        .help(aiuto)
        .font(Testo.secondario)
        .foregroundStyle(.secondary)
    }
}






struct ApribileSulTitolo<Dentro: View>: View {
    let titolo: String
    @Binding var aperto: Bool
    var font: Font = Testo.corpo

    var aiuto: String? = nil
    @ViewBuilder let dentro: () -> Dentro

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Button {
                withAnimation(.easeInOut(duration: 0.15)) { aperto.toggle() }
            } label: {
                HStack(spacing: 6) {
                    Image(systemName: "chevron.right")
                        .font(.caption.weight(.semibold))
                        .rotationEffect(.degrees(aperto ? 90 : 0))
                        .frame(width: 12)
                    Text(titolo).font(font)
                    Spacer(minLength: 0)
                }
                .foregroundStyle(.secondary)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityValue(aperto ? parolaGenerale("aperto", L.l("aperto", "open"))
                                       : parolaGenerale("chiuso", L.l("chiuso", "closed")))
            .aiutoSeCe(aiuto)
            if aperto { dentro() }
        }
    }
}

extension View {


    @ViewBuilder func aiutoSeCe(_ aiuto: String?) -> some View {
        if let aiuto, !aiuto.isEmpty { help(aiuto) } else { self }
    }
}
