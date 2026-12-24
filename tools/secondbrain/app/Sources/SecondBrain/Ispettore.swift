import AppKit
import SwiftUI


struct Ispettore: View {
    @Environment(Store.self) private var store

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: Spazio.griglia) {
                switch store.selezione {
                case .fonte(let id):
                    if let f = store.stato?.fonti.first(where: { $0.id == id }) { DettaglioFonte(fonte: f) }
                case .stadio(let id):
                    if let s = store.stato?.stadi.first(where: { $0.id == id }) { DettaglioStadio(stadio: s) }
                case .fase(let id):
                    if let f = store.stato?.fasi.first(where: { $0.id == id }) { DettaglioFase(fase: f) }
                case nil:
                    Text(L.l("Scegli una fonte, uno step o una fase per vederne il dettaglio.", "Choose a source, a step or a phase to see its detail."))
                        .foregroundStyle(.secondary)
                        .padding(.top, 40)
                }
            }
            .padding(Spazio.margine)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }
}

struct Testata: View {
    let titolo: String
    let sottotitolo: String

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.righeTesto) {
            Text(titolo).font(Testo.titoloSezione)
            Text(sottotitolo).font(Testo.secondario).foregroundStyle(.secondary)
        }
        .textSelection(.enabled)
    }
}

struct RiquadroStato: View {
    let segnale: Segnale
    let testo: String

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: Spazio.fratelli) {
            SegnaleView(segnale: segnale, compatto: true)
            Text(testo.isEmpty ? segnale.parola.prima() + "." : testo)
                .fixedSize(horizontal: false, vertical: true)
                .textSelection(.enabled)
        }
        .padding(Spazio.interno)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(segnale.salute.colore.opacity(segnale.salute == .neutra ? 0.08 : 0.12),
                    in: RoundedRectangle(cornerRadius: Raggio.piccolo))
    }
}

struct Voce: Identifiable {
    let etichetta: String
    let valore: String
    var id: String { etichetta }
}


struct Tabellina: View {
    let titolo: String
    let voci: [Voce]

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(titolo).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
            VStack(spacing: 0) {
                ForEach(Array(voci.enumerated()), id: \.element.id) { i, v in
                    if i > 0 { Separatore() }
                    HStack(alignment: .firstTextBaseline) {
                        Text(v.etichetta).foregroundStyle(.secondary)
                        Spacer(minLength: Spazio.fratelli)
                        Text(v.valore).multilineTextAlignment(.trailing).textSelection(.enabled)
                    }
                    .font(Testo.secondario)
                    .padding(.vertical, 6)
                }
            }
            .padding(.horizontal, 10)
            .background(Superficie.riquadro, in: RoundedRectangle(cornerRadius: Raggio.piccolo))
        }
    }
}

struct Paragrafo: View {
    let titolo: String
    let testo: String

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(titolo).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
            Text(testo).foregroundStyle(.primary).fixedSize(horizontal: false, vertical: true).textSelection(.enabled)
        }
    }
}

struct DettaglioFonte: View {
    let fonte: Fonte
    @Environment(Store.self) private var store

