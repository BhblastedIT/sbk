import AppKit
import SwiftUI








struct RegolaDiOwner: Decodable, Hashable {
    let regola: String
    let perche: String
    let quando: String
    let fonte: String

    let rispettata: String
    let prova: String
    let dove_nel_codice: String
}

struct PassoGiro: Decodable, Hashable {
    let nome: String
    let tetto_s: Int
    let comando: String
}

struct RegoleFonte: Decodable, Identifiable {
    let id: String
    let nome: String
    let a_mano: Bool

    let chiusa: Bool?
    let come_a_mano: String
    let natura: String
    let ritmo_giorni: Int?
    let passi: [PassoGiro]
    let tentativi: Int
    let corsia: String
    let leggera: Bool
    let cosa_scarica: String
    let incrementale: String
    let cosa_salta: [String]
    let limiti: [String]
    let dove_scrive: [String]
    let regole_di_owner: [RegolaDiOwner]
    let conteggio: [String: Int]
    let errori: [String]
    let prove: [String]
    let note: String
    let con_regole: Bool



    let corsia_vista: Lieve<CorsiaVistaRegola>?

    var da_collegare: Bool? = nil
}



struct CorsiaVistaRegola: Decodable {
    let distintivo: String?
    let aiuto: String?
    let valore: String?
}

struct RegoleStadio: Decodable, Identifiable {
    let id: String
    let numero: Int
    let nome: String
    let nome_tecnico: String
    let frase: String
    let strato: String
    let pagato: Bool

    let coi_modelli_frase: String?
    let fuori_ciclo: Bool
    let perimetri: [String]
    let tetto_s: Int?
    let script: String
    let argomenti: String
    let cosa_fa: String
    let incrementale: String
    let memoria: String
    let se_fallisce: String
    let legge: [String]
    let scrive: [String]
    let dipende_da: String
    let chi_lo_usa: String
    let spesa: [VoceSpesa]
    let regole_di_owner: [RegolaDiOwner]
    let conteggio: [String: Int]
    let prove: [String]
    let note: String
    let con_regole: Bool
}


struct VoceSpesa: Decodable, Hashable {
    let voce: String
    let testo: String
}

struct SenzaRegole: Decodable {
    let fonti: [String]
    let stadi: [String]
}

struct Regole: Decodable {
    let ok: Bool?
    let verificate: String?
    let ricontrollate: String?
    let come: String?
    let generali: [RegolaDiOwner]
    let fonti: [RegoleFonte]
    let stadi: [RegoleStadio]
    let senza_regole: SenzaRegole
    let conteggio: [String: Int]
}

enum VistaRegole: String, CaseIterable, Identifiable {

    case fonti, stadi, generali, audio

    var id: String { rawValue }

    @MainActor var nome: String {
        switch self {
        case .fonti: L.l("Fonti", "Sources")
        case .stadi: "Step"
        case .generali: L.l("Regole generali", "General rules")
        case .audio: AudioStore.condiviso.tSeC_e("regole_audio").isEmpty ? "Audio" : AudioStore.condiviso.t("regole_audio")
        }
    }
}


enum EsitoRegola {
    static func segnale(_ esito: String) -> Segnale {
        if let s = Vocabolario.segnale("regola", esito) { return s }
        return switch esito {
        case "sì": Segnale(salute: .ok, simbolo: "checkmark.circle.fill", parola: L.l("rispettata", "met"))
        case "in parte": Segnale(salute: .attenzione, simbolo: "circle.lefthalf.filled", parola: L.l("in parte", "partly"))
        case "no": Segnale(salute: .errore, simbolo: "xmark.circle.fill", parola: L.l("non rispettata", "not met"))
        default: Segnale(salute: .neutra, simbolo: Simbolo.nonMisurata, parola: L.l("non verificata", "not verified"))
        }
    }


    static func daSistemare(_ r: RegolaDiOwner) -> Bool { r.rispettata == "no" || r.rispettata == "in parte" }
}

extension Quando {

    static func giorno(_ s: String) -> String {
        let pezzi = s.prefix(10).split(separator: "-").compactMap { Int($0) }
        guard pezzi.count == 3, (1...12).contains(pezzi[1]) else { return s }
        let anno = Calendar.current.component(.year, from: Date())
        return "\(pezzi[2]) \(mesi[pezzi[1] - 1])" + (pezzi[0] == anno ? "" : " \(pezzi[0])")
    }


    static func tetto(_ secondi: Int) -> String {
        if secondi % 3600 == 0 { return secondi == 3600 ? L.l("un'ora", "an hour") : L.l("\(secondi / 3600) ore", "\(secondi / 3600) hours") }
        if secondi < 3600 { return L.l("\(secondi / 60) minuti", "\(secondi / 60) minutes") }
        return durata(Double(secondi))
    }
}



struct PaginaRegole: View {
    let stato: Stato
    @Environment(Store.self) private var store

