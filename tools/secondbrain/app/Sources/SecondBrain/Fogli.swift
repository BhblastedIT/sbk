import AppKit
import SwiftUI


struct FoglioView: View {
    let foglio: Foglio
    @Environment(Store.self) private var store

    var body: some View {
        Group {
            switch foglio {
            case .fullRun: FoglioFullRun()
            case .altroRun(let voce): FoglioAltroRun(voce: voce)
            case .completa(let tipo): FoglioCompleta(tipo: tipo)
            case .ferma(let r): FoglioFerma(run: r)
            case .riprendi(let r): FoglioRiprendi(ripresa: r)
            case .stadio(let s): FoglioStadio(stadio: s)
            case .comeSiFa(let f): FoglioComeSiFa(fonti: f)
            case .guida: FoglioGuida()
            case .copie: FoglioCopie()
            case .verifiche: FoglioVerifiche()
            }
        }
        .padding(Spazio.sezioni)
        .frame(width: 600)
    }
}


struct AvvisoSonno: View {
    @Environment(Store.self) private var store

    var body: some View {
        if let s = store.stato?.sonno {
            VStack(alignment: .leading, spacing: 4) {
                if s.alimentazione == "batteria" {
                    Label(L.l("Il Mac va a batteria\(s.carica.map { " (\($0)%)" } ?? ""). Attacca il caricatore, il run dura ore.", "The Mac is on battery\(s.carica.map { " (\($0)%)" } ?? ""). Plug in the charger, the run takes hours."),
                          systemImage: Simbolo.batteria)
                }
                if s.coperchio == "dorme" {
                    Label(L.l("Se chiudi il coperchio il Mac dorme e il run si ferma finché non lo riapri.", "If you close the lid the Mac sleeps and the run stops until you reopen it."),
                          systemImage: Simbolo.coperchio)
                }
                Label(L.l("Finché il run gira il Mac non va a dormire da solo. Alla fine torna normale.", "While the run is going the Mac will not sleep on its own. When it finishes it goes back to normal."),
                      systemImage: "moon.zzz")
            }
            .font(Testo.secondario)
            .foregroundStyle(.secondary)
        }
    }
}

struct TitoloFoglio: View {
    let simbolo: String
    let tinta: Color
    let titolo: String
    let sottotitolo: String

    var body: some View {
        HStack(alignment: .top, spacing: 14) {
            TesseraIcona(simbolo: simbolo, colore: tinta, lato: 40)
            VStack(alignment: .leading, spacing: 4) {
                Text(titolo).font(.title2.weight(.bold))
                Text(sottotitolo).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}


struct PassiDelRun: View {
    let passi: [PassoConferma]
    let tinta: Color

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            ForEach(Array(passi.enumerated()), id: \.offset) { i, p in
                HStack(alignment: .top, spacing: 12) {
                    Text("\(i + 1)")
                        .font(.callout.weight(.bold))
                        .foregroundStyle(.white)
                        .frame(width: 24, height: 24)
                        .background(tinta.gradient, in: Circle())
                    VStack(alignment: .leading, spacing: 2) {
                        Text(p.titolo).font(Testo.nome)
                        Text(p.frase).font(Testo.secondario).foregroundStyle(.secondary)
                    }
                }
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Superficie.incasso, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
    }
}

struct FoglioFullRun: View {
    @Environment(Store.self) private var store

    var body: some View {



        if let az = store.stato?.azioni, let k4 = az.foglio_run?.valore {
            FoglioRunUnico(foglio: k4.comeFoglio(voce: az.vocePrincipale ?? az.menu.first { $0.tipo == "run" }))
        } else if let f = store.stato?.paginaRun?.foglio {
            FoglioRunUnico(foglio: f)
        } else {
            FoglioFullRunFree()
        }
    }
}


struct FoglioFullRunFree: View {
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var chiudi

    var body: some View {
        let c = store.stato?.azioni.conferma_full
        VStack(alignment: .leading, spacing: Spazio.griglia) {
            TitoloFoglio(simbolo: Simbolo.fullRun, tinta: .blue, titolo: "Full run free",
                         sottotitolo: L.l("Senza spesa. Di solito dura ore, e puoi chiudere la finestra, il run va avanti lo stesso.", "No spending. It usually takes hours, and you can close the window, the run keeps going anyway."))
            PassiDelRun(passi: c?.passi ?? [], tinta: .blue)
            if let fuori = c?.fuori, !fuori.isEmpty {
                VStack(alignment: .leading, spacing: 6) {

                    Text(L.l("Restano fuori da questo run", "Left out of this run")).font(Testo.nome)
                    ForEach(fuori, id: \.self) { f in
                        Label(f, systemImage: Simbolo.saltato).font(Testo.secondario)
                    }
                }
            }
            if let ultima = c?.ultima_volta, !ultima.isEmpty {
                Text(ultima).font(Testo.secondario).foregroundStyle(.secondary)
            }
            PrimaDiPartire()
            AvvisoSonno()
            HStack {
                Spacer()
                Button(L.l("Annulla", "Cancel"), role: .cancel) { chiudi() }
                    .keyboardShortcut(.cancelAction)
                Button(L.l("Avvia il full run free", "Start the full run free")) {
                    chiudi()
                    Task { await store.lancia(tipo: "full") }
                }
                .buttonStyle(.borderedProminent)
                .keyboardShortcut(.defaultAction)
                .disabled(store.occupato)
            }
        }
    }
}

struct FoglioAltroRun: View {
    let voce: VoceMenu
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var chiudi

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.griglia) {
            TitoloFoglio(simbolo: Simbolo.fullRun, tinta: .blue, titolo: L.l("Avviare «\(voce.nome)»?", "Start “\(voce.nome)”?"),
                         sottotitolo: "\(voce.frase) \(voce.step.prima()).")
            Text(L.l("Puoi chiudere la finestra, il run va avanti lo stesso.", "You can close the window, the run keeps going anyway.")).foregroundStyle(.secondary)
            AvvisoSonno()
            HStack {
                Spacer()
                Button(L.l("Annulla", "Cancel"), role: .cancel) { chiudi() }
                    .keyboardShortcut(.cancelAction)
                Button(L.l("Avvia", "Start")) {
                    chiudi()
                    Task { await store.lancia(tipo: voce.tipo, arg: voce.arg) }
                }
                .buttonStyle(.borderedProminent)
                .keyboardShortcut(.defaultAction)
                .disabled(store.occupato)
            }
        }
    }
}








struct FoglioCompleta: View {
    let tipo: String
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var chiudi
    @State private var conferma = false

