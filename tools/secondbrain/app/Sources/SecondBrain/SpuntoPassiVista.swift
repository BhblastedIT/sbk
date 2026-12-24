import AppKit
import SwiftUI














enum MomentoApp { case nessuno, registra, invio }


enum PassiStile {
    static let testo = Font.body
    static let piccolo = Font.callout
    static let piccoloForte = Font.callout.weight(.semibold)

    static let chiaro = Color.primary.opacity(0.76)
    static let blu = Color.accentColor
    static let verde = Salute.ok.colore
    static let arancio = Salute.attenzione.colore
    static let suo = Color.accentColor.opacity(0.09)
    static let suoBordo = Color.accentColor.opacity(0.16)
    static let nodoOwner = Color.accentColor.opacity(0.34)
}

extension RiquadroLavorazione {


    @ViewBuilder
    func colonnaAPassi(_ L: Lavorazione, _ i: Inspiration) -> some View {
        let m = momentoApp(L)
        VStack(alignment: .leading, spacing: 0) {
            testaAPassi(L, i, m)
                .padding(.horizontal, 24)
                .padding(.top, 18)
                .padding(.bottom, 8)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(Superficie.pagina)
            Divider()








            let vuoto = fondoVuoto(L, m)



            let ids = vociVista(L, i, m).map(\.id)
            FilaEGesto {
                ScrollViewReader { lettore in
                    ScrollView {
                        filaAPassi(L, i, m)
                            .padding(.horizontal, 24)
                            .padding(.top, 16)
                            .padding(.bottom, 8)
                            .frame(maxWidth: 1000, alignment: .leading)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .defaultScrollAnchor(.bottom)
                    .scrollBounceBehavior(.basedOnSize)
                    .onGeometryChange(for: CGFloat.self, of: { $0.size.height }) { altaFila = $0 }



                    .onChange(of: "\(spunto.id)|\(ids.last ?? "")|\(Int(altezzeFila[ids.last ?? ""] ?? 0))", initial: true) { _, _ in
                        DispatchQueue.main.async { fermaFila(ids, lettore) }
                    }
                }
                ScrollView {
                    fondoAPassi(L, i, m)
                        .padding(.horizontal, 24)
                        .padding(.top, vuoto ? 0 : 8)
                        .padding(.bottom, vuoto ? 10 : 18)
                        .frame(maxWidth: 1000, alignment: .leading)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                .defaultScrollAnchor(.bottom)
                .scrollBounceBehavior(.basedOnSize)
                .background(Superficie.pagina)
            }
            .frame(minHeight: 0, maxHeight: .infinity, alignment: .top)
        }
        .frame(minHeight: 0, maxHeight: .infinity, alignment: .top)
        .sheet(isPresented: $chiediAvvio) { foglioAvvio(L, i) }
        .onAppear { pronteIstantanea(L) }
        .animation(.smooth(duration: 0.35), value: L.stepFila)
        .animation(.smooth(duration: 0.3), value: L.vociFila.count)


        .onChange(of: L.scopeFila?.versione) { _, _ in
            if raddrizzando { apriRaddrizza(lavorazione) }
        }


        .onChange(of: ChiaveFondo(forma: L.gestoFondo?.forma ?? "", invio: m == .invio)) { prima, dopo in
            chiudiFondoSeCambia(prima, dopo)
        }

        .onChange(of: store.lettureRiuscite) { _, _ in ricontrollaFileFila() }
    }





    func fermaFila(_ ids: [String], _ lettore: ScrollViewProxy, prove: Int = 20) {
        guard let ultima = ids.last else { return }
        let alte = ids.map { altezzeFila[$0] ?? 0 }

        if prove > 0, altaFila <= 0 || alte.contains(where: { $0 <= 0 }) {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.05) { fermaFila(ids, lettore, prove: prove - 1) }
            return
        }

        let posto = altaFila - 8



        let alta = altaFila > 0 && alte[alte.count - 1] > posto
        DispatchQueue.main.async { lettore.scrollTo(ultima, anchor: alta ? .top : .bottom) }
    }



    func chiudiFondoSeCambia(_ prima: ChiaveFondo, _ dopo: ChiaveFondo) {
        let vuoto = campo.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        if prima.invio != dopo.invio {
            guard !dopo.invio else { return }
            if campoDopoInvio {

                campoDopoInvio = false
                campoFondoAperto = true
                return
            }
        } else if prima.forma == dopo.forma || dopo.invio {
            return
        }
        guard vuoto, !campoConFuoco else {


            if dopo.forma == "quieta", !raddrizzando { campoFondoAperto = true }
            return
        }
        campoFondoAperto = false
        raddrizzando = false
    }







    func momentoApp(_ L: Lavorazione) -> MomentoApp {
        let r = Registratore.condiviso
        if r.voce == spunto.id {
            switch r.stato {
            case .registra: return .registra
            case .invio: return .invio
            default: break
            }
        }
        return store.paroleInViaggio[spunto.id] != nil ? .invio : .nessuno
    }


    func adessoVista() -> Date {
        if store.modoIstantanea, let s = ProcessInfo.processInfo.environment["SB_ADESSO"], let d = Self.dataISO(s) { return d }
        return Date()
    }


    static func dataISO(_ s: String) -> Date? {
        guard s.count >= 19 else { return nil }
        return CacheVista.formatoISO.date(from: String(s.prefix(19)))
    }

    static func oraDi(_ iso: String) -> String { iso.count >= 16 ? String(Array(iso)[11..<16]) : "" }



    @ViewBuilder
    func testaAPassi(_ L: Lavorazione, _ i: Inspiration, _ m: MomentoApp) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Text(spunto.titolo).font(.title2.weight(.bold)).fixedSize(horizontal: false, vertical: true)
            Text(spunto.dettaglio.testa).font(PassiStile.piccolo).foregroundStyle(.secondary)
            if let st = L.stepFila {
                if !st.conto.isEmpty {
                    Text(st.conto).font(PassiStile.piccolo.weight(.medium)).foregroundStyle(PassiStile.chiaro)
                        .monospacedDigit().padding(.top, 11)
                }
                barraStep(st, L, i, m).padding(.top, 8)
            }
        }
    }



    @ViewBuilder
    func barraStep(_ st: StepSpunto, _ L: Lavorazione, _ i: Inspiration, _ m: MomentoApp) -> some View {



        ViewThatFits(in: .horizontal) {
            barra(st, L, i, m, FormaBarra(inLinea: true, ore: true, piccoli: false, sfalsati: false))


            barra(st, L, i, m, FormaBarra(inLinea: true, ore: true, piccoli: false, sfalsati: false, spezzate: true))

            barra(st, L, i, m, FormaBarra(inLinea: true, ore: true, piccoli: false, sfalsati: false, spezzate: true,
                                          capsulaStretta: true))
            barra(st, L, i, m, FormaBarra(inLinea: false, ore: true, piccoli: false, sfalsati: false))
            barra(st, L, i, m, FormaBarra(inLinea: false, ore: true, piccoli: false, sfalsati: false, spezzate: true))
            barra(st, L, i, m, FormaBarra(inLinea: false, ore: true, piccoli: true, sfalsati: false, spezzate: true))

            barra(st, L, i, m, FormaBarra(inLinea: false, ore: false, piccoli: true, sfalsati: true))
        }
        .animation(.smooth(duration: 0.35), value: tappeCapsula(st, L, m))
    }





    @ViewBuilder
    func barra(_ st: StepSpunto, _ L: Lavorazione, _ i: Inspiration, _ m: MomentoApp, _ f: FormaBarra) -> some View {
        let passi = st.passi
        let k = passi.firstIndex { $0.stato == "adesso" } ?? (st.finito ? passi.count : -1)


        let kPillola = st.adesso != nil ? k : -1
        let tappe = tappeCapsula(st, L, m)
        let aperta = !tappe.isEmpty && k >= 0 && k < passi.count && st.adesso != nil
        let punti: CGFloat = f.piccoli ? 12 : 13
        let etichette: [(nome: Bool, ora: Bool)] = passi.indices.map { n in
            if n == kPillola { return (false, false) }
            if n == k { return (true, false) }

            if n < k || k < 0 { return (true, f.ore) }
            return (true, false)
        }


        let sotto: [[String]] = passi.indices.map { n in
            guard etichette[n].ora else { return [] }
            let s = passi[n].stato == "fatto" ? passi[n].quando_frase
                : (passi[n].stato == "rifare" ? (parola("stato_rifare_sotto") ?? "") : "")

            return Self.righeSotto(s, spezzata: f.spezzate && !(f.capsulaStretta && !aperta))
        }

        let giu: [Bool] = passi.indices.map { n in f.sfalsati && n != kPillola && n % 2 == 1 }
        let largEtichette: [CGFloat] = passi.indices.map { n in
            let e = etichette[n]
            let nome = e.nome ? Self.misura(passi[n].nome, punti) : 0
            let ora = sotto[n].map { Self.misura($0, 12) }.max() ?? 0
            return max(nome, ora)
        }
        let fine = st.fine
        let largFine = max(Self.misura(fine?.nome ?? "", 13, .semibold), Self.misura(fine?.sotto ?? "", 12))


        let sottoPillola = !aperta && m == .nessuno && !(st.adesso?.sotto.isEmpty ?? true)
        let libera = kPillola >= 0 && !(f.inLinea && aperta) && !sottoPillola

        let destra: (Int) -> CGFloat = { n in
            n == kPillola || (libera && n + 1 == kPillola) ? 0
                : max(0, n == 0 ? largEtichette[n] - 22 : (largEtichette[n] - 22) / 2)
        }
        let sinistra: (Int) -> CGFloat = { n in
            libera && n - 1 == kPillola ? 0
                : (n >= passi.count ? max(0, largFine - 22)
                    : (n == kPillola || n == 0 ? 0 : max(0, (largEtichette[n] - 22) / 2)))
        }
        let inLinea = f.inLinea && aperta
        let capsulaLarga: CGFloat = inLinea ? larghezzaCapsula(st.adesso!, tappe, L, m, minima: f.capsulaStretta ? 0 : 468) : 0

        let corpoSotto = !f.inLinea && aperta


        let righeOra = sotto.map(\.count).max() ?? 0
        let fondoNomi: CGFloat = (f.sfalsati ? 47 : 31) + 17 + 16 * CGFloat(righeOra)
        let fondoFine: CGFloat = (fine?.sotto ?? "").isEmpty ? 0 : 31 + 17 + 16
        let alta: CGFloat = f.inLinea ? 86 : max(52, fondoNomi + 2, fondoFine + 2)


        let riserva: CGFloat = {
            guard f.inLinea, !f.capsulaStretta, !aperta, st.adesso?.id == "scope", let a = st.adesso else { return 0 }
            let pillola = 10 + 15 + 7 + Self.misura(nomeAdesso(a, L), 13, .semibold) + 7 + Self.misura("·", 13) + 7
                + Self.misura(parolaAdesso(a, L, m), 13) + 13
            return max(0, 468 - pillola)
        }()
        VStack(alignment: .leading, spacing: 0) {
            HStack(alignment: .top, spacing: 0) {
                ForEach(Array(passi.enumerated()), id: \.offset) { n, p in
                    if n == k, let a = st.adesso {
                        if inLinea {
                            capsula(a, tappe, L, i, m, larga: capsulaLarga, nomi: true)
                        } else {

                            pillola(a, L, i, m, conSotto: !aperta)
                                .anchorPreference(key: AncoraPillola.self, value: .bounds) { $0 }
                        }
                    } else {
                        cerchioStep(p, primo: n == 0, senzaNome: !etichette[n].nome, senzaOra: !etichette[n].ora,
                                    piccolo: f.piccoli, giu: giu[n], sotto: sotto[n])
                    }

                    let margine: CGFloat = f.piccoli ? 6 : 12
                    let minimo = f.sfalsati ? 0 : destra(n) + sinistra(n + 1) + margine
                    tratto(pieno: n < k, minimo: max(f.piccoli && n > k ? 10 : 14, minimo) + (n == k ? riserva : 0))
                }
                fineStep(fine, arrivata: st.finito || (fine?.arrivata ?? false))
            }
            .padding(.horizontal, 2)
            .frame(height: alta, alignment: .top)
            if corpoSotto {
                Group {
                    if aperta, let a = st.adesso {
                        corpoCapsula(a, tappe, L, m)
                    } else {
                        Color.clear.frame(height: 0)
                    }
                }

                .frame(height: 74, alignment: .top)
            }
        }
        .overlayPreferenceValue(AncoraPillola.self) { ancora in

            GeometryReader { g in
                if aperta, corpoSotto, let ancora, let a = st.adesso {
                    let r = g[ancora]
                    let tono = tonoAdesso(a, m)
                    Path { p in
                        p.move(to: CGPoint(x: r.midX, y: r.maxY))
                        p.addLine(to: CGPoint(x: r.midX, y: alta + 4))
                    }
                    .stroke(bordoPillola(tono), lineWidth: 2)
                }
            }
        }
    }



    @ViewBuilder
    func corpoCapsula(_ a: AdessoStep, _ tappe: [TappaVista], _ L: Lavorazione, _ m: MomentoApp) -> some View {


        let tonoPillola = tonoAdesso(a, m)
        let tono = Self.tonoTappe(tonoPillola, tappe)
        let forma = RoundedRectangle(cornerRadius: 12, style: .continuous)
        let spazio: CGFloat = 4
        VStack(alignment: .leading, spacing: 5) {
            GeometryReader { g in
                let utile = g.size.width - spazio * CGFloat(max(0, tappe.count - 1))
                let larghezze = Self.larghezzeTappe(tappe, interna: utile, nomi: true)
                let pieno = pienoCapsula(tappe, larghezze, spazio, m)
                ZStack(alignment: .topLeading) {
                    HStack(alignment: .top, spacing: spazio) {
                        ForEach(Array(tappe.enumerated()), id: \.offset) { n, t in
                            tappaCapsula(t, tono, m == .nessuno ? a.modo : "trascrivo", nome: true)
                                .frame(width: larghezze[n], alignment: .leading)
                        }
                    }
                }
                .frame(width: g.size.width, alignment: .leading)
                .background(alignment: .leading) {

                    if tono != "te", pieno > 0 {
                        Rectangle().fill(tono == "fermo" ? PassiStile.arancio.opacity(0.2) : Color.primary.opacity(0.27))
                            .frame(width: pieno + 12)
                            .padding(.leading, -12)
                            .padding(.vertical, -8)
                    }
                }
            }
            .frame(height: 26)
            .padding(.horizontal, 12)
            .padding(.vertical, 8)
            .background(tono == "te" ? AnyShapeStyle(PassiStile.blu)
                : AnyShapeStyle(tono == "fermo" ? PassiStile.arancio.opacity(0.05) : Color.primary.opacity(0.03)), in: forma)
            .clipShape(forma)
            .overlay(forma.strokeBorder(bordoPillola(tonoPillola), lineWidth: 1))
            .background(forma.inset(by: -4).fill(alonePillola(tonoPillola)))
            if m == .nessuno, !a.sotto.isEmpty {
                HStack(spacing: 5) {
                    Image(systemName: sottoConAudio(L) ? "mic.fill" : "text.alignleft")
                        .font(.system(size: 11)).foregroundStyle(PassiStile.blu)
                    Text(a.sotto).font(PassiStile.piccolo).foregroundStyle(PassiStile.chiaro)
                }
                .padding(.leading, 12)
                .fixedSize()
            }
        }
        .padding(.top, 4)
        .accessibilityElement(children: .combine)
    }



    static func tonoTappe(_ tono: String, _ tappe: [TappaVista]) -> String {
        tono == "te" && tappe.contains { $0.stato == "ferma" } ? "sistema" : tono
    }



    func pienoCapsula(_ tappe: [TappaVista], _ larghezze: [CGFloat], _ spazio: CGFloat, _ m: MomentoApp) -> CGFloat {
        let qui = tappe.firstIndex { $0.stato == "adesso" }
        let ferma = tappe.firstIndex { $0.stato == "ferma" }
        let fino: Int? = m == .invio ? nil
            : (qui ?? ferma.map { $0 - 1 } ?? (tappe.allSatisfy { $0.stato == "fatta" } ? tappe.count - 1 : nil))
        guard let f = fino, f >= 0 else { return 0 }
        return larghezze.prefix(f + 1).reduce(0, +) + spazio * CGFloat(f)
    }



    static func misura(_ s: String, _ punti: CGFloat, _ peso: NSFont.Weight = .regular) -> CGFloat {
        guard !s.isEmpty else { return 0 }
        let chiave = "\(punti)|\(peso.rawValue)|\(s)"
        if let w = CacheVista.misure[chiave] { return w }
        let w = ceil((s as NSString).size(withAttributes: [.font: NSFont.systemFont(ofSize: punti, weight: peso)]).width)

        if CacheVista.misure.count > 600 { CacheVista.misure.removeAll() }
        CacheVista.misure[chiave] = w
        return w
    }



    static func righeSotto(_ s: String, spezzata: Bool) -> [String] {
        guard !s.isEmpty else { return [] }
        let parole = s.split(separator: " ").map(String.init)
        guard spezzata, parole.count >= 3 else { return [s] }
        return [parole.dropLast(2).joined(separator: " "), parole.suffix(2).joined(separator: " ")]
    }


    func nomeAdesso(_ a: AdessoStep, _ L: Lavorazione) -> String {
        guard a.nome.isEmpty else { return a.nome }
        let passi = L.stepFila?.passi ?? []
        return (passi.first { $0.id == a.id } ?? passi.first { $0.stato == "adesso" })?.nome ?? ""
    }




    func parolaStato(_ stato: String) -> String? {
        switch stato {
        case "fatto", "fatta": parola("stato_fatto") ?? parola("colonna_fatto")
        case "adesso": parola("stato_adesso") ?? parola("colonna_adesso")
        case "dopo": parola("stato_dopo") ?? parola("colonna_dopo")
        case "rifare": parola("stato_rifare")
        case "fermo", "ferma": parola("stato_fermo") ?? parola("step_fermo")
        case "saltato": parola("stato_saltato")
        default: nil
        }
    }


    static func perVoiceOver(_ pezzi: [String?]) -> String {
        pezzi.compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: ", ")
    }


    static func minimoTappa(_ t: TappaVista, nomi: Bool) -> CGFloat {
        guard nomi else { return 18 }
        let forte = t.stato == "adesso" || t.stato == "ferma"
        let segno: CGFloat = t.stato == "dopo" ? 0 : 16
        return segno + misura(t.nome, 12, forte ? .semibold : .regular)
    }



    static func nomiTappe(_ tappe: [TappaVista], tutti: Bool) -> [Bool] {
        if tutti { return tappe.map { _ in true } }
        let qui = tappe.contains { $0.stato == "adesso" || $0.stato == "ferma" }
        return tappe.indices.map { n in
            let t = tappe[n]
            return t.stato == "adesso" || t.stato == "ferma" || (!qui && n == tappe.count - 1 && t.stato == "fatta")
        }
    }


    func larghezzaCapsula(_ a: AdessoStep, _ tappe: [TappaVista], _ L: Lavorazione, _ m: MomentoApp,
                          minima: CGFloat = 468) -> CGFloat {
        let parola = parolaAdesso(a, L, m) + (m == .nessuno && !a.nuovo.isEmpty ? ", " + a.nuovo : "")
        let testa = 15 + 7 + Self.misura(nomeAdesso(a, L), 13, .semibold) + 7 + Self.misura("·", 13) + 7 + Self.misura(parola, 13, .medium)
        let tappeMin = tappe.map { Self.minimoTappa($0, nomi: true) }.reduce(0, +) + 4 * CGFloat(max(0, tappe.count - 1))

        let aria: CGFloat = minima < 468 ? 10 * CGFloat(tappe.count) : 0
        return max(minima, max(testa, tappeMin + aria) + 24)
    }


    static func larghezzeTappe(_ tappe: [TappaVista], interna: CGFloat, nomi tutti: Bool) -> [CGFloat] {
        let nomi = nomiTappe(tappe, tutti: tutti)
        let minimi = tappe.indices.map { minimoTappa(tappe[$0], nomi: nomi[$0]) }
        var fisse = Set<Int>()
        var w: [CGFloat] = []
        for _ in 0..<3 {
            let liberi = tappe.indices.filter { !fisse.contains($0) }
            let resto = interna - fisse.map { minimi[$0] }.reduce(0, +)
            let pesi = liberi.map { peso(tappe[$0].id) }.reduce(0, +)
            w = tappe.indices.map { n in fisse.contains(n) ? minimi[n] : resto * peso(tappe[n].id) / max(pesi, 0.01) }
            let sotto = liberi.filter { w[$0] < minimi[$0] }
            if sotto.isEmpty { break }
            fisse.formUnion(sotto)
        }
        return w
    }


    func tappeCapsula(_ st: StepSpunto, _ L: Lavorazione, _ m: MomentoApp) -> [TappaVista] {
        switch m {
        case .registra:
            return []
        case .invio:
            let nomi = ["tappa_trascrivo", "tappa_aspetto", "tappa_rileggo", "tappa_scope_nuovo"]
            let ids = ["trascrivo", "aspetto", "rileggo", "scope_nuovo"]

            let testo = store.paroleInViaggio[spunto.id].map { !$0.audio } ?? false


            let perAgente = L.sessione.aperta
            return zip(ids, nomi).compactMap { id, chiave in
                if testo && id == "trascrivo" { return nil }
                if perAgente && ["rileggo", "scope_nuovo"].contains(id) { return nil }
                return parola(chiave).map { TappaVista(id: id, nome: $0, stato: "dopo") }
            }
        case .nessuno:
            return (st.adesso?.tappe ?? []).map { TappaVista(id: $0.id, nome: $0.nome, stato: $0.stato) }
        }
    }

    @ViewBuilder
    func tratto(pieno: Bool, minimo: CGFloat) -> some View {
        Group {
            if pieno {
                Rectangle().fill(Color.primary.opacity(0.42)).frame(height: 2)
            } else {
                Linea().stroke(Color.primary.opacity(0.26), style: StrokeStyle(lineWidth: 2, dash: [2, 3])).frame(height: 2)
            }
        }
        .frame(minWidth: minimo, maxWidth: .infinity)
        .padding(.horizontal, minimo < 14 ? 5 : 8)
        .padding(.top, 13)
    }

    @ViewBuilder
    func cerchioStep(_ p: PassoStep, primo: Bool, senzaNome: Bool, senzaOra: Bool, piccolo: Bool = false,
                     giu: Bool = false, sotto: [String] = []) -> some View {
        let fatto = p.stato == "fatto"
        let rifare = p.stato == "rifare"
        ZStack {
            if fatto {
                Circle().fill(PassiStile.verde).frame(width: 22, height: 22)
                Image(systemName: "checkmark").font(.system(size: 11, weight: .bold)).foregroundStyle(.white)
            } else if rifare {
                Circle().fill(Color.primary.opacity(0.16)).frame(width: 22, height: 22)
                Circle().strokeBorder(Color.primary.opacity(0.5), lineWidth: 1.5).frame(width: 22, height: 22)
                Image(systemName: "arrow.clockwise").font(.system(size: 11, weight: .semibold)).foregroundStyle(.primary)
            } else if p.stato == "saltato" {
                Image(systemName: "minus.circle").font(.system(size: 18)).foregroundStyle(.tertiary)
            } else {
                Circle().strokeBorder(Color.primary.opacity(0.42), lineWidth: 1.5).frame(width: 18, height: 18)
            }
        }
        .frame(width: 22, height: 28)
        .overlay(alignment: primo ? .topLeading : .top) {
            if !senzaNome {
                VStack(alignment: primo ? .leading : .center, spacing: 1) {
                    Text(p.nome).font(piccolo ? PassiStile.piccolo : PassiStile.testo)
                        .foregroundStyle(fatto ? (senzaOra ? PassiStile.chiaro : Color.primary)
                            : (rifare ? PassiStile.chiaro : Color.secondary))
                        .strikethrough(p.stato == "saltato")

                    if !senzaOra {
                        ForEach(Array(sotto.enumerated()), id: \.offset) { _, r in
                            Text(r).font(PassiStile.piccolo).foregroundStyle(.secondary)
                        }
                    }
                }
                .fixedSize()
                .offset(y: giu ? 47 : 31)
            }
        }
        .help(p.quando_frase.isEmpty ? p.nome : "\(p.nome), \(p.quando_frase)")
        .accessibilityElement(children: .ignore)

        .accessibilityLabel(Self.perVoiceOver([p.nome, parolaStato(p.stato), p.quando_frase]))
    }

    @ViewBuilder
    func fineStep(_ f: FineStep?, arrivata: Bool) -> some View {
        Image(systemName: arrivata ? "flag.fill" : "flag")
            .font(.system(size: 17, weight: .semibold))
            .foregroundStyle(arrivata ? PassiStile.verde : Color.secondary)
            .frame(width: 22, height: 28)
            .overlay(alignment: .topTrailing) {
                if let f {
                    VStack(alignment: .trailing, spacing: 1) {
                        Text(f.nome).font(arrivata ? PassiStile.testo.weight(.semibold) : PassiStile.testo)
                            .foregroundStyle(arrivata ? PassiStile.verde : Color.secondary)
                        if !f.sotto.isEmpty {
                            Text(f.sotto).font(PassiStile.piccolo).foregroundStyle(.secondary)
                        }
                    }
                    .fixedSize()
                    .offset(y: 31)
                }
            }
            .accessibilityElement(children: .ignore)

            .accessibilityLabel(Self.perVoiceOver([f?.nome, parolaStato(arrivata ? "fatto" : "dopo"), f?.sotto]))
    }




    func tonoAdesso(_ a: AdessoStep, _ m: MomentoApp) -> String {
        if m == .registra { return "registra" }
        if m == .invio { return "sistema" }
        if a.colore == "fermo" || a.modo == "fermo" { return "fermo" }
        if a.colore == "te" || a.modo == "tocca_a_te" || a.chi == "te" { return "te" }
        return "sistema"
    }


    static let modiAlLavoro: Set<String> = ["trascrivo", "rileggo", "capisco"]


    func parolaAdesso(_ a: AdessoStep, _ L: Lavorazione, _ m: MomentoApp) -> String {
        let c = L.gestoFondo?.campo
        switch m {
        case .registra: return c?.registro?.passo_parola ?? a.parola
        case .invio:



            if let p = store.paroleInViaggio[spunto.id] {
                let chiave = p.inAttesa ? "step_in_attesa"
                    : p.confermato ? (p.audio ? "step_arrivato" : "step_arrivate") : "step_mandato"
                return parola(chiave) ?? ""
            }

            return c?.invio?.passo_parola ?? a.parola
        case .nessuno: return a.parola
        }
    }

    @ViewBuilder
    func simboloAdesso(_ a: AdessoStep, _ m: MomentoApp, _ tono: String) -> some View {
        let colore: Color = tono == "fermo" ? PassiStile.arancio : (tono == "te" || tono == "registra" ? .white : .primary)
        let modo = m == .nessuno ? a.modo : (m == .registra ? "registra" : "trascrivo")
        Group {
            switch modo {
            case "tocca_a_te": Image(systemName: "hand.raised.fill")
            case "aspetto", "in_fila": Image(systemName: "hourglass")
            case "fermo": Image(systemName: "exclamationmark.triangle.fill")
            case "agente": Image(systemName: "apple.terminal")
            case "registra": Image(systemName: "circle.fill").font(.system(size: 8))
            case _ where Self.modiAlLavoro.contains(modo): ProgressView().controlSize(.mini)

            default: Image(systemName: a.chi == "te" ? "hand.raised.fill" : "circle")
            }
        }
        .font(.system(size: 13, weight: .semibold))
        .foregroundStyle(colore)
        .frame(width: 15, height: 15)
    }

    @ViewBuilder
    func testaPillola(_ a: AdessoStep, _ L: Lavorazione, _ m: MomentoApp, _ tono: String) -> some View {
        let parolaQui = parolaAdesso(a, L, m)
        HStack(spacing: 7) {
            simboloAdesso(a, m, tono)
            Text(nomeAdesso(a, L)).fontWeight(.semibold)
            if m == .nessuno, !a.nuovo.isEmpty {
                Text("·").opacity(0.7)
                Text("\(parolaQui), \(Text(a.nuovo).fontWeight(.semibold))")
            } else if !parolaQui.isEmpty {
                Text("·").opacity(0.7)
                Text(parolaQui)
            }
        }
        .font(PassiStile.testo)
        .lineLimit(1)
        .fixedSize()
    }

    @ViewBuilder
    func pillola(_ a: AdessoStep, _ L: Lavorazione, _ i: Inspiration, _ m: MomentoApp, conSotto: Bool = true) -> some View {
        let tono = tonoAdesso(a, m)


        let forma = RoundedRectangle(cornerRadius: 14, style: .circular)
        testaPillola(a, L, m, tono)
            .foregroundStyle(tono == "fermo" ? PassiStile.arancio : (tono == "sistema" ? Color.primary : .white))
            .padding(.leading, 10)
            .padding(.trailing, 13)
            .frame(height: 28)
            .background(forma.fill(fondoPillola(tono)))
            .overlay(forma.strokeBorder(bordoPillola(tono), lineWidth: 1))

            .background(forma.inset(by: -4).fill(alonePillola(tono)))
            .overlay(alignment: .top) {
                if conSotto, m == .nessuno, !a.sotto.isEmpty {
                    Text(a.sotto).font(PassiStile.piccolo).foregroundStyle(PassiStile.chiaro).fixedSize().offset(y: 34)
                }
            }
            .accessibilityElement(children: .combine)

            .accessibilityValue(parolaStato("adesso") ?? "")
    }

    func fondoPillola(_ tono: String) -> Color {
        switch tono {
        case "te": PassiStile.blu
        case "registra": Color.red
        case "fermo": PassiStile.arancio.opacity(0.16)
        default: Color.primary.opacity(0.08)
        }
    }

    func bordoPillola(_ tono: String) -> Color {
        switch tono {
        case "te": PassiStile.blu
        case "registra": Color.red
        case "fermo": PassiStile.arancio.opacity(0.7)
        default: Color.primary.opacity(0.4)
        }
    }

    func alonePillola(_ tono: String) -> Color {
        switch tono {
        case "te": PassiStile.blu.opacity(0.2)
        case "registra": Color.red.opacity(0.2)
        default: .clear
        }
    }


    static func peso(_ id: String) -> CGFloat {
        switch id {
        case "trascrivo": 1.1
        case "aspetto": 2.4
        case "rileggo": 1
        case "scope_nuovo", "resta": 1.15
        default: 1.15
        }
    }




    @ViewBuilder
    func capsula(_ a: AdessoStep, _ tappe: [TappaVista], _ L: Lavorazione, _ i: Inspiration, _ m: MomentoApp,
                 larga: CGFloat, nomi: Bool) -> some View {
        let tono = tonoAdesso(a, m)
        let interna = larga - 24
        let spazio: CGFloat = 4
        let utile = interna - spazio * CGFloat(max(0, tappe.count - 1))
        let larghezze = Self.larghezzeTappe(tappe, interna: utile, nomi: nomi)
        let conNome = Self.nomiTappe(tappe, tutti: nomi)
        let qui = tappe.firstIndex { $0.stato == "adesso" }
        let ferma = tappe.firstIndex { $0.stato == "ferma" }

        let fino: Int? = m == .invio ? nil : (qui ?? ferma.map { $0 - 1 } ?? (tappe.allSatisfy { $0.stato == "fatta" } ? tappe.count - 1 : nil))
        let pieno: CGFloat = fino.map { f in f < 0 ? 0 : 12 + larghezze.prefix(f + 1).reduce(0, +) + spazio * CGFloat(f) } ?? 0
        let forma = RoundedRectangle(cornerRadius: 12, style: .continuous)
        VStack(alignment: .leading, spacing: 5) {
            VStack(alignment: .leading, spacing: 1) {
                testaPillola(a, L, m, tono)
                    .foregroundStyle(tono == "fermo" ? PassiStile.arancio : (tono == "te" ? .white : Color.primary))
                    .frame(height: 26)
                HStack(alignment: .top, spacing: spazio) {
                    ForEach(Array(tappe.enumerated()), id: \.offset) { n, t in
                        tappaCapsula(t, Self.tonoTappe(tono, tappe), m == .nessuno ? a.modo : "trascrivo",
                                     nome: conNome[n])
                            .frame(width: larghezze[n], alignment: .leading)
                    }
                }
            }
            .padding(.horizontal, 12)
            .padding(.bottom, 8)
            .frame(width: larga, alignment: .leading)
            .background(alignment: .leading) {
                if tono == "te", Self.tonoTappe(tono, tappe) != tono {


                    ZStack(alignment: .top) {
                        forma.fill(Color.primary.opacity(0.03))
                        Rectangle().fill(PassiStile.blu).frame(height: 27)
                    }
                    .clipShape(forma)
                } else if tono == "te" {
                    forma.fill(PassiStile.blu)
                } else {
                    ZStack(alignment: .leading) {
                        forma.fill(tono == "fermo" ? PassiStile.arancio.opacity(0.05) : Color.primary.opacity(0.03))
                        Rectangle().fill(tono == "fermo" ? PassiStile.arancio.opacity(0.2) : Color.primary.opacity(0.27))
                            .frame(width: pieno)
                    }
                    .clipShape(forma)
                }
            }
            .overlay(forma.strokeBorder(tono == "fermo" ? PassiStile.arancio.opacity(0.7)
                : (tono == "te" ? PassiStile.blu : Color.primary.opacity(0.4)), lineWidth: 1))
            .background(forma.inset(by: -4).fill(tono == "te" ? PassiStile.blu.opacity(0.2) : .clear))
            if m == .nessuno, !a.sotto.isEmpty {
                HStack(spacing: 5) {
                    Image(systemName: sottoConAudio(L) ? "mic.fill" : "text.alignleft")
                        .font(.system(size: 11)).foregroundStyle(PassiStile.blu)
                    Text(a.sotto).font(PassiStile.piccolo).foregroundStyle(PassiStile.chiaro)
                }
                .padding(.leading, 12)
                .fixedSize()
            }
        }
        .accessibilityElement(children: .combine)
        .accessibilityValue(parolaStato("adesso") ?? "")
    }


    func sottoConAudio(_ L: Lavorazione) -> Bool {
        let sue = L.vociFila.filter { $0.di == "owner" && ($0.tipo == "audio" || ($0.tipo == "parole" && !($0.parole?.ricevuta ?? []).isEmpty)) }
        return sue.last?.tipo != "parole"
    }

    @ViewBuilder
    func tappaCapsula(_ t: TappaVista, _ tono: String, _ modo: String, nome conNome: Bool) -> some View {
        let te = tono == "te"
        let fermoTono = tono == "fermo"
        let segmento: Color = {
            switch t.stato {
            case "ferma": return PassiStile.arancio
            case "fatta": return te ? Color.white.opacity(0.85) : Color.primary.opacity(0.6)
            case "adesso": return te ? Color.white.opacity(0.85) : Color.primary
            default: return te ? Color.white.opacity(0.32) : Color.primary.opacity(0.14)
            }
        }()
        let nome: Color = {
            if t.stato == "ferma" { return te ? .white : PassiStile.arancio }
            if te { return t.stato == "dopo" ? Color.white.opacity(0.72) : .white }
            switch t.stato {
            case "fatta": return fermoTono ? PassiStile.arancio : Color.primary.opacity(0.8)
            case "adesso": return Color.primary
            default: return Color.primary.opacity(0.5)
            }
        }()
        VStack(alignment: .leading, spacing: 5) {
            RoundedRectangle(cornerRadius: 3).fill(segmento).frame(height: 5)
            HStack(spacing: 4) {
                switch t.stato {
                case "fatta":
                    Image(systemName: "checkmark").font(.system(size: 10, weight: .bold))
                        .foregroundStyle(te ? .white : PassiStile.verde)
                case "ferma":
                    Image(systemName: "exclamationmark.triangle.fill").font(.system(size: 10))
                        .foregroundStyle(te ? Color(red: 1, green: 0.82, blue: 0.54) : PassiStile.arancio)
                case "adesso":
                    if modo == "aspetto" || modo == "in_fila" {
                        Image(systemName: "hourglass").font(.system(size: 10, weight: .semibold))
                    } else {
                        ProgressView().controlSize(.mini).frame(width: 12, height: 12)
                    }
                default:
                    EmptyView()
                }
                if conNome {
                    Text(t.nome).font(t.stato == "adesso" || t.stato == "ferma" ? PassiStile.piccoloForte : PassiStile.piccolo)
                        .lineLimit(1)
                        .fixedSize()
                }
            }
            .foregroundStyle(nome)

            .accessibilityElement(children: .ignore)
            .accessibilityLabel(Self.perVoiceOver([t.nome, parolaStato(t.stato)]))
        }
    }



    @ViewBuilder
    func filaAPassi(_ L: Lavorazione, _ i: Inspiration, _ m: MomentoApp) -> some View {
        let voci = vociVista(L, i, m)
        VStack(alignment: .leading, spacing: 0) {
            ForEach(Array(voci.enumerated()), id: \.element.id) { _, v in
                voceVista(v, L, i, m).id(v.id)

                    .onGeometryChange(for: CGFloat.self, of: { $0.size.height }) { altezzeFila[v.id] = $0 }
            }
        }
        .background(alignment: .topLeading) {

            Rectangle().fill(Superficie.traccia).frame(width: 2).padding(.vertical, 6).padding(.leading, 116)
        }
        .accessibilityElement(children: .contain)
    }



    func vociVista(_ L: Lavorazione, _ i: Inspiration, _ m: MomentoApp) -> [VoceVista] {
        var voci = L.vociFila.map { VoceVista(voce: $0, forma: $0.forma, sotto: $0.sotto, titolo: $0.titolo, nuova: $0.nuova) }


        for a in store.audiDaParte where a.voce == spunto.id {
            let k = voci.firstIndex { !$0.voce.quando.isEmpty && $0.voce.quando > a.quando } ?? voci.count
            voci.insert(voceDaParte(a), at: k)
        }
        guard m == .invio else { return voci }
        let inv = L.gestoFondo?.campo?.invio
        let viaggio = store.paroleInViaggio[spunto.id]
        let aParole = viaggio.map { !$0.audio } ?? false
        voci = voci.map { v in
            var w = v
            w.nuova = false
            if v.voce.tipo == "parole", v.forma == "piena", (v.voce.parole?.ricevuta ?? []).isEmpty { w.forma = "riga" }
            if v.voce.tipo == "scope", v.forma == "piena" {
                w.forma = "attenuata"
                w.titolo = parola("fila_scope_prima") ?? v.titolo

                w.sotto = (aParole ? parola("fila_scope_prima_rileggo_scritto") : nil) ?? inv?.scope_sotto ?? v.sotto
                w.linkInvio = parola("vedi_comera")
            }
            return w
        }

        let ora = viaggio.map { Self.oraDi($0.quando) } ?? Quando.ora24(adessoVista())

        let quando = (inv?.quando_frase ?? parola("fila_invio_quando") ?? "").replacingOccurrences(of: "{ora}", with: ora)



        let ricevuta: [[String: String]] = if let p = viaggio {
            p.inAttesa ? [["id": "invio", "parola": parola("ricevuta_in_attesa") ?? "", "stato": "lavoro"]]
                : p.confermato ? [["id": "invio", "parola": parola("ricevuta_arrivato") ?? inv?.ricevuta ?? "", "stato": "ok"]]
                : [["id": "invio", "parola": parola("ricevuta_mandato") ?? "", "stato": "lavoro"]]
        } else {
            [["id": "invio", "parola": inv?.ricevuta ?? parola("ricevuta_mando") ?? "", "stato": "lavoro"]]
        }
        if let p = viaggio, aParole {
            let f = VoceFila.vuota(["id": "parole-in-invio", "tipo": "parole", "ora": ora, "quando": p.quando, "di": "owner",
                                    "segno": "persona", "forma": "piena", "parole": ["testo": p.testo, "ricevuta": ricevuta]])


            let sotto = parola("fila_scritte_quando", ["quando": quando]) ?? quando
            voci.append(VoceVista(voce: f, forma: "piena", sotto: sotto, titolo: parola("fila_parole_tue") ?? "", nuova: true))
        } else {
            let secondi = viaggio?.secondi ?? Registratore.condiviso.secondi
            let f = VoceFila.vuota(["id": "audio-in-invio", "tipo": "audio", "ora": ora, "quando": viaggio?.quando ?? "",
                                    "di": "owner", "segno": "persona", "forma": "piena",
                                    "audio": ["durata_frase": Registratore.durata(secondi), "quando_frase": quando,
                                              "ricevuta": ricevuta]])
            let titolo = inv?.audio_titolo ?? parola("fila_audio") ?? ""
            voci.append(VoceVista(voce: f, forma: "piena", sotto: "", titolo: titolo, nuova: true))
        }
        return voci
    }



    func voceDaParte(_ a: AudioDaParte) -> VoceVista {
        let ora = Self.oraDi(a.quando)
        let oggi = a.quando.prefix(10) == Registratore.iso(adessoVista()).prefix(10)
        let quando = oggi ? (parola("fila_invio_quando", ["ora": ora]) ?? "") : ""
        let ricevuta: [[String: String]] = [["id": "da_parte", "parola": parola("ricevuta_da_parte") ?? "", "stato": "fermo"]]
        let f = VoceFila.vuota(["id": "da-parte-" + a.file, "tipo": "audio", "ora": ora, "quando": a.quando, "di": "owner",
                                "segno": "persona", "forma": "piena",
                                "audio": ["file": a.file, "durata_frase": a.secondi > 0 ? Registratore.durata(a.secondi) : "",
                                          "quando_frase": quando, "ricevuta": ricevuta]])
        var v = VoceVista(voce: f, forma: "piena", sotto: "", titolo: parola("fila_audio") ?? "", nuova: false)
        v.motivo = a.frase
        return v
    }

    @ViewBuilder
    func voceVista(_ v: VoceVista, _ L: Lavorazione, _ i: Inspiration, _ m: MomentoApp) -> some View {
        let sua = v.voce.di == "owner"
        let piccola = ["riga", "attenuata", "quieta"].contains(v.forma) || v.voce.tipo == "gesto"
        HStack(alignment: .top, spacing: 10) {
            HStack(spacing: 5) {
                if sua, let tu = parola("fila_tu") {
                    Text(tu).fontWeight(.semibold).foregroundStyle(PassiStile.blu)
                }
                Text(v.voce.ora).fontWeight(v.nuova ? .semibold : .regular)
                    .foregroundStyle(v.nuova ? Color.primary : Color.secondary)
            }
            .font(PassiStile.piccolo)
            .monospacedDigit()
            .lineLimit(1)
            .frame(width: 96, alignment: .trailing)
            .padding(.top, sua ? (piccola ? 4 : 6) : 3)
            nodo(v.voce.segno)
                .frame(width: 24)
            corpoVoce(v, L, i)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        .padding(.bottom, piccola ? 8 : 12)
        .transition(.opacity.combined(with: .move(edge: .bottom)))
    }

    @ViewBuilder
    func nodo(_ segno: String) -> some View {
        ZStack {
            switch segno {
            case "persona":
                Circle().fill(PassiStile.nodoOwner)
                Image(systemName: "person.fill").font(.system(size: 10)).foregroundStyle(.white)
            case "ok":
                Circle().fill(PassiStile.verde)
                Image(systemName: "checkmark").font(.system(size: 10, weight: .bold)).foregroundStyle(.white)
            case "fermo":
                Circle().fill(Superficie.pagina)
                Image(systemName: "exclamationmark.triangle.fill").font(.system(size: 14)).foregroundStyle(PassiStile.arancio)
            case "lavoro", "attesa", "agente":
                Circle().fill(Superficie.scheda)
                Circle().strokeBorder(Color.primary.opacity(0.45), lineWidth: 1.5)
                if segno == "lavoro" {
                    ProgressView().controlSize(.mini).frame(width: 12, height: 12)
                } else {
                    Image(systemName: segno == "attesa" ? "hourglass" : "apple.terminal").font(.system(size: 9, weight: .semibold))
                }
            case "domanda":
                Circle().fill(Superficie.pagina)
                Circle().fill(Color.primary.opacity(0.14))
                Image(systemName: "questionmark").font(.system(size: 10, weight: .bold))
            default:
                Circle().fill(Superficie.pagina)
                Circle().fill(Color.primary.opacity(0.14))
                Image(systemName: "smallcircle.filled.circle").font(.system(size: 10))
            }
        }
        .frame(width: 20, height: 20)
    }



    @ViewBuilder
    func corpoVoce(_ v: VoceVista, _ L: Lavorazione, _ i: Inspiration) -> some View {


        switch v.voce.tipo {
        case "parole": corpoParole(v, L, i)
        case "scope": corpoScope(v, L, i)
        case "domanda": corpoDomanda(v)
        case "audio": corpoAudio(v, i)
        case "lavoro": corpoLavoro(v, L, i)
        case "gesto": corpoGesto(v)
        case "step_fatto": corpoStepFatto(v, L, i)
        case "sistema": corpoSistema(v, L)
        case "agente": corpoAgente(v, L)
        case "risultato": corpoRisultato(v, L, i)
        case "riepilogo": corpoRiepilogo(v, L, i)
        default: rigaChiusa(v, aperta: false, cliccabile: false) {}
        }
    }


    @ViewBuilder
    func suo<C: View>(_ piccolo: Bool, bordo: Bool = true, @ViewBuilder _ contenuto: () -> C) -> some View {
        let forma = RoundedRectangle(cornerRadius: 10, style: .continuous)
        contenuto()
            .padding(.horizontal, 12)
            .padding(.top, piccolo ? 3 : 6)
            .padding(.bottom, piccolo ? 4 : 8)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(PassiStile.suo, in: forma)
            .overlay(forma.strokeBorder(bordo ? PassiStile.suoBordo : Color.clear, lineWidth: 1))
    }


    @ViewBuilder
    func rigaChiusa(_ v: VoceVista, aperta: Bool, grigia: Bool = false, forte: Bool = false, linkParola: String? = nil,
                    cliccabile: Bool = true, freccia: Bool = true, righe: Int = 1,
                    azione: @escaping () -> Void) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 6) {

            Image(systemName: aperta ? "chevron.down" : "chevron.right")
                .font(.system(size: 10, weight: .semibold)).foregroundStyle(.tertiary)
                .frame(width: 12)
                .opacity(freccia ? 1 : 0)
                .accessibilityHidden(!freccia)
            Group {
                if v.sotto.isEmpty {
                    Text(v.titolo).fontWeight(forte ? .semibold : .regular)
                } else if forte {
                    Text("\(Text(v.titolo).fontWeight(.semibold)) \(Text(v.sotto).foregroundStyle(.secondary))")
                } else {
                    Text("\(v.titolo)\(Text(" · " + v.sotto).foregroundStyle(.secondary))")
                }
            }
            .foregroundStyle(grigia ? Color.secondary : Color.primary)
            .lineLimit(aperta ? nil : righe)
            Spacer(minLength: 12)
            if let l = linkParola {
                Button(l, action: azione).buttonStyle(.link).font(PassiStile.testo).fixedSize()
            }
        }
        .font(PassiStile.testo)
        .padding(.top, 2)
        .contentShape(Rectangle())
        .onTapGesture(perform: azione)

        .pulsantePerVoiceOver(cliccabile, azione)
    }

    func apri(_ id: String) {
        if aperteFila.contains(id) { aperteFila.remove(id) } else { aperteFila.insert(id) }
    }

    @ViewBuilder
    func corpoParole(_ v: VoceVista, _ L: Lavorazione, _ i: Inspiration) -> some View {
        let p = v.voce.parole
        let ricevuta = p?.ricevuta ?? []
        let aperta = aperteFila.contains(v.voce.id)
        if !ricevuta.isEmpty {

            suo(false) {
                VStack(alignment: .leading, spacing: 0) {
                    HStack(spacing: 10) {
                        tessera("text.alignleft")
                        VStack(alignment: .leading, spacing: 1) {
                            Text(v.titolo).fontWeight(.semibold)
                            if !v.sotto.isEmpty { Text(v.sotto).font(PassiStile.piccolo).foregroundStyle(.secondary) }
                        }
                    }
                    ricevutaVista(ricevuta).padding(.top, 7)
                    if let t = p?.testo, !t.isEmpty {
                        Text("«\(t)»").padding(.top, 7).fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
        } else if v.forma == "piena" || aperta {
            suo(false) {
                VStack(alignment: .leading, spacing: 5) {
                    Text(v.titolo).font(PassiStile.piccolo.weight(.medium)).foregroundStyle(PassiStile.chiaro)
                    if let t = p?.testo, !t.isEmpty {
                        Text("«\(Self.unaRiga(t))»").lineLimit(aperta ? nil : 2).fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
            .onTapGesture { if v.forma != "piena" { apri(v.voce.id) } }
            .pulsantePerVoiceOver(v.forma != "piena") { apri(v.voce.id) }
        } else {
            suo(true) {
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Image(systemName: "chevron.right").font(.system(size: 10, weight: .semibold)).foregroundStyle(.tertiary)
                        .frame(width: 12)
                    Text("\(v.titolo) \(Text("«\(Self.unaRiga(p?.testo ?? ""))»").foregroundStyle(PassiStile.chiaro))")
                        .lineLimit(1)
                }
                .font(PassiStile.testo)
            }
            .contentShape(Rectangle())
            .onTapGesture { apri(v.voce.id) }
            .pulsantePerVoiceOver { apri(v.voce.id) }
        }
    }

    static func unaRiga(_ s: String) -> String { s.replacingOccurrences(of: "\n", with: " ") }

    @ViewBuilder
    func tessera(_ simbolo: String) -> some View {
        RoundedRectangle(cornerRadius: 7, style: .continuous).fill(PassiStile.nodoOwner)
            .frame(width: 26, height: 26)
            .overlay(Image(systemName: simbolo).font(.system(size: 13, weight: .semibold)).foregroundStyle(.white))
    }

    @ViewBuilder
    func ricevutaVista(_ pezzi: [PezzoRicevuta]) -> some View {
        HStack(spacing: 6) {
            ForEach(Array(pezzi.enumerated()), id: \.offset) { n, pz in
                if n > 0 { Text("·").foregroundStyle(.secondary) }
                HStack(spacing: 4) {
                    switch pz.stato {
                    case "ok":
                        Image(systemName: "checkmark").font(.system(size: 11, weight: .bold)).foregroundStyle(PassiStile.verde)
                    case "fermo":
                        Image(systemName: "exclamationmark.triangle.fill").font(.system(size: 11)).foregroundStyle(PassiStile.arancio)
                    default:
                        ProgressView().controlSize(.mini).frame(width: 13, height: 13)
                    }
                    Text(pz.parola)
                        .foregroundStyle(pz.stato == "fermo" ? PassiStile.arancio : (pz.stato == "ok" ? PassiStile.chiaro : Color.primary))
                }
                .fixedSize()
            }
        }
        .font(PassiStile.piccolo.weight(.medium))
    }

    @ViewBuilder
    func onda(_ seme: String) -> some View {

        let h = seme.unicodeScalars.reduce(UInt32(7)) { ($0 &* 31) &+ $1.value }
        HStack(alignment: .center, spacing: 2) {
            ForEach(0..<30, id: \.self) { k in
                let x = (h >> UInt32(k % 24)) &+ UInt32(k * 7)
                Capsule().fill(Color.primary.opacity(0.55)).frame(width: 2, height: CGFloat(4 + Int(x % 15)))
            }
        }
        .frame(minWidth: 40, idealWidth: 136, maxWidth: 136, minHeight: 20, maxHeight: 20, alignment: .leading)
        .clipped()
    }

    @ViewBuilder
    func testaAudio(_ titolo: String, _ sotto: String, file: String, _ i: Inspiration) -> some View {
        HStack(spacing: 10) {
            tessera("mic.fill")
            VStack(alignment: .leading, spacing: 1) {
                Text(titolo).fontWeight(.semibold)
                if !sotto.isEmpty { Text(sotto).font(PassiStile.piccolo).foregroundStyle(.secondary).monospacedDigit() }
            }
            .fixedSize()
            onda(file.isEmpty ? titolo : file).padding(.leading, 6)
            if !file.isEmpty {
                LettoreAudio(file: file, ispirazione: i).buttonStyle(.link).font(PassiStile.piccolo).fixedSize()
            }
            Spacer(minLength: 0)
        }
    }

    @ViewBuilder
    func corpoAudio(_ v: VoceVista, _ i: Inspiration) -> some View {
        let a = v.voce.audio
        let aperta = aperteFila.contains(v.voce.id)
        suo(false) {
            VStack(alignment: .leading, spacing: 0) {
                testaAudio(v.titolo, [a?.durata_frase ?? "", a?.quando_frase ?? ""].filter { !$0.isEmpty }.joined(separator: " · "),
                           file: a?.file ?? "", i)
                if let r = a?.ricevuta, !r.isEmpty { ricevutaVista(r).padding(.top, 7) }
                if let a, !a.trascrizione.isEmpty, a.trascrizione_forma != "niente" {
                    let piena = a.trascrizione_forma == "piena"
                    Text("«\(Self.unaRiga(a.trascrizione))»")
                        .foregroundStyle(piena || aperta ? Color.primary : PassiStile.chiaro)
                        .lineLimit(aperta ? nil : (piena ? 3 : 1))
                        .fixedSize(horizontal: false, vertical: true)
                        .padding(.top, piena ? 7 : 6)
                        .onTapGesture { if !piena { apri(v.voce.id) } }
                        .pulsantePerVoiceOver(!piena) { apri(v.voce.id) }
                    if piena, let l = v.voce.link, l.apre == "trascrizione" {
                        Button(aperta ? i.t("nascondi") : l.parola) { apri(v.voce.id) }
                            .buttonStyle(.link).font(PassiStile.testo).fixedSize()
                    }
                } else if let a, a.trascrizione.isEmpty, !a.sentito.isEmpty {

                    Text("«\(Self.unaRiga(a.sentito))»")
                        .foregroundStyle(PassiStile.chiaro)
                        .lineLimit(aperta ? nil : 3)
                        .fixedSize(horizontal: false, vertical: true)
                        .padding(.top, 7)
                        .onTapGesture { apri(v.voce.id) }
                        .pulsantePerVoiceOver { apri(v.voce.id) }
                }

                if !v.motivo.isEmpty { motivoVista(v.motivo).padding(.top, 8) }
            }
        }
    }

    @ViewBuilder
    func corpoScope(_ v: VoceVista, _ L: Lavorazione, _ i: Inspiration) -> some View {
        let aperta = aperteFila.contains(v.voce.id)
        let s = v.voce.scope
        if v.forma == "piena" {
            VStack(alignment: .leading, spacing: 7) {
                if v.voce.segno == "ok" {
                    Text("\(Text(v.titolo).fontWeight(.semibold))\(Text(v.sotto.isEmpty ? "" : " " + v.sotto).foregroundStyle(PassiStile.chiaro))")
                        .padding(.top, 1)
                } else {
                    Text(v.titolo).padding(.top, 1)
                }
                if let s { schedaScope(s, i, voce: v.voce.id) }
            }
        } else {
            VStack(alignment: .leading, spacing: 8) {
                rigaChiusa(v, aperta: aperta, grigia: v.forma == "attenuata", linkParola: v.linkInvio ?? v.voce.link?.parola) {
                    apri(v.voce.id)
                }
                if aperta, let s { schedaScope(s, i, voce: v.voce.id) }
            }
        }
    }



    @ViewBuilder
    func schedaScope(_ s: ScopeFilaBlocco, _ i: Inspiration, voce: String) -> some View {
        let forma = RoundedRectangle(cornerRadius: 12, style: .continuous)
        VStack(alignment: .leading, spacing: 8) {
            ForEach(Array(s.campi.enumerated()), id: \.offset) { _, c in
                campoScopeVista(c)
            }

            let lungo = s.come_prima.map { $0.nome.count + $0.valore.count + 3 }.reduce(0, +) > 240

            let chiaveComePrima = "come-prima-" + voce
            let chiuso = lungo && !aperteFila.contains(chiaveComePrima)
            if !s.come_prima.isEmpty, lungo, let t = parola("fila_come_prima") {
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Image(systemName: chiuso ? "chevron.right" : "chevron.down")
                        .font(.system(size: 10, weight: .semibold)).foregroundStyle(.tertiary).frame(width: 12)
                    Text("\(Text(t).font(PassiStile.piccoloForte).foregroundStyle(.secondary))\(Text(chiuso ? "  " + s.come_prima.map(\.nome).joined(separator: " · ") : "").font(PassiStile.piccolo).foregroundStyle(.secondary))")
                        .lineLimit(chiuso ? 1 : nil)
                    Spacer(minLength: 0)
                }
                .contentShape(Rectangle())
                .onTapGesture { apri(chiaveComePrima) }
                .pulsantePerVoiceOver(true) { apri(chiaveComePrima) }
            }
            if !s.come_prima.isEmpty, !chiuso {
                VStack(alignment: .leading, spacing: 2) {
                    if !lungo, let t = parola("fila_come_prima") {
                        Text(t).font(PassiStile.piccoloForte).foregroundStyle(.secondary)
                    }
                    s.come_prima.enumerated().reduce(Text("")) { acc, e in
                        let (n, c) = e
                        let sep = Text(n > 0 ? " · " : "").foregroundStyle(.secondary)
                        return Text("\(acc)\(sep)\(c.nome) \(Text(c.valore).foregroundStyle(.secondary))")
                    }
                    .font(PassiStile.piccolo)
                    .fixedSize(horizontal: false, vertical: true)
                }
            }
        }
        .padding(.horizontal, 14)
        .padding(.top, 10)
        .padding(.bottom, 6)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Superficie.scheda, in: forma)
        .overlay(forma.strokeBorder(Superficie.bordo, lineWidth: 1))
    }

    @ViewBuilder
    func campoScopeVista(_ c: CampoScopeFila) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            HStack(spacing: 8) {


                let cambiato = c.cambiato && c.dalla.isEmpty ? (parola("stato_cambiato") ?? "") : ""
                Text(c.nome).font(PassiStile.piccoloForte).foregroundStyle(.secondary)
                    .accessibilityLabel(cambiato.isEmpty ? c.nome : "\(c.nome), \(cambiato)")
                if c.cambiato, !c.dalla.isEmpty {
                    Text(c.dalla).font(PassiStile.piccolo.weight(.medium)).foregroundStyle(PassiStile.blu)
                }
            }
            if !c.valore.isEmpty {
                Text(c.valore).fixedSize(horizontal: false, vertical: true)
            }
            ForEach(Array(c.punti.enumerated()), id: \.offset) { _, p in
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    if p.nuovo {
                        Circle().fill(PassiStile.blu).frame(width: 5, height: 5).alignmentGuide(.firstTextBaseline) { $0[.bottom] + 3 }
                    } else {
                        Text("·").foregroundStyle(.secondary)
                    }
                    Text(p.testo).fixedSize(horizontal: false, vertical: true)
                }
                .padding(.leading, 2)
            }
        }
        .padding(.vertical, c.cambiato ? 3 : 0)
        .padding(.horizontal, c.cambiato ? 10 : 0)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background {
            if c.cambiato {
                UnevenRoundedRectangle(topLeadingRadius: 0, bottomLeadingRadius: 0, bottomTrailingRadius: 8, topTrailingRadius: 8)
                    .fill(PassiStile.blu.opacity(0.10))
            }
        }
        .overlay(alignment: .leading) {
            if c.cambiato { Rectangle().fill(PassiStile.blu).frame(width: 2) }
        }
        .padding(.leading, c.cambiato ? -12 : 0)
    }



    @ViewBuilder
    func corpoDomanda(_ v: VoceVista) -> some View {
        let aperta = aperteFila.contains(v.voce.id)
        if v.forma == "piena" {
            schedaDomanda(v)
        } else {
            VStack(alignment: .leading, spacing: 8) {
                rigaChiusa(Self.rigaDomanda(v, aperta: aperta), aperta: aperta) { apri(v.voce.id) }
                if aperta, let d = v.voce.domanda, !d.testo.isEmpty { riquadroDomanda(d.testo) }
            }
        }
    }


    static func rigaDomanda(_ v: VoceVista, aperta: Bool) -> VoceVista {
        var w = v
        if !aperta, w.sotto.isEmpty { w.sotto = unaRiga(v.voce.domanda?.testo ?? "") }
        return w
    }

    @ViewBuilder
    func riquadroDomanda(_ testo: String) -> some View {
        let forma = RoundedRectangle(cornerRadius: 12, style: .continuous)
        Text(testo).fixedSize(horizontal: false, vertical: true)
            .padding(.horizontal, 14).padding(.vertical, 9)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Superficie.scheda, in: forma)
            .overlay(forma.strokeBorder(Superficie.bordo, lineWidth: 1))
    }

    @ViewBuilder
    func schedaDomanda(_ v: VoceVista) -> some View {
        let forma = RoundedRectangle(cornerRadius: 12, style: .continuous)
        VStack(alignment: .leading, spacing: 7) {
            Text(v.titolo).padding(.top, 1)
            if let d = v.voce.domanda, !d.testo.isEmpty {
                Text(d.testo).fixedSize(horizontal: false, vertical: true)
                    .padding(.horizontal, 14).padding(.vertical, 9)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(Superficie.scheda, in: forma)
                    .overlay(forma.strokeBorder(Superficie.bordo, lineWidth: 1))
            }
        }
    }

    @ViewBuilder
    func corpoGesto(_ v: VoceVista) -> some View {

        suo(true, bordo: false) {
            HStack(spacing: 6) {
                Image(systemName: v.voce.gesto?.icona == "terminale" ? "apple.terminal" : "checkmark")
                    .font(.system(size: 11, weight: .semibold)).foregroundStyle(PassiStile.chiaro)
                Text(v.voce.gesto?.parola ?? v.titolo).fontWeight(.medium)
            }
            .font(PassiStile.testo)
            .padding(.vertical, 2)
        }
    }

    @ViewBuilder
    func corpoStepFatto(_ v: VoceVista, _ L: Lavorazione, _ i: Inspiration) -> some View {
        let aperta = aperteFila.contains(v.voce.id)
        VStack(alignment: .leading, spacing: 8) {

            rigaChiusa(v, aperta: aperta, linkParola: v.voce.link?.parola, righe: 2) { apriFile(v.voce, L) }
            if aperta { contenutoLink(v.voce, L, i) }
        }
    }


    @ViewBuilder
    func contenutoLink(_ v: VoceFila, _ L: Lavorazione, _ i: Inspiration) -> some View {
        switch v.link?.apre ?? "" {
        case "scope":
            if let s = L.scopeFila { bloccoScope(s, L, i, soloLettura: true).padding(.leading, 18) }
        case "piano":
            if L.piano.c_e { piano(L.piano, i).padding(.leading, 18) }
        default:
            testoFileFila(v.id)
        }
    }


    @ViewBuilder
    func testoFileFila(_ id: String) -> some View {
        if let e = erroriFila[id] {
            motivoVista(e)
        } else if let t = testiFila[id] {
            Testolungo(testo: t)
        }
    }


    func apriFile(_ v: VoceFila, _ L: Lavorazione) {
        let file: String? = {
            if let f = v.link?.file, !f.isEmpty { return f }
            switch v.link?.apre ?? "" {
            case "scheda": return L.scheda
            case "ritorno": return L.lavoro.ritorno ?? L.lavoro.ritorno_parziale
            default: return nil
            }
        }()
        apriFileFila(v.id, file)
    }



    func apriFileFila(_ id: String, _ file: String?) {
        apri(id)
        guard aperteFila.contains(id), let file, !file.isEmpty else { return }
        fileFila[id] = file
        if testiFila[id] == nil, erroriFila[id] == nil {
            Task { await caricaFileFila(id, file) }
        } else {
            ricontrollaFileFila(solo: id)
        }
    }

    func caricaFileFila(_ id: String, _ file: String) async {
        let letto = await Task.detached { FileLetto.leggi(file) }.value
        switch letto {
        case let .testo(t, data):
            testiFila[id] = t
            dateFila[id] = data
            erroriFila[id] = nil
        case let .errore(e):

            erroriFila[id] = parola("file_non_si_legge", ["file": URL(fileURLWithPath: file).lastPathComponent]) ?? e
            testiFila[id] = nil
            dateFila[id] = nil
        }
    }


    func ricontrollaFileFila(solo: String? = nil) {
        for (id, file) in fileFila where aperteFila.contains(id) && (solo == nil || solo == id) {
            let prima = dateFila[id]
            let nonLetto = erroriFila[id] != nil
            Task {
                let data = await Task.detached { FileLetto.data(file) }.value
                if nonLetto || data != prima { await caricaFileFila(id, file) }
            }
        }
    }



    func apriLettura(_ g: PulsanteFila, _ L: Lavorazione) {
        let apre = g.verbo == "leggi_scheda" ? "scheda" : "ritorno"
        if let v = L.vociFila.last(where: { $0.link?.apre == apre }) {
            apriFile(v, L)
        } else {
            apriFileFila("fondo-\(apre)", apre == "scheda" ? L.scheda : (L.lavoro.ritorno ?? L.lavoro.ritorno_parziale))
        }
    }


    func letturaAperta(_ g: PulsanteFila, _ L: Lavorazione) -> Bool {
        guard ["leggi_scheda", "leggi_ritorno"].contains(g.verbo) else { return false }
        let apre = g.verbo == "leggi_scheda" ? "scheda" : "ritorno"
        let id = L.vociFila.last(where: { $0.link?.apre == apre })?.id ?? "fondo-\(apre)"
        return aperteFila.contains(id)
    }

    @ViewBuilder
    func corpoSistema(_ v: VoceVista, _ L: Lavorazione) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(v.titolo).fontWeight(.semibold).fixedSize(horizontal: false, vertical: true).padding(.top, 1)
            if !v.sotto.isEmpty {
                Text(v.sotto).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
            if let c = v.voce.cambio {
                ForEach(Array(c.righe.enumerated()), id: \.offset) { _, r in
                    HStack(alignment: .firstTextBaseline, spacing: 7) {
                        Image(systemName: r.stato == "resta" ? "checkmark" : "arrow.clockwise")
                            .font(.system(size: 11, weight: .semibold)).foregroundStyle(PassiStile.chiaro)
                        let nome = L.stepFila?.passi.first { $0.id == r.passo }?.nome ?? ""
                        let testa = Text(nome.isEmpty ? "" : nome + "  ").fontWeight(.semibold).foregroundStyle(Color.primary)
                        Text("\(testa)\(Text(r.testo).foregroundStyle(PassiStile.chiaro))")
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    .padding(.top, 3)
                }
            }
        }
    }

    @ViewBuilder
    func corpoAgente(_ v: VoceVista, _ L: Lavorazione) -> some View {
        let ag = L.agenteSpunto
        let stato = v.voce.agente?.stato ?? ""
        let aperta = aperteFila.contains(v.voce.id)
        if v.forma != "piena", stato == "chiuso", v.voce.link == nil {


            rigaChiusa(v, aperta: true, cliccabile: false, freccia: false) {}
        } else if v.forma != "piena" {
            rigaChiusa(v, aperta: aperta) { apri(v.voce.id) }
        } else if stato == "ti_aspetta" {
            VStack(alignment: .leading, spacing: 4) {
                Text(v.titolo).fontWeight(.semibold).padding(.top, 1)
                if let c = v.voce.agente?.cosa, !c.isEmpty {
                    Text("«\(c)»").lineLimit(2).fixedSize(horizontal: false, vertical: true)
                }
                if !v.sotto.isEmpty { Text(v.sotto).foregroundStyle(.secondary) }
            }
        } else {
            let forma = RoundedRectangle(cornerRadius: 12, style: .continuous)
            VStack(alignment: .leading, spacing: 0) {
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Text(v.titolo).fontWeight(.semibold)
                    Spacer(minLength: 8)

                    if let f = ag?.aperto_frase, !f.isEmpty, v.sotto.isEmpty {
                        Text(f).font(PassiStile.piccolo).foregroundStyle(.secondary)
                    }
                }
                if let ag, stato == "lavora" || ag.stato == "lavora" {
                    lineaSegni(ag, L).padding(.top, 14)
                }
                if !v.sotto.isEmpty {
                    Text(v.sotto).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true).padding(.top, 8)
                }
            }
            .padding(.horizontal, 14)
            .padding(.top, 10)
            .padding(.bottom, 12)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Superficie.incasso, in: forma)
            .overlay(forma.strokeBorder(Superficie.bordo, lineWidth: 1))
        }
    }



    @ViewBuilder
    func lineaSegni(_ ag: AgenteSpunto, _ L: Lavorazione) -> some View {
        let t0 = Self.dataISO(ag.aperto_quando)

        let t1 = adessoVista()
        let durata = max(1, t0.map { t1.timeIntervalSince($0) } ?? 1)
        let posizioni: [CGFloat] = ag.segni.compactMap { s in
            guard let t0, let d = Self.dataISO(s.quando) else { return nil }
            return CGFloat(min(1, max(0, d.timeIntervalSince(t0) / durata)))
        }
        VStack(alignment: .leading, spacing: 4) {
            GeometryReader { geo in
                let w = geo.size.width
                let ultimo = posizioni.last ?? 0
                ZStack(alignment: .topLeading) {
                    Rectangle().fill(Color.primary.opacity(0.45)).frame(width: w * ultimo, height: 2).offset(y: 8)
                    Linea().stroke(Color.primary.opacity(0.25), style: StrokeStyle(lineWidth: 2, dash: [2, 3]))
                        .frame(width: max(0, w * (1 - ultimo)), height: 2).offset(x: w * ultimo, y: 8)
                    Rectangle().fill(Color.primary.opacity(0.45)).frame(width: 2, height: 12).offset(x: w - 2, y: 3)
                    ForEach(Array(posizioni.enumerated()), id: \.offset) { n, x in
                        if n == posizioni.count - 1 {


                            Circle().fill(Color.primary.opacity(0.85)).frame(width: 10, height: 10).offset(x: w * x - 5, y: 4)
                        } else {
                            Circle().fill(Color.primary.opacity(0.5)).frame(width: 10, height: 10).offset(x: w * x - 5, y: 4)
                        }
                    }
                }
            }
            .frame(height: 18)

            .accessibilityElement(children: .ignore)
            .accessibilityLabel(Self.perVoiceOver([ag.aperto_frase, ag.ultimo_segno.map { fraseSegno($0, L) }]))
            HStack {


                Text(ag.segni_frase.isEmpty ? Self.oraDi(ag.aperto_quando) : ag.segni_frase)
                Spacer()


                Text(!ag.adesso_frase.isEmpty ? ag.adesso_frase
                     : (parola("agente_adesso", ["ora": Quando.ora24(t1)]) ?? Quando.ora24(t1)))
            }
            .font(PassiStile.piccolo).foregroundStyle(.secondary).monospacedDigit()
            HStack(spacing: 18) {
                if let u = ag.ultimo_segno {
                    HStack(spacing: 6) {
                        Circle().fill(Color.primary).frame(width: 8, height: 8)
                        Text(fraseSegno(u, L))
                    }
                }
                if !ag.fraseAcceso.isEmpty {
                    HStack(spacing: 6) {
                        Image(systemName: "apple.terminal").font(.system(size: 11))
                        Text(ag.fraseAcceso)
                    }
                }
            }
            .font(PassiStile.piccolo)
            .foregroundStyle(PassiStile.chiaro)
            .padding(.top, 6)
        }
    }



    func fraseSegno(_ u: SegnoAgente, _ L: Lavorazione) -> String {
        if !u.frase.isEmpty { return u.frase }
        let testa = L.stepFila?.adesso?.sotto ?? ""
        guard !testa.isEmpty else { return u.cosa }
        let maiuscola = testa.prefix(1).uppercased() + testa.dropFirst()
        return u.cosa.isEmpty ? maiuscola : "\(maiuscola), \(u.cosa)"
    }

    @ViewBuilder
    func corpoRisultato(_ v: VoceVista, _ L: Lavorazione, _ i: Inspiration) -> some View {
        let r = v.voce.risultato
        let aperta = aperteFila.contains(v.voce.id)
        let forma = RoundedRectangle(cornerRadius: 12, style: .continuous)
        VStack(alignment: .leading, spacing: 7) {
            Text(v.titolo).fontWeight(.semibold).padding(.top, 1)
            VStack(alignment: .leading, spacing: 6) {
                if let r, !r.parti.isEmpty {
                    ForEach(Array(r.parti.enumerated()), id: \.offset) { _, p in
                        VStack(alignment: .leading, spacing: 2) {
                            if !p.eti.isEmpty { Text(p.eti).font(PassiStile.piccoloForte).foregroundStyle(.secondary) }
                            Text(p.testo).lineLimit(2).fixedSize(horizontal: false, vertical: true)
                        }
                    }
                } else if let t = r?.testo, !t.isEmpty {
                    Text(t).lineLimit(2).fixedSize(horizontal: false, vertical: true)
                }
                if let l = v.voce.link {
                    Button(aperta ? i.t("nascondi") : l.parola) { apriFile(v.voce, L) }
                        .buttonStyle(.link).font(PassiStile.testo).fixedSize()
                }
                if aperta { testoFileFila(v.voce.id) }
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 10)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Superficie.scheda, in: forma)
            .overlay(forma.strokeBorder(Superficie.bordo, lineWidth: 1))
        }
    }

    @ViewBuilder
    func corpoRiepilogo(_ v: VoceVista, _ L: Lavorazione, _ i: Inspiration) -> some View {
        let aperta = aperteFila.contains(v.voce.id)
        VStack(alignment: .leading, spacing: 8) {
            rigaChiusa(v, aperta: aperta, forte: true) { apri(v.voce.id) }
            if aperta, let r = v.voce.riepilogo { rivediPasso(r.passo, L, i).padding(.leading, 18) }
        }
    }


    @ViewBuilder
    func rivediPasso(_ passo: String, _ L: Lavorazione, _ i: Inspiration) -> some View {
        switch passo {
        case "capire":
            ParoleDiOwner(spunto: spunto, ispirazione: i)
        case "scope":
            if let s = L.scopeFila { bloccoScope(s, L, i, soloLettura: true) }
        case "contesto":
            if L.piano.c_e { piano(L.piano, i) }
        case "ricerca":
            if let f = L.scheda, !f.isEmpty {

                let aperta = aperteFila.contains("rivedi-scheda")
                Button(aperta ? i.t("nascondi") : i.t("leggi_scheda")) { apriFileFila("rivedi-scheda", f) }
                    .buttonStyle(.link).fixedSize()
                if aperta { testoFileFila("rivedi-scheda") }
            }
        case "implementazione", "test":
            if L.lavoro.avviato { lavoro(L, i) }
            if L.lavoro.ritorno != nil { ritorno(L, i) }
        default:
            EmptyView()
        }
    }



    @ViewBuilder
    func corpoLavoro(_ v: VoceVista, _ L: Lavorazione, _ i: Inspiration) -> some View {
        let lv = v.voce.lavoro
        let tappa = lv?.tappa ?? L.lavoroInCorso?.tappa ?? ""

        let quieto = lv?.quieto ?? L.lavoroInCorso?.quieto ?? false
        let fermo = ["fermo", "non_parte", "interrotto"].contains(tappa) && !quieto
        let forma = RoundedRectangle(cornerRadius: 12, style: .continuous)
        VStack(alignment: .leading, spacing: 0) {
            HStack(alignment: tappa == "aspetto" ? .center : .firstTextBaseline, spacing: 8) {
                if tappa == "aspetto" {
                    if let q = lv?.quiete ?? L.lavoroInCorso?.quiete {
                        anello(q).padding(.leading, -2).padding(.trailing, 6).padding(.vertical, -6)
                    } else {

                        Image(systemName: "hourglass").font(.system(size: 15, weight: .semibold))
                            .foregroundStyle(PassiStile.chiaro).frame(width: 20)
                    }
                }
                Text(v.titolo).fontWeight(.semibold).fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: 8)
                if tappa == "aspetto", let q = lv?.quiete ?? L.lavoroInCorso?.quiete {

                    rileggoFra(q, v.sotto)
                } else if !v.sotto.isEmpty {
                    Text(v.sotto).font(PassiStile.piccolo).foregroundStyle(.secondary).monospacedDigit()
                }
            }
            if let lv {
                switch tappa {
                case "rileggo": sagoma(lv, "rileggo").padding(.top, 12)
                case "in_fila": sagoma(lv, "in_fila").padding(.top, 12)


                case "fermo":
                    VStack(alignment: .leading, spacing: 8) {
                        if !lv.motivo.isEmpty { motivoVista(lv.motivo) }
                        if let vale = parola("fila_scope_prima_vale") {
                            HStack(alignment: .firstTextBaseline, spacing: 8) {
                                Text(vale).foregroundStyle(PassiStile.chiaro)
                                if let prima = L.vociFila.last(where: { $0.tipo == "scope" && $0.forma == "attenuata" }),
                                   let link = parola("vedi_comera") {
                                    Button(link) { apri(prima.id) }.buttonStyle(.link).font(PassiStile.testo).fixedSize()
                                }
                            }
                        }
                    }
                    .padding(.top, 12)
                case "non_parte", "interrotto":
                    if !lv.motivo.isEmpty { motivoVista(lv.motivo, fermo: !quieto).padding(.top, 12) }
                default: EmptyView()
                }
            }
        }
        .padding(.horizontal, 14)
        .padding(.top, tappa == "aspetto" ? 12 : 10)
        .padding(.bottom, tappa == "aspetto" ? 12 : (["rileggo", "in_fila", "fermo"].contains(tappa) ? 10 : 12))
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(fermo ? PassiStile.arancio.opacity(0.07) : Superficie.incasso, in: forma)
        .overlay(forma.strokeBorder(fermo ? PassiStile.arancio.opacity(0.28) : Superficie.bordo, lineWidth: 1))
    }



    @ViewBuilder
    func anello(_ q: QuieteLavoro) -> some View {
        let fino = Self.dataISO(q.fino)
        let totale = Double(max(q.secondi, 1))
        if store.modoIstantanea {
            anelloFermo(fino.map { $0.timeIntervalSince(adessoVista()) } ?? 0, totale)
        } else {
            TimelineView(.periodic(from: .now, by: 1)) { ctx in
                anelloFermo(fino.map { $0.timeIntervalSince(ctx.date) } ?? 0, totale)
            }
        }
    }



    @ViewBuilder
    func rileggoFra(_ q: QuieteLavoro, _ ripiego: String) -> some View {
        let fino = Self.dataISO(q.fino)
        if store.modoIstantanea {
            testoRileggoFra(fino.map { $0.timeIntervalSince(adessoVista()) } ?? 0, ripiego)
        } else {
            TimelineView(.periodic(from: .now, by: 1)) { ctx in
                testoRileggoFra(fino.map { $0.timeIntervalSince(ctx.date) } ?? 0, ripiego)
            }
        }
    }

    func testoRileggoFra(_ resta: TimeInterval, _ ripiego: String) -> some View {
        let n = Int(max(0, resta).rounded(.up))
        let frase = n <= 0 ? nil : (n == 1 ? parola("lavoro_rileggo_fra_uno") : parola("lavoro_rileggo_fra", ["n": "\(n)"]))
        return Text(frase ?? ripiego).font(PassiStile.piccolo).foregroundStyle(.secondary).monospacedDigit()
    }

    @ViewBuilder
    func anelloFermo(_ resta: TimeInterval, _ totale: Double) -> some View {
        let r = max(0, resta)
        let n = Int(r.rounded(.up))
        ZStack {
            Circle().stroke(Color.primary.opacity(0.14), lineWidth: 3)
            Circle().trim(from: 0, to: CGFloat(min(1, r / totale)))
                .stroke(Color.primary, style: StrokeStyle(lineWidth: 3, lineCap: .round))
                .rotationEffect(.degrees(-90))
                .animation(.linear(duration: 1), value: r)
            if r > 0 {
                Text("\(n)").font(PassiStile.piccoloForte).monospacedDigit()
            }
        }
        .frame(width: 38, height: 38)
        .frame(width: 44, height: 44)

        .accessibilityElement(children: .ignore)
        .accessibilityLabel(parola("anello_secondi", ["n": "\(n)"]) ?? "\(n)")
    }

    @ViewBuilder
    func motivoVista(_ motivo: String, fermo: Bool = true) -> some View {
        HStack(spacing: 8) {

            if fermo {
                Image(systemName: "exclamationmark.triangle.fill").font(.system(size: 12)).foregroundStyle(PassiStile.arancio)
            }
            Text(motivo).fixedSize(horizontal: false, vertical: true)
        }
        .padding(.horizontal, 10)
        .padding(.vertical, 8)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.primary.opacity(0.06), in: RoundedRectangle(cornerRadius: 8, style: .continuous))
    }



    @ViewBuilder
    func sagoma(_ lv: LavoroFila, _ come: String) -> some View {
        let forma = RoundedRectangle(cornerRadius: 12, style: .continuous)
        let fermo = come == "fermo"
        let fila = come == "in_fila"
        let tratteggio = StrokeStyle(lineWidth: 1.5, dash: fila ? [1.5, 3] : [5, 4])
        let bordo: Color = fermo ? PassiStile.arancio.opacity(0.55) : Color.primary.opacity(fila ? 0.2 : 0.3)
        VStack(alignment: .leading, spacing: 0) {
            if fermo {
                if !lv.motivo.isEmpty { motivoVista(lv.motivo).padding(.bottom, 10) }
            } else if !lv.posto_scope_nuovo.isEmpty {
                HStack(spacing: 8) {
                    if fila {
                        Image(systemName: "hourglass").font(.system(size: 12))
                    } else {
                        ProgressView().controlSize(.mini).frame(width: 14, height: 14)
                    }
                    Text(lv.posto_scope_nuovo)
                }
                .foregroundStyle(fila ? Color.secondary : PassiStile.chiaro)
                .padding(.bottom, fila ? 6 : 10)
            }
            if fila {
                ParoleInFila(spazio: 16, interlinea: 4) {
                    ForEach(lv.posto_campi, id: \.self) { n in Text(n).fixedSize() }
                }
                .font(PassiStile.piccoloForte)
                .foregroundStyle(Color.primary.opacity(0.3))
            } else {
                ForEach(Array(lv.posto_campi.enumerated()), id: \.offset) { n, nome in
                    VStack(alignment: .leading, spacing: 6) {
                        Text(nome).font(PassiStile.piccoloForte)
                            .foregroundStyle(fermo ? PassiStile.arancio.opacity(0.75) : Color.primary.opacity(0.4))
                        ForEach(Array(Self.righeSagoma(n, fermo).enumerated()), id: \.offset) { _, f in
                            GeometryReader { g in
                                RoundedRectangle(cornerRadius: 5)
                                    .fill(fermo ? PassiStile.arancio.opacity(0.09) : Color.primary.opacity(0.11))
                                    .frame(width: g.size.width * f, height: 9)
                            }
                            .frame(height: 9)
                        }
                    }
                    .padding(.bottom, 10)
                }
            }
        }
        .padding(.horizontal, 14)
        .padding(.top, 10)
        .padding(.bottom, fila ? 10 : 4)
        .frame(maxWidth: .infinity, alignment: .leading)
        .overlay(forma.stroke(bordo, style: tratteggio))
    }



    static func righeSagoma(_ n: Int, _ fermo: Bool) -> [CGFloat] {
        let tutte: [[CGFloat]] = [[0.9, 0.67], [0.5], [0.38], [0.86, 0.55], [0.8, 0.63]]
        let r = tutte[n % tutte.count]
        return fermo ? [r[0]] : r
    }



    @ViewBuilder
    func fondoAPassi(_ L: Lavorazione, _ i: Inspiration, _ m: MomentoApp) -> some View {
        let g = L.gestoFondo
        VStack(alignment: .leading, spacing: 12) {


            if !riquadroConEsito(L, m) { erroreNelFondo(L, i) }
            switch m {
            case .registra:


                riquadroFondo(rosso: true) { campoRegistra(L, i) }
            case .invio where audioInAttesa:






                rigaQuieta("", minori: [], conRegistra: true, L, i, aggiungi: g?.campo?.invio?.aggiungi ?? "")
            case .invio:


                rigaQuieta(L.sessione.aperta ? "" : (parola("aggiunta_insieme") ?? g?.campo?.sotto ?? ""), minori: [],
                           conRegistra: true, L, i, aggiungi: g?.campo?.invio?.aggiungi ?? "")
            case .nessuno:
                if let g {
                    if g.nessuno || g.forma == "nessuna" {
                        EmptyView()
                    } else if g.forma == "quieta" && !campoFondoAperto && !raddrizzando && !campoTenuto {
                        rigaQuieta(g.nota, minori: g.minori, conRegistra: false, L, i)
                    } else {
                        let acceso = g.forma == "accesa" || (g.forma == "quieta" && (campoFondoAperto || campoTenuto))
                        let fermo = ["fermo", "non_parte", "interrotto"].contains(L.lavoroInCorso?.tappa ?? "")
                            && L.lavoroInCorso?.quieto != true
                        riquadroFondo(acceso: acceso, fermo: fermo) { contenutoFondo(g, L, i, acceso: acceso) }
                    }
                }
            }

            ForEach(["fondo-scheda", "fondo-ritorno"], id: \.self) { id in
                if aperteFila.contains(id) { testoFileFila(id) }
            }
        }
    }



    var audioInAttesa: Bool {
        let r = Registratore.condiviso
        return store.paroleInViaggio[spunto.id]?.inAttesa == true && !(r.voce == spunto.id && r.stato == .invio)
    }


    func riquadroConEsito(_ L: Lavorazione, _ m: MomentoApp) -> Bool {
        guard m == .nessuno, let g = L.gestoFondo, !g.nessuno, g.forma != "nessuna" else { return false }
        return !(g.forma == "quieta" && !campoFondoAperto && !raddrizzando && !campoTenuto)
    }




    var campoTenuto: Bool {
        campoConFuoco || !campo.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }


    func fondoVuoto(_ L: Lavorazione, _ m: MomentoApp) -> Bool {
        guard m == .nessuno, fraseErrore(L) == nil, !aperteFila.contains("fondo-scheda"),
              !aperteFila.contains("fondo-ritorno") else { return false }
        guard let g = L.gestoFondo else { return true }
        return g.nessuno || g.forma == "nessuna"
    }



    func fraseErrore(_ L: Lavorazione) -> String? {
        guard let e = errore ?? store.erroreGesto else { return nil }
        if store.audiDaParte.contains(where: { $0.voce == spunto.id && $0.frase == e }) { return nil }
        return e
    }

    @ViewBuilder
    func erroreNelFondo(_ L: Lavorazione, _ i: Inspiration) -> some View {
        if let e = fraseErrore(L) {




            if errore == e, let nome = gestoInErrore, !nome.isEmpty, let testa = parola("errore_gesto", ["gesto": nome]) {
                let (titolo, resto) = Self.spezza(e)
                let generico = !resto.isEmpty && titolo == (parola("errore_titolo") ?? "")
                fasciaErrore("\(testa). \(generico ? resto : e)", i, tonoDa: e)
            } else {
                fasciaErrore(e, i)
            }
        }
    }


    @ViewBuilder
    func campoRegistra(_ L: Lavorazione, _ i: Inspiration) -> some View {
        let r = Registratore.condiviso
        let c = L.gestoFondo?.campo
        CampoRisposta(testo: $campo, segnaposto: c?.invito ?? "", voce: spunto.id, chiave: r.chiave ?? c?.chiave ?? "",
                      cosa: r.cosa, esito: r.esito, cartella: L.cartella, cartellaRegistro: L.cartellaRegistro,
                      ispirazione: i, inCorso: false, invia: { _ in }, dopoAudio: {}, chiudi: nil, conInvia: false,
                      conMicrofono: c?.audio ?? true, inLinea: true, acceso: false)
    }

    @ViewBuilder
    func riquadroFondo<C: View>(acceso: Bool = false, fermo: Bool = false, rosso: Bool = false,
                                @ViewBuilder _ contenuto: () -> C) -> some View {
        let forma = RoundedRectangle(cornerRadius: 12, style: .continuous)
        let fondo: Color = rosso ? Color.red.opacity(0.07) : (fermo ? PassiStile.arancio.opacity(0.06)
            : (acceso ? Color.primary.opacity(0.08) : Color.primary.opacity(0.035)))
        let bordo: Color = rosso ? Color.red.opacity(0.3) : (fermo ? PassiStile.arancio.opacity(0.3)
            : (acceso ? Color.primary.opacity(0.55) : Color.primary.opacity(0.1)))
        VStack(alignment: .leading, spacing: 12) { contenuto() }
            .padding(.horizontal, 14)
            .padding(.vertical, 12)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(fondo, in: forma)
            .overlay(forma.strokeBorder(bordo, lineWidth: acceso ? 2 : 1))
            .transition(.opacity)
    }


    func pienoDaMostrare(_ g: GestoFondo, _ L: Lavorazione) -> PulsanteFila? {
        guard let p = g.pieno else { return nil }
        if p.verbo == "giusto", L.lavoroInCorso?.lavoraSulleParole == true { return nil }
        return p
    }

    @ViewBuilder
    func contenutoFondo(_ g: GestoFondo, _ L: Lavorazione, _ i: Inspiration, acceso: Bool) -> some View {
        let pieno = pienoDaMostrare(g, L)
        let minori = g.minori.filter { !($0.verbo == "giusto" && L.lavoroInCorso?.lavoraSulleParole == true) }
        if raddrizzando, let s = L.scopeFila { bloccoRaddrizza(s, i) }
        if g.campo != nil {
            campoFondo(g, L, i, acceso: acceso, conInvia: pieno == nil && !raddrizzando)
        }
        erroreNelFondo(L, i)
        if raddrizzando {
            HStack(spacing: 14) {
                Spacer(minLength: 0)
                chiudiEMandaRaddrizza(L, i, aiuto: minori.first { $0.verbo == "raddrizza" }?.aiuto ?? "", pieno: true)
            }
        } else if pieno != nil || !minori.isEmpty || !g.nota.isEmpty {
            HStack(alignment: .top, spacing: 14) {
                VStack(alignment: .leading, spacing: 10) {
                    if !g.nota.isEmpty {
                        Text(g.nota).font(PassiStile.piccolo).foregroundStyle(PassiStile.chiaro)
                            .fixedSize(horizontal: false, vertical: true)
                            .padding(.top, pieno == nil && !minori.isEmpty ? 6 : 0)
                    }
                    if pieno != nil {
                        HStack(alignment: .top, spacing: 14) {
                            ForEach(Array(minori.enumerated()), id: \.offset) { _, m in minoreFondo(m, L, i, aDestra: false) }
                        }
                    }
                }
                Spacer(minLength: 8)
                VStack(alignment: .trailing, spacing: 10) {
                    if let p = pieno {
                        pienoFondo(p, L, i)
                    } else {
                        ForEach(Array(minori.enumerated()), id: \.offset) { _, m in minoreFondo(m, L, i, aDestra: true) }
                    }
                }
            }
        }
    }

    @ViewBuilder
    func campoFondo(_ g: GestoFondo, _ L: Lavorazione, _ i: Inspiration, acceso: Bool, conInvia: Bool) -> some View {
        if let c = g.campo {
            VStack(alignment: .leading, spacing: 10) {
                CampoRisposta(testo: $campo, segnaposto: c.invito, voce: spunto.id, chiave: c.chiave,
                              cosa: cosaDelFondo(c, L, i), esito: esitoFondo(c), cartella: L.cartella,
                              cartellaRegistro: L.cartellaRegistro, ispirazione: i, inCorso: inCorso == "campo",
                              invia: { testo in
                                  gestoInErrore = nil
                                  await fai(argomentiCampo(c) + ["--testo", testo], "campo")
                                  if errore == nil {
                                      campo = ""
                                      campoFondoAperto = false
                                  }
                              },
                              dopoAudio: {},
                              chiudi: nil,
                              conInvia: conInvia,
                              conMicrofono: c.audio,
                              inLinea: true,
                              acceso: acceso,
                              fuoco: $campoConFuoco)
                if g.forma != "piena", !c.sotto.isEmpty, momentoApp(L) == .nessuno {
                    Text(c.sotto).font(PassiStile.piccolo).foregroundStyle(PassiStile.chiaro)
                }
            }
        }
    }


    func cosaDelFondo(_ c: CampoFondo, _ L: Lavorazione, _ i: Inspiration) -> String {
        if c.chiave == "scope" || c.chiave.isEmpty { return parola("passo_scope") ?? (L.stepFila?.adesso?.nome ?? "") }
        if c.chiave == "dettaglio" { return i.t("registrando_dettaglio") }
        return (L.scopeFila?.domande ?? []).first { $0.id == c.chiave }.map { Self.taglia($0.testo) } ?? i.t("registrando_dettaglio")
    }


    func esitoFondo(_ c: CampoFondo) -> String {
        let parti = c.riga.split(separator: " ").map(String.init)
        let v = parti.firstIndex(of: "--versione").flatMap { $0 + 1 < parti.count ? parti[$0 + 1] : nil }
        if c.chiave == "scope" { return v ?? "" }
        guard parti.first == "scope" else { return "" }
        return ([Registrazione.alloScope] + [v].compactMap { $0 }).joined(separator: " ")
    }


    func argomentiCampo(_ c: CampoFondo) -> [String] {
        let parti = c.riga.split(separator: " ").map(String.init)
        var a = parti.first.map { [$0, spunto.id] + parti.dropFirst() } ?? ["scope", spunto.id]
        if !c.chiave.isEmpty, c.chiave != "scope" { a += ["--domanda", c.chiave == "dettaglio" ? "tutte" : c.chiave] }
        return a
    }

    @ViewBuilder
    func pienoFondo(_ p: PulsanteFila, _ L: Lavorazione, _ i: Inspiration) -> some View {
        let conTesto = !campo.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        VStack(alignment: .trailing, spacing: 6) {
            pulsante("pieno", conTesto && !p.parola_con_testo.isEmpty ? p.parola_con_testo : p.parola, prominente: true,
                     aiuto: conTesto && !p.aiuto_con_testo.isEmpty ? p.aiuto_con_testo : p.aiuto) {
                Task { await gestoFondo(p, conCampo: true, L, i) }
            }
            .disabled(p.verbo == "rispondi" && !conTesto)


            let poi = conTesto && !p.poi_con_testo.isEmpty ? p.poi_con_testo : p.poi
            if !poi.isEmpty {
                Text(poi).font(PassiStile.piccolo).foregroundStyle(PassiStile.chiaro).multilineTextAlignment(.trailing)
            }
        }
    }




    static func apreIlTerminale(_ apre: String) -> Bool {
        apre == "terminale"
    }


    @ViewBuilder
    func minoreFondo(_ g: PulsanteFila, _ L: Lavorazione, _ i: Inspiration, aDestra: Bool) -> some View {

        let bordato = g.bordato

        let parolaMinore = letturaAperta(g, L) ? i.t("nascondi") : g.parola
        VStack(alignment: aDestra ? .trailing : .leading, spacing: 6) {
            HStack(spacing: 6) {
                if bordato {
                    Button {
                        Task { await gestoFondo(g, conCampo: false, L, i) }
                    } label: {
                        if Self.apreIlTerminale(g.apre) {
                            Label(parolaMinore, systemImage: "apple.terminal")
                        } else {
                            Text(parolaMinore)
                        }
                    }
                    .help(g.aiuto)
                } else {
                    Button(parolaMinore) { Task { await gestoFondo(g, conCampo: false, L, i) } }
                        .buttonStyle(.link).help(g.aiuto).fixedSize()
                }
                if inCorso == "minore-\(g.verbo)" {
                    ProgressView().controlSize(.small)
                    Text(i.t("un_attimo")).font(PassiStile.piccolo).foregroundStyle(.secondary)
                }
            }
            .disabled(inCorso == "minore-\(g.verbo)")
            if !g.poi.isEmpty {
                Text(g.poi).font(PassiStile.piccolo).foregroundStyle(PassiStile.chiaro)
                    .multilineTextAlignment(aDestra ? .trailing : .leading)
            }
        }
    }



    @ViewBuilder
    func rigaQuieta(_ nota: String, minori: [PulsanteFila], conRegistra: Bool, _ L: Lavorazione, _ i: Inspiration,
                    aggiungi: String = "", subito: Bool = false, registraVivo: Bool = false) -> some View {
        let reg = Registratore.condiviso
        VStack(alignment: .leading, spacing: 0) {
            Divider()
            HStack(alignment: .center, spacing: 8) {
                if !nota.isEmpty {
                    Text(nota).font(PassiStile.piccolo).foregroundStyle(PassiStile.chiaro)
                        .fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: 12)
                ForEach(Array(minori.enumerated()), id: \.offset) { _, g in
                    Button {
                        Task { await gestoFondo(g, conCampo: false, L, i) }
                    } label: {
                        if g.apre == "registra" || g.verbo == "registra" {
                            Label(g.parola, systemImage: "mic.fill")
                        } else {
                            Text(g.parola)
                        }
                    }
                    .controlSize(.small)
                    .disabled((g.apre == "registra" || g.verbo == "registra") && (reg.occupato || store.modoIstantanea))
                    .help(g.aiuto)
                }
                if !aggiungi.isEmpty {


                    Button(aggiungi) {
                        campoFondoAperto = true

                        if !subito { campoDopoInvio = true }
                    }
                    .controlSize(.small)
                }
                if registraVivo {

                    Button {
                        Task { await registraDalFondo(L, i) }
                    } label: { Label(i.t("registra"), systemImage: "mic.fill") }
                        .controlSize(.small)
                        .disabled(reg.occupato || store.modoIstantanea)
                }
                if conRegistra {
                    Button {} label: { Label(i.t("registra"), systemImage: "mic.fill") }
                        .controlSize(.small)
                        .disabled(true)
                }
            }
            .padding(.top, 12)
            .padding(.horizontal, 2)
        }
    }


    func registraDalFondo(_ L: Lavorazione, _ i: Inspiration) async {
        guard let c = L.gestoFondo?.campo else { return }
        campoFondoAperto = true
        await Registratore.condiviso.comincia(voce: spunto.id, chiave: c.chiave, cosa: cosaDelFondo(c, L, i),
                                              esito: esitoFondo(c), cartella: L.cartella,
                                              cartellaRegistro: L.cartellaRegistro, testi: { i.t($0) })
    }




    func gestoFondo(_ g: PulsanteFila, conCampo: Bool, _ L: Lavorazione, _ i: Inspiration) async {

        let conTestoQui = conCampo && !campo.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        gestoInErrore = conTestoQui && !g.parola_con_testo.isEmpty ? g.parola_con_testo : g.parola
        switch (g.verbo, g.apre) {
        case ("raddrizza", _):
            apriRaddrizza(L)
            return
        case ("avvia", _):
            conTask = false
            chiediAvvio = true
            return
        case (_, "campo"), ("aggiungi", _):
            campoFondoAperto = true
            return
        case (_, "registra"), ("registra", _):
            await registraDalFondo(L, i)
            return
        case ("leggi_scheda", _), ("leggi_ritorno", _):

            apriLettura(g, L)
            return

        case ("usalo", _) where !(conCampo && !campo.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty):


            guard let sentito = L.vociFila.last(where: { !($0.audio?.sentito ?? "").isEmpty })?.audio?.sentito,
                  let args = Self.argomenti(g, spunto.id) else { return }
            await fai(args + ["--testo", sentito], "minore-\(g.verbo)")
            return
        default:
            break
        }
        let testo = campo.trimmingCharacters(in: .whitespacesAndNewlines)
        let conTesto = conCampo && !testo.isEmpty

        guard var args = Self.argomenti(g, spunto.id, conTesto: conTesto, strada: L.scopeFila?.strada ?? "") else { return }
        if g.verbo == "rispondi" || (conTesto && args.first == "rispondi") {
            guard !testo.isEmpty else { return }
            args += ["--domanda", L.gestoFondo?.campo?.chiave ?? "tutte", "--testo", testo]
        } else if conTesto, !raddrizzando, !g.riga_con_testo.isEmpty, args.first == "scope" {






            if let k = L.gestoFondo?.campo?.chiave, !k.isEmpty, k != "scope", k != "dettaglio", !args.contains("--domanda") {
                args += ["--domanda", k]
            }
            args += ["--testo", testo]
        } else if g.verbo == "giusto", conCampo {


            args += argomentiGiusto(L)
        }
        await fai(args, conCampo ? "pieno" : "minore-\(g.verbo)")
        if errore == nil, conCampo {
            campo = ""
            raddrizzando = false
            campoFondoAperto = false
        }
    }
}





