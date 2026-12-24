import AppKit
import SwiftUI











struct PaginaPermessi: View {
    let r: RispostaPermessi
    @Environment(Store.self) private var store

    private var g: GuidaPermessi { store.guidaPermessi }

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.sezioni) {
            verdetto
            if let p = r.prossimo, let s = r.scheda(p.app), let v = s.voci.first(where: { $0.id == p.voce }) {
                SchedaGuidaPermesso(r: r, prossimo: p, scheda: s, voce: v)
            }
            schede
            elenco
        }
        .task(id: g.fase) {



            guard !store.modoIstantanea, case .esito = g.fase else { return }
            try? await Task.sleep(for: .seconds(4))
            if !Task.isCancelled, case .esito = g.fase { g.fase = .normale }
        }
    }



    private var verdetto: some View {


        let nonControllate = r.nonControllate
        let manca = r.mancano > 0 || !nonControllate.isEmpty
        let frase = r.mancano > 0
            ? (r.mancano == 1 ? r.p("verdetto_1") : r.p("verdetto_n", ["n": "\(r.mancano)"]))
            : nonControllate.isEmpty ? r.p("tutti") : r.fraseNonControllate(nonControllate)


        var righe: [RigaVerdetto] = []
        if let c = controllati { righe.append(RigaVerdetto(testo: c)) }

        if !manca, r.fatti_oggi > 0,
           let o = r.fatti_oggi == 1 ? r.p("oggi_1") : r.p("oggi_n", ["n": "\(r.fatti_oggi)"]) {
            righe.append(RigaVerdetto(testo: o))
        }
        if !manca, case .esito(_, _, let testo) = g.fase {
            righe.append(RigaVerdetto(testo: testo, simbolo: "checkmark.circle.fill"))
        }
        if let e = g.errore { righe.append(RigaVerdetto(testo: e, tono: Tono.attenzione.rawValue)) }
        return VerdettoPagina(frase: frase ?? "\(r.mancano)", tono: manca ? Tono.attenzione.rawValue : Tono.neutro.rawValue,
                              righe: righe)
    }







    private var controllati: String? {

        let app = r.app.first { !$0.siMisuraDaFuori }
        let ora = (app?.ora.isEmpty == false ? app?.ora : nil) ?? Self.oraBreve(r.ora)
        var pezzi: [String] = []
        if let ora, let c = r.p("controllati", ["ora": ora]) { pezzi.append(c) }
        var viste: Set<String> = [app?.quando ?? ""]
        for s in r.app where s.misurata && !s.nessun_permesso && s.id != app?.id {
            guard let q = s.quando, !viste.contains(q) else { continue }
            viste.insert(q)
            let quando = s.vecchia || (s.eta_s ?? 0) >= 86_400 ? s.data : s.ora
            if !quando.isEmpty, let a = r.p("app_alle", ["app": s.nome, "ora": quando]) { pezzi.append(a) }
        }
        return pezzi.isEmpty ? nil : pezzi.joined(separator: " ")
    }


    static func oraBreve(_ iso: String?) -> String? {
        guard let iso, let t = iso.split(separator: "T").dropFirst().first, t.count >= 5 else { return nil }
        return String(t.prefix(5))
    }



    private var conPermessi: [SchedaAppPermessi] { r.app.filter { !$0.nessun_permesso } }

    private var schede: some View {
        VStack(alignment: .leading, spacing: Spazio.fratelli) {


            FilaTessere(tessere: conPermessi.map(tessera), tingi: false) { _ in
                { withAnimation(.easeInOut(duration: 0.15)) { store.guidaPermessi.elencoAperto = true } }
            }

            ForEach(r.app.filter(\.nessun_permesso)) { s in
                if let f = r.p("nessun_permesso", ["app": s.nome]) {
                    Label(f, systemImage: "checkmark.circle")
                        .font(Testo.secondario).foregroundStyle(.secondary)
                }
            }
        }
    }



    static func eta(_ s: SchedaAppPermessi, _ r: RispostaPermessi) -> String? {
        guard s.misurata else { return nil }
        if s.vecchia { return r.p("non_controllato_dal", ["data": s.data]) }
        if (s.eta_s ?? 0) >= 86_400 || s.ora.isEmpty { return r.p("al_giorno", ["data": s.data]) }
        return r.p("controllati", ["ora": s.ora])
    }



    private func tessera(_ s: SchedaAppPermessi) -> DatiTessera {
        let simbolo: String
        let valore: String
        let maiMisurata = r.nonControllate.contains(where: { $0.id == s.id })
        if maiMisurata {

            simbolo = "questionmark.circle"
            valore = r.parolaNonControllata
        } else if s.mancano > 0 {
            simbolo = "exclamationmark.circle.fill"

            valore = s.stato_testo.isEmpty ? "\(s.mancano)" : s.stato_testo
        } else {
            simbolo = "checkmark.circle"


            valore = !s.stato_testo.isEmpty ? s.stato_testo : (r.p("stato_dato") ?? "")
        }


        return DatiTessera(id: s.id, titolo: s.nome, valore: valore, nota: Self.eta(s, r) ?? " ",
                           tono: s.mancano > 0 || maiMisurata ? Tono.attenzione.rawValue : Tono.neutro.rawValue,
                           simbolo: simbolo)
    }



    private var elenco: some View {
        @Bindable var guida = store.guidaPermessi
        return ApribileSulTitolo(titolo: r.p("tutti_i_permessi") ?? "", aperto: $guida.elencoAperto, font: Testo.titoloGruppo) {
            VStack(alignment: .leading, spacing: Spazio.griglia) {
                ForEach(conPermessi) { s in
                    VStack(alignment: .leading, spacing: Spazio.fratelli) {
                        HStack(alignment: .firstTextBaseline) {
                            Text(s.nome).font(Testo.nome)
                            Spacer(minLength: Spazio.fratelli)
                            if let e = Self.eta(s, r) { Text(e).font(Testo.secondario).foregroundStyle(.secondary) }
                        }
                        if s.voci.isEmpty {

                            Text(r.parolaNonControllata).font(Testo.secondario).foregroundStyle(.secondary)
                        } else {
                            VStack(spacing: 0) {
                                ForEach(Array(s.voci.enumerated()), id: \.element.id) { i, v in


                                    if i > 0 { Separatore().padding(.leading, Spazio.interno + Spazio.colonnaSimbolo + Spazio.interno) }
                                    RigaPermesso(r: r, scheda: s, voce: v)
                                }
                            }
                            .scheda(interno: 0)
                        }
                    }
                }
            }
            .padding(.top, Spazio.fratelli)
        }
    }
}


