import AppKit
import SwiftUI


struct PaginaPipeline: View {
    let stato: Stato

    var body: some View {

        let sotto = stato.paginaRun?.sottotitolo_pipeline ?? ""
        PaginaScorrevole(stato: stato, titolo: "Pipeline",
                         sottotitolo: sotto.isEmpty ? L.l("\(stato.stadi.count) step in \(stato.fasi.count) fasi, nell'ordine in cui girano", "\(stato.stadi.count) steps in \(stato.fasi.count) phases, in the order they run") : sotto) {
            ForEach(Array(stato.fasi.enumerated()), id: \.element.id) { i, fase in
                SchedaFase(fase: fase, numero: i + 1, stato: stato)
            }
        }
    }
}

struct SchedaFase: View {
    let fase: Fase
    let numero: Int
    let stato: Stato
    @Environment(Store.self) private var store
    @Environment(\.accessibilityReduceMotion) private var ridotto

    private var aperta: Bool { !store.fasiChiuse.contains(fase.id) }
    private var scelta: Bool { store.selezione == .fase(fase.id) }

    var body: some View {
        VStack(spacing: 0) {
            Button {
                withAnimation(Movimento.cambio(ridotto)) {
                    if aperta { store.fasiChiuse.insert(fase.id) } else { store.fasiChiuse.remove(fase.id) }
                }
            } label: {




                ViewThatFits(in: .horizontal) {
                    testataLarga
                    testataStretta
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 12)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .contextMenu {
                Button(L.l("Mostra il dettaglio della fase", "Show the phase detail")) {
                    store.selezione = .fase(fase.id)
                    store.ispettore = true
                }
            }
            if aperta {
                Separatore()
                contenuto
                    .padding(.vertical, 6)
                    .transition(.opacity)
            }
        }
        .scheda(interno: 0)
        .overlay {
            RoundedRectangle(cornerRadius: Raggio.scheda, style: .continuous)
                .strokeBorder(Color.accentColor, lineWidth: scelta ? 2 : 0)
        }
    }




    private var testataLarga: some View {
        HStack(spacing: 14) {
            anello
            VStack(alignment: .leading, spacing: 2) {
                nomeFase(intero: false)
                Text(fase.descrizione).font(.subheadline).foregroundStyle(.secondary).lineLimit(1)
            }


            .layoutPriority(-1)
            Spacer(minLength: Spazio.fratelli)
            pillola
            dataFase()
            freccia
        }
    }


    private var testataStretta: some View {
        HStack(alignment: .top, spacing: 14) {
            anello
            VStack(alignment: .leading, spacing: 4) {
                nomeFase(intero: true)
                Text(fase.descrizione).font(.subheadline).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
                HStack(spacing: 10) {
                    pillola

                    dataFase(allineata: false)
                }
            }
            Spacer(minLength: Spazio.fratelli)
            freccia
                .padding(.top, 4)
        }
    }

    private var anello: some View {
        Anello(frazione: NodoFase.frazione(fase, stato: stato), colore: NodoFase.colore(fase), lato: 40, spessore: 4) {
            Text("\(numero)").font(.headline.monospacedDigit())
        }
        .help(L.l("Fase \(numero) di \(stato.fasi.count). Il cerchio si riempie con gli step al passo con i dati.", "Phase \(numero) of \(stato.fasi.count). The ring fills with the steps that are up to date with the data."))
    }


    private func nomeFase(intero: Bool) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 6) {


            if intero {
                Text(fase.nome).font(.headline).fixedSize(horizontal: false, vertical: true)
            } else {
                Text(fase.nome).font(.headline).lineLimit(1).minimumScaleFactor(0.85)
            }


            if !fase.etichetta.isEmpty {
                Etichetta(testo: fase.etichetta)
                    .fixedSize()
                    .help(Etichetta.aiuto)
            }
        }
    }

    private var pillola: some View {
        Pillola(segnale: .fase(fase))
            .fixedSize()
    }

    private func dataFase(allineata: Bool = true) -> some View {

        ColonnaData(testo: fase.data, campione: allineata ? stato.pipelineMotore?.campione_data : nil, font: .callout)
            .help(L.l("L'ultimo giro della fase, cioè la data più vecchia fra i suoi step.", "The phase's last run, that is the oldest date among its steps."))
    }

    private var freccia: some View {
        Image(systemName: "chevron.down")
            .font(.caption.weight(.semibold))
            .foregroundStyle(.secondary)
            .rotationEffect(.degrees(aperta ? 0 : -90))
            .help(aperta ? L.l("Chiudi la fase", "Close the phase") : L.l("Apri la fase", "Open the phase"))
    }

    @ViewBuilder private var contenuto: some View {
        VStack(spacing: 0) {


            if fase.id == "scarico", let nota = stato.pipelineMotore?.nota_fonti, !nota.isEmpty {
                RigaNota(simbolo: "tray.and.arrow.down.fill", tinta: .blue, testo: nota) {
                    Button(L.l("Apri le fonti", "Open the sources")) { store.vaiA(.fonti) }
                }
            }
            if fase.pagata && stato.azioni.runUnico {




                if let perche = fase.perche, !perche.isEmpty, fase.azione == nil {
                    RigaNota(simbolo: Simbolo.aPagamento, tinta: Color(nsColor: .systemGray), testo: perche) { EmptyView() }
                }
            } else if fase.pagata {
                RigaNota(simbolo: Simbolo.aPagamento, tinta: .purple,




                         testo: ParoleDati.frase("pipeline_coi_modelli_nota")
                            ?? (ModoSpesa.corrente == .chiave
                                ? L.l("Partono con la Full run completa, dopo la stima, la tua scelta stadio per stadio e due conferme.", "They start with the Complete full run, after the estimate, your step-by-step choice and two confirmations.")
                                : L.l("Partono con la Full run completa, sugli abbonamenti, dopo il conto dei documenti e la tua scelta stadio per stadio.", "They start with the Complete full run, using your subscriptions, after the count of the documents and your choice step by step."))) {
                    Button(L.l("Full run completa…", "Complete full run…")) { store.apriSpesa() }
                        .disabled(store.fermoS1(Azione(tipo: "full_completa", arg: "", etichetta: "")) != nil)
                }
            }


            if let perche = fase.perche, !perche.isEmpty, let azione = fase.azione {
                let tinta = Salute(motore: fase.salute) == .attenzione ? Color.orange : Color(nsColor: .systemGray)
                RigaNota(simbolo: "info.circle.fill", tinta: tinta, testo: perche) {
                    if let fermo = store.fermoS1(azione) {
                        Text(fermo).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(2)
                    } else {
                        Button(azione.etichetta) { store.esegui(azione) }
                    }
                }
            }
            ForEach(stato.stadi.filter { fase.stadi.contains($0.id) }) { s in
                RigaStadio(stadio: s)
            }
        }
    }
}



