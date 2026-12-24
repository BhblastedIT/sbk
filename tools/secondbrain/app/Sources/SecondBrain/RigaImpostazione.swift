import SwiftUI














enum MisureRiga {

    static let campo: CGFloat = 60

    static let riquadroInfo: CGFloat = 320


    static let fraGruppi: CGFloat = 18
}



enum ConUnita {
    static func testo(_ n: Int, _ unita: String) -> String {
        if unita.isEmpty { return "\(n)" }
        return unita == "%" ? "\(n)%" : "\(n) \(unita)"
    }
}

extension Store {

    func sogliaTutta(_ id: String) -> SogliaTutta? { soglieTutte.first { $0.id == id } }


    func sogliaDaScrivere(_ id: String) -> Soglia? { sogliaTutta(id)?.soglia ?? soglie.first { $0.id == id } }


    func parolaImpostazioni(_ chiave: String) -> String? {
        let p = paroleImpostazioni[chiave]
        return (p?.isEmpty ?? true) ? nil : p
    }



    func impostaRiga(_ s: Soglia, _ valore: ValoreSoglia) async {
        await imposta(s, valore)
        if s.sezione == "controlli" { await aggiorna(fresco: true) }
    }
}

extension VoceSoglia {

    var base: Soglia {
        switch self {
        case .vecchia(let s): s
        case .tutta(let t): t.soglia
        }
    }
}



enum SegnoQuandoVale {
    static func simbolo(_ vale: String?) -> String {
        switch vale {
        case "subito": "bolt"
        case "entro_15": "timer"
        case "step": "forward"
        case "run": "play"
        case "scarico": "arrow.down.circle"
        case "installazione": "square.and.arrow.down"
        case "giro": "arrow.clockwise"
        default: "clock"
        }
    }
}



struct RigaImpostazione: View {
    let voce: VoceSoglia
    var seconda: VoceSoglia? = nil
    @Environment(Store.self) private var store
    @Environment(\.openWindow) private var apriFinestra
    @State private var info = false

    private var id: String { voce.id }

    private var soglia: Soglia { store.sogliaDaScrivere(id) ?? voce.base }
    private var tutta: SogliaTutta? { store.sogliaTutta(id) }

    private var nuova: Bool { tutta?.vale != nil }





    private var nome: String {
        if soglia.sezione == "controlli", !nuova || soglia.chiave == "acceso",
           let n = store.stato?.controlli?.valore?.nomeSoglia(soglia.chiave) { return n }
        return tutta?.nome ?? soglia.nome
    }

    private var spiegazione: String { tutta?.spiegazione ?? soglia.spiegazione }
    private var unita: String { tutta?.unita ?? soglia.unita }


    private var dove: String? {
        guard soglia.sezione == "controlli", soglia.chiave == "acceso" else { return nil }
        return store.stato?.controlli?.valore?.parola("dove")
    }