    private var completa: Bool { tipo != "tutto" }



    private func t(_ chiave: String, _ valori: [String: String] = [:]) -> String {
        store.stato?.c(chiave, valori) ?? TestiMancanti.manca(chiave)
    }

    var body: some View {
        let pagati = store.stato?.stadi.filter(\.pagato) ?? []
        VStack(alignment: .leading, spacing: Spazio.griglia) {
            TitoloFoglio(simbolo: Simbolo.completa, tinta: .purple,
                         titolo: t(completa ? "titolo" : "titolo_tutto"),
                         sottotitolo: t(completa ? "sottotitolo" : "sottotitolo_tutto"))
            VStack(spacing: 0) {
                HStack {
                    Text(t("step_a_pagamento")).font(Testo.nome)
                    Spacer()
                    Button(t(store.spesaScelta.count == pagati.count ? "togli_tutti" : "scegli_tutti")) {
                        store.spesaScelta = store.spesaScelta.count == pagati.count ? [] : Set(pagati.map(\.id))
                    }
                    .buttonStyle(.link)
                    .font(Testo.secondario)
                }
                .padding(.vertical, 10)
                ForEach(pagati) { s in
                    Separatore()
                    rigaPagata(s)
                }
                Separatore()
                HStack(alignment: .firstTextBaseline) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(t("totale")).font(Testo.nome)
                        Text(t("conteggio", ["n": "\(store.spesaScelta.count)", "m": "\(pagati.count)"]))
                            .font(Testo.secondario).foregroundStyle(.secondary)
                    }
                    Spacer()
                    Cifra(testo: totale, dimensione: 24)
                        .foregroundStyle(store.stimaInCorso ? .secondary : .primary)
                        .animation(.smooth(duration: 0.25), value: totale)
                }
                .padding(.vertical, 12)
            }
            .padding(.horizontal, 14)
            .background(Superficie.incasso, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
            if let fuori = store.stima?.fuori ?? store.stato?.fuori_stima, !fuori.isEmpty, !store.spesaScelta.isEmpty {
                FuoriDallaStima(voci: fuori)
            }
            if let chiavi = store.stato?.chiavi, !chiavi.isEmpty {
                Label(rigaChiavi(chiavi), systemImage: "key.fill")
                    .font(Testo.secondario)
                    .fixedSize(horizontal: false, vertical: true)
            }
            HStack(alignment: .firstTextBaseline, spacing: Spazio.griglia) {
                if !notaStima.isEmpty {
                    Text(notaStima).font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: 0)
                Button(t("ricalcola")) { Task { await store.preparaStima() } }
                    .buttonStyle(.link)
                    .font(Testo.secondario)
                    .disabled(store.stimaInCorso || store.modoIstantanea || store.runVivo != nil
                              || store.stato?.da_fuori.attivo == true)
                    .help(t("aiuto_ricalcola"))
            }
            if completa {
                PrimaDiPartire()
                AvvisoSonno()
            }
            HStack {
                if store.spesaScelta.isEmpty {
                    Text(t("nessuno_scelto"))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                }
                Spacer()

                Button(t("annulla"), role: .cancel) { chiudi() }
                    .keyboardShortcut(.defaultAction)
                Button("") { chiudi() }
                    .keyboardShortcut(.cancelAction)
                    .frame(width: 0, height: 0)
                    .opacity(0)
                    .accessibilityHidden(true)
                Button(etichettaAvanti) { conferma = true }
                    .buttonStyle(.borderedProminent)
                    .tint(.purple)
                    .disabled(store.spesaScelta.isEmpty || store.stimaInCorso || store.occupato)
            }
        }
        .secondaConferma($conferma, titolo: titoloConferma, messaggio: messaggioConferma(pagati),
                         pulsante: conStima ? t("conferma_si", ["cifra": totale]) : t("conferma_si_senza_stima")) {
            let scelti = pagati.map(\.id).filter { store.spesaScelta.contains($0) }
            chiudi()
            Task {
                await store.lancia(tipo: completa ? "full_completa" : "modo", arg: completa ? "" : "tutto",
                                   consentiSpesa: true, spesa: scelti)
            }
        }
        .task {

            if !store.modoIstantanea && store.stimaDaRifare { await store.preparaStima() }
        }
    }

    private func rigaPagata(_ s: Stadio) -> some View {
        let st = store.stima?.stadi.first(where: { $0.id == s.id })
        let scelto = Binding(get: { store.spesaScelta.contains(s.id) },
                             set: { if $0 { store.spesaScelta.insert(s.id) } else { store.spesaScelta.remove(s.id) } })
        return Toggle(isOn: scelto) {
            HStack(alignment: .firstTextBaseline) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(s.nome).font(Testo.nome)
                    Text(sotto(s, st)).font(Testo.secondario).foregroundStyle(.secondary)
                    if let nota = st?.nota, !nota.isEmpty {
                        Text(nota).font(Testo.secondario).foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
                Spacer()
                if store.stimaInCorso { ProgressView().controlSize(.small) }

                Text(cifra(st))
                    .font(Testo.cifreInColonna.weight(.semibold))
                    .foregroundStyle(scelto.wrappedValue && !store.stimaInCorso ? .primary : .secondary)
            }
        }
        .toggleStyle(.checkbox)
        .padding(.vertical, 9)
    }



