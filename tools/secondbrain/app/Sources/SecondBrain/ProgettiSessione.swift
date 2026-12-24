import SwiftUI



@MainActor
enum AggancioProvaRicerca {
    static let prova: ((String) -> Int32)? = { RicercaProgetti.prova(casi: $0) }



    static func metti() {
        AggancioRicercaProgetti.cerca = { testo in
            RicercaProgetti.cerca(testo).map {
                ProgettoTrovato(id: $0.id, nome: $0.nome, punti: Double($0.punti), perche: $0.frase.isEmpty ? nil : $0.frase)
            }
        }
        AggancioRicercaProgetti.aggiorna = { firma in _ = RicercaProgetti.aggiorna(firma: firma) }
        AggancioRicercaProgetti.nomi = { RicercaProgetti.nomiDiRipiego($0) }
    }
}







struct FoglioSessioneProgetto: View {
    let id: String
    @Environment(Store.self) private var store
    @State private var istruzioni = ""
    @State private var contesto: String? = nil
    @State private var contestoLetto = false
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let t = dati.schede[id]?.testata ?? dati.riga(id)?.testata
        let nome = t?.nome ?? ""
        VStack(alignment: .leading, spacing: 12) {
            TitoloFoglioProgetto(id: id, titolo: dati.t("foglio_sessione_titolo", L.l("Una sessione su «{nome}»", "A session on “{nome}”"),
                                                        ["nome": nome]))
            Text(dati.t("gesto_sessione_aiuto", L.l("Apre una sessione col contesto del progetto e le tue istruzioni, già legata al progetto.",
                                                    "Opens a session with the project's context and your instructions, already linked to the project.")))
                .font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)

            Text(dati.t("foglio_sessione_contesto", L.l("Quello che la sessione legge per primo", "What the session reads first")))
                .font(Testo.secondario.weight(.semibold))
            ScrollView {
                Text(testoContesto)
                    .font(.system(size: 11, design: .monospaced))
                    .foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .textSelection(.enabled)
                    .padding(8)
            }
            .frame(height: 170)
            .background(RoundedRectangle(cornerRadius: 6).fill(Color.primary.opacity(0.04)))
            .overlay(RoundedRectangle(cornerRadius: 6).stroke(Color.primary.opacity(0.08)))

            Text(dati.t("foglio_sessione_campo", L.l("Che cosa deve fare", "What it should do")))
                .font(Testo.secondario.weight(.semibold))
            TextEditor(text: $istruzioni)
                .font(Testo.secondario)
                .frame(height: 80)
                .scrollContentBackground(.hidden)
                .padding(4)
                .background(RoundedRectangle(cornerRadius: 6).fill(Color.primary.opacity(0.04)))
                .overlay(RoundedRectangle(cornerRadius: 6).stroke(Color.primary.opacity(0.12)))
            VStack(alignment: .leading, spacing: 4) {
                ForEach(proposte(t), id: \.self) { p in
                    Button { istruzioni = p } label: {
                        Label(p, systemImage: "text.insert").lineLimit(1)
                    }
                    .buttonStyle(.link)
                    .font(Testo.secondario)
                }
            }

            HStack {
                Spacer()
                if dati.inScrittura { ProgressView().controlSize(.small) }
                Button(dati.t("annulla_foglio", L.l("Annulla", "Cancel"))) { dati.foglio = nil }.keyboardShortcut(.cancelAction)
                Button(dati.t("foglio_sessione_apri", L.l("Apri la sessione", "Open the session"))) {
                    let testo = istruzioni.trimmingCharacters(in: .whitespacesAndNewlines)
                    Task {
                        let g = await dati.gesto(["sessione", id, "--istruzioni", testo], store, chiave: "sessione|\(id)")
                        if g != nil { dati.foglio = nil }
                    }
                }
                .buttonStyle(.borderedProminent)
                .keyboardShortcut(.defaultAction)
                .disabled(dati.inScrittura || istruzioni.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
            }
        }
        .padding(20)
        .frame(width: 560)
        .task { await leggiContesto() }
    }



    private var testoContesto: String {
        if let contesto, !contesto.isEmpty { return contesto }
        return Self.contestoDallaScheda(dati.schede[id], riga: dati.riga(id)?.testata, dati: dati)
    }

    private func leggiContesto() async {
        guard !contestoLetto else { return }
        contestoLetto = true
        if store.modoIstantanea { return }
        let r = await store.motore.chiedi(["progetti", "contesto", id], scadenza: 60)
        struct Contesto: Decodable { let ok: Bool; let testo: String? }
        if let c = try? JSONDecoder().decode(Contesto.self, from: r.dati), c.ok, let testo = c.testo { contesto = testo }
    }


    private func proposte(_ t: TestataProgetto?) -> [String] {
        var out: [String] = []
        if let a = t?.adesso?.testo, !a.isEmpty {
            out.append(dati.t("sessione_proposta_adesso", L.l("Porta avanti «{cosa}»", "Move “{cosa}” forward"), ["cosa": a]))
        }
        out.append(dati.t("sessione_proposta_passo", L.l("Rileggi il progetto e fai il passo dopo", "Read the project again and take the next step")))
        out.append(dati.t("sessione_proposta_aggiorna", L.l("Aggiorna la scheda con quello che è cambiato", "Update the card with what has changed")))
        return Array(out.prefix(3))
    }



    static func contestoDallaScheda(_ s: SchedaProgetto?, riga: TestataProgetto?, dati: ProgettiDati) -> String {
        let t = s?.testata ?? riga
        var righe: [String] = []
        righe.append(dati.t("contesto_titolo", L.l("# Progetto «{nome}»", "# Project “{nome}”"), ["nome": t?.nome ?? ""]))
        if let st = t?.stato { righe.append(L.l("Stato", "Status") + " · " + st.parola) }
        for sz in s?.sezioni ?? [] {
            var blocco: [String] = []
            for c in sz.carte {
                let testi = c.righe.map { [$0.testo, $0.nota ?? ""].filter { !$0.isEmpty }.joined(separator: " · ") }.filter { !$0.isEmpty }
                guard !testi.isEmpty else { continue }
                blocco.append("### " + c.titolo)
                blocco += testi.prefix(12).map { "- " + $0 }
            }
            if !blocco.isEmpty { righe += ["", "## " + sz.titolo] + blocco }
        }
        return righe.joined(separator: "\n")
    }
}
