import AppKit
import SwiftUI




struct PaginaStrumenti: View {
    let stato: Stato
    @Environment(Store.self) private var store

    var body: some View {
        //: «Mac status» (Data section): monitoring only. The preferences that used to be here (Alerts, Adjustments) moved
        //: into Settings; their views (SchedaAvvisi, SchedaSoglie) stay in this file and the Settings window reuses them.










        PaginaScorrevole(stato: stato, titolo: Sezione.strumenti.nome,
                         sottotitolo: store.statoMac?.parole["sottotitolo"] ?? ParoleDati.frase("mac_sottotitolo")
                            ?? L.l("Come sta il Mac, adesso e negli ultimi giorni.", "How the Mac is doing, now and over the last days."),
                         vaiA: store.schedaStrumenti) {
            FogliettiStatoMac()

            RigaStatoMacNonLetto()
            switch store.vistaStatoMac {
            case .dashboard:
                DashboardStatoMac(stato: stato)
            case .memoria:


                if let m = store.statoMac {
                    MemoriaStatoMac(m: m).id("memoria")
                } else if let s = store.strumenti {
                    SchedaGuardiano(g: s.guardiano).id("memoria")
                } else {
                    attesaStrumenti
                }
            case .disco:


                if let m = store.statoMac, let d = m.disco {
                    DiscoStatoMac(m: m, d: d, prima: stato.disco).id("disco")
                } else if let d = stato.disco {

                    if let m = store.statoMac, m.guasta("disco") {
                        Label(m.p("non_letto_disco", "La storia del disco non si legge.",
                                  "The disk history could not be read."), systemImage: "questionmark.circle")
                            .font(Testo.secondario).foregroundStyle(.secondary)
                    }
                    SchedaDisco(disco: d).id("disco")
                }
            case .regole:



                if let m = store.statoMac, let r = m.regole {
                    RegoleStatoMacVista(m: m, r: r, stato: stato).id("regole")
                } else if let s = store.strumenti {
                    if let m = store.statoMac, m.guasta("regole") || m.guasta("regole_stato") {
                        Label(m.p("non_letto_regole", "Le regole del Mac non si leggono.",
                                  "The Mac rules could not be read."), systemImage: "questionmark.circle")
                            .font(Testo.secondario).foregroundStyle(.secondary)
                    }








                    if let r = s.regole_mac, let scheda = RegistroSezioni.schedaRegoleMac {
                        scheda(r, false, [], false).id("regole")
                    }

                    ForEach(Array(RegistroSezioni.inStatoDelMac.enumerated()), id: \.offset) { _, pezzo in
                        pezzo(stato, s.automatismi)
                    }


                    if RegistroSezioni.automatismiAltrove == nil { SchedaAutomatismi(automatismi: s.automatismi) }
                } else {
                    attesaStrumenti
                }
            case .pulizia:



                if let m = store.statoMac, let p = m.pulizia {
                    PuliziaStatoMac(m: m, p: p).id("pulizia")
                } else if let m = store.statoMac {
                    RigaNonSiLegge(testo: m.guasta("pulizia")
                        ? m.p("non_letto_pulizia", "Le task della pulizia non si leggono.", "Cleanup tasks could not be read.")
                        : StatoMac.fraseManca)
                } else if store.erroreStatoMac == nil {
                    ProgressView().frame(maxWidth: .infinity).scheda()
                }
            }
        }
        .onAppear {


            if let v = VistaStatoMac(salto: store.schedaStrumenti) { store.vistaStatoMac = v }
            else if !store.modoIstantanea { store.vistaStatoMac = .dashboard }
        }
        .onChange(of: store.schedaStrumenti) { _, nuovo in
            if let v = VistaStatoMac(salto: nuovo) { store.vistaStatoMac = v }
        }

        .onDisappear { if !store.modoIstantanea { store.schedaStrumenti = nil } }
        .task {
            //: the guardian re-reads while the page is open: the pressure changes minute by minute
            while !Task.isCancelled {
                await store.caricaStrumenti()
                try? await Task.sleep(for: .seconds(20))
            }
        }
        .task {


            await store.caricaStatoMac()
            while !Task.isCancelled {
                try? await Task.sleep(for: .seconds(15))
                if !store.coperta { await store.caricaStatoMac() }
            }
        }
    }

