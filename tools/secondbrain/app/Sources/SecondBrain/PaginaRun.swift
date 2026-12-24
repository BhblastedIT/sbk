import AppKit
import SwiftUI



struct PaginaRun: View {
    let stato: Stato
    @Environment(Store.self) private var store

    private enum Mostrato {
        case app(Run)
        case daFuori(DaFuori)
        case vuoto
    }

    private var mostrato: Mostrato {
        if let id = store.runScelto, let r = stato.runs.first(where: { $0.run_id == id }) { return .app(r) }
        if let r = stato.run_app { return .app(r) }
        if stato.da_fuori.attivo { return .daFuori(stato.da_fuori) }
        if let r = stato.runs.last { return .app(r) }
        return .vuoto
    }



    private var testa: PaginaRunMotore? {
        guard store.runScelto == nil, let p = stato.paginaRun, p.testa != nil || p.barra?.vivo == true else { return nil }
        return p
    }



    nonisolated static var altezzaPassi: CGFloat {
        guard Store.bancoConStatoFinto, let v = ProgettiDati.bancoVar("SB_RUN_PASSI_ALTEZZA"), let h = Double(v) else { return 400 }
        return CGFloat(h)
    }

    var body: some View {
        PaginaScorrevole(stato: stato, titolo: "Run", sottotitolo: sottotitolo) {

            if stato.run_app == nil, let r = stato.ripresa, testa?.testa?.azione?.tipo != "riprendi" {
                SchedaRipresa(ripresa: r)
            }
            if let p = testa {
                TestaEsito(pagina: p).scheda(interno: 18)
                if p.barra?.vivo == true, let c = p.corsie { CorsieConFine(corsie: c) }
            }
            if let id = store.runScelto, stato.runs.contains(where: { $0.run_id == id }) {
                HStack(spacing: 10) {
                    Image(systemName: "clock.arrow.circlepath").foregroundStyle(.secondary)
                    Text(L.l("Stai guardando un run passato.", "You are viewing a past run.")).foregroundStyle(.secondary)
                    Spacer()
                    Button(stato.run_app != nil || stato.da_fuori.attivo ? L.l("Torna al run in corso", "Back to the current run") : L.l("Torna all'ultimo run", "Back to the last run")) {
                        store.runScelto = nil
                    }
                    .buttonStyle(.borderedProminent)
                }
                .scheda(interno: 12)
            }
            switch mostrato {
            case .app(let r):
                let av = store.runSeguito == r.run_id
                    ? (store.avanzamento ?? r.avanzamento) : (r.avanzamento ?? store.passiFiniti[r.run_id])
                SchedaRun(run: r, avanzamento: av, conTesta: testa != nil && testa?.testa?.run_id == r.run_id)
                if r.vivo, let c = stato.codice_cambiato { AvvisoCodiceCambiato(cambi: c) }

                if r.vivo, let av, testa?.barra?.vivo != true {

                    CruscottoRun(av: av, inizio: r.partenza, catena: r.catena)
                }
                HStack(alignment: .top, spacing: 14) {
                    RiquadroPassi(avanzamento: av, run: r)
                        .frame(minWidth: 240, idealWidth: 330, maxWidth: 330)
                    RiquadroRegistro(run: r)
                }
                .frame(height: Self.altezzaPassi)
                .task(id: r.run_id) {
                    if !r.vivo {
                        await store.caricaPassi(r.run_id)
                        if !store.modoIstantanea { await store.caricaCodePassi(r.run_id) }
                    }
                }
            case .daFuori(let df):
                SchedaDaFuori(daFuori: df, stato: stato)
                if let c = stato.codice_cambiato { AvvisoCodiceCambiato(cambi: c) }
                if let giro = df.giro, testa?.barra?.vivo != true {

                    CruscottoRun(av: giro, inizio: stato.ultimo_full_run?.inizio, catena: stato.ultimo_full_run?.catena)
                }
                HStack(alignment: .top, spacing: 14) {
                    RiquadroPassi(avanzamento: df.giro, run: nil)
                        .frame(minWidth: 240, idealWidth: 330, maxWidth: 330)
                    if let percorso = registroDaFuori {
                        RiquadroRegistroDaFuori(percorso: percorso, cartella: stato.ultimo_full_run?.cartella)
                    } else {
                        VStack(spacing: Spazio.fratelli) {
                            Image(systemName: Simbolo.terminale).font(.system(size: 26)).foregroundStyle(.secondary)
                            Text(L.l("Questo run è partito da un terminale", "This run started from a terminal")).font(.headline)
                            Text(L.l("L'app ne mostra i passi dal diario dello scarico, ma non lo comanda. Si ferma da dove è partito.", "The app shows its steps from the download diary, but doesn't control it. It stops from where it started."))
                                .multilineTextAlignment(.center)
                                .foregroundStyle(.secondary)
                                .frame(maxWidth: 360)
                        }
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                        .scheda()
                    }
                }
                .frame(height: 400)
            case .vuoto:
                VStack(spacing: Spazio.fratelli) {
                    TesseraIcona(simbolo: "play.fill", colore: .blue, lato: 44)
                    Text(L.l("Nessun run ancora", "No run yet")).font(.headline)

                    Text((stato.azioni.runUnico ? ParoleCornice.frase("pagine_dati", "run_vuoto_run_unico") : nil) ?? L.l("Il primo parte da Full run free o Full run completa, in alto a destra.", "The first starts from Full run free or Full run completa, top right.")).foregroundStyle(.secondary)
                }
                .frame(maxWidth: .infinity)
                .padding(.vertical, 30)
                .scheda()
            }
            ScarichiDaSoli(scarichi: stato.scarichi_soli ?? [])
            RunRecenti(runs: stato.runs)
            SezioneComandiRun()
        }
        .overlay(alignment: .top) {

            if store.modoIstantanea && store.foglioRunInScena {
                FoglioView(foglio: .fullRun)
                    .background(Color(nsColor: .windowBackgroundColor), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                    .shadow(color: .black.opacity(0.25), radius: 18, y: 6)
                    .padding(.top, 8)
            }
        }
    }


    private var registroDaFuori: String? {
        guard let g = stato.ultimo_full_run, let passo = g.passo_in_corso else { return nil }
        let percorso = g.cartella + "/log/\(passo).log"
        return FileManager.default.fileExists(atPath: percorso) ? percorso : nil
    }

    private var sottotitolo: String {
        switch mostrato {
        case .app(let r):

            if r.vivo, r.run_id == stato.run_app?.run_id, RunGenerale(stato: stato, store: store).inPausa {
                return parolaGenerale("run_in_pausa", L.l("In pausa", "Paused"))
            }
            return r.vivo ? L.l("In corso", "In progress") : L.l("Niente in corso, l'ultimo run dell'app", "Nothing in progress, the app's last run")
        case .daFuori: return L.l("In corso, partito da un terminale", "In progress, started from a terminal")
        case .vuoto: return L.l("Niente in corso", "Nothing in progress")
        }
    }
}



struct SchedaRun: View {
    let run: Run
    let avanzamento: Avanzamento?

