import Foundation











struct StepSpunto: Codable, Hashable {
    let strada: String
    let strada_parola: String
    let conto: String
    let numero: Int
    let di: Int
    let finito: Bool
    let passi: [PassoStep]
    let adesso: AdessoStep?
    let fine: FineStep?

    enum CodingKeys: String, CodingKey { case strada, strada_parola, conto, numero, di, finito, passi, adesso, fine }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        strada = p.testo(.strada)
        strada_parola = p.testo(.strada_parola)
        conto = p.testo(.conto)
        numero = p.numero(.numero) ?? 0
        di = p.numero(.di) ?? 0
        finito = p.si(.finito)
        passi = (p.elenco(.passi) as [PassoStep]).filter { !$0.nome.isEmpty }
        let a: AdessoStep? = p.uno(.adesso)
        adesso = a.flatMap { $0.nome.isEmpty && $0.parola.isEmpty ? nil : $0 }
        let f: FineStep? = p.uno(.fine)
        fine = f.flatMap { $0.nome.isEmpty ? nil : $0 }
    }
}


struct PassoStep: Codable, Hashable {
    let id: String
    let nome: String
    let stato: String
    let quando: String
    let quando_frase: String

    enum CodingKeys: String, CodingKey { case id, nome, stato, quando, quando_frase }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        id = p.testo(.id)
        nome = p.testo(.nome)
        stato = p.testo(.stato)
        quando = p.testo(.quando)
        quando_frase = p.testo(.quando_frase)
    }
}


struct AdessoStep: Codable, Hashable {
    let id: String
    let nome: String
    let chi: String
    let modo: String
    let parola: String
    let nuovo: String
    let scope: String
    let tappa: TappaAdesso?
    let tappe: [TappaStep]
    let colore: String
    let sotto: String

    enum CodingKeys: String, CodingKey { case id, nome, chi, modo, parola, nuovo, scope, tappa, tappe, colore, sotto }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        id = p.testo(.id)
        nome = p.testo(.nome)
        chi = p.testo(.chi)
        modo = p.testo(.modo)
        parola = p.testo(.parola)
        nuovo = p.testo(.nuovo)
        scope = p.testo(.scope)
        tappa = p.uno(.tappa)
        tappe = (p.elenco(.tappe) as [TappaStep]).filter { !$0.nome.isEmpty }
        colore = p.testo(.colore)
        sotto = p.testo(.sotto)
    }
}

struct TappaAdesso: Codable, Hashable {
    let id: String
    let nome: String
    let numero: Int
    let di: Int
    let da: String
    let da_frase: String

    enum CodingKeys: String, CodingKey { case id, nome, numero, di, da, da_frase }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        id = p.testo(.id)
        nome = p.testo(.nome)
        numero = p.numero(.numero) ?? 0
        di = p.numero(.di) ?? 0
        da = p.testo(.da)
        da_frase = p.testo(.da_frase)
    }
}


struct TappaStep: Codable, Hashable {
    let id: String
    let nome: String
    let stato: String

    enum CodingKeys: String, CodingKey { case id, nome, stato }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        id = p.testo(.id)
        nome = p.testo(.nome)
        stato = p.testo(.stato)
    }
}


struct FineStep: Codable, Hashable {
    let nome: String
    let sotto: String
    let arrivata: Bool
    let quando: String

    enum CodingKeys: String, CodingKey { case nome, sotto, arrivata, quando }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        nome = p.testo(.nome)
        sotto = p.testo(.sotto)
        arrivata = p.si(.arrivata)
        quando = p.testo(.quando)
    }
}




struct VoceFila: Codable, Hashable {
    let id: String
    let tipo: String
    let quando: String
    let ora: String
    let di: String
    let segno: String
    let forma: String
    let nuova: Bool
    let titolo: String
    let sotto: String
    let link: LinkFila?
    let parole: ParoleFila?
    let scope: ScopeFilaBlocco?
    let domanda: DomandaBlocco?
    let audio: AudioFila?
    let lavoro: LavoroFila?
    let gesto: GestoFila?
    let agente: AgenteFila?
    let risultato: RisultatoFila?
    let riepilogo: RiepilogoFila?
    let cambio: CambioFila?