    private var attesaStrumenti: some View {
        Group {
            if let e = store.erroreStrumenti {
                Text(e).foregroundStyle(.secondary).scheda()
            } else {
                ProgressView().frame(maxWidth: .infinity).scheda()
            }
        }
    }
}



struct SchedaAvvisi: View {
    @AppStorage(Avvisi.chiaveFine) private var fine = true
    @AppStorage(Avvisi.chiaveFasi) private var fasi = true
    @AppStorage(Avvisi.chiaveMeta) private var meta = true
    @AppStorage(Avvisi.chiaveLavori) private var lavori = true
    @Environment(Store.self) private var store

    @Environment(\.nellaCornice) private var nellaCornice

    var body: some View {
        Group {
            if nellaCornice { gruppiNellaCornice } else { schedaDiPrima }
        }
        .task { await store.aggiornaPermesso() }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            Task { await store.aggiornaPermesso() }
        }
    }

    private var permessoManca: Bool { store.permessoAvvisi == .daChiedere || store.permessoAvvisi == .negato }


    private var schedaDiPrima: some View {
        VStack(alignment: .leading, spacing: 10) {

            TitoloGruppo(titolo: ParoleDati.frase("avvisi_titolo") ?? L.l("Avvisi", "Notifications")) { EmptyView() }
            VStack(spacing: 0) {
                if permessoManca {
                    rigaPermesso
                    Separatore()
                }
                righeRun
                Separatore().padding(.leading, 56)
                rigaAutomatismi
            }
            .scheda(interno: 0)
            fraseAutomatismi
        }
    }







    private var gruppiNellaCornice: some View {
        VStack(alignment: .leading, spacing: MisureRiga.fraGruppi) {
            if permessoManca {
                rigaPermesso.scheda(interno: 0)
            }
            VStack(alignment: .leading, spacing: Spazio.fratelli) {
                TitoloGruppo(titolo: L.l("Run", "Runs"))
                VStack(spacing: 0) {
                    rigaComune(Self.nomeFine, Self.cortaFine, [Self.fraseFine], $fine)
                    Separatore()
                    rigaComune(Self.nomeFasi, Self.cortaFasi, [Self.fraseFasi], $fasi)
                    Separatore()
                    rigaComune(Self.nomeMeta, Self.cortaMeta, [Self.fraseMeta], $meta)
                }
                .scheda(interno: 0)
            }
            VStack(alignment: .leading, spacing: Spazio.fratelli) {
                TitoloGruppo(titolo: L.l("Sul Mac", "On the Mac"))
                VStack(spacing: 0) {
                    rigaComune(Self.nomeLavori, Self.cortaLavori, [Self.fraseLavori, testoAutomatismi], $lavori)
                }
                .scheda(interno: 0)
            }
        }
    }

    private func rigaComune(_ nome: String, _ corta: String, _ info: [String], _ valore: Binding<Bool>) -> some View {
        RigaComune(nome: nome, frase: corta, info: info) {
            Toggle(nome, isOn: valore).toggleStyle(.switch).labelsHidden()
        } sotto: { EmptyView() }
    }



    private static var nomeFine: String { L.l("Fine del run", "Run finished") }
    private static var fraseFine: String {
        L.l("Quando un run finisce, si ferma o non riesce, anche quello lanciato dal terminale.",
            "When a run finishes, stops or fails, including one launched from the terminal.")
    }
    private static var cortaFine: String { L.l("Quando un run finisce, si ferma o non riesce.", "When a run finishes, stops or fails.") }
    private static var nomeFasi: String { L.l("Ogni fase", "Each phase") }
    private static var fraseFasi: String {
        L.l("Quando una fase chiude, con quanti step sono a posto e quanto manca. Uno step che non riesce lo dice subito.",
            "When a phase closes, with how many steps are fine and how much is left. A step that fails is reported right away.")
    }
    private static var cortaFasi: String { L.l("Quando una fase chiude.", "When a phase closes.") }
    private static var nomeMeta: String { L.l("A metà", "Halfway") }
    private static var fraseMeta: String {
        L.l("Quando il run è a metà, con quanto manca e l'ora prevista della fine.",
            "When the run is halfway, with how much is left and the expected finish time.")
    }
    private static var cortaMeta: String { L.l("Quando il run è a metà.", "When the run is halfway.") }
    private static var nomeLavori: String { L.l("Avvisami quando un automatismo non riesce", "Notify me when an automation fails") }





    private static var fraseLavori: String {
        L.l("Il backup e gli altri lavori che partono da soli sul Mac. Un avviso per ogni guasto, e per il backup quando serve te o manca una copia buona. Il rosso resta finché il guasto non è sistemato. Gli avvisi che un lavoro manda da sé arrivano anche con l'interruttore spento.",
            "The backup and the other jobs that start on their own on the Mac. One alert per failure, and for the backup when it needs you or a good copy is missing. The red stays until the failure is fixed. Alerts a job sends on its own still arrive with the switch off.")
    }
    private static var cortaLavori: String {
        L.l("Un avviso per ogni guasto. Quelli che un lavoro manda da sé arrivano comunque.",
            "One alert per failure. The ones a job sends on its own arrive anyway.")
    }


    @ViewBuilder private var righeRun: some View {
        riga(Self.nomeFine, Self.fraseFine, "flag.checkered", .green, $fine)
        Separatore().padding(.leading, 56)

        riga(Self.nomeFasi, Self.fraseFasi, "checklist", .blue, $fasi)
        Separatore().padding(.leading, 56)
        riga(Self.nomeMeta, Self.fraseMeta, "circle.lefthalf.filled", .orange, $meta)
    }


    private var rigaAutomatismi: some View {


        riga(Self.nomeLavori, Self.fraseLavori, "exclamationmark.arrow.triangle.2.circlepath", .red, $lavori)
    }

    private var fraseAutomatismi: some View {
        Text(testoAutomatismi)
            .font(Testo.secondario).foregroundStyle(.secondary)
            .fixedSize(horizontal: false, vertical: true)
    }

    private var testoAutomatismi: String {









        ParoleDati.frase("avvisi_automatismi")
            ?? RegistroSezioni.automatismiAltrove?()
            ?? L.l("Gli automatismi del Mac stanno in \(Sezione.strumenti.nome).",
                   "The Mac's automations are in \(Sezione.strumenti.nome).")
    }


    @ViewBuilder private var rigaPermesso: some View {
        let negato = store.permessoAvvisi == .negato

        let app = NomeApp.sigla(store.stato?.parole_app)
        HStack(spacing: 14) {
            TesseraIcona(simbolo: "bell.slash.fill", colore: .red, lato: 30)
            VStack(alignment: .leading, spacing: 2) {
                Text(negato ? ParoleDati.frase("avvisi_permesso_negato") ?? L.l("macOS blocca gli avvisi di \(app)", "macOS is blocking \(app)'s notifications")
                     : ParoleDati.frase("avvisi_permesso_da_chiedere") ?? L.l("macOS non ha ancora dato il permesso", "macOS has not granted permission yet"))
                    .font(Testo.nome)
                Text(negato ? ParoleDati.frase("avvisi_permesso_negato_come") ?? L.l("Si riaccendono in Impostazioni di Sistema, Notifiche, \(app).", "They are re-enabled in System Settings, Notifications, \(app).") :
                        ParoleDati.frase("avvisi_permesso_da_chiedere_come") ?? L.l("Senza, gli avvisi non arrivano. Se non lo dai adesso, lo chiede il primo avviso di un run.", "Without it, notifications do not arrive. If you do not grant it now, the first run alert will ask for it."))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)


                RimandoImpostazioni(testo: vediTuttiIPermessi, sezione: "permessi")
                    .padding(.top, Spazio.righeTesto)
            }
            Spacer(minLength: Spazio.fratelli)
            if negato {
                Button(L.l("Apri le Notifiche", "Open Notifications")) {
                    let id = Bundle.main.bundleIdentifier ?? ""
                    if let url = URL(string: "x-apple.systempreferences:com.apple.Notifications-Settings.extension?id=\(id)") {
                        NSWorkspace.shared.open(url)
                    }
                }
                .buttonStyle(.bordered)
            } else {

                Button(L.l("Permetti gli avvisi", "Allow notifications")) {
                    Task {
                        await store.permettiAvvisi()
                        await CodaAvvisi.aggiornaStato()
                    }
                }
                    .buttonStyle(.borderedProminent)
                    .disabled(store.modoIstantanea)
            }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
    }


    private var vediTuttiIPermessi: String {
        let dalVerbo = store.guidaPermessi.risposta?.p("vedi_tutti")?
            .replacingOccurrences(of: "›", with: "").trimmingCharacters(in: .whitespaces)
        return dalVerbo.flatMap { $0.isEmpty ? nil : $0 } ?? L.l("Vedi tutti i permessi", "See all permissions")
    }

    private func riga(_ titolo: String, _ frase: String, _ simbolo: String, _ colore: Color,
                      _ valore: Binding<Bool>) -> some View {
        HStack(spacing: 14) {
            TesseraIcona(simbolo: simbolo, colore: colore, lato: 30)
            VStack(alignment: .leading, spacing: 2) {
                Text(titolo).font(Testo.nome)
                Text(frase).font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            Spacer(minLength: Spazio.fratelli)
            Toggle(titolo, isOn: valore).toggleStyle(.switch).labelsHidden()
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
    }
}





struct SchedaSoglie: View {
    let soglie: [Soglia]
    @Environment(Store.self) private var store

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: ParoleDati.frase("soglie_titolo") ?? L.l("Regolazioni", "Adjustments"), conteggio: soglie.isEmpty ? "" : "\(soglie.count)") { EmptyView() }
            if soglie.isEmpty {
                Text(L.l("Le regolazioni non si leggono ancora.", "The adjustments cannot be read yet.")).foregroundStyle(.secondary).scheda()
            } else {
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(Array(sezioni.enumerated()), id: \.element) { i, sezione in
                        if i > 0 { Separatore() }
                        Text(nomeSezione(sezione)).font(Testo.titoloGruppo)
                            .padding(.horizontal, Spazio.interno).padding(.top, Spazio.interno).padding(.bottom, Spazio.righeTesto)


                        RigheSoglie(voci: soglie.filter { $0.sezione == sezione }.map { .vecchia($0) })
                    }
                }
                .scheda(interno: 0)




                if store.paroleImpostazioni.isEmpty {
                Text(ParoleDati.frase("soglie_quando")
                     ?? L.l("Drive cambia dal prossimo scarico di Drive, anche lanciato dal terminale. Il guardiano cambia dal prossimo step, Plaud dal prossimo scarico di Plaud, il rumore e i dati nuovi dalla prossima rilettura, l'avviso della firma dalla prossima installazione di \(NomeApp.sigla(store.stato?.parole_app)).",
                            "Drive changes from the next Drive download, including one launched from the terminal. The guardian changes from the next step, Plaud from the next Plaud download, the noise and the new data from the next re-read, the signature warning from the next \(NomeApp.sigla(store.stato?.parole_app)) install."))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
                }
            }
        }
    }

    private var sezioni: [String] {
        var viste: [String] = []
        for s in soglie where !viste.contains(s.sezione) { viste.append(s.sezione) }
        return viste
    }

    private func nomeSezione(_ s: String) -> String {
        if let n = store.soglieTutte.first(where: { $0.soglia.sezione == s })?.nomeSezione { return n }
        if let n = ParoleDati.frase("sezione_\(s)") { return n }
        return switch s {
        case "drive": "Google Drive"
        case "guardiano": L.l("Guardiano della memoria", "Memory guardian")
        default: s.prefix(1).uppercased() + s.dropFirst()
        }
    }
}