    var conTesta = false
    @Environment(Store.self) private var store

    var body: some View {
        let comandi = store.comandiRun ?? run.comandi
        let inPausa = run.vivo && comandi?.continua.possibile == true
        let segnale = inPausa ? Segnale(salute: .attenzione, simbolo: "pause.fill", parola: L.l("in pausa", "paused")) : Segnale.runAllineato(run, stato: store.stato)
        VStack(alignment: .leading, spacing: 14) {
            HStack(alignment: .center, spacing: 14) {
                TesseraIcona(simbolo: spende ? Simbolo.completa : Simbolo.fullRun, colore: spende ? .purple : .blue, lato: 44)
                VStack(alignment: .leading, spacing: 3) {
                    HStack(spacing: 8) {
                        Text(nomeAVista).font(.title3.weight(.bold))
                        Pillola(segnale: segnale)
                    }
                    Text(sottotitolo).font(.callout).foregroundStyle(.secondary)
                }
                Spacer(minLength: Spazio.fratelli)
                Button {
                    NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: run.log)])
                } label: {
                    Image(systemName: Simbolo.mostraNelFinder)
                }
                .buttonStyle(.bordered)
                .help(L.l("Mostra il registro nel Finder", "Show the log in Finder"))
                .accessibilityLabel(L.l("Mostra il registro nel Finder", "Show the log in Finder"))
                Button {

                    Resoconto.copia(run: run, stato: store.stato, comeLaTesta: comeLaTesta)
                } label: {
                    Image(systemName: "doc.on.doc")
                }
                .buttonStyle(.bordered)
                .help(L.l("Copia il resoconto del run, da incollare dove serve", "Copy the run report, to paste where needed"))
                .accessibilityLabel(L.l("Copia il resoconto del run", "Copy the run report"))
                if run.vivo {
                    PulsantePausa(run: run)
                    Button(role: .destructive) {
                        store.foglio = .ferma(run)
                    } label: {
                        Label(store.fermoRichiesto.contains(run.run_id) ? L.l("Si sta fermando", "Stopping") : L.l("Ferma", "Stop"), systemImage: Simbolo.ferma)
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(.red)
                    .disabled(store.fermoRichiesto.contains(run.run_id))
                }
            }

            if run.vivo, (comandi?.frase ?? "").isEmpty, let riga = store.rigaRun ?? run.riga, !riga.isEmpty {
                Text(riga).font(.callout).foregroundStyle(.secondary)
            }
            if run.vivo {
                RigaPausa(run: run)
            }
            if let stadi = run.coi_modelli, !stadi.isEmpty {
                Label(rigaCoiModelli(stadi), systemImage: Simbolo.aPagamento)
                    .font(Testo.secondario)
                    .foregroundStyle(.secondary)
            } else if let spesa = run.spesa, !spesa.isEmpty {


                Label(rigaSpesa(spesa), systemImage: "creditcard.fill")
                    .font(Testo.secondario)
                    .foregroundStyle(.secondary)
            }


