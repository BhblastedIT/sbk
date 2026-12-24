import SwiftUI












extension Optional where Wrapped == String {

    var nonVuota: String? { (self ?? "").isEmpty ? nil : self }
}


struct LingueRegola: Decodable, Hashable {
    let it: String
    let en: String

    init(from decoder: Decoder) throws {
        if let s = try? decoder.singleValueContainer().decode(String.self) {
            it = s
            en = s
            return
        }
        let c = try decoder.container(keyedBy: CodingKeys.self)
        it = ((try? c.decodeIfPresent(String.self, forKey: .it)) ?? nil) ?? ""
        en = ((try? c.decodeIfPresent(String.self, forKey: .en)) ?? nil) ?? ""
    }

    private enum CodingKeys: String, CodingKey { case it, en }


    var aVista: String { L.inglese ? (en.isEmpty ? it : en) : (it.isEmpty ? en : it) }
}


struct AudioRegoleRisposta: Decodable {
    let ok: Bool
    let audio: AudioRegoleZona?
    let testi: [String: String]
    let frase_testa: String?
    let disegno: AudioDisegnoRegole?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        ok = ((try? c.decodeIfPresent(Bool.self, forKey: .ok)) ?? nil) ?? false
        audio = (try? c.decodeIfPresent(AudioRegoleZona.self, forKey: .audio)) ?? nil
        testi = ((try? c.decodeIfPresent([String: String].self, forKey: .testi)) ?? nil) ?? [:]
        frase_testa = (try? c.decodeIfPresent(String.self, forKey: .frase_testa)) ?? nil
        disegno = (try? c.decodeIfPresent(AudioDisegnoRegole.self, forKey: .disegno)) ?? nil
    }

    private enum CodingKeys: String, CodingKey { case ok, audio, testi, frase_testa, disegno }
}

struct AudioRegoleZona: Decodable {
    let versione: Int?
    let verificate: String?
    let come: LingueRegola?
    let gruppi: [AudioGruppoRegole]
    let voci: [AudioRegolaZona]
    let per_stato: [String: Int]

    let frase_testa: String?
    let disegno: AudioDisegnoRegole?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        versione = (try? c.decodeIfPresent(Int.self, forKey: .versione)) ?? nil
        verificate = (try? c.decodeIfPresent(String.self, forKey: .verificate)) ?? nil
        come = (try? c.decodeIfPresent(LingueRegola.self, forKey: .come)) ?? nil
        gruppi = ((try? c.decodeIfPresent([Tollerante2<AudioGruppoRegole>].self, forKey: .gruppi)) ?? nil)?.compactMap(\.valore) ?? []
        voci = ((try? c.decodeIfPresent([Tollerante2<AudioRegolaZona>].self, forKey: .voci)) ?? nil)?.compactMap(\.valore) ?? []
        per_stato = ((try? c.decodeIfPresent([String: Int].self, forKey: .per_stato)) ?? nil) ?? [:]
        frase_testa = (try? c.decodeIfPresent(String.self, forKey: .frase_testa)) ?? nil
        disegno = (try? c.decodeIfPresent(AudioDisegnoRegole.self, forKey: .disegno)) ?? nil
    }

    private enum CodingKeys: String, CodingKey { case versione, verificate, come, gruppi, voci, per_stato, frase_testa, disegno }
}


struct Tollerante2<T: Decodable>: Decodable {
    let valore: T?
    init(from decoder: Decoder) throws { valore = try? T(from: decoder) }
}

struct AudioGruppoRegole: Decodable, Identifiable {
    let id: String
    let nome: LingueRegola?
}

struct ParolaDiOwnerRegola: Decodable, Hashable {
    let testo: String?
    let quando: String?
    let dove: String?
}

struct SceltaNostraRegola: Decodable, Hashable {
    let chi: String?
    let quando: String?
    let cosa: String?
}


struct SogliaLettaRegola: Decodable, Hashable {
    let nome: String
    let parola: String?
    let valore_parola: String?

