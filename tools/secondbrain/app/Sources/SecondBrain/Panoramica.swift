import AppKit
import SwiftUI


struct Panoramica: View {
    let stato: Stato
    @Environment(Store.self) private var store

    var body: some View {


        PaginaScorrevole(stato: stato, titolo: Sezione.panoramica.nome, sottotitolo: oggi) {

            if let r = stato.run_app, let av = store.runSeguito == r.run_id ? (store.avanzamento ?? r.avanzamento) : r.avanzamento {

                SchedaRunInCorso(titolo: L.l("\(r.nomeAVista(comeLaTesta: true)) in corso", "\(r.nomeAVista(comeLaTesta: true)) in progress"), av: av, inizio: r.partenza,
                                 catena: r.catena)
            } else if stato.da_fuori.attivo, let giro = stato.da_fuori.giro {
                SchedaRunInCorso(titolo: L.l("Full run in corso, partito da un terminale", "Full run in progress, started from a terminal"), av: giro,
                                 inizio: stato.ultimo_full_run?.inizio, catena: stato.ultimo_full_run?.catena)
            }
            if stato.run_app == nil, let r = stato.ripresa {
                SchedaRipresa(ripresa: r)
            }
            if !store.scarichiVivi.isEmpty {
                VStack(spacing: 0) {
                    ForEach(Array(store.scarichiVivi.enumerated()), id: \.element.id) { i, s in
                        if i > 0 { Separatore().padding(.leading, 48) }
                        RigaScarico(scarico: s, compatta: true)
                    }
                }
                .scheda(interno: 0, tinta: Salute.inCorso.colore)
            }
            SchedaVerdetto(verdetto: stato.verdetto)




            if !stato.righeDatiDaSistemare.isEmpty {
                SezioneDaSistemare(righe: stato.righeDatiDaSistemare, altri: stato.altriDatiDaSistemare,
                                   conti: stato.conti_trust?.valore)
            }
            Tessere(stato: stato)


            if let n = stato.stanotte?.valore { RigaStanotte(notte: n) }
            StrisciaFasi(stato: stato)
        }
    }

    private var oggi: String {
        Date().formatted(.dateTime.weekday(.wide).day().month(.wide).locale(Locale(identifier: L.inglese ? "en_GB" : "it_IT"))).prima()
    }
}




struct SchedaRunInCorso: View {
    let titolo: String
    let av: Avanzamento
    let inizio: String?

    var catena: CatenaRiprese? = nil
    @Environment(Store.self) private var store

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 10) {
                ProgressView().controlSize(.small)
                Text(titolo).font(.headline)
                Spacer()
                Button {
                    store.vaiA(.run)
                } label: {
                    Label(L.l("Apri il run", "Open the run"), systemImage: "arrow.right.circle")
                }
                .buttonStyle(.bordered)
            }
            SchedaAvanzamento(av: av, inizio: inizio, compatta: true, catena: catena)
        }
        .scheda(interno: 16, tinta: Salute.inCorso.colore)
    }
}




struct SchedaVerdetto: View {
    let verdetto: Verdetto
    @Environment(Store.self) private var store