            if store.runScelto == nil, let f = store.stato?.fraseRipartenza {
                FraseRipartenza(testo: f)
            }
            if !run.vivo, !conTesta, let frase = esitoInParole {
                HStack(spacing: Spazio.fratelli) {
                    Image(systemName: segnale.simbolo).foregroundStyle(segnale.salute.colore)
                        .help(segnale.aiuto ?? segnale.parola)
                    Text(frase).fixedSize(horizontal: false, vertical: true)
                    Spacer()
                    if let rimasti = run.rimasti, !rimasti.isEmpty {
                        Text(L.l("Restano accesi \(rimasti.count) processi di questo run.", "This run still has \(rimasti.count) processes running.")).foregroundStyle(.secondary)
                        Button(L.l("Chiudili", "Close them")) { Task { await store.pulisci(run) } }
                    }
                }
                .font(Testo.secondario)
                .padding(10)
                .background(segnale.salute.colore.opacity(0.10), in: RoundedRectangle(cornerRadius: 8, style: .continuous))
            }
        }
        .scheda(interno: 18, tinta: run.vivo ? Salute.inCorso.colore : nil)
    }


    private var spende: Bool {
        !(run.coi_modelli ?? []).isEmpty || !(run.spesa ?? []).isEmpty || run.comando?.contains("--consenti-spesa") == true
    }

    private func rigaCoiModelli(_ stadi: [String]) -> String {
        let nomi = stadi.map { id in store.stato?.stadi.first(where: { $0.id == id })?.nome ?? id }

        let elenco = nomi.joined(separator: ", ")

        return ParoleDati.frase("run_riga_coi_modelli", ["nomi": elenco])
            ?? (ModoSpesa.corrente == .chiave
                ? L.l("Stadi coi modelli, \(elenco).", "Model steps, \(elenco).")
                : L.l("Stadi coi modelli, sugli abbonamenti, \(elenco).", "Model steps using your subscriptions, \(elenco)."))
    }


    private func rigaSpesa(_ spesa: [String]) -> String {
        let nomi = spesa.map { id in store.stato?.stadi.first(where: { $0.id == id })?.nome ?? id }


        if ModoSpesa.corrente == .chiave {
            let paga = run.chiave.map { L.l(", paga la chiave «\($0)»", ", pays the key «\($0)»") } ?? ""
            return L.l("Con la spesa per \(nomi.joined(separator: ", "))\(paga).", "With the spend for \(nomi.joined(separator: ", "))\(paga).")
        }
        let chiave = run.chiave.map { L.l(", con la chiave «\($0)»", ", with the key «\($0)»") } ?? ""
        return L.l("Coi modelli a consumo, prima degli abbonamenti: \(nomi.joined(separator: ", "))\(chiave).", "With the pay-per-use models, before the subscriptions: \(nomi.joined(separator: ", "))\(chiave).")
    }





    private var comeLaTesta: Bool { run.vivo || conTesta }

    private var nomeAVista: String { run.nomeAVista(comeLaTesta: comeLaTesta) }

    private var sottotitolo: String {


        let partenza = run.partenzaAVista(comeLaTesta: comeLaTesta)
        var pezzi = [L.l("partito \(Quando.frase(partenza))", "started \(Quando.frase(partenza))")]
        if run.vivo, let inizio = Quando.data(partenza) {
            pezzi.append(L.l("da \(Quando.durata(Date().timeIntervalSince(inizio)))", "for \(Quando.durata(Date().timeIntervalSince(inizio)))"))
            if let frase = run.catena?.frase, !frase.isEmpty { pezzi.append(frase) }
        } else if let secondi = run.durataAVista(comeLaTesta: comeLaTesta) {

            pezzi.append(L.l("durato \(Quando.durata(secondi))", "lasted \(Quando.durata(secondi))"))
            if let riprese = run.ripreseAVista(comeLaTesta: comeLaTesta) { pezzi.append(riprese) }
        }
        return pezzi.joined(separator: " · ")
    }

    private var esitoInParole: String? {
        guard let esito = run.esito else { return nil }
        let quando = Quando.frase(run.fine)


        if let racconto = run.racconto, !racconto.isEmpty {
            switch esito {
            case "ok", "incompleto": return L.l("Finito \(quando). \(racconto)", "Finished \(quando). \(racconto)")
            case "fermato": return L.l("Fermato \(quando). \(racconto)", "Stopped \(quando). \(racconto)")
            default: return racconto
            }
        }

        if let parola = Vocabolario.parola("run", esito) {


            let perche = (esito == "interrotto" ? (run.frase ?? run.motivo) : run.frase)?.prima()

            let coda = perche.flatMap { $0.trimmingCharacters(in: .whitespaces).isEmpty ? nil : $0 }
                .map { $0.hasSuffix(".") ? " \($0)" : " \($0)." } ?? ""
            return "\(parola.prima()) \(quando).\(coda)"
        }
        switch esito {
        case "ok": return L.l("Finito \(quando).", "Finished \(quando).") + ((run.frase ?? "").isEmpty ? "" : " \(run.frase!.prima()).")
        case "incompleto": return L.l("Finito \(quando), incompleto. \(run.frase?.prima() ?? "")", "Finished \(quando), incomplete. \(run.frase?.prima() ?? "")")
        case "fallito": return L.l("Non finito. \(run.frase?.prima() ?? "")", "Not finished. \(run.frase?.prima() ?? "")")

        case "fermato": return L.l("Fermato \(quando).", "Stopped \(quando).")
        case "interrotto": return L.l("Interrotto. \(run.frase?.prima() ?? run.motivo?.prima() ?? "")", "Interrupted. \(run.frase?.prima() ?? run.motivo?.prima() ?? "")")
        case "non_partito": return L.l("Non è partito. \(run.frase?.prima() ?? "")", "It didn't start. \(run.frase?.prima() ?? "")")
        default: return nil
        }
    }
}


struct CruscottoRun: View {
    let av: Avanzamento
    let inizio: String?

    var catena: CatenaRiprese? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            SchedaAvanzamento(av: av, inizio: inizio, catena: catena)
            if av.tipo == "giro" {
                PercorsoRun(av: av)
            }
        }
        .scheda(interno: 20)
        SchedaCorsie(av: av)
    }
}


struct SchedaDaFuori: View {
    let daFuori: DaFuori
    let stato: Stato

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(spacing: 14) {
                TesseraIcona(simbolo: Simbolo.terminale, colore: Color(nsColor: .darkGray), lato: 44)
                VStack(alignment: .leading, spacing: 3) {
                    HStack(spacing: 8) {
                        Text(stato.ultimo_full_run?.inizio != nil ? L.l("Full run da un terminale", "Full run from a terminal") : L.l("Run da un terminale", "Run from a terminal"))
                            .font(.title3.weight(.bold))
                        Pillola(segnale: Segnale(salute: .inCorso, parola: L.l("in corso", "in progress")))
                    }
                    Text(daFuori.frase).font(.callout).foregroundStyle(.secondary)
                }
                Spacer()
            }
        }
        .scheda(interno: 18, tinta: Salute.inCorso.colore)
    }
}




struct RiquadroRegistroDaFuori: View {
    let percorso: String
    let cartella: String?
    @Environment(Store.self) private var store

    var body: some View {
        VStack(spacing: 0) {
            HStack {
                Text(L.l("Registro del passo in corso", "Log of the current step")).font(.headline)
                Spacer()
                if let cartella {
                    Button(L.l("Diario nel Finder", "Diary in Finder")) {
                        NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: cartella + "/esiti.tsv")])
                    }
                    .buttonStyle(.link)
                    .font(Testo.secondario)
                }
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 10)
            Separatore()
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 0) {
                    ForEach(store.righeLog) { r in RigaLog(testo: r.testo).id(r.id) }
                }
                .padding(10)
                .textSelection(.enabled)
            }
            .defaultScrollAnchor(.bottom)
            .background(Superficie.incasso)
        }
        .frame(maxHeight: .infinity)
        .scheda(interno: 0)
        .clipShape(RoundedRectangle(cornerRadius: Raggio.scheda, style: .continuous))
        .onAppear { if store.percorsoLog != percorso { store.apriLog(percorso: percorso) } }
        .onChange(of: percorso) { _, nuovo in store.apriLog(percorso: nuovo) }
    }
}