struct SchedaGuardiano: View {
    let g: Guardiano


    var dentro = false


    var senzaInterventi = false

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if !dentro {
                TitoloGruppo(titolo: ParoleDati.frase("guardiano_titolo") ?? L.l("Guardiano della memoria", "Memory guardian")) { EmptyView() }
            }
            VStack(alignment: .leading, spacing: 14) {
                HStack(spacing: 16) {
                    if !dentro {
                        AnelloPercentuale(frazione: Double(g.pressione.pct ?? 0) / 100, lato: 64)
                    }
                    VStack(alignment: .leading, spacing: 3) {
                        Text(frasePressione).font(Testo.nome)
                        Text(L.l("È la misura che dà l'allarme prima dei riavvii: quanto il compressore della memoria è vicino al muro.",
                                 "It is the measure that raises the alarm before reboots: how close the memory compressor is to the wall."))
                            .font(Testo.secondario).foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                        if let b = g.budget {
                            Text(fraseBudget(b)).font(Testo.secondario).foregroundStyle(.secondary)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                    }
                }
                Separatore()
                VStack(alignment: .leading, spacing: 6) {
                    Text(L.l("Come lavora", "How it works")).font(Testo.titoloGruppo)
                    ForEach(g.regole, id: \.self) { r in
                        Label { Text(r).fixedSize(horizontal: false, vertical: true) } icon: {
                            Image(systemName: "shield.lefthalf.filled").foregroundStyle(.teal)
                        }
                    }
                    if !g.numeri_letti {
                        Text(ParoleDati.frase("guardiano_numeri_mancanti") ?? L.l("Alcuni numeri non li ho trovati nel codice, quindi qui mancano.", "Some numbers were not found in the code, so they are missing here."))
                            .font(Testo.secondario).foregroundStyle(.orange)
                    }
                }
                Separatore()
                VStack(alignment: .leading, spacing: 6) {
                    Text(L.l("Le soglie della pressione", "The pressure thresholds")).font(Testo.titoloGruppo)
                    ForEach(g.soglie) { s in
                        HStack(alignment: .firstTextBaseline, spacing: 10) {
                            Text("\(s.pct)%").font(Testo.cifreInColonna.weight(.semibold)).frame(width: 44, alignment: .trailing)
                            Text(s.cosa).fixedSize(horizontal: false, vertical: true)
                        }
                    }
                }
                if !senzaInterventi {
                    Separatore()
                    VStack(alignment: .leading, spacing: 6) {
                        Text(fraseInterventi).font(Testo.titoloGruppo)
                        ForEach(Array(g.interventi.prefix(6).enumerated()), id: \.offset) { _, i in
                            HStack(spacing: 8) {
                                Text(Quando.breve(i.quando)).font(Testo.cifreInColonna).foregroundStyle(.secondary)
                                Text(i.step ?? ParoleDati.frase("guardiano_uno_step") ?? L.l("uno step", "a step"))
                                Text(i.perche == "quota" ? ParoleDati.frase("guardiano_per_quota") ?? L.l("per quota", "for quota")
                                     : (i.perche == "pericolo" ? ParoleDati.frase("guardiano_per_pericolo") ?? L.l("per pericolo", "for danger") : i.perche))
                                    .font(Testo.secondario).foregroundStyle(.secondary)
                            }
                        }
                    }
                }
                Separatore()
                Label {
                    Text(g.proposta).fixedSize(horizontal: false, vertical: true)
                } icon: {
                    if g.deciso == true {
                        Image(systemName: "checkmark.seal.fill").foregroundStyle(.green)
                            .help(L.l("Deciso da te.", "Decided by you."))
                    } else {
                        Image(systemName: "questionmark.circle.fill").foregroundStyle(.purple)
                            .help(L.l("È una proposta, decidi tu.", "It is a proposal, you decide."))
                    }
                }
            }
            .scheda()
        }
    }

    private var frasePressione: String {

        guard let pct = g.pressione.pct else { return ParoleDati.frase("pressione_non_si_misura") ?? L.l("La pressione non si misura adesso.", "Pressure cannot be measured right now.") }
        let livello = ["ok", "elevated", "warn", "critical"].contains(g.pressione.livello) ? g.pressione.livello : "altro"
        if let f = ParoleDati.frase("pressione_\(livello)", ["pct": "\(pct)"]) { return f }
        switch g.pressione.livello {
        case "ok": return L.l("Pressione al \(pct)%, il Mac è tranquillo.", "Pressure at \(pct)%, the Mac is calm.")
        case "elevated": return L.l("Pressione al \(pct)%, il Mac lavora ma regge.", "Pressure at \(pct)%, the Mac is working but holding.")
        case "warn": return L.l("Pressione al \(pct)%, gli step nuovi aspettano.", "Pressure at \(pct)%, new steps wait.")
        case "critical": return L.l("Pressione al \(pct)%, il Mac è in pericolo.", "Pressure at \(pct)%, the Mac is in danger.")
        default: return L.l("Pressione al \(pct)%.", "Pressure at \(pct)%.")
        }
    }

    private func fraseBudget(_ b: BudgetLavori) -> String {

        let lavori = b.lavori == 0 ? ParoleDati.frase("budget_nessun_lavoro") ?? L.l("nessun lavoro della pipeline registrato", "no pipeline job recorded") :
            (b.lavori == 1 ? ParoleDati.frase("budget_un_lavoro") ?? L.l("un lavoro registrato", "one job recorded")
                : ParoleDati.frase("budget_lavori", ["n": "\(b.lavori)"]) ?? L.l("\(b.lavori) lavori registrati", "\(b.lavori) jobs recorded"))
        let gb = L.l(String(format: "%.1f", b.job_gb).replacingOccurrences(of: ".", with: ","), String(format: "%.1f", b.job_gb))
        return ParoleDati.frase("budget_frase", ["gb": gb, "lavori": lavori]) ?? L.l("Adesso uno step può prendere circa \(gb) GB, \(lavori).", "A step can now take about \(gb) GB, \(lavori).")
    }

    private var fraseInterventi: String {
        let tot = g.per_quota + g.per_pericolo
        if tot == 0 { return ParoleDati.frase("interventi_mai") ?? L.l("Non è mai dovuto intervenire", "It never had to step in") }
        if tot == 1, let f = ParoleDati.frase(g.per_quota == 1 ? "interventi_1_quota" : "interventi_1_pericolo") { return f }
        if let f = ParoleDati.frase("interventi_n", ["tot": "\(tot)", "quota": "\(g.per_quota)", "pericolo": "\(g.per_pericolo)"]) { return f }
        return L.l("È intervenuto \(tot) volte, \(g.per_quota) per quota e \(g.per_pericolo) per pericolo", "It stepped in \(tot) times, \(g.per_quota) for quota and \(g.per_pericolo) for danger")
    }
}