    enum CodingKeys: String, CodingKey {
        case id, tipo, quando, ora, di, segno, forma, nuova, titolo, sotto, link, parole, scope, domanda, audio, lavoro, gesto,
             agente, risultato, riepilogo, cambio
    }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        id = p.testo(.id)
        tipo = p.testo(.tipo)
        quando = p.testo(.quando)
        ora = p.testo(.ora)
        di = p.testo(.di)
        segno = p.testo(.segno)
        forma = p.testo(.forma)
        nuova = p.si(.nuova)
        titolo = p.testo(.titolo)
        sotto = p.testo(.sotto)
        let l: LinkFila? = p.uno(.link)
        link = l.flatMap { $0.parola.isEmpty ? nil : $0 }
        parole = p.uno(.parole)
        scope = p.uno(.scope)
        domanda = p.uno(.domanda)
        audio = p.uno(.audio)
        lavoro = p.uno(.lavoro)
        gesto = p.uno(.gesto)
        agente = p.uno(.agente)
        risultato = p.uno(.risultato)
        riepilogo = p.uno(.riepilogo)
        cambio = p.uno(.cambio)
    }
}



struct LinkFila: Codable, Hashable {
    let parola: String
    let apre: String
    let file: String

    enum CodingKeys: String, CodingKey { case parola, apre, file }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        parola = p.testo(.parola)
        apre = p.testo(.apre)
        file = p.testo(.file)
    }
}

struct ParoleFila: Codable, Hashable {
    let testo: String
    let ricevuta: [PezzoRicevuta]

    enum CodingKeys: String, CodingKey { case testo, ricevuta }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        testo = p.testo(.testo)
        ricevuta = (p.elenco(.ricevuta) as [PezzoRicevuta]).filter { !$0.parola.isEmpty }
    }
}


struct PezzoRicevuta: Codable, Hashable {
    let id: String
    let parola: String
    let stato: String

    enum CodingKeys: String, CodingKey { case id, parola, stato }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        id = p.testo(.id)
        parola = p.testo(.parola)
        stato = p.testo(.stato)
    }
}

struct ScopeFilaBlocco: Codable, Hashable {
    let versione: Int?
    let campi: [CampoScopeFila]
    let cambi: [String]
    let cambi_frase: String
    let come_prima: [NomeValore]

    enum CodingKeys: String, CodingKey { case versione, campi, cambi, cambi_frase, come_prima }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        versione = p.numero(.versione)
        campi = (p.elenco(.campi) as [CampoScopeFila]).filter { !$0.nome.isEmpty && (!$0.valore.isEmpty || !$0.punti.isEmpty) }
        cambi = p.elenco(.cambi)
        cambi_frase = p.testo(.cambi_frase)
        come_prima = (p.elenco(.come_prima) as [NomeValore]).filter { !$0.nome.isEmpty }
    }
}

struct CampoScopeFila: Codable, Hashable {
    let nome: String
    let valore: String
    let punti: [PuntoScope]
    let cambiato: Bool
    let dalla: String

    enum CodingKeys: String, CodingKey { case nome, valore, punti, cambiato, dalla }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        nome = p.testo(.nome)
        valore = p.testo(.valore)
        punti = (p.elenco(.punti) as [PuntoScope]).filter { !$0.testo.isEmpty }
        cambiato = p.si(.cambiato)
        dalla = p.testo(.dalla)
    }
}

struct PuntoScope: Codable, Hashable {
    let testo: String
    let nuovo: Bool

    enum CodingKeys: String, CodingKey { case testo, nuovo }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        testo = p.testo(.testo)
        nuovo = p.si(.nuovo)
    }
}

struct NomeValore: Codable, Hashable {
    let nome: String
    let valore: String

    enum CodingKeys: String, CodingKey { case nome, valore }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        nome = p.testo(.nome)
        valore = p.testo(.valore)
    }
}

struct DomandaBlocco: Codable, Hashable {
    let id: String
    let testo: String

    enum CodingKeys: String, CodingKey { case id, testo }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        id = p.testo(.id)
        testo = p.testo(.testo)
    }
}



