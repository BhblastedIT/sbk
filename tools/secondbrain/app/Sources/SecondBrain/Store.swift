import AppKit
import Observation
import SwiftUI

enum Selezione: Hashable {
    case fonte(String)
    case stadio(String)
    case fase(String)
}






struct Sezione: RawRepresentable, Hashable, Identifiable {

















    static let cose = Sezione(nuova: "cose")


    static let progetti = Sezione(nuova: "progetti")
    static let panoramica = Sezione(nuova: "panoramica")
    static let fonti = Sezione(nuova: "fonti")
    static let pipeline = Sezione(nuova: "pipeline")
    static let run = Sezione(nuova: "run")
    static let spesa = Sezione(nuova: "spesa")
    static let regole = Sezione(nuova: "regole")
    static let strumenti = Sezione(nuova: "strumenti")
    static let posta = Sezione(nuova: "posta")
    static let firme = Sezione(nuova: "firme")
    static let pagine = Sezione(nuova: "pagine")
    static let inspiration = Sezione(nuova: "inspiration")
    static let plaud = Sezione(nuova: "plaud")
    static let dati = Sezione(nuova: "dati")
    static let generale = Sezione(nuova: "generale")

    let rawValue: String



    init?(rawValue: String) {
        guard RegistroSezioni.conosce(rawValue) else { return nil }
        self.rawValue = rawValue
    }


    init(nuova rawValue: String) { self.rawValue = rawValue }


    static var allCases: [Sezione] { RegistroSezioni.tutte }

    /// The six engine views that «Data» gathers, in the order of the sheets.
    static let motore: [Sezione] = [.panoramica, .fonti, .pipeline, .run, .regole, .spesa]





    static let nonAncoraInBarra: Set<Sezione> = []



    @MainActor static var inOrdine: [Sezione] {

        let elenco = BarraLaterale.cima + BarraLaterale.barraB + motore
        return (elenco + allCases.filter { !elenco.contains($0) }).filter { !nonAncoraInBarra.contains($0) }
    }

    var id: String { rawValue }


    var nome: String { ParoleCornice.sezione(self, "nome") ?? nomeDiRipiego }


    var aiuto: String { ParoleCornice.sezione(self, "aiuto") ?? aiutoDiRipiego }



    private var nomeDiRipiego: String { RegistroSezioni.scheda(self)?.nome() ?? rawValue }

    var simbolo: String { RegistroSezioni.scheda(self)?.simbolo ?? "square" }



    private var aiutoDiRipiego: String { RegistroSezioni.scheda(self)?.aiuto() ?? "" }
}

enum Foglio: Identifiable {
    case fullRun
    case altroRun(VoceMenu)

    case completa(String)
    case ferma(Run)

    case riprendi(Ripresa)

    case stadio(Stadio)
    case comeSiFa([Fonte])

    case guida

    case copie

    case verifiche

    var id: String {
        switch self {
        case .fullRun: "full"
        case .altroRun(let v): "run-\(v.id)"
        case .completa(let tipo): "completa-\(tipo)"
        case .ferma(let r): "ferma-\(r.run_id)"
        case .riprendi(let r): "riprendi-\(r.cartella)"
        case .stadio(let s): "stadio-\(s.id)"
        case .comeSiFa(let f): "come-\(f.map(\.id).joined(separator: ","))"
        case .guida: "guida"
        case .copie: "copie"
        case .verifiche: "verifiche"
        }
    }
}



struct NotiziaTask: Equatable {
    let frase: String
    let id: String
}




struct ParoleInViaggio: Equatable {
    let voce: String
    let audio: Bool
    let testo: String
    let secondi: Int

    var quando: String

    var dopoLettura = 0

    let file: String


    var confermato = false


    var inAttesa = false

    var frase = ""


    let partito: Date


    @MainActor
    init?(_ a: [String], quando: Date) {
        guard a.count >= 2 else { return nil }
        func dopo(_ f: String) -> String? { a.firstIndex(of: f).flatMap { $0 + 1 < a.count ? a[$0 + 1] : nil } }
        let audio = dopo("--audio")
        let testo = dopo("--testo")
        guard audio != nil || testo != nil else { return nil }
        voce = a[1]
        self.audio = audio != nil
        self.testo = testo ?? ""
        file = audio ?? ""
        secondi = dopo("--durata").flatMap { Int($0) } ?? 0
        self.quando = Registratore.iso(quando)
        partito = quando
    }


    @MainActor
    func mostrate(_ i: Inspiration) -> Bool {
        guard let L = (i.voci + i.a_parte).first(where: { $0.id == voce })?.lavorazione else { return false }
        if audio {
            let nome = URL(fileURLWithPath: file).lastPathComponent
            return !nome.isEmpty && L.vociFila.contains { URL(fileURLWithPath: $0.audio?.file ?? "").lastPathComponent == nome }
        }
        let t = testo.trimmingCharacters(in: .whitespacesAndNewlines)
        return !t.isEmpty && L.vociFila.contains { ($0.parole?.testo ?? "").trimmingCharacters(in: .whitespacesAndNewlines) == t }
    }
}



struct AudioDaParte: Equatable {
    let voce: String
    let file: String
    let frase: String
    let secondi: Int
    let quando: String
}


@MainActor
@Observable
final class Store {



    var stato: Stato? {
        didSet { if let p = stato?.parole_app { ParoleCornice.parole = p } }
    }
    var lettoAlle: Date?

    var daCache = false

    var errore: String?
    var dettaglioErrore: String?
    var leggendo = false
    var cartellaMancante = false



    var ricerca = ""
    static let chiaveTabDati = "tabDati"
    //: (Data section) the six engine views are no longer top-level: a saved section among them opens «Data», which hosts
    //: them in sheets. The right sheet is restored by `tabDati`. The saved rawValue stays their own, as before.
    var sezione: Sezione = {
        let salvata = Sezione(rawValue: UserDefaults.standard.string(forKey: "sezione") ?? "") ?? .panoramica
        if Sezione.nonAncoraInBarra.contains(salvata) { return .cose }
        return Sezione.motore.contains(salvata) ? .dati : salvata
    }() {
        didSet {
            UserDefaults.standard.set(sezione.rawValue, forKey: "sezione")

            if sezione != oldValue {

                if sezione == .progetti { MisuraProgetti.entra() }
                guardaSpuntoAperto()

                fermaORiprendiRiprova()
            }
        }
    }
    //: (Data section) which engine sheet is open inside «Data». Remembered on its own; if the previous save was one of the
    //: six, it resumes that one, so ⌘3 returns to Pipeline even on first launch.
    var tabDati: Sezione = {
        if let t = UserDefaults.standard.string(forKey: Store.chiaveTabDati),
           let s = Sezione(rawValue: t), Sezione.motore.contains(s) { return s }
        if let vecchia = UserDefaults.standard.string(forKey: "sezione"),
           let s = Sezione(rawValue: vecchia), Sezione.motore.contains(s) { return s }
        return .panoramica
    }() {
        didSet { if !modoIstantanea { UserDefaults.standard.set(tabDati.rawValue, forKey: Store.chiaveTabDati) } }
    }
    var selezione: Selezione?
    var ispettore = false
    var foglio: Foglio?

    var fasiChiuse: Set<String> = []
    var gruppiAperti: Set<String> = []

    var spesaScelta: Set<String> = []
    var avviso: String?

    static let avvisoDellaScena: String? = ProcessInfo.processInfo.environment["SB_AVVISO"]



    var avvisoAVista: String? {
        guard Store.bancoConStatoFinto else { return avviso }
        return avviso != nil && avviso == Store.avvisoDellaScena ? avviso : nil
    }

    var notizia: String?


    var notiziaTask: NotiziaTask?

    var apriAgenteInCorso = false
    var lanciando = false
    var fermoRichiesto: Set<String> = []



    var runScelto: String?
    var runSeguito: String?
    var avanzamento: Avanzamento?


    var passiFiniti: [String: Avanzamento] = [:]

    var rigaRun: String?

    var comandiRun: ComandiRun?
    var righeLog: [CodaFile.Riga] = []
    var percorsoLog: String?
    var seguiRegistro = true


    var aggiornando = false
    var logAggiornamento: String?



    var aggiornandoDa: Date?
    let scadenzaAggiornamento: TimeInterval = 300





    var aggiornamentoDisponibile: Bool {
        if let attesa = stato?.impronta?.contenuto, !attesa.isEmpty,
           let mio = Bundle.main.object(forInfoDictionaryKey: "SBContenutoApp") as? String, !mio.isEmpty {
            return mio != attesa
        }
        guard let attesa = stato?.impronta?.app, !attesa.isEmpty,
              let mia = Bundle.main.object(forInfoDictionaryKey: "SBCommitApp") as? String, !mia.isEmpty else { return false }
        return mia.trimmingCharacters(in: CharacterSet(charactersIn: "+")) != attesa.trimmingCharacters(in: CharacterSet(charactersIn: "+"))
    }


    func aggiornaApp() async {
        guard !aggiornando else { return }


        togliVersioneFissata()
        aggiornando = true
        aggiornandoDa = Date()
        let r = await motore.chiedi(["aggiorna"])
        if let esito = try? JSONDecoder().decode(Esito.self, from: r.dati), esito.ok == true {
            logAggiornamento = esito.log
        } else {
            aggiornando = false
            aggiornandoDa = nil
            avviso = L.l("L'aggiornamento non è partito. Il motore non ha risposto.", "The update did not start. The engine did not respond.")
        }
    }







    func autoAggiornaSeServe() async {

        if aggiornando, let da = aggiornandoDa, let e = esitoAggiornamento, !e.riuscito, e.quando > da {
            aggiornando = false
            aggiornandoDa = nil
        }
        if aggiornando, let da = aggiornandoDa, Date().timeIntervalSince(da) > scadenzaAggiornamento {

            aggiornando = false
            aggiornandoDa = nil
        }


        guard aggiornamentoDisponibile, !aggiornando, !modoIstantanea, aggiornamentoNonRiuscito == nil, versioneFissata == nil,
              momentoLibero else { return }
        await aggiornaApp()
    }



    var momentoLibero: Bool {
        Registratore.condiviso.stato == .fermo && foglio == nil && !lanciando && !apriAgenteInCorso
    }


