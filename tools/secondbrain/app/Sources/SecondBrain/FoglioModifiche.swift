import SwiftUI









struct RispostaModifiche: Codable, Hashable {
    struct Voce: Codable, Hashable, Identifiable {
        let id: String
        let data: String
        let versione: String
        let canale: String
        let canale_nome: String
        let tipo: String
        let tipo_nome: String
        let sezione: String
        let sezione_nome: String
        let frase: String
    }

    struct Rilascio: Codable, Hashable {
        let versione: String
        let data: String

        let titolo: String
        let voci: [Voce]


        var id: String? = nil

        var chiave: String { id ?? versione }
    }

    let ok: Bool
    let attive: [Voce]
    let rilasci: [Rilascio]
    let parole: [String: String]

    func p(_ chiave: String, _ valori: [String: String] = [:]) -> String {
        var t = parole[chiave] ?? ""
        for (k, v) in valori { t = t.replacingOccurrences(of: "{\(k)}", with: v) }
        return t
    }
}

struct FoglioModifiche: View {
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var chiudi

    static let chiaveViste = "modificheViste"


    static let chiaveVisteTutte = "modificheVisteTutte"
    @State private var vistaPrima: String? = UserDefaults.standard.string(forKey: FoglioModifiche.chiaveViste)
    @State private var vistePrima: [String]? = UserDefaults.standard.stringArray(forKey: FoglioModifiche.chiaveVisteTutte)

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.griglia) {
            if let m = store.modifiche {
                TitoloFoglio(simbolo: "sparkles", tinta: .blue, titolo: m.p("titolo"), sottotitolo: m.p("sottotitolo"))

                TestaNome()
                if m.attive.isEmpty {
                    Text(m.p("vuoto")).foregroundStyle(.secondary)
                } else {
                    ScrollView {
                        VStack(alignment: .leading, spacing: Spazio.sezioni) {
                            let nuove = vociNuove(m)
                            if !nuove.isEmpty {
                                gruppo(m.p("nuove"), voci: nuove, m: m, evidenza: true)
                            }
                            let gia = Set(nuove.map(\.id))
                            ForEach(m.rilasci, id: \.chiave) { r in
                                let voci = r.voci.filter { !gia.contains($0.id) }
                                if !voci.isEmpty {
                                    gruppo(r.titolo, voci: voci, m: m, evidenza: false)
                                }
                            }
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .frame(maxHeight: 460)
                }
                HStack {
                    Spacer()
                    Button(m.p("chiudi")) { chiudi() }
                        .keyboardShortcut(.defaultAction)
                }
            } else {
                ProgressView().frame(maxWidth: .infinity, minHeight: 120)
            }
        }
        .padding(Spazio.sezioni)
        .frame(width: 600)
        .task {


            if !store.modoIstantanea || store.modifiche == nil { await store.caricaModifiche() }

            if let m = store.modifiche, let ultima = m.attive.first?.id, !store.modoIstantanea {
                UserDefaults.standard.set(ultima, forKey: FoglioModifiche.chiaveViste)
                UserDefaults.standard.set(m.attive.map(\.id), forKey: FoglioModifiche.chiaveVisteTutte)

                if let v = store.stato?.modifiche_riga?.valore?.versione, !v.isEmpty {
                    UserDefaults.standard.set(v, forKey: RigaModifiche.chiaveVersioneVista)
                }
            }
        }
    }



    private func vociNuove(_ m: RispostaModifiche) -> [RispostaModifiche.Voce] {
        if let vistePrima {
            let viste = Set(vistePrima)
            return m.attive.filter { !viste.contains($0.id) }
        }
        guard let vistaPrima, let i = m.attive.firstIndex(where: { $0.id == vistaPrima }) else { return [] }
        return Array(m.attive.prefix(i))
    }

    private func gruppo(_ titolo: String, voci: [RispostaModifiche.Voce], m: RispostaModifiche,
                        evidenza: Bool) -> some View {
        VStack(alignment: .leading, spacing: Spazio.fratelli) {
            Text(titolo).font(Testo.titoloGruppo).foregroundStyle(evidenza ? Color.accentColor : .primary)
            VStack(alignment: .leading, spacing: 0) {
                ForEach(Array(voci.enumerated()), id: \.element.id) { i, v in
                    if i > 0 { Divider().padding(.leading, 96) }
                    riga(v)
                }
            }
            .padding(.vertical, 4)
            .background(Superficie.incasso, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
        }
    }

    private func riga(_ v: RispostaModifiche.Voce) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: Spazio.interno) {
            Text(v.tipo_nome)
                .font(Testo.distintivo)
                .foregroundStyle(tinta(v.tipo))
                .frame(width: 84, alignment: .leading)
            VStack(alignment: .leading, spacing: Spazio.righeTesto) {
                Text(v.frase).fixedSize(horizontal: false, vertical: true)

                if !v.sezione_nome.isEmpty {
                    Text(v.sezione_nome)
                        .font(Testo.minimo)
                        .foregroundStyle(.secondary)
                }
            }
            Spacer(minLength: 0)
        }
        .padding(.horizontal, Spazio.interno)
        .padding(.vertical, 8)
    }


    private func tinta(_ tipo: String) -> Color {
        switch tipo {
        case "nuovo": return .blue
        case "sistemato": return .green
        case "tolto": return .secondary
        default: return .orange
        }
    }
}