struct SchedaPermessi: View {
    let permessi: Permessi
    @State private var aperta: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {

            TitoloGruppo(titolo: ParoleDati.frase("permessi_titolo") ?? L.l("Permessi di macOS", "macOS permissions"),
                         conteggio: permessi.mancano == 0 ? ParoleDati.frase("permessi_tutti_dati") ?? L.l("tutti dati", "all granted")
                            : ParoleDati.frase("permessi_mancano", ["n": "\(permessi.mancano)"]) ?? L.l("ne mancano \(permessi.mancano)", "\(permessi.mancano) missing")) {
                EmptyView()
            }
            if let e = permessi.errore {
                Text(e).foregroundStyle(.secondary).scheda()
            } else if permessi.misure.isEmpty {




                Text(ParoleDati.frase("permessi_nessuna_misura") ?? L.l("Non ci sono ancora misure. Si prendono a ogni installazione di \(chiMisura).",
                         "No measurements yet. They are taken at each install of \(chiMisura)."))
                    .foregroundStyle(.secondary).scheda()
            }
            ForEach(permessi.misure) { m in misura(m) }
            Text(L.l("Si misurano a ogni installazione di \(chiMisura), senza chiederti niente. Accesso completo al disco e i profili di Chrome in più sono una tua scelta, quindi non contano fra quelli che mancano.",
                     "They are measured at each install of \(chiMisura), without asking you anything. Full disk access and the extra Chrome profiles are your choice, so they do not count among the missing ones."))
                .font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
        }
    }





    private var chiMisura: String {
        let programmi = ParoleCornice.frase("edizione", "programmi_permessi")
            ?? NomeApp.programmiPermessiRipiego.joined(separator: ", ")
        return programmi.isEmpty ? NomeApp.sigla() : L.l("\(programmi) e \(NomeApp.sigla())", "\(programmi) and \(NomeApp.sigla())")
    }

    private func nomeApp(_ r: String) -> String {
        switch r {



        case _ where NomeTerminale.nome.map({ !$0.isEmpty && r.hasPrefix($0) }) == true:
            L.l("Gli agenti in \(NomeTerminale.nome ?? "")", "The agents in \(NomeTerminale.nome ?? "")")





        case _ where r == NomeApp.siglaRipiego || Self.nomiDiPrima.contains(r): NomeApp.sigla()
        default: L.l("Un terminale (\(r))", "A terminal (\(r))")
        }
    }


    private static var nomiDiPrima: Set<String> {
        var s: Set<String> = []
        return s
    }

    @ViewBuilder private func misura(_ m: MisuraPermessi) -> some View {
        let voci = m.gruppi.flatMap(\.voci)
        let mancanti = voci.filter(\.manca)
        VStack(spacing: 0) {
            HStack(spacing: 14) {
                TesseraIcona(simbolo: mancanti.isEmpty ? "checkmark.shield.fill" : "exclamationmark.shield.fill",
                             colore: mancanti.isEmpty ? .green : .orange, lato: 30)
                VStack(alignment: .leading, spacing: 2) {
                    Text(nomeApp(m.responsabile)).font(Testo.nome)
                    Text((mancanti.isEmpty ? ParoleDati.frase("permessi_misura_tutti") ?? L.l("Tutti dati", "All granted")
                          : ParoleDati.frase("permessi_misura_mancano", ["n": "\(mancanti.count)"]) ?? L.l("Ne mancano \(mancanti.count)", "\(mancanti.count) missing"))
                         + (ParoleDati.frase("permessi_misurati", ["quando": Quando.frase(m.quando)]).map { " · " + $0 }
                            ?? L.l(" · misurati \(Quando.frase(m.quando))", " · measured \(Quando.frase(m.quando))")))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                }
                Spacer(minLength: Spazio.fratelli)
                Button(aperta == m.id ? L.l("Chiudi", "Close") : L.l("Vedi tutti", "See all")) {
                    aperta = aperta == m.id ? nil : m.id
                }
                .buttonStyle(.bordered)
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 10)
            ForEach(mancanti) { v in
                Separatore().padding(.leading, 56)
                riga(v)
            }
            if aperta == m.id {
                ForEach(m.gruppi) { g in
                    Separatore()
                    Text(g.titolo).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(.horizontal, 14).padding(.top, 8).padding(.bottom, 2)
                    ForEach(g.voci.filter { !$0.manca }) { v in riga(v) }
                }
            }
        }
        .scheda(interno: 0)
    }

    private func riga(_ v: VocePermesso) -> some View {
        let (simbolo, colore): (String, Color) = switch true {
        case v.manca: ("exclamationmark.triangle.fill", .orange)
        case v.stato == "dato": ("checkmark.circle.fill", .green)
        default: ("minus.circle", .gray)
        }
        return HStack(alignment: .top, spacing: 14) {
            Image(systemName: simbolo).foregroundStyle(colore).frame(width: 30)
            VStack(alignment: .leading, spacing: 2) {
                Text(v.nome)
                Text(v.serve).font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            Spacer(minLength: Spazio.fratelli)
            Text(statoParole(v)).font(Testo.secondario).foregroundStyle(v.manca ? .orange : .secondary)
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 8)
    }

    private func statoParole(_ v: VocePermesso) -> String {

        switch v.stato {
        case "dato": ParoleDati.frase("permesso_dato") ?? L.l("dato", "granted")
        case "negato": ParoleDati.frase("permesso_negato") ?? L.l("negato", "denied")
        case "mai chiesto": ParoleDati.frase("permesso_da_dare") ?? L.l("da dare", "to grant")
        case "manca": ParoleDati.frase("permesso_manca") ?? L.l("manca", "missing")
        case "non dato": v.scelta ? ParoleDati.frase("permesso_non_dato_scelta") ?? L.l("non dato, scelta tua", "not granted, your choice")
            : ParoleDati.frase("permesso_non_dato") ?? L.l("non dato", "not granted")
        default: ParoleDati.frase("permesso_non_si_legge") ?? L.l("non si legge", "cannot be read")
        }
    }
}