struct FormaBarra: Hashable {
    let inLinea: Bool
    let ore: Bool
    let piccoli: Bool
    let sfalsati: Bool

    var spezzate = false

    var capsulaStretta = false
}


struct AncoraPillola: PreferenceKey {
    static let defaultValue: Anchor<CGRect>? = nil
    static func reduce(value: inout Anchor<CGRect>?, nextValue: () -> Anchor<CGRect>?) { value = value ?? nextValue() }
}


struct TappaVista: Hashable {
    let id: String
    let nome: String
    let stato: String
}


struct VoceVista: Identifiable {
    let voce: VoceFila
    var forma: String
    var sotto: String
    var titolo: String
    var nuova: Bool
    var linkInvio: String?

    var motivo = ""
    var id: String { voce.id }

    init(voce: VoceFila, forma: String, sotto: String, titolo: String, nuova: Bool) {
        self.voce = voce
        self.forma = forma
        self.sotto = sotto
        self.titolo = titolo
        self.nuova = nuova
    }
}

extension VoceFila {


    static func vuota(_ d: [String: Any]) -> VoceFila {
        let dati = (try? JSONSerialization.data(withJSONObject: d)) ?? Data("{}".utf8)
        return (try? JSONDecoder().decode(VoceFila.self, from: dati)) ?? (try! JSONDecoder().decode(VoceFila.self, from: Data("{}".utf8)))
    }
}