    var body: some View {
        HStack(spacing: Spazio.interno) {
            IconaFonte(fonte: fonte).scaleEffect(1.4).frame(width: 34, height: 34)
            Testata(titolo: fonte.nome, sottotitolo: fonte.descrizione)
        }

        RiquadroStato(segnale: .fonte(fonte), testo: fonte.diagnosi == nil ? fonte.motivo : "")
        if let d = fonte.diagnosi {
            SchedaDiagnosi(diagnosi: d, oggetto: Oggetto(tipo: "fonte", id: fonte.id), pulsanteFonte: fonte.azione)
        }
        if !["chiuse", "da_collegare"].contains(fonte.gruppo) {
            Tabellina(titolo: L.l("Quando", "When"), voci: voci)

            if let fin = fonte.controllo?.valore?.fin_dove, !fin.isEmpty {
                Text(fin).font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        Paragrafo(titolo: L.l("Come si aggiorna", "How it updates"), testo: fonte.come_si_aggiorna)
        if fonte.id == "gdrive" { SchedaDrive() }
        ComeLavoraFonte(id: fonte.id)
        if let entra = fonte.entra_in {
            VStack(alignment: .leading, spacing: 4) {
                Text(L.l("Entra nella pipeline", "Enters the pipeline")).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                Button(entra.nome) { store.scegli(Oggetto(tipo: "stadio", id: entra.id)) }
                    .buttonStyle(.link)
            }
        }
        if let s = store.scarichiVivi.first(where: { $0.sorgente == fonte.id }) {
            RigaScarico(scarico: s, compatta: true).scheda(interno: 0)
        } else if let azione = fonte.azione, azione.tipo != "copia_per_claude" || fonte.diagnosi == nil {


            if let perche = store.fermo(azione) {
                Text(perche).font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            } else if let d = fonte.diagnosi, d.ritenta == false {

                Button(azione.etichetta) { store.esegui(azione, oggetto: Oggetto(tipo: "fonte", id: fonte.id)) }
                    .buttonStyle(.bordered)
                Text(L.l("Riprovare adesso darebbe lo stesso errore. Quando è sistemato, si riscarica da qui.", "Retrying now would give the same error. Once it is fixed, it re-downloads from here."))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            } else {
                Button(azione.etichetta) { store.esegui(azione, oggetto: Oggetto(tipo: "fonte", id: fonte.id)) }
                    .buttonStyle(.borderedProminent)
                if azione.tipo == "da_sola" {
                    Text(L.l("Si scarica da sola, anche mentre gira un full run. Non rilegge, i dati nuovi entrano nel cervello con la prossima lettura.", "It downloads on its own, even while a full run is going. It does not re-read; new data enters the brain with the next reading."))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
        }
        DisclosureGroup(L.l("Dettagli tecnici", "Technical details")) {
            VStack(alignment: .leading, spacing: 4) {
                Text("id \(fonte.id) · \(fonte.natura)")
                if let senza = fonte.passi_senza_traccia, !senza.isEmpty {
                    Text(L.l("Passi senza uno scarico riuscito registrato, \(senza.joined(separator: ", ")).", "Steps with no recorded successful download, \(senza.joined(separator: ", "))."))
                }
            }
            .font(Testo.log)
            .foregroundStyle(.secondary)
            .textSelection(.enabled)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    private var voci: [Voce] {
        var v = [Voce(etichetta: L.l("Dati del", "Data as of"), valore: datiDel)]
        if let wa = fonte.import_whatsapp {

            if let c = wa.completo {
                v.append(Voce(etichetta: L.l("Ultimo aggiornamento completo", "Last full update"),
                              valore: L.l("\(Quando.frase(c.quando)), dati fino al \(Quando.breve(c.dati_fino_al))", "\(Quando.frase(c.quando)), data up to \(Quando.breve(c.dati_fino_al))")))
            } else {
                v.append(Voce(etichetta: L.l("Ultimo aggiornamento completo", "Last full update"), valore: L.l("non trovato", "not found")))
            }
            if let k = wa.chat, let n = k.chat, n > 0 {
                v.append(Voce(etichetta: L.l("Ultima chat caricata", "Last chat loaded"),
                              valore: L.l("\(n == 1 ? "una chat" : "\(n) chat"), \(Quando.frase(k.quando))", "\(n == 1 ? "one chat" : "\(n) chats"), \(Quando.frase(k.quando))")))
            }
        }
        if fonte.gruppo != "a_mano" {
            v.append(Voce(etichetta: L.l("Ultimo scarico riuscito", "Last successful download"), valore: fonte.scaricata.map { Quando.frase($0) } ?? L.l("non registrato", "not recorded")))
            if let t = fonte.ultimo_tentativo, t.esito != "ok" {
                v.append(Voce(etichetta: L.l("Ultimo tentativo", "Last attempt"), valore: L.l("non riuscito, \(Quando.frase(t.quando))", "failed, \(Quando.frase(t.quando))")))
            }
        }
        v.append(Voce(etichetta: L.l("Ultima lettura", "Last reading"), valore: Quando.frase(fonte.lettura)))
        if !fonte.soglia.isEmpty { v.append(Voce(etichetta: L.l("Soglia", "Threshold"), valore: fonte.soglia)) }

        v += fonte.controllo?.valore?.vociDettaglio ?? []
        return v
    }

    private var datiDel: String {
        guard let d = fonte.dato_del else { return L.l("non misurato", "not measured") }
        if let g = fonte.giorni, g >= 2 { return L.l("\(Quando.frase(d)), \(Int(g)) giorni fa", "\(Quando.frase(d)), \(Int(g)) days ago") }
        return Quando.frase(d)
    }
}

struct DettaglioStadio: View {
    let stadio: Stadio
    @Environment(Store.self) private var store





    private var giraCon: [String] {
        guard let az = store.stato?.azioni, az.runUnico else { return stadio.gira_con }
        if let nuovi = stadio.gira_con_run_unico { return nuovi }
        let aVista = Set(az.vociVisibili.map(\.nome))
        let fuori = Set(az.menu.filter { Azioni.fuoriColRunUnico.contains($0.id) || $0.spesa }.map(\.nome)).subtracting(aVista)
        return stadio.gira_con.filter { !fuori.contains($0) }
    }



    private var sottotitolo: String {
        if let p = stadio.posizione?.valore, !p.isEmpty { return p }
        return L.l("Step \(stadio.numero) di \(store.stato?.stadi.count ?? 0)\(fase.map { " · \($0.nome)" } ?? "")", "Step \(stadio.numero) of \(store.stato?.stadi.count ?? 0)\(fase.map { " · \($0.nome)" } ?? "")")
    }

    var body: some View {
        Testata(titolo: stadio.nome, sottotitolo: sottotitolo)
        if !stadio.frase.isEmpty {
            Text(stadio.frase).foregroundStyle(.primary).fixedSize(horizontal: false, vertical: true)
        }

        RiquadroStato(segnale: .stadio(stadio), testo: (stadio.perche ?? "").isEmpty ? (stadio.ultimo.nota ?? "") : stadio.perche!)



        if let proposta = stadio.azione_proposta?.valore {
            if let perche = store.fermo(proposta) {
                Text(perche).font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            } else {
                Button(proposta.etichetta) { store.esegui(proposta) }
                    .buttonStyle(.borderedProminent)
            }
        }
        Tabellina(titolo: L.l("Quando", "When"), voci: voci)
        ComeLavoraStadio(id: stadio.id)
        if let membri = stadio.ultimo.membri, !membri.isEmpty {
            Tabellina(titolo: L.l("Le fonti che legge", "The sources it reads"), voci: membri.keys.sorted().map { k in
                Voce(etichetta: k, valore: Quando.breve(membri[k] ?? nil))
            })
        }
        if !giraCon.isEmpty {
            Paragrafo(titolo: L.l("Gira con", "Runs with"), testo: giraCon.joined(separator: " · "))
        }

        if stadio.id == "l2_merge", let v = store.stato?.verifiche {
            VStack(alignment: .leading, spacing: 6) {
                Text(L.l("Contatti da verificare", "Contacts to verify")).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                Text(v.frase).fixedSize(horizontal: false, vertical: true)
                if v.totale > 0 {
                    Button(L.l("Verifica i contatti", "Verify the contacts")) { store.foglio = .verifiche }
                        .buttonStyle(.bordered)
                        .help(L.l("Si apre l'elenco, in cima i contatti con più messaggi e contratti.", "It opens the list, the contacts with the most messages and contracts at the top."))
                }
            }
        }
        VStack(alignment: .leading, spacing: 6) {
            Text(L.l("Da solo", "On its own")).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
            if stadio.da_solo.possibile {
                Text(stadio.da_solo.frase ?? L.l("Si può rifare da solo.", "It can be redone on its own.")).fixedSize(horizontal: false, vertical: true)
            } else {
                Text(stadio.da_solo.perche).foregroundStyle(.primary).fixedSize(horizontal: false, vertical: true)
            }
            if let azione = stadio.da_solo.azione {
                if let perche = store.fermo(azione) {
                    Text(perche).font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                } else {
                    Button(azione.etichetta) { store.esegui(azione) }
                        .buttonStyle(.bordered)
                        .tint(stadio.pagato ? .purple : .accentColor)
                }
            }
        }
        DisclosureGroup(L.l("Dettagli tecnici", "Technical details")) {
            Text("\(stadio.nome_tecnico) · \(stadio.id) · \(stadio.strato) · \(stadio.tipo)")
                .font(Testo.log)
                .foregroundStyle(.secondary)
                .textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    private var fase: Fase? { store.stato?.fasi.first(where: { $0.stadi.contains(stadio.id) }) }

    private var voci: [Voce] {
        var v = [Voce(etichetta: L.l("Ultima volta", "Last time"), valore: Quando.frase(stadio.ultimo.quando))]
        if let d = stadio.ultimo.durata_s { v.append(Voce(etichetta: L.l("Durata", "Duration"), valore: Quando.durata(d))) }
        v.append(Voce(etichetta: L.l("Come lo so", "How I know"), valore: stadio.ultimo.fonte))


        if let etichetta = TettoStep.etichetta, let f = store.stato?.tetti?.valore?[stadio.id]?.frase {
            v.append(Voce(etichetta: etichetta, valore: f))
        }
        return v
    }
}

struct DettaglioFase: View {
    let fase: Fase
    @Environment(Store.self) private var store

    var body: some View {
        Testata(titolo: fase.nome, sottotitolo: L.l("Fase \(fase.etichetta) · \(fase.stadi.count) step", "Phase \(fase.etichetta) · \(fase.stadi.count) step"))
        Text(fase.descrizione).foregroundStyle(.primary).fixedSize(horizontal: false, vertical: true)
        RiquadroStato(segnale: .fase(fase), testo: fase.perche ?? "")

        if let azione = fase.azione {
            if let fermo = store.fermo(azione) {
                Text(fermo).font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            } else {
                Button(azione.etichetta) { store.esegui(azione) }.buttonStyle(.bordered)
            }
        }
        VStack(alignment: .leading, spacing: 4) {
            ForEach(store.stato?.stadi.filter { fase.stadi.contains($0.id) } ?? []) { s in
                Button {
                    store.scegli(Oggetto(tipo: "stadio", id: s.id))
                } label: {
                    HStack {
                        SegnaleView(segnale: .stadio(s), compatto: true)
                        Text(s.nome)
                        Spacer()
                        Text(Quando.breve(s.ultimo.quando)).foregroundStyle(.secondary).monospacedDigit()
                    }
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
            }
        }
        .font(Testo.secondario)
    }
}

extension String {

    func prima() -> String { prefix(1).uppercased() + dropFirst() }
}


struct Separatore: View {
    var body: some View {
        Rectangle().fill(Superficie.separatore).frame(height: 1)
    }
}





struct SchedaDrive: View {
    @Environment(Store.self) private var store

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if let d = store.drive {
                if let av = d.avanzamento { avanzamento(av) }
                VStack(alignment: .leading, spacing: Spazio.simboloTesto) {
                    Text(L.l("Regolazioni", "Adjustments")).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)




                    RigheSoglie(voci: store.vociSoglie(["drive"]))
                        .padding(.horizontal, -Spazio.interno)
                }
                .task { if store.soglieTutte.isEmpty { await store.caricaSoglieTutte() } }
                if !d.caselle.isEmpty {
                    Paragrafo(titolo: L.l("Le caselle, in ordine", "The mailboxes, in order"),
                              testo: d.caselle.joined(separator: ", ") + L.l(". Una cartella condivisa vista da più caselle si prende una volta.", ". A shared folder seen by several mailboxes is taken once."))
                }
            } else if let e = store.erroreDrive {
                Text(e).font(Testo.secondario).foregroundStyle(.secondary)
            } else {
                ProgressView().controlSize(.small)
            }
        }
        .task {
            while !Task.isCancelled {
                await store.caricaDrive()
                try? await Task.sleep(for: .seconds(20))
            }
        }
    }

    @ViewBuilder private func avanzamento(_ av: AvanzamentoDrive) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(av.vivo == true ? L.l("Dove è arrivato adesso", "Where it is now") : L.l("Dove è arrivato l'ultimo tentativo", "Where the last attempt got to"))
                .font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
            Text(L.l("Tentativo \(av.tentativo), dalle \(av.dalle.suffix(8).prefix(5)) del \(av.dalle.prefix(5)).", "Attempt \(av.tentativo), from \(av.dalle.suffix(8).prefix(5)) on \(av.dalle.prefix(5))."))
            if let c = av.casella {
                Text(L.l("Casella \(av.caselle_prima + 1) di \(av.caselle_tot), \(c).", "Mailbox \(av.caselle_prima + 1) of \(av.caselle_tot), \(c)."))
            }
            if let sezione = av.sezione {


                if (av.cartelle_condivise ?? (sezione == "cartelle condivise")), let tot = av.cartelle_tot {
                    Text(L.l("Cartella condivisa \(av.cartella_n) di \(tot)", "Shared folder \(av.cartella_n) of \(tot)") + (av.cartella.map { ", \($0)." } ?? "."))
                } else {
                    Text((av.condivisi_con_te ?? (sezione == "condivisi con te")) ? L.l("I file condivisi con te.", "Files shared with you.") : L.l("I file suoi.", "Own files."))
                }
            }
            if let i = av.file_i, let n = av.file_n, n > 0 {
                BarraProgresso(frazione: Double(i) / Double(n), colore: .blue, altezza: 6)
                Text(L.l("File \(i.formatted()) di \(n.formatted()) in questa parte.", "File \(i.formatted()) of \(n.formatted()) in this part.")).font(Testo.secondario).foregroundStyle(.secondary)
            }
            Text(L.l("In questo tentativo \(av.scaricati.formatted()) scaricati, \(av.invariati.formatted()) già presi e invariati, \(av.saltati.formatted()) saltati per tipo o dimensione.", "In this attempt \(av.scaricati.formatted()) downloaded, \(av.invariati.formatted()) already taken and unchanged, \(av.saltati.formatted()) skipped by type or size."))
                .font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
            if let indice = av.indice {
                Text(L.l("L'indice conta \(indice.formatted()) file in tutto.", "The index counts \(indice.formatted()) files in total.")).font(Testo.secondario).foregroundStyle(.secondary)
            }
        }
    }
}