struct AudioFila: Codable, Hashable {
    let file: String
    let durata_frase: String
    let quando_frase: String
    let ricevuta: [PezzoRicevuta]
    let trascrizione: String
    let trascrizione_forma: String
    let sentito: String

    enum CodingKeys: String, CodingKey {
        case file, durata_frase, quando_frase, ricevuta, trascrizione, trascrizione_forma, sentito
    }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        file = p.testo(.file)
        durata_frase = p.testo(.durata_frase)
        quando_frase = p.testo(.quando_frase)
        ricevuta = (p.elenco(.ricevuta) as [PezzoRicevuta]).filter { !$0.parola.isEmpty }
        trascrizione = p.testo(.trascrizione)
        trascrizione_forma = p.testo(.trascrizione_forma)
        sentito = p.testo(.sentito)
    }
}


struct LavoroFila: Codable, Hashable {
    let tappa: String
    let tappe: [TappaStep]
    let da_frase: String
    let motivo: String
    let posto_scope_nuovo: String
    let posto_campi: [String]
    let quiete: QuieteLavoro?


    let quieto: Bool

    enum CodingKeys: String, CodingKey { case tappa, tappe, da_frase, motivo, posto_scope_nuovo, posto_campi, quiete, quieto }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        tappa = p.testo(.tappa)
        tappe = (p.elenco(.tappe) as [TappaStep]).filter { !$0.nome.isEmpty }
        da_frase = p.testo(.da_frase)
        motivo = p.testo(.motivo)
        posto_scope_nuovo = p.testo(.posto_scope_nuovo)
        posto_campi = (p.elenco(.posto_campi) as [String]).filter { !$0.isEmpty }
        let q: QuieteLavoro? = p.uno(.quiete)
        quiete = q.flatMap { $0.fino.isEmpty ? nil : $0 }
        quieto = p.si(.quieto)
    }
}


struct QuieteLavoro: Codable, Hashable {
    let da: String
    let fino: String
    let secondi: Int

    enum CodingKeys: String, CodingKey { case da, fino, secondi }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        da = p.testo(.da)
        fino = p.testo(.fino)
        secondi = p.numero(.secondi) ?? 0
    }
}

struct GestoFila: Codable, Hashable {
    let parola: String
    let icona: String

    enum CodingKeys: String, CodingKey { case parola, icona }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        parola = p.testo(.parola)
        icona = p.testo(.icona)
    }
}

struct AgenteFila: Codable, Hashable {
    let stato: String
    let cosa: String

    enum CodingKeys: String, CodingKey { case stato, cosa }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        stato = p.testo(.stato)
        cosa = p.testo(.cosa)
    }
}

struct RisultatoFila: Codable, Hashable {
    let parti: [ParteRisultato]
    let testo: String

    enum CodingKeys: String, CodingKey { case parti, testo }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        parti = (p.elenco(.parti) as [ParteRisultato]).filter { !$0.testo.isEmpty }
        testo = p.testo(.testo)
    }
}

struct ParteRisultato: Codable, Hashable {
    let eti: String
    let testo: String

    enum CodingKeys: String, CodingKey { case eti, testo }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        eti = p.testo(.eti)
        testo = p.testo(.testo)
    }
}

struct RiepilogoFila: Codable, Hashable {
    let passo: String
    let nome: String
    let testo: String

    enum CodingKeys: String, CodingKey { case passo, nome, testo }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        passo = p.testo(.passo)
        nome = p.testo(.nome)
        testo = p.testo(.testo)
    }
}


struct CambioFila: Codable, Hashable {
    let righe: [RigaCambioFila]

    enum CodingKeys: String, CodingKey { case righe }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        righe = (p.elenco(.righe) as [RigaCambioFila]).filter { !$0.testo.isEmpty }
    }
}

struct RigaCambioFila: Codable, Hashable {
    let passo: String
    let testo: String
    let stato: String

    enum CodingKeys: String, CodingKey { case passo, testo, stato }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        passo = p.testo(.passo)
        testo = p.testo(.testo)
        stato = p.testo(.stato)
    }
}




