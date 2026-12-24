import Charts
import SwiftUI



























struct PaginaGenerale: View {
    let stato: Stato
    @Environment(Store.self) private var store




    static let runFinitoBeneResta = false

    var body: some View {
        let registro = store.registro(stato)
        let run = RunGenerale(stato: stato, store: store)



        let runInTesta = run.vivo || run.fermoAMeta || run.finitoConQualcosa || Self.runFinitoBeneResta
            || BancoOverview.runResta(store)

        let frase = run.fraseDiTesta(registro?.testa, registro: registro)
        let righe = righeDelVerdetto
        PaginaScorrevole(stato: stato, titolo: Sezione.generale.nome, sottotitolo: Sezione.generale.aiuto) {
            VStack(alignment: .leading, spacing: Spazio.sezioni) {
                if registro != nil, !frase.isEmpty {
                    VerdettoPagina(frase: frase, tono: tonoDelVerdetto(registro, righe: righe), righe: righe)
                } else if registro == nil {
                    if let muto = stato.pagina_generale?.valore?.muto, !muto.isEmpty {
                        Text(muto).font(.callout).foregroundStyle(.secondary)
                    }


                    if !store.avvisiInteri { Fasce(stato: stato, quali: .segno) }
                }
                FilaTiAspettano(numeri: BancoOverview.numeri(store) ?? NumeriOverview(store: store))
                if runInTesta { SchedaRunGenerale(stato: stato) }
                if registro != nil { RigheAttenzione(voci: store.avvisiAperti(stato)) }
                FiguraParti(stato: stato, registro: registro, passoDelRun: run.passoInCorso, runInPausa: run.inPausa)
                RigaAggiornamento(stato: stato)
                if !runInTesta { RigaUltimoRun(stato: stato) }
                if let registro { Chiusi(stato: stato, registro: registro) }
            }
        }
    }











    private func tonoDelVerdetto(_ registro: AvvisiRegistro?, righe: [RigaVerdetto]) -> String {
        let conti = stato.avvisi_conti?.valore ?? registro?.conti?.valore
        let degliAvvisi = (conti?.generale ?? 0) > 0 ? Tono(parola: conti?.peggiore) : .neutro
        func peso(_ t: Tono) -> Int { t == .errore ? 2 : t == .attenzione ? 1 : 0 }
        let peggiore = righe.map { Tono(parola: $0.tono) }.reduce(degliAvvisi) { peso($1) > peso($0) ? $1 : $0 }
        return peggiore.rawValue
    }


    private var righeDelVerdetto: [RigaVerdetto] {
        RegistroSezioni.prepara()
        for f in RegistroSezioni.inOverviewVerdetto {
            if let r = f(stato, store) { return [r] }
        }
        return []
    }
}





struct NumeriOverview: Decodable {
    var cose: Int? = nil
    var firme: Int? = nil

    var firme_letto: String? = nil
    var posta: Int? = nil
    var posta_guardare: Int? = nil
    var inspiration: Int? = nil
    var domande: Int? = nil



    var cose_letto: String? = nil
    var inspiration_letto: String? = nil

    init(cose: Int? = nil, firme: Int? = nil, firme_letto: String? = nil, posta: Int? = nil,
         posta_guardare: Int? = nil, inspiration: Int? = nil, domande: Int? = nil, cose_letto: String? = nil,
         inspiration_letto: String? = nil) {
        self.cose = cose
        self.firme = firme
        self.firme_letto = firme_letto
        self.posta = posta
        self.posta_guardare = posta_guardare
        self.inspiration = inspiration
        self.domande = domande
        self.cose_letto = cose_letto
        self.inspiration_letto = inspiration_letto
    }

    @MainActor init(store: Store) {
        cose = store.cose?.davanti
        cose_letto = store.cose?.letto
        firme = store.firme?.da_firmare
        firme_letto = store.firme?.letto
        posta = store.posta?.da_fare
        posta_guardare = store.posta?.da_guardare

        inspiration = store.inspiration.map(\.aspettanoInBarra)
        inspiration_letto = store.inspiration?.aggiornato
        domande = ZonaRegistrazioni.domandeInBarra
    }
}




private struct FilaTiAspettano: View {
    let numeri: NumeriOverview
    @Environment(Store.self) private var store

    var body: some View {
        let tessere = Self.tessere(numeri)
        if !tessere.isEmpty {
            VStack(alignment: .leading, spacing: Spazio.fratelli) {
                TitoloGruppo(titolo: parolaGenerale("titolo_ti_aspettano", L.l("Ti aspettano", "Waiting for you")))
                FilaTessere(tessere: tessere, tingi: false, noteACapo: true) { x in
                    guard let s = Sezione(rawValue: x.id) else { return nil }
                    return { store.vaiA(s) }
                }
            }
        }
    }





    private static func conNumero(_ chiave: String, _ n: Int, _ ripiego: String, uno: String, segno: String = "n") -> String {
        if n == 1 { return ParoleCornice.frase("generale", chiave + "_1") ?? uno }
        let t = ParoleCornice.frase("generale", chiave) ?? ripiego
        return t.replacingOccurrences(of: "{\(segno)}", with: Cifre.nellaLingua(n))
    }

    private static var nonLetto: String { parolaGenerale("tessera_firme_non_letto", L.l("Non ancora letto", "Not read yet")) }