struct RiquadroPassi: View {
    let avanzamento: Avanzamento?
    let run: Run?

    var body: some View {
        ElencoPassi(avanzamento: avanzamento, run: run)
            .frame(maxHeight: .infinity)
            .scheda(interno: 0)
    }
}

struct RiquadroRegistro: View {
    let run: Run
    @Environment(Store.self) private var store

    var body: some View {
        VStack(spacing: 0) {
            HStack {
                Text(L.l("Registro", "Log")).font(.headline)
                Spacer()
                Toggle(L.l("Segui", "Follow"), isOn: Bindable(store).seguiRegistro)
                    .toggleStyle(.switch)
                    .controlSize(.mini)
                    .font(Testo.secondario)
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 10)
            Separatore()
            RegistroRun(run: run)
                .background(Superficie.incasso)
        }
        .frame(maxHeight: .infinity)
        .scheda(interno: 0)
        .clipShape(RoundedRectangle(cornerRadius: Raggio.scheda, style: .continuous))
    }
}

struct ElencoPassi: View {
    let avanzamento: Avanzamento?
    let run: Run?
    @Environment(Store.self) private var store


    @State private var fontiScelte: [String: Bool] = [:]

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                if let av = avanzamento {
                    intestazione(av.tipo == "giro" ? L.l("Scarico delle fonti", "Source download") : "Step", av.denominatore)



                    if av.tipo == "giro", let fonti = av.fonti?.valore, !fonti.isEmpty {
                        ForEach(vociScarico(av, fonti: fonti)) { v in
                            switch v {
                            case .fonte(let f): rigaFonte(f, av: av)
                            case .passo(let p): riga(p, av: av)
                            }
                        }
                    } else {
                        ForEach(av.passi) { p in riga(p, av: av) }
                    }
                    daSapere(av.diagnosi_run)
                    if let dentro = av.dentro?.first {
                        intestazione(L.l("Rilettura", "Re-read"), dentro.denominatore).padding(.top, 8)
                        ForEach(dentro.passi) { p in riga(p, av: dentro) }
                        daSapere(dentro.diagnosi_run)
                    }


                    if let f = fraseRipartenza, !stadioInAttesaAVista(av) {
                        FraseRipartenza(testo: f)
                            .padding(.horizontal, 14).padding(.top, 8).padding(.bottom, 4)
                    }
                    if let eventi = av.eventi, !eventi.isEmpty {
                        intestazione(L.l("Eventi", "Events"), "").padding(.top, 8)
                        ForEach(eventi, id: \.self) { e in
                            Text(e).font(Testo.secondario).foregroundStyle(.secondary)
                                .padding(.horizontal, 14).padding(.vertical, 2)
                        }
                    }
                } else {

                    Text(run?.vivo == false ? L.l("Questo run non ha scritto i suoi passi.", "This run didn't write its steps.") : L.l("I passi arrivano fra qualche secondo.", "The steps arrive in a few seconds."))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                        .padding(14)
                }
            }
            .padding(.vertical, 6)
        }
    }


    @ViewBuilder private func daSapere(_ voci: [DiagnosiStadio]?) -> some View {
        if let voci, !voci.isEmpty {
            intestazione(L.l("Da sapere su questo run", "To know about this run"), "").padding(.top, 8)
            DiagnosiPasso(diagnosi: nil, avvisi: voci.map(\.diagnosi).filter { $0.gravita != "errore" })
                .padding(.leading, -26)
            ForEach(voci.filter { $0.diagnosi.gravita == "errore" }, id: \.diagnosi.id) { v in
                DiagnosiPasso(diagnosi: v.diagnosi, avvisi: []).padding(.leading, -26)
            }
        }
    }

    private func intestazione(_ titolo: String, _ conto: String) -> some View {
        HStack(alignment: .firstTextBaseline) {
            Text(titolo).font(.headline)
            Spacer()
            Text(conto).font(Testo.secondario).foregroundStyle(.secondary)
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 6)
    }



    private enum VoceScarico: Identifiable {
        case fonte(FonteGiro)
        case passo(PassoRun)
        var id: String {
            switch self {
            case .fonte(let f): "fonte:\(f.id)"
            case .passo(let p): "passo:\(p.id)"
            }
        }
    }



    private func vociScarico(_ av: Avanzamento, fonti: [FonteGiro]) -> [VoceScarico] {
        let per = Dictionary(fonti.map { ($0.id, $0) }, uniquingKeysWith: { a, _ in a })
        var viste = Set<String>()
        var voci: [VoceScarico] = []
        for p in av.passi {
            if let s = p.sorgente, let f = per[s] {
                if viste.insert(s).inserted { voci.append(.fonte(f)) }
            } else {
                voci.append(.passo(p))
            }
        }
        return voci
    }

    @ViewBuilder private func rigaFonte(_ f: FonteGiro, av: Avanzamento) -> some View {
        let passi = f.passi.compactMap { id in av.passi.first { $0.id == id } }
        if passi.count == 1, let p = passi.first {

            riga(p, av: av, nomeVisto: f.nome)
        } else {
            let aperta = fontiScelte[f.id] ?? Self.fonteDaAprire(stato: f.stato, passi: passi.map(\.stato))
            let corrente = passi.first { av.corrente?.id == $0.id && $0.stato == "in_corso" }
            let mostra = ParoleDati.frase("scarico_fonte_mostra", ["n": "\(passi.count)", "nome": f.nome])
            let nascondi = ParoleDati.frase("scarico_fonte_nascondi", ["nome": f.nome])
            Button {
                fontiScelte[f.id] = !aperta
            } label: {
                HStack(spacing: Spazio.fratelli) {
                    SegnaleView(segnale: .passo(f.stato), compatto: true)
                    Text(f.nome).lineLimit(1)
                    Spacer()
                    Text(dettaglioFonte(f, passi: passi, corrente: corrente, av: av))
                        .font(Testo.secondario.monospacedDigit())
                        .foregroundStyle(.secondary)
                    Image(systemName: aperta ? "chevron.up" : "chevron.down")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
                .padding(.horizontal, 14)
                .padding(.vertical, 4)
                .background {
                    if corrente != nil {
                        RoundedRectangle(cornerRadius: 6, style: .continuous)
                            .fill(Salute.inCorso.colore.opacity(0.12))
                            .padding(.horizontal, 6)
                    }
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .help((aperta ? nascondi : mostra) ?? "")
            .accessibilityLabel(f.nome)
            if aperta {
                ForEach(passi) { p in riga(p, av: av).padding(.leading, 18) }
            } else if corrente != nil, let frase = av.corrente?.come_va, !frase.isEmpty {
                Text(frase)
                    .font(Testo.secondario)
                    .foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.leading, 40)
                    .padding(.trailing, 14)
                    .padding(.bottom, 4)
            }
        }
    }



    private func dettaglioFonte(_ f: FonteGiro, passi: [PassoRun], corrente: PassoRun?, av: Avanzamento) -> String {
        if let c = corrente { return dettaglio(c, corrente: true, av: av) }
        var pezzi: [String] = []
        if let d = f.durata_s, d > 0 { pezzi.append(Quando.durata(d)) }
        let fatti = f.fatti ?? passi.filter { $0.stato == "fatto" }.count
        let totale = f.totale ?? passi.count
        if fatti < totale, f.stato != "da_fare" {
            let chiave = fatti == 1 ? "scarico_fonte_chiusi_1" : "scarico_fonte_chiusi_n"
            if let frase = ParoleDati.frase(chiave, ["fatti": "\(fatti)", "totale": "\(totale)"]) { pezzi.append(frase) }
        }
        if let t = f.tentativi, t > 1 { pezzi.append(Self.tentativo(t)) }
        if f.stato == "fallito" { pezzi.append(Self.nonChiuso) }
        return pezzi.joined(separator: " · ")
    }



    static func tentativo(_ t: Int) -> String {
        ParoleDati.frase("run_riga_tentativo", ["n": "\(t)"]) ?? L.l("\(t)° tentativo", "attempt \(t)")
    }

    static var nonChiuso: String {
        ParoleDati.frase("run_riga_non_chiuso") ?? L.l("non chiuso", "not closed")
    }



    static func fonteDaAprire(stato: String, passi: [String]) -> Bool {
        let problemi = ["fallito", "interrotto", "ritento"]
        return problemi.contains(stato) || passi.contains { problemi.contains($0) }
    }




    private var fraseRipartenza: String? {
        store.runScelto == nil ? store.stato?.fraseRipartenza : nil
    }


    private var stadioInAttesa: String? { store.stato?.ripartenza?.valore?.stadi?.first }


    private func stadioInAttesaAVista(_ av: Avanzamento) -> Bool {
        guard let id = stadioInAttesa else { return false }
        return av.passi.contains { $0.id == id } || (av.dentro?.first?.passi.contains { $0.id == id } ?? false)
    }

    @ViewBuilder private func riga(_ p: PassoRun, av: Avanzamento, nomeVisto: String? = nil) -> some View {
        let corrente = av.corrente?.id == p.id && p.stato == "in_corso"
        Button {
            if let run, av.tipo == "giro" {
                store.apriLog(percorso: store.registroDi(run, passo: p.id))
            }
        } label: {




            let destra = dettaglio(p, corrente: corrente, av: av)
            let aiuto = store.codaPasso(run: run?.run_id ?? store.stato?.paginaRun?.passi_run_id, passo: p.id)?.aiuto ?? ""
            ViewThatFits(in: .horizontal) {
                HStack(spacing: Spazio.fratelli) {
                    SegnaleView(segnale: .passo(p.stato), compatto: true)
                    Text(nomeVisto ?? nome(p)).lineLimit(1)
                    Spacer()
                    testoDestra(destra, aiuto: aiuto)
                }
                VStack(alignment: .leading, spacing: 2) {
                    HStack(alignment: .firstTextBaseline, spacing: Spazio.fratelli) {
                        SegnaleView(segnale: .passo(p.stato), compatto: true)
                        Text(nomeVisto ?? nome(p))
                            .fixedSize(horizontal: false, vertical: true)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    HStack(spacing: 0) {
                        Spacer(minLength: 0)
                        testoDestra(destra, aiuto: aiuto)
                    }
                }
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 4)
            .background {
                if corrente {
                    RoundedRectangle(cornerRadius: 6, style: .continuous)
                        .fill(Salute.inCorso.colore.opacity(0.12))
                        .padding(.horizontal, 6)
                }
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        if corrente, let frase = av.corrente?.come_va, !frase.isEmpty {

            Text(frase)
                .font(Testo.secondario)
                .foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.leading, 40)
                .padding(.trailing, 14)
                .padding(.bottom, 4)
        }
        if p.diagnosi != nil || !(p.avvisi ?? []).isEmpty {
            DiagnosiPasso(diagnosi: p.diagnosi, avvisi: p.avvisi ?? [])
        }

        if p.id == stadioInAttesa, let f = fraseRipartenza {
            FraseRipartenza(testo: f)
                .padding(.leading, 40).padding(.trailing, 14).padding(.bottom, 4)
        }
    }


    private func testoDestra(_ testo: String, aiuto: String) -> some View {
        Text(testo)
            .font(Testo.secondario.monospacedDigit())
            .foregroundStyle(.secondary)
            .multilineTextAlignment(.trailing)
            .fixedSize(horizontal: false, vertical: true)
            .help(aiuto)
    }


    private func nome(_ p: PassoRun) -> String {
        store.stato?.stadi.first(where: { $0.id == p.id })?.nome ?? p.nome
    }

    private func dettaglio(_ p: PassoRun, corrente: Bool, av: Avanzamento) -> String {
        if corrente, let c = av.corrente {

            var pezzi: [String] = []
            if let d = Quando.data(c.partito) {
                pezzi.append(L.l("da \(Quando.durata(Date().timeIntervalSince(d)))", "for \(Quando.durata(Date().timeIntervalSince(d)))"))
            } else if let da = c.da_s {
                pezzi.append(L.l("da \(Quando.durata(da))", "for \(Quando.durata(da))"))
            }
            if let segno = c.ultimo_segno_s, segno > 15 * 60 {

                pezzi.append(c.al_lavoro != nil ? L.l("lavora", "working") : L.l("fermo da \(Quando.durata(Double(segno)))", "idle for \(Quando.durata(Double(segno)))"))
            }
            return pezzi.isEmpty ? L.l("adesso", "now") : pezzi.joined(separator: " · ")
        }
        if p.ripreso == true { return L.l("chiuso nel run di prima", "closed in the previous run") }
        var pezzi: [String] = []
        let coda = store.codaPasso(run: run?.run_id ?? store.stato?.paginaRun?.passi_run_id, passo: p.id)

        if let coda, coda.niente, p.stato == "fatto" { return coda.testo }
        if let d = p.durata_s, d > 0 { pezzi.append(Quando.durata(d)) }
        if let coda, !coda.niente { pezzi.append(coda.testo) }
        if let t = p.tentativi, t > 1 { pezzi.append(Self.tentativo(t)) }
        if p.stato == "fallito" { pezzi.append(Self.nonChiuso) }
        if p.stato == "saltato" { pezzi.append(L.l("fuori", "out")) }
        return pezzi.joined(separator: " · ")
    }
}

struct RegistroRun: View {
    let run: Run
    @Environment(Store.self) private var store

    var body: some View {
        ScrollViewReader { lettore in
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 0) {
                    ForEach(store.righeLog) { r in
                        RigaLog(testo: r.testo).id(r.id)
                    }
                }
                .padding(10)
                .textSelection(.enabled)
            }
            .defaultScrollAnchor(.bottom)
            .onChange(of: store.righeLog.last?.id) { _, ultimo in
                guard store.seguiRegistro, let ultimo else { return }
                lettore.scrollTo(ultimo, anchor: .bottom)
            }
        }
        .overlay {
            if store.righeLog.isEmpty {
                Text(Quando.data(run.inizio) == nil ? "" : L.l("Il registro di questo run è ancora vuoto.", "This run's log is still empty."))
                    .foregroundStyle(.secondary)
            }
        }
        .onAppear {
            if store.percorsoLog == nil || (store.runSeguito != run.run_id && store.percorsoLog != run.log) {
                store.apriLog(percorso: run.log)
            }
        }
        .onChange(of: run.run_id) { _, _ in store.apriLog(percorso: run.log) }
    }
}




struct ScarichiDaSoli: View {
    let scarichi: [Run]

    var body: some View {
        let vivi = scarichi.filter(\.vivo)
        let mostrati = vivi + scarichi.filter { !$0.vivo }.suffix(5).reversed()
        if !mostrati.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                TitoloGruppo(titolo: L.l("Fonti scaricate da sole", "Sources downloaded on their own"), conteggio: vivi.isEmpty ? "\(mostrati.count)" : L.l("\(vivi.count) in corso", "\(vivi.count) in progress")) {
                    Text(L.l("Le fonti leggere si scaricano anche mentre gira un full run.", "Light sources download even while a full run is running."))
                        .font(.callout).foregroundStyle(.secondary)
                }
                VStack(spacing: 0) {
                    ForEach(Array(mostrati.enumerated()), id: \.element.id) { i, s in
                        if i > 0 { Separatore().padding(.leading, 48) }
                        RigaScarico(scarico: s)
                    }
                }
                .scheda(interno: 0)
            }
        }
    }
}