struct SchedaAutomatismi: View {
    let automatismi: [Automatismo]

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: L.l("Cosa parte da solo sul Mac", "What starts on its own on the Mac"), conteggio: L.l("\(automatismi.filter(\.caricato).count) accesi", "\(automatismi.filter(\.caricato).count) on")) {
                EmptyView()
            }
            VStack(spacing: 0) {
                ForEach(Array(automatismi.enumerated()), id: \.element.id) { i, a in
                    if i > 0 { Separatore().padding(.leading, 56) }
                    HStack(alignment: .top, spacing: 14) {
                        TesseraIcona(simbolo: a.caricato ? "clock.arrow.circlepath" : "pause.circle",
                                     colore: a.caricato ? .teal : .gray, lato: 30)
                            .help(a.caricato ? L.l("Acceso, parte da solo.", "On, starts on its own.") : L.l("Spento, non parte da solo.", "Off, does not start on its own."))
                        VStack(alignment: .leading, spacing: 2) {
                            Text(a.cosa.isEmpty ? a.nome : a.cosa).fixedSize(horizontal: false, vertical: true)
                            Text(dettaglio(a)).font(Testo.secondario).foregroundStyle(.secondary)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                        Spacer(minLength: 0)
                    }
                    .padding(.horizontal, 14)
                    .padding(.vertical, 10)
                }
            }
            .scheda(interno: 0)
            Text(L.l("Si accendono e si spengono con la tua decisione, scritta nell'inventario degli automatismi.",
                     "They turn on and off by your decision, written in the automations inventory."))
                .font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    private func dettaglio(_ a: Automatismo) -> String {
        var parti = [a.nome]
        if let il = a.spento_il {
            parti.append(L.l("spento il \(il.suffix(2))/\(il.dropFirst(4).prefix(2))", "off on \(il.suffix(2))/\(il.dropFirst(4).prefix(2))"))
        } else if !a.caricato {
            parti.append(L.l("non caricato", "not loaded"))
        } else {
            if !a.quando.isEmpty { parti.append(a.quando) }
            if a.gira_adesso { parti.append(L.l("gira adesso", "running now")) }


            if let r = a.registro { parti.append(r) }
            else if let rc = a.ultimo_esito, rc != 0 { parti.append(L.l("l'ultimo giro è uscito con un errore", "the last run exited with an error")) }
        }
        return parti.joined(separator: " · ")
    }
}