    let numero: Double?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        nome = ((try? c.decodeIfPresent(String.self, forKey: .nome)) ?? nil) ?? ""
        parola = (try? c.decodeIfPresent(String.self, forKey: .parola)) ?? nil
        valore_parola = (try? c.decodeIfPresent(String.self, forKey: .valore_parola)) ?? nil
        numero = (try? c.decodeIfPresent(Double.self, forKey: .valore)) ?? nil
    }

    private enum CodingKeys: String, CodingKey { case nome, parola, valore_parola, valore }
}

struct AudioRegolaZona: Decodable, Identifiable {
    let id: String
    let gruppo: String
    let ruolo: String
    let regola: LingueRegola?
    let perche: LingueRegola?
    let di_chi: String
    let parole_di_owner: [ParolaDiOwnerRegola]
    let scelta_nostra: SceltaNostraRegola?
    let stato: String
    let superata_da: [String]
    let perche_stato: LingueRegola?
    let rispettata: String
    let soglie_lette: [SogliaLettaRegola]

    let regola_parola: String?
    let perche_parola: String?
    let stato_parola: String?
    let di_chi_frase: String?
    let perche_stato_parola: String?

    let superata_da_parola: String?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func s(_ k: CodingKeys) -> String { ((try? c.decodeIfPresent(String.self, forKey: k)) ?? nil) ?? "" }
        func o(_ k: CodingKeys) -> String? { (try? c.decodeIfPresent(String.self, forKey: k)) ?? nil }
        id = s(.id)
        gruppo = s(.gruppo)
        ruolo = s(.ruolo)
        regola = (try? c.decodeIfPresent(LingueRegola.self, forKey: .regola)) ?? nil
        perche = (try? c.decodeIfPresent(LingueRegola.self, forKey: .perche)) ?? nil
        di_chi = s(.di_chi)
        parole_di_owner = ((try? c.decodeIfPresent([Tollerante2<ParolaDiOwnerRegola>].self, forKey: .parole_di_owner)) ?? nil)?
            .compactMap(\.valore) ?? []
        scelta_nostra = (try? c.decodeIfPresent(SceltaNostraRegola.self, forKey: .scelta_nostra)) ?? nil
        stato = s(.stato)

        if let l = (try? c.decodeIfPresent([String].self, forKey: .superata_da)) ?? nil {
            superata_da = l
        } else {
            superata_da = s(.superata_da).split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
        }
        perche_stato = (try? c.decodeIfPresent(LingueRegola.self, forKey: .perche_stato)) ?? nil
        rispettata = s(.rispettata)
        soglie_lette = ((try? c.decodeIfPresent([Tollerante2<SogliaLettaRegola>].self, forKey: .soglie_lette)) ?? nil)?
            .compactMap(\.valore) ?? []
        regola_parola = o(.regola_parola)
        perche_parola = o(.perche_parola)
        stato_parola = o(.stato_parola)
        di_chi_frase = o(.di_chi_frase)
        perche_stato_parola = o(.perche_stato_parola)
        superata_da_parola = o(.superata_da_parola)
    }

    private enum CodingKeys: String, CodingKey {
        case id, gruppo, ruolo, regola, perche, di_chi, parole_di_owner, scelta_nostra, stato, superata_da, perche_stato
        case rispettata, soglie_lette, regola_parola, perche_parola, stato_parola, di_chi_frase, perche_stato_parola, superata_da_parola
    }


    var testoRegola: String { (regola_parola ?? "").isEmpty ? (regola?.aVista ?? "") : (regola_parola ?? "") }
    var testoPerche: String { (perche_parola ?? "").isEmpty ? (perche?.aVista ?? "") : (perche_parola ?? "") }
    var testoPercheStato: String { (perche_stato_parola ?? "").isEmpty ? (perche_stato?.aVista ?? "") : (perche_stato_parola ?? "") }

    var fuori: Bool { stato == "spenta" || stato == "superata" }


    var giorno: String {
        if di_chi == "owner" { return parole_di_owner.compactMap(\.quando).max() ?? "" }
        return scelta_nostra?.quando ?? ""
    }
}