struct RigaScarico: View {
    let scarico: Run
    var compatta = false
    @Environment(Store.self) private var store
    @State private var aperto = false
    @State private var righe: [String] = []

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 12) {
                if let f = fonte {
                    IconaFonte(fonte: f, lato: 26)
                } else {
                    SegnaleView(segnale: .run(scarico), compatto: true).frame(width: 22)
                }
                VStack(alignment: .leading, spacing: 1) {
                    Text(scarico.nome ?? L.l("Scarico", "Download")).font(.headline)
                    Text(dettaglio).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(2)
                }
                Spacer(minLength: Spazio.fratelli)
                if scarico.vivo {
                    ProgressView().controlSize(.small)
                    Button {
                        Task { await store.fermaScarico(scarico) }
                    } label: {
                        Label(store.fermoRichiesto.contains(scarico.run_id) ? L.l("Si sta fermando", "Stopping") : L.l("Ferma", "Stop"), systemImage: Simbolo.ferma)
                    }
                    .buttonStyle(.bordered)
                    .tint(.red)
                    .disabled(store.fermoRichiesto.contains(scarico.run_id))
                } else if !compatta {
                    Text(Quando.frase(scarico.inizio))
                        .font(Testo.secondario.monospacedDigit())
                        .foregroundStyle(.secondary)
                }
                Button {
                    aperto.toggle()
                } label: {
                    Image(systemName: aperto ? "chevron.up" : "chevron.down")
                }
                .buttonStyle(.borderless)
                .help(aperto ? L.l("Chiudi il registro", "Close the log") : L.l("Apri il registro", "Open the log"))
                .accessibilityLabel(aperto ? L.l("Chiudi il registro", "Close the log") : L.l("Apri il registro", "Open the log"))
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 9)
            if aperto {
                ScrollView {
                    VStack(alignment: .leading, spacing: 0) {
                        ForEach(Array(righe.enumerated()), id: \.offset) { _, r in RigaLog(testo: r) }
                    }
                    .padding(10)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .textSelection(.enabled)
                }
                .defaultScrollAnchor(.bottom)
                .frame(height: 180)
                .background(Superficie.incasso)
                .overlay { if righe.isEmpty { Text(L.l("Il registro è ancora vuoto.", "The log is still empty.")).foregroundStyle(.secondary) } }
            }
        }
        .contentShape(Rectangle())
        .task(id: aperto ? "\(scarico.run_id)-\(scarico.vivo)-\(store.stato?.generato ?? "")" : "") {
            if aperto { righe = await store.righeScarico(scarico) }
        }
        .contextMenu {
            Button(L.l("Mostra il registro nel Finder", "Show the log in Finder")) {
                NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: scarico.log)])
            }
        }
    }

    private var fonte: Fonte? { store.stato?.fonti.first { $0.id == scarico.sorgente } }

    private var dettaglio: String {
        let parola = Segnale.run(scarico).parola
        var pezzi = [parola]



        if let frase = scarico.frase, !frase.isEmpty, !scarico.vivo, scarico.esito != "ok",
           frase.lowercased() != parola.lowercased() { pezzi.append(frase) }
        if scarico.vivo, let a = Quando.data(scarico.inizio) {
            pezzi.append(L.l("da \(Quando.durata(Date().timeIntervalSince(a)))", "for \(Quando.durata(Date().timeIntervalSince(a)))"))
        } else if let fine = scarico.fine, let a = Quando.data(scarico.inizio), let b = Quando.data(fine) {
            pezzi.append(L.l("durato \(Quando.durata(b.timeIntervalSince(a)))", "lasted \(Quando.durata(b.timeIntervalSince(a)))"))
        }
        return pezzi.joined(separator: " · ")
    }
}