    private func cifra(_ st: StadioStima?) -> String {
        if ModoSpesa.corrente == .chiave {
            return st?.dollari.map { t("cifra", ["n": Cifre.conPunti($0)]) } ?? (st?.errore ?? t("da_calcolare"))
        }
        return st?.documenti.map { t("cifra", ["n": Cifre.nellaLingua($0)]) } ?? (st?.errore ?? t("da_calcolare"))
    }

    private func sotto(_ s: Stadio, _ st: StadioStima?) -> String {

        if ModoSpesa.corrente == .chiave {
            let documenti = st?.documenti.map { t("documenti", ["n": Cifre.conPunti($0)]) } ?? t("documenti_mai")
            let fermo = s.ultimo.quando.map { t("fermo_dal", ["data": Quando.breve($0)]) } ?? t("mai_fatto")
            return "\(documenti) · \(fermo)"
        }

        return s.ultimo.quando.map { t("fermo_dal", ["data": Quando.breve($0)]) } ?? t("mai_fatto")
    }


    private var conStima: Bool {
        guard let stima = store.stima, !store.spesaScelta.isEmpty else { return false }
        if ModoSpesa.corrente == .chiave {
            return stima.stadi.filter { store.spesaScelta.contains($0.id) }.compactMap(\.dollari).count == store.spesaScelta.count
        }
        return stima.stadi.filter { store.spesaScelta.contains($0.id) }.compactMap(\.documenti).count == store.spesaScelta.count
    }


    private var totale: String {
        guard let stima = store.stima else { return t("da_calcolare") }
        if store.spesaScelta.isEmpty { return t("zero") }
        guard conStima else { return t("incompleto") }
        if ModoSpesa.corrente == .chiave {
            let somma = stima.stadi.filter { store.spesaScelta.contains($0.id) }.compactMap(\.dollari).reduce(0, +)
            return t("cifra", ["n": Cifre.conPunti(somma)])
        }
        let somma = stima.stadi.filter { store.spesaScelta.contains($0.id) }.compactMap(\.documenti).reduce(0, +)
        return t("cifra", ["n": Cifre.nellaLingua(somma)])
    }

    private var titoloConferma: String {
        conStima ? t("conferma_titolo", ["cifra": totale]) : t("conferma_titolo_senza_stima")
    }

    private func messaggioConferma(_ pagati: [Stadio]) -> String {
        let nomi = pagati.filter { store.spesaScelta.contains($0.id) }.map(\.nome)
        let fila = nomi.count > 1 ? nomi.dropLast().joined(separator: ", ") + " \(t("e")) " + (nomi.last ?? "") : (nomi.first ?? "")
        let chiave = store.chiavePaga.map { t("conferma_chiave", ["nome": $0]) } ?? ""
        return t("conferma_messaggio", ["step": fila, "chiave": chiave])
    }

    private var etichettaAvanti: String {
        conStima ? t("avanti", ["cifra": totale]) : t("avanti_senza_stima")
    }

    private func rigaChiavi(_ chiavi: [Chiave]) -> String {

        if ModoSpesa.corrente == .chiave {
            guard let chiave = chiavi.first(where: { $0.presente != false && $0.errore == nil }) else {
                return t("chiave_nessuna")
            }
            return t("chiave_paga", ["nome": chiave.nome])
        }
        let usabili = chiavi.filter { $0.presente != false && $0.errore == nil }
        guard let turno = usabili.first(where: { $0.paga == true }) ?? usabili.first else {
            return t("chiave_nessuna")
        }
        let riserve = usabili.filter { $0.nome != turno.nome }.map { "«\($0.nome)»" }
        let coda = riserve.isEmpty ? t("chiave_senza_riserva") : t("chiave_riserva", ["riserve": riserve.joined(separator: ", ")])
        return t("chiave_paga", ["nome": turno.nome]) + " " + coda
    }

    private var notaStima: String {
        if let errore = store.erroreStima {
            return store.stima.map { t("nota_errore", ["errore": errore, "quando": Quando.frase($0.quando)]) } ?? errore
        }
        if store.stimaInCorso {
            return store.stima.map { t("nota_in_corso", ["quando": Quando.frase($0.quando)]) } ?? t("nota_in_corso_prima")
        }
        guard let s = store.stima else { return "" }
        var pezzi = [t(store.stimaDaRifare ? "stima" : "stima_dopo_run", ["quando": Quando.frase(s.quando)])]
        if completa { pezzi.append(t("nota_scarico")) }
        pezzi.append(t("nota"))

        if let pct = s.margine_tetto_pct { pezzi.append(t("nota_tetto", ["pct": "\(pct)"])) }
        return pezzi.joined(separator: " ")
    }
}

struct FoglioFerma: View {
    let run: Run
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var chiudi

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.griglia) {

            let conseguenze = (store.comandiRun ?? run.comandi)?.ferma.frase ?? ""

            TitoloFoglio(simbolo: Simbolo.ferma, tinta: .red, titolo: L.l("Fermare \(run.nomeAVista(comeLaTesta: true, altrimenti: "il run"))?", "Stop \(run.nomeAVista(comeLaTesta: true, altrimenti: "the run"))?"),
                         sottotitolo: conseguenze.isEmpty
                             ? L.l("Lo step in corso riceve prima un'interruzione gentile, così chiude i suoi file. Se non basta, si chiude a forza dopo un minuto. Lo step interrotto andrà rifatto, quello che è già scaricato resta.", "The running step first gets a gentle interruption, so it closes its files. If that is not enough, it is force-closed after a minute. The interrupted step will have to be redone, what is already downloaded stays.")
                             : conseguenze)
            if conseguenze.isEmpty, let c = (store.avanzamento ?? run.avanzamento)?.corrente, c.pagato == true, c.lotti_salvati != true {


                Label(ModoSpesa.corrente == .chiave
                      ? L.l("Sta lavorando uno step a pagamento e potrebbe star inviando. Se lo fermi adesso, quello che ha già inviato può andare perso e verrebbe pagato di nuovo. Conviene aspettare la fine dell'invio.", "A paid step is working and may be sending. If you stop it now, what it has already sent can be lost and would be paid for again. Better to wait for the sending to finish.")
                      : L.l("Sta lavorando un lotto vecchio della chiave API e potrebbe star inviando. Se lo fermi adesso, quello che ha già inviato può andare perso e verrebbe pagato di nuovo. Conviene aspettare la fine dell'invio.", "An old API key batch is working and may be sending. If you stop it now, what it has already sent can be lost and would be paid for again. Better to wait for the sending to finish."),
                      systemImage: Simbolo.attenzione)
                    .foregroundStyle(.orange)
                    .fixedSize(horizontal: false, vertical: true)
            }
            HStack {
                Spacer()
                Button(L.l("Annulla", "Cancel"), role: .cancel) { chiudi() }
                    .keyboardShortcut(.cancelAction)
                Button(L.l("Ferma il run", "Stop the run"), role: .destructive) {
                    chiudi()
                    Task { await store.ferma(run) }
                }
                .buttonStyle(.borderedProminent)
                .tint(.red)
            }
        }
    }
}


