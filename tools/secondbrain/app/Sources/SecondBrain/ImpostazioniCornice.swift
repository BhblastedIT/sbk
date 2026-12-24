import SwiftUI












private struct ChiaveNellaCornice: EnvironmentKey {
    static let defaultValue = false
}

extension EnvironmentValues {
    var nellaCornice: Bool {
        get { self[ChiaveNellaCornice.self] }
        set { self[ChiaveNellaCornice.self] = newValue }
    }
}










struct SezioneImpostazioni: Identifiable {
    let id: String
    let nome: String
    let sottotitolo: String
    let simbolo: String
    let colore: Color
}

enum PostiImpostazioni {

    static let ordine = ["generali", "avvisi", "attivita", "inspiration", "run", "fonti", "mac", "permessi", "avanzate"]



    static let fogli: [String: [String]] = [

        "attivita": ["stati", "aree", "veloci", "urgenti", "settimana"],
        "run": ["full", "controlli"],
        "fonti": [
            "drive", "plaud",
            "rilettura",
        ],
        "mac": ["memoria", "disco"],
        "avanzate": ["cambiate", "file"],
    ]



    static let posto: [String: (sezione: String, foglio: String?)] = [
        "avvisi": ("avvisi", nil), "firma": ("avvisi", nil), "blog": ("avvisi", nil),
        "run": ("run", "full"), "linea": ("run", "full"), "modelli": ("run", "full"),
        "controlli": ("run", "controlli"),
        "drive": ("fonti", "drive"),
        "plaud": ("fonti", "plaud"),
        "rumore": ("fonti", "rilettura"), "kb": ("fonti", "rilettura"), "lettura": ("fonti", "rilettura"),
        "guardiano": ("mac", "memoria"),
        "disco": ("mac", "disco"),
        "scrittura": ("avanzate", "file"), "guardia": ("avanzate", "file"),
    ]


    static let ordineFile = [
        "avvisi", "firma", "blog", "run", "linea", "modelli", "controlli", "drive", "plaud",
        "rumore", "kb", "lettura", "guardiano", "disco", "scrittura", "guardia",
    ]

    static func sezioniDelFoglio(_ sezione: String, _ foglio: String?) -> [String] {
        ordineFile.filter { posto[$0]?.sezione == sezione && posto[$0]?.foglio == foglio }
    }



    static let senzaFonti: Set<String> = ["avvisi", "riunioni", "scrittura", "guardia"]

    static func sezione(_ id: String, app: String) -> SezioneImpostazioni {
        switch id {
        case "avvisi":
            SezioneImpostazioni(id: id, nome: L.l("Avvisi", "Notifications"),
                                sottotitolo: L.l("Quali avvisi ti manda \(app) e quando.", "Which notifications \(app) sends you, and when."),
                                simbolo: "bell.badge.fill", colore: .red)
        case "attivita":
            SezioneImpostazioni(id: id, nome: Sezione.cose.nome,
                                sottotitolo: L.l("Stati, aree e viste delle tue attività.", "Statuses, areas and views of your tasks."),
                                simbolo: Sezione.cose.simbolo, colore: .blue)
        case "inspiration":
            SezioneImpostazioni(id: id, nome: Sezione.inspiration.nome,
                                sottotitolo: L.l("Che cosa fa da solo \(app) con gli spunti che salvi.", "What \(app) does on its own with the items you save."),
                                simbolo: Sezione.inspiration.simbolo, colore: .orange)
        case "run":
            SezioneImpostazioni(id: id, nome: L.l("Run", "Runs"),
                                sottotitolo: L.l("Che cosa fa il full run e quando girano i controlli.", "What the full run does and when the checks run."),
                                simbolo: "play.fill", colore: .green)
        case "fonti":
            SezioneImpostazioni(id: id, nome: L.l("Fonti", "Sources"),
                                sottotitolo: L.l("Che cosa si scarica da ogni fonte e come si rilegge.", "What each source downloads and how it is read again."),
                                simbolo: "tray.and.arrow.down.fill", colore: .teal)
        case "mac":
            SezioneImpostazioni(id: id, nome: "Mac",
                                sottotitolo: L.l("Quando il guardiano ferma uno step e quando il disco diventa arancione o rosso.",
                                                  "When the memory guard stops a step, and when the disk turns orange or red."),
                                simbolo: "desktopcomputer", colore: .indigo)
        case "permessi":


            SezioneImpostazioni(id: id, nome: L.l("Permessi", "Permissions"),
                                sottotitolo: L.l("Che cosa macOS lascia fare a \(app).", "What macOS lets \(app) do."),
                                simbolo: "hand.raised.fill", colore: .blue)
        case "avanzate":
            SezioneImpostazioni(id: id, nome: L.l("Avanzate", "Advanced"),
                                sottotitolo: L.l("Che cosa hai cambiato e come si scrivono i file.", "What you changed and how files are written."),
                                simbolo: "gearshape.2.fill", colore: .gray)
        default:
            SezioneImpostazioni(id: "generali", nome: L.l("Generali", "General"),
                                sottotitolo: L.l("La lingua dell'app e la sua versione.", "The app's language and its version."),
                                simbolo: "gearshape.fill", colore: .gray)
        }
    }