struct RunRecenti: View {
    let runs: [Run]

    var body: some View {
        if !runs.isEmpty {
            let recenti = Array(runs.suffix(8).reversed())
            VStack(alignment: .leading, spacing: 10) {
                TitoloGruppo(titolo: L.l("Run recenti", "Recent runs"), conteggio: "\(recenti.count)")
                VStack(spacing: 0) {
                    ForEach(Array(recenti.enumerated()), id: \.element.id) { i, r in
                        if i > 0 { Separatore().padding(.leading, 48) }
                        RigaRun(run: r)
                    }
                }
                .scheda(interno: 0)
            }
        }
    }
}

struct RigaRun: View {
    let run: Run
    @Environment(Store.self) private var store
    @State private var sopra = false

    var body: some View {
        Button {
            store.runScelto = run.vivo ? nil : run.run_id
        } label: {
            riga
        }
        .buttonStyle(.plain)
        .onHover { sopra = $0 }
        .background(store.runScelto == run.run_id ? Superficie.selezione : (sopra ? Superficie.incasso : .clear))
        .help(L.l("Mostra i passi e il registro di questo run", "Show the steps and log of this run"))
    }

    private var riga: some View {
        HStack(spacing: 12) {
            SegnaleView(segnale: .runAllineato(run, stato: store.stato), compatto: true)
                .frame(width: 22)
            VStack(alignment: .leading, spacing: 1) {
                Text(run.nome ?? "Run").font(.headline)
                Text(dettaglio).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)
            }
            Spacer(minLength: Spazio.fratelli)
            Text(Quando.frase(run.inizio))
                .font(Testo.secondario.monospacedDigit())
                .foregroundStyle(.secondary)
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 9)
        .contentShape(Rectangle())
        .contextMenu {
            Button(L.l("Mostra il registro nel Finder", "Show the log in Finder")) {
                NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: run.log)])
            }
            Button(L.l("Copia il resoconto", "Copy the report")) { Resoconto.copia(run: run, stato: store.stato) }
        }
    }

    private var dettaglio: String {


        var pezzi = [Segnale.runAllineato(run, stato: store.stato).parola]
        if let fine = run.fine, let a = Quando.data(run.inizio), let b = Quando.data(fine) {
            pezzi.append(L.l("durato \(Quando.durata(b.timeIntervalSince(a)))", "lasted \(Quando.durata(b.timeIntervalSince(a)))"))
        }
        if let stadi = run.coi_modelli, !stadi.isEmpty {
            pezzi.append(L.l("\(stadi.count) stadi coi modelli", "\(stadi.count) model steps"))
        } else if let spesa = run.spesa, !spesa.isEmpty {
            pezzi.append(L.l("\(spesa.count) stadi coi modelli", "\(spesa.count) model steps") + (run.chiave.map { L.l(", chiave «\($0)»", ", key «\($0)»") } ?? ""))
        }
        return pezzi.joined(separator: " · ")
    }
}