struct FoglioRiprendi: View {
    let ripresa: Ripresa
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var chiudi

    private var coiModelli: Bool { ripresa.coi_modelli ?? ripresa.spende }



    private var spende: Bool { ModoSpesa.corrente == .chiave && ripresa.spende }
    @State private var conferma = false

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.griglia) {
            TitoloFoglio(simbolo: "arrow.clockwise.circle.fill", tinta: coiModelli ? .purple : .blue,
                         titolo: L.l("Riprendere da dove eri?", "Resume from where you were?"), sottotitolo: ripresa.frase)
            if !ripresa.salta.isEmpty {
                Label(L.l("\(ripresa.salta.count) scarichi già chiusi non si rifanno, le fonti tengono la data di allora.", "\(ripresa.salta.count) already closed downloads are not redone, the sources keep the date from back then."),
                      systemImage: "checkmark.circle")
                    .foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if spende {


                Label(L.l("Spende come la Full run completa che si è fermata, con gli stessi step a pagamento.", "It spends like the Complete full run that stopped, with the same paid steps."),
                      systemImage: "creditcard.fill")
                    .foregroundStyle(.purple)
                    .fixedSize(horizontal: false, vertical: true)
            } else if coiModelli {
                Label(L.l("Gli stadi coi modelli usano la quota degli abbonamenti e possono lavorare per ore.", "The model steps use the subscriptions' quota and can work for hours."),
                      systemImage: Simbolo.aPagamento)
                    .foregroundStyle(.purple)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if let perche = store.fermo(ripresa.azione) {
                Label(perche, systemImage: Simbolo.attenzione)
                    .foregroundStyle(.orange)
                    .fixedSize(horizontal: false, vertical: true)
            }
            HStack {
                Spacer()
                Button(L.l("Annulla", "Cancel"), role: .cancel) { chiudi() }
                    .keyboardShortcut(.cancelAction)
                if spende {
                    Button(L.l("Riprendi e spendi", "Resume and spend")) { conferma = true }
                        .buttonStyle(.borderedProminent)
                        .tint(.purple)
                        .disabled(store.fermo(ripresa.azione) != nil)
                } else if coiModelli {

                    Button(L.l("Riprendi", "Resume")) {
                        chiudi()
                        Task { await store.riprendi(ripresa) }
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(.purple)
                    .disabled(store.fermo(ripresa.azione) != nil)
                } else {
                    Button(L.l("Riprendi", "Resume")) {
                        chiudi()
                        Task { await store.riprendi(ripresa) }
                    }
                    .buttonStyle(.borderedProminent)
                    .keyboardShortcut(.defaultAction)
                    .disabled(store.fermo(ripresa.azione) != nil)
                }
            }
        }
        .secondaConferma($conferma, titolo: L.l("Riprendi spendendo?", "Resume and spend?"),
                         messaggio: L.l("È la seconda conferma. Riparte la Full run completa che si è fermata, con gli stessi step a pagamento.", "This is the second confirmation. The Complete full run that stopped restarts, with the same paid steps.")
                             + (store.chiavePaga.map { L.l(" Si paga con la chiave in \($0).", " It is charged to the key in \($0).") } ?? "") + L.l(" Dopo questo clic la spesa comincia.", " After this click the spending begins."),
                         pulsante: L.l("Sì, riprendi e spendi", "Yes, resume and spend")) {
            chiudi()
            Task { await store.riprendi(ripresa) }
        }
    }
}



struct FoglioStadio: View {
    let stadio: Stadio
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var chiudi

    private var azione: Azione { Azione(tipo: "stadio", arg: stadio.id, etichetta: "") }



    private var spende: Bool { ModoSpesa.corrente == .chiave && stadio.pagato }
    @State private var conferma = false

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.griglia) {
            TitoloFoglio(simbolo: stadio.pagato ? Simbolo.completa : "arrow.clockwise.circle.fill",
                         tinta: stadio.pagato ? .purple : .blue,
                         titolo: L.l("Rifare solo «\(stadio.nome)»?", "Redo only “\(stadio.nome)”?"),
                         sottotitolo: stadio.da_solo.frase ?? "")
            if let d = stadio.ultimo.durata_s, d > 0 {
                Label(L.l("L'ultima volta è durato \(Quando.durata(d)).", "Last time it took \(Quando.durata(d))."), systemImage: "clock")
                    .foregroundStyle(.secondary)
            }
            if spende {
                Label(costo, systemImage: "creditcard.fill")
                    .foregroundStyle(.purple)
                    .fixedSize(horizontal: false, vertical: true)
            } else if stadio.pagato {
                Label(lavoro, systemImage: Simbolo.aPagamento)
                    .foregroundStyle(.purple)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if let perche = store.fermo(azione) {
                Label(perche, systemImage: Simbolo.attenzione)
                    .foregroundStyle(.orange)
                    .fixedSize(horizontal: false, vertical: true)
            }
            HStack {
                Spacer()
                Button(L.l("Annulla", "Cancel"), role: .cancel) { chiudi() }
                    .keyboardShortcut(.cancelAction)
                if spende {
                    Button(L.l("Rifai e spendi", "Redo and spend")) { conferma = true }
                        .buttonStyle(.borderedProminent)
                        .tint(.purple)
                        .disabled(store.fermo(azione) != nil)
                } else if stadio.pagato {

                    Button(L.l("Rifai", "Redo")) {
                        chiudi()
                        Task { await store.rifaiStadio(stadio) }
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(.purple)
                    .disabled(store.fermo(azione) != nil)
                } else {
                    Button(L.l("Rifai", "Redo")) {
                        chiudi()
                        Task { await store.rifaiStadio(stadio) }
                    }
                    .buttonStyle(.borderedProminent)
                    .keyboardShortcut(.defaultAction)
                    .disabled(store.fermo(azione) != nil)
                }
            }
        }
        .secondaConferma($conferma, titolo: dollari.map { L.l("Spendi davvero circa \($0) $?", "Really spend about \($0) $?") } ?? L.l("Spendi davvero, senza una stima?", "Really spend, without an estimate?"),
                         messaggio: L.l("È la seconda conferma. Riparte solo «\(stadio.nome)», a pagamento.", "This is the second confirmation. Only “\(stadio.nome)” restarts, paid.")
                             + (store.chiavePaga.map { L.l(" Si paga con la chiave in \($0).", " It is charged to the key in \($0).") } ?? "") + L.l(" Dopo questo clic la spesa comincia.", " After this click the spending begins."),
                         pulsante: dollari.map { L.l("Sì, spendi circa \($0) $", "Yes, spend about \($0) $") } ?? L.l("Sì, rifai e spendi", "Yes, redo and spend")) {
            chiudi()
            Task { await store.rifaiStadio(stadio) }
        }
    }

    private var dollari: Int? {
        store.stima?.stadi.first(where: { $0.id == stadio.id })?.dollari.map { Int($0.rounded()) }
    }

    private var costo: String {
        if let s = store.stima?.stadi.first(where: { $0.id == stadio.id }), let d = s.dollari {
            return L.l("Costo stimato circa \(Int(d.rounded())) $, dalla stima \(Quando.frase(store.stima?.quando)).", "Estimated cost about \(Int(d.rounded())) $, from the estimate \(Quando.frase(store.stima?.quando)).")
        }
        return L.l("Il costo stimato non c'è ancora. La stima si calcola a pipeline ferma, da Spesa e chiave API.", "The estimated cost is not there yet. The estimate is computed with the pipeline stopped, from Spend and keys.")
    }


    private var lavoro: String {

        let quota = ParoleDati.frase("modelli_foglio_quota")
            ?? L.l("Gira sugli abbonamenti, usa la loro quota e può lavorare per ore.", "It runs using your subscriptions, uses their quota and can work for hours.")
        if let s = store.stima?.stadi.first(where: { $0.id == stadio.id }), let n = s.documenti {
            return L.l("\(Cifre.nellaLingua(n)) documenti da leggere, contati \(Quando.frase(store.stima?.quando)). ", "\(Cifre.nellaLingua(n)) documents to read, counted \(Quando.frase(store.stima?.quando)). ") + quota
        }
        return quota
    }
}

struct FoglioComeSiFa: View {
    let fonti: [Fonte]
    @Environment(\.dismiss) private var chiudi

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.griglia) {
            TitoloFoglio(simbolo: "hand.point.up.left.fill", tinta: .teal,
                         titolo: fonti.count == 1 ? fonti[0].nome : L.l("Le fonti che porti tu", "The sources you bring"),
                         sottotitolo: fonti.count == 1 ? fonti[0].come_si_aggiorna
                             : L.l("Queste non si scaricano da sole. Ognuna ha il suo modo, e la pipeline le legge al prossimo full run.", "These do not download on their own. Each has its own way, and the pipeline reads them at the next full run."))
            ForEach(fonti) { f in
                VStack(alignment: .leading, spacing: 6) {
                    HStack(spacing: Spazio.fratelli) {
                        IconaFonte(fonte: f)
                        Text(f.nome).font(Testo.nome)
                        Spacer()
                        Pillola(segnale: .fonte(f))
                    }
                    if let passi = f.passi_a_mano, !passi.isEmpty {
                        Text(passi).fixedSize(horizontal: false, vertical: true)
                    } else {
                        Text(f.come_si_aggiorna).fixedSize(horizontal: false, vertical: true)
                    }
                }
                .padding(12)
                .background(Superficie.incasso, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
            }
            HStack {
                Spacer()
                Button(L.l("Ho capito", "Got it")) { chiudi() }
                    .buttonStyle(.borderedProminent)
                    .keyboardShortcut(.defaultAction)
            }
        }
    }
}