    var body: some View {
        @Bindable var store = store
        PaginaScorrevole(stato: stato, titolo: L.l("Regole", "Rules"), sottotitolo: L.l("Come scarica ogni fonte e cosa fa ogni step, con le tue regole e se il codice le rispetta", "How it downloads each source and what each step does, with your rules and whether the code follows them"),
                         vaiA: store.regolaVaiA) {
            if let r = store.regole {
                RiepilogoRegole(regole: r)
                Picker(L.l("Vista", "View"), selection: $store.vistaRegole) {
                    ForEach(VistaRegole.allCases) { v in Text(v.nome).tag(v) }
                }
                .pickerStyle(.segmented)
                .labelsHidden()
                .frame(maxWidth: 520)
                switch store.vistaRegole {
                case .fonti: ElencoRegoleFonti(regole: r, stato: stato)
                case .stadi: ElencoRegoleStadi(regole: r, stato: stato)
                case .generali: ElencoRegoleGenerali(regole: r)
                case .audio: ElencoRegoleAudio()
                }
            } else if store.vistaRegole == .audio {

                ElencoRegoleAudio()
            } else if let errore = store.erroreRegole {
                Fascia(salute: .attenzione, testo: errore, dettaglio: nil) {
                    Button(L.l("Riprova", "Retry")) { Task { await store.caricaRegole() } }
                }
            } else {
                HStack(spacing: Spazio.fratelli) {
                    ProgressView().controlSize(.small)
                    Text(L.l("Leggo le regole…", "Reading the rules…")).foregroundStyle(.secondary)
                }
                .scheda()
            }
        }

        .task { await store.caricaRegole() }
    }
}


struct RiepilogoRegole: View {
    let regole: Regole
    @Environment(Store.self) private var store

    var body: some View {
        @Bindable var store = store
        let si = regole.conteggio["sì"] ?? 0, parte = regole.conteggio["in parte"] ?? 0, no = regole.conteggio["no"] ?? 0
        VStack(alignment: .leading, spacing: 12) {
            ViewThatFits(in: .horizontal) {
                HStack(alignment: .center, spacing: 28) { cifre(si, parte, no) }
                VStack(alignment: .leading, spacing: 10) { cifre(si, parte, no) }
            }
            Text(riga)
                .font(Testo.secondario)
                .foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
            let senza = regole.senza_regole.fonti.count + regole.senza_regole.stadi.count
            if senza > 0 {
                Label(senza == 1 ? L.l("Uno step o una fonte non ha ancora le regole scritte.", "One step or source does not have its rules written yet.") : L.l("\(senza) fra step e fonti non hanno ancora le regole scritte.", "\(senza) of the steps and sources do not have their rules written yet."),
                      systemImage: Simbolo.attenzione)
                    .font(Testo.secondario)
                    .foregroundStyle(Salute.attenzione.colore)
            }
            Toggle(L.l("Solo le regole da sistemare", "Only the rules to fix"), isOn: $store.soloDaSistemare)
                .toggleStyle(.switch)
                .controlSize(.small)
                .help(L.l("Mostra solo le tue regole che il codice rispetta in parte o non rispetta, con le fonti e gli step che le hanno", "Shows only your rules that the code partly follows or does not follow, with the sources and steps that have them"))
        }
        .scheda()
    }

    @ViewBuilder private func cifre(_ si: Int, _ parte: Int, _ no: Int) -> some View {
        Contatore(numero: si + parte + no, parola: L.l("tue regole sul software", "your rules about the software"), segnale: nil)
        Contatore(numero: si, parola: L.l("rispettate", "met"), segnale: EsitoRegola.segnale("sì"))
        Contatore(numero: parte, parola: L.l("in parte", "partly"), segnale: EsitoRegola.segnale("in parte"))
        Contatore(numero: no, parola: L.l("non rispettate", "not met"), segnale: EsitoRegola.segnale("no"))
    }

    private var riga: String {
        let quando = (regole.verificate.map { L.l("Verificate sul codice il \(Quando.giorno($0)).", "Verified against the code on \(Quando.giorno($0)).") } ?? L.l("Verificate sul codice.", "Verified against the code."))
            + (regole.ricontrollate.map { L.l(" Quelle da sistemare, di nuovo il \(Quando.giorno($0)).", " The ones to fix, again on \(Quando.giorno($0)).") } ?? "")
        return L.l("\(quando) Tempi, corsie e run in cui gira ogni step li legge il motore adesso, dal codice. Una regola la conti una volta per ogni fonte o step che tocca.", "\(quando) Timings, lanes and the runs each step runs in are read by the engine now, from the code. A rule is counted once for each source or step it touches.")
    }
}