struct PipelineMotore: Codable, Hashable {
    let sottotitolo: String?

    let campione_data: String?

    let nota_fonti: String?
    let conti: ContiPipeline?

    let fonti: ContoFonti?

    let tessera_pipeline: TesseraPipeline?

    let come_lavora: [String: ComeLavora]?
}

struct ContoFonti: Codable, Hashable {
    let aggiornate: Int
    let automatiche: Int
    let a_mano: Int
}

struct TesseraPipeline: Codable, Hashable {
    let chiusi: Int
    let totale: Int
    let fermi: Int
    let da_quanto: String?
}

struct ComeLavora: Codable, Hashable {
    let incrementale: String?
    let se_fallisce: String?
}

struct ContiPipeline: Codable, Hashable {
    let stadi: Int?
    let fasi: Int?
    let fonti_scarico: Int?
}





struct ColonnaData: View {
    let testo: String
    let campione: String?
    var font: Font = Testo.secondario

    var body: some View {
        ZStack(alignment: .trailing) {
            if let c = campione, !c.isEmpty {
                Text(c).hidden().accessibilityHidden(true)
            }
            Text(testo)
        }
        .font(font.monospacedDigit())
        .foregroundStyle(.secondary)
        .lineLimit(1)
        .fixedSize()
    }
}