enum MisurePermessi {



    static let palliniGuida: CGFloat = 7


    static let etaVoce: CGFloat = 44
}





struct SchedaGuidaPermesso: View {
    let r: RispostaPermessi
    let prossimo: ProssimoPermesso
    let scheda: SchedaAppPermessi
    let voce: VocePermessoGuidato
    @Environment(Store.self) private var store

    private var g: GuidaPermessi { store.guidaPermessi }


    private var aspetta: (tornato: Bool, spento: Bool)? {
        switch g.fase {
        case .aspetto(let a, let v, let t) where a == scheda.id && v == voce.id:
            return (tornato: t, spento: false)
        case .ancoraSpento(let a, let v) where a == scheda.id && v == voce.id:
            return (tornato: true, spento: true)
        default:
            return nil
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.fratelli) {
            testa

            if case .esito(let a, let v, let testo) = g.fase, !(a == scheda.id && v == voce.id) {
                Label(testo, systemImage: "checkmark.circle.fill")
                    .font(Testo.secondario)
                    .foregroundStyle(Salute.ok.colore)
            }

            Text(voce.titolo_guida ?? r.p("titolo_guida", ["app": scheda.nome, "nome": voce.nome]) ?? voce.nome)
                .font(Testo.titoloGruppo)
            spiegazione
            pulsanti
            dove
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .scheda()


    }

    private var testa: some View {
        HStack(alignment: .center, spacing: Spazio.fratelli) {
            if let t = r.p("prossimo", ["posizione": "\(prossimo.posizione)", "di": "\(prossimo.di)"]) {
                Text(t).font(Testo.minimo).foregroundStyle(.secondary).monospacedDigit()
            }
            pallini
            Spacer(minLength: Spazio.fratelli)
            if let s = r.p("salta") {
                Button(s) { Task { await store.saltaPermesso(app: scheda.id, voce: voce.id) } }
                    .buttonStyle(.plain)
                    .font(Testo.secondario)
                    .foregroundStyle(.secondary)
            }
        }
    }


    private var pallini: some View {
        HStack(spacing: Spazio.simboloTesto) {
            ForEach(1...max(prossimo.di, 1), id: \.self) { i in
                Circle()
                    .fill(i < prossimo.posizione ? Color.accentColor : Color.clear)
                    .overlay(Circle().strokeBorder(i <= prossimo.posizione ? Color.accentColor : Color.secondary.opacity(0.5),
                                                   lineWidth: 1))
                    .frame(width: MisurePermessi.palliniGuida, height: MisurePermessi.palliniGuida)
            }
        }
        .accessibilityHidden(true)
    }

    @ViewBuilder private var spiegazione: some View {
        Group {
            if let a = aspetta {
                if a.spento {


                    let chiave = voce.pannello == nil ? "ancora_spento_chrome" : "ancora_spento"
                    if let t = r.p(chiave, ["app": scheda.nome]) { Text(t).foregroundStyle(Salute.attenzione.colore) }
                } else if let t = r.p("aspetto") {

                    Text(t)
                }
                if g.inCorso, let t = r.p("controllo") {
                    Text(t).foregroundStyle(.secondary)
                } else if a.tornato, scheda.siMisuraDaFuori, scheda.rimisuraSuRichiesta {

                    let entroUnMinuto = g.richiestaDal.map { Date().timeIntervalSince($0) < 60 } ?? false
                    if let t = r.p(entroUnMinuto ? "lo_controlla_minuto" : "lo_controlla_dopo", ["app": scheda.nome]) {
                        Text(t).foregroundStyle(.secondary)
                    }
                } else if a.tornato, scheda.siMisuraDaFuori {


                    if let t = r.p("lo_ricontrolla_aggiornando", ["app": scheda.nome]) {
                        Text(t).foregroundStyle(.secondary)
                    }
                }
            } else {
                if !voce.serve.isEmpty { Text(voce.serve) }
                if !voce.se_manca.isEmpty { Text(voce.se_manca).foregroundStyle(.secondary) }
            }
        }
        .font(Testo.corpo)
        .fixedSize(horizontal: false, vertical: true)
    }

    @ViewBuilder private var pulsanti: some View {
        HStack(spacing: Spazio.fratelli) {
            if voce.id == "avvisi", voce.stato == "da-dare" {


                Button(L.l("Permetti gli avvisi", "Allow notifications")) {
                    Task {
                        await store.permettiAvvisi()
                        await CodaAvvisi.aggiornaStato()
                        await store.caricaPermessiGuida()
                    }
                }
                .buttonStyle(.borderedProminent)
                .disabled(store.modoIstantanea)
            } else if voce.microfonoMaiChiesto {


                Button(L.l("Permetti il microfono", "Allow microphone access")) {
                    Task {
                        await store.permettiMicrofono()
                        await store.caricaPermessiGuida()
                    }
                }
                .buttonStyle(.borderedProminent)
                .disabled(store.modoIstantanea)
            } else if let p = voce.pannello {
                if aspetta == nil {
                    Button(p.nome_pulsante) { store.apriPannelloPermesso(app: scheda, voce: voce) }
                        .buttonStyle(.borderedProminent)
                } else {
                    Button(p.nome_pulsante) { store.apriPannelloPermesso(app: scheda, voce: voce) }
                        .buttonStyle(.bordered)
                }
            }


            if aspetta != nil || voce.pannello == nil,
               !scheda.siMisuraDaFuori || scheda.rimisuraSuRichiesta,
               let t = r.p("ricontrolla") {
                Button(t) { Task { await store.ricontrollaPermesso(app: scheda, voce: voce) } }
                    .buttonStyle(.bordered)
                    .disabled(g.inCorso || store.modoIstantanea)
            }
            if g.inCorso { ProgressView().controlSize(.small) }
        }
    }


    @ViewBuilder private var dove: some View {


        if let d = voce.dove, !voce.microfonoMaiChiesto {
            Label(d, systemImage: voce.pannello == nil ? "menubar.rectangle" : "hand.point.up.left")
                .font(Testo.secondario)
                .foregroundStyle(aspetta == nil ? Color.secondary : Color.primary)
                .fontWeight(aspetta == nil ? nil : .semibold)
                .fixedSize(horizontal: false, vertical: true)
        }
        if let piu = voce.pannello?.piu {
            Label(piu, systemImage: "plus.square")
                .font(Testo.secondario)
                .foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
        }
    }
}





struct RigaPermesso: View {
    let r: RispostaPermessi
    let scheda: SchedaAppPermessi
    let voce: VocePermessoGuidato
    @Environment(Store.self) private var store