extension Run {

    func nomeAVista(comeLaTesta: Bool, altrimenti: String = "Run") -> String {
        if comeLaTesta, let n = catena?.nome, !n.isEmpty { return n }
        return nome ?? altrimenti
    }

    func partenzaAVista(comeLaTesta: Bool) -> String { comeLaTesta ? partenza : inizio }



    func durataAVista(comeLaTesta: Bool) -> Double? {
        guard let fine, let a = Quando.data(partenzaAVista(comeLaTesta: comeLaTesta)), let b = Quando.data(fine) else { return nil }
        return (comeLaTesta ? catena?.durata_s : nil) ?? b.timeIntervalSince(a)
    }


    func ripreseAVista(comeLaTesta: Bool) -> String? {
        guard comeLaTesta, let r = catena?.riprese_parola, !r.isEmpty else { return nil }
        return r
    }





    func dettaglioDelloStato() -> String? {
        if let d = stato_a_vista?.dettaglio, !d.isEmpty { return d }
        return frase
    }
}


@MainActor
enum Resoconto {


    static func testo(run: Run, stato: Stato?, comeLaTesta: Bool = false) -> String {


        var righe = ["\(run.nomeAVista(comeLaTesta: comeLaTesta)) · \(Segnale.runAllineato(run, stato: stato).parola)"]
        let partenza = run.partenzaAVista(comeLaTesta: comeLaTesta)
        var tempo = L.l("partito \(Quando.frase(partenza))", "started \(Quando.frase(partenza))")
        if let secondi = run.durataAVista(comeLaTesta: comeLaTesta) {
            tempo += L.l(", durato \(Quando.durata(secondi))", ", lasted \(Quando.durata(secondi))")
        }


        let ripresoVivo = comeLaTesta && run.vivo && (run.catena?.riprese ?? 0) > 0
        if ripresoVivo, let frase = run.catena?.frase, !frase.isEmpty {
            tempo += ", \(frase)"
        } else if let riprese = run.ripreseAVista(comeLaTesta: comeLaTesta) {
            tempo += ", \(riprese)"
        }
        righe.append(tempo)
        if let frase = run.dettaglioDelloStato(), !frase.isEmpty { righe.append(frase.prima()) }
        if ripresoVivo, let riga = run.riga, !riga.isEmpty {


            righe.append(riga)
        }
        if let av = run.avanzamento {
            let chiusi = av.passi.filter { $0.stato == "fatto" }.count
            if !ripresoVivo {
                righe.append(L.l("Passi: \(chiusi) fatti su \(av.passi.count)", "Steps: \(chiusi) done of \(av.passi.count)"))
            }
            let problemi = av.passi.filter { ["fallito", "interrotto", "ritento"].contains($0.stato) }
            if !problemi.isEmpty {
                righe.append(L.l("Non chiusi: ", "Not closed: ") + problemi.map { "\($0.nome) (\(Segnale.passo($0.stato).parola))" }.joined(separator: ", "))
            }
        }
        if let stadi = run.coi_modelli, !stadi.isEmpty {
            let nomi = stadi.map { id in stato?.stadi.first { $0.id == id }?.nome ?? id }

            let elenco = nomi.joined(separator: ", ")
            righe.append(ParoleDati.frase("run_foglio_coi_modelli", ["nomi": elenco])

                ?? (ModoSpesa.corrente == .chiave
                    ? L.l("Stadi coi modelli scelti, \(elenco)", "Model steps chosen, \(elenco)")
                    : L.l("Stadi coi modelli scelti, sugli abbonamenti, \(elenco)", "Model steps chosen, using your subscriptions, \(elenco)")))
        } else if let spesa = run.spesa, !spesa.isEmpty {
            let nomi = spesa.map { id in stato?.stadi.first { $0.id == id }?.nome ?? id }
            righe.append(L.l("Stadi coi modelli scelti, \(nomi.joined(separator: ", "))", "Model steps chosen, \(nomi.joined(separator: ", "))") + (run.chiave.map { L.l(", chiave «\($0)»", ", key «\($0)»") } ?? ""))
        }
        righe.append(L.l("Registro: \(run.log)", "Log: \(run.log)"))
        if let c = run.cartella { righe.append(L.l("Cartella del run: \(c)", "Run folder: \(c)")) }
        return righe.joined(separator: "\n")
    }