    var body: some View {
        let salute = Salute(motore: verdetto.livello)
        HStack(alignment: .top, spacing: 18) {
            ZStack {
                Circle().fill(salute.colore.gradient)
                if salute == .inCorso {
                    ProgressView().controlSize(.small).tint(.white)
                } else {
                    Image(systemName: simbolo(salute))
                        .font(.system(size: 22, weight: .bold))
                        .foregroundStyle(.white)
                }
            }
            .frame(width: 52, height: 52)
            .help(L.l("Il colore dice quanto fidarsi dei dati adesso. Verde puoi fidarti, arancio c'è da guardare, rosso prima va sistemato qualcosa.", "The color says how much to trust the data right now. Green you can trust, orange needs a look, red means something must be fixed first."))
            .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 6) {
                Text(verdetto.titolo)
                    .font(.system(size: 22, weight: .bold))
                    .fixedSize(horizontal: false, vertical: true)
                if !verdetto.frase.isEmpty {
                    Text(verdetto.frase).font(.body).foregroundStyle(.secondary)
                }
                if verdetto.scaricate != nil || verdetto.nel_cervello != nil {

                    ViewThatFits(in: .horizontal) {
                        HStack(spacing: 10) { orologi }
                        VStack(alignment: .leading, spacing: 6) { orologi }
                    }
                    .padding(.top, 6)
                } else {
                    Text(verdetto.orologi).font(Testo.secondario).foregroundStyle(.secondary)
                }
            }
            .textSelection(.enabled)
            Spacer(minLength: Spazio.fratelli)
            if let azione = verdetto.azione, store.fermo(azione) == nil {
                Button(azione.etichetta) { store.esegui(azione, oggetto: verdetto.oggetto) }
                    .buttonStyle(.borderedProminent)
                    .tint(salute == .neutra ? .accentColor : salute.colore)
                    .controlSize(.large)
            }
        }
        .scheda(interno: 20, tinta: salute.colore)
        .accessibilityElement(children: .contain)
    }

    @ViewBuilder private var orologi: some View {
        Orologio(simbolo: "arrow.down.circle.fill", etichetta: L.l("Fonti scaricate", "Sources downloaded"), quando: verdetto.scaricate)
            .help(L.l("L'ultima volta che è arrivato un dato nuovo da una fonte. Nel cervello entra dopo, con la rilettura.", "The last time new data arrived from a source. It enters the brain later, with the re-read."))
        Orologio(simbolo: "brain.head.profile", etichetta: L.l("Nel cervello", "In the brain"), quando: verdetto.nel_cervello)
            .help(L.l("L'ultima volta che i dati sono entrati nel cervello, con Rileggi e aggiorna o con un full run.", "The last time data entered the brain, with Re-read and update or with a full run."))
    }

    private func simbolo(_ salute: Salute) -> String {
        switch salute {
        case .ok: "checkmark"
        case .attenzione: "exclamationmark"
        case .errore: "xmark"
        case .inCorso: "arrow.triangle.2.circlepath"
        case .neutra: "minus"
        }
    }
}


struct Orologio: View {
    let simbolo: String
    let etichetta: String
    let quando: String?

    var body: some View {
        HStack(spacing: 6) {
            Image(systemName: simbolo).foregroundStyle(.secondary)
            Text(etichetta).foregroundStyle(.secondary)
            Text(Quando.frase(quando)).fontWeight(.semibold)
        }
        .font(.callout)
        .padding(.horizontal, 10)
        .padding(.vertical, 5)
        .background(Superficie.incasso, in: Capsule())
        .accessibilityElement(children: .combine)
    }
}




struct Tessere: View {
    let stato: Stato
    @Environment(Store.self) private var store