struct FoglioGuida: View {
    @Environment(\.dismiss) private var chiudi
    @Environment(Store.self) private var store

    var body: some View {


        let g = store.stato?.guida

        let app = NomeApp.sigla(store.stato?.parole_app)
        VStack(alignment: .leading, spacing: Spazio.griglia) {
            TitoloFoglio(simbolo: "questionmark.circle.fill", tinta: .blue, titolo: g?.titolo ?? L.l("Come si legge \(app)", "How to read \(app)"),
                         sottotitolo: g?.sottotitolo ?? L.l("Ogni cosa ha un colore, un simbolo e una parola. Il colore da solo non basta mai.", "Everything has a color, a symbol and a word. The color alone is never enough."))


            VStack(alignment: .leading, spacing: 8) {
                if let g {
                    ForEach(g.legenda, id: \.self) { v in
                        voce(Segnale(salute: Salute(motore: v.salute), simbolo: Simbolo.da(v.simbolo), parola: v.parola), v.frase)
                    }
                } else {
                voce(Segnale(salute: .ok, parola: L.l("Fatto", "Done")), L.l("Verde solo con la prova, uno scarico riuscito o uno step che ha letto i dati di adesso.", "Green only with proof, a successful download or a step that read the current data."))
                voce(Segnale(salute: .neutra, simbolo: Simbolo.nonGira, parola: L.l("Non gira da…", "Not running since…")), L.l("Grigio, sono arrivati dati nuovi dopo il suo ultimo giro. Dice da quando non gira, e li porta dentro Rileggi e aggiorna.", "Grey, new data arrived after its last run. It says since when it has not run, and brings it in with Re-read and update."))
                voce(Segnale(salute: .attenzione, parola: L.l("Da guardare", "To check")), L.l("Arancio, fermo da più del suo ritmo, o dati nuovi che aspettano da più di un giorno.", "Orange, stopped for longer than its cadence, or new data waiting for more than a day."))
                voce(Segnale(salute: .errore, parola: L.l("Non riuscito", "Failed")), L.l("Rosso, l'ultimo tentativo non è andato. C'è sempre un modo per rifarlo.", "Red, the last attempt did not go through. There is always a way to redo it."))
                voce(Segnale(salute: .inCorso, parola: L.l("In corso", "Running")), L.l("Blu, sta girando adesso.", "Blue, it is running right now."))

                voce(Segnale(salute: .neutra, simbolo: Simbolo.aPagamento, parola: L.l("Decidi tu", "You decide")),
                     ModoSpesa.corrente == .chiave
                         ? L.l("La carta, chiama il modello a consumo e parte solo se lo scegli tu.", "The card, it calls the pay-per-use model and starts only if you choose it.")
                         : L.l("La lente, legge i testi col modello sugli abbonamenti e parte solo se lo scegli tu.", "The magnifier, it reads the texts with the model using your subscriptions and starts only if you choose it."))
                voce(Segnale(salute: .neutra, simbolo: Simbolo.manuale, parola: L.l("A mano", "Manual")), L.l("La mano, lo porti tu, oppure è fermo perché l'hai deciso tu.", "The hand, you bring it in yourself, or it is stopped because you decided so."))
                }
            }
            .padding(12)
            .background(Superficie.incasso, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
            VStack(alignment: .leading, spacing: 6) {
                Text(L.l("Le sezioni", "The sections")).font(Testo.nome)






                Text(g?.sezioni ?? [
                    ModoSpesa.corrente == .chiave
                        ? L.l("Attività tiene quello che hai da fare. Dati raccoglie il motore dei dati, e in cima scegli la vista fra Panoramica, Fonti, Pipeline, Run, Regole e Spesa e chiave API, che tiene la stima degli step a pagamento e se la tua ANTHROPIC_API_KEY è impostata. Audio ha le tue registrazioni, le call, le riunioni e i memo, con chi parla in ognuna, Inspiration le cose che salvi perché ti ispirano. Posta ha le regole delle tue caselle. Da firmare raccoglie i contratti che aspettano la tua firma. Pagine sono le pagine che ti ho preparato.", "Tasks holds what you have to do. Data gathers the data engine, and at the top you choose the view among Overview, Sources, Pipeline, Run, Rules, and Cost and API key, which holds the estimate of the paid steps and whether your ANTHROPIC_API_KEY is set. Audio has your recordings, calls, meetings and memos, with who speaks in each one, Inspiration the things you save because they inspire you. Mail has the rules for your mailboxes. To sign collects the contracts waiting for your signature. Pages are the pages I prepared for you.")
                        : L.l("Attività tiene quello che hai da fare. Dati raccoglie il motore dei dati, e in cima scegli la vista fra Panoramica, Fonti, Pipeline, Run, Regole e Stadi coi modelli. Audio ha le tue registrazioni, le call, le riunioni e i memo, con chi parla in ognuna, Inspiration le cose che salvi perché ti ispirano. Posta ha le regole delle tue caselle. Da firmare raccoglie i contratti che aspettano la tua firma. Pagine sono le pagine che ti ho preparato.", "Tasks holds what you have to do. Data gathers the data engine, and at the top you choose the view among Overview, Sources, Pipeline, Run, Rules and Model steps. Audio has your recordings, calls, meetings and memos, with who speaks in each one, Inspiration the things you save because they inspire you. Mail has the rules for your mailboxes. To sign collects the contracts waiting for your signature. Pages are the pages I prepared for you."),
                    L.l("Stato del Mac mostra la memoria, il disco e l'elenco di quello che parte da solo su questo Mac. Avvisi, regolazioni e permessi stanno nelle Impostazioni.", "Mac status shows the memory, the disk and the list of what starts on its own on this Mac. Alerts, adjustments and permissions are in Settings."),
                ].joined(separator: " "))
                    .fixedSize(horizontal: false, vertical: true)
            }
            VStack(alignment: .leading, spacing: 6) {
                Text(L.l("I run", "The runs")).font(Testo.nome)




                Text((store.stato?.azioni.runUnico == true ? ParoleCornice.frase("pagine_dati", "guida_run_unico") : nil) ?? g?.run ?? (ModoSpesa.corrente == .chiave
                    ? L.l("Full run free scarica tutte le fonti, fa una copia del cervello e rilegge senza spendere. Full run completa fa lo stesso e in più gli step a pagamento che scegli, con la spesa prevista. Lo scarico va a corsie, base, Slack, ClickUp e Drive insieme, se la memoria del Mac lo permette. Un run alla volta, e puoi chiudere la finestra, il run va avanti.", "Full run free downloads all the sources, makes a copy of the brain and re-reads without spending. Complete full run does the same plus the paid steps you choose, with the expected cost. The download runs in lanes, base, Slack, ClickUp and Drive together, if the Mac's memory allows it. One run at a time, and you can close the window, the run keeps going.")
                    : L.l("Full run free scarica tutte le fonti, fa una copia del cervello e rilegge senza i modelli. Full run completa fa lo stesso e in più gli stadi coi modelli che scegli, sugli abbonamenti. Lo scarico va a corsie, base, Slack, ClickUp e Drive insieme, se la memoria del Mac lo permette. Un run alla volta, e puoi chiudere la finestra, il run va avanti.", "Full run free downloads all the sources, makes a copy of the brain and re-reads without the models. Complete full run does the same plus the model steps you choose, using your subscriptions. The download runs in lanes, base, Slack, ClickUp and Drive together, if the Mac's memory allows it. One run at a time, and you can close the window, the run keeps going.")))
                    .fixedSize(horizontal: false, vertical: true)
            }
            Text(g?.nota ?? L.l("Passa il mouse su un simbolo, una parola colorata o un numero e ti dice cosa vuol dire. Cerca qualunque cosa con ⌘F, anche i comandi. ⌘T apre Attività, ⌘⇧P Pagine, ⌘0 Inspiration. Da ⌘1 a ⌘6 le viste di Dati, ⌘7 Stato del Mac, ⌘8 Posta, ⌘9 Da firmare.", "Hover over a symbol, a colored word or a number and it tells you what it means. Search for anything with ⌘F, commands too. ⌘T opens Tasks, ⌘⇧P Pages, ⌘0 Inspiration. From ⌘1 to ⌘6 the views of Data, ⌘7 Mac status, ⌘8 Mail, ⌘9 To sign."))
                .font(Testo.secondario).foregroundStyle(.secondary)
            HStack {
                Spacer()
                Button(L.l("Ho capito", "Got it")) { chiudi() }
                    .buttonStyle(.borderedProminent)
                    .keyboardShortcut(.defaultAction)
            }
        }
    }

    private func voce(_ segnale: Segnale, _ frase: String) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            Pillola(segnale: segnale).frame(width: 140, alignment: .leading)
            Text(frase).font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
        }
    }
}