    static func nomeFoglio(_ id: String, cose: Cose?) -> String {
        switch id {
        case "full": "Full run"
        case "controlli": L.l("Controlli automatici", "Automatic checks")
        case "drive": "Google Drive"
        case "plaud": "Plaud"
        case "rilettura": L.l("Rilettura", "Re-reading")
        case "memoria": L.l("Memoria", "Memory")
        case "disco": L.l("Disco", "Disk")
        case "cambiate": L.l("Cambiate", "Changed")
        case "file": L.l("File", "Files")
        default: fogliInPiu[id]?.nome ?? cose?.t("impostazioni_\(id)") ?? id
        }
    }


    static var fogliInPiu: [String: (nome: String, simbolo: String)] {
        var d: [String: (nome: String, simbolo: String)] = [:]
        return d
    }

    static func simboloFoglio(_ id: String) -> String {
        switch id {
        case "full": "play.circle"
        case "controlli": "clock.arrow.circlepath"

        case "drive": "folder"
        case "plaud": "waveform"
        case "rilettura": "arrow.clockwise"
        case "memoria": "memorychip"
        case "disco": "internaldrive"
        case "cambiate": "pencil"
        case "file": "doc"
        default: fogliInPiu[id]?.simbolo ?? PannelloImpostazioniCose.simboli[id] ?? "circle"
        }
    }
}



enum VoceSoglia: Identifiable {
    case vecchia(Soglia)
    case tutta(SogliaTutta)

    var id: String {
        switch self {
        case .vecchia(let s): s.id
        case .tutta(let t): t.id
        }
    }

    var sezione: String {
        switch self {
        case .vecchia(let s): s.sezione
        case .tutta(let t): t.soglia.sezione
        }
    }

    var cambiata: Bool {
        switch self {
        case .vecchia(let s): s.cambiata
        case .tutta(let t): t.soglia.cambiata
        }
    }


    var dietroIlClic: Bool {
        guard case .tutta(let t) = self else { return false }
        return t.avanzata == true && !PostiImpostazioni.senzaFonti.contains(t.soglia.sezione)
    }
}

extension Store {


    func vociSoglie(_ sezioni: [String]) -> [VoceSoglia] {
        var fuori: [VoceSoglia] = []
        for sez in sezioni {
            let tutte = soglieTutte.filter { $0.soglia.sezione == sez }
            if tutte.isEmpty {
                fuori += soglie.filter { $0.sezione == sez }.map { .vecchia($0) }
            } else {
                for t in tutte {
                    if let v = soglie.first(where: { $0.id == t.id }) { fuori.append(.vecchia(v)) } else { fuori.append(.tutta(t)) }
                }
            }
        }
        return fuori
    }


    func nomeSezioneSoglie(_ s: String) -> String {
        if let n = soglieTutte.first(where: { $0.soglia.sezione == s })?.nomeSezione { return n }
        if let n = ParoleDati.frase("sezione_\(s)") { return n }
        return switch s {
        case "drive": "Google Drive"
        case "guardiano": L.l("Guardiano della memoria", "Memory guardian")
        default: s.prefix(1).uppercased() + s.dropFirst()
        }
    }


    func fogliImpostazioni(_ sezione: String) -> [String] {
        switch sezione {
        case "run", "fonti", "mac":
            return (PostiImpostazioni.fogli[sezione] ?? []).filter { !vociSoglie(PostiImpostazioni.sezioniDelFoglio(sezione, $0)).isEmpty }

        case "avanzate": return (soglie.isEmpty && soglieTutte.isEmpty ? [] : ["cambiate"]) + ["file"]
        default: return []
        }
    }
}






struct CorniceImpostazioni: View {
    @Environment(Store.self) private var store

    private var app: String { NomeApp.sigla(store.stato?.parole_app) }
    private var scelta: String {
        PostiImpostazioni.ordine.contains(store.schedaImpostazioni) ? store.schedaImpostazioni : Store.schedaGenerali
    }