    static func tessere(_ n: NumeriOverview) -> [DatiTessera] {
        var fuori: [DatiTessera] = []
        func aggiungi(_ s: Sezione, valore: String, nota: String? = nil, aiuto: String? = nil) {
            guard RegistroSezioni.conosce(s.rawValue) else { return }
            fuori.append(DatiTessera(id: s.rawValue, titolo: s.nome, valore: valore, nota: nota,
                                     aiuto: (aiuto ?? "").isEmpty ? nil : aiuto,
                                     azione: DatiTessera.Azione(tipo: "sezione", arg: s.rawValue)))
        }

        aggiungi(.cose, valore: n.cose.map { $0 == 0
            ? parolaGenerale("tessera_cose_zero", L.l("Nessuna davanti a te", "None in front of you"))
            : conNumero("tessera_cose", $0, L.l("{n} davanti a te", "{n} in front of you"),
                        uno: L.l("1 davanti a te", "1 in front of you")) } ?? nonLetto,
                 aiuto: n.cose == nil ? nil : n.cose_letto)
        aggiungi(.firme, valore: n.firme.map { $0 == 0
            ? parolaGenerale("tessera_firme_zero", L.l("Niente da firmare", "Nothing to sign"))
            : conNumero("tessera_firme", $0, L.l("{n} contratti", "{n} contracts"),
                        uno: L.l("1 contratto", "1 contract")) } ?? nonLetto,
                 nota: n.firme == nil ? nil : n.firme_letto)
        if let p = n.posta {
            let g = n.posta_guardare ?? 0
            let valore = p == 0 ? parolaGenerale("tessera_posta_zero", L.l("Gmail ha le regole dell'elenco", "Gmail matches the list"))
                : conNumero("tessera_posta", p, L.l("{n} cambi", "{n} changes"), uno: L.l("1 cambio", "1 change"))
            let nota = g > 0 ? conNumero("tessera_posta_guardare", g, L.l("{m} caselle da guardare", "{m} mailboxes to check"),
                                         uno: L.l("1 casella da guardare", "1 mailbox to check"), segno: "m")
                : (p > 0 ? parolaGenerale("tessera_posta_nota", L.l("da portare su Gmail", "to push to Gmail")) : nil)
            aggiungi(.posta, valore: valore, nota: nota)
        } else {
            aggiungi(.posta, valore: nonLetto)
        }
        aggiungi(.inspiration, valore: n.inspiration.map { $0 == 0
            ? parolaGenerale("tessera_inspiration_zero", L.l("Nessuno spunto ti aspetta", "None waiting for you"))
            : conNumero("tessera_inspiration", $0, L.l("{n} aspettano te", "{n} waiting for you"),
                        uno: L.l("1 aspetta te", "1 waiting for you")) } ?? nonLetto,
                 aiuto: n.inspiration == nil ? nil : n.inspiration_letto)
        aggiungi(.plaud, valore: n.domande.map { $0 == 0
            ? parolaGenerale("tessera_audio_zero", L.l("Nessuna domanda per te", "No questions for you"))
            : conNumero("tessera_audio", $0, L.l("{n} domande per te", "{n} questions for you"),
                        uno: L.l("1 domanda per te", "1 question for you")) } ?? nonLetto)

        if fuori.contains(where: { !($0.nota ?? "").isEmpty }) {
            fuori = fuori.map { t in
                var t = t
                if (t.nota ?? "").isEmpty { t.nota = " " }
                return t
            }
        }
        return fuori
    }
}



private struct RigheAttenzione: View {
    let voci: [VoceAvviso]
    @Environment(Store.self) private var store
    private let tetto = 3

    var body: some View {
        if !voci.isEmpty {
            VStack(alignment: .leading, spacing: Spazio.fratelli) {

                let gruppo = Store.parolaAvvisi("gruppo")
                if !gruppo.isEmpty { TitoloGruppo(titolo: gruppo, conteggio: Cifre.nellaLingua(voci.count)) }
                let tutte = store.generaleAperti.contains("altri")
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(Array((tutte ? voci : Array(voci.prefix(tetto))).enumerated()), id: \.element.id) { i, voce in
                        if i > 0 { Divider().padding(.leading, 30) }
                        RigaAvviso(voce: voce)
                    }
                    let altre = voci.count - tetto
                    if altre > 0, !tutte {
                        let parola = Self.altre(altre)
                        if !parola.isEmpty {
                            Divider().padding(.leading, 30)
                            Button(parola) { store.generaleAperti.insert("altri") }
                                .buttonStyle(.link)
                                .padding(.leading, 30)
                                .padding(.vertical, 8)
                        }
                    }
                }
                .scheda(interno: 12)
            }
        }
    }




    static func altre(_ n: Int) -> String {
        let molte = Store.parolaAvvisi("altri", ["n": Cifre.nellaLingua(n)])
        guard n == 1 else { return molte }
        let una = Store.parolaAvvisi("altri_1")
        if !una.isEmpty { return una }
        return molte.isEmpty ? "" : L.l("e un altro", "and 1 more")
    }
}


private struct RigaAvviso: View {
    let voce: VoceAvviso

    var body: some View {

        ViewThatFits(in: .horizontal) {
            HStack(alignment: .center, spacing: Spazio.interno) {
                testo
                Spacer(minLength: Spazio.griglia)
                HStack(spacing: Spazio.fratelli) { PulsantiAvviso(voce: voce) }.fixedSize()
            }
            VStack(alignment: .leading, spacing: Spazio.fratelli) {
                testo
                HStack(spacing: Spazio.fratelli) { PulsantiAvviso(voce: voce) }.padding(.leading, 30)
            }
        }
        .padding(.vertical, 8)
    }