struct FuoriDallaStima: View {
    let voci: [String]

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Label(L.l("La cifra non conta", "The figure does not count"), systemImage: Simbolo.attenzione)
                .font(Testo.nome)
                .foregroundStyle(Salute.attenzione.colore)
            ForEach(voci, id: \.self) { v in
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Text("•").foregroundStyle(.secondary)
                    Text(v).font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
                }
            }
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Salute.attenzione.colore.opacity(0.08), in: RoundedRectangle(cornerRadius: 10, style: .continuous))
    }
}



struct FoglioCopie: View {
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var chiudi

    var body: some View {
        let c = store.stato?.copie
        VStack(alignment: .leading, spacing: Spazio.griglia) {
            TitoloFoglio(simbolo: "externaldrive.fill", tinta: Salute(motore: c?.salute ?? "neutra").colore,
                         titolo: L.l("Copie di sicurezza", "Backups"), sottotitolo: c?.frase ?? L.l("Non trovo lo stato delle copie.", "I can't find the backup status."))
            if let c {
                Tabellina(titolo: L.l("L'ultima copia, per livello", "The last backup, by level"), voci: c.livelli.map { l in
                    Voce(etichetta: l.nome, valore: Quando.frase(l.quando))
                } + [Voce(etichetta: L.l("Fuori da questo Mac", "Off this Mac"), valore: c.fuori_dal_mac ? L.l("sì", "yes") : L.l("nessuna copia", "no backup"))])
                VStack(alignment: .leading, spacing: 4) {
                    Text(L.l("Il giro della domenica", "The weekly run")).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                    Text(giro(c.giro_settimanale)).fixedSize(horizontal: false, vertical: true)
                }

                Text(L.l("Una copia su un disco esterno o fuori dal Mac la decidi tu. Prima di ogni rilettura il full run fa anche una copia del cervello, a parte da queste.", "A copy on an external disk or off the Mac is up to you. Before every re-read the full run also makes a copy of the brain, separate from these."))
                    .font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
            HStack {
                Spacer()


                if let c, !["ok", "neutra"].contains(c.salute) {

                    Button(L.l("Apri agente \(NomeTerminale.su)", "Open agent \(NomeTerminale.su)")) { apri(c) }
                        .disabled(store.apriAgenteInCorso)
                }
                Button(L.l("Chiudi", "Close")) { chiudi() }
                    .keyboardShortcut(.cancelAction)
            }
        }
    }

    private func giro(_ g: GiroCopie) -> String {




        if g.esito.map({ $0 != 0 }) == true, !g.frase.isEmpty {
            let quando = g.quando.map { L.l(" L'ultimo giro \(Quando.frase($0)).", " Last run \(Quando.frase($0)).") } ?? ""
            return g.frase + quando
        }
        switch g.esito {
        case 0: return L.l("È andato bene.", "It went well.")
        case nil: return L.l("Non so com'è andato l'ultimo giro.", "I don't know how the last run went.")
        default:
            let quando = g.quando.map { L.l(" L'ultimo tentativo \(Quando.frase($0)).", " Last attempt \(Quando.frase($0)).") } ?? ""
            return (g.frase.isEmpty ? L.l("Non riesce.", "It fails.") : g.frase) + quando
        }
    }




    private func apri(_ c: Copie) {
        let app = NomeApp.sigla(store.stato?.parole_app)
        var righe = [L.l("\(app) · copie di sicurezza", "\(app) · backups"), c.frase]
        righe += c.livelli.map { "\($0.nome), \($0.quando)" }
        righe.append(L.l("Giro della domenica, uscita \(c.giro_settimanale.esito.map(String.init) ?? "?"). \(c.giro_settimanale.frase)", "Weekly run, exit \(c.giro_settimanale.esito.map(String.init) ?? "?"). \(c.giro_settimanale.frase)"))

        righe.append(NomeApp.frase("copia_fuori_decide")
                     ?? L.l("Una copia su un disco esterno o fuori dal Mac la decidi tu.", "A copy on an external disk or off the Mac is up to you."))
        Task {
            await store.apriAgente(testo: righe.joined(separator: "\n"))
            if case .copie = store.foglio { chiudi() }
        }
    }
}




struct PrimaDiPartire: View {
    @Environment(Store.self) private var store

