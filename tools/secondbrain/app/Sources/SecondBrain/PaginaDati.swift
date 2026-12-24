import SwiftUI

/// (Data section) «Data» gathers the six engine views in one place: a row of sheets on top (Overview, Sources, Pipeline,
/// Run, Rules, Cost and API key) in the same idiom as the Tasks and Inspiration views, and below the chosen sheet's page,
/// whole as before. The six pages do not change: they are only hosted here. The chosen sheet lives in `store.tabDati`,
/// remembered between one opening and the next.
struct PaginaDati: View {
    let stato: Stato
    @Environment(Store.self) private var store

    var body: some View {


        VStack(alignment: .leading, spacing: 0) {
            BarraFoglietti()
            Rectangle().fill(Superficie.separatore).frame(height: 1)
            pagina
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    /// the chosen sheet's page, identical to when it was a section of its own. Any other value falls back to Overview,
    /// the first sheet.
    @ViewBuilder private var pagina: some View {
        switch store.tabDati {
        case .fonti: PaginaFonti(stato: stato)
        case .pipeline: PaginaPipeline(stato: stato)
        case .run: PaginaRun(stato: stato)
        case .spesa: PaginaSpesa(stato: stato)
        case .regole: PaginaRegole(stato: stato)
        default: Panoramica(stato: stato)
        }
    }
}

/// The row of sheets on top of «Data»: one pill for each of the six engine views, with its badge when it has something to
/// look at and the run pulse on «Run». Not a system TabView: a row of pills consistent with the rest of the app.
struct BarraFoglietti: View {
    @Environment(Store.self) private var store

    var solo: Bool? = nil

    var body: some View {
        if let stretta = solo {
            riga(stretta: stretta)
        } else {
            tutte
        }
    }

    private var tutte: some View {










        ViewThatFits(in: .horizontal) {
            riga(stretta: false)
            riga(stretta: true)
            ScrollView(.horizontal, showsIndicators: false) { riga(stretta: true) }
        }
        .background(Superficie.scheda)
    }

    private func riga(stretta: Bool) -> some View {
        HStack(spacing: 2) {
            ForEach(Sezione.motore) { s in
                Foglietto(sezione: s, soloSimbolo: stretta)
            }
            Spacer(minLength: 0)
        }
        .padding(.horizontal, 28)
        .padding(.vertical, 10)
    }
}

/// A sheet of the «Data» row: symbol, name, the number when there is something to look at, lit when it is the chosen one.
/// «Run» pulses when a run is alive, as its bar item pulsed before the Data section.
struct Foglietto: View {
    let sezione: Sezione

    var soloSimbolo: Bool = false
    @Environment(Store.self) private var store

    var body: some View {
        let scelto = store.tabDati == sezione
        let vivo = sezione == .run && (store.runVivo != nil || store.stato?.da_fuori.attivo == true)
        let n = store.conteggioMotore(sezione)
        let senzaNome = soloSimbolo && !scelto
        Button {
            store.tabDati = sezione
        } label: {
            HStack(spacing: Spazio.simboloTesto) {
                Image(systemName: sezione.simbolo)
                    .symbolEffect(.pulse, options: .repeating, isActive: vivo)
                if !senzaNome {
                    Text(sezione.nome)
                        .lineLimit(1)
                        .fixedSize()
                }
                if n > 0 {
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
            .background(scelto ? Color.accentColor.opacity(0.18) : Color.clear, in: Capsule())
            .foregroundStyle(scelto ? Color.primary : Color.secondary)
            .contentShape(Capsule())
        }
        .buttonStyle(.plain)

        .help(senzaNome ? "\(sezione.nome). \(store.aiutoFoglietto(sezione))" : store.aiutoFoglietto(sezione))
        .accessibilityLabel(sezione.nome)
        .accessibilityAddTraits(scelto ? [.isButton, .isSelected] : .isButton)
    }
}