    var body: some View {

        HStack(alignment: .firstTextBaseline, spacing: Spazio.interno) {
            Image(systemName: simbolo)
                .foregroundStyle(voce.conta ? Salute.attenzione.colore : Color.secondary)
                .frame(width: Spazio.colonnaSimbolo)
            VStack(alignment: .leading, spacing: Spazio.righeTesto) {
                Text(voce.nome).foregroundStyle(voce.serve_qui || voce.scelta_tua ? Color.primary : Color.secondary)
                if let n = voce.nota {
                    Text(n).font(Testo.secondario).foregroundStyle(.secondary)
                }
            }
            .fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: Spazio.fratelli)
            Text(voce.stato_testo)
                .font(Testo.secondario)
                .foregroundStyle(voce.conta ? Salute.attenzione.colore : Color.secondary)
                .lineLimit(1)
            if voce.saltata, let t = r.p("rimetti") {
                Button(t) { Task { await store.saltaPermesso(app: scheda.id, voce: voce.id, rimetti: true) } }
                    .controlSize(.small)
            } else if voce.conta, let t = r.p("salta") {
                Button(t) { Task { await store.saltaPermesso(app: scheda.id, voce: voce.id) } }
                    .controlSize(.small)
            }
            if voce.microfonoMaiChiesto {

                Button(L.l("Permetti il microfono", "Allow microphone access")) {
                    Task {
                        await store.permettiMicrofono()
                        await store.caricaPermessiGuida()
                    }
                }
                .controlSize(.small)
                .disabled(store.modoIstantanea)
            } else if let p = voce.pannello {
                Button(p.nome_pulsante) { store.apriPannelloPermesso(app: scheda, voce: voce) }
                    .controlSize(.small)
            }




            if let e = voce.eta {
                Text(e)
                    .font(Testo.secondario).monospacedDigit()
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
                    .frame(width: MisurePermessi.etaVoce, alignment: .trailing)
            } else if r.app.contains(where: { $0.voci.contains { $0.eta != nil } }) {

                Color.clear.frame(width: MisurePermessi.etaVoce, height: 1)
            }
        }
        .padding(.horizontal, Spazio.interno)
        .padding(.vertical, Spazio.fratelli)
    }