    static func copia(run: Run, stato: Stato?, comeLaTesta: Bool = false) {
        NSPasteboard.general.clearContents()
        NSPasteboard.general.setString(testo(run: run, stato: stato, comeLaTesta: comeLaTesta), forType: .string)
    }
}



struct AvvisoCodiceCambiato: View {
    let cambi: CodiceCambiato
    @State private var aperto = false

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .firstTextBaseline, spacing: Spazio.fratelli) {
                Image(systemName: "chevron.left.forwardslash.chevron.right").foregroundStyle(Salute.attenzione.colore)
                Text(frase).fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: Spazio.fratelli)
                Button(aperto ? L.l("Nascondi", "Hide") : L.l("Cosa è cambiato", "What changed")) { aperto.toggle() }
            }
            if aperto {
                VStack(alignment: .leading, spacing: 3) {
                    ForEach(cambi.commit, id: \.hash) { c in
                        Text("\(c.quando.map { Quando.ora($0) } ?? "")  \(c.messaggio)")
                    }
                    ForEach(cambi.file, id: \.file) { f in
                        Text(L.l("\(Quando.breve(f.quando))  \(f.file), non salvato", "\(Quando.breve(f.quando))  \(f.file), not saved"))
                    }
                }
                .font(Testo.log)
                .foregroundStyle(.secondary)
                .textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
        .scheda(interno: 12, tinta: Salute.attenzione.colore)
    }

    private var frase: String {

        if let f = cambi.frase, !f.isEmpty { return f }
        var pezzi: [String] = []
        if !cambi.commit.isEmpty { pezzi.append(cambi.commit.count == 1 ? L.l("una modifica salvata", "one saved change") : L.l("\(cambi.commit.count) modifiche salvate", "\(cambi.commit.count) saved changes")) }
        if !cambi.file.isEmpty { pezzi.append(cambi.file.count == 1 ? L.l("un file cambiato e non salvato", "one changed and unsaved file") : L.l("\(cambi.file.count) file cambiati e non salvati", "\(cambi.file.count) changed and unsaved files")) }
        return L.l("Durante questo run è cambiato il codice che usa, \(pezzi.joined(separator: " e ")), l'ultima \(Quando.frase(cambi.ultimo)). Gli step che partono dopo una modifica usano il codice nuovo.", "During this run the code it uses changed, \(pezzi.joined(separator: " and ")), the last \(Quando.frase(cambi.ultimo)). Steps that start after a change use the new code.")
    }
}



struct FraseRipartenza: View {
    let testo: String

    var body: some View {
        Label(testo, systemImage: "arrow.clockwise.circle")
            .font(Testo.secondario)
            .foregroundStyle(.secondary)
            .fixedSize(horizontal: false, vertical: true)
            .frame(maxWidth: .infinity, alignment: .leading)
    }
}

extension Segnale {



    static func runAllineato(_ run: Run, stato: Stato?) -> Segnale {



        if !run.vivo, let k = run.stato_a_vista?.esito, let s = Vocabolario.segnale("run", k) { return s }
        guard !run.vivo, run.esito == "ok", let t = stato?.paginaRun?.testa, t.run_id == run.run_id,
              ["attenzione", "errore"].contains(t.salute) else { return .run(run) }
        return Vocabolario.segnale("run", t.salute == "errore" ? "fallito" : "incompleto") ?? .run(run)
    }
}