struct AudioDisegnoRegole: Decodable {
    struct Nodo: Decodable, Hashable {
        let fonte: String
        let parola: String
    }
    let ordine: [Nodo]
    let frase_pezzi: String?
    let frase_plaud: String?
    let frase_solo_dentro: String?
    let frase_tactiq_lingua: String?
    let nome_tactiq_lingua: String?
    let frase_gesto: String?

    let titolo: String?
    let sotto: String?
    let ordine_tuo: String?
    let poi: String?
    let la_tua_scelta: String?
    let memo_e_file: String?

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func o(_ k: CodingKeys) -> String? { (try? c.decodeIfPresent(String.self, forKey: k)) ?? nil }
        ordine = ((try? c.decodeIfPresent([Tollerante2<Nodo>].self, forKey: .ordine)) ?? nil)?.compactMap(\.valore) ?? []
        frase_pezzi = o(.frase_pezzi)
        frase_plaud = o(.frase_plaud)
        frase_solo_dentro = o(.frase_solo_dentro)
        frase_tactiq_lingua = o(.frase_tactiq_lingua)
        nome_tactiq_lingua = o(.nome_tactiq_lingua)
        frase_gesto = o(.frase_gesto)
        titolo = o(.titolo)
        sotto = o(.sotto)
        ordine_tuo = o(.ordine_tuo)
        poi = o(.poi)
        la_tua_scelta = o(.la_tua_scelta)
        memo_e_file = o(.memo_e_file)
    }

    private enum CodingKeys: String, CodingKey {
        case ordine, frase_pezzi, frase_plaud, frase_solo_dentro, frase_tactiq_lingua, nome_tactiq_lingua, frase_gesto, titolo, sotto, ordine_tuo, poi, la_tua_scelta, memo_e_file
    }
}