struct Contatore: View {
    let numero: Int
    let parola: String
    let segnale: Segnale?

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 6) {
            if let segnale {
                Image(systemName: segnale.simbolo).foregroundStyle(segnale.salute.colore)
            }
            Cifra(testo: "\(numero)", dimensione: 24)
            Text(parola).font(Testo.secondario).foregroundStyle(.secondary)
        }
        .accessibilityElement(children: .combine)
    }
}



struct ElencoRegoleFonti: View {
    let regole: Regole
    let stato: Stato
    @Environment(Store.self) private var store

    var body: some View {
        let fonti = regole.fonti.filter { !store.soloDaSistemare || $0.regole_di_owner.contains(where: EsitoRegola.daSistemare) }

        let giro = fonti.filter { !$0.a_mano && $0.chiusa != true && $0.da_collegare != true }, aMano = fonti.filter(\.a_mano)
        let chiuse = fonti.filter { $0.chiusa == true }
        let daCollegare = fonti.filter { $0.da_collegare == true && !$0.a_mano && $0.chiusa != true }
        if fonti.isEmpty {
            Text(L.l("Nessuna fonte ha regole da sistemare.", "No source has rules to fix.")).foregroundStyle(.secondary).scheda()
        }
        if !giro.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                TitoloGruppo(titolo: L.l("Nel giro dello scarico", "In the download cycle"), conteggio: "\(giro.count)") {
                    Text(L.l("una dopo l'altra, Drive per ultimo", "one after another, Drive last")).font(.callout).foregroundStyle(.secondary)
                }
                ForEach(giro) { f in CartaRegoleFonte(fonte: f, stato: stato).id("fonte:\(f.id)") }
            }
        }
        if !daCollegare.isEmpty {

            VStack(alignment: .leading, spacing: 10) {
                TitoloGruppo(titolo: stato.gruppi_fonti.first { $0.id == "da_collegare" }?.nome ?? L.l("Da collegare", "To connect"),
                             conteggio: "\(daCollegare.count)") {
                    if let coda = ParoleDati.frase("regole_da_collegare_coda") {
                        Text(coda).font(.callout).foregroundStyle(.secondary)
                    }
                }
                ForEach(daCollegare) { f in CartaRegoleFonte(fonte: f, stato: stato).id("fonte:\(f.id)") }
            }
        }
        if !aMano.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                TitoloGruppo(titolo: L.l("A mano", "By hand"), conteggio: "\(aMano.count)") {
                    Text(L.l("le porti tu, fuori dal giro", "you bring them, outside the cycle")).font(.callout).foregroundStyle(.secondary)
                }
                ForEach(aMano) { f in CartaRegoleFonte(fonte: f, stato: stato).id("fonte:\(f.id)") }
            }
        }
        if !chiuse.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                TitoloGruppo(titolo: L.l("Chiuse", "Closed"), conteggio: "\(chiuse.count)") {
                    Text(L.l("non si scaricano più, restano gli archivi", "no longer downloaded, the archives remain")).font(.callout).foregroundStyle(.secondary)
                }
                ForEach(chiuse) { f in CartaRegoleFonte(fonte: f, stato: stato).id("fonte:\(f.id)") }
            }
        }
    }
}

struct CartaRegoleFonte: View {
    let fonte: RegoleFonte
    let stato: Stato
    @Environment(Store.self) private var store

    private var chiave: String { "fonte:\(fonte.id)" }

    var body: some View {
        let aperta = store.regoleAperte.contains(chiave)
        VStack(alignment: .leading, spacing: 14) {
            TestaCarta(aperta: aperta, chiave: chiave, titolo: fonte.nome,
                       sotto: fonte.incrementale.isEmpty ? "" : L.l("Solo il nuovo? ", "Only the new? ") + primaFrase(fonte.incrementale),
                       conteggio: fonte.conteggio) {
                if let f = stato.fonti.first(where: { $0.id == fonte.id }) {
                    IconaFonte(fonte: f, lato: 32)
                } else {
                    TesseraIcona(simbolo: Simbolo.manuale, colore: .teal, lato: 32)
                }
            } distintivi: {
                if fonte.a_mano { Distintivo.aMano.help(L.l("La porti tu: non si scarica nel full run.", "You bring it: not downloaded in the full run.")) }

                if fonte.da_collegare == true, let d = ParoleDati.frase("regole_da_collegare_distintivo") {
                    Distintivo(testo: d, simbolo: Simbolo.daCostruire, tinta: .gray)
                        .help(ParoleDati.frase("regole_da_collegare_aiuto") ?? d)
                }
                if fonte.leggera {
                    Distintivo(testo: L.l("si scarica anche durante un full run", "downloads even during a full run"), simbolo: "arrow.down.circle", tinta: .blue)
                        .help(L.l("È leggera, quindi la puoi scaricare da sola anche mentre gira un full run, senza aspettare.", "It is light, so you can download it on its own even while a full run is going, without waiting."))
                }
                if let vista = fonte.corsia_vista?.valore {

                    if let d = vista.distintivo, !d.isEmpty {
                        Distintivo(testo: d, simbolo: "arrow.triangle.branch", tinta: .teal)
                            .help(vista.aiuto ?? d)
                    }
                } else if !fonte.corsia.isEmpty && fonte.corsia != "base" {
                    Distintivo(testo: L.l("ha una corsia sua", "has its own lane"), simbolo: "arrow.triangle.branch", tinta: .teal)
                        .help(L.l("Nel full run scarica accanto alle altre fonti, in una fila sua, se la memoria del Mac lo permette. Altrimenti aspetta il suo turno.", "In the full run it downloads alongside the other sources, in a lane of its own, if the Mac's memory allows. Otherwise it waits its turn."))
                }
                if let tetto = fonte.passi.map(\.tetto_s).max() {
                    Distintivo(testo: L.l("fino a \(Quando.tetto(tetto)) a tentativo", "up to \(Quando.tetto(tetto)) per attempt"), simbolo: "timer")
                        .help(L.l("Ogni tentativo di scarico si ferma dopo \(Quando.tetto(tetto)). I tentativi sono tre.", "Each download attempt stops after \(Quando.tetto(tetto)). There are three attempts."))
                }
            }
            if aperta {
                CorpoRegoleFonte(fonte: fonte)
                    .transition(.opacity)
            }
        }
        .scheda()
    }
}