    var body: some View {

        LazyVGrid(columns: [GridItem(.adaptive(minimum: 240), spacing: 14)], spacing: 14) {


            Tessera(titolo: Sezione.fonti.nome, valore: L.l("\(fontiOk) su \(fontiTotale)", "\(fontiOk) of \(fontiTotale)"), nota: L.l("aggiornate", "updated"),
                    aiuto: ParoleDati.frase("tessera_fonti_aiuto") ?? "") {
                store.vaiA(.fonti)
            } visual: {
                Anello(frazione: frazione(fontiOk, fontiTotale), colore: colore(fontiAutomatiche.map(\.salute))) {
                    Image(systemName: "tray.and.arrow.down.fill").font(.system(size: 15, weight: .semibold))
                        .foregroundStyle(colore(fontiAutomatiche.map(\.salute)))
                }
            }





            Tessera(titolo: Sezione.pipeline.nome, valore: L.l("\(stadiChiusi) su \(stadiTotale)", "\(stadiChiusi) of \(stadiTotale)"),
                    nota: notaPipeline,


                    aiuto: (tessera != nil ? ParoleDati.frase("tessera_pipeline_tutti_aiuto") : nil)
                        ?? (stato.azioni.runUnico ? ParoleCornice.frase("pagine_dati", "tessera_pipeline_aiuto") : nil) ?? L.l("Gli step senza spesa che l'ultima volta hanno chiuso senza errori. Il cerchio grigio vuol dire che sono arrivati dati nuovi dopo, e la riga sotto dice da quando non girano. Clic per la Pipeline.", "The free steps that last time closed without errors. The gray circle means new data arrived afterward, and the line below says since when they haven't run. Click for the Pipeline.")) {
                store.vaiA(.pipeline)
            } visual: {
                Anello(frazione: frazione(stadiChiusi, stadiTotale), colore: colorePipeline) {
                    Image(systemName: "point.3.filled.connected.trianglepath.dotted").font(.system(size: 15, weight: .semibold))
                        .foregroundStyle(colorePipeline)
                }
            }


            Tessera(titolo: ultimoFull.vivo ? (stato.run_app?.titolo_tessera ?? L.l("Full run in corso", "Full run in progress")) : (stato.ultimo_full_run?.titolo ?? L.l("Ultimo full run", "Last full run")),
                    valore: ultimoFull.valore,
                    nota: ultimoFull.nota,
                    aiuto: aiutoUltimoFull) {
                store.vaiA(.run)
            } visual: {
                if ultimoFull.vivo {
                    Anello(frazione: 0.75, colore: Salute.inCorso.colore) { ProgressView().controlSize(.small) }
                } else {

                    TesseraIcona(simbolo: "play.fill", colore: coloreUltimoFull, lato: 52)
                }
            }


            Tessera(titolo: Sezione.spesa.nome, valore: spesa.valore, nota: spesa.nota,


                    aiuto: ModoSpesa.corrente == .chiave
                        ? L.l("Quanto costerebbero gli step a pagamento se li scegliessi tutti, dall'ultima stima. Non parte niente da qui. Clic per \(Sezione.spesa.nome).", "What the paid steps would cost if you chose them all, from the last estimate. Nothing starts from here. Click for \(Sezione.spesa.nome).")
                        : (ParoleDati.frase("tessera_modelli_aiuto", ["nome": Sezione.spesa.nome]) ?? L.l("Quanti documenti aspettano gli step coi modelli, dall'ultimo conto. Non parte niente da qui. Clic per \(Sezione.spesa.nome).", "How many documents wait for the model steps, from the last count. Nothing starts from here. Click for \(Sezione.spesa.nome)."))) {
                store.vaiA(.spesa)
            } visual: {
                TesseraIcona(simbolo: ModoSpesa.corrente == .chiave ? "creditcard.fill" : "text.magnifyingglass", colore: .purple, lato: 52)
            }
            if let c = stato.copie {
                Tessera(titolo: L.l("Copie di sicurezza", "Backups"), valore: copie(c).valore, nota: copie(c).nota,
                        aiuto: L.l("Le copie del dato e com'è andata l'ultima. Clic per il dettaglio.", "The data backups and how the last one went. Click for the detail.")) {
                    store.foglio = .copie
                } visual: {
                    TesseraIcona(simbolo: "externaldrive.fill",
                                 colore: c.salute == "ok" ? .blue : Salute(motore: c.salute).colore, lato: 52)
                }
            }
        }
    }



    private var fontiAutomatiche: [Fonte] { stato.fonti.filter { ["da_sole", "inventari"].contains($0.gruppo) } }
    private var fontiOk: Int { stato.pipelineMotore?.fonti?.aggiornate ?? 0 }
    private var fontiTotale: Int { stato.pipelineMotore?.fonti?.automatiche ?? 0 }
    private var tessera: TesseraPipeline? { stato.pipelineMotore?.tessera_pipeline }
    private var stadiChiusi: Int { tessera?.chiusi ?? 0 }
    private var stadiTotale: Int { tessera?.totale ?? stato.stadi.count }
    private var stadiInAttesa: Bool { (tessera?.fermi ?? 0) > 0 }
    private var notaPipeline: String {
        guard let t = tessera, t.fermi > 0, let da = t.da_quanto, !da.isEmpty else { return L.l("step al passo", "steps on track") }

        return t.fermi == t.totale ? L.l("non girano \(da)", "not running \(da)") : L.l("\(t.fermi) non girano \(da)", "\(t.fermi) not running \(da)")
    }
    private var colorePipeline: Color {
        let saluti = stato.stadi.map(\.salute)
        if saluti.contains("errore") || saluti.contains("attenzione") || saluti.contains("in_corso") { return colore(saluti) }
        return stadiInAttesa ? Color(nsColor: .systemGray) : Salute.ok.colore
    }