struct SchedaDisco: View {
    let disco: Disco

    var dentro = false

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if !dentro {
                TitoloGruppo(titolo: ParoleDati.frase("disco_titolo") ?? L.l("Spazio sul disco", "Disk space")) { EmptyView() }
            }
            HStack(spacing: 16) {
                if !dentro {
                    AnelloPercentuale(frazione: Double(disco.totale_gb - disco.libero_gb) / Double(max(1, disco.totale_gb)),
                                      lato: 64)
                }
                VStack(alignment: .leading, spacing: 3) {
                    Text(ParoleDati.frase("disco_liberi", ["libero": "\(disco.libero_gb)", "totale": "\(disco.totale_gb)"])
                         ?? L.l("\(disco.libero_gb) GB liberi su \(disco.totale_gb)", "\(disco.libero_gb) GB free of \(disco.totale_gb)")).font(Testo.nome)

                    if disco.ritmo_gb_ora != nil || disco.salute != "ok" {
                        Text(disco.frase).font(Testo.secondario).foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    if disco.ritmo_gb_ora == nil {
                        Text(ParoleDati.frase("disco_ritmo_dopo") ?? L.l("Il ritmo si sa dopo mezz'ora di misure con l'app aperta.", "The rate is known after half an hour of measurements with the app open."))
                            .font(Testo.secondario).foregroundStyle(.secondary)
                    }
                }
            }
            .scheda(tinta: disco.salute == "ok" ? nil : Salute(motore: disco.salute).colore)
        }
    }
}