    struct EsitoAggiornamento { let contenuto: String; let riuscito: Bool; let errore: String; let quando: Date }
    var esitoAggiornamento: EsitoAggiornamento? {

        guard !Store.bancoConStatoFinto else { return nil }
        let url = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("local.sbk.secondbrain/aggiornamento-esito.json")
        guard let d = try? Data(contentsOf: url),
              let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any] else { return nil }
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.dateFormat = "yyyy-MM-dd'T'HH:mm:ss"
        return EsitoAggiornamento(contenuto: j["contenuto"] as? String ?? "", riuscito: j["riuscito"] as? Bool ?? true,
                                  errore: j["errore"] as? String ?? "",
                                  quando: (j["quando"] as? String).flatMap { f.date(from: $0) } ?? .distantPast)
    }



    struct VersioneFissata { let versione: String; let contenuto: String }
    private var urlVersioneFissata: URL {
        FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("local.sbk.secondbrain/versione-fissata.json")
    }
    var versioneFissata: VersioneFissata? {

        guard !Store.bancoConStatoFinto, let d = try? Data(contentsOf: urlVersioneFissata),
              let j = try? JSONSerialization.jsonObject(with: d) as? [String: Any],
              let v = j["versione"] as? String, !v.isEmpty else { return nil }
        return VersioneFissata(versione: v, contenuto: j["contenuto"] as? String ?? "")
    }
    func togliVersioneFissata() {
        try? FileManager.default.removeItem(at: urlVersioneFissata)
    }


    var aggiornamentoNonRiuscito: String? {
        guard let attesa = stato?.impronta?.contenuto, !attesa.isEmpty, let e = esitoAggiornamento,
              !e.riuscito, e.contenuto == attesa else { return nil }
        return e.errore
    }


    var verifiche: Verifiche?
    var erroreVerifiche: String?

    var ultimaVerifica: CasoVerifica?


    var regole: Regole?
    var erroreRegole: String?
    var vistaRegole: VistaRegole = .fonti

    var regoleAperte: Set<String> = []

    var regolaVaiA: String?
    var soloDaSistemare = false


    var strumenti: Strumenti?
    var erroreStrumenti: String?


    var statoMac: StatoMac?
    var erroreStatoMac: String?


    let guidaPermessi = GuidaPermessi()
    var statoMacLettoAlle: Date?

    var vistaStatoMac: VistaStatoMac = .dashboard

    var memoriaSetteGiorni = false

    @ObservationIgnored var statoMacChiestoAlle: Date?
    @ObservationIgnored var statoMacFisso = false
    var drive: SchedaDriveDati?
    var erroreDrive: String?
    var soglie: [Soglia] = []



    @ObservationIgnored private var estensioni: [String: AnyObject] = [:]



    func estensione<T: AnyObject>(_ chiave: String, crea: () -> T) -> T {
        if let e = estensioni[chiave] as? T { return e }
        let e = crea()
        estensioni[chiave] = e
        return e
    }


    var posta: Posta?
    var errorePosta: String?
    var postaCasella: String?
    var postaCerca = ""
    var postaInCorso = false

    var contoPosta: ContoPosta?
    var contoInLettura = false

    var vistaPosta: VistaPosta = .dashboard


    var cose: Cose? { didSet { coseIndice = cose?.indice ?? [:]; coseGiro &+= 1; coseDispGiro &+= 1 } }

    @ObservationIgnored var coseGiro = 0

    var coseIndice: [String: VoceCosa] = [:]
    var erroreCose: String?
    var coseInLettura = false

    var coseDaRileggere = false
    var coseLetteAlle: Date?



    @ObservationIgnored var coseDispGiro = 0
    @ObservationIgnored var coseDispCache: (chiave: [Int], gruppi: [GruppoVisto])?

    @ObservationIgnored var voceLettaAlle: Date?
    var coseCerca = "" { didSet { coseDispGiro &+= 1; if oldValue != coseCerca { coseTenute = [] } } }

    var dettaglioCose = false
    var cosaAperta: String?

    var coseVista: String = UserDefaults.standard.string(forKey: "attivitaVista") ?? "urgenti" {
        didSet {
            coseDispGiro &+= 1
            UserDefaults.standard.set(coseVista, forKey: "attivitaVista")
            if oldValue != coseVista {

                if oldValue == "fatte" { coseFatteTutte = false }
                coseScelte = []
                coseFiltroAlVolo = [:]
                coseAppenaAggiunte = []
                coseTenute = []

                coseOrdine = Store.comparatori(schedaCose?.livelli ?? [])
                coseNuovaIn = [:]
            }
        }
    }

    var coseScelte: Set<String> = [] {
        didSet {
            guard oldValue != coseScelte else { return }
            if coseScelte.count == 1, let id = coseScelte.first, id != cosaAperta { cosaAperta = id; coseTitoloInModifica = false }
            if !coseScelte.isSubset(of: coseTenute) || coseScelte.isEmpty { coseTenute = [] }
        }
    }

    var coseOrdine: [OrdineCosa] = [] { didSet { coseDispGiro &+= 1 } }

    var coseFiltroAlVolo: [String: [String]] = [:] { didSet { coseDispGiro &+= 1 } }

    var coseGruppiChiusi: [String: Set<String>] = [:]

    var coseTenute: Set<String> = [] { didSet { coseDispGiro &+= 1 } }

    var coseFoto: FotoDisposizione? { didSet { coseDispGiro &+= 1 } }

    var coseAppenaAggiunte: [String] = [] { didSet { coseDispGiro &+= 1 } }


    var coseChiuseInAttesa: Set<String> = [] { didSet { coseDispGiro &+= 1 } }

    var coseChiuseGiro = 0

    var coseOccupate: Set<String> = []

    var coseEsito: EsitoRiga?

    var coseMese: String?

    var coseFuocoChiesto: FuocoCose?

    var coseCampoAttivo = false

    weak var coseUndo: UndoManager?

    var coseDataPer: [String]?

    var coseNuovaAreaPer: [String]?



    var coseConflitti: [ConflittoTesto] = []
    var coseConflitto: ConflittoTesto? {
        get { coseConflitti.first }
        set { if let n = newValue { coseConflitti.removeAll { $0.id == n.id && $0.campo == n.campo }; coseConflitti.insert(n, at: 0) }
              else if !coseConflitti.isEmpty { coseConflitti.removeFirst() } }
    }


    var coseLivelliVisti: [String: [OrdineVista]] = [:]

    var coseBozzeCommento: [String: String] = [:]

    var coseScrittiInCorso: [String: (id: String, campo: String, testo: String, era: String)] = [:]

    var coseEsitoImpostazioni: EsitoRiga?

    var schedaImpostazioni = Store.schedaGenerali
    static let schedaGenerali = "generali"
    static let schedaAvvisi = "avvisi"
    static let schedaAttivita = "attivita"
    static let schedaInspiration = "inspiration"
    static let schedaPermessi = "permessi"
    static let schedaAvanzate = "avanzate"




    var foglioImpostazioni: [String: String] = [:]



    var rigaImpostazioni: String?


    var impostazioniDaAprire = false


    @ObservationIgnored var riapriPrincipale: (() -> Void)?

    var coseOrdiniInVolo = 0


    var coseOrdiniDati = 0

    var coseFatteTutte = false

    var coseTempoPer: [String]?

    var coseDueRighe: Bool = UserDefaults.standard.bool(forKey: "attivitaDueRighe") {
        didSet { UserDefaults.standard.set(coseDueRighe, forKey: "attivitaDueRighe") }
    }

    var coseCassetto: Bool?

    var coseTitoloInModifica = false

    var voceAttivita: StatoVoce?
    var voceSegue = false
    var voceFinitePrima: Set<String> = []

    var voceChiuse: Set<String> = Set(UserDefaults.standard.stringArray(forKey: "attivitaVoceChiuse") ?? []) {
        didSet { UserDefaults.standard.set(Array(voceChiuse), forKey: "attivitaVoceChiuse") }
    }

    var voceFintaSecondi: Int?
    var voceFintaCaricata = false


    var voceNonMandati: [URL] = []

    var voceErroriDiFila = 0

    var coseNuovaIn: [String: String] = [:]

    var coseCodaGesti: Task<Void, Never>?


    var coseColonne: TableColumnCustomization<VoceCosa> = Store.colonneSalvate() {
        didSet { Store.salvaColonne(coseColonne) }
    }

    var coseColonneFoglio: TableColumnCustomization<VoceCosa> = Store.colonneSalvate(Store.chiaveColonneFoglio) {
        didSet { Store.salvaColonne(coseColonneFoglio, Store.chiaveColonneFoglio) }
    }


    var coseFoglioColonna = "task"
    var coseFoglioModifica: String?
    var coseFoglioBozza = ""

    var coseFoglioEra = ""

    var voceChiaviInVolo: [String: String] = [:]
    var coseFoglioRiquadro: String?


    var firme: Firme?
    var erroreFirme: String?
    var firmeInLettura = false

    var pagine: Pagine?
    var errorePagine: String?
    var pagineInLettura = false
    var paginaAperta: PaginaArtifact?
    var vistaPagine: VistaPagine = .data
    var cercaPagine = ""


    var paginaScelta: String?
    var nascondiProve = true
    var filtroPagine: String?
    var pagineNonRilette = false

    var anteprimeFatte = 0




    var inspiration: Inspiration? { didSet { inspirationGiro &+= 1 } }
    @ObservationIgnored var inspirationGiro = 0

    @ObservationIgnored var improntaBacheca: Int?
    var erroreInspiration: String?
    var inspirationInLettura = false
    var inspirationNonRiletta = false
    var schedaInspiration: String?



    var filtroInspiration: FiltroSpunti = Store.filtroInspirationRicordato() {


        didSet { if oldValue != filtroInspiration, !modoIstantanea { Store.ricordaFiltroInspiration(filtroInspiration) } }
    }

    var ordineInspiration: String {
        get { filtroInspiration.ordine }
        set {
            if newValue == "progetto" {
                filtroInspiration.ordine = FiltroSpunti.ordinePartenza
                filtroInspiration.gruppo = "progetto"
            } else {
                filtroInspiration.ordine = newValue
            }
        }
    }

    var pannelloFiltriInspiration: Bool = UserDefaults.standard.bool(forKey: Store.chiavePannelloFiltri) {
        didSet { if !modoIstantanea { UserDefaults.standard.set(pannelloFiltriInspiration, forKey: Store.chiavePannelloFiltri) } }
    }


    var filtriSalvatiInspiration: [FiltroConNome] = []

    var chiediNomeFiltroInspiration = false
    var cercaInspiration = ""
    var spuntoAperto: String? {
        didSet {

            if spuntoAperto == nil, let prima = oldValue { ultimoSpuntoChiuso = prima }

            if spuntoAperto != oldValue { guardaSpuntoAperto() }
        }
    }
    var ultimoSpuntoChiuso: String?
    var aParteAperta = false


    var faseInspiration: String? {
        get { filtroInspiration.passoScelto }
        set {
            let p = newValue.flatMap { $0.isEmpty || $0 == "tutti" ? nil : $0 }
            filtroInspiration.scelte[FiltroSpunti.passo] = p.map { [$0] }
        }
    }



    var vistaInspiration: String? = UserDefaults.standard.string(forKey: Store.chiaveVistaInspiration) {
        didSet { if !modoIstantanea { UserDefaults.standard.set(vistaInspiration, forKey: Store.chiaveVistaInspiration) } }
    }


    var erroreGesto: String?

    var paroleInViaggio: [String: ParoleInViaggio] = [:]

    var audiDaParte: [AudioDaParte] = []

    var lettureRiuscite = 0

    var riletturaInspiration: Rilettura?
    var riletturaInCorso = false


    var soglieInScrittura: Set<String> = []

    var sogliaInScrittura: String? { soglieInScrittura.first }
    @ObservationIgnored var codaSoglie: Task<Void, Never>?



    var rifiutiSoglie: [String: String] = [:]
    var erroreSoglia: RifiutoSoglia? {
        get { rifiutiSoglie.first.map { RifiutoSoglia(id: $0.key, testo: $0.value) } }
        set {
            if let newValue { rifiutiSoglie[newValue.id] = newValue.testo } else { rifiutiSoglie = [:] }
        }
    }

    func rifiutoSoglia(_ id: String) -> String? { rifiutiSoglie[id] }


    var paroleImpostazioni: [String: String] = [:]

    var rigaAccesa: String?

    var bancoAperti = false


    var datiDomanda: String?
    var datiRisultati: [RisultatoDati] = []
    var datiErrore: String?
    var datiSecondi: Int?
    var cercandoDati = false


    var stima: Stima?
    var stimaInCorso = false
    var erroreStima: String?


    var finestraAperta = true {

        didSet {
            if finestraAperta != oldValue {
                guardaSpuntoAperto()

                fermaORiprendiRiprova()
            }
        }
    }

    var modoIstantanea = false





    var gestiSpentiNelBanco: Bool { modoIstantanea && !Store.bancoConStatoFinto }

    var permessoAvvisi: Avvisi.Permesso = .nonDisponibile

    var mentreEriVia: [Run] = []

    @ObservationIgnored private var timer: Timer?

    @ObservationIgnored private(set) var coperta = false

    @ObservationIgnored private var pagineLetteAlle: Date?
    @ObservationIgnored private var registroVisto: Date?
    @ObservationIgnored private var osservatorePagine: Osservatore?
    @ObservationIgnored private var attesaPagine: DispatchWorkItem?
    @ObservationIgnored private var inspirationLettaAlle: Date?
    @ObservationIgnored private var fileInspirationVisto: Date?
    @ObservationIgnored private var osservatoreInspiration: Osservatore?
    @ObservationIgnored private var attesaInspiration: DispatchWorkItem?


    @ObservationIgnored private var osservatoreSpunto: Osservatore?
    @ObservationIgnored private var percorsiSpunto: [String] = []
    @ObservationIgnored private var attesaSpunto: DispatchWorkItem?
    @ObservationIgnored private var firmaSpunto = ""

    @ObservationIgnored private var firmaPercorsi: [String] = []


    @ObservationIgnored private var letturaInspiration: Task<Void, Never>?
    @ObservationIgnored private var letturaDopo: Task<Void, Never>?
    @ObservationIgnored private var lettureCominciate = 0
    @ObservationIgnored private var riprovaLettura: Task<Void, Never>?


    @ObservationIgnored private var recuperiDiFila = 0

    @ObservationIgnored private var riprovaFermata = false
    static let recuperiDiFilaMassimi = 2



    static let attesaAudioMassima: TimeInterval = 180
    @ObservationIgnored private var fotografo: Anteprime?
    @ObservationIgnored private let fotoInMemoria = NSCache<NSString, NSImage>()

    @ObservationIgnored var cartellaAnteprime: URL?
    @ObservationIgnored private var daRileggere = false

    @ObservationIgnored private var daRileggereFresco = false
    @ObservationIgnored private var osservatore: Osservatore?
    @ObservationIgnored private var coda: CodaFile?
    @ObservationIgnored private var attesaRun: DispatchWorkItem?
    @ObservationIgnored private var viviPrima: Set<String> = []
    @ObservationIgnored private var primaLettura = true


    @ObservationIgnored private var passiVisti: [String: Set<String>] = [:]
    @ObservationIgnored private var fasiViste: [String: Set<String>] = [:]
    @ObservationIgnored private var metaAvvisata: Set<String> = []
    @ObservationIgnored private var terminaleVivo = false

    @ObservationIgnored private var stimaAutomaticaPer: String?

    /// The repo folder the app runs the engine from. installa.py records it at install time (the "radice" setting and
    /// the SBRadice key of the app's Info.plist); "Choose the folder…" changes it.
    var radice: String {
        get { UserDefaults.standard.string(forKey: "radice") ?? Self.radiceTrovata }
        set { UserDefaults.standard.set(newValue, forKey: "radice") }
    }


    static let radiceTrovata = radiceDiPartenza()

    /// Where the repo is when nothing was saved yet: the folder installa.py wrote into the app bundle, then SB_RADICE,
    /// then the folders around the running binary and the working directory (`swift run` from tools/secondbrain/app),
    /// then a few usual clone places. The first one that holds the engine wins; with none, the first candidate, so the
    /// "Can't find SBK" page names a sensible path and offers to choose it.
    static func radiceDiPartenza() -> String {
        let casa = NSHomeDirectory()
        var candidate: [String] = []
        if let r = Bundle.main.object(forInfoDictionaryKey: "SBRadice") as? String, !r.isEmpty { candidate.append(r) }
        if let r = ProcessInfo.processInfo.environment["SB_RADICE"], !r.isEmpty { candidate.append(r) }
        for partenza in [Bundle.main.executablePath, FileManager.default.currentDirectoryPath].compactMap({ $0 }) {
            var u = URL(fileURLWithPath: partenza).standardizedFileURL
            for _ in 0..<8 {
                candidate.append(u.path)
                let su = u.deletingLastPathComponent()
                if su.path == u.path { break }
                u = su
            }
        }
        let solite = NomeApp.cartelleDelRepo.map { casa + "/" + $0 }
        candidate += solite
        return candidate.first { haIlMotore($0) }
            ?? (Bundle.main.object(forInfoDictionaryKey: "SBRadice") as? String) ?? solite.first ?? casa
    }



    nonisolated static func haIlMotore(_ radice: String) -> Bool {
        FileManager.default.fileExists(atPath: radice + "/tools/secondbrain/sb-motore.py")
    }

    var motore: Motore { Motore(radice: radice) }




    func avvia() {

        NSApp.dockTile.badgeLabel = nil
        guard timer == nil else { return }


        if !modoIstantanea && Store.mandaNotificaAvviso == nil {
            Store.mandaNotificaAvviso = { voce in await Store.mandaAvvisoDelRegistro(voce) }
        }

        if !modoIstantanea {
            Sorvegliante.sezione = { [weak self] in self?.sezione.rawValue ?? "?" }
            Sorvegliante.condiviso.avvia()
        }





        let partenza = sezione
        let primo = Task { @MainActor in
            await self.caricaCopie()
            async let stato: Void = self.aggiorna()
            switch partenza {
            case .cose: await self.caricaCose()
            case .pagine: await self.caricaPagine(rileggi: true)
            case .inspiration where !self.modoIstantanea: await self.caricaInspiration(motivo: L.l("avvio dell'app", "app start"))
            case .progetti: await ProgettiDati.condiviso.carica(self)
            default: break
            }
            await stato
        }
        Task { @MainActor in
            await primo.value

            if partenza != .pagine { Task { await self.caricaPagine(rileggi: true) } }

            if partenza != .cose { Task { await self.caricaCose() } }


            if partenza != .inspiration, !self.modoIstantanea {
                Task { await self.caricaInspiration(motivo: L.l("avvio dell'app", "app start")) }
            }



            if !self.modoIstantanea { Task { if self.guidaPermessi.risposta == nil { await self.caricaPermessiGuida() } } }


            if !self.modoIstantanea { Task { await PrimoAvvio.condiviso.controllaAllAvvio(self) } }
        }



        ProgettiDati.condiviso.avvia(self, dopo: primo)
        let t = Timer(timeInterval: 20, repeats: true) { [weak self] _ in
            Task { @MainActor in
                guard let self, !self.coperta else { return }

                guard !self.soloPerIControlli else { return }
                await self.aggiorna()
                await self.rileggiCoseSeServe()
            }
        }
        t.tolerance = 2
        RunLoop.main.add(t, forMode: .common)
        timer = t

        NotificationCenter.default.addObserver(forName: NSApplication.willTerminateNotification, object: nil,
                                               queue: .main) { [weak self] _ in
            MainActor.assumeIsolated {
                self?.registrazioneAllaChiusura()

                self?.salvaScrittiAllaChiusura()
            }
        }
        NotificationCenter.default.addObserver(forName: NSWindow.didChangeOcclusionStateNotification, object: nil,
                                               queue: .main) { [weak self] nota in
            guard let finestra = nota.object as? NSWindow else { return }
            let visibile = finestra.occlusionState.contains(.visible)
            Task { @MainActor in
                guard let self else { return }
                let eraCoperta = self.coperta
                self.coperta = !visibile

                Sorvegliante.condiviso.attivo(visibile)

                if eraCoperta && visibile {

                    Task { await ProgettiDati.condiviso.rileggiSeVecchia(self) }
                    await self.aggiorna()
                }
            }
        }
    }

    func fermaTimer() {
        timer?.invalidate()
        timer = nil
        fermaOrologioControlli()
        fermaOrologioRipartenza()
    }






    nonisolated static func inAltraLingua(_ r: Motore.Risposta) -> Bool {
        guard let lingua = r.lingua else { return false }
        return lingua != L.corrente
    }




    func linguaCambiata() async {
        guard !modoIstantanea else { return }
        async let stato: Void = aggiorna()
        switch sezione {
        case .cose: await caricaCose()

        case .progetti: await ProgettiDati.condiviso.carica(self, dopoUnGesto: true)
        case .strumenti: await caricaStrumenti()
        case .posta:
            await caricaPosta()
            await caricaContoPosta()
        case .firme: await caricaFirme()
        case .pagine: await caricaPagine()
        case .inspiration: await caricaInspiration()
        case .plaud:
            await AudioStore.condiviso.carica(self, forza: true)
            await PlaudStore.condiviso.carica(self, forza: true)
        default: break
        }
        await stato
    }



    func aggiorna(fresco: Bool = false) async {
        guard motore.esiste else {
            cartellaMancante = true
            return
        }
        cartellaMancante = false
        if leggendo {


            daRileggere = true
            daRileggereFresco = daRileggereFresco || fresco
            return
        }
        leggendo = true
        defer {
            leggendo = false
            if daRileggere {
                daRileggere = false
                let fresca = daRileggereFresco
                daRileggereFresco = false
                Task { await self.aggiorna(fresco: fresca) }
            }
        }
        let r = await motore.chiedi(fresco ? ["stato", "--fresco"] : ["stato"])

        if Store.inAltraLingua(r) {
            daRileggere = true
            return
        }

        let dati = r.dati
        let letto = await Lentezza.fuori { () -> Result<Stato, Error> in
            let inizio = ContinuousClock.now
            defer { Lentezza.riga("decodifica stato ms=\(Lentezza.ms(da: inizio)) byte=\(dati.count) principale=no") }
            return Result { try Stato.leggi(dati) }
        }
        do {
            let nuovo = try letto.get()
            notaFiniti(nuovo)
            notaAvanzamenti(nuovo)
            stimaSeServe(nuovo)
            if let v = nuovo.vocabolario { Vocabolario.voci = v }
            stato = nuovo


            statoNuovoAvvisi(nuovo)
            orologioControlli(nuovo)

            orologioRipartenza(nuovo)

            if let s = nuovo.stima, (stima?.quando ?? "") < s.quando { stima = s }
            lettoAlle = Date()
            daCache = false
            errore = nil
            dettaglioErrore = nil


            if !modoIstantanea, !Store.senzaCache {
                Store.scriviCacheDietro(dati, fileCache, lingua: r.lingua)
            }
            seguiSeServe()

            if sezione == .pagine { faiAnteprime() }
            await autoAggiornaSeServe()  // auto-update, both on its own and while in use
        } catch {
            errore = L.l("Non riesco a leggere lo stato.", "I can't read the state.")
            let coda = r.errori.split(separator: "\n").suffix(6).joined(separator: "\n")
            dettaglioErrore = r.scaduto ? L.l("Il motore non ha risposto entro un minuto.", "The engine did not respond within a minute.") :
                (coda.isEmpty ? "\(error)" : coda)
        }
    }

    private var fileCacheBase: URL {
        let base = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("local.sbk.secondbrain", isDirectory: true)
        try? FileManager.default.createDirectory(at: base, withIntermediateDirectories: true)
        return base
    }
    private var fileCache: URL { fileCacheBase.appendingPathComponent("ultimo-stato.json") }
    private var fileCachePosta: URL { fileCacheBase.appendingPathComponent("ultima-posta.json") }
    private var fileCacheConto: URL { fileCacheBase.appendingPathComponent("ultimo-conto-posta.json") }
    private var fileCacheFirme: URL { fileCacheBase.appendingPathComponent("ultime-firme.json") }
    var fileCacheCose: URL { fileCacheBase.appendingPathComponent("ultime-cose.json") }


    static var senzaCache = false




    nonisolated static let bancoConStatoFinto: Bool = {
        let a = CommandLine.arguments
        return a.contains("--istantanea") && a.contains("--stato")
    }()





    nonisolated(unsafe) static var adessoDelBanco: Date?
    nonisolated static var adesso: Date { adessoDelBanco ?? Date() }




    nonisolated(unsafe) private static var impronteCache: [String: Int] = [:]
    nonisolated private static let lucchettoCache = NSLock()




    nonisolated private static let codaCache = DispatchQueue(label: "local.sbk.secondbrain.copie", qos: .utility)


    nonisolated static func scriviCacheDietro(_ dati: Data, _ url: URL, lingua: String? = nil) {
        let lingua = lingua ?? L.corrente
        codaCache.async { scriviCache(dati, url, lingua: lingua) }
    }




    nonisolated static func scriviCache(_ dati: Data, _ url: URL, lingua: String? = nil) {
        let lingua = lingua ?? L.corrente


        var h = Hasher()
        dati.withUnsafeBytes { h.combine(bytes: $0) }

        h.combine(lingua)
        let impronta = h.finalize()
        lucchettoCache.lock()
        let uguale = impronteCache[url.path] == impronta
        lucchettoCache.unlock()
        if uguale, FileManager.default.fileExists(atPath: url.path) { return }
        guard (try? dati.write(to: url, options: .atomic)) != nil else { return }
        scriviLingua(accantoA: url, lingua)
        lucchettoCache.lock()
        impronteCache[url.path] = impronta
        lucchettoCache.unlock()
    }






    nonisolated static func fileDellaLingua(_ url: URL) -> URL { url.appendingPathExtension(L.chiave) }



    nonisolated static func scriviLingua(accantoA url: URL, _ lingua: String) {
        let f = fileDellaLingua(url)
        if (try? Data(lingua.utf8).write(to: f, options: .atomic)) == nil { try? FileManager.default.removeItem(at: f) }
    }




    nonisolated static func copiaInLingua(_ url: URL, _ lingua: String) -> Bool {
        guard let d = try? Data(contentsOf: fileDellaLingua(url)) else { return true }
        return String(decoding: d, as: UTF8.self) == lingua
    }

    private var fileCachePagine: URL { fileCacheBase.appendingPathComponent("ultime-pagine.json") }
    private var fileCacheInspiration: URL { fileCacheBase.appendingPathComponent("ultima-inspiration.json") }




    private struct CopieSalvate {
        var stato: Stato?
        var posta: Posta?
        var conto: ContoPosta?
        var firme: Firme?
        var cose: Cose?
        var pagine: Pagine?
        var pagineAlle: Date?
        var inspiration: Inspiration?
        var inspirationAlle: Date?
        var improntaBacheca: Int?
    }

    private func caricaCopie() async {
        let f = (stato: fileCache, posta: fileCachePosta, conto: fileCacheConto, firme: fileCacheFirme, cose: fileCacheCose,
                 pagine: fileCachePagine, inspiration: fileCacheInspiration)

        let lingua = L.corrente
        let c = await Lentezza.fuori { () -> CopieSalvate in
            let inizio = ContinuousClock.now
            func leggi(_ u: URL) -> Data? { Store.copiaInLingua(u, lingua) ? try? Data(contentsOf: u) : nil }
            func quando(_ u: URL) -> Date? { (try? FileManager.default.attributesOfItem(atPath: u.path))?[.modificationDate] as? Date }
            var c = CopieSalvate()
            var byte = 0
            if let d = leggi(f.stato) { byte += d.count; c.stato = try? Stato.leggi(d) }
            if let d = leggi(f.posta) { byte += d.count; c.posta = try? JSONDecoder().decode(Posta.self, from: d) }
            if let d = leggi(f.conto) { byte += d.count; c.conto = try? JSONDecoder().decode(ContoPosta.self, from: d) }
            if let d = leggi(f.firme) { byte += d.count; c.firme = try? JSONDecoder().decode(Firme.self, from: d) }
            if let d = leggi(f.cose) { byte += d.count; c.cose = (try? JSONDecoder().decode(Cose.self, from: d)).flatMap { $0.ok ? $0 : nil } }
            if let d = leggi(f.pagine), let p = try? JSONDecoder().decode(Pagine.self, from: d) {
                byte += d.count
                c.pagine = p
                c.pagineAlle = quando(f.pagine)
            }
            if let d = leggi(f.inspiration), let i = try? JSONDecoder().decode(Inspiration.self, from: d) {
                byte += d.count
                c.inspiration = i
                c.inspirationAlle = quando(f.inspiration)
                c.improntaBacheca = Lentezza.impronta(d)
            }
            Lentezza.riga("decodifica copie ms=\(Lentezza.ms(da: inizio)) byte=\(byte) principale=no")
            return c
        }


        if stato == nil, let vecchio = c.stato {
            if let v = vecchio.vocabolario { Vocabolario.voci = v }
            stato = vecchio
            stima = vecchio.stima
            daCache = true
            lettoAlle = Quando.data(vecchio.generato)
            viviPrima = Set((vecchio.runs + (vecchio.scarichi_soli ?? [])).filter(\.vivo).map(\.run_id))
        }



        if posta == nil, let p = c.posta { posta = p }
        if contoPosta == nil, let p = c.conto { contoPosta = p }


        if firme == nil, let x = c.firme { firme = x }

        if cose == nil, let x = c.cose { cose = x }

        if pagine == nil, let x = c.pagine {
            pagine = x

            pagineLetteAlle = c.pagineAlle
        }

        if inspiration == nil, let x = c.inspiration {
            inspiration = x
            improntaBacheca = c.improntaBacheca
            inspirationLettaAlle = c.inspirationAlle
        }
    }



    private func notaFiniti(_ nuovo: Stato) {
        let tutti = nuovo.runs + (nuovo.scarichi_soli ?? [])
        let vivi = Set(tutti.filter(\.vivo).map(\.run_id))
        if primaLettura {
            primaLettura = false
            let ultima = UserDefaults.standard.string(forKey: "ultimaApertura") ?? ""
            mentreEriVia = nuovo.runs.filter { !$0.vivo && ($0.fine ?? "") > ultima && !ultima.isEmpty }
            UserDefaults.standard.set(Quando.adesso(), forKey: "ultimaApertura")
        } else {
            for r in tutti where viviPrima.contains(r.run_id) && !vivi.contains(r.run_id) {
                fermoRichiesto.remove(r.run_id)
                runFinito(r)
            }
            UserDefaults.standard.set(Quando.adesso(), forKey: "ultimaApertura")
        }
        viviPrima = vivi
    }

    private func runFinito(_ r: Run) {
        Task {
            let consegnata = await Avvisi.fine(r)


            if !finestraAperta && runVivo == nil && scarichiVivi.isEmpty {

                if controlliAccesi { return }
                if consegnata {
                    NSApp.terminate(nil)
                } else {
                    fermaTimer()
                }
            }
        }
    }






    private func notaAvanzamenti(_ nuovo: Stato) {
        if let r = nuovo.run_app, let av = r.avanzamento {

            notaAvanzamento(chiave: r.run_id, nome: r.nomeAVista(comeLaTesta: true, altrimenti: L.l("Il run", "The run")), av: av)
        }
        let vivo = nuovo.da_fuori.attivo
        if vivo, let g = nuovo.da_fuori.giro {
            notaAvanzamento(chiave: "terminale", nome: L.l("Il full run del terminale", "The terminal full run"), av: g)
        }
        if terminaleVivo && !vivo {
            passiVisti["terminale"] = nil
            fasiViste["terminale"] = nil
            metaAvvisata.remove("terminale")
            Task { await Avvisi.fineTerminale(nuovo.ultimo_full_run) }
        }
        terminaleVivo = vivo
    }

    func notaAvanzamento(chiave: String, nome: String, av: Avanzamento) {
        guard !modoIstantanea else { return }
        let dentro = av.dentro?.first?.passi ?? []
        let chiuso = { (p: PassoRun) in LetturaRun.chiusi.contains(p.stato) && p.stato != "interrotto" }
        var chiusi: [String: PassoRun] = [:]
        for p in av.passi where chiuso(p) {
            chiusi[p.id] = p
        }
        for p in dentro where chiuso(p) {
            chiusi["dentro:\(p.id)"] = p
        }


        var perFase: [String: [PassoRun]] = [:]
        for p in av.passi + dentro {
            if let f = p.fase { perFase[f, default: []].append(p) }
        }
        let fasiChiuse = Set(perFase.filter { _, passi in passi.allSatisfy(chiuso) }.keys)

        let frazione = av.previsione?.frazione_tempo ?? 0
        guard let visti = passiVisti[chiave] else {
            passiVisti[chiave] = Set(chiusi.keys)
            fasiViste[chiave] = fasiChiuse
            if frazione >= 0.5 { metaAvvisata.insert(chiave) }
            return
        }
        let nuovi = chiusi.keys.filter { !visti.contains($0) }.sorted().compactMap { chiusi[$0] }
        passiVisti[chiave] = visti.union(chiusi.keys)
        let falliti = nuovi.filter { $0.stato == "fallito" }
        if !falliti.isEmpty {
            Task { await Avvisi.nonRiusciti(falliti, nome: nome, av: av, chiave: chiave) }
        }
        let viste = fasiViste[chiave] ?? []
        fasiViste[chiave] = viste.union(fasiChiuse)


        let piuFasi = perFase.count > 1 || (!perFase.isEmpty && (av.passi + dentro).contains { $0.fase == nil })
        let ordine = stato?.fasi.map(\.id) ?? perFase.keys.sorted()
        for id in ordine where piuFasi && fasiChiuse.contains(id) && !viste.contains(id) && id != stato?.fasi.last?.id {
            let nomeFase = stato?.fasi.first { $0.id == id }?.nome ?? id
            let passi = perFase[id] ?? []
            Task { await Avvisi.fase(nomeFase, id: id, passi: passi, nome: nome, av: av, chiave: chiave) }
        }
        if frazione >= 0.5, !metaAvvisata.contains(chiave) {
            metaAvvisata.insert(chiave)
            Task { await Avvisi.meta(nome: nome, av: av, chiave: chiave) }
        }
    }





    private func stimaSeServe(_ nuovo: Stato) {
        guard !modoIstantanea, !stimaInCorso, !nuovo.da_fuori.attivo, nuovo.run_app == nil else { return }
        guard let m = nuovo.memoria, let pressione = m.pressione_pct, pressione < m.ok else { return }
        let fineUltimo = ([nuovo.ultimo_full_run?.fine] + nuovo.runs.map(\.fine)).compactMap { $0 }.max() ?? ""
        guard Self.stimaVecchia(stima?.quando, fineUltimo: fineUltimo) else { return }


        let per = fineUltimo
        guard stimaAutomaticaPer != per else { return }
        stimaAutomaticaPer = per
        Task { await preparaStima() }
    }


    private static func stimaVecchia(_ quando: String?, fineUltimo: String) -> Bool {
        let q = quando ?? ""
        return q.isEmpty || (!fineUltimo.isEmpty && q < fineUltimo)
    }



    var stimaDaRifare: Bool {
        let fineUltimo = ([stato?.ultimo_full_run?.fine] + (stato?.runs ?? []).map(\.fine)).compactMap { $0 }.max() ?? ""
        return Self.stimaVecchia(stima?.quando, fineUltimo: fineUltimo)
    }



    func caricaStrumenti() async {
        let r = await motore.chiedi(["strumenti"])

        if r.rifiutataNelBanco { return }

        if Store.inAltraLingua(r) { return }
        if let nuovi = try? JSONDecoder().decode(Strumenti.self, from: r.dati), nuovi.ok {
            strumenti = nuovi
            erroreStrumenti = nil
        } else if strumenti == nil {
            erroreStrumenti = r.scaduto ? L.l("Il motore non ha risposto entro un minuto.", "The engine did not respond within a minute.") : L.l("Gli strumenti non si leggono. Il motore non ha risposto come doveva.", "The tools can't be read. The engine did not respond as it should.")
        }
    }



    func caricaPosta() async {
        let r = await motore.chiedi(["posta"])

        if r.rifiutataNelBanco { return }

        if Store.inAltraLingua(r) { return }
        if let nuova = try? JSONDecoder().decode(Posta.self, from: r.dati), nuova.ok {
            posta = nuova
            errorePosta = nil
            if !modoIstantanea, !Store.senzaCache { Store.scriviCache(r.dati, fileCachePosta, lingua: r.lingua) }
        } else if posta == nil {
            errorePosta = r.scaduto ? L.l("Il motore non ha risposto entro un minuto.", "The engine did not respond within a minute.") : L.l("La posta non si legge. Il motore non ha risposto come doveva.", "The mail can't be read. The engine did not respond as it should.")
        } else {

            avviso = L.l("La posta non si è riletta. Quello che vedi è com'era prima dell'ultimo cambio.", "The mail was not re-read. What you see is how it was before the last change.")
        }
    }

    func spostaMittente(_ m: MittentePosta, verso categoria: String, perche: String) async {
        postaInCorso = true
        let r = await motore.chiedi(["posta-sposta", m.casella, m.mittente, categoria, "--perche", perche])
        let esito = try? JSONDecoder().decode(EsitoPosta.self, from: r.dati)
        if let esito, esito.ok { notizia = esito.frase } else { avviso = esito?.frase ?? L.l("Lo spostamento non è riuscito.", "The move did not succeed.") }
        await caricaPosta()
        postaInCorso = false
    }


    func applicaPosta() async {
        postaInCorso = true
        let r = await motore.chiedi(["posta-applica"], scadenza: 600)
        let esito = try? JSONDecoder().decode(EsitoPosta.self, from: r.dati)
        if let esito, esito.ok { notizia = esito.frase } else { avviso = esito?.frase ?? L.l("Le regole non sono arrivate su Gmail. Il motore non ha risposto come doveva.", "The rules did not reach Gmail. The engine did not respond as it should.") }
        await caricaPosta()
        postaInCorso = false
    }


    func caricaContoPosta(rileggi: Bool = false) async {
        contoInLettura = true
        let r = await motore.chiedi(["posta-conto"] + (rileggi ? ["--rileggi"] : []), scadenza: 180)


        if r.rifiutataNelBanco {
            contoInLettura = false
            return
        }

        if Store.inAltraLingua(r) {
            contoInLettura = false
            return
        }
        if let nuovo = try? JSONDecoder().decode(ContoPosta.self, from: r.dati), nuovo.ok {
            contoPosta = nuovo
            if !modoIstantanea, !Store.senzaCache { Store.scriviCache(r.dati, fileCacheConto, lingua: r.lingua) }
        } else {
            avviso = posta?.t("conto_non_letto") ?? L.l("La posta in arrivo non si è letta.", "The inbox was not read.")
        }
        contoInLettura = false
    }

    func confermaNuovo(_ n: NuovoMittente, verso categoria: String, perche: String) async {
        postaInCorso = true
        let r = await motore.chiedi(["posta-nuovo", n.casella, n.mittente, categoria, "--perche", perche])
        let esito = try? JSONDecoder().decode(EsitoPosta.self, from: r.dati)
        if let esito, esito.ok { notizia = esito.frase } else { avviso = esito?.frase ?? L.l("Lo spostamento non è riuscito.", "The move did not succeed.") }
        await caricaPosta()
        await caricaContoPosta()
        postaInCorso = false
    }



    func caricaFirme(rileggi: Bool = false) async {
        firmeInLettura = true
        let r = await motore.chiedi(["firme"] + (rileggi ? ["--rileggi"] : []), scadenza: 180)

        if r.rifiutataNelBanco {
            firmeInLettura = false
            return
        }

        if Store.inAltraLingua(r) {
            firmeInLettura = false
            return
        }
        if let nuove = try? JSONDecoder().decode(Firme.self, from: r.dati), nuove.ok {
            firme = nuove
            erroreFirme = nil
            if !modoIstantanea, !Store.senzaCache { Store.scriviCache(r.dati, fileCacheFirme, lingua: r.lingua) }
        } else if firme == nil {
            erroreFirme = r.scaduto ? L.l("DocuSign e la posta non hanno risposto entro tre minuti.", "DocuSign and the mail did not respond within three minutes.") : L.l("I contratti non si leggono. Il motore non ha risposto come doveva.", "The contracts can't be read. The engine did not respond as it should.")
        } else {
            avviso = L.l("I contratti non si sono riletti. Quello che vedi è com'era prima.", "The contracts were not re-read. What you see is how it was before.")
        }
        firmeInLettura = false
    }

    func escludiFirma(_ c: ContrattoFirma, perche: String) async {
        let r = await motore.chiedi(["firme-escludi", c.id, c.titolo, "--perche", perche])
        let esito = try? JSONDecoder().decode(EsitoPosta.self, from: r.dati)
        if let esito, esito.ok { notizia = esito.frase } else { avviso = esito?.frase ?? L.l("Il contratto non è uscito dalla lista.", "The contract did not leave the list.") }
        await caricaFirme()
    }

    func riammettiFirma(_ id: String) async {
        let r = await motore.chiedi(["firme-riammetti", id])
        let esito = try? JSONDecoder().decode(EsitoPosta.self, from: r.dati)
        if let esito, esito.ok { notizia = esito.frase } else { avviso = esito?.frase ?? L.l("Il contratto non è tornato in lista.", "The contract did not return to the list.") }
        await caricaFirme()
    }






    func caricaPagine(rileggi: Bool = false) async {
        pagineInLettura = true
        let r = await motore.chiedi(["pagine"] + (rileggi ? ["--rileggi"] : []), scadenza: 60)

        if r.rifiutataNelBanco {
            pagineInLettura = false
            return
        }

        if Store.inAltraLingua(r) {
            pagineInLettura = false
            return
        }
        if let nuove = try? JSONDecoder().decode(Pagine.self, from: r.dati), nuove.ok {
            pagine = nuove
            errorePagine = nil
            pagineNonRilette = false
            pagineLetteAlle = Date()
            registroVisto = Self.dataFile(nuove.registro)
            if !modoIstantanea, !Store.senzaCache { Store.scriviCache(r.dati, fileCachePagine, lingua: r.lingua) }

            if let aperta = paginaAperta { paginaAperta = nuove.pagine.first { $0.id == aperta.id } ?? aperta }
            guardaRegistro(nuove)
        } else if pagine == nil {
            errorePagine = L.l("Le pagine non si leggono. Il motore non ha risposto come doveva.", "The pages can't be read. The engine did not respond as it should.")
        } else {

            pagineNonRilette = true
        }
        pagineInLettura = false
    }



    var oraPagine: String? { pagineLetteAlle.map { Quando.ora24($0) } }




    private func caricaCacheInspiration() {

        if inspiration == nil, Store.copiaInLingua(fileCacheInspiration, L.corrente), let dati = try? Data(contentsOf: fileCacheInspiration),
           let vecchia = try? JSONDecoder().decode(Inspiration.self, from: dati) {
            inspiration = vecchia
            inspirationLettaAlle = (try? FileManager.default.attributesOfItem(atPath: fileCacheInspiration.path))?[.modificationDate] as? Date
        }
    }









    func caricaInspiration(motivo: String = "a richiesta", recupero: Bool = false) async {
        if let corrente = letturaInspiration {
            let dopo: Task<Void, Never>
            if let gia = letturaDopo {
                dopo = gia
            } else {
                dopo = Task { @MainActor [weak self] in
                    await corrente.value
                    guard let self else { return }
                    self.letturaDopo = nil
                    await self.leggiUnaVolta(motivo: "\(motivo), in coda", recupero: recupero)
                }
                letturaDopo = dopo
            }
            await dopo.value
            return
        }
        await leggiUnaVolta(motivo: motivo, recupero: recupero)
    }



    private func leggiUnaVolta(motivo: String, recupero: Bool) async {
        let t = Task { @MainActor [weak self] in
            guard let self else { return }
            await self.leggiInspiration(motivo: motivo, recupero: recupero)
        }
        letturaInspiration = t
        await t.value
        if letturaInspiration == t, letturaDopo == nil { letturaInspiration = nil }
    }

    private func leggiInspiration(motivo: String, recupero: Bool) async {
        inspirationInLettura = true
        lettureCominciate += 1
        let numero = lettureCominciate


        let percorsiFoto = percorsiSpunto
        let firmaFoto = percorsiFoto.isEmpty ? "" : await Task.detached { Store.firmaCartelle(percorsiFoto) }.value
        let via = Date()
        let r = await motore.chiedi(["inspiration"], scadenza: 60)
        if modoIstantanea {
            do { _ = try JSONDecoder().decode(Inspiration.self, from: r.dati) } catch {
                FileHandle.standardError.write("decodifica inspiration: \(error)\n".data(using: .utf8)!)
            }

            Store.misuraBacheca(r.dati)
        }


        if Store.inAltraLingua(r) {
            inspirationInLettura = false
            return
        }


        let dati = r.dati
        let impronta = await Lentezza.fuori { Lentezza.impronta(dati) }
        let uguale = impronta == improntaBacheca && inspiration != nil
        let letta: Inspiration?
        if uguale {
            letta = inspiration
            Lentezza.riga("salto bacheca_uguale byte=\(dati.count)")
        } else {
            letta = await Lentezza.fuori { Lentezza.decodifica(Inspiration.self, dati, "inspiration") }
        }
        if let nuova = letta, nuova.ok {
            if !uguale {
                inspiration = nuova
                improntaBacheca = impronta
            }


            if let v = vistaInspiration, nuova.testa?.righeTesta?.contains(where: { $0.vista == v }) != true {
                vistaInspiration = nil
            }


            potaFiltroInspiration()
            erroreInspiration = nil
            inspirationNonRiletta = false
            inspirationLettaAlle = Date()
            fileInspirationVisto = Self.dataFile(nuova.file)

            if !uguale, !modoIstantanea, !Store.senzaCache { Store.scriviCacheDietro(dati, fileCacheInspiration, lingua: r.lingua) }
            lettureRiuscite += 1










            var restano: [String: ParoleInViaggio] = [:]
            for (k, var p) in paroleInViaggio {
                if !p.inAttesa, p.dopoLettura < numero, !p.confermato, p.audio, !p.file.isEmpty, !p.mostrate(nuova) {
                    p.inAttesa = true
                }
                if p.inAttesa, !p.mostrate(nuova) {
                    if Date().timeIntervalSince(p.partito) < Store.attesaAudioMassima {
                        restano[k] = p
                    } else {
                        audiDaParte.append(AudioDaParte(voce: p.voce, file: p.file,
                                                        frase: nuova.testi["audio_non_preso"] ?? "",
                                                        secondi: p.secondi, quando: p.quando))
                    }
                } else if !p.inAttesa, p.dopoLettura >= numero {
                    restano[k] = p
                }
            }
            paroleInViaggio = restano

            if !audiDaParte.isEmpty { potaAudiDaParte(nuova) }
            guardaInspiration(nuova)




            let fine = chiudiRecupero(recupero)
            firmaSpunto = fine && !percorsiFoto.isEmpty
                ? await Task.detached { Store.firmaCartelle(percorsiFoto) }.value : firmaFoto
            firmaPercorsi = percorsiFoto
            guardaSpuntoAperto(dopoLettura: !fine)
            registraLetturaInspiration(motivo, via, esito: "ok, \(r.dati.count) byte")
        } else if inspiration == nil {
            // Inspiration off (no inspiration.archive_dir): the engine answers ok false with the reason.
            let spenta = try? JSONDecoder().decode(Rilettura.self, from: r.dati)
            erroreInspiration = (spenta?.ok == false ? spenta?.messaggio : nil)
                ?? L.l("Gli spunti non si leggono. Il motore non ha risposto come doveva.", "The ideas can't be read. The engine did not respond as it should.")
            registraLetturaInspiration(motivo, via, esito: r.scaduto ? L.l("motore scaduto", "engine timed out") : L.l("risposta non letta", "response not read"))
            riprovaSeServe()
            controllaDopoLetturaFallita(recupero, firmaFoto, percorsiFoto)
        } else {
            inspirationNonRiletta = true
            registraLetturaInspiration(motivo, via, esito: r.scaduto ? L.l("motore scaduto", "engine timed out") : L.l("risposta non letta", "response not read"))
            riprovaSeServe()
            controllaDopoLetturaFallita(recupero, firmaFoto, percorsiFoto)
        }
        inspirationInLettura = false
    }



    private func chiudiRecupero(_ recupero: Bool) -> Bool {
        recuperiDiFila = recupero ? recuperiDiFila + 1 : 0
        return recupero && recuperiDiFila > Store.recuperiDiFilaMassimi
    }




    private func controllaDopoLetturaFallita(_ recupero: Bool, _ foto: String, _ percorsi: [String]) {
        guard !chiudiRecupero(recupero), !percorsi.isEmpty, percorsi == percorsiSpunto else { return }
        cambiatoSpuntoAperto(recupero: true, contro: foto)
    }





    private func riprovaSeServe() {
        guard !modoIstantanea, !paroleInViaggio.isEmpty, riprovaLettura == nil else { return }
        guard riprovaVisibile else {
            riprovaFermata = true
            return
        }
        riprovaLettura = Task { @MainActor [weak self] in
            try? await Task.sleep(for: .seconds(5))
            guard let self, !Task.isCancelled else { return }
            self.riprovaLettura = nil
            guard !self.paroleInViaggio.isEmpty else { return }
            guard self.riprovaVisibile else {
                self.riprovaFermata = true
                return
            }
            await self.caricaInspiration(motivo: L.l("riprovo a leggere dopo un gesto", "reading again after a gesture"))
        }
    }


    private var riprovaVisibile: Bool { sezione == .inspiration && finestraAperta }



    private func fermaORiprendiRiprova() {
        if riprovaVisibile {
            guard riprovaFermata else { return }
            riprovaFermata = false
            riprovaSeServe()
        } else if let r = riprovaLettura {
            r.cancel()
            riprovaLettura = nil
            riprovaFermata = true
        }
    }


    private func potaAudiDaParte(_ i: Inspiration) {
        let voci = i.voci + i.a_parte
        audiDaParte.removeAll { a in
            let nome = URL(fileURLWithPath: a.file).lastPathComponent
            guard let L = voci.first(where: { $0.id == a.voce })?.lavorazione else { return false }
            return L.vociFila.contains { !($0.audio?.file ?? "").isEmpty && URL(fileURLWithPath: $0.audio?.file ?? "").lastPathComponent == nome }
        }
    }




    private func registraLetturaInspiration(_ motivo: String, _ via: Date, esito: String) {
        guard !modoIstantanea, let cartella = inspiration?.cartella else { return }
        let ms = Int(Date().timeIntervalSince(via) * 1000)
        let riga = "\(Registratore.iso(Date())) bacheca riletta (\(motivo)), \(ms) ms, \(esito)\n"
        Registratore.appendi(riga, a: URL(fileURLWithPath: cartella).deletingLastPathComponent().appendingPathComponent("registro-app.log"))
    }



    func apriInspiration() async {
        let fresca = inspirationLettaAlle.map { inspiration != nil && Date().timeIntervalSince($0) < 300 } ?? false
        if !fresca { await caricaInspiration(motivo: L.l("apertura della sezione", "section opened")) }

        await leggiFiltriSalvatiInspiration()
    }

    var oraInspiration: String? { inspirationLettaAlle.map { Quando.ora24($0) } }



    func apriSpunto(_ id: String) {
        ricerca = ""
        sezione = .inspiration
        spuntoAperto = id
    }





    func apriImpostazioniInspiration() {
        apriImpostazioni(sezione: Store.schedaInspiration)
    }







    nonisolated static let sezioniConRighe: Set<String> = ["avvisi", "run", "fonti", "mac", "avanzate"]

    func apriImpostazioni(sezione: String, foglio: String? = nil, riga: String? = nil) {
        schedaImpostazioni = sezione
        if let foglio {
            if sezione == Store.schedaAttivita { Store.sezioneImpostazioni = foglio } else { foglioImpostazioni[sezione] = foglio }
        }


        rigaImpostazioni = Store.sezioniConRighe.contains(sezione) ? riga : nil
        guard !modoIstantanea else { return }
        impostazioniDaAprire = true
        NotificationCenter.default.post(name: .apriImpostazioniAttivita,
                                        object: sezione == Store.schedaAttivita ? foglio : nil)
        if !finestraAperta { riapriPrincipale?() }
    }





    func azioneInspiration(_ argomenti: [String]) async -> String? {
        await azioneInspirationEsito(argomenti).frase
    }


    func azioneInspirationEsito(_ argomenti: [String]) async -> (frase: String?, esito: EsitoAzione?) {
        let partito = Date()
        let r = await motore.chiedi(["inspiration"] + argomenti, scadenza: 150)
        let esito = try? JSONDecoder().decode(EsitoAzione.self, from: r.dati)







        let titolo = parolaInspiration("errore_titolo", L.l("Non è andata", "It didn't work"))


        let fraseScaduto = parolaInspiration("motore_scaduto", L.l("Il motore non ha risposto in tempo. Riprova", "The engine did not respond in time. Try again"))
        let senzaEsito = nonSoSeAndata ?? (r.scaduto
            ? "\(titolo). \(fraseScaduto)"
            : L.l("\(titolo). Il motore non ha risposto come doveva.", "\(titolo). The engine did not respond as it should."))
        if esito?.ok != false, var p = ParoleInViaggio(argomenti, quando: partito) {
            p.dopoLettura = lettureCominciate

            p.confermato = esito?.ok == true
            if esito == nil { p.frase = senzaEsito }
            paroleInViaggio[p.voce] = p
        } else if esito?.ok == false, !(esito?.audio_in_attesa ?? "").isEmpty,
                  var p = ParoleInViaggio(argomenti, quando: partito) {


            p.dopoLettura = lettureCominciate
            p.inAttesa = true
            paroleInViaggio[p.voce] = p
        }


        let gesto = argomenti.first ?? ""
        await caricaInspiration(motivo: L.l("dopo il gesto \(gesto)", "after the gesture \(gesto)"))
        guard let esito else { return (senzaEsito, nil) }
        if esito.ok {
            if let frase = esito.messaggio?.trimmingCharacters(in: .whitespacesAndNewlines), !frase.isEmpty {
                notizia = frase


                notiziaTask = esito.taskInAttivita.map { NotiziaTask(frase: frase, id: $0) }
            }
            return (nil, esito)
        }
        return (esito.messaggio ?? parolaInspiration("errore_titolo", L.l("Non è andata", "It didn't work")), esito)
    }

    private func parolaInspiration(_ chiave: String, _ altrimenti: String) -> String {
        inspiration?.testi[chiave] ?? altrimenti
    }



    private var nonSoSeAndata: String? {
        inspiration?.testi["non_so_se_andata"].flatMap { $0.isEmpty ? nil : $0 }
    }



    func notiziaDaIstantanea() {
        let env = ProcessInfo.processInfo.environment
        guard modoIstantanea, let frase = env["SB_NOTIZIA"], !frase.isEmpty else { return }
        notizia = frase
        notiziaTask = env["SB_NOTIZIA_TASK"].flatMap { $0.isEmpty ? nil : NotiziaTask(frase: frase, id: $0) }
    }





    func rileggiInspiration() async {
        guard !riletturaInCorso else { return }
        riletturaInCorso = true
        let r = await motore.chiedi(["inspiration", "rileggi"], scadenza: 180)
        let esito = try? JSONDecoder().decode(Rilettura.self, from: r.dati)
        await caricaInspiration(motivo: L.l("dopo Rileggi adesso", "after Re-read now"))
        if let esito {
            riletturaInspiration = esito
        } else if let frase = nonSoSeAndata {

            riletturaInspiration = Rilettura(ok: false, messaggio: frase, frase: nil, dettaglio: nil)
        } else {
            let titolo = parolaInspiration("errore_titolo", L.l("Non è andata", "It didn't work"))
            let perche = r.scaduto
                ? parolaInspiration("motore_scaduto", L.l("Il motore non ha risposto in tempo. Riprova", "The engine did not respond in time. Try again"))
                : L.l("Il motore non ha risposto come doveva.", "The engine did not respond as it should.")
            riletturaInspiration = Rilettura(ok: false, messaggio: "\(titolo). \(perche)", frase: nil, dettaglio: nil)
        }
        riletturaInCorso = false
    }




    func mandaRegistrazione(_ r: Registrazione) async -> String? {

        if r.perAttivita { return await mandaDettato(r) }
        let partito = Registratore.iso(Date())
        let (errore, esito) = await azioneInspirationEsito(r.argomenti)



        if esito?.ok == false, let f = esito?.audio_da_parte, !f.isEmpty {
            audiDaParte.append(AudioDaParte(voce: r.voce, file: f, frase: errore ?? "", secondi: r.secondi, quando: partito))
        }
        Registratore.condiviso.inviata(errore)


        if esito?.ok == false, !(esito?.audio_in_attesa ?? "").isEmpty { return nil }
        if let errore { erroreGesto = errore }
        return errore
    }



    func fermaEMandaRegistrazione(_ motivo: String) {
        let reg = Registratore.condiviso
        guard reg.stato == .registra else { return }

        guard reg.voce != Registrazione.attivita else { return }
        reg.registra(L.l("\(motivo) con il microfono acceso: fermo e mando", "\(motivo) with the microphone on: stopping and sending"))
        guard let r = reg.ferma() else { return }
        Task { @MainActor in _ = await self.mandaRegistrazione(r) }
    }



    private func registrazioneAllaChiusura() {
        let reg = Registratore.condiviso
        guard reg.stato == .registra else { return }
        reg.registra(L.l("app chiusa con il microfono acceso: fermo e mando", "app closed with the microphone on: stopping and sending"))
        guard let r = reg.ferma() else { return }

        let risposta = motore.chiediSubito(r.perAttivita ? ["cose"] + r.argomentiAttivita : ["inspiration"] + r.argomenti,
                                           scadenza: 8)
        if r.perAttivita {


            let esito = try? JSONDecoder().decode(EsitoVoce.self, from: risposta.dati)
            if esito?.ok == true { Store.segnaDettatoMandato(r.file) }
            reg.inviata(esito?.ok == true ? nil : (esito?.errore ?? (risposta.scaduto ? L.l("il motore non ha risposto in tempo", "the engine did not respond in time") : L.l("il motore non ha risposto", "the engine did not respond"))))
            return
        }
        let esito = try? JSONDecoder().decode(EsitoAzione.self, from: risposta.dati)
        reg.inviata(esito?.ok == true ? nil : (esito?.messaggio ?? (risposta.scaduto ? L.l("il motore non ha risposto in tempo", "the engine did not respond in time") : L.l("il motore non ha risposto", "the engine did not respond"))))
    }





    func seguiInspiration() async {
        var giri = 0


        var uguali = 0
        var attesa = 0

        var ultima = -1
        while !Task.isCancelled {
            try? await Task.sleep(for: .seconds(15))

            guard !Task.isCancelled, sezione == .inspiration, !modoIstantanea, !coperta, let i = inspiration else { continue }
            giri += 1
            attesa += 1

            if inspirationGiro != ultima { uguali = 0 }
            ultima = inspirationGiro



            let lavora = i.voci.contains { $0.lavorazione?.lavoroInCorso?.siMuove == true }

            let attende = paroleInViaggio.values.contains(where: \.inAttesa)
            if lavora || attende { uguali = 0 }
            let passo = min(8, 1 << min(3, uguali / 20))
            if attesa < passo { continue }
            attesa = 0
            let vive = attende || i.voci.contains { v in
                guard let L = v.lavorazione else { return false }
                return L.sessione.aperta || (L.lavoro.avviato && L.lavoro.ritorno == nil)
                    || L.domande.contains { $0.in_trascrizione } || L.perche.correzione_in_trascrizione
                    || L.comprensione?.aperta == true || L.rilettura?.aperta == true

                    || L.lavoroInCorso?.siMuove == true || ["lavora", "ti_aspetta"].contains(L.agenteSpunto?.stato ?? "")
            }
            if vive {
                let prima = inspirationGiro
                await caricaInspiration(motivo: L.l("giro dei 15 secondi", "15-second round"))
                uguali = inspirationGiro == prima ? uguali + 1 : 0
                ultima = inspirationGiro
            } else if giri % 40 == 0, i.ritmo?.acceso == true, (i.da_capire_visti ?? 0) > 0 {
                await caricaInspiration(motivo: L.l("controllo dei dieci minuti", "ten-minute check"))
            }
        }
    }

    private func guardaInspiration(_ i: Inspiration) {
        guard !modoIstantanea, osservatoreInspiration == nil, let cartella = i.cartella else { return }
        osservatoreInspiration = Osservatore(percorsi: [cartella]) { [weak self] in self?.cambiataInspiration() }
    }











    func guardaSpuntoAperto(dopoLettura: Bool = false) {
        guard !modoIstantanea else { return }
        let voce = spuntoAperto.flatMap { id in ((inspiration?.voci ?? []) + (inspiration?.a_parte ?? [])).first { $0.id == id } }
        guard sezione == .inspiration, finestraAperta, let cartella = voce?.lavorazione?.cartella, !cartella.isEmpty else {
            attesaSpunto?.cancel()
            attesaSpunto = nil
            osservatoreSpunto = nil
            percorsiSpunto = []
            return
        }
        let fm = FileManager.default
        let percorsi = [cartella, cartella + "/rilettura"].filter { fm.fileExists(atPath: $0) }
        let riacceso = percorsi != percorsiSpunto
        if riacceso {
            percorsiSpunto = percorsi
            osservatoreSpunto = Osservatore(percorsi: percorsi) { [weak self] in self?.cambiatoSpuntoAperto() }
        }



        let stesse = !firmaPercorsi.isEmpty && percorsi.first == firmaPercorsi.first
        if dopoLettura || (riacceso && stesse) { cambiatoSpuntoAperto(recupero: dopoLettura) }
    }





    private func cambiatoSpuntoAperto(recupero: Bool = false, contro: String? = nil) {
        attesaSpunto?.cancel()
        let lavoro = DispatchWorkItem { [weak self] in
            Task { @MainActor in
                guard let self, !self.percorsiSpunto.isEmpty else { return }


                guard self.letturaInspiration == nil else { return }
                let percorsi = self.percorsiSpunto

                let firma = await Task.detached { Store.firmaCartelle(percorsi) }.value
                guard percorsi == self.percorsiSpunto, firma != (contro ?? self.firmaSpunto),
                      self.letturaInspiration == nil else { return }
                await self.caricaInspiration(motivo: recupero ? L.l("lo spunto aperto è cambiato mentre leggevo", "the open idea changed while reading")
                                                              : L.l("lo spunto aperto è cambiato", "the open idea changed"), recupero: recupero)
            }
        }
        attesaSpunto = lavoro
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.0, execute: lavoro)
    }


    nonisolated static func firmaCartelle(_ percorsi: [String]) -> String {
        let fm = FileManager.default
        return percorsi.map { p in
            let nomi = ((try? fm.contentsOfDirectory(atPath: p)) ?? []).filter { !$0.hasSuffix(".log") }.sorted()
            return nomi.map { n -> String in
                let d = (try? fm.attributesOfItem(atPath: p + "/" + n))?[.modificationDate] as? Date
                return "\(n)@\(d?.timeIntervalSince1970 ?? 0)"
            }.joined(separator: "|")
        }.joined(separator: "#")
    }

    private func cambiataInspiration() {
        attesaInspiration?.cancel()
        let lavoro = DispatchWorkItem { [weak self] in
            Task { @MainActor in
                guard let self, Self.dataFile(self.inspiration?.file) != self.fileInspirationVisto else { return }
                await self.caricaInspiration(motivo: L.l("l'esportazione è cambiata", "the export changed"))
            }
        }
        attesaInspiration = lavoro
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.0, execute: lavoro)
    }


    func apriScelta(_ id: String?) {
        paginaAperta = id.flatMap { id in pagine?.pagine.first { $0.id == id } }
    }


    func apriVersione(_ id: String) {
        if let v = pagine?.pagine.first(where: { $0.id == id }) { paginaAperta = v }
    }





    var haFasce: Bool {
        aggiornando || avviso != nil || notizia != nil
    }


    func anteprima(_ p: PaginaArtifact) -> NSImage? {
        _ = anteprimeFatte
        guard let c = p.copia else { return nil }
        let copia = URL(fileURLWithPath: c)
        let file = Anteprime.file(per: copia, in: cartellaAnteprime)
        let fm = FileManager.default
        let dataFoto = (try? fm.attributesOfItem(atPath: file.path))?[.modificationDate] as? Date
        let dataCopia = (try? fm.attributesOfItem(atPath: c))?[.modificationDate] as? Date
        if let dataFoto, dataCopia.map({ dataFoto >= $0 }) ?? true {
            let chiave = "\(file.path)|\(dataFoto.timeIntervalSince1970)" as NSString
            if let img = fotoInMemoria.object(forKey: chiave) { return img }
            if let img = NSImage(contentsOf: file) {
                fotoInMemoria.setObject(img, forKey: chiave)
                return img
            }
        }
        if !modoIstantanea || cartellaAnteprime != nil {
            (fotografo ?? nuovoFotografo()).chiedi(copia)
            DispatchQueue.main.async { [weak self] in self?.faiAnteprime() }
        }
        return nil
    }

    private func nuovoFotografo() -> Anteprime {
        let a = Anteprime()
        a.cartella = cartellaAnteprime
        a.dopo = { [weak self] _, riuscita in
            guard let self else { return }
            if riuscita { self.anteprimeFatte += 1 }
            self.faiAnteprime()
        }
        fotografo = a
        return a
    }



    func faiAnteprime(forza: Bool = false) {
        let pressione = stato?.memoria?.pressione_pct ?? 100
        let tranquillo = runVivo == nil && stato?.da_fuori.attivo != true && pressione < (stato?.memoria?.ok ?? 50)
        fotografo?.prossima(permesso: forza || (sezione == .pagine && !coperta && tranquillo))
    }



    func apriPagine() async {
        if let letto = pagineLetteAlle, pagine != nil, Date().timeIntervalSince(letto) < 300 { return }
        await caricaPagine()
    }



    private func guardaRegistro(_ p: Pagine) {
        guard !modoIstantanea, osservatorePagine == nil, let cartella = p.cartella else { return }
        osservatorePagine = Osservatore(percorsi: [cartella]) { [weak self] in self?.cambiataLaCartellaPagine() }
    }

    private func cambiataLaCartellaPagine() {
        attesaPagine?.cancel()
        let lavoro = DispatchWorkItem { [weak self] in
            Task { @MainActor in
                guard let self else { return }

                guard Self.dataFile(self.pagine?.registro) != self.registroVisto else { return }
                await self.caricaPagine()
            }
        }
        attesaPagine = lavoro
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.0, execute: lavoro)
    }

    private static func dataFile(_ percorso: String?) -> Date? {
        guard let percorso else { return nil }
        return (try? FileManager.default.attributesOfItem(atPath: percorso))?[.modificationDate] as? Date
    }

    func caricaDrive() async {
        let r = await motore.chiedi(["drive"])
        if let nuova = try? JSONDecoder().decode(SchedaDriveDati.self, from: r.dati), nuova.ok {
            drive = nuova
            soglie = soglie.filter { $0.sezione != "drive" } + nuova.soglie
            erroreDrive = nil
        } else if drive == nil {
            erroreDrive = r.scaduto ? L.l("Il motore non ha risposto entro un minuto.", "The engine did not respond within a minute.") : L.l("La scheda di Drive non si legge.", "The Drive card can't be read.")
        }
    }

    func aggiornaPermesso() async {
        guard !modoIstantanea else { return }
        permessoAvvisi = await Avvisi.permesso()
    }


    func permettiAvvisi() async {
        await Avvisi.chiediPermesso()
        await aggiornaPermesso()
    }

    func caricaSoglie() async {
        let r = await motore.chiedi(["impostazioni"])
        if let esito = try? JSONDecoder().decode(EsitoSoglie.self, from: r.dati), esito.ok, let s = esito.soglie {
            soglie = s
        }
    }




    func imposta(_ s: Soglia, _ valore: ValoreSoglia) async {
        guard !modoIstantanea, !soglieInScrittura.contains(s.id) else { return }
        soglieInScrittura.insert(s.id)
        defer { soglieInScrittura.remove(s.id) }
        let prima = codaSoglie
        let giro = Task { @MainActor [weak self] in
            await prima?.value
            await self?.scriviSoglia(s, valore)
        }
        codaSoglie = giro
        await giro.value
    }

    private func scriviSoglia(_ s: Soglia, _ valore: ValoreSoglia) async {





        if paroleImpostazioni.isEmpty { await caricaSoglieTutte() }
        let chi = paroleImpostazioni.isEmpty ? [] : ["--da", "owner"]
        let r = await motore.chiedi(["imposta"] + chi + [s.sezione, s.chiave, valore.testo])
        let esito = try? JSONDecoder().decode(EsitoSoglie.self, from: r.dati)
        if let nuove = esito?.soglie { soglie = nuove }


        if (try? JSONDecoder().decode(EsitoSoglieTutte.self, from: r.dati))?.soglie_tutte != nil {
            leggiSoglieTutte(r.dati)
        } else if !soglieTutte.isEmpty {
            await caricaSoglieTutte()
        }
        if esito?.ok == true {

            rifiutiSoglie[s.id] = nil
            if s.sezione == "drive" { await caricaDrive() }
        } else {
            rifiutiSoglie[s.id] = esito?.errore ?? L.l("La soglia non è stata scritta. Il motore non ha risposto.", "The threshold was not written. The engine did not respond.")
        }
    }



    var runVivo: Run? { stato?.run_app }



    private func seguiSeServe() {
        guard let r = runVivo else {
            if runSeguito != nil {
                osservatore?.ferma()
                osservatore = nil
                runSeguito = nil
                avanzamento = nil
            }
            return
        }
        avanzamento = r.avanzamento
        rigaRun = r.riga
        comandiRun = r.comandi
        guard runSeguito != r.run_id else { return }
        runSeguito = r.run_id
        var percorsi = [r.log]
        if let c = r.cartella {
            percorsi += [c, c + "/esiti.tsv", c + "/log"]
        }
        osservatore = Osservatore(percorsi: percorsi) { [weak self] in self?.cambiatoIlRun() }
        apriLog(percorso: r.log)
    }

    private func cambiatoIlRun() {
        if let coda, coda.leggi() { righeLog = coda.righe }
        guard attesaRun == nil else { return }
        let lavoro = DispatchWorkItem { [weak self] in
            Task { @MainActor in
                guard let self else { return }
                self.attesaRun = nil
                await self.aggiornaRun()
            }
        }
        attesaRun = lavoro
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.5, execute: lavoro)
    }

    func caricaPassi(_ id: String) async {
        guard passiFiniti[id] == nil else { return }
        let r = await motore.chiedi(["run", id])
        guard let esito = try? JSONDecoder().decode(Esito.self, from: r.dati), esito.ok == true,
              let av = esito.avanzamento else { return }
        passiFiniti[id] = av
    }

    private func aggiornaRun() async {
        guard let id = runSeguito else { return }
        let r = await motore.chiedi(["run", id])
        guard let esito = try? JSONDecoder().decode(Esito.self, from: r.dati), esito.ok == true else { return }
        esitoDelRun(esito, id: id)
        if esito.run?.vivo == false {

            await aggiorna()
        }
    }




    func esitoDelRun(_ esito: Esito, id: String) {
        avanzamento = esito.avanzamento
        rigaRun = esito.riga
        comandiRun = esito.comandi ?? comandiRun
        consegnaNotificheDelRun(esito.notifiche)
        if let av = esito.avanzamento {


            let vivo = stato?.run_app.flatMap { $0.run_id == id ? $0 : nil } ?? esito.run ?? stato?.run_app
            notaAvanzamento(chiave: id, nome: vivo?.nomeAVista(comeLaTesta: true, altrimenti: L.l("Il run", "The run")) ?? L.l("Il run", "The run"), av: av)
        }
    }



    func apriLog(percorso: String) {
        percorsoLog = percorso
        let c = CodaFile(percorso: percorso)
        c.leggi()
        coda = c
        righeLog = c.righe
        if runSeguito == nil {
            osservatore?.ferma()
            osservatore = Osservatore(percorsi: [percorso]) { [weak self] in
                guard let self, let coda = self.coda, coda.leggi() else { return }
                self.righeLog = coda.righe
            }
        }
    }


    func registroDi(_ r: Run, passo: String? = nil) -> String {
        if let passo, let c = r.cartella, FileManager.default.fileExists(atPath: c + "/log/\(passo).log") {
            return c + "/log/\(passo).log"
        }
        return r.log
    }



    var occupato: Bool { lanciando || !(stato?.azioni.possibile ?? false) || daCache }




    func lancia(tipo: String, arg: String = "", consentiSpesa: Bool = false, spesa: [String]? = nil) async {
        guard !lanciando else { return }
        lanciando = true
        defer { lanciando = false }
        avviso = nil
        await Avvisi.chiediPermesso()
        var args = ["lancia", tipo]
        if !arg.isEmpty { args.append(arg) }
        if consentiSpesa { args.append("--consenti-spesa") }
        if let spesa { args += ["--spesa", spesa.joined(separator: ",")] }
        let r = await motore.chiedi(args)
        guard let esito = try? JSONDecoder().decode(Esito.self, from: r.dati) else {
            avviso = L.l("Il run non è partito. Il motore non ha risposto.", "The run did not start. The engine did not respond.")
            return
        }
        if esito.ok == true {

            await aggiorna()
        } else {
            avviso = L.l("Il run non è partito. ", "The run did not start. ") + (esito.errore ?? "")
        }
    }

    func ferma(_ run: Run) async {
        let r = await motore.chiedi(["ferma", run.run_id])
        if let esito = try? JSONDecoder().decode(Esito.self, from: r.dati) {
            if esito.ok == true {
                fermoRichiesto.insert(run.run_id)
            } else {
                avviso = esito.errore
            }
        }
        await aggiorna()
    }




    func pulisciLock() async {
        struct Esito: Decodable { let ok: Bool?; let tolti: Int?; let perche: String? }
        let r = await motore.chiedi(["pulisci-lock"])
        guard let e = try? JSONDecoder().decode(Esito.self, from: r.dati) else {
            avviso = L.l("I blocchi non si sono tolti. Il motore non ha risposto.", "The locks were not removed. The engine did not respond.")
            return
        }
        if e.ok == true {
            let n = e.tolti ?? 0
            notizia = n == 0 ? L.l("Non c'erano blocchi rimasti da togliere.", "There were no leftover locks to remove.") : (n == 1 ? L.l("Tolto un blocco rimasto.", "Removed one leftover lock.") : L.l("Tolti \(n) blocchi rimasti.", "Removed \(n) leftover locks."))
        } else {
            avviso = e.perche ?? L.l("I blocchi non si sono tolti.", "The locks were not removed.")
        }
        await aggiorna()
    }


    func apriConsensoDocuSign() async {
        struct Esito: Decodable { let ok: Bool?; let url: String?; let perche: String? }
        let r = await motore.chiedi(["consenso-docusign"])
        if let e = try? JSONDecoder().decode(Esito.self, from: r.dati), e.ok == true,
           let s = e.url, let url = URL(string: s), url.scheme == "https" {
            NSWorkspace.shared.open(url)
        } else {
            avviso = L.l("La pagina del consenso di DocuSign non si apre. ", "The DocuSign consent page does not open. ") + ((try? JSONDecoder().decode(Esito.self, from: r.dati))?.perche ?? "")
        }
    }


    func apriApp(_ nome: String) {
        guard !nome.isEmpty, nome.allSatisfy({ $0.isLetter || $0.isNumber || $0 == " " }) else { return }
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/open")
        p.arguments = ["-a", nome]
        do { try p.run() } catch { avviso = L.l("\(nome) non si apre da qui. Aprila dal Launchpad.", "\(nome) does not open from here. Open it from Launchpad.") }
    }



    static func dettaglio(_ d: Diagnosi) -> String {

        var righe = ["\(NomeApp.sigla()) · \(d.stadio ?? d.passo ?? d.sorgente ?? "") · \(d.id)", "\(d.causa) \(d.rimedio)"]
        if let riga = d.riga, !riga.isEmpty { righe.append(L.l("Riga: \(riga)", "Line: \(riga)")) }
        if let log = d.log { righe.append("Log: \(log)" + (d.rc.map { L.l(" (uscita \($0))", " (exit \($0))") } ?? "")) }
        if let nota = d.nota, !nota.isEmpty { righe.append(L.l("Nota: \(nota)", "Note: \(nota)")) }
        return righe.joined(separator: "\n")
    }







    func apriAgente(testo: String) async {
        guard !apriAgenteInCorso, !modoIstantanea else { return }
        apriAgenteInCorso = true
        defer { apriAgenteInCorso = false }
        struct Esito: Decodable {
            let ok: Bool?
            let frase: String?
            let perche: String?
            let appunti: Bool?
            let testo: String?
        }
        let r = await motore.chiedi(["agente", testo])
        guard let e = try? JSONDecoder().decode(Esito.self, from: r.dati) else {

            avviso = L.l("Non so se l'agente è partito. Guarda \(NomeTerminale.sopra) prima di riprovare.", "I don't know if the agent started. Check \(NomeTerminale.sopra) before trying again.")
            return
        }
        if e.ok == true {
            avviso = nil
            notizia = e.frase ?? L.l("Ho aperto l'agente \(NomeTerminale.sopra) col dettaglio, parte da solo.", "I opened the agent \(NomeTerminale.sopra) with the detail, it starts on its own.")
            return
        }
        if e.appunti == true, let t = e.testo, !t.isEmpty {
            NSPasteboard.general.clearContents()
            NSPasteboard.general.setString(t, forType: .string)
        }
        avviso = e.perche ?? L.l("Non so se l'agente è partito. Guarda \(NomeTerminale.sopra) prima di riprovare.", "I don't know if the agent started. Check \(NomeTerminale.sopra) before trying again.")
    }

    func apriAgente(_ d: Diagnosi) async {
        await apriAgente(testo: Store.dettaglio(d))
    }




    var scarichiVivi: [Run] { stato?.scarichi_soli?.filter(\.vivo) ?? [] }



    func fermo(_ azione: Azione) -> String? {
        switch azione.tipo {
        case "da_sola":
            if lanciando { return L.l("Sta partendo.", "Starting.") }
            guard let d = stato?.da_sola?[azione.arg ?? ""] else { return L.l("Controllo cosa gira, un momento.", "Checking what's running, one moment.") }
            return d.possibile ? nil : d.perche
        case "l0", "modo", "full", "full_completa", "stadio":
            guard occupato else { return nil }
            return daCache ? L.l("Controllo cosa gira, un momento.", "Checking what's running, one moment.") : (stato?.azioni.perche ?? L.l("Gira già un run.", "A run is already going."))
        case "pulisci_lock":
            return runVivo != nil || stato?.da_fuori.attivo == true ? L.l("Gira un run, i suoi blocchi sono vivi e non si toccano.", "A run is going, its locks are live and not touched.") : nil
        case "copia_per_claude":

            return apriAgenteInCorso ? L.l("Sto aprendo l'agente \(NomeTerminale.sopra).", "Opening the agent \(NomeTerminale.sopra).") : nil
        case "riprendi":
            guard let r = stato?.ripresa else { return L.l("Non c'è un full run da riprendere.", "There is no full run to resume.") }
            if !r.possibile { return r.perche }
            return occupato ? (daCache ? L.l("Controllo cosa gira, un momento.", "Checking what's running, one moment.") : (stato?.azioni.perche ?? L.l("Gira già un run.", "A run is already going."))) : nil
        default:
            return nil
        }
    }

    func scaricaDaSola(_ sid: String) async {
        guard !lanciando else { return }
        lanciando = true
        defer { lanciando = false }
        avviso = nil
        await Avvisi.chiediPermesso()
        let r = await motore.chiedi(["scarica-fonte", sid])
        guard let esito = try? JSONDecoder().decode(Esito.self, from: r.dati) else {
            avviso = L.l("Lo scarico non è partito. Il motore non ha risposto.", "The download did not start. The engine did not respond.")
            return
        }
        if esito.ok != true { avviso = L.l("Lo scarico non è partito. ", "The download did not start. ") + (esito.errore ?? "") }
        await aggiorna()
    }


    func trascriviMemo() async {
        guard !lanciando else { return }
        lanciando = true
        defer { lanciando = false }
        avviso = nil
        await Avvisi.chiediPermesso()
        let r = await motore.chiedi(["trascrivi-memo"])
        guard let esito = try? JSONDecoder().decode(Esito.self, from: r.dati) else {
            avviso = L.l("La trascrizione non è partita. Il motore non ha risposto.", "The transcription did not start. The engine did not respond.")
            return
        }
        if esito.ok != true { avviso = L.l("La trascrizione non è partita. ", "The transcription did not start. ") + (esito.errore ?? "") }
        await aggiorna()
    }

    func fermaScarico(_ s: Run) async {
        let r = await motore.chiedi(["ferma-fonte", s.run_id])
        if let esito = try? JSONDecoder().decode(Esito.self, from: r.dati) {
            if esito.ok == true { fermoRichiesto.insert(s.run_id) } else { avviso = esito.errore }
        }
        await aggiorna()
    }


    func righeScarico(_ s: Run, n: Int = 40) async -> [String] {
        struct Righe: Decodable { let righe: [String]? }
        let r = await motore.chiedi(["log", s.run_id, "--righe", "\(n)"])
        return (try? JSONDecoder().decode(Righe.self, from: r.dati))?.righe ?? []
    }




    func pausa(_ run: Run) async {
        let r = await motore.chiedi(["pausa", run.run_id])
        if let esito = try? JSONDecoder().decode(Esito.self, from: r.dati), esito.ok != true {
            avviso = esito.errore
        }
        await aggiornaRun()
        await aggiorna()
    }

    func continua(_ run: Run) async {
        let r = await motore.chiedi(["continua", run.run_id])
        if let esito = try? JSONDecoder().decode(Esito.self, from: r.dati), esito.ok != true {
            avviso = esito.errore
        }
        await aggiornaRun()
        await aggiorna()
    }


    func rifaiStadio(_ s: Stadio) async {
        await lancia(tipo: "stadio", arg: s.id, consentiSpesa: s.pagato, spesa: s.pagato ? [s.id] : nil)
    }


    func riprendi(_ ripresa: Ripresa) async {
        await lancia(tipo: "riprendi", arg: ripresa.cartella, consentiSpesa: ripresa.spende)
    }




    func caricaVerifiche() async {
        let r = await motore.chiedi(["verifiche"])
        if let nuove = try? JSONDecoder().decode(Verifiche.self, from: r.dati), nuove.ok {
            verifiche = nuove
            erroreVerifiche = nil
        } else if verifiche == nil {
            erroreVerifiche = r.scaduto ? L.l("Il motore non ha risposto entro un minuto.", "The engine did not respond within a minute.") : L.l("I contatti da verificare non si leggono.", "The contacts to verify can't be read.")
        }
    }


    func rispondi(_ caso: CasoVerifica, esito: String, email: String? = nil) async {
        let emails = email.map { [$0] } ?? caso.candidati.map(\.email)
        let r = await motore.chiedi(["verifica", caso.fonte, caso.chiave, esito] + emails)
        guard r.codice == 0 else {
            avviso = L.l("La risposta non si è salvata. Il motore non ha risposto come doveva.", "The answer was not saved. The engine did not respond as it should.")
            return
        }
        ultimaVerifica = caso
        if var v = verifiche {
            v.casi.removeAll { $0.id == caso.id }
            v.totale = max(0, v.totale - 1)
            verifiche = v

            if v.casi.count < 20, v.totale > v.casi.count { await caricaVerifiche() }
        }
        notizia = L.l("Segnato. Vale dal prossimo giro dell'unione dei contatti.", "Marked. It takes effect from the next contact-merge cycle.")
    }

    func annullaUltimaVerifica() async {
        let r = await motore.chiedi(["verifica-annulla"])
        guard r.codice == 0 else {
            avviso = L.l("Non sono riuscito ad annullare l'ultima risposta.", "I could not undo the last answer.")
            return
        }
        ultimaVerifica = nil
        await caricaVerifiche()
        notizia = L.l("Ultima risposta annullata, il contatto è di nuovo in lista.", "Last answer undone, the contact is back in the list.")
    }



    func caricaRegole() async {
        let r = await motore.chiedi(["regole"])
        if let nuove = try? JSONDecoder().decode(Regole.self, from: r.dati), nuove.ok == true {
            regole = nuove
            erroreRegole = nil
        } else if regole == nil {
            erroreRegole = r.scaduto ? L.l("Il motore non ha risposto entro un minuto.", "The engine did not respond within a minute.") : L.l("Le regole non si leggono. Il motore non ha risposto come doveva.", "The rules can't be read. The engine did not respond as it should.")
        }
    }



    func cercaNeiDati(_ domanda: String) async {
        let q = domanda.trimmingCharacters(in: .whitespaces)
        guard !q.isEmpty, !cercandoDati else { return }
        cercandoDati = true
        defer { cercandoDati = false }
        datiErrore = nil
        let r = await motore.chiedi(["cerca", q], scadenza: 300)
        let esito = try? JSONDecoder().decode(EsitoCerca.self, from: r.dati)
        datiDomanda = q
        datiRisultati = esito?.risultati ?? []
        datiSecondi = esito?.secondi
        if esito?.ok != true {
            datiErrore = esito?.errore ?? (r.scaduto ? L.l("La ricerca non ha risposto in tempo.", "The search did not respond in time.") : L.l("La ricerca non è riuscita.", "The search failed."))
        }
    }


    func apriRegola(_ chiave: String, vista: VistaRegole) {
        ricerca = ""
        vistaRegole = vista
        soloDaSistemare = false
        regoleAperte.insert(chiave)
        vaiA(.regole)
        regolaVaiA = nil

        DispatchQueue.main.async { self.regolaVaiA = chiave }
    }

    func pulisci(_ run: Run) async {
        _ = await motore.chiedi(["pulisci", run.run_id])
        await aggiorna()
    }


    func preparaStima() async {
        erroreStima = nil
        let ultima = await motore.chiedi(["stima", "--ultima"])
        if let e = try? JSONDecoder().decode(EsitoStima.self, from: ultima.dati) { stima = e.stima }
        guard !(stato?.da_fuori.attivo ?? false), runVivo == nil else {
            erroreStima = L.l("Gira già la pipeline, la stima si ricalcola quando finisce.", "The pipeline is already running, the estimate recalculates when it finishes.")
            return
        }
        stimaInCorso = true
        defer { stimaInCorso = false }
        let r = await motore.chiedi(["stima"], scadenza: 30 * 60)
        if let e = try? JSONDecoder().decode(EsitoStima.self, from: r.dati) {
            if e.ok == true, let s = e.stima {
                stima = s
            } else {
                erroreStima = e.errore ?? L.l("La stima non è arrivata.", "The estimate did not arrive.")
            }
        } else {
            erroreStima = r.scaduto ? L.l("Il conteggio ha superato 30 minuti.", "The count exceeded 30 minutes.") : L.l("La stima non è arrivata.", "The estimate did not arrive.")
        }
    }


    func apri(_ voce: VoceMenu) {


        if voce.tipo == "run" || (voce.tipo == "full" && stato?.azioni.foglio_run?.valore == nil) {
            foglio = .fullRun
        } else if voce.spesa {
            apriSpesa(voce.tipo == "modo" ? voce.arg : voce.tipo)
        } else {
            foglio = .altroRun(voce)
        }
    }




    func apriSpesa(_ tipo: String = "full_completa") {



        if stato?.azioni.runUnico == true { foglio = .fullRun; return }
        spesaScelta = []
        foglio = .completa(tipo)
    }


    var chiavePaga: String? { stato?.chiavi?.first(where: { $0.paga == true })?.nome }

    func esegui(_ azione: Azione, oggetto: Oggetto? = nil) {
        switch azione.tipo {
        case "l0":



            if azione.lungo == true {
                foglio = .altroRun(VoceMenu(id: "l0-\(azione.arg ?? "")", tipo: "l0", arg: azione.arg ?? "",
                                            nome: azione.nome ?? azione.etichetta, frase: azione.frase ?? "",
                                            step: azione.step ?? "", spesa: false))
            } else {
                Task { await lancia(tipo: "l0", arg: azione.arg ?? "") }
            }
        case "da_sola":

            Task { await scaricaDaSola(azione.arg ?? "") }
        case "trascrivi_memo":
            Task { await trascriviMemo() }
        case "modo":
            if let voce = stato?.azioni.menu.first(where: { $0.arg == azione.arg && $0.tipo == "modo" }) {
                apri(voce)
            }
        case "full":
            foglio = .fullRun

        case "run":
            foglio = .fullRun
        case "full_completa", "stima":
            apriSpesa()
        case "come_si_fa":
            let fonti = stato?.fonti ?? []
            if azione.arg == "a_mano" {

                let indietro = fonti.filter { $0.gruppo == "a_mano" && $0.salute != "ok" }
                foglio = .comeSiFa(indietro.isEmpty ? fonti.filter { $0.gruppo == "a_mano" } : indietro)
            } else if let f = fonti.first(where: { $0.id == azione.arg }) {
                foglio = .comeSiFa([f])
            }
        case "apri_run":


            apriRun(azione.arg)
        case "copie":
            foglio = .copie
        case "verifiche":
            foglio = .verifiche
        case "strumenti":
            apri(Oggetto(tipo: "strumenti", id: azione.arg ?? oggetto?.id ?? ""))
        case "apri":
            if let oggetto { apri(oggetto) }
        case "riprendi":
            if let r = stato?.ripresa { foglio = .riprendi(r) }
        case "stadio":
            if let s = stato?.stadi.first(where: { $0.id == azione.arg }) { foglio = .stadio(s) }
        case "pulisci_lock":
            Task { await pulisciLock() }
        case "consenso_docusign":
            Task { await apriConsensoDocuSign() }
        case "apri_app":
            apriApp(azione.arg ?? "")
        case "apri_pagina":

            if let s = azione.arg, let url = URL(string: s), url.scheme == "https" { NSWorkspace.shared.open(url) }
        case "copia_per_claude":

            if let oggetto, oggetto.tipo == "fonte", let d = stato?.fonti.first(where: { $0.id == oggetto.id })?.diagnosi {
                Task { await apriAgente(d) }
            }
        default:

            if let fai = RegistroSezioni.azioni[azione.tipo] {
                fai(self, azione, oggetto)
            } else if let oggetto { scegli(oggetto) }
        }
    }

    func scegli(_ oggetto: Oggetto) {
        switch oggetto.tipo {
        case "fonte":
            selezione = .fonte(oggetto.id)
        case "stadio":
            selezione = .stadio(oggetto.id)
            if let fase = stato?.fasi.first(where: { $0.stadi.contains(oggetto.id) }) { fasiChiuse.remove(fase.id) }
        case "fase":
            selezione = .fase(oggetto.id)
            fasiChiuse.remove(oggetto.id)
        case "gruppo":
            gruppiAperti.insert(oggetto.id)
            if let f = stato?.fonti.first(where: { $0.gruppo == oggetto.id && $0.salute != "ok" }) {
                selezione = .fonte(f.id)
            }
        case "run":
            apriRun(oggetto.id)
            return
        case "copie":
            foglio = .copie
            return
        case "strumenti":
            apri(oggetto)
            return
        default:

            if RegistroSezioni.tipiCheSiAprono.contains(oggetto.tipo) { apri(oggetto) }
            return
        }



        if !paginaUsaDettaglio {
            vaiA(oggetto.tipo == "fonte" || oggetto.tipo == "gruppo" ? .fonti : .pipeline)
        }
        ispettore = true
    }




    func apriRun(_ id: String?) {
        let runs = stato?.runs ?? []
        let vivo = runVivo != nil || stato?.da_fuori.attivo == true
        if !vivo {
            if let id, runs.contains(where: { $0.run_id == id }), runs.last?.run_id != id {
                runScelto = id
            } else if id != nil {
                runScelto = nil
            }
        }
        vaiA(.run)
    }

    func scegliCartella() {
        let pannello = NSOpenPanel()
        pannello.canChooseDirectories = true
        pannello.canChooseFiles = false
        pannello.allowsMultipleSelection = false
        pannello.message = L.l("Scegli la cartella di SBK", "Choose the SBK folder")
        if pannello.runModal() == .OK, let url = pannello.url {
            radice = url.path
            Task { await aggiorna(fresco: true) }
        }
    }

    var modificheAperte = false

    var modifiche: RispostaModifiche?

    func caricaModifiche() async {
        let r = await motore.chiedi(["modifiche"], scadenza: 20)
        if let m = try? JSONDecoder().decode(RispostaModifiche.self, from: r.dati), m.ok { modifiche = m }
    }


    var schedaStrumenti: String?


    var codePassi: [String: [String: CodaPasso]] = [:]


    var foglioRunInScena = false



    @ObservationIgnored var compitoControlli: Task<Void, Never>?

    @ObservationIgnored var tocchiControlli = 0


    @ObservationIgnored var compitoRipartenza: Task<Void, Never>?
    @ObservationIgnored var sguardiRipartenza = 0


    var soglieTutte: [SogliaTutta] = []






    var tagPagine: String?
    var organizzazioniChiuse: Set<String> = []
    var tagNuovoPer: String?
    var esitoPagine: String?
    @ObservationIgnored var scelteVistaPagineLette = false




    func leggiScelteVistaPagine() {
        guard !scelteVistaPagineLette else { return }
        scelteVistaPagineLette = true
        guard !modoIstantanea else { return }
        let d = UserDefaults.standard
        vistaPagine = d.string(forKey: "pagineVista").flatMap(VistaPagine.init(rawValue:)) ?? .progetto
        if d.object(forKey: "pagineNascondiProve") != nil { nascondiProve = d.bool(forKey: "pagineNascondiProve") }
        filtroPagine = d.string(forKey: "pagineFiltro")
        tagPagine = d.string(forKey: "pagineTag")
        organizzazioniChiuse = Set(d.stringArray(forKey: "pagineOrgChiuse") ?? [])
    }


    func ricordaScelteVistaPagine() {
        guard !modoIstantanea, scelteVistaPagineLette else { return }
        let d = UserDefaults.standard
        d.set(vistaPagine.rawValue, forKey: "pagineVista")
        d.set(nascondiProve, forKey: "pagineNascondiProve")
        if let f = filtroPagine { d.set(f, forKey: "pagineFiltro") } else { d.removeObject(forKey: "pagineFiltro") }
        if let t = tagPagine { d.set(t, forKey: "pagineTag") } else { d.removeObject(forKey: "pagineTag") }
        d.set(organizzazioniChiuse.sorted(), forKey: "pagineOrgChiuse")
    }



    func gestoPagina(_ verbo: String, _ id: String, _ valore: String? = nil) async {
        esitoPagine = nil
        let r = await motore.chiedi(["pagine-gesto", verbo, id] + (valore.map { [$0] } ?? []), scadenza: 30)
        guard let nuove = try? JSONDecoder().decode(Pagine.self, from: r.dati), nuove.ok else {
            esitoPagine = pagine?.t("scelta_non_salvata")
            return
        }
        pagine = nuove
        if !modoIstantanea, !Store.senzaCache { Store.scriviCache(r.dati, fileCachePagine, lingua: r.lingua) }
        if let aperta = paginaAperta { paginaAperta = nuove.pagine.first { $0.id == aperta.id } ?? aperta }
        if nuove.esito?.ok == false { esitoPagine = nuove.esito?.frase }

        if let t = tagPagine, nuove.tag_noti?.contains(where: { $0.nome.caseInsensitiveCompare(t) == .orderedSame }) == false,
           verbo == "togli-tag" {
            tagPagine = nil
            ricordaScelteVistaPagine()
        }
    }



    func chiediTutteLeAnteprime() {
        for p in pagine?.pagine ?? [] where p.copia != nil && p.capofamiglia != false {
            _ = anteprima(p)
        }
    }


    var generaleAperti: Set<String> = []

    var avvisiInGesto: Set<String> = []

    var avvisiInNotifica: Set<String> = []

}