struct CorpoRegoleFonte: View {
    let fonte: RegoleFonte
    @Environment(Store.self) private var store

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            if !fonte.con_regole {
                Label(L.l("Le regole di questa fonte non sono ancora scritte.", "This source's rules are not written yet."), systemImage: Simbolo.attenzione)
                    .foregroundStyle(Salute.attenzione.colore)
            }
            if fonte.a_mano && !fonte.come_a_mano.isEmpty { Paragrafo(titolo: L.l("Come entra", "How it enters"), testo: fonte.come_a_mano) }
            if !fonte.cosa_scarica.isEmpty { Paragrafo(titolo: L.l("Cosa scarica", "What it downloads"), testo: fonte.cosa_scarica) }
            if !fonte.incrementale.isEmpty { Paragrafo(titolo: L.l("Come evita di riscaricare", "How it avoids re-downloading"), testo: fonte.incrementale) }
            if !fonte.cosa_salta.isEmpty { Puntato(titolo: L.l("Cosa salta", "What it skips"), voci: fonte.cosa_salta) }
            if !fonte.limiti.isEmpty { Puntato(titolo: L.l("Limiti", "Limits"), voci: fonte.limiti) }
            RegoleDiOwner(regole: fonte.regole_di_owner)
            if !fonte.passi.isEmpty { Tabellina(titolo: L.l("Come gira, letto adesso dal codice", "How it runs, read now from the code"), voci: voci) }
            PerChiRipara {
                Elenco(titolo: L.l("Dove scrive", "Where it writes"), voci: fonte.dove_scrive)
                Elenco(titolo: fonte.passi.count > 1 ? L.l("Comandi", "Commands") : L.l("Comando", "Command"), voci: fonte.passi.map(\.comando))
                Elenco(titolo: L.l("Errori che l'app riconosce", "Errors the app recognizes"), voci: fonte.errori)
                Elenco(titolo: L.l("Prove nel codice", "Tests in the code"), voci: fonte.prove)
                if !fonte.note.isEmpty { Elenco(titolo: L.l("Note", "Notes"), voci: [fonte.note]) }
            }
        }
    }

    private var voci: [Voce] {

        let tetti = store.stato?.tetti?.valore
        var v: [Voce] = fonte.passi.map { p in
            if let f = tetti?["l0:\(p.nome)"]?.frase {
                return Voce(etichetta: p.nome, valore: L.l("\(f), \(fonte.tentativi) tentativi", "\(f), \(fonte.tentativi) attempts"))
            }
            return Voce(etichetta: p.nome, valore: L.l("fino a \(Quando.tetto(p.tetto_s)), \(fonte.tentativi) tentativi", "up to \(Quando.tetto(p.tetto_s)), \(fonte.tentativi) attempts"))
        }
        if let valore = fonte.corsia_vista?.valore?.valore, !valore.isEmpty {
            v.append(Voce(etichetta: L.l("Corsia", "Lane"), valore: valore))
        } else {
            v.append(Voce(etichetta: L.l("Corsia", "Lane"), valore: fonte.corsia == "base" ? L.l("con le altre fonti, in fila", "with the other sources, in line") : L.l("sua, accanto alle altre", "its own, alongside the others")))
        }
        v.append(Voce(etichetta: L.l("Da sola durante un full run", "On its own during a full run"), valore: fonte.leggera ? L.l("sì", "yes") : L.l("no, aspetta che finisca", "no, waits for it to finish")))
        if !fonte.natura.isEmpty { v.append(Voce(etichetta: L.l("Come arriva", "How it arrives"), valore: fonte.natura)) }
        if let r = fonte.ritmo_giorni { v.append(Voce(etichetta: L.l("Va guardata dopo", "Should be checked after"), valore: r == 1 ? L.l("un giorno", "one day") : L.l("\(r) giorni", "\(r) days"))) }
        return v
    }
}