struct LavoroInCorso: Codable, Hashable {
    let tappa: String
    let titolo: String
    let da: String
    let da_frase: String
    let tappe: [TappaStep]
    let motivo: String
    let fila_motivo: String
    let posto_scope_nuovo: String
    let posto_campi: [String]
    let aggiunta: String
    let giusto_fermo: Bool
    let gesto: String
    let a_voce: Bool
    let quiete: QuieteLavoro?


    let agente: Bool

    let quieto: Bool

    enum CodingKeys: String, CodingKey {
        case tappa, titolo, da, da_frase, tappe, motivo, fila_motivo, posto_scope_nuovo, posto_campi, aggiunta, giusto_fermo,
             gesto, a_voce, quiete, agente, quieto
    }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        tappa = p.testo(.tappa)
        titolo = p.testo(.titolo)
        da = p.testo(.da)
        da_frase = p.testo(.da_frase)
        tappe = (p.elenco(.tappe) as [TappaStep]).filter { !$0.nome.isEmpty }
        motivo = p.testo(.motivo)
        fila_motivo = p.testo(.fila_motivo)
        posto_scope_nuovo = p.testo(.posto_scope_nuovo)
        posto_campi = (p.elenco(.posto_campi) as [String]).filter { !$0.isEmpty }
        aggiunta = p.testo(.aggiunta)
        giusto_fermo = p.si(.giusto_fermo)
        gesto = p.testo(.gesto)
        a_voce = p.si(.a_voce)
        let q: QuieteLavoro? = p.uno(.quiete)
        quiete = q.flatMap { $0.fino.isEmpty ? nil : $0 }
        agente = p.si(.agente)
        quieto = p.si(.quieto)
    }




    var lavoraSulleParole: Bool { giusto_fermo || (siMuove && !agente) }


    var siMuove: Bool { ["trascrivo", "aspetto", "in_fila", "rileggo"].contains(tappa) }
}


struct GestoFondo: Codable, Hashable {
    let forma: String
    let campo: CampoFondo?
    let pieno: PulsanteFila?
    let minori: [PulsanteFila]
    let nota: String
    let nessuno: Bool

    enum CodingKeys: String, CodingKey { case forma, campo, pieno, minori, nota, nessuno }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        forma = p.testo(.forma)
        let c: CampoFondo? = p.uno(.campo)
        campo = c.flatMap { $0.invito.isEmpty && $0.chiave.isEmpty ? nil : $0 }
        let pu: PulsanteFila? = p.uno(.pieno)
        pieno = pu.flatMap { $0.parola.isEmpty || $0.verbo.isEmpty ? nil : $0 }
        minori = (p.elenco(.minori) as [PulsanteFila]).filter { !$0.parola.isEmpty && !$0.verbo.isEmpty }
        nota = p.testo(.nota)
        nessuno = p.si(.nessuno)
    }
}

struct CampoFondo: Codable, Hashable {
    let invito: String
    let audio: Bool
    let riga: String
    let chiave: String
    let sotto: String
    let registro: RegistroParole?
    let invio: InvioParole?

    enum CodingKeys: String, CodingKey { case invito, audio, riga, chiave, sotto, registro, invio }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        invito = p.testo(.invito)
        audio = p.si(.audio)
        riga = p.testo(.riga)
        chiave = p.testo(.chiave)
        sotto = p.testo(.sotto)
        registro = p.uno(.registro)
        invio = p.uno(.invio)
    }
}


struct RegistroParole: Codable, Hashable {
    let passo_parola: String

    enum CodingKeys: String, CodingKey { case passo_parola }

    init(from decoder: Decoder) throws {
        passo_parola = Pezzi(decoder, CodingKeys.self).testo(.passo_parola)
    }
}



struct InvioParole: Codable, Hashable {
    let passo_parola: String
    let scope_sotto: String
    let audio_titolo: String
    let ricevuta: String

    let aggiungi: String

    let quando_frase: String


    let passo_parola_parole: String