    private var simbolo: String {
        if voce.conta { return "exclamationmark.triangle.fill" }
        if voce.da_riaprire { return "arrow.clockwise.circle" }
        if voce.stato == "dato" { return "checkmark.circle" }
        return "minus.circle"
    }
}






struct SezionePermessi<Prima: View>: View {
    @ViewBuilder let diPrima: () -> Prima
    @Environment(Store.self) private var store

    private var g: GuidaPermessi { store.guidaPermessi }

    var body: some View {
        Group {
            if let r = g.risposta {
                PaginaPermessi(r: r)
            } else if g.nonDisponibile {
                diPrima()
            } else {

                Text(L.l("Controllo i permessi…", "Checking permissions…"))
                    .font(Testo.secondario).foregroundStyle(.secondary)
            }
        }
        .task { await store.rimisuraPermessi() }
        .onDisappear {


            guard !store.modoIstantanea, case .esito = g.fase else { return }
            g.fase = .normale
        }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            Task { await store.rimisuraPermessi() }
        }
        .task(id: richiestaAperta) {
            guard richiestaAperta, !store.modoIstantanea else { return }
            let inizio = Date()
            while !Task.isCancelled, Date().timeIntervalSince(inizio) < 60 {
                try? await Task.sleep(for: .seconds(5))
                guard !Task.isCancelled, Self.davanti else { continue }
                await store.caricaPermessiGuida()
                if !richiestaAperta { break }
            }
        }
    }



    private var richiestaAperta: Bool {
        g.risposta?.app.contains { $0.richiesta_aperta && $0.rimisuraSuRichiesta } == true
    }


    private static var davanti: Bool {
        NSApplication.shared.isActive
            && NSApplication.shared.windows.contains { $0.isVisible && $0.occlusionState.contains(.visible) }
    }
}