struct ElencoRegoleAudio: View {
    @Environment(Store.self) private var store
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        Group {
            if let r = audio.regole, let z = r.audio {
                contenuto(r, z)
            } else if audio.regoleInLettura {
                HStack(spacing: Spazio.fratelli) {
                    ProgressView().controlSize(.small)
                    Text(L.l("Leggo le regole…", "Reading the rules…")).foregroundStyle(.secondary)
                }
                .scheda()
            } else {
                Text(parola("regole_audio_non_si_leggono",
                            L.l("Le regole della zona Audio non si leggono adesso.", "The Audio rules can't be read right now.")))
                    .foregroundStyle(.secondary).scheda()
            }
        }
        .task { if audio.regole == nil { await audio.caricaRegole(store) } }
    }


    private func parola(_ chiave: String, _ riserva: String) -> String {
        let s = audio.tSeC_e(chiave)
        return s.isEmpty ? riserva : s
    }

    @ViewBuilder private func contenuto(_ r: AudioRegoleRisposta, _ z: AudioRegoleZona) -> some View {
        let voci = z.voci.filter { !store.soloDaSistemare || $0.rispettata == "no" || $0.rispettata == "in parte" }
        let dentro = voci.filter { !$0.fuori }
        let fuori = voci.filter(\.fuori)
        VStack(alignment: .leading, spacing: Spazio.sezioni) {
            testa(r, z)
            if let d = r.disegno ?? z.disegno, !d.ordine.isEmpty {
                DisegnoOrdineTesto(d: d, titolo: d.titolo.nonVuota ?? parola("regole_come_si_sceglie", L.l("Come si sceglie il testo di una chiamata", "How the text of a call is chosen")),
                                   sotto: d.sotto.nonVuota ?? parola("regole_niente_pesi", L.l("Non c'è una somma di pesi. C'è il tuo ordine, con soglie misurate caso per caso.", "There's no sum of weights. There's your order, with thresholds measured case by case.")),
                                   ordineTuo: d.ordine_tuo.nonVuota ?? parola("regole_ordine_tuo", L.l("Il tuo ordine per il testo di una chiamata", "Your order for a call's text")),
                                   poi: d.poi.nonVuota ?? parola("regole_poi", L.l("poi", "then")),
                                   gestoVince: d.la_tua_scelta.nonVuota ?? parola("regole_la_tua_scelta", L.l("La tua scelta vince", "Your choice wins")))
            }
            ForEach(z.gruppi) { g in
                let qui = dentro.filter { $0.gruppo == g.id }
                if !qui.isEmpty { gruppo(g.nome?.aVista ?? "", qui) }
            }

            let altre = dentro.filter { v in !z.gruppi.contains { $0.id == v.gruppo } }
            if !altre.isEmpty { gruppo(L.l("Altre regole", "Other rules"), altre) }
            if !fuori.isEmpty {
                gruppo(parola("regole_spente", L.l("Spente, col perché", "Turned off, with the reason")), fuori)
            }
        }
    }

    private func testa(_ r: AudioRegoleRisposta, _ z: AudioRegoleZona) -> some View {

        let diOwner = z.voci.filter { $0.di_chi == "owner" }.count
        let fuori = z.voci.filter(\.fuori).count
        let frase = (r.frase_testa ?? z.frase_testa).flatMap { $0.isEmpty ? nil : $0 }
            ?? L.l("Audio · \(ZonaRegistrazioni.numero(diOwner)) regole con le tue parole, \(ZonaRegistrazioni.numero(fuori)) spente o superate col perché. I valori sono quelli in uso adesso.",
                   "Audio · \(ZonaRegistrazioni.numero(diOwner)) rules in your words, \(ZonaRegistrazioni.numero(fuori)) turned off or replaced with the reason. The values are the ones in use now.")
        return HStack(alignment: .firstTextBaseline, spacing: 8) {
            Circle().fill(Salute.ok.colore).frame(width: 7, height: 7)
            Text(frase).font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
        }
    }

    private func gruppo(_ titolo: String, _ voci: [AudioRegolaZona]) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: titolo, conteggio: "\(voci.count)") { EmptyView() }
            VStack(alignment: .leading, spacing: 0) {
                ForEach(Array(voci.enumerated()), id: \.element.id) { i, v in
                    if i > 0 { Separatore() }
                    RigaRegolaAudio(v: v).padding(.horizontal, 16).padding(.vertical, 12)
                }
            }
            .scheda(interno: 0)
        }
    }
}



struct RigaRegolaAudio: View {
    let v: AudioRegolaZona
    @State private var parole = false
    private var audio: AudioStore { AudioStore.condiviso }

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            Image(systemName: simbolo).foregroundStyle(colore).frame(width: Spazio.colonnaSimbolo)
            VStack(alignment: .leading, spacing: 5) {
                Text(v.testoRegola).font(Testo.nome).fixedSize(horizontal: false, vertical: true).textSelection(.enabled)
                if !v.testoPerche.isEmpty {
                    Text(v.testoPerche).font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
                if v.fuori, !v.testoPercheStato.isEmpty {
                    Text(v.testoPercheStato).font(Testo.secondario).foregroundStyle(TintaPlaud.arancio)
                        .fixedSize(horizontal: false, vertical: true)
                }

                if v.stato == "superata", let s = v.superata_da_parola, !s.isEmpty {
                    Text(s).font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
                let soglie = v.soglie_lette.compactMap(Self.soglia)
                if !soglie.isEmpty {
                    DisposizioneACapo(spazio: 8, fraRighe: 6) {
                        ForEach(Array(soglie.enumerated()), id: \.offset) { _, s in
                            HStack(spacing: 4) {
                                Text(s.0).foregroundStyle(.secondary)
                                if !s.1.isEmpty { Text(s.1).fontWeight(.semibold).monospacedDigit() }
                            }
                            .font(Testo.secondario)
                            .padding(.horizontal, 7).padding(.vertical, 2)
                            .background(Superficie.incasso, in: RoundedRectangle(cornerRadius: 5, style: .continuous))
                        }
                    }
                }
                HStack(spacing: 8) {
                    PillolaStato(testo: statoParola, tinta: tintaStato)
                    let chi = diChi
                    if !chi.isEmpty { Text(chi).font(Testo.secondario).foregroundStyle(.secondary) }
                    if !v.parole_di_owner.isEmpty {
                        Button(parole ? L.l("Nascondi le tue parole", "Hide your words")
                               : (audio.tSeC_e("regole_tue_parole").isEmpty ? L.l("Le tue parole", "Your words") : audio.t("regole_tue_parole"))) {
                            parole.toggle()
                        }
                        .buttonStyle(.link)
                        .font(Testo.secondario)
                    }
                }
                if parole {

                    VStack(alignment: .leading, spacing: 6) {
                        ForEach(Array(v.parole_di_owner.enumerated()), id: \.offset) { _, p in
                            VStack(alignment: .leading, spacing: 1) {
                                Text("«\(p.testo ?? "")»").font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
                                    .textSelection(.enabled)
                                Text(Quando.giorno(p.quando ?? "")).font(Testo.minimo).foregroundStyle(.secondary)
                            }
                        }
                    }
                    .padding(10)
                    .background(Superficie.incasso, in: RoundedRectangle(cornerRadius: Raggio.piccolo, style: .continuous))
                }
            }
            Spacer(minLength: 0)
        }
    }