    private func frazione(_ a: Int, _ b: Int) -> Double { b > 0 ? Double(a) / Double(b) : 0 }


    private func colore(_ saluti: [String]) -> Color {
        if saluti.contains("errore") { return Salute.errore.colore }
        if saluti.contains("attenzione") { return Salute.attenzione.colore }
        if saluti.contains("in_corso") { return Salute.inCorso.colore }
        return Salute.ok.colore
    }

    private var ultimoFull: (valore: String, nota: String, vivo: Bool) {
        if let r = stato.run_app, r.comando?.contains("sb-full.py") == true || r.comando?.contains("--poi-ingest") == true {
            return (L.l("da \(durataDa(r.partenza))", "for \(durataDa(r.partenza))"), r.nota_tessera ?? notaVivo(r.partenza, r.catena), true)
        }
        guard let g = stato.ultimo_full_run, let inizio = g.inizio else { return (L.l("mai", "never"), L.l("nessun full run trovato", "no full run found"), false) }
        if g.vivo == true || (g.fine == nil && stato.da_fuori.attivo) {
            return (L.l("da \(durataDa(inizio))", "for \(durataDa(inizio))"), notaVivo(inizio, g.catena), true)
        }

        if let nota = g.nota { return (Quando.breve(inizio), nota, false) }
        if let fine = g.fine, let a = Quando.data(inizio), let b = Quando.data(fine) {
            let chiusi = (g.non_chiusi ?? "nessuno") == "nessuno" ? L.l("finito", "finished") : L.l("con passi non chiusi", "with unclosed steps")
            return (Quando.breve(inizio), "\(chiusi), \(Quando.durata(b.timeIntervalSince(a)))", false)
        }
        return (Quando.breve(inizio), L.l("senza la riga di fine", "without the end line"), false)
    }


    private func notaVivo(_ partenza: String, _ catena: CatenaRiprese?) -> String {
        let base = L.l("partito \(Quando.breve(partenza))", "started \(Quando.breve(partenza))")
        guard let riprese = catena?.riprese_parola, !riprese.isEmpty else { return base }
        return "\(base), \(riprese)"
    }


    private var aiutoUltimoFull: String {
        let base = L.l("L'ultimo full run, cioè scarico e rilettura, com'è finito e quanto è durato. Clic per la sezione Run.", "The last full run, that is download and re-read, how it ended and how long it took. Click for the Run section.")
        guard ultimoFull.vivo else { return base }

        if let aiuto = stato.run_app?.aiuto_tessera, !aiuto.isEmpty { return aiuto }
        let catena = stato.run_app?.catena ?? stato.ultimo_full_run?.catena
        guard let c = catena?.cruscotto, !c.isEmpty else { return base }
        return "\(c) \(base)"
    }

    private var coloreUltimoFull: Color {
        let salute = Salute(motore: stato.ultimo_full_run?.salute ?? "neutra")
        return salute == .neutra ? Color(nsColor: .systemGray) : salute.colore
    }

    private func durataDa(_ ts: String) -> String {
        guard let d = Quando.data(ts) else { return "" }
        return Quando.durata(Date().timeIntervalSince(d))
    }


    private func copie(_ c: Copie) -> (valore: String, nota: String) {
        let l1 = c.livelli.filter { ["l1", "completo"].contains($0.tipo) }.max(by: { $0.quando < $1.quando })

        let valore = l1.map { Quando.breve($0.quando) } ?? L.l("nessuna", "none")


        if let breve = c.nota_breve, !breve.isEmpty { return (valore, breve) }

        if c.giro_settimanale.esito.map({ $0 != 0 }) == true {
            return (valore, L.l("la domenica no", "not on Sunday"))
        }
        return (valore, L.l("tutte su questo Mac", "all on this Mac"))
    }