    var body: some View {
        let ferme = (store.stato?.fonti ?? []).filter {
            ["da_sole", "inventari"].contains($0.gruppo) && $0.salute == "errore" && $0.diagnosi?.ritenta == false
        }
        if !ferme.isEmpty {
            VStack(alignment: .leading, spacing: 6) {
                Label(ferme.count == 1 ? L.l("Una fonte non scaricherà", "One source will not download") : L.l("\(ferme.count) fonti non scaricheranno", "\(ferme.count) sources will not download"),
                      systemImage: Simbolo.attenzione)
                    .font(Testo.nome)
                    .foregroundStyle(Salute.attenzione.colore)
                ForEach(ferme) { f in
                    HStack(alignment: .firstTextBaseline, spacing: 6) {
                        Text("•").foregroundStyle(.secondary)
                        Text("\(f.nome). \(f.diagnosi?.rimedio ?? f.motivo)")
                            .font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
                    }
                }
                Text(L.l("Lo dice l'ultimo tentativo, non una prova fatta adesso. Le altre fonti si scaricano lo stesso.", "It is the last attempt that says so, not a check done now. The other sources download anyway."))
                    .font(Testo.secondario).foregroundStyle(.secondary)
            }
            .padding(12)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Salute.attenzione.colore.opacity(0.08), in: RoundedRectangle(cornerRadius: 10, style: .continuous))
        }
    }
}