    static func soglia(_ s: SogliaLettaRegola) -> (String, String)? {
        guard let p = s.parola, !p.isEmpty else { return nil }


        if let w = s.valore_parola, !w.isEmpty { return p.contains(w) ? (p, "") : (p, w) }
        if p.contains(where: \.isNumber) { return (p, "") }
        guard let n = s.numero else { return nil }
        let testo = n == n.rounded() ? ZonaRegistrazioni.numero(Int(n))
            : String(format: "%.2f", n).replacingOccurrences(of: ".", with: L.inglese ? "." : ",")
        return (p, testo)
    }

    private var statoParola: String {
        if let s = v.stato_parola, !s.isEmpty { return s }

        let chiave = ["spenta", "superata", "proposta"].contains(v.stato) ? "regola_\(v.stato)" : "regola_attiva"
        if !audio.tSeC_e(chiave).isEmpty { return audio.t(chiave) }
        switch v.stato {
        case "spenta": return L.l("Spenta", "Off")
        case "superata": return L.l("Superata", "Replaced")
        case "proposta": return L.l("Proposta", "Proposed")
        default: return L.l("Attiva", "On")
        }
    }

    private var tintaStato: String {
        switch v.stato {
        case "attiva": v.di_chi == "owner" ? "verde" : "blu"
        case "proposta": "contorno"
        default: "grigio"
        }
    }


    private var diChi: String {
        if let f = v.di_chi_frase, !f.isEmpty { return f }
        let chiave = v.di_chi == "owner" ? "regola_tua" : "regola_nostra"
        if !audio.tSeC_e(chiave).isEmpty, !v.giorno.isEmpty { return audio.t(chiave, ["data": Quando.giorno(v.giorno)]) }
        let g = v.giorno.isEmpty ? "" : ", " + Quando.giorno(v.giorno)
        return v.di_chi == "owner" ? L.l("Tua", "Yours") + g : L.l("Nostra", "Ours") + g
    }

    private var simbolo: String { EsitoRegola.segnale(v.rispettata).simbolo }
    private var colore: Color { EsitoRegola.segnale(v.rispettata).salute.colore }
}







struct DisegnoOrdineTesto: View {
    let d: AudioDisegnoRegole
    let titolo: String
    let sotto: String
    let ordineTuo: String
    let poi: String
    let gestoVince: String
    private var audio: AudioStore { AudioStore.condiviso }

    private let altezzaNodo: CGFloat = 34
    private let passo: CGFloat = 36


    struct Nodo: Hashable {
        let fonte: String
        let parola: String
    }