    private var scrive: Bool { store.soglieInScrittura.contains(id) || seconda.map { store.soglieInScrittura.contains($0.id) } == true }
    private var spento: Bool { scrive || store.modoIstantanea }

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.righeTesto) {
            HStack(alignment: .center, spacing: Spazio.fratelli) {
                Text(nome).font(Testo.nome)
                    .fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: Spazio.fratelli)
                if scrive { ProgressView().controlSize(.small) }
                controllo
                if nuova { bottoneInfo }
            }
            if nuova {
                rigaGrigia
            } else {

                if !spiegazione.isEmpty {
                    Text(spiegazione).font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                if let dove {
                    Label(dove, systemImage: "desktopcomputer").font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            if soglia.cambiata { rigaCambiata }

            if let e = store.rifiutoSoglia(id) ?? seconda.flatMap({ store.rifiutoSoglia($0.id) }) {
                Label(e, systemImage: Simbolo.attenzione)
                    .font(Testo.secondario).foregroundStyle(.orange)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .padding(.horizontal, Spazio.interno)
        .padding(.vertical, Spazio.fratelli)
        .background(store.rigaAccesa == id ? Superficie.selezione : Color.clear)
        .id("riga-\(id)")
    }




    private var rigaGrigia: some View {
        let frase = tutta?.frase ?? ""
        return ViewThatFits(in: .horizontal) {
            HStack(alignment: .firstTextBaseline, spacing: Spazio.fratelli) {
                if !frase.isEmpty { Text(frase).foregroundStyle(.secondary) }
                segno
            }
            VStack(alignment: .leading, spacing: Spazio.righeTesto) {
                if !frase.isEmpty {
                    Text(frase).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
                segno
            }
        }
        .font(Testo.secondario)
    }

    @ViewBuilder private var segno: some View {
        if let parola = tutta?.vale_parola, !parola.isEmpty {
            Label(parola, systemImage: SegnoQuandoVale.simbolo(tutta?.vale))
                .font(Testo.minimo)
                .foregroundStyle(.tertiary)
                .lineLimit(1)
                .fixedSize()
        }
    }


    private var rigaCambiata: some View {
        ViewThatFits(in: .horizontal) {
            HStack(alignment: .firstTextBaseline, spacing: Spazio.fratelli) { pezziCambiata(inFila: true) }
            VStack(alignment: .leading, spacing: Spazio.righeTesto) { pezziCambiata(inFila: false) }
        }
        .font(Testo.secondario)
    }

    @ViewBuilder private func pezziCambiata(inFila: Bool) -> some View {
        let chi = tutta?.da_chi_quando ?? ""
        let effetto = tutta?.effetto ?? ""
        if !chi.isEmpty { Text(chi).foregroundStyle(.secondary).lineLimit(inFila ? 1 : nil) }
        if !effetto.isEmpty {
            if inFila && !chi.isEmpty { Text("·").foregroundStyle(.tertiary) }
            if tutta?.effetto_salto == "disco" {
                Button(effetto) { vaiAlDisco() }.buttonStyle(.link)
            } else {
                Text(effetto).foregroundStyle(.secondary).lineLimit(inFila ? 1 : nil)
            }
        }
        if inFila && !(chi.isEmpty && effetto.isEmpty) { Text("·").foregroundStyle(.tertiary) }


        Button(tutta?.torna_a
               ?? ParoleDati.frase("soglia_torna_a", ["valore": testo(soglia.partenza)])
               ?? L.l("Torna a \(testo(soglia.partenza))", "Back to \(testo(soglia.partenza))")) {
            Task { await store.impostaRiga(soglia, soglia.partenza) }
        }
        .buttonStyle(.link)
        .disabled(spento)
    }


    private func vaiAlDisco() {
        store.vistaStatoMac = .disco
        store.vaiA(.strumenti)
        guard !store.modoIstantanea else { return }
        apriFinestra(id: "principale")
    }

    private var bottoneInfo: some View {
        Button { info.toggle() } label: {
            Image(systemName: "info.circle").foregroundStyle(.secondary)
        }
        .buttonStyle(.borderless)
        .help(L.l("Come funziona", "How it works"))
        .accessibilityLabel(L.l("Come funziona", "How it works"))
        .popover(isPresented: $info, arrowEdge: .trailing) {
            VStack(alignment: .leading, spacing: Spazio.fratelli) {
                if !spiegazione.isEmpty { Text(spiegazione).fixedSize(horizontal: false, vertical: true) }
                if let f = tutta?.vale_frase, !f.isEmpty {
                    Label(f, systemImage: SegnoQuandoVale.simbolo(tutta?.vale))
                        .foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
                if let dove {
                    Label(dove, systemImage: "desktopcomputer")
                        .foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                }
            }
            .font(Testo.secondario)
            .padding(Spazio.interno)
            .frame(width: MisureRiga.riquadroInfo, alignment: .leading)
        }
    }



    @ViewBuilder private var controllo: some View {
        switch soglia.valore {
        case .acceso(let b):
            Toggle(nome, isOn: Binding(get: { b }, set: { nuovo in
                Task { await store.impostaRiga(soglia, .acceso(nuovo)) }
            }))
            .toggleStyle(.switch).labelsHidden().disabled(spento)
        case .numero(let n):
            switch tutta?.controllo {
            case "ora":
                if let seconda, let altra = store.sogliaDaScrivere(seconda.id), let m = altra.valore.numero {



                    let unione = tutta?.riga_con
                    let davanti = unione.map { $0.davanti ?? "" } ?? (L.inglese ? "" : "dalle")
                    HStack(spacing: Spazio.simboloTesto) {

                        if !davanti.isEmpty { Text(davanti).foregroundStyle(.secondary) }
                        selettoreOra(soglia, n)
                        Text(unione?.parola.flatMap { $0.isEmpty ? nil : $0 } ?? L.l("alle", "to")).foregroundStyle(.secondary)
                        selettoreOra(altra, m)
                    }
                } else {
                    selettoreOra(soglia, n)
                }
            case "contatore_campo":
                CampoNumero(soglia: soglia, n: n, passo: passo, unita: testoUnita(n), spento: spento)
            default:
                HStack(spacing: Spazio.simboloTesto) {

                    if !nuova || tutta?.aParole(n) != nil {
                        Text(testo(.numero(n))).font(Testo.cifreInColonna.weight(.semibold)).fixedSize()
                    } else {
                        Text("\(n)").font(Testo.cifreInColonna.weight(.semibold)).fixedSize()
                        if !unita.isEmpty { Text(unita).foregroundStyle(.secondary).fixedSize() }
                    }
                    Stepper(nome, value: Binding(get: { n }, set: { nuovo in
                        Task { await store.impostaRiga(soglia, .numero(nuovo)) }
                    }), in: limiti(soglia), step: passo)
                    .labelsHidden()
                    .disabled(spento)
                }
            }
        }
    }

    private func selettoreOra(_ s: Soglia, _ n: Int) -> some View {
        Picker(s.nome, selection: Binding(get: { n }, set: { nuovo in
            Task { await store.impostaRiga(s, .numero(nuovo)) }
        })) {
            ForEach(Array(limiti(s)), id: \.self) { h in Text("\(h):00").monospacedDigit().tag(h) }
        }
        .labelsHidden().pickerStyle(.menu).fixedSize()
        .disabled(spento)
    }

    private func limiti(_ s: Soglia) -> ClosedRange<Int> {
        let basso = s.minimo ?? 0
        return basso...max(basso, s.massimo ?? Int.max)
    }


    private var passo: Int {
        if let p = tutta?.passo, p > 0 { return p }
        return soglia.chiave == "giorni" ? 7 : 1
    }


    private func testoUnita(_ n: Int) -> String {
        if tutta?.aParole(n) != nil { return "" }
        return unita
    }

    private func testo(_ v: ValoreSoglia) -> String {
        switch v {
        case .acceso(let b):
            return b ? ParoleDati.frase("soglia_acceso") ?? L.l("acceso", "on") : ParoleDati.frase("soglia_spento") ?? L.l("spento", "off")
        case .numero(let n):
            if let p = tutta?.aParole(n) { return p }
            if tutta?.controllo == "ora" { return "\(n):00" }

            if !nuova, soglia.sezione == "drive", soglia.chiave == "giorni" {
                return n == 0 ? ParoleDati.frase("soglia_tutto_lo_storico") ?? L.l("tutto lo storico", "all history")
                    : ParoleDati.frase("soglia_ultimi_giorni", ["n": "\(n)"]) ?? L.l("ultimi \(n) giorni", "last \(n) days")
            }
            return ConUnita.testo(n, unita)
        }
    }
}



private struct CampoNumero: View {
    let soglia: Soglia
    let n: Int
    let passo: Int
    let unita: String
    let spento: Bool
    @Environment(Store.self) private var store
    @State private var bozza = 0
    @FocusState private var nelCampo: Bool

    var body: some View {
        HStack(spacing: Spazio.simboloTesto) {
            if let p = store.sogliaTutta(soglia.id)?.aParole(n), !nelCampo {

                Text(p).font(Testo.cifreInColonna.weight(.semibold)).fixedSize()
            } else {
                TextField(soglia.nome, value: $bozza, format: .number.grouping(.never))
                    .labelsHidden()
                    .multilineTextAlignment(.trailing)
                    .font(Testo.cifreInColonna)
                    .frame(width: MisureRiga.campo)
                    .focused($nelCampo)
                    .onSubmit { scrivi() }
                    .disabled(spento)
            }
            if !unita.isEmpty { Text(unita).foregroundStyle(.secondary).fixedSize() }
            Stepper(soglia.nome, value: Binding(get: { n }, set: { nuovo in
                Task { await store.impostaRiga(soglia, .numero(nuovo)) }
            }), in: (soglia.minimo ?? 0)...max(soglia.minimo ?? 0, soglia.massimo ?? Int.max), step: passo)
            .labelsHidden()
            .disabled(spento)
        }
        .onAppear { bozza = n }
        .onChange(of: n) { _, nuovo in bozza = nuovo }
        .onChange(of: nelCampo) { _, dentro in if !dentro { scrivi() } }
    }

    private func scrivi() {
        guard bozza != n, !store.modoIstantanea else { bozza = n; return }
        let valore = bozza
        Task {
            await store.impostaRiga(soglia, .numero(valore))

            bozza = store.sogliaDaScrivere(soglia.id)?.valore.numero ?? n
        }
    }
}








struct RigaComune<Controllo: View, Sotto: View>: View {
    let nome: String
    var frase: String = ""

    var info: [String] = []
    @ViewBuilder var controllo: () -> Controllo
    @ViewBuilder var sotto: () -> Sotto

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.righeTesto) {
            HStack(alignment: .center, spacing: Spazio.fratelli) {
                Text(nome).font(Testo.nome)
                    .fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: Spazio.fratelli)
                controllo()
                if !info.isEmpty { BottoneInfo(testi: info) }
            }
            if !frase.isEmpty {
                Text(frase).font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            sotto()
        }
        .padding(.horizontal, Spazio.interno)
        .padding(.vertical, Spazio.fratelli)
    }
}


struct BottoneInfo: View {
    let testi: [String]
    @State private var aperto = false

    var body: some View {
        Button { aperto.toggle() } label: {
            Image(systemName: "info.circle").foregroundStyle(.secondary)
        }
        .buttonStyle(.borderless)
        .help(L.l("Come funziona", "How it works"))
        .accessibilityLabel(L.l("Come funziona", "How it works"))
        .popover(isPresented: $aperto, arrowEdge: .trailing) {
            VStack(alignment: .leading, spacing: Spazio.fratelli) {
                ForEach(Array(testi.enumerated()), id: \.offset) { _, t in
                    Text(t).fixedSize(horizontal: false, vertical: true)
                }
            }
            .font(Testo.secondario)
            .padding(Spazio.interno)
            .frame(width: MisureRiga.riquadroInfo, alignment: .leading)
        }
    }
}







struct RigheSoglie: View {
    let voci: [VoceSoglia]
    @Environment(Store.self) private var store
    @State private var aperteAltro = false
    @State private var aperteStadi = false
    @State private var aperteDiPrima = false

    private func dietro(_ v: VoceSoglia) -> String? { store.sogliaTutta(v.id).flatMap { $0.vale != nil ? ($0.dietro ?? "") : nil } }

    var body: some View {
        let motoreNuovo = voci.contains { dietro($0) != nil }
        let aVista = motoreNuovo ? voci.filter { (dietro($0) ?? "") == "" } : voci.filter { !$0.dietroIlClic }
        let altro = motoreNuovo ? voci.filter { dietro($0) == "altro" } : []
        let stadi = motoreNuovo ? voci.filter { dietro($0) == "stadi_fonti" } : []
        let diPrima = motoreNuovo ? [] : voci.filter(\.dietroIlClic)
        let righe = Self.coppie(aVista, store: store)
        VStack(alignment: .leading, spacing: 0) {
            ForEach(Array(righe.enumerated()), id: \.element.id) { i, r in
                if i > 0 { Separatore() }
                RigaImpostazione(voce: r.voce, seconda: r.seconda)
            }
            chiuse(altro, etichetta: store.parolaImpostazioni("clic_altro") ?? L.l("Altro", "More"),
                   aperte: $aperteAltro, sopra: nil, primo: righe.isEmpty)
            chiuse(stadi, etichetta: store.parolaImpostazioni("clic_stadi_fonti") ?? L.l("Per stadio e per fonte", "By step and source"),
                   aperte: $aperteStadi, sopra: store.parolaImpostazioni("come_sopra"), primo: righe.isEmpty && altro.isEmpty)
            if !diPrima.isEmpty {
                if !righe.isEmpty { Separatore() }
                if let etichetta = ParoleDati.frase("per_fonte") {
                    chiuse(diPrima, etichetta: etichetta, aperte: $aperteDiPrima, sopra: nil, primo: true)
                } else {
                    ForEach(diPrima) { v in RigaImpostazione(voce: v) }
                }
            }
        }
        .onAppear { apriSeServe(altro, stadi, diPrima) }
        .onChange(of: store.rigaAccesa) { _, _ in apriSeServe(altro, stadi, diPrima) }
    }


    private func apriSeServe(_ altro: [VoceSoglia], _ stadi: [VoceSoglia], _ diPrima: [VoceSoglia]) {
        let accesa = store.rigaAccesa
        if store.bancoAperti || altro.contains(where: { $0.id == accesa }) { aperteAltro = aperteAltro || !altro.isEmpty }
        if store.bancoAperti || stadi.contains(where: { $0.id == accesa }) { aperteStadi = aperteStadi || !stadi.isEmpty }
        if store.bancoAperti || diPrima.contains(where: { $0.id == accesa }) { aperteDiPrima = aperteDiPrima || !diPrima.isEmpty }
    }

    @ViewBuilder private func chiuse(_ voci: [VoceSoglia], etichetta: String, aperte: Binding<Bool>, sopra: String?,
                                     primo: Bool) -> some View {
        if !voci.isEmpty {
            if !primo { Separatore() }



            VStack(alignment: .leading, spacing: 0) {
                Button {
                    withAnimation(.easeInOut(duration: 0.15)) { aperte.wrappedValue.toggle() }
                } label: {
                    HStack(spacing: Spazio.fratelli) {
                        Image(systemName: "chevron.right")
                            .font(Testo.minimo.weight(.semibold))
                            .foregroundStyle(.secondary)
                            .rotationEffect(.degrees(aperte.wrappedValue ? 90 : 0))
                        Text(etichetta).font(Testo.nome)
                        Spacer(minLength: 0)
                    }
                    .padding(.horizontal, Spazio.interno)
                    .padding(.vertical, Spazio.fratelli)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityValue(aperte.wrappedValue ? L.l("aperto", "open") : L.l("chiuso", "closed"))
                if aperte.wrappedValue {
                    if let sopra {
                        Text(sopra).font(Testo.secondario).foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                            .padding(.horizontal, Spazio.interno).padding(.bottom, Spazio.simboloTesto)
                    }
                    ForEach(Array(voci.enumerated()), id: \.element.id) { i, v in
                        if i > 0 || sopra != nil { Separatore() }
                        RigaImpostazione(voce: v)
                    }
                }
            }
        }
    }




    @MainActor static func coppie(_ voci: [VoceSoglia], store: Store) -> [RigaDiGruppo] {
        let motoreUnisce = voci.contains { store.sogliaTutta($0.id)?.haRigaCon == true }

        var seconde: [String: VoceSoglia] = [:]
        if motoreUnisce {
            for v in voci {
                guard let r = store.sogliaTutta(v.id)?.riga_con, r.prima else { continue }
                let altra = "\(v.sezione).\(r.chiave)"
                if let a = voci.first(where: { $0.id == altra }) { seconde[v.id] = a }
            }
        } else if let alle = voci.first(where: { $0.id == "controlli.alle" }), voci.contains(where: { $0.id == "controlli.dalle" }) {
            seconde["controlli.dalle"] = alle
        }
        let dentro = Set(seconde.values.map(\.id))
        return voci.filter { !dentro.contains($0.id) }.map { RigaDiGruppo(voce: $0, seconda: seconde[$0.id]) }
    }
}


struct RigaDiGruppo: Identifiable {
    let voce: VoceSoglia
    let seconda: VoceSoglia?
    var id: String { voce.id }
}






struct ScorriAllaRiga<Contenuto: View>: View {


    let sezione: String
    var foglio: String? = nil
    let ids: [String]
    @ViewBuilder var contenuto: () -> Contenuto
    @Environment(Store.self) private var store

    var body: some View {
        ScrollViewReader { lettore in
            VStack(alignment: .leading, spacing: MisureRiga.fraGruppi) { contenuto() }
                .onAppear { scorri(lettore) }
                .onChange(of: store.rigaImpostazioni) { _, _ in scorri(lettore) }

                .onChange(of: ids) { _, _ in scorri(lettore) }
        }
    }

    private func scorri(_ lettore: ScrollViewProxy) {
        guard let r = store.rigaImpostazioni, !r.isEmpty else { return }
        guard let id = ids.first(where: { $0 == r || $0.hasSuffix(".\(r)") }) else {



            let qui = store.schedaImpostazioni == sezione
                && (foglio == nil || store.foglioImpostazioni[sezione].map { $0 == foglio } ?? true)
            if !ids.isEmpty, qui { store.rigaImpostazioni = nil }
            return
        }
        store.rigaImpostazioni = nil
        store.rigaAccesa = id
        Task { @MainActor in

            try? await Task.sleep(for: .milliseconds(150))
            withAnimation { lettore.scrollTo("riga-\(id)", anchor: .center) }
            guard !store.modoIstantanea else { return }
            try? await Task.sleep(for: .seconds(1.6))
            if store.rigaAccesa == id { withAnimation { store.rigaAccesa = nil } }
        }
    }
}