struct FoglioVerifiche: View {
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var chiudi

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.griglia) {
            TitoloFoglio(simbolo: "person.2.fill", tinta: .orange, titolo: L.l("Contatti da verificare", "Contacts to verify"), sottotitolo: sottotitolo)
            if let v = store.verifiche {
                if v.casi.isEmpty {
                    Text(v.frase ?? L.l("Niente da verificare. L'unione aggancia per nome solo quando è sicura.", "Nothing to verify. The merge matches by name only when it is sure."))
                        .foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                } else {
                    ScrollView {
                        LazyVStack(alignment: .leading, spacing: Spazio.fratelli) {
                            ForEach(v.casi) { caso in RigaVerifica(caso: caso) }
                        }
                    }
                    .frame(maxHeight: 460)
                    if v.totale > v.casi.count {
                        Text(L.l("Qui ci sono i primi \(v.casi.count) di \(v.totale). Gli altri arrivano man mano che rispondi.", "Here are the first \(v.casi.count) of \(v.totale). The others arrive as you answer."))
                            .font(Testo.secondario).foregroundStyle(.secondary)
                    }
                }
            } else {
                Text(store.erroreVerifiche ?? L.l("Leggo i contatti da verificare.", "Reading the contacts to verify.")).foregroundStyle(.secondary)
            }
            HStack {
                if store.ultimaVerifica != nil {
                    Button(L.l("Annulla l'ultima risposta", "Undo the last answer")) { Task { await store.annullaUltimaVerifica() } }
                        .help(L.l("Toglie l'ultima risposta che hai dato e rimette quel contatto in lista.", "Removes the last answer you gave and puts that contact back in the list."))
                }
                Spacer()
                Button(L.l("Chiudi", "Close")) { chiudi() }
                    .keyboardShortcut(.cancelAction)
            }
        }
        .task { await store.caricaVerifiche() }
    }

    private var sottotitolo: String {
        L.l("L'unione non aggancia un contatto per nome quando non è sicura, per esempio con un nome di una parola, un nome ", "The merge does not match a contact by name when it is not sure, for example with a one-word name, a name ")
            + L.l("solo simile o più persone con lo stesso nome. Dimmi chi è e dal prossimo giro prende i suoi messaggi.", "that is only similar, or several people with the same name. Tell me who it is and from the next run it takes their messages.")
    }
}


struct RigaVerifica: View {
    let caso: CasoVerifica
    @Environment(Store.self) private var store

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.righeTesto * 3) {
            HStack(alignment: .firstTextBaseline, spacing: Spazio.simboloTesto) {
                Text(caso.nome).font(Testo.nome)
                Text("· \(caso.nome_fonte)").foregroundStyle(.secondary)
                Spacer()
                if !caso.dettagli.isEmpty {
                    Text(caso.dettagli).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)
                        .help(caso.dettagli)
                }
            }
            Text(caso.motivo).font(Testo.secondario).foregroundStyle(.secondary)
                .help(L.l("Perché l'unione non l'ha agganciato da sola.", "Why the merge did not match it on its own."))
            ForEach(caso.candidati, id: \.email) { c in
                Button { Task { await store.rispondi(caso, esito: "si", email: c.email) } } label: {
                    Label(L.l("È \(c.nome.isEmpty ? c.email : c.nome), \(c.email)", "It's \(c.nome.isEmpty ? c.email : c.nome), \(c.email)"), systemImage: "checkmark.circle")
                }
                .buttonStyle(.bordered)
                .help(L.l("Dal prossimo giro \(caso.nome) di \(caso.nome_fonte) si aggancia a questo contatto.", "From the next run \(caso.nome) of \(caso.nome_fonte) matches this contact."))
            }
            if let altri = caso.altri_candidati, altri > 0 {
                Text(altri == 1 ? L.l("E un altro contatto con lo stesso nome.", "And one more contact with the same name.") : L.l("E altri \(altri) contatti con lo stesso nome.", "And \(altri) more contacts with the same name."))
                    .font(Testo.secondario).foregroundStyle(.secondary)
            }
            Button { Task { await store.rispondi(caso, esito: "no") } } label: {
                Label(L.l("Nessuno di questi", "None of these"), systemImage: "xmark.circle")
            }
            .buttonStyle(.bordered)
            .tint(.secondary)
            .help(L.l("Non si aggancia a nessuno di questi contatti, e non te lo chiedo più.", "It does not match any of these contacts, and I won't ask you again."))
        }
        .padding(Spazio.interno)
        .background(Superficie.riquadro, in: RoundedRectangle(cornerRadius: Raggio.piccolo))
    }
}