struct FilaEGesto: Layout {

    var striscia: CGFloat = 96

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        guard subviews.count == 2 else { return .zero }
        let fila = subviews[0].sizeThatFits(ProposedViewSize(width: proposal.width, height: nil))
        let gesto = subviews[1].sizeThatFits(ProposedViewSize(width: proposal.width, height: nil))
        let tutto = fila.height + gesto.height
        let alto = proposal.height.map { min($0, tutto) } ?? tutto
        return CGSize(width: proposal.width ?? max(fila.width, gesto.width), height: alto)
    }

    func placeSubviews(in r: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        guard subviews.count == 2 else { return }
        let fila = subviews[0].sizeThatFits(ProposedViewSize(width: r.width, height: nil)).height
        let gesto = subviews[1].sizeThatFits(ProposedViewSize(width: r.width, height: nil)).height
        if fila + gesto <= r.height + 0.5 {
            subviews[0].place(at: r.origin, proposal: ProposedViewSize(width: r.width, height: fila))
            subviews[1].place(at: CGPoint(x: r.minX, y: r.minY + fila), proposal: ProposedViewSize(width: r.width, height: gesto))
        } else {



            let g = min(gesto, max(0, r.height - min(fila, striscia, r.height / 2)))
            subviews[0].place(at: r.origin, proposal: ProposedViewSize(width: r.width, height: max(0, r.height - g - 2)))
            subviews[1].place(at: CGPoint(x: r.minX, y: r.maxY - g), proposal: ProposedViewSize(width: r.width, height: g))
        }
    }
}