struct ElencoRegoleStadi: View {
    let regole: Regole
    let stato: Stato
    @Environment(Store.self) private var store

    var body: some View {
        let stadi = regole.stadi.filter { !store.soloDaSistemare || $0.regole_di_owner.contains(where: EsitoRegola.daSistemare) }
        if stadi.isEmpty {
            Text(L.l("Nessuno step ha regole da sistemare.", "No step has rules to fix.")).foregroundStyle(.secondary).scheda()
        }

        ForEach(stato.fasi) { fase in
            let dentro = stadi.filter { fase.stadi.contains($0.id) }
            if !dentro.isEmpty {
                VStack(alignment: .leading, spacing: 10) {
                    TitoloGruppo(titolo: fase.nome, conteggio: "\(dentro.count)") {
                        Text(fase.etichetta).font(.callout).foregroundStyle(.secondary)
                    }
                    ForEach(dentro) { s in CartaRegoleStadio(stadio: s).id("stadio:\(s.id)") }
                }
            }
        }
        let fuori = stadi.filter { s in !stato.fasi.contains(where: { $0.stadi.contains(s.id) }) }
        if !fuori.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                TitoloGruppo(titolo: L.l("Altri step", "Other steps"), conteggio: "\(fuori.count)")
                ForEach(fuori) { s in CartaRegoleStadio(stadio: s).id("stadio:\(s.id)") }
            }
        }
    }
}

struct CartaRegoleStadio: View {
    let stadio: RegoleStadio
    @Environment(Store.self) private var store

    private var chiave: String { "stadio:\(stadio.id)" }




    private var aiutoModelli: String {
        if store.stato?.azioni.runUnico == true,
           let f = store.stato?.guida?.legenda.first(where: { $0.simbolo == "a_pagamento" })?.frase, !f.isEmpty {
            return f
        }


        if ModoSpesa.corrente == .chiave {
            return L.l("Chiama il modello a consumo. Parte solo con la Full run completa, quando lo scegli tu.", "Calls the model on a metered basis. It starts only with the Complete full run, when you choose it.")
        }
        return L.l("Legge i testi col modello sugli abbonamenti. Parte solo con la Full run completa, quando lo scegli tu.", "Reads the texts with the model using your subscriptions. It starts only with the Complete full run, when you choose it.")
    }

    var body: some View {
        let aperta = store.regoleAperte.contains(chiave)
        VStack(alignment: .leading, spacing: 14) {
            TestaCarta(aperta: aperta, chiave: chiave, titolo: stadio.nome,
                       sotto: stadio.frase.isEmpty ? primaFrase(stadio.cosa_fa) : stadio.frase, conteggio: stadio.conteggio) {
                Image(systemName: stadio.numero <= 50 ? "\(stadio.numero).circle.fill" : "circle.fill")
                    .font(.system(size: 26))
                    .foregroundStyle(stadio.pagato ? Color.purple : Color.secondary)
                    .frame(width: 32)
            } distintivi: {
                Etichetta(testo: stadio.strato)
                if stadio.pagato { Distintivo.aPagamento.help(aiutoModelli) }
                if let tetto = stadio.tetto_s {
                    Distintivo(testo: L.l("fino a \(Quando.tetto(tetto))", "up to \(Quando.tetto(tetto))"), simbolo: "timer")
                        .help(L.l("Se dura più di \(Quando.tetto(tetto)) lo step si ferma e riprova.", "If it lasts more than \(Quando.tetto(tetto)) the step stops and retries."))
                }
            }
            if aperta {
                CorpoRegoleStadio(stadio: stadio)
                    .transition(.opacity)
            }
        }
        .scheda()
    }
}