struct RigaNota<Azione: View>: View {
    let simbolo: String
    let tinta: Color
    let testo: String
    @ViewBuilder var azione: () -> Azione

    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: simbolo).foregroundStyle(tinta)
            Text(testo).font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: Spazio.fratelli)
            azione().buttonStyle(.bordered)
        }
        .padding(10)
        .background(tinta.opacity(0.08), in: RoundedRectangle(cornerRadius: 8, style: .continuous))
        .padding(.horizontal, 12)
        .padding(.vertical, 4)
    }
}

struct RigaStadio: View {
    let stadio: Stadio
    @Environment(Store.self) private var store
    @State private var sopra = false

    private var scelta: Bool { store.selezione == .stadio(stadio.id) }

    private var pagina: StadioPagina? { store.stato?.paginaRun?.stadi?[stadio.id] }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            pulsante
            if let p = pagina, let fermo = p.fermo_per, !fermo.isEmpty {
                nota(fermo, aiuto: p.fermo_per_aiuto, tinta: Salute.attenzione.colore)
            }
            if let p = pagina, let senza = p.senza_fonte, !senza.isEmpty {
                nota(senza, aiuto: p.senza_fonte_aiuto, tinta: Color(nsColor: .secondaryLabelColor))
            }
        }
    }


    private func nota(_ testo: String, aiuto: String?, tinta: Color) -> some View {
        Text(testo)
            .font(Testo.secondario)
            .foregroundStyle(tinta)
            .padding(.horizontal, 8)
            .padding(.vertical, 2)
            .background(tinta.opacity(0.10), in: Capsule())
            .padding(.leading, 76)
            .padding(.bottom, 4)
            .help(aiuto ?? "")
    }

    private var pulsante: some View {
        Button {
            store.selezione = .stadio(stadio.id)
            store.ispettore = true
        } label: {



            ViewThatFits(in: .horizontal) {
                HStack(spacing: 12) {
                    numeroESegnale




                    Text(stadio.nome)
                        .lineLimit(1)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .layoutPriority(-1)
                    parolaEData
                }
                VStack(alignment: .leading, spacing: 2) {
                    HStack(alignment: .firstTextBaseline, spacing: 12) {
                        numeroESegnale
                        Text(stadio.nome)
                            .fixedSize(horizontal: false, vertical: true)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    HStack(spacing: 12) {
                        Spacer(minLength: 0)
                        parolaEData
                    }
                }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 6)
            .background {
                RoundedRectangle(cornerRadius: 7, style: .continuous)
                    .fill(scelta ? Superficie.selezione : (sopra ? Superficie.incasso : .clear))
                    .padding(.horizontal, 6)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)

        .help(stadio.aiuto ?? stadio.parola)
        .onHover { sopra = $0 }
        .accessibilityLabel("\(stadio.posizione?.valore ?? "Step \(stadio.numero)"), \(stadio.nome), \(stadio.parola_breve ?? stadio.parola), \(stadio.data ?? "")")
    }


    @ViewBuilder private var numeroESegnale: some View {
        Text(numeroAVista)
            .font(Testo.secondario.monospacedDigit())
            .foregroundStyle(.secondary)
            .frame(width: 22, alignment: .trailing)
        if (pagina?.fermo_per ?? "").isEmpty {
            SegnaleView(segnale: .stadio(stadio, breve: true), compatto: true)
        } else {

            SegnaleView(segnale: Segnale(salute: .attenzione, simbolo: Simbolo.fermato, parola: pagina?.fermo_per ?? ""), compatto: true)
                .opacity(0.7)
        }
    }


    @ViewBuilder private var parolaEData: some View {
        Text(stadio.parola_breve ?? stadio.parola)
            .font(Testo.secondario)
            .foregroundStyle(.secondary)
            .lineLimit(1)
            .fixedSize()
        ColonnaData(testo: stadio.data ?? Quando.breve(stadio.ultimo.quando),
                    campione: store.stato?.pipelineMotore?.campione_data)
    }




    private var numeroAVista: String {
        if let n = stadio.numero_run?.valore { return "\(n)" }
        let motoreNumera = store.stato?.stadi.contains { $0.numero_run?.valore != nil } ?? false
        return motoreNumera ? "" : "\(stadio.numero)"
    }
}