    var body: some View {
        HStack(spacing: 0) {
            barra
                .frame(width: 210)
                .frame(maxHeight: .infinity)
                .background(Color.primary.opacity(0.035))
            Divider()
            destra
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        }
        .frame(minWidth: 860, idealWidth: 960, maxWidth: .infinity, minHeight: 560, idealHeight: 660, maxHeight: .infinity)
        .environment(\.nellaCornice, true)
        .task {

            if store.modoIstantanea, !store.soglieTutte.isEmpty { return }
            await store.caricaSoglie()
            await store.caricaSoglieTutte()
        }
        .task {

            if store.guidaPermessi.risposta == nil { await store.caricaPermessiGuida() }
        }
    }



    private var barra: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 2) {
                ForEach(PostiImpostazioni.ordine, id: \.self) { id in voce(PostiImpostazioni.sezione(id, app: app)) }
            }
            .padding(.horizontal, 10)
            .padding(.vertical, Spazio.interno)
        }
    }





    private func voce(_ s: SezioneImpostazioni) -> some View {
        let accesa = scelta == s.id
        return Button {
            store.schedaImpostazioni = s.id
        } label: {
            HStack(spacing: Spazio.fratelli) {
                TesseraIcona(simbolo: s.simbolo, colore: s.colore, lato: 22)
                Text(s.nome).font(Testo.corpo).lineLimit(1)
                Spacer(minLength: 0)
                if s.id == "permessi" { SegnoPermessi() }
            }
            .foregroundStyle(Color.primary)
            .padding(.horizontal, 8)
            .padding(.vertical, 5)
            .background(accesa ? Color.accentColor.opacity(0.18) : Color.clear,
                        in: RoundedRectangle(cornerRadius: 6, style: .continuous))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(s.nome)
        .accessibilityAddTraits(accesa ? [.isButton, .isSelected] : .isButton)
    }



    private var destra: some View {
        let s = PostiImpostazioni.sezione(scelta, app: app)
        return VStack(alignment: .leading, spacing: 0) {
            VStack(alignment: .leading, spacing: Spazio.righeTesto) {
                Text(s.nome).font(Testo.titoloSezione)

                Text((s.id == "permessi" ? store.guidaPermessi.risposta?.p("sottotitolo") : nil) ?? s.sottotitolo)
                    .font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)
            }
            .padding(.horizontal, Spazio.margine)
            .padding(.top, 16)
            .padding(.bottom, Spazio.interno)
            contenuto(s.id)
        }
        .id(s.id)
    }

    @ViewBuilder private func contenuto(_ id: String) -> some View {
        switch id {
        case "avvisi":
            PannelloImpostazione {
                SchedaAvvisi()



                let voci = store.vociSoglie(["avvisi", "firma", "blog"])
                ScorriAllaRiga(sezione: "avvisi", ids: voci.map(\.id)) {
                    ForEach(GruppiDelFoglio.dividi(voci, titoloDellaSezione: nil, store: store)) { g in
                        GruppoSoglie(titolo: g.titolo, voci: g.voci)
                    }
                }
            }
        case "attivita":
            PannelloImpostazioniCose()
        case "inspiration":
            PannelloImpostazioniInspiration()
        case "permessi":
            PannelloPermessi()
        case "run", "fonti", "mac", "avanzate":
            ConFogli(sezione: id)
        default:
            PannelloImpostazione {
                SchedaLingua()
                SchedaInformazioni()

                SchedaRimandiPagine()
            }
        }
    }
}





struct SegnoPermessi: View {
    @Environment(Store.self) private var store

    var comeImmagine = false

    var body: some View {
        let n = store.permessiCheMancano
        let daControllare = store.permessiDaControllare
        if n > 0 {
            Text("\(n)")
                .font(Testo.minimo.weight(.semibold).monospacedDigit())
                .foregroundStyle(.white)
                .padding(.horizontal, MisureSegno.capsulaLato)
                .padding(.vertical, MisureSegno.capsulaAlto)
                .background(Color.red, in: Capsule())
                .modifier(ComeImmagine(attivo: comeImmagine))
                .accessibilityLabel(L.l("Permessi che mancano \(n)", "Missing permissions \(n)"))
        } else if let r = store.guidaPermessi.risposta, !daControllare.isEmpty {
            let frase = r.fraseNonControllate(daControllare)
            Image(systemName: "questionmark.circle.fill")
                .font(Testo.minimo.weight(.semibold))
                .foregroundStyle(Salute.attenzione.colore)
                .modifier(ComeImmagine(attivo: comeImmagine))
                .help(frase)
                .accessibilityLabel(frase)
        }
    }
}