struct CorpoRegoleStadio: View {
    let stadio: RegoleStadio
    @Environment(Store.self) private var store

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            if stadio.fuori_ciclo {
                HStack(spacing: Spazio.fratelli) {
                    Text(L.l("Lo scarico ha le regole fonte per fonte.", "The download has rules source by source.")).foregroundStyle(.secondary)
                    Button(L.l("Vai alle fonti", "Go to sources")) { store.vistaRegole = .fonti }
                        .buttonStyle(.link)
                }
            }
            if !stadio.con_regole {
                Label(L.l("Le regole di questo step non sono ancora scritte.", "This step's rules are not written yet."), systemImage: Simbolo.attenzione)
                    .foregroundStyle(Salute.attenzione.colore)
            }
            if !stadio.cosa_fa.isEmpty { Paragrafo(titolo: L.l("Cosa fa", "What it does"), testo: stadio.cosa_fa) }
            if !stadio.incrementale.isEmpty { Paragrafo(titolo: L.l("Rifà tutto o solo il nuovo", "Redoes everything or only the new"), testo: stadio.incrementale) }
            if !stadio.memoria.isEmpty { Paragrafo(titolo: L.l("Memoria del Mac", "Mac memory"), testo: stadio.memoria) }
            if !stadio.se_fallisce.isEmpty { Paragrafo(titolo: L.l("Se non chiude", "If it doesn't close"), testo: stadio.se_fallisce) }
            if !stadio.dipende_da.isEmpty { Paragrafo(titolo: L.l("Da cosa dipende", "What it depends on"), testo: stadio.dipende_da) }
            if !stadio.chi_lo_usa.isEmpty { Paragrafo(titolo: L.l("Chi lo usa", "Who uses it"), testo: stadio.chi_lo_usa) }
            if !stadio.spesa.isEmpty {
                VStack(alignment: .leading, spacing: 6) {

                    Label(ParoleDati.frase("modelli_voci_titolo") ?? L.l("Coi modelli", "With the models"),
                          systemImage: Simbolo.aPagamento)
                        .font(Testo.secondario.weight(.semibold)).foregroundStyle(.purple)
                    ForEach(stadio.spesa, id: \.self) { v in
                        VStack(alignment: .leading, spacing: 2) {
                            Text(v.voce).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                            Text(v.testo).fixedSize(horizontal: false, vertical: true).textSelection(.enabled)
                        }
                    }
                }
                .padding(10)
                .background(Color.purple.opacity(0.08), in: RoundedRectangle(cornerRadius: Raggio.piccolo))
            }
            RegoleDiOwner(regole: stadio.regole_di_owner)
            Tabellina(titolo: L.l("Come gira, letto adesso dal codice", "How it runs, read now from the code"), voci: voci)
            PerChiRipara {
                Elenco(titolo: "Script", voci: [stadio.script, stadio.argomenti].filter { !$0.isEmpty })
                Elenco(titolo: L.l("Legge", "Reads"), voci: stadio.legge)
                Elenco(titolo: L.l("Scrive", "Writes"), voci: stadio.scrive)
                Elenco(titolo: L.l("Prove nel codice", "Tests in the code"), voci: stadio.prove)
                if !stadio.note.isEmpty { Elenco(titolo: L.l("Note", "Notes"), voci: [stadio.note]) }
                Text("\(stadio.nome_tecnico) · \(stadio.id)").font(Testo.log).foregroundStyle(.secondary).textSelection(.enabled)
            }
        }
    }

    private var voci: [Voce] {
        var v = [Voce(etichetta: "Step", valore: L.l("\(stadio.numero) di \(store.regole?.stadi.count ?? 0)", "\(stadio.numero) of \(store.regole?.stadi.count ?? 0)"))]
        v.append(Voce(etichetta: L.l("Gira in", "Runs in"), valore: stadio.perimetri.isEmpty ? L.l("nessun run della rilettura", "no re-read run") : stadio.perimetri.joined(separator: ", ")))


        if let etichetta = TettoStep.etichetta, let f = store.stato?.tetti?.valore?[stadio.id]?.frase {
            v.append(Voce(etichetta: etichetta, valore: f))
        } else if let t = stadio.tetto_s {
            v.append(Voce(etichetta: L.l("Tetto", "Cap"), valore: stadio.strato == "L1" ? L.l("\(Quando.tetto(t)) per script, Drive di più", "\(Quando.tetto(t)) per script, Drive more") : Quando.tetto(t)))
        }




        let siModelli = (store.stato?.azioni.runUnico == true ? ParoleDati.frase("regole_coi_modelli_si") : nil)
            ?? (ModoSpesa.corrente == .chiave
                ? L.l("sì, solo con la tua conferma della spesa", "yes, only with your spend confirmation")
                : L.l("sì, sugli abbonamenti, quando lo scegli", "yes, using your subscriptions, when you choose it"))
        v.append(Voce(etichetta: L.l("Coi modelli", "With models"), valore: stadio.coi_modelli_frase ?? (stadio.pagato ? siModelli : "no")))
        return v
    }
}



struct ElencoRegoleGenerali: View {
    let regole: Regole
    @Environment(Store.self) private var store

    var body: some View {
        let elenco = regole.generali.filter { !store.soloDaSistemare || EsitoRegola.daSistemare($0) }
        if regole.generali.isEmpty {
            Text(L.l("Le regole generali non sono ancora scritte.", "The general rules are not written yet.")).foregroundStyle(.secondary).scheda()
        } else if elenco.isEmpty {
            Text(L.l("Nessuna regola generale da sistemare.", "No general rule to fix.")).foregroundStyle(.secondary).scheda()
        } else {
            VStack(alignment: .leading, spacing: 10) {
                TitoloGruppo(titolo: L.l("Valgono per tutta la pipeline", "Apply to the whole pipeline"), conteggio: "\(elenco.count)")
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(Array(elenco.enumerated()), id: \.offset) { i, r in
                        if i > 0 { Separatore() }
                        RigaRegola(regola: r, grande: true)
                            .padding(.horizontal, 16)
                            .padding(.vertical, 12)
                    }
                }
                .scheda(interno: 0)
            }
        }
    }
}