    private var spesa: (valore: String, nota: String) {


        let pagati = stato.stadi.filter { $0.pagato && $0.stato != "fuori" }
        let fermo = pagati.compactMap(\.ultimo.quando).min().map { L.l("fermi dal \(Quando.breve($0))", "stopped since \(Quando.breve($0))") } ?? L.l("mai fatti", "never done")



        if ModoSpesa.corrente == .chiave {
            guard let s = store.stima ?? stato.stima, let totale = s.totale else {
                return (L.l("da calcolare", "to be calculated"), fermo)
            }
            let cifra = Int(totale.rounded()).formatted(.number.locale(Locale.current))
            return (L.l("circa \(cifra) $", "about \(cifra) $"),
                    L.l("\(pagati.count) step, stima \(Quando.breve(s.quando))", "\(pagati.count) steps, estimate \(Quando.breve(s.quando))"))
        }


        if let tessera = stato.tesseraModelli {

            return (tessera, stato.tesseraModelliNota ?? fermo)
        }



        guard let s = store.stima ?? stato.stima, let documenti = s.documenti else {
            return (L.l("da contare", "to be counted"), fermo)
        }

        return (Cifre.nellaLingua(documenti), L.l("documenti da leggere", "documents to read"))
    }
}

struct Tessera<Visual: View>: View {
    let titolo: String
    let valore: String
    let nota: String

    var aiuto: String = ""
    let azione: () -> Void
    @ViewBuilder var visual: () -> Visual
    @State private var sopra = false

    var body: some View {
        Button(action: azione) {
            HStack(spacing: 14) {
                visual()
                VStack(alignment: .leading, spacing: 1) {
                    Text(titolo).font(.subheadline.weight(.semibold)).foregroundStyle(.secondary)
                    Cifra(testo: valore, dimensione: 21)
                    Text(nota).font(.subheadline).foregroundStyle(.secondary).lineLimit(1)
                }
                Spacer(minLength: 0)
                Image(systemName: "chevron.right")
                    .font(.caption.weight(.semibold))
                    .foregroundStyle(.tertiary)
                    .opacity(sopra ? 1 : 0)
            }
            .scheda(interno: 14)
            .contentShape(RoundedRectangle(cornerRadius: Raggio.scheda))
        }
        .buttonStyle(.plain)
        .help(aiuto.isEmpty ? L.l("Apre la sezione \(titolo)", "Opens the \(titolo) section") : aiuto)
        .onHover { sopra = $0 }
        .accessibilityElement(children: .combine)
        .accessibilityHint(L.l("Apre la sezione \(titolo)", "Opens the \(titolo) section"))
    }
}






struct RigaStanotte: View {
    let notte: Stanotte
    @Environment(Store.self) private var store

