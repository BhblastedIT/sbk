import SwiftUI









struct SceltaTaskDecidere: View {
    let voce: ChiusuraProposta
    let tipo: String
    let aperte: Int
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let arrivo = dati.arrivoTask(voce.id, tipo)
        let ora = dati.taskScelta(voce.id, tipo) ?? "restano"

        HStack(spacing: 8) {
            Text(aperte == 1
                 ? dati.t("task_aperta_foglio", L.l("La task aperta del progetto", "The project's open task"))
                 : dati.t("task_aperte_foglio", L.l("Le {n} task aperte del progetto", "The project's {n} open tasks"), ["n": "\(aperte)"]))
                .font(Testo.secondario).foregroundStyle(ColoreProgetto.parola("attesa"))
            Picker(selection: Binding(get: { ora }, set: { dati.taskDecidere[voce.id] = $0 == "restano" ? nil : $0 })) {
                if let a = arrivo {
                    Text(dati.t("task_vanno", L.l("vanno in «{nome}»", "go to “{nome}”"), ["nome": a.nome])).tag("sposta")
                }
                Text(dati.t("task_restano", L.l("restano qui, aperte", "stay here, open"))).tag("restano")
                Text(dati.t("task_non_serve", L.l("non servono più", "no longer needed"))).tag("non_serve")
            } label: {
                EmptyView()
            }
            .pickerStyle(.menu)
            .labelsHidden()
            .fixedSize()
        }
        .controlSize(.small)
        .help(dati.t("task_personali_restano", L.l("Le task personali restano come sono.", "Personal tasks stay as they are.")))
    }
}


struct ScritteAdesso: View {
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(dati.t("scritte_adesso", L.l("Scritte adesso", "Just written"))).font(Testo.titoloGruppo)
            ForEach(dati.scritteAdesso) { s in

                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Text(s.nome).font(Testo.corpo).lineLimit(1)
                    Text("·").font(Testo.secondario).foregroundStyle(.secondary)
                    Text(s.parola).font(Testo.secondario).foregroundStyle(.secondary)
                    Spacer()
                    Button(dati.t("annulla", L.l("Annulla", "Undo"))) {
                        Task { await dati.annullaScelta(s, store) }
                    }
                    .controlSize(.small)
                    .disabled(dati.inScrittura || store.modoIstantanea)
                }
            }
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))
    }
}