    enum CodingKeys: String, CodingKey {
        case passo_parola, scope_sotto, audio_titolo, ricevuta, aggiungi, quando_frase, passo_parola_parole
    }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        passo_parola = p.testo(.passo_parola)
        scope_sotto = p.testo(.scope_sotto)
        audio_titolo = p.testo(.audio_titolo)
        ricevuta = p.testo(.ricevuta)
        aggiungi = p.testo(.aggiungi)
        quando_frase = p.testo(.quando_frase)
        passo_parola_parole = p.testo(.passo_parola_parole)
    }
}



struct AgenteSpunto: Codable, Hashable {
    let chi: String
    let stato: String
    let aperto_quando: String
    let aperto_frase: String
    let aspetta: AspettaAgente?
    let chiuso_quando: String
    let ultimo_segno: SegnoAgente?
    let segni: [SegnoAgente]
    let adesso: String

    let adesso_frase: String
    let controllato_quando: String
    let controllato_frase: String


    let visto_vivo_quando: String
    let visto_vivo_frase: String


    let segni_frase: String

    enum CodingKeys: String, CodingKey {
        case chi, stato, aperto_quando, aperto_frase, aspetta, chiuso_quando, ultimo_segno, segni, adesso, adesso_frase,
             controllato_quando, controllato_frase, visto_vivo_quando, visto_vivo_frase, segni_frase
    }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        chi = p.testo(.chi)
        stato = p.testo(.stato)
        aperto_quando = p.testo(.aperto_quando)
        aperto_frase = p.testo(.aperto_frase)
        let a: AspettaAgente? = p.uno(.aspetta)
        aspetta = a.flatMap { $0.quando.isEmpty && $0.cosa.isEmpty ? nil : $0 }
        chiuso_quando = p.testo(.chiuso_quando)
        let u: SegnoAgente? = p.uno(.ultimo_segno)
        ultimo_segno = u.flatMap { $0.quando.isEmpty ? nil : $0 }
        segni = (p.elenco(.segni) as [SegnoAgente]).filter { !$0.quando.isEmpty }
        adesso = p.testo(.adesso)
        adesso_frase = p.testo(.adesso_frase)
        controllato_quando = p.testo(.controllato_quando)
        controllato_frase = p.testo(.controllato_frase)
        visto_vivo_quando = p.testo(.visto_vivo_quando)
        visto_vivo_frase = p.testo(.visto_vivo_frase)
        segni_frase = p.testo(.segni_frase)
    }


    var fraseAcceso: String { visto_vivo_frase.isEmpty ? controllato_frase : visto_vivo_frase }
}

struct AspettaAgente: Codable, Hashable {
    let quando: String
    let quando_frase: String
    let cosa: String

    enum CodingKeys: String, CodingKey { case quando, quando_frase, cosa }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        quando = p.testo(.quando)
        quando_frase = p.testo(.quando_frase)
        cosa = p.testo(.cosa)
    }
}



struct SegnoAgente: Codable, Hashable {
    let quando: String
    let quando_frase: String
    let ora: String
    let file: String
    let cosa: String
    let frase: String

    enum CodingKeys: String, CodingKey { case quando, quando_frase, ora, file, cosa, frase }

    init(from decoder: Decoder) throws {
        let p = Pezzi(decoder, CodingKeys.self)
        quando = p.testo(.quando)
        quando_frase = p.testo(.quando_frase)
        ora = p.testo(.ora)
        file = p.testo(.file)
        cosa = p.testo(.cosa)
        frase = p.testo(.frase)
    }
}



extension Lavorazione {

    var aPassi: Bool { stepFila != nil && !(fila?.v ?? []).isEmpty }
    var stepFila: StepSpunto? { step?.v.flatMap { $0.passi.isEmpty ? nil : $0 } }
    var vociFila: [VoceFila] { (fila?.v ?? []).filter { !$0.tipo.isEmpty } }
    var formaFila: String { fila_forma?.v ?? "tempo" }
    var lavoroInCorso: LavoroInCorso? { lavoro_in_corso?.v.flatMap { $0.tappa.isEmpty ? nil : $0 } }
    var gestoFondo: GestoFondo? { gesto?.v }
    var agenteSpunto: AgenteSpunto? { agente?.v.flatMap { $0.stato.isEmpty ? nil : $0 } }
}