    private var testo: some View {
        HStack(alignment: .firstTextBaseline, spacing: Spazio.interno) {
            Image(systemName: voce.salute.simbolo)
                .foregroundStyle(voce.salute.colore)
                .frame(width: Spazio.colonnaSimbolo)
            VStack(alignment: .leading, spacing: Spazio.righeTesto) {
                Text(voce.titolo ?? "").fontWeight(.semibold)
                if let t = voce.testo, !t.isEmpty {
                    Text(t).font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
            }
        }
    }
}










private struct FiguraParti: View {
    let stato: Stato
    let registro: AvvisiRegistro?

    var passoDelRun: String? = nil

    var runInPausa = false
    @Environment(Store.self) private var store



    static let areeDelRun: Set<String> = ["dati"]

    static let colonnaNomi: CGFloat = 260



    var body: some View {
        let celle = stato.aree?.valore?.voci ?? []
        let estese = Self.righeEstese(stato)
        let adesso = Self.adesso(stato, registro)
        let dominio = adesso.addingTimeInterval(-7 * 86_400)...adesso
        let corsie = corsieDegliAvvisi(dominio)
        let conCorsie = corsie != nil || estese.contains { $0.corsia != nil }
        if !celle.isEmpty || !estese.isEmpty {
            VStack(alignment: .leading, spacing: Spazio.fratelli) {
                TitoloGruppo(titolo: parolaGenerale("titolo_come_sta", L.l("Come sta ogni parte", "How each part is doing"))) {
                    if conCorsie {
                        Text(parolaGenerale("figura_corsia", L.l("Ultimi 7 giorni", "Last 7 days")))
                            .font(Testo.secondario).foregroundStyle(.secondary)
                    }
                }
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(Array(celle.enumerated()), id: \.element.id) { i, cella in
                        if i > 0 { Divider() }
                        rigaCella(cella, corsia: corsie.map { $0[cella.area] ?? [] }, dominio: dominio)
                    }
                    ForEach(Array(estese.enumerated()), id: \.element.id) { i, riga in
                        if i > 0 || !celle.isEmpty { Divider() }
                        rigaEstesa(riga, dominio: dominio)
                    }
                    if conCorsie { AsseDeiGiorni(dominio: dominio) }
                }
                .scheda(interno: 12)




                if let corsie, corsie.values.allSatisfy({ $0.allSatisfy(\.nascosto) }) {
                    let soloNascosti = corsie.values.contains { !$0.isEmpty }
                    Text(soloNascosti ? parolaGenerale("figura_solo_nascosti", parolaGenerale("figura_vuota",
                                                       L.l("Nessun avviso in 7 giorni", "No alerts in 7 days")))
                         : parolaGenerale("figura_vuota", L.l("Nessun avviso in 7 giorni", "No alerts in 7 days")))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                }
            }
        }
    }



    static func adesso(_ stato: Stato, _ registro: AvvisiRegistro?) -> Date {
        var a = Quando.data(stato.generato) ?? Date()
        for v in registro?.tutte ?? [] { if let d = Quando.data(v.primo_visto), d > a { a = d } }
        for p in registro?.chiusi ?? [] { if let d = Quando.data(p.chiuso_il), d > a { a = d } }
        return a
    }


    @MainActor static func righeEstese(_ stato: Stato) -> [RigaParte] {
        RegistroSezioni.prepara()
        return RegistroSezioni.inOverviewParti.compactMap { $0(stato) }
    }




    private func corsieDegliAvvisi(_ dominio: ClosedRange<Date>) -> [String: [TrattoCorsia]]? {
        guard let registro else { return nil }
        let aperte = registro.tutte.filter(\.aperta)


        let nascoste = registro.tutte.filter(\.nascosta)
        let passati = registro.chiusi
        let conData = (aperte + nascoste).contains { $0.primo_visto != nil } || passati.contains { $0.primo_visto != nil }
        if !(aperte.isEmpty && nascoste.isEmpty && passati.isEmpty), !conData { return nil }
        var fuori: [String: [TrattoCorsia]] = [:]
        func metti(_ area: String?, _ id: String, _ da: Date?, _ a: Date?, _ gravita: String?, _ titolo: String?,
                   chiuso: Bool = false, nascosto: Bool = false) {
            guard let area, var da, let a, a >= dominio.lowerBound, da <= dominio.upperBound else { return }



            if chiuso, a.timeIntervalSince(da) < TrattoCorsia.minimo {
                da = a.addingTimeInterval(-TrattoCorsia.minimo)
            }
            let fine = max(a, da.addingTimeInterval(TrattoCorsia.minimo))
            let tono = nascosto ? Tono.neutro
                : gravita == "errore" ? Tono.errore : gravita == "attenzione" ? Tono.attenzione : Tono.neutro
            fuori[area, default: []].append(TrattoCorsia(id: id, da: max(da, dominio.lowerBound),
                                                         a: min(fine, dominio.upperBound),
                                                         tono: tono.rawValue, aiuto: titolo ?? "",
                                                         chiuso: chiuso, nascosto: nascosto))
        }





        let ultimoInizio = dominio.upperBound.addingTimeInterval(-TrattoCorsia.minimo)
        for v in aperte + nascoste {
            let da = min(Quando.data(v.primo_visto ?? v.serie) ?? ultimoInizio, ultimoInizio)
            metti(v.area, (v.nascosta ? "nascosto:" : "") + v.id, da, dominio.upperBound, v.gravita, v.titolo,
                  nascosto: v.nascosta)
        }
        for p in passati {
            metti(p.area, "passato:" + p.id, Quando.data(p.primo_visto ?? p.serie), Quando.data(p.chiuso_il), p.gravita, p.titolo,
                  chiuso: true)
        }

        func peso(_ t: TrattoCorsia) -> Int { t.tono == Tono.errore.rawValue ? 2 : t.tono == Tono.attenzione.rawValue ? 1 : 0 }
        return fuori.mapValues { $0.sorted { peso($0) < peso($1) } }
    }