struct TestaCarta<Icona: View, Distintivi: View>: View {
    let aperta: Bool
    let chiave: String
    let titolo: String
    let sotto: String
    let conteggio: [String: Int]
    @ViewBuilder var icona: () -> Icona
    @ViewBuilder var distintivi: () -> Distintivi
    @Environment(Store.self) private var store
    @Environment(\.accessibilityReduceMotion) private var ridotto

    var body: some View {
        Button {
            withAnimation(Movimento.cambio(ridotto)) {
                if aperta { store.regoleAperte.remove(chiave) } else { store.regoleAperte.insert(chiave) }
            }
        } label: {
            VStack(alignment: .leading, spacing: 8) {
                HStack(alignment: .center, spacing: 12) {
                    icona()
                    VStack(alignment: .leading, spacing: 2) {
                        Text(titolo).font(.headline)
                        if !sotto.isEmpty {
                            Text(sotto).font(Testo.secondario).foregroundStyle(.secondary)
                                .lineLimit(aperta ? nil : 2)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                    }
                    Spacer(minLength: Spazio.fratelli)
                    ContoRegole(conteggio: conteggio)
                    Image(systemName: "chevron.right")
                        .rotationEffect(.degrees(aperta ? 90 : 0))
                        .foregroundStyle(.secondary)
                }
                FlowDistintivi { distintivi() }
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityHint(aperta ? L.l("Chiude le regole", "Closes the rules") : L.l("Apre le regole", "Opens the rules"))
    }
}


struct ContoRegole: View {
    let conteggio: [String: Int]

    var body: some View {
        HStack(spacing: 8) {
            ForEach(["sì", "in parte", "no"], id: \.self) { esito in
                let n = conteggio[esito] ?? 0
                if n > 0 {
                    let s = EsitoRegola.segnale(esito)
                    HStack(spacing: 3) {
                        Image(systemName: s.simbolo).foregroundStyle(s.salute.colore)
                        Text("\(n)").monospacedDigit()
                    }


                    .help(L.l("\(n) \(n == 1 ? "regola" : "regole") \(s.parola == "rispettata" ? (n == 1 ? "rispettata" : "rispettate") : (s.parola == "non rispettata" ? (n == 1 ? "non rispettata" : "non rispettate") : s.parola))",
                              "\(n) \(n == 1 ? "rule" : "rules") \(s.parola)"))
                }
            }
        }
        .font(.subheadline)
    }
}


struct FlowDistintivi<Contenuto: View>: View {
    @ViewBuilder var contenuto: () -> Contenuto

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 6) { contenuto() }
            VStack(alignment: .leading, spacing: 4) { contenuto() }
        }
    }
}


struct RegoleDiOwner: View {
    let regole: [RegolaDiOwner]
    @Environment(Store.self) private var store

    var body: some View {
        let elenco = regole.filter { !store.soloDaSistemare || EsitoRegola.daSistemare($0) }
        if !elenco.isEmpty {
            VStack(alignment: .leading, spacing: 6) {
                Text(L.l("Le tue regole", "Your rules")).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(Array(elenco.enumerated()), id: \.offset) { i, r in
                        if i > 0 { Separatore() }
                        RigaRegola(regola: r, grande: false).padding(10)
                    }
                }
                .background(Superficie.riquadro, in: RoundedRectangle(cornerRadius: Raggio.piccolo))
            }
        }
    }
}

struct RigaRegola: View {
    let regola: RegolaDiOwner
    let grande: Bool
    @State private var prova = false