enum MisureSegno {
    static let capsulaLato: CGFloat = 6
    static let capsulaAlto: CGFloat = 1
}


private struct ComeImmagine: ViewModifier {
    let attivo: Bool
    func body(content: Content) -> some View {
        if attivo { content.drawingGroup() } else { content }
    }
}



struct RimandoImpostazioni: View {
    let testo: String
    let sezione: String
    var foglio: String? = nil
    var riga: String? = nil
    @Environment(Store.self) private var store

    var body: some View {
        Button { store.apriImpostazioni(sezione: sezione, foglio: foglio, riga: riga) } label: {
            Text(testo + " ›").font(Testo.secondario).foregroundStyle(.secondary)
        }
        .buttonStyle(.plain)
    }
}


private struct ConFogli: View {
    let sezione: String
    @Environment(Store.self) private var store

    var body: some View {
        let fogli = store.fogliImpostazioni(sezione)
        let foglio = store.foglioImpostazioni[sezione].flatMap { fogli.contains($0) ? $0 : nil } ?? fogli.first
        VStack(alignment: .leading, spacing: 0) {
            if fogli.count > 1, let foglio {
                PilloleImpostazioni(
                    voci: fogli.map { VocePillola(id: $0, nome: PostiImpostazioni.nomeFoglio($0, cose: store.cose),
                                                  simbolo: PostiImpostazioni.simboloFoglio($0)) },
                    scelta: Binding(get: { foglio }, set: { store.foglioImpostazioni[sezione] = $0 }))
                .padding(.horizontal, Spazio.margine)
                .padding(.bottom, Spazio.interno)
            }
            PannelloImpostazione {
                if let foglio {
                    switch foglio {
                    case "cambiate": FoglioCambiate()
                    case "file":
                        FoglioSoglie(sezione: sezione, foglio: foglio)
                        SchedaCartellaDati()
                    default: FoglioSoglie(sezione: sezione, foglio: foglio)
                    }
                } else if store.soglie.isEmpty && store.soglieTutte.isEmpty {
                    ProgressView().frame(maxWidth: .infinity).scheda()
                } else {
                    Text(L.l("Le regolazioni non si leggono ancora.", "The adjustments cannot be read yet."))
                        .foregroundStyle(.secondary).scheda()
                }
            }
            .id(foglio ?? "")
        }
    }
}



private struct FoglioSoglie: View {
    let sezione: String
    let foglio: String
    @Environment(Store.self) private var store

    var body: some View {
        let sezioni = sezioniDelFoglio()


        let pillola = PostiImpostazioni.nomeFoglio(foglio, cose: store.cose)


        let gruppi = sezioni.flatMap { s in
            let nome = store.nomeSezioneSoglie(s)
            let titolo = sezioni.count > 1 && nome.localizedCaseInsensitiveCompare(pillola) != .orderedSame ? nome : nil
            return GruppiDelFoglio.dividi(store.vociSoglie([s]), titoloDellaSezione: titolo, store: store)
        }
        ScorriAllaRiga(sezione: sezione, foglio: foglio, ids: gruppi.flatMap { $0.voci.map(\.id) }) {
            ForEach(gruppi) { g in GruppoSoglie(titolo: g.titolo, voci: g.voci) }
        }
    }

    private func sezioniDelFoglio() -> [String] {
        var tutte = PostiImpostazioni.sezioniDelFoglio(sezione, foglio)

        if sezione == "avanzate", foglio == "file" {
            for s in store.soglieTutte.map(\.soglia.sezione) + store.soglie.map(\.sezione)
            where PostiImpostazioni.posto[s] == nil && !tutte.contains(s) { tutte.append(s) }
        }
        return tutte.filter { !store.vociSoglie([$0]).isEmpty }
    }
}





struct GruppoSoglie: View {
    let titolo: String?
    let voci: [VoceSoglia]

    var body: some View {
        if !voci.isEmpty {
            VStack(alignment: .leading, spacing: Spazio.fratelli) {
                if let titolo { TitoloGruppo(titolo: titolo) }
                RigheSoglie(voci: voci).scheda(interno: 0)
            }
        }
    }
}


struct GruppoDelFoglio: Identifiable {
    let titolo: String?
    let voci: [VoceSoglia]
    var id: String { voci.first?.id ?? (titolo ?? "") }
}







enum GruppiDelFoglio {