    private func rigaCella(_ cella: CellaAreaAvvisi, corsia: [TrattoCorsia]?, dominio: ClosedRange<Date>) -> some View {
        let sezione = cella.sezione.flatMap(Sezione.init(rawValue:))
        let nome = cella.nome?.nonVuoto ?? sezione?.nome ?? cella.area









        let salute = Salute(motore: cella.salute ?? "ok")
        let colRun = passoDelRun != nil && Self.areeDelRun.contains(cella.area) && salute == .ok
        return Button {
            if let sezione { store.vaiA(sezione) }
        } label: {
            RigaDellaFigura(corsia: corsia, dominio: dominio) {
                if colRun && !runInPausa {
                    ProgressView().controlSize(.mini)
                } else {
                    Image(systemName: colRun ? "pause.circle.fill" : salute.simbolo)
                        .foregroundStyle(colRun || salute == .ok ? Salute.neutra.colore : salute.colore)
                }
            } testo: {
                Text(nome).font(Testo.nome)


                Text(Self.conSeparatore([
                    colRun ? (runInPausa ? parolaGenerale("cella_run_pausa", L.l("in pausa col run", "paused with the run"))
                                         : parolaGenerale("cella_run_vivo", L.l("si stanno aggiornando", "updating")))
                           : (cella.frase ?? ""),
                    colRun ? (passoDelRun ?? "") : "",
                    cella.frase_nascosti ?? "",
                ]))
                .monospacedDigit()
                .font(Testo.secondario).foregroundStyle(.secondary)
            }
        }
        .buttonStyle(.plain)
        .help(Store.parolaAvvisi("aiuto_cella", ["sezione": nome]))
    }


    private func rigaEstesa(_ r: RigaParte, dominio: ClosedRange<Date>) -> some View {
        let tono = Tono(parola: r.dati.tono)
        return Button {
            r.apri?(store)
        } label: {
            RigaDellaFigura(corsia: r.corsia, dominio: dominio, dal: r.dal) {
                Image(systemName: r.vecchio ? "clock.badge.exclamationmark" : tono == .neutro ? Salute.ok.simbolo : Salute.attenzione.simbolo)
                    .foregroundStyle(tono == .neutro ? Salute.neutra.colore : tono.colore)
            } testo: {
                Text(r.dati.titolo).font(Testo.nome)




                Text(Self.conSeparatore([r.dati.valore, r.dati.nota ?? ""]))
                    .foregroundStyle(.secondary)
                    .font(Testo.secondario)
            }
        }
        .buttonStyle(.plain)
        .disabled(r.apri == nil)
        .help(r.dati.aiuto ?? "")
    }



    static func conSeparatore(_ pezzi: [String]) -> String {
        pezzi.map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }.joined(separator: " · ")
    }
}


private struct RigaDellaFigura<Segno: View, Righe: View>: View {
    let corsia: [TrattoCorsia]?
    let dominio: ClosedRange<Date>
    var dal: (frase: String, giorno: Date)? = nil
    @ViewBuilder let simbolo: () -> Segno
    @ViewBuilder let testo: () -> Righe

    var body: some View {
        HStack(alignment: .center, spacing: Spazio.interno) {
            HStack(alignment: .firstTextBaseline, spacing: Spazio.fratelli) {
                simbolo().frame(width: Spazio.colonnaSimbolo)
                VStack(alignment: .leading, spacing: Spazio.righeTesto) { testo() }
                    .lineLimit(1)
            }

            .frame(minWidth: FiguraParti.colonnaNomi, maxWidth: corsia == nil ? .infinity : FiguraParti.colonnaNomi,
                   alignment: .leading)
            if let corsia {
                CorsiaSetteGiorni(tratti: corsia, dominio: dominio, dal: dal)
            }
        }
        .padding(.vertical, 8)
        .contentShape(Rectangle())
    }
}






private struct CorsiaSetteGiorni: View {
    let tratti: [TrattoCorsia]
    let dominio: ClosedRange<Date>
    var dal: (frase: String, giorno: Date)? = nil


    static let postoMinimoDal = 0.25

    static let tenueChiusi = 0.4


    private var dalAVista: (frase: String, giorno: Date)? {
        guard let dal, dal.giorno > dominio.lowerBound else { return nil }
        let tot = dominio.upperBound.timeIntervalSince(dominio.lowerBound)
        return dal.giorno.timeIntervalSince(dominio.lowerBound) / tot >= Self.postoMinimoDal ? dal : nil
    }