    var body: some View {
        let s = EsitoRegola.segnale(regola.rispettata)
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            Image(systemName: s.simbolo).foregroundStyle(s.salute.colore).help(s.parola)
            VStack(alignment: .leading, spacing: 4) {
                Text(regola.regola)
                    .font(grande ? .body.weight(.semibold) : .body)
                    .fixedSize(horizontal: false, vertical: true)
                    .textSelection(.enabled)
                if !regola.perche.isEmpty {
                    Text(regola.perche).font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                HStack(spacing: 6) {
                    Text(s.parola.prima()).foregroundStyle(s.salute == .neutra ? Color.secondary : s.salute.colore)
                    if !regola.quando.isEmpty { Text(L.l("· dal \(Quando.giorno(regola.quando))", "· since \(Quando.giorno(regola.quando))")).foregroundStyle(.secondary) }
                    if !regola.prova.isEmpty || !regola.fonte.isEmpty {
                        Button(prova ? L.l("Nascondi da dove viene", "Hide where it comes from") : L.l("Da dove viene e la prova", "Where it comes from and the proof")) { prova.toggle() }
                            .buttonStyle(.link)
                    }
                }
                .font(Testo.secondario)
                if prova {
                    VStack(alignment: .leading, spacing: 4) {
                        if !regola.fonte.isEmpty { Text(regola.fonte) }
                        if !regola.prova.isEmpty { Text(regola.prova).font(Testo.log) }
                        if !regola.dove_nel_codice.isEmpty { Text(regola.dove_nel_codice).font(Testo.log) }
                    }
                    .font(Testo.secondario)
                    .foregroundStyle(.secondary)
                    .textSelection(.enabled)
                    .fixedSize(horizontal: false, vertical: true)
                }
            }
            Spacer(minLength: 0)
        }
        .accessibilityElement(children: .contain)
    }
}

struct Puntato: View {
    let titolo: String
    let voci: [String]

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(titolo).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
            ForEach(Array(voci.enumerated()), id: \.offset) { _, v in
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Text("•").foregroundStyle(.secondary)
                    Text(v.prima()).fixedSize(horizontal: false, vertical: true).textSelection(.enabled)
                }
            }
        }
    }
}


struct PerChiRipara<Contenuto: View>: View {
    @ViewBuilder var contenuto: () -> Contenuto

    var body: some View {
        DisclosureGroup(L.l("Per chi ripara, file e prove", "For whoever fixes it, files and tests")) {
            VStack(alignment: .leading, spacing: 10) { contenuto() }
                .padding(.top, 6)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        .font(Testo.secondario)
    }
}

struct Elenco: View {
    let titolo: String
    let voci: [String]

    var body: some View {
        if !voci.isEmpty {
            VStack(alignment: .leading, spacing: 3) {
                Text(titolo).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                ForEach(Array(voci.enumerated()), id: \.offset) { _, v in
                    Text(v).font(Testo.log).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                        .textSelection(.enabled)
                }
            }
        }
    }
}


func primaFrase(_ testo: String) -> String {
    guard let fine = testo.firstIndex(where: { ".!?".contains($0) }) else { return testo }
    return String(testo[...fine])
}




struct ComeLavoraFonte: View {
    let id: String
    @Environment(Store.self) private var store

    var body: some View {
        Group {
            if let f = store.regole?.fonti.first(where: { $0.id == id }), f.con_regole {
                VStack(alignment: .leading, spacing: 6) {
                    Text(L.l("Come lavora", "How it works")).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                    if !f.incrementale.isEmpty { Text(f.incrementale).fixedSize(horizontal: false, vertical: true) }
                    if !f.cosa_salta.isEmpty {
                        Text(L.l("Salta \(f.cosa_salta.prefix(3).joined(separator: ", "))\(f.cosa_salta.count > 3 ? " e altro" : "").", "Skips \(f.cosa_salta.prefix(3).joined(separator: ", "))\(f.cosa_salta.count > 3 ? " and more" : "")."))
                            .font(Testo.secondario).foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    RigaVaiRegole(chiave: "fonte:\(f.id)", vista: .fonti, conteggio: f.conteggio)
                }
            }
        }
        .task { if store.regole == nil { await store.caricaRegole() } }
    }
}

struct ComeLavoraStadio: View {
    let id: String
    @Environment(Store.self) private var store

    var body: some View {
        Group {
            if let s = store.regole?.stadi.first(where: { $0.id == id }), s.con_regole {



                let lingua = store.stato?.pipelineMotore?.come_lavora?[id]
                let incrementale = lingua.map { $0.incrementale ?? "" } ?? s.incrementale
                let seFallisce = lingua.map { $0.se_fallisce ?? "" } ?? s.se_fallisce
                VStack(alignment: .leading, spacing: 6) {
                    Text(L.l("Come lavora", "How it works")).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
                    if !incrementale.isEmpty { Text(incrementale).fixedSize(horizontal: false, vertical: true) }
                    if !seFallisce.isEmpty {
                        Text(primaFrase(seFallisce)).font(Testo.secondario).foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    RigaVaiRegole(chiave: "stadio:\(s.id)", vista: .stadi, conteggio: s.conteggio)
                }
            }
        }
        .task { if store.regole == nil { await store.caricaRegole() } }
    }
}

struct RigaVaiRegole: View {
    let chiave: String
    let vista: VistaRegole
    let conteggio: [String: Int]
    @Environment(Store.self) private var store

    var body: some View {
        HStack(spacing: 8) {
            Button(L.l("Tutte le regole", "All the rules")) { store.apriRegola(chiave, vista: vista) }
                .buttonStyle(.link)
            ContoRegole(conteggio: conteggio)
        }
    }
}