    var body: some View {
        let salute = Self.salute(notte)
        let colore = salute == .ok ? Salute.neutra.colore : salute.colore
        HStack(alignment: .center, spacing: Spazio.interno) {
            HStack(alignment: .firstTextBaseline, spacing: Spazio.interno) {
                Image(systemName: Self.simbolo(notte, salute))
                    .foregroundStyle(colore)
                    .frame(width: Spazio.colonnaSimbolo)
                VStack(alignment: .leading, spacing: Spazio.righeTesto) {
                    Text(notte.titolo).fontWeight(.semibold)
                    if let f = notte.frase, !f.isEmpty {
                        Text(f).font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
            Spacer(minLength: Spazio.griglia)
            if notte.esito == "partito" {
                Button(L.l("Apri il run", "Open the run")) { store.vaiA(.run) }.fixedSize()
            }
        }
        .scheda(interno: 12)
        .accessibilityElement(children: .combine)
    }



    static func salute(_ n: Stanotte) -> Salute {
        switch n.salute {
        case "ok": return .ok
        case "in_corso": return .inCorso
        default: return .attenzione
        }
    }

    static func simbolo(_ n: Stanotte, _ salute: Salute) -> String {
        if salute == .inCorso { return "moon.zzz" }
        if salute == .ok { return n.esito == "partito" ? "moon.stars" : "moon" }
        return "moon"
    }
}




struct StrisciaFasi: View {
    let stato: Stato
    @Environment(Store.self) private var store
    private let lato: CGFloat = 46

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: L.l("La catena", "The chain"), conteggio: L.l("\(stato.stadi.count) step in \(stato.fasi.count) fasi", "\(stato.stadi.count) steps in \(stato.fasi.count) phases")) {
                Button(L.l("Apri la pipeline", "Open the pipeline")) { store.vaiA(.pipeline) }
                    .buttonStyle(.link)
            }
            HStack(alignment: .top, spacing: 0) {
                ForEach(Array(stato.fasi.enumerated()), id: \.element.id) { i, fase in
                    NodoFase(fase: fase, numero: i + 1, stato: stato, lato: lato)
                        .frame(minWidth: 0, maxWidth: .infinity)
                }
            }
            .background(alignment: .top) {
                GeometryReader { g in
                    let passo = g.size.width / CGFloat(max(1, stato.fasi.count))
                    Path { p in
                        p.move(to: CGPoint(x: passo / 2, y: lato / 2))
                        p.addLine(to: CGPoint(x: g.size.width - passo / 2, y: lato / 2))
                    }
                    .stroke(Superficie.traccia, style: StrokeStyle(lineWidth: 2, lineCap: .round))
                }
            }
            .scheda(interno: 18)
        }
    }
}

struct NodoFase: View {
    let fase: Fase
    let numero: Int
    let stato: Stato
    let lato: CGFloat
    @Environment(Store.self) private var store
    @State private var sopra = false

    var body: some View {
        let colore = Self.colore(fase)
        Button {
            store.fasiChiuse.remove(fase.id)
            store.selezione = .fase(fase.id)
            store.vaiA(.pipeline)
        } label: {
            VStack(spacing: 6) {
                Anello(frazione: Self.frazione(fase, stato: stato), colore: colore, lato: lato, spessore: 5) {
                    if fase.salute == "in_corso" {
                        ProgressView().controlSize(.small)
                    } else {
                        Image(systemName: IconaFase.simbolo(fase.id))
                            .font(.system(size: 17, weight: .semibold))
                            .foregroundStyle(colore)
                    }
                }
                .background(Circle().fill(Superficie.scheda))
                .scaleEffect(sopra ? 1.06 : 1)

                Text(fase.nome)
                    .font(.callout.weight(.semibold))
                    .multilineTextAlignment(.center)
                    .lineLimit(fase.nome.contains(" ") ? 2 : 1)
                    .minimumScaleFactor(0.7)


                if ["da_rileggere", "aspetta", "errore", "incompleto"].contains(fase.stato ?? "") {
                    Label(fase.frase, systemImage: Segnale.fase(fase).simbolo)
                        .labelStyle(.titleAndIcon)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                        .lineLimit(2)
                        .multilineTextAlignment(.center)
                } else {
                    Text(fase.data)
                        .font(.caption.monospacedDigit())
                        .foregroundStyle(.secondary)
                }
            }
            .padding(.horizontal, 2)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .onHover { h in withAnimation(.smooth(duration: 0.15)) { sopra = h } }
        .help("\(numero). \(fase.nome), \(Segnale.fase(fase).parola). \(fase.descrizione)")
        .accessibilityLabel(L.l("Fase \(numero), \(fase.nome), \(Segnale.fase(fase).parola), \(fase.data)", "Phase \(numero), \(fase.nome), \(Segnale.fase(fase).parola), \(fase.data)"))
    }


    static func frazione(_ fase: Fase, stato: Stato) -> Double {
        if fase.id == "scarico" {
            guard let f = stato.pipelineMotore?.fonti, f.automatiche > 0 else { return 0 }
            return Double(f.aggiornate) / Double(f.automatiche)
        }
        let membri = stato.stadi.filter { fase.stadi.contains($0.id) }


        let chiusi = membri.filter { ["fatto", "aspetta", "da_rileggere"].contains($0.stato ?? ($0.salute == "ok" ? "fatto" : "")) }
        return membri.isEmpty ? 0 : Double(chiusi.count) / Double(membri.count)
    }


    static func colore(_ fase: Fase) -> Color {
        if fase.pagata && fase.salute != "in_corso" && fase.salute != "errore" { return .purple }
        let salute = Salute(motore: fase.salute)
        return salute == .neutra ? Color(nsColor: .systemGray) : salute.colore
    }
}



struct SezioneDaSistemare: View {
    let righe: [RigaDaSistemare]
    let altri: Int