    private var righeDeiGiorni: [Date] {
        let cal = Calendar.current
        var d = cal.startOfDay(for: dominio.lowerBound)
        if d < dominio.lowerBound { d = cal.date(byAdding: .day, value: 1, to: d) ?? d.addingTimeInterval(86_400) }
        var fuori: [Date] = []
        while d <= dominio.upperBound, fuori.count < 10 {
            if dalAVista.map({ d >= $0.giorno }) ?? true { fuori.append(d) }
            d = cal.date(byAdding: .day, value: 1, to: d) ?? d.addingTimeInterval(86_400)
        }
        return fuori
    }

    private var aiuto: String {
        var righe = tratti.map(\.aiuto).filter { !$0.isEmpty }
        if let dal, dalAVista == nil, dal.giorno > dominio.lowerBound { righe.insert(dal.frase, at: 0) }
        return righe.joined(separator: "\n")
    }

    var body: some View {
        Chart {

            RuleMark(x: .value("da", dominio.lowerBound)).opacity(0)

            if let dal = dalAVista {
                RectangleMark(xStart: .value("da", dominio.lowerBound), xEnd: .value("a", min(dal.giorno, dominio.upperBound)),
                              y: .value("riga", "corsia"), height: .fixed(14))
                    .foregroundStyle(.clear)
                    .annotation(position: .overlay, alignment: .leading) {
                        Text(dal.frase).font(.caption).foregroundStyle(.secondary).lineLimit(1)
                            .padding(.leading, Spazio.fratelli)
                    }
            }

            ForEach(tratti.filter { $0.a > dominio.lowerBound && $0.da < dominio.upperBound }) { t in
                RectangleMark(xStart: .value("da", max(t.da, dominio.lowerBound)),
                              xEnd: .value("a", min(t.a, dominio.upperBound)), y: .value("riga", "corsia"),
                              height: .fixed(10))
                    .foregroundStyle(Tono.colore(t.tono))


                    .opacity(t.chiuso ? Self.tenueChiusi : 1)
                    .cornerRadius(3)
            }
        }
        .chartXScale(domain: dominio)
        .chartYScale(domain: ["corsia"])
        .chartYAxis(.hidden)
        .chartXAxis {
            AxisMarks(values: righeDeiGiorni) { _ in
                AxisGridLine(stroke: StrokeStyle(lineWidth: 0.5)).foregroundStyle(Superficie.traccia)
            }
        }
        .chartLegend(.hidden)
        .chartPlotStyle { $0.clipped() }
        .frame(height: 26)
        .environment(\.locale, AsseMac.locale)
        .help(aiuto)

        .accessibilityLabel(aiuto.isEmpty ? parolaGenerale("figura_corsia", L.l("Ultimi 7 giorni", "Last 7 days"))
                                          : aiuto.replacingOccurrences(of: "\n", with: ", "))
    }
}


private struct AsseDeiGiorni: View {
    let dominio: ClosedRange<Date>

    var body: some View {
        HStack(spacing: Spazio.interno) {
            Color.clear.frame(width: FiguraParti.colonnaNomi, height: 1)
            Chart {
                RuleMark(x: .value("da", dominio.lowerBound)).opacity(0)
            }
            .chartXScale(domain: dominio)
            .chartYAxis(.hidden)
            .chartXAxis {
                AxisMarks(values: .stride(by: .day)) { _ in
                    AxisGridLine(stroke: StrokeStyle(lineWidth: 0.5)).foregroundStyle(Superficie.traccia)
                }
                AxisMarks(values: Self.etichette(dominio)) { _ in
                    AxisValueLabel(format: .dateTime.weekday(.abbreviated).day().locale(AsseMac.locale), anchor: .top)
                }
            }
            .chartPlotStyle { $0.frame(height: 1) }
            .frame(height: 22)
            .environment(\.locale, AsseMac.locale)
        }
        .accessibilityHidden(true)
    }





    static func etichette(_ dom: ClosedRange<Date>) -> [Date] {
        let cal = Calendar.current
        var d = cal.startOfDay(for: dom.lowerBound)
        var fuori: [Date] = []
        while d < dom.upperBound, fuori.count < 40 {
            let fine = cal.date(byAdding: .day, value: 1, to: d) ?? d.addingTimeInterval(86_400)
            let a = max(d, dom.lowerBound)
            let b = min(fine, dom.upperBound)
            let oggi = cal.isDate(d, inSameDayAs: dom.upperBound)
            if b.timeIntervalSince(a) >= (oggi ? 4 : 8) * 3600 {
                fuori.append(a.addingTimeInterval(b.timeIntervalSince(a) / 2))
            }
            d = fine
        }
        return fuori
    }
}




private struct RigaAggiornamento: View {
    let stato: Stato
    @Environment(Store.self) private var store
    @AppStorage(RigaModifiche.chiaveVersioneVista) private var versioneVista = ""

    var body: some View {
        if let r = stato.modifiche_riga?.valore, r.recente == true, let frase = r.frase, !frase.isEmpty,
           r.versione != versioneVista {
            let vedi = Store.parolaAvvisi("vedi")
            HStack(alignment: .center, spacing: Spazio.interno) {
                HStack(alignment: .firstTextBaseline, spacing: Spazio.interno) {
                    Image(systemName: "sparkles")
                        .foregroundStyle(.blue)
                        .frame(width: Spazio.colonnaSimbolo)
                    Text(frase).fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: Spazio.griglia)
                if !vedi.isEmpty {
                    Button(vedi) { store.modificheAperte = true }.fixedSize()
                }
            }
            .scheda(interno: 12)
        }
    }
}