    static func parolaDiPrima(_ id: String) -> String? {
        switch id {
        case "disco.attenzione_pct", "disco.errore_pct": "disco_libero"
        case "disco.autonomia_attenzione_giorni", "disco.autonomia_errore_giorni": "disco_giorni"
        case "controlli.ogni_email", "controlli.ogni_calendar", "controlli.ogni_slack", "controlli.ogni_clickup": "controlli_ogni"

        case "avvisi.ore_stesso_avviso", "avvisi.notifica_crediti_uso": "avvisi_ripetizioni"
        case "firma.giorni_avviso", "blog.ora_riepilogo": "avvisi_certificato_blog"
        default: nil
        }
    }


    @MainActor static func parola(_ id: String, store: Store) -> String? {
        if let g = store.sogliaTutta(id)?.gruppo { return g.isEmpty ? nil : g }
        return parolaDiPrima(id)
    }


    @MainActor static func titolo(_ parola: String, store: Store) -> String {
        if let p = store.parolaImpostazioni(parola) { return p }
        return switch parola {
        case "disco_libero": L.l("Spazio libero", "Free space")
        case "disco_giorni": L.l("Giorni che restano al ritmo della settimana", "Days left at this week's pace")
        case "avvisi_ripetizioni": L.l("Ripetizioni e crediti", "Repeats and credits")
        case "avvisi_certificato_blog": L.l("Certificato e blog", "Certificate and blog")
        case "controlli_ogni": L.l("Ogni fonte, ogni", "Each source, every")
        default: parola
        }
    }

    @MainActor static func dividi(_ voci: [VoceSoglia], titoloDellaSezione: String?, store: Store) -> [GruppoDelFoglio] {
        var fuori: [GruppoDelFoglio] = []
        var corrente: [VoceSoglia] = []
        var chiave: String? = nil
        func chiudi() {
            guard !corrente.isEmpty else { return }
            let t = chiave.map { titolo($0, store: store) } ?? (fuori.isEmpty ? titoloDellaSezione : nil)
            fuori.append(GruppoDelFoglio(titolo: t, voci: corrente))
            corrente = []
        }
        for v in voci {
            let k = parola(v.id, store: store)
            if k != chiave { chiudi(); chiave = k }
            corrente.append(v)
        }
        chiudi()
        return fuori
    }
}


private struct FoglioCambiate: View {
    @Environment(Store.self) private var store

    var body: some View {
        let app = NomeApp.sigla(store.stato?.parole_app)

        let ordinate = store.vociSoglie(PostiImpostazioni.ordineFile).filter(\.cambiata)
        VStack(alignment: .leading, spacing: Spazio.fratelli) {
            if ordinate.isEmpty {




                Text(store.parolaImpostazioni("cambiate_vuota")
                     ?? L.l("Tutto è al valore di partenza.", "Everything is at its starting value."))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                    .padding(.horizontal, Spazio.interno).padding(.vertical, Spazio.interno)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .scheda(interno: 0)

                    .onAppear { if store.schedaImpostazioni == "avanzate" { store.rigaImpostazioni = nil } }
            } else {
                ScorriAllaRiga(sezione: "avanzate", foglio: "cambiate", ids: ordinate.map(\.id)) {
                    VStack(alignment: .leading, spacing: 0) {
                        ForEach(Array(ordinate.enumerated()), id: \.element.id) { i, v in
                            if i > 0 { Separatore() }
                            VStack(alignment: .leading, spacing: 0) {
                                Text(posto(v, app: app)).font(Testo.minimo).foregroundStyle(.secondary)
                                    .padding(.horizontal, Spazio.interno).padding(.top, Spazio.fratelli)
                                RigaImpostazione(voce: v)
                            }
                        }
                    }
                    .scheda(interno: 0)
                }
            }



        }
    }




    private func posto(_ v: VoceSoglia, app: String) -> String {
        if let p = store.sogliaTutta(v.id)?.posto, let s = p.sezione_nome, !s.isEmpty {
            var pezzi = [s]
            if let f = p.foglio_nome, !f.isEmpty { pezzi.append(f) }
            if let g = GruppiDelFoglio.parola(v.id, store: store) { pezzi.append(GruppiDelFoglio.titolo(g, store: store)) }
            if let d = p.dietro_nome, !d.isEmpty { pezzi.append(d) }
            return pezzi.joined(separator: " › ")
        }
        guard let p = PostiImpostazioni.posto[v.sezione] else { return "" }
        let nome = PostiImpostazioni.sezione(p.sezione, app: app).nome
        guard let f = p.foglio else { return nome }
        return "\(nome) › \(PostiImpostazioni.nomeFoglio(f, cose: store.cose))"
    }
}