    var conti: ContiTrust? = nil


    private var conteggio: String {
        let n = conti?.lista ?? (righe.count + altri)
        guard let frase = conti?.lista_frase, !frase.isEmpty else { return "\(n)" }
        return "\(n) · \(frase)"
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: L.l("Da sistemare", "To fix"), conteggio: conteggio)
            VStack(spacing: 0) {
                ForEach(Array(righe.enumerated()), id: \.element.id) { i, riga in
                    if i > 0 { Separatore().padding(.leading, 62) }
                    RigaSistemare(riga: riga)
                }
                if altri > 0 {
                    Separatore().padding(.leading, 62)
                    Text(altri == 1 ? L.l("E un'altra cosa, la vedi nella pipeline.", "And one more thing, you'll see it in the pipeline.") : L.l("E altre \(altri) cose, le vedi nella pipeline.", "And \(altri) more things, you'll see them in the pipeline."))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(.vertical, 10).padding(.leading, 62)
                }
            }
            .scheda(interno: 0)
        }
    }
}

struct RigaSistemare: View {
    let riga: RigaDaSistemare
    @Environment(Store.self) private var store
    @State private var sopra = false

    var body: some View {
        HStack(spacing: 14) {
            icona
            VStack(alignment: .leading, spacing: 2) {
                Text(riga.titolo).font(.headline)
                if !riga.frase.isEmpty {
                    Text(riga.frase).font(Testo.secondario).foregroundStyle(.secondary)
                }
            }
            Spacer(minLength: Spazio.fratelli)
            if let azione = riga.azione, store.fermo(azione) == nil {
                Button(azione.etichetta) { store.esegui(azione, oggetto: riga.oggetto) }
                    .buttonStyle(.bordered)
            }
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 12)
        .background(sopra ? Superficie.incasso : .clear)
        .contentShape(Rectangle())
        .onTapGesture { store.scegli(riga.oggetto) }
        .onHover { sopra = $0 }
        .accessibilityAddTraits(.isButton)
        .accessibilityAction(named: L.l("Mostra il dettaglio", "Show the detail")) { store.scegli(riga.oggetto) }
    }

    @ViewBuilder private var icona: some View {
        if riga.oggetto.tipo == "fonte", let f = store.stato?.fonti.first(where: { $0.id == riga.oggetto.id }) {
            IconaFonte(fonte: f, lato: 32)
        } else if riga.oggetto.tipo == "gruppo" || riga.livello == "neutra" && riga.oggetto.tipo != "fase" {
            TesseraIcona(simbolo: "hand.point.up.left.fill", colore: .teal, lato: 32)
        } else if riga.oggetto.tipo == "fase" && riga.oggetto.id == "estrazione" {
            TesseraIcona(simbolo: Simbolo.aPagamento, colore: .purple, lato: 32)
        } else if riga.oggetto.tipo == "strumenti" && riga.oggetto.id == "disco" {
            TesseraIcona(simbolo: "internaldrive.fill", colore: Salute(motore: riga.livello).colore, lato: 32)
        } else if riga.oggetto.tipo == "copie" {
            TesseraIcona(simbolo: "externaldrive.fill", colore: Salute(motore: riga.livello).colore, lato: 32)
        } else if riga.oggetto.tipo == "run" {
            TesseraIcona(simbolo: "play.fill", colore: Salute(motore: riga.livello).colore, lato: 32)
        } else {
            let salute = Salute(motore: riga.livello)
            TesseraIcona(simbolo: salute == .errore ? "xmark" : "exclamationmark.triangle.fill",
                         colore: salute == .neutra ? Color(nsColor: .systemGray) : salute.colore, lato: 32)
        }
    }
}