@MainActor
struct RunGenerale {
    let stato: Stato
    let store: Store


    var app: Run? { stato.run_app.flatMap { $0.vivo ? $0 : nil } }

    var daFuori: Bool { app == nil && stato.da_fuori.attivo }
    var vivo: Bool { app != nil || daFuori }
    var comandi: ComandiRun? { app.flatMap { store.comandiRun ?? $0.comandi } }



    var inPausa: Bool {
        guard let c = comandi else { return false }
        return c.pausa.in_pausa ?? c.continua.possibile
    }




    var pausaChiesta: Bool { !inPausa && (comandi?.pausa.richiesta == true || comandi?.continua.possibile == true) }


    var fermoAMeta: Bool { !vivo && (stato.ripresa != nil || pagina?.testa?.salute == "errore") }






    var finitoConQualcosa: Bool {
        guard !vivo, let t = pagina?.testa else { return false }
        if t.salute == "attenzione" || t.salute == "errore" { return true }
        guard let a = t.azione else { return false }
        let rilettura = a.tipo == "modo" && (t.salute == "neutra" || t.salute == "ok")
        return !rilettura
    }




    func fraseDiTesta(_ delMotore: String?, registro: AvvisiRegistro? = nil) -> String {

        if let conto = registro?.testa_conto, !conto.isEmpty {
            let coda = registro?.testa_coda ?? ""
            return coda.isEmpty ? conto : "\(conto) \(coda)"
        }
        guard let t = delMotore, !t.isEmpty else { return "" }
        let coda: String
        if inPausa {
            coda = L.l("Il run è in pausa.", "The run is paused.")
        } else if vivo {
            coda = L.l("I dati si stanno aggiornando col run.", "The data is being updated by the run.")
        } else if fermoAMeta {
            coda = L.l("Il run si è fermato a metà.", "The run stopped halfway.")
        } else {
            return t
        }
        let prima = t.range(of: ". ").map { String(t[..<$0.lowerBound]) + "." } ?? t
        return "\(prima) \(coda)"
    }


    var frasePausaCorta: String {
        let f = comandi?.frase ?? ""
        guard !f.isEmpty else { return L.l("Il run è in pausa.", "The run is paused.") }
        return f.range(of: ". ").map { String(f[..<$0.lowerBound]) + "." } ?? f
    }

    var avanzamento: Avanzamento? {
        if let r = app { return store.runSeguito == r.run_id ? (store.avanzamento ?? r.avanzamento) : r.avanzamento }
        return daFuori ? stato.da_fuori.giro : nil
    }


    var corrente: Corrente? { avanzamento.flatMap { $0.dentro?.first?.corrente ?? $0.corrente } }


    var pagina: PaginaRunMotore? {
        guard let p = stato.paginaRun, p.testa != nil || p.barra?.vivo == true else { return nil }
        return p
    }



    var passoInCorso: String? {
        guard vivo else { return nil }

        if let b = pagina?.barra, b.vivo == true, let passo = b.passo { return passo }
        guard let b = pagina?.barra, b.vivo == true, let t = b.testa, !t.isEmpty else { return "" }
        return t.components(separatedBy: " · ").first ?? t
    }






    func paginaDellaScheda(_ p: PaginaRunMotore) -> PaginaRunMotore {
        var testa = p.testa
        var barra = p.barra


        if vivo, inPausa, let t = testa, t.in_pausa != true {
            testa = TestaMotore(simbolo: "pausa", salute: "neutra", titolo: frasePausaCorta, destra: t.destra,
                                righe: t.righe, azione: t.azione, perche_niente: t.perche_niente, niente: t.niente,
                                run_id: t.run_id, vivo: t.vivo, livelli: t.livelli, livelli_titolo: t.livelli_titolo)
            if let b = barra {
                let tratti = b.tratti.map { tr in
                    let chiuso = ["fatto", "non_chiuso", "saltato"].contains(tr.stato)
                    return TrattoFase(id: tr.id, nome: tr.nome, peso: tr.peso, stato: chiuso ? tr.stato : "da_fare",
                                      sotto: chiuso ? tr.sotto : "", aiuto: tr.aiuto, parte: chiuso ? tr.parte : nil)
                }
                barra = BarraMotore(nome: b.nome, tratti: tratti, adesso: nil, vivo: b.vivo, testa: b.testa, fine: "")
            }
        }




        return PaginaRunMotore(schema: p.schema, testa: testa, barra: barra, corsie: p.corsie,
                               passi_run_id: p.passi_run_id, passi: p.passi, stadi: p.stadi,
                               sottotitolo_pipeline: p.sottotitolo_pipeline, pulsanti: p.pulsanti, foglio: p.foglio,
                               conti_nomi: p.conti_nomi)
    }




    var stepZitto: Bool {
        guard let c = corrente else { return false }

        if let zitto = c.zitto { return zitto }
        return (c.al_lavoro ?? "").isEmpty && (c.ultimo_segno_s ?? 0) > 15 * 60
    }


    var apri: Azione? {
        stato.pagina_generale?.valore?.ultimo_run?.valore?.azione?.valore ?? stato.capsula?.azione?.valore
    }
}