struct ChiaveFondo: Equatable {
    let forma: String
    let invio: Bool
}


@MainActor
enum CacheVista {
    static let formatoISO: DateFormatter = {
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.dateFormat = "yyyy-MM-dd'T'HH:mm:ss"
        return f
    }()
    static var misure: [String: CGFloat] = [:]
}



enum FileLetto: Sendable {
    case testo(String, Date?)
    case errore(String)

    static func leggi(_ file: String) -> FileLetto {
        do {
            let t = try String(contentsOfFile: file, encoding: .utf8)
            return .testo(t, data(file))
        } catch {
            return .errore(error.localizedDescription)
        }
    }

    static func data(_ file: String) -> Date? {
        (try? FileManager.default.attributesOfItem(atPath: file))?[.modificationDate] as? Date
    }
}

extension View {

    @ViewBuilder
    func pulsantePerVoiceOver(_ si: Bool = true, _ azione: @escaping () -> Void) -> some View {
        if si {
            accessibilityElement(children: .combine).accessibilityAddTraits(.isButton).accessibilityAction(.default, azione)
        } else {
            self
        }
    }
}


struct ParoleInFila: Layout {
    var spazio: CGFloat
    var interlinea: CGFloat

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let w = proposal.width ?? .infinity
        var x: CGFloat = 0, y: CGFloat = 0, riga: CGFloat = 0, largo: CGFloat = 0
        for s in subviews {
            let d = s.sizeThatFits(.unspecified)
            if x > 0, x + d.width > w {
                y += riga + interlinea
                x = 0
                riga = 0
            }
            x += d.width + spazio
            riga = max(riga, d.height)
            largo = max(largo, x - spazio)
        }
        return CGSize(width: min(largo, w), height: y + riga)
    }

    func placeSubviews(in r: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        var x = r.minX, y = r.minY, riga: CGFloat = 0
        for s in subviews {
            let d = s.sizeThatFits(.unspecified)
            if x > r.minX, x + d.width > r.maxX {
                y += riga + interlinea
                x = r.minX
                riga = 0
            }
            s.place(at: CGPoint(x: x, y: y), proposal: ProposedViewSize(d))
            x += d.width + spazio
            riga = max(riga, d.height)
        }
    }
}


struct Linea: Shape {
    func path(in r: CGRect) -> Path {
        var p = Path()
        p.move(to: CGPoint(x: r.minX, y: r.midY))
        p.addLine(to: CGPoint(x: r.maxX, y: r.midY))
        return p
    }
}