    private var nodi: [Nodo] {
        var out: [Nodo] = []
        let memo = d.memo_e_file ?? ""
        for n in d.ordine {
            if !memo.isEmpty, ["voicememos", "porta"].contains(n.fonte) {
                if !out.contains(where: { $0.fonte == "memo" }) { out.append(Nodo(fonte: "memo", parola: memo)) }
                continue
            }
            out.append(Nodo(fonte: n.fonte, parola: n.parola))
        }
        if let l = d.nome_tactiq_lingua, !l.isEmpty { out.append(Nodo(fonte: "lingua", parola: l)) }
        return out
    }

    private var senzaParlato: String {
        let s = audio.tSeC_e("regole_senza_parlato")
        return s.isEmpty ? L.l("Riassunti, avvisi per posta e appunti senza battute vanno in una cattura in più, mai nel testo",
                               "Summaries, email notices and notes without lines go into an extra capture, never into the text") : s
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(alignment: .firstTextBaseline, spacing: 10) {
                Text(titolo).font(Testo.nome)
                Text(sotto).font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
            Text(ordineTuo).font(Testo.secondario.weight(.semibold)).foregroundStyle(.secondary)
            GeometryReader { g in figura(g.size.width) }
                .frame(height: 240)
            if let f = d.frase_gesto, !f.isEmpty {
                HStack(alignment: .firstTextBaseline, spacing: 10) {
                    Text(gestoVince).font(Testo.secondario.weight(.medium)).foregroundStyle(TintaPlaud.verde)
                        .padding(.horizontal, 8).padding(.vertical, 2)
                        .background(TintaPlaud.verde.opacity(0.14), in: Capsule())
                        .fixedSize()
                    Text(f).font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
            }
        }
        .scheda()
    }

    private func colore(_ fonte: String) -> Color {
        switch fonte {
        case "lingua": TintaPlaud.arancio
        case "memo": ColoriStrumento.colore("voicememos")
        default: ColoriStrumento.colore(fonte)
        }
    }

    @ViewBuilder private func figura(_ w: CGFloat) -> some View {
        let nn = nodi
        let n = max(1, nn.count)
        let larga = max(70, (w - passo * CGFloat(n - 1)) / CGFloat(n))



        let y: CGFloat = 88
        let x = { (i: Int) -> CGFloat in CGFloat(i) * (larga + passo) }
        let iPlaud = nn.firstIndex { $0.fonte == "plaud" }
        let ySenza: CGFloat = y + altezzaNodo + 104
        ZStack(alignment: .topLeading) {
            Canvas { c, _ in
                for i in 0..<(n - 1) {
                    let a = CGPoint(x: x(i) + larga, y: y + altezzaNodo / 2)
                    let b = CGPoint(x: x(i + 1) - 2, y: y + altezzaNodo / 2)
                    var p = Path()
                    p.move(to: a)
                    p.addLine(to: b)
                    c.stroke(p, with: .color(.secondary), lineWidth: 1.2)
                    c.fill(freccia(b, verso: 0), with: .color(.secondary))
                }
                if n > 1, !(d.frase_pezzi ?? "").isEmpty {

                    let a = CGPoint(x: x(1) + larga * 0.4, y: y + altezzaNodo)
                    let b = CGPoint(x: x(0) + larga * 0.6, y: y + altezzaNodo + 2)
                    var p = Path()
                    p.move(to: a)
                    p.addQuadCurve(to: b, control: CGPoint(x: (a.x + b.x) / 2, y: y + altezzaNodo + 44))
                    c.stroke(p, with: .color(colore(nn[1].fonte)), lineWidth: 1.4)
                    c.fill(freccia(b, verso: -.pi / 2), with: .color(colore(nn[1].fonte)))
                }
                if let ip = iPlaud, ip >= 2, !(d.frase_plaud ?? "").isEmpty {

                    let a = CGPoint(x: x(ip) + larga * 0.5, y: y - 2)
                    let b = CGPoint(x: x(1) - passo / 2, y: y - 4)
                    var p = Path()
                    p.move(to: a)
                    p.addQuadCurve(to: b, control: CGPoint(x: (a.x + b.x) / 2, y: y - 60))
                    c.stroke(p, with: .color(colore("plaud")), style: StrokeStyle(lineWidth: 1.5, dash: [5, 3]))
                    c.fill(freccia(b, verso: .pi / 2), with: .color(colore("plaud")))
                }

                var s = Path()
                s.move(to: CGPoint(x: 0, y: ySenza))
                s.addLine(to: CGPoint(x: w, y: ySenza))
                c.stroke(s, with: .color(TintaPlaud.neutro), style: StrokeStyle(lineWidth: 1.2, dash: [4, 4]))
            }
            ForEach(Array(nn.enumerated()), id: \.offset) { i, nodo in
                Text(nodo.parola).font(Testo.secondario.weight(.semibold)).lineLimit(2).multilineTextAlignment(.center)
                    .minimumScaleFactor(0.85)
                    .padding(.horizontal, 4)
                    .frame(width: larga, height: altezzaNodo)
                    .background {
                        if nodo.fonte == "lingua" {
                            RigheOblique(colore: TintaPlaud.arancio.opacity(0.6)).clipShape(RoundedRectangle(cornerRadius: 7))
                        } else {
                            RoundedRectangle(cornerRadius: 7, style: .continuous).fill(colore(nodo.fonte).opacity(0.18))
                        }
                    }
                    .overlay(RoundedRectangle(cornerRadius: 7, style: .continuous).strokeBorder(colore(nodo.fonte), lineWidth: 1.2))
                    .offset(x: x(i), y: y)
                if i < n - 1 {
                    Text(poi).font(Font.callout).foregroundStyle(.secondary).fixedSize()
                        .frame(width: passo, alignment: .center)
                        .offset(x: x(i) + larga, y: y + altezzaNodo / 2 - 22)
                }
            }
            if let ip = iPlaud, let f = d.frase_plaud, !f.isEmpty {
                Text(f).font(Font.callout).foregroundStyle(colore("plaud"))
                    .lineLimit(2).multilineTextAlignment(.center)
                    .frame(width: max(160, x(ip) + larga - x(1)), height: 34, alignment: .bottom)
                    .offset(x: x(1), y: 0)
            }
            if let ip = iPlaud, let f = d.frase_solo_dentro, !f.isEmpty {
                Text(f).font(Font.callout).foregroundStyle(colore("plaud")).fixedSize()
                    .frame(width: larga, alignment: .center)
                    .offset(x: x(ip), y: y + altezzaNodo + 4)
            }
            if n > 1, let f = d.frase_pezzi, !f.isEmpty {
                Text(f).font(Font.callout).foregroundStyle(colore(nn[1].fonte))
                    .frame(width: larga * 2 + passo, alignment: .leading)
                    .fixedSize(horizontal: false, vertical: true)
                    .offset(x: 0, y: y + altezzaNodo + 34)
            }
            if let il = nn.firstIndex(where: { $0.fonte == "lingua" }), let f = d.frase_tactiq_lingua, !f.isEmpty {
                Text(f).font(Font.callout).foregroundStyle(TintaPlaud.arancio)
                    .frame(width: max(larga * 2, 180), alignment: .trailing)
                    .fixedSize(horizontal: false, vertical: true)
                    .offset(x: max(0, x(il) + larga - max(larga * 2, 180)), y: y + altezzaNodo + 34)
            }
            Text(senzaParlato).font(Font.callout).foregroundStyle(.secondary)
                .padding(.horizontal, 6)
                .background(Superficie.scheda)
                .fixedSize()
                .offset(x: 12, y: ySenza - 9)
        }
        .frame(width: w, alignment: .topLeading)
    }


    private func freccia(_ p: CGPoint, verso: CGFloat) -> Path {
        let l: CGFloat = 7, a: CGFloat = 4
        var path = Path()
        let base = CGPoint(x: p.x - l * cos(verso), y: p.y - l * sin(verso))
        path.move(to: p)
        path.addLine(to: CGPoint(x: base.x + a * sin(verso), y: base.y - a * cos(verso)))
        path.addLine(to: CGPoint(x: base.x - a * sin(verso), y: base.y + a * cos(verso)))
        path.closeSubpath()
        return path
    }
}