struct SchedaRunGenerale: View {
    let stato: Stato
    @Environment(Store.self) private var store

    var body: some View {
        let r = RunGenerale(stato: stato, store: store)
        if let grezza = r.pagina, let t = grezza.testa {
            VStack(alignment: .leading, spacing: 14) {
                TestaEsito(pagina: r.paginaDellaScheda(grezza), accanto: AnyView(pulsanti(r, testa: t)))
                if r.vivo {
                    vivo(r)
                } else if let ripresa = stato.ripresa, t.azione?.tipo != "riprendi" {

                    Separatore()
                    SchedaRipresa(ripresa: ripresa, dentro: true)
                }
            }
            .scheda(interno: 18, tinta: tinta(r, testa: t))
        } else {
            diPrima(r)
        }
    }



    private func tinta(_ r: RunGenerale, testa t: TestaMotore) -> Color? {
        if r.vivo { return r.inPausa ? Salute.neutra.colore : Salute.inCorso.colore }
        let salute = Salute(motore: t.salute)
        return salute == .ok ? nil : salute.colore
    }


    private func pulsanti(_ r: RunGenerale, testa t: TestaMotore) -> some View {
        HStack(spacing: Spazio.fratelli) {
            if let app = r.app { PulsantePausa(run: app) }
            if let a = r.apri, !a.etichetta.isEmpty {
                Button(a.etichetta) { store.esegui(a) }
            } else {
                Button(parolaGenerale("apri_run", L.l("Apri", "Open"))) { store.apriRun(t.run_id) }
            }
        }
        .fixedSize()
        .environment(store)
    }





    @ViewBuilder private func vivo(_ r: RunGenerale) -> some View {
        if !r.inPausa, let c = r.corrente, !c.nome.isEmpty {


            let nome = stato.stadi.first { $0.id == c.id }?.nome ?? c.nome
            let zitto = r.stepZitto
            TimelineView(.periodic(from: .now, by: 60)) { orologio in



                let adesso = Store.adessoDelBanco ?? orologio.date
                let da = Quando.data(c.partito).map { Quando.durata(adesso.timeIntervalSince($0)) }
                HStack(alignment: .firstTextBaseline, spacing: Spazio.interno) {
                    Image(systemName: zitto ? "hourglass" : "arrow.forward.circle.fill")
                        .foregroundStyle(zitto ? Salute.attenzione.colore : Salute.inCorso.colore)
                        .frame(width: Spazio.colonnaSimbolo)
                    VStack(alignment: .leading, spacing: Spazio.righeTesto) {
                        Text(da.map { parolaGenerale("step_adesso_da", L.l("Adesso \(nome), da \($0)", "Now \(nome), for \($0)"),
                                                     ["nome": nome, "durata": $0]) }
                            ?? parolaGenerale("step_adesso", L.l("Adesso \(nome)", "Now \(nome)"), ["nome": nome]))
                            .font(Testo.nome)
                            .fixedSize(horizontal: false, vertical: true)
                        if let come = c.come_va, !come.isEmpty {
                            Text(come).font(Testo.secondario)
                                .foregroundStyle(zitto ? AnyShapeStyle(.primary) : AnyShapeStyle(.secondary))
                                .fixedSize(horizontal: false, vertical: true)
                        }

                        if r.pausaChiesta, r.pagina?.testa?.pausa_chiesta != true {
                            Label(parolaGenerale("si_ferma_dopo", L.l("Si ferma dopo questo step", "It stops after this step")),
                                  systemImage: "pause.circle")
                                .font(Testo.secondario).foregroundStyle(.secondary)
                        }
                    }
                }
            }
        }
    }


    @ViewBuilder private func diPrima(_ r: RunGenerale) -> some View {
        if let app = r.app, let av = r.avanzamento {


            SchedaRunInCorso(titolo: L.l("\(app.nomeAVista(comeLaTesta: true)) in corso", "\(app.nomeAVista(comeLaTesta: true)) in progress"),
                             av: av, inizio: app.partenza, catena: app.catena)
        } else if r.daFuori, let giro = r.avanzamento {
            SchedaRunInCorso(titolo: L.l("Full run in corso, partito da un terminale", "Full run in progress, started from a terminal"),
                             av: giro, inizio: stato.ultimo_full_run?.inizio, catena: stato.ultimo_full_run?.catena)
        } else {
            if let ripresa = stato.ripresa { SchedaRipresa(ripresa: ripresa) }
            RigaUltimoRun(stato: stato)
        }
    }
}






private struct RigaUltimoRun: View {
    let stato: Stato
    @Environment(Store.self) private var store

    var body: some View {
        let r = stato.pagina_generale?.valore?.ultimo_run?.valore
        let titolo = r?.titolo ?? stato.capsula?.frase ?? ""
        if !titolo.isEmpty {
            let salute = Salute(motore: r?.salute ?? stato.capsula?.salute ?? "neutra")
            let azione = r?.azione?.valore ?? stato.capsula?.azione?.valore



            let segno = r?.simbolo == "ok" ? Simbolo.ok : (Simbolo.da(r?.simbolo) ?? salute.simbolo)



            let colore = salute == .ok ? Salute.neutra.colore : salute.colore
            HStack(alignment: .center, spacing: Spazio.interno) {
                HStack(alignment: .firstTextBaseline, spacing: Spazio.interno) {
                    Image(systemName: segno)
                        .foregroundStyle(colore)
                        .frame(width: Spazio.colonnaSimbolo)
                    VStack(alignment: .leading, spacing: Spazio.righeTesto) {
                        Text(titolo).fontWeight(.semibold)
                        if let t = r?.testo, !t.isEmpty {
                            Text(t).font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                        }
                    }
                }
                Spacer(minLength: Spazio.griglia)
                if let azione, !azione.etichetta.isEmpty {
                    Button(azione.etichetta) { store.esegui(azione) }.fixedSize()
                }
            }
            .scheda(interno: 12)
        }
    }
}


private struct Chiusi: View {
    let stato: Stato
    let registro: AvvisiRegistro
    @Environment(Store.self) private var store

    var body: some View {
        let nascosti = store.avvisiNascosti(stato)
        let passati = registro.chiusi
        let testi = stato.pagina_generale?.valore
        VStack(alignment: .leading, spacing: Spazio.fratelli) {

            let nomeNascosti = Store.parolaAvvisi("nascosti", ["n": Cifre.nellaLingua(nascosti.count)])
            if !nomeNascosti.isEmpty, !nascosti.isEmpty {
                ApribileSulTitolo(titolo: nomeNascosti, aperto: aperto("nascosti")) {
                    VStack(alignment: .leading, spacing: 0) {
                        ForEach(nascosti) { voce in
                            RigaChiusa(titolo: voce.titolo ?? "", testo: testi?.nascosti?[voce.id] ?? "",
                                       salute: voce.salute) {
                                let mostra = Store.parolaAvvisi("mostra")
                                if !mostra.isEmpty {
                                    Button(mostra) { Task { await store.mostraAvviso(voce.id) } }
                                        .disabled(store.avvisiInGesto.contains(voce.id))
                                }
                            }
                        }
                    }
                    .padding(.top, 4)
                }
            }
            let nomePassati = Store.parolaAvvisi("passati", ["n": Cifre.nellaLingua(passati.count)])
            if !nomePassati.isEmpty, !passati.isEmpty {
                ApribileSulTitolo(titolo: nomePassati, aperto: aperto("passati")) {
                    VStack(alignment: .leading, spacing: 0) {
                        ForEach(passati) { p in
                            RigaChiusa(titolo: p.titolo ?? "", testo: testi?.passati?[p.id] ?? "",
                                       salute: p.gravita == "info" ? .neutra : Salute(motore: p.gravita ?? "neutra")) {
                                EmptyView()
                            }
                        }
                    }
                    .padding(.top, 4)
                }
            }
        }
    }

    private func aperto(_ gruppo: String) -> Binding<Bool> {
        Binding(get: { store.generaleAperti.contains(gruppo) },
                set: { if $0 { store.generaleAperti.insert(gruppo) } else { store.generaleAperti.remove(gruppo) } })
    }
}


private struct RigaChiusa<Azioni: View>: View {
    let titolo: String
    let testo: String
    let salute: Salute
    @ViewBuilder let azioni: () -> Azioni

    var body: some View {
        HStack(alignment: .center, spacing: Spazio.interno) {
            HStack(alignment: .firstTextBaseline, spacing: Spazio.interno) {
                Image(systemName: salute.simbolo)
                    .foregroundStyle(salute.colore.opacity(0.6))
                    .frame(width: Spazio.colonnaSimbolo)
                VStack(alignment: .leading, spacing: Spazio.righeTesto) {
                    Text(titolo)
                    if !testo.isEmpty { Text(testo).font(.callout).foregroundStyle(.secondary) }
                }
            }
            Spacer(minLength: Spazio.griglia)
            azioni().fixedSize()
        }
        .padding(.vertical, 6)
        .padding(.leading, 4)
    }
}










@MainActor
enum BancoOverview {
    struct Scena: Decodable {
        let numeri: NumeriOverview?
        let run_resta: Bool?
    }

    private struct FileDelBanco: Decodable {
        let overview_per_scena: [String: Scena]?
    }

    private static var lette: [String: Scena]?

    private static var scelta: Scena?

    private static var perScena: [String: Scena] {
        if let v = lette { return v }
        let argomenti = CommandLine.arguments
        let file = argomenti.firstIndex(of: "--stato").flatMap { $0 + 1 < argomenti.count ? argomenti[$0 + 1] : nil }
        let v = file.flatMap { FileManager.default.contents(atPath: $0) }
            .flatMap { try? JSONDecoder().decode(FileDelBanco.self, from: $0) }?.overview_per_scena ?? [:]
        lette = v
        return v
    }



    static func prepara(_ s: Store, scena: String, runResta: Bool = false) {
        let dati = perScena[scena]
        scelta = Scena(numeri: dati?.numeri, run_resta: runResta || dati?.run_resta == true)
        s.generaleAperti = []
        s.vaiA(.generale)
        s.ispettore = false
    }

    static func numeri(_ store: Store) -> NumeriOverview? { store.modoIstantanea ? scelta?.numeri : nil }
    static func runResta(_ store: Store) -> Bool { store.modoIstantanea && scelta?.run_resta == true }
}



func parolaGenerale(_ chiave: String, _ ripiego: String, _ valori: [String: String] = [:]) -> String {
    guard var t = ParoleCornice.frase("generale", chiave) else { return ripiego }
    for (k, v) in valori { t = t.replacingOccurrences(of: "{\(k)}", with: v) }
    return t
}
