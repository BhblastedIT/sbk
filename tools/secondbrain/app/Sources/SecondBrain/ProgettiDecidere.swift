import SwiftUI







struct VistaDecidere: View {
    let elenco: ElencoProgetti
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }


    @MainActor static var ultimaCarta: String?

    var body: some View {
        let _ = MisuraProgetti.corpo("decidere")
        let tutte = elenco.chiusure_proposte ?? []
        let finiti = tutte.filter { !$0.ferma }

        let fermi = tutte.filter { $0.ferma && !$0.maiPartita && !$0.rimessoFermo }
        let rimessi = tutte.filter(\.rimessoFermo)
        let mai = Dictionary(grouping: tutte.filter(\.maiPartita)) { $0.padre?.id ?? "" }

        let pannello = dati.riga(dati.scelto) != nil && tutte.contains { $0.id == dati.scelto }
        VStack(spacing: 0) {


            ConPannelloProgetto(aperto: pannello) { aFianco in
                ScrollViewReader { lettore in
                    ScrollView {
                        VStack(alignment: .leading, spacing: Spazio.sezioni) {


                            if !dati.scritteAdesso.isEmpty { ScritteAdesso() }
                            if tutte.isEmpty {
                                Text(elenco.chiusure_proposte == nil
                                     ? dati.t("decidere_non_arriva", L.l("Le chiusure proposte non arrivano ancora dal motore.", "The proposed closures don't come from the engine yet."))
                                     : dati.t("decidere_vuoto", L.l("Nessuna chiusura proposta adesso.", "No closure proposed right now.")))
                                    .foregroundStyle(.secondary)
                            } else {
                                testa(finiti: finiti, fermi: fermi, rimessi: rimessi, mai: mai, lettore: lettore)
                                gruppo(dati.t("decidere_finiti", L.l("Sembrano finiti · {n}", "Look finished · {n}"), ["n": "\(finiti.count)"]),
                                       finiti, fermo: false, colonne: aFianco ? 1 : 2)
                                gruppo(dati.t("decidere_fermi", L.l("Fermi · {n}", "Stalled · {n}"), ["n": "\(fermi.count)"]), fermi, fermo: true,
                                       colonne: aFianco ? 1 : 2)
                                if !rimessi.isEmpty {
                                    VStack(alignment: .leading, spacing: 10) {
                                        Text(dati.t("decidere_rimessi", L.l("Tornati nell'elenco e fermi · {n}", "Back in the list and stalled · {n}"),
                                                    ["n": "\(rimessi.count)"]))
                                            .font(Testo.titoloGruppo)
                                        CartaRimessi(voci: rimessi).id("rimessi")
                                    }
                                }
                                if !mai.isEmpty {
                                    VStack(alignment: .leading, spacing: 10) {
                                        Text(dati.t("decidere_mai", L.l("Mai partiti · {n}", "Never started · {n}"), ["n": "\(mai.values.map(\.count).reduce(0, +))"]))
                                            .font(Testo.titoloGruppo)
                                        ForEach(mai.keys.sorted(), id: \.self) { k in
                                            CartaMaiPartiti(voci: mai[k] ?? []).id("mai-" + k)
                                        }
                                    }
                                }
                            }


                            if !dati.sceltePerse.isEmpty { ScelteSparite() }
                        }
                        .padding(Spazio.margine)
                        .frame(maxWidth: 1100, alignment: .leading)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .onAppear {
                        if let c = Self.ultimaCarta { lettore.scrollTo(c, anchor: .center) }
                    }
                }
            }
            if !dati.scelte.isEmpty { barraConferma }
        }


        .onAppear {
            guard store.modoIstantanea, ProgettiDati.bancoVar("SB_PROGETTI_SCRITTE") != nil, dati.scritteAdesso.isEmpty else { return }
            dati.scritteAdesso = (elenco.chiusure_proposte ?? []).prefix(2).map {
                ScrittaDecidere(id: $0.id, nome: $0.nome, parola: dati.t("scritta_chiudi", L.l("chiuso", "closed")), annulla: [["riapri", $0.id]])
            }
        }
    }

    private func testa(finiti: [ChiusuraProposta], fermi: [ChiusuraProposta], rimessi: [ChiusuraProposta],
                       mai: [String: [ChiusuraProposta]], lettore: ScrollViewProxy) -> some View {


        let decise = finiti.filter { dati.scelte[$0.id] != nil }.count + fermi.filter { dati.scelte[$0.id] != nil }.count
            + mai.values.filter { g in g.contains { dati.scelte[$0.id] != nil } }.map(\.count).reduce(0, +)
            + (rimessi.contains { dati.scelte[$0.id] != nil } ? rimessi.count : 0)
        let progetti = finiti.count + fermi.count + rimessi.count + mai.values.map(\.count).reduce(0, +)
        let conArrivo = finiti.filter { $0.proposta?.superato_da != nil || !($0.proposta?.superato_testo ?? "").isEmpty }
        return VStack(alignment: .leading, spacing: 12) {

            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text("\(progetti)").font(.system(size: 28, weight: .bold).monospacedDigit())
                Text(dati.t("decidere_conto", L.l("progetti da decidere", "projects to decide")))
                    .font(Testo.corpo).foregroundStyle(.secondary)
                Spacer()
                Text(dati.t("decise_su_corto", L.l("{d} decisi su {n}", "{d} of {n} decided"), ["d": "\(decise)", "n": "\(progetti)"]))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                ProgressView(value: Double(decise), total: Double(max(progetti, 1)))
                    .frame(width: 140)
            }

            .help(dati.t("decidere_nota", L.l("Ogni scelta si scrive con «Conferma», nel registro dei progetti, col tuo nome, e si può ribaltare dalla scheda.",
                                              "Each choice is written with “Confirm”, in the project register, under your name, and can be reversed from the card.")))
            QuadratiniDecidere(finiti: finiti, fermi: fermi, rimessi: rimessi, mai: mai) { id in
                Self.ultimaCarta = id
                withAnimation { lettore.scrollTo(id, anchor: .center) }
            }

            if !conArrivo.isEmpty {
                FiguraDecidere(finiti: conArrivo, fermi: [], mai: [:])
            }
        }
        .padding(14)
        .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))
    }

    private func gruppo(_ titolo: String, _ voci: [ChiusuraProposta], fermo: Bool, colonne: Int) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            if !voci.isEmpty {
                Text(titolo).font(Testo.titoloGruppo)
                    .help(dati.t("decidere_in_ordine", L.l("In ordine di priorità", "In priority order")))
                LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 12, alignment: .top), count: colonne),
                          alignment: .leading, spacing: 12) {

                    ForEach(Self.perPriorita(voci)) { c in CartaDecidere(voce: c, fermo: fermo).id(c.id) }
                }
            }
        }
    }



    @MainActor static func livello(_ c: ChiusuraProposta) -> Int {
        ProgettiDati.condiviso.riga(c.id)?.priorita_ordine ?? c.priorita?.livello ?? 4
    }

    @MainActor static func perPriorita(_ voci: [ChiusuraProposta]) -> [ChiusuraProposta] {
        voci.enumerated().sorted { (livello($0.element), $0.offset) < (livello($1.element), $1.offset) }.map(\.element)
    }


    private var barraConferma: some View {
        let conta = Dictionary(grouping: dati.scelte.values) { s -> String in
            switch s {
            case .chiudi: dati.t("riep_chiudi", L.l("chiudi", "close"))
            case .tieni: dati.t("riep_tieni", L.l("resta aperto", "keep open"))
            case .pausa: dati.t("riep_pausa", L.l("lascia fermo", "leave stalled"))
            case .riprendi: dati.t("riep_riprendi", L.l("riprendi con una task", "pick up with a task"))
            case .nonSo: dati.t("riep_non_so", L.l("non so", "don't know"))
            }
        }
        let riepilogo = conta.keys.sorted().map { "\($0) \(conta[$0]?.count ?? 0)" }.joined(separator: ", ")
        let perse = Set(dati.sceltePerse)
        let daScrivere = dati.scelte.filter { $0.value != .nonSo && (!perse.contains($0.key) || dati.confermateSparite.contains($0.key)) }.count
        let task = dati.taskNeiChiusi
        return HStack(spacing: 10) {
            VStack(alignment: .leading, spacing: 2) {
                Text(dati.t("scelte_segnate", L.l("Hai segnato {riepilogo}.", "You marked {riepilogo}."), ["riepilogo": riepilogo]))
                    .font(Testo.secondario)

                if task > 0 {

                    Text(dati.t("task_restano_scegli", L.l("{n} task aperte restano nei progetti che chiudi. Sulla carta puoi dire che non servono più o spostarle.",
                                                           "{n} open tasks stay in the projects you close. On the card you can mark them no longer needed or move them."),
                                ["n": "\(task)"]))
                        .font(Testo.secondario).foregroundStyle(ColoreProgetto.parola("attesa"))
                }
            }
            Spacer()
            if dati.inScrittura { ProgressView().controlSize(.small) }
            Button(dati.t("togli_scelte", L.l("Togli le scelte", "Clear the choices"))) { dati.scelte = [:] }
            Button(dati.t("conferma_scelte", L.l("Conferma le {n} scelte", "Confirm the {n} choices"), ["n": "\(daScrivere)"])) {
                Task { await dati.confermaScelte(store) }
            }
            .buttonStyle(.borderedProminent)
            .disabled(daScrivere == 0 || dati.inScrittura)
        }
        .padding(.horizontal, Spazio.margine).padding(.vertical, 10)
        .background(Superficie.scheda)
        .overlay(alignment: .top) { Divider() }
    }
}



struct CartaDecidere: View {
    let voce: ChiusuraProposta
    let fermo: Bool
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }



    @State private var perche = false





    var body: some View {
        let scelta = dati.scelte[voce.id]
        let riga = dati.riga(voce.id)
        VStack(alignment: .leading, spacing: 7) {
            HStack(alignment: .center, spacing: 8) {
                PillolaConMenu(id: voce.id, priorita: riga?.testata.priorita ?? voce.priorita, chiave: "c:")
                Button {
                    VistaDecidere.ultimaCarta = voce.id


                    if riga != nil { dati.scelto = voce.id } else { dati.apriIntera(voce.id, store) }
                } label: {
                    Text(voce.nome).font(Testo.nome).foregroundStyle(.primary).lineLimit(1)
                }
                .buttonStyle(.plain)
                .help(voce.nome)
                Spacer(minLength: 6)
                Text(tipo).font(Testo.secondario.weight(.medium)).foregroundStyle(ColoreProgetto.chiusura(fermo ? "fermo" : voce.proposta?.tipo))
                    .lineLimit(1)
            }

            HStack(alignment: .firstTextBaseline, spacing: 6) {
                let dove = voce.padre.map { dati.t("dentro_nome", L.l("dentro «{nome}»", "inside “{nome}”"), ["nome": $0.nome]) } ?? voce.area
                if let dove { Text(dove).foregroundStyle(.secondary).lineLimit(1) }
                if let a = voce.proposta?.superato_da?.nome ?? voce.proposta?.superato_testo, !a.isEmpty {
                    Text(dati.t("va_in_freccia", L.l("→ va in «{nome}»", "→ goes to “{nome}”"), ["nome": a]))
                        .foregroundStyle(ColoreProgetto.parola("corso")).lineLimit(1)
                }

                if voce.percentuale == nil, let c = voce.cifra {
                    Text(c).foregroundStyle(.secondary).fixedSize()
                } else {
                    Text(voce.cifra ?? "·").fontWeight(.semibold).monospacedDigit().fixedSize()
                }
                if let n = riga?.task_aperte, n > 0 {
                    Text(dati.t(n == 1 ? "riga_task_una" : "riga_task", L.l(n == 1 ? "1 task aperta" : "{n} task aperte",
                                                                            n == 1 ? "1 open task" : "{n} open tasks"), ["n": "\(n)"]))
                        .foregroundStyle(ColoreProgetto.parola("attesa")).fixedSize()
                }
            }
            .font(Testo.secondario)

            HStack(alignment: .center, spacing: 10) {
                BarraTappe(segmenti: voce.segmenti ?? [SegmentoTappa(peso: 1, quota: Double(voce.percentuale ?? 0) / 100,
                                                                     tipo: voce.da_misurare == true ? "da_misurare" : "dichiarata",
                                                                     esterna: false, titolo: nil)],
                           altezza: 6, aiutoUnico: true)
                    .frame(width: 160)
                if let s = voce.segnali?.first {



                    let frase = [tipo.hasPrefix(s.testo) ? nil : s.testo, Self.prova(s)].compactMap { $0 }.filter { !$0.isEmpty }
                        .joined(separator: " · ")
                    Text(frase).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1).truncationMode(.tail)
                        .help(frase)
                }
            }


            VStack(alignment: .leading, spacing: 6) {

                Button {
                    perche.toggle()
                } label: {
                    HStack(spacing: 5) {
                        Image(systemName: perche ? "chevron.down" : "chevron.right").font(.system(size: 11, weight: .semibold))
                        Text(dati.t("perche_ultima_tappe", L.l("Perché e tappe", "Why and stages")))
                    }
                    .font(Testo.secondario).foregroundStyle(.secondary)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .fixedSize()
                pulsanti(scelta)
            }
            if perche {
                VStack(alignment: .leading, spacing: 5) {

                    if let d = voce.dove_si_arriva, !d.isEmpty {
                        Text(d).font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
                    }
                    if let s = voce.segmenti, s.contains(where: { $0.titolo != nil }) {
                        TappeComeBarre(segmenti: s)
                    }
                    ForEach(Array((voce.segnali ?? []).enumerated()), id: \.offset) { _, s in
                        Text(s.testo + (s.quando.map { " · " + $0 } ?? "")).font(Testo.secondario)
                        if let p = Self.prova(s), !p.isEmpty {
                            Text(p).font(Testo.secondario).foregroundStyle(.secondary).italic(p.contains("«"))
                                .fixedSize(horizontal: false, vertical: true)
                        }
                    }
                    if let u = voce.ultima {
                        Text(dati.t("ultima", L.l("Ultima cosa", "Last thing")) + " · " + u.testo + (u.quando.map { " · " + $0 } ?? ""))
                            .font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                    }
                    if let r = voce.proposta?.residuo, !r.isEmpty {
                        Text(dati.t("resterebbe", L.l("Che cosa resterebbe", "What would remain")) + " · " + r)
                            .font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
                    }
                }
                .padding(.leading, 16)
            }

            if case .chiudi(let tipo) = scelta, let n = riga?.task_aperte, n > 0 {
                SceltaTaskDecidere(voce: voce, tipo: tipo, aperte: n)
            }
        }
        .padding(12)
        .frame(maxWidth: .infinity, minHeight: 112, alignment: .topLeading)
        .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2)
            .strokeBorder(scelta != nil ? ColoreProgetto.corso.opacity(0.6) : Superficie.bordo, lineWidth: scelta != nil ? 1.5 : 1))
    }



    static func prova(_ s: SegnaleChiusura) -> String? {
        s.tipo == "fermo" ? nil : s.prova
    }

    private var tipo: String {
        if fermo { return voce.segnali?.first?.testo ?? dati.t("fermo", L.l("fermo", "stalled")) }
        let t = voce.proposta?.tipo.map { dati.parolaTipo($0) } ?? voce.segnali?.first?.testo ?? ""
        return t + (voce.segnali?.first?.quando.map { " · " + $0 } ?? "")
    }
    private func pulsanti(_ scelta: SceltaDecidere?) -> some View {
        FilaACapo(spazio: 6, interlinea: 6) {
            MenuChiudiScelta(voce: voce, scelta: scelta)
            if fermo {
                bottone(.pausa, dati.t("lascia_fermo", L.l("Lascia fermo", "Leave stalled")), scelta,
                        aiuto: dati.t("lascia_fermo_aiuto", L.l("Lo mette in pausa: non si propone più di chiuderlo, si riprende con un clic.",
                                                                 "Pauses it: it is no longer proposed for closing, it resumes with one click.")))
                bottone(.riprendi, dati.t("riprendi_decidere", L.l("Riprendi con una task", "Pick up with a task")), scelta,
                        aiuto: dati.t("riprendi_aiuto", L.l("Una task «Riprendere» nel progetto, nella tua lista di Attività.",
                                                            "A “Pick up” task in the project, in your Tasks list.")))
            } else {
                bottone(.tieni, dati.t("resta_aperto", L.l("Resta aperto", "Keep open")), scelta,
                        aiuto: dati.t("resta_aperto_aiuto", L.l("I segnali di oggi non lo ripropongono; un fatto nuovo sì.",
                                                               "Today's signals won't propose it again; a new fact will.")))
            }
            bottone(.nonSo, dati.t("non_so", L.l("Non so", "Don't know")), scelta, aiuto: nil)
        }
        .controlSize(.small)
    }

    private func bottone(_ s: SceltaDecidere, _ testo: String, _ ora: SceltaDecidere?, aiuto: String?) -> some View {
        Button {
            dati.scelte[voce.id] = ora == s ? nil : s
        } label: {
            Text(testo).fontWeight(ora == s ? .semibold : .regular)
        }
        .buttonStyle(.bordered)
        .tint(ora == s ? ColoreProgetto.corso : nil)
        .help(aiuto ?? "")
    }
}


struct MenuChiudiScelta: View {
    let voce: ChiusuraProposta
    let scelta: SceltaDecidere?
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let proposto = dati.tipoProposto(voce)
        let segnato: String? = { if case .chiudi(let t) = scelta { return t } else { return nil } }()


        HStack(spacing: 2) {
            Button {
                if segnato != nil { dati.scelte[voce.id] = nil } else { segna(proposto) }
            } label: {
                Text(segnato.map { "✖ " + dati.parolaTipo($0) } ?? dati.t("chiudi_scelta", L.l("✖ Chiudi", "✖ Close")))
                    .foregroundStyle(ColoreProgetto.ics)
                    .fontWeight(segnato != nil ? .semibold : .regular)
            }
            .buttonStyle(.bordered)
            .tint(segnato != nil ? ColoreProgetto.ics : nil)
            Menu {
                ForEach(tipiChiusura, id: \.self) { t in
                    Button((segnato == t ? "✓ " : "") + dati.parolaTipo(t) + (dati.vaNelFoglio(voce, t) ? " …" : "")) { segna(t) }
                }
                if segnato != nil {
                    Divider()
                    Button(dati.t("togli_scelta", L.l("Togli la scelta", "Clear the choice"))) { dati.scelte[voce.id] = nil }
                }
            } label: {
                Image(systemName: "chevron.down").font(.system(size: 9, weight: .semibold))
            }
            .menuStyle(.borderlessButton)
            .menuIndicator(.hidden)
            .fixedSize()
        }
        .fixedSize()
        .help(dati.t("chiudi_scelta_aiuto", L.l("Un clic segna la chiusura come «{tipo}»; la freccina sceglie un altro tipo.",
                                                "One click marks the closure as “{tipo}”; the arrow picks another type."),
                     ["tipo": dati.parolaTipo(proposto)]))
    }



    private func segna(_ tipo: String) {
        if dati.vaNelFoglio(voce, tipo) {
            dati.scelte[voce.id] = nil
            dati.tipoChiesto = tipo
            dati.foglio = .chiudi(voce.id)
        } else {
            dati.scelte[voce.id] = .chiudi(tipo)
        }
    }
}


struct ScelteSparite: View {
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(dati.t("sparite_titolo", L.l("Non più proposte", "No longer proposed"))).font(Testo.titoloGruppo)
            Text(dati.t("sparite_aiuto", L.l("Una rilettura ha tolto queste carte, il progetto si è mosso. La scelta resta segnata e si scrive solo se la confermi lo stesso.",
                                             "A reading removed these cards, the project moved. The choice stays marked and is written only if you confirm it anyway.")))
                .font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            ForEach(dati.sceltePerse, id: \.self) { id in
                HStack(spacing: 8) {
                    Text(dati.riga(id)?.nome ?? dati.t("progetto_senza_nome", L.l("un progetto", "a project"))).font(Testo.corpo)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    Toggle(dati.t("conferma_lo_stesso", L.l("Confermala lo stesso", "Confirm it anyway")),
                           isOn: Binding(get: { dati.confermateSparite.contains(id) },
                                         set: { si in if si { dati.confermateSparite.insert(id) } else { dati.confermateSparite.remove(id) } }))
                        .toggleStyle(.button)
                    Button(dati.t("togli_scelta", L.l("Togli la scelta", "Clear the choice"))) {
                        dati.scelte[id] = nil
                        dati.confermateSparite.remove(id)
                    }
                }
                .controlSize(.small)
            }
        }
        .padding(12)
        .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))
    }
}



struct CartaMaiPartiti: View {
    let voci: [ChiusuraProposta]
    @State private var unoPerUno = false
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let nomi = voci.sorted { $0.nome.localizedStandardCompare($1.nome) == .orderedAscending }
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .firstTextBaseline) {
                Text(dati.t("mai_titolo", L.l("{n} dentro «{programma}», mai partiti", "{n} inside “{programma}”, never started"),
                            ["n": "\(voci.count)", "programma": voci.first?.padre?.nome ?? ""]))
                    .font(Testo.nome)
                Spacer()
                Text(dati.t("mai_nota_destra", L.l("non ancora cominciati", "not started yet"))).font(Testo.secondario).foregroundStyle(.secondary)
            }
            Text(dati.t("mai_aiuto", L.l("Il motore li propone chiusi perché nessuna fonte li tocca, ma sono i progetti futuri del programma. Una scelta vale per tutti.",
                                         "The engine proposes them closed because no source touches them, but they are the programme's future projects. One choice applies to all.")))
                .font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            LazyVGrid(columns: [GridItem(.flexible(), alignment: .leading), GridItem(.flexible(), alignment: .leading)], spacing: 3) {
                ForEach(nomi) { v in
                    HStack(spacing: 6) {
                        Text("• " + v.nome).font(Testo.secondario)
                        Text(v.cifra ?? "").font(Testo.secondario).foregroundStyle(.secondary)
                        if let s = dati.scelte[v.id] { Text(parola(s)).font(Testo.secondario).foregroundStyle(ColoreProgetto.parola("corso")) }
                    }
                }
            }
            FilaACapo(spazio: 6, interlinea: 6) {
                Button(dati.t("aspetta_programma", L.l("Aspettano il programma", "Wait for the programme"))) { tutti(.tieni) }
                    .help(dati.t("aspetta_programma_aiuto", L.l("Restano aperti: i segnali di oggi non li ripropongono.",
                                                                "They stay open: today's signals won't propose them again.")))
                Button {
                    tutti(.chiudi("lasciato"))
                } label: {
                    Text(dati.t("chiudi_tutti", L.l("✖ Chiudi tutti", "✖ Close all"))).foregroundStyle(ColoreProgetto.ics)
                }
                Button(dati.t("non_so", L.l("Non so", "Don't know"))) { tutti(.nonSo) }
                Toggle(dati.t("uno_per_uno", L.l("Scegli uno per uno", "Choose one by one")), isOn: $unoPerUno).toggleStyle(.button)
            }
            .controlSize(.small)
            if unoPerUno {
                VStack(alignment: .leading, spacing: 8) {
                    ForEach(nomi) { v in
                        HStack(spacing: 8) {
                            Text(v.nome).font(Testo.secondario).frame(width: 260, alignment: .leading)
                            MenuChiudiScelta(voce: v, scelta: dati.scelte[v.id])
                            Button(dati.t("aspetta_programma_uno", L.l("Aspetta", "Wait"))) {
                                dati.scelte[v.id] = dati.scelte[v.id] == .tieni ? nil : .tieni
                            }
                        }
                        .controlSize(.small)
                    }
                }
            }
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo, style: StrokeStyle(lineWidth: 1, dash: [4, 3])))
    }

    private func tutti(_ s: SceltaDecidere) {
        let gia = voci.allSatisfy { dati.scelte[$0.id] == s }
        for v in voci { dati.scelte[v.id] = gia ? nil : s }
    }

    private func parola(_ s: SceltaDecidere) -> String {
        switch s {
        case .chiudi(let t): "✖ " + dati.parolaTipo(t)
        case .tieni: dati.t("aspetta_programma_uno", L.l("Aspetta", "Wait"))
        case .pausa: dati.t("lascia_fermo", L.l("Lascia fermo", "Leave stalled"))
        case .riprendi: dati.t("riprendi_decidere", L.l("Riprendi con una task", "Pick up with a task"))
        case .nonSo: dati.t("non_so", L.l("Non so", "Don't know"))
        }
    }
}




struct CartaRimessi: View {
    let voci: [ChiusuraProposta]
    @State private var unoPerUno = false
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let nomi = voci.sorted { $0.nome.localizedStandardCompare($1.nome) == .orderedAscending }
        VStack(alignment: .leading, spacing: 8) {
            Text(voci.count == 1
                 ? dati.t("rimessi_titolo_uno", L.l("Uno tornato nell'elenco, fermo da allora", "One back in the list, stalled since then"))
                 : dati.t("rimessi_titolo", L.l("{n} tornati nell'elenco, fermi da allora", "{n} back in the list, stalled since then"),
                          ["n": "\(voci.count)"]))
                .font(Testo.nome)
            Text(dati.t("rimessi_aiuto", L.l("Sono tornati nell'elenco e da allora non si sono mossi. Una scelta vale per tutti, e si cambia progetto per progetto dalla scheda.",
                                             "They came back into the list and have not moved since then. One choice applies to all of them, and you can change each one from its card.")))
                .font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            LazyVGrid(columns: [GridItem(.flexible(), alignment: .leading), GridItem(.flexible(), alignment: .leading)], spacing: 3) {
                ForEach(nomi) { v in
                    HStack(spacing: 6) {
                        Button("• " + v.nome) {
                            VistaDecidere.ultimaCarta = "rimessi"
                            dati.scelto = v.id
                        }
                        .buttonStyle(.plain)
                        .font(Testo.secondario)
                        if let f = v.segnali?.first(where: { $0.tipo == "fermo" })?.testo {
                            Text(f).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)
                        }
                        if let s = dati.scelte[v.id] { Text(parola(s)).font(Testo.secondario).foregroundStyle(ColoreProgetto.parola("corso")) }
                    }
                }
            }
            FilaACapo(spazio: 6, interlinea: 6) {
                Button(dati.t("rimessi_restano", L.l("Restano aperti", "Keep them open"))) { tutti(.tieni) }
                    .help(dati.t("rimessi_restano_aiuto", L.l("I segnali di oggi non li ripropongono, un fatto nuovo sì.",
                                                              "Today's signals won't propose them again, a new fact will.")))
                Button(dati.t("rimessi_pausa", L.l("Mettili in pausa", "Pause them"))) { tutti(.pausa) }
                    .help(dati.t("rimessi_pausa_aiuto", L.l("Non si propone più di chiuderli, e ognuno si riprende con un clic.",
                                                            "They are no longer proposed for closing, and each one resumes with one click.")))
                Button {
                    tutti(.chiudi("lasciato"))
                } label: {
                    Text(dati.t("chiudi_tutti", L.l("✖ Chiudi tutti", "✖ Close all"))).foregroundStyle(ColoreProgetto.ics)
                }
                Button(dati.t("non_so", L.l("Non so", "Don't know"))) { tutti(.nonSo) }
                Toggle(dati.t("uno_per_uno", L.l("Scegli uno per uno", "Choose one by one")), isOn: $unoPerUno).toggleStyle(.button)
            }
            .controlSize(.small)
            if unoPerUno {
                VStack(alignment: .leading, spacing: 8) {
                    ForEach(nomi) { v in
                        HStack(spacing: 8) {
                            Text(v.nome).font(Testo.secondario).frame(width: 260, alignment: .leading)
                            MenuChiudiScelta(voce: v, scelta: dati.scelte[v.id])
                            Button(dati.t("resta_aperto", L.l("Resta aperto", "Keep open"))) {
                                dati.scelte[v.id] = dati.scelte[v.id] == .tieni ? nil : .tieni
                            }
                            Button(dati.t("lascia_fermo", L.l("Lascia fermo", "Leave stalled"))) {
                                dati.scelte[v.id] = dati.scelte[v.id] == .pausa ? nil : .pausa
                            }
                        }
                        .controlSize(.small)
                    }
                }
            }
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo, style: StrokeStyle(lineWidth: 1, dash: [4, 3])))
    }

    private func tutti(_ s: SceltaDecidere) {
        let gia = voci.allSatisfy { dati.scelte[$0.id] == s }
        for v in voci { dati.scelte[v.id] = gia ? nil : s }
    }

    private func parola(_ s: SceltaDecidere) -> String {
        switch s {
        case .chiudi(let t): "✖ " + dati.parolaTipo(t)
        case .tieni: dati.t("resta_aperto", L.l("Resta aperto", "Keep open"))
        case .pausa: dati.t("lascia_fermo", L.l("Lascia fermo", "Leave stalled"))
        case .riprendi: dati.t("riprendi_decidere", L.l("Riprendi con una task", "Pick up with a task"))
        case .nonSo: dati.t("non_so", L.l("Non so", "Don't know"))
        }
    }
}




struct FiguraDecidere: View {
    let finiti: [ChiusuraProposta]
    let fermi: [ChiusuraProposta]
    let mai: [String: [ChiusuraProposta]]
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }
    private let hN: CGFloat = 30, gy: CGFloat = 6, wN: CGFloat = 210

    var body: some View {
        let arrivi = arriviUnici

        let chiudeQui = finiti.contains { arrivoDi($0) == nil }
        let terza = !fermi.isEmpty || !mai.isEmpty
        let righe = max(finiti.count, arrivi.count + (chiudeQui ? 1 : 0), fermi.count + mai.count, 1)
        let altezza = CGFloat(righe) * (hN + gy) + 22
        VStack(alignment: .leading, spacing: 6) {
            Text(dati.t("fig_dove_titolo", L.l("Dove va il lavoro dei finiti", "Where the finished projects' work goes")))
                .font(Testo.titoloGruppo)
            legenda
            GeometryReader { g in
                let xs = colonne(g.size.width)
                ZStack(alignment: .topLeading) {
                    Canvas { ctx, _ in linee(ctx, xs, arrivi) }
                    intestazione(dati.t("fig_finiti", L.l("Sembrano finiti · {n}", "Look finished · {n}"), ["n": "\(finiti.count)"]), x: xs.0)
                    intestazione(dati.t("fig_dove", L.l("Dove va il lavoro", "Where the work goes")), x: xs.1)
                    if terza {
                        intestazione(dati.t("fig_fermi", L.l("Fermi e mai partiti, senza arrivo", "Stalled and never started, no destination")), x: xs.2)
                    }
                    ForEach(Array(finiti.enumerated()), id: \.element.id) { i, c in
                        nodo(c.nome, sotto: [c.proposta?.tipo.map { dati.parolaTipo($0) } ?? c.segnali?.first?.testo, c.cifra]
                                .compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · "),
                             colore: ColoreProgetto.chiusura(c.proposta?.tipo), id: c.id)
                            .offset(x: xs.0, y: y(i))
                    }
                    ForEach(Array(arrivi.enumerated()), id: \.element.id) { i, a in
                        let aParole = a.id.hasPrefix("testo:")

                        nodo(a.nome, sotto: aParole ? dati.t("arrivo_in_parole", L.l("nominato dalla lettura", "named by the reading"))
                             : dati.aVista(a.id) ? dati.t("progetto_a_vista", L.l("nella sezione", "in the section"))
                             : dati.t("non_nella_sezione", L.l("non ancora nella sezione", "not yet in the section")),
                             colore: ColoreProgetto.corso, id: aParole ? nil : a.id, pieno: !aParole, tratteggio: aParole)
                            .offset(x: xs.1, y: y(i))
                    }
                    if chiudeQui {
                        nodo(dati.t("si_chiude_qui", L.l("si chiude qui", "closes here")),
                             sotto: dati.t("si_chiude_qui_sotto", L.l("il lavoro non passa a un altro progetto", "the work does not move to another project")),
                             colore: .secondary, id: nil, tratteggio: true)
                            .offset(x: xs.1, y: y(arrivi.count))
                    }
                    ForEach(Array(fermi.enumerated()), id: \.element.id) { i, c in

                        nodo(c.nome, sotto: [c.ultima?.quando.map { dati.t("ultima_il", L.l("ultima cosa {quando}", "last thing {quando}"), ["quando": $0]) },
                                             c.cifra].compactMap { $0 }.joined(separator: " · "),
                             colore: ColoreProgetto.pallino("fermo"), id: c.id)
                            .offset(x: xs.2, y: y(i))
                    }
                    if finiti.isEmpty { nessuno.offset(x: xs.0, y: y(0)) }
                    ForEach(Array(mai.keys.sorted().enumerated()), id: \.element) { i, k in
                        nodo(dati.t("fig_mai", L.l("{n} mai partiti", "{n} never started"), ["n": "\(mai[k]?.count ?? 0)"]),
                             sotto: dati.t("dentro_nome", L.l("dentro «{nome}»", "inside “{nome}”"), ["nome": mai[k]?.first?.padre?.nome ?? ""]),
                             colore: ColoreProgetto.pallino("nessuno"), id: nil, tratteggio: true)
                            .offset(x: xs.2, y: y(fermi.count + i))
                    }
                }
            }
            .frame(height: altezza)
        }
    }


    private var legenda: some View {
        let presenti = Set(finiti.compactMap { $0.proposta?.tipo }).union(fermi.isEmpty && mai.isEmpty ? [] : ["fermo"])
        return HStack(spacing: 12) {
            ForEach(["superato", "unito", "fatto", "finito-prima", "annullato", "lasciato", "fermo"].filter { presenti.contains($0) }, id: \.self) { t in
                HStack(spacing: 4) {
                    RoundedRectangle(cornerRadius: 1).fill(ColoreProgetto.chiusura(t)).frame(width: 8, height: 8)
                    Text(t == "fermo" ? dati.t("fermo", L.l("fermo", "stalled")) : dati.parolaTipo(t))
                }
            }
        }
        .font(Testo.secondario).foregroundStyle(.secondary)
    }


    private var arriviUnici: [ProgettoRif] {
        var visti = Set<String>()
        return finiti.compactMap(arrivoDi).filter { visti.insert($0.id).inserted }
    }

    private func arrivoDi(_ c: ChiusuraProposta) -> ProgettoRif? {
        if let a = c.proposta?.superato_da, !a.id.isEmpty { return a }
        if let s = c.proposta?.superato_testo, !s.isEmpty { return ProgettoRif(id: "testo:" + s, nome: s) }
        return nil
    }


    private var nessuno: some View {
        Text(dati.t("decidere_nessuno", L.l("nessuno", "none"))).font(Testo.secondario).foregroundStyle(.secondary)
            .frame(width: wN, height: hN, alignment: .leading)
    }

    private func colonne(_ w: CGFloat) -> (CGFloat, CGFloat, CGFloat) {
        (0, max((w - wN) / 2, wN + 40), max(w - wN, 2 * wN + 80))
    }

    private func y(_ i: Int) -> CGFloat { 22 + CGFloat(i) * (hN + gy) }

    private func intestazione(_ testo: String, x: CGFloat) -> some View {
        Text(testo).font(Testo.secondario.weight(.semibold)).offset(x: x, y: 0)
    }

    private func linee(_ ctx: GraphicsContext, _ xs: (CGFloat, CGFloat, CGFloat), _ arrivi: [ProgettoRif]) {
        let tinta = GraphicsContext.Shading.color(Color.secondary.opacity(0.8))
        for (i, c) in finiti.enumerated() {
            let p0 = CGPoint(x: xs.0 + wN, y: y(i) + hN / 2)
            let k = arrivoDi(c).flatMap { a in arrivi.firstIndex { $0.id == a.id } }
            let p1 = CGPoint(x: xs.1 - 3, y: y(k ?? arrivi.count) + hN / 2)
            var l = Path()
            l.move(to: p0)
            let mx = (p0.x + p1.x) / 2
            l.addCurve(to: p1, control1: CGPoint(x: mx, y: p0.y), control2: CGPoint(x: mx, y: p1.y))
            ctx.stroke(l, with: tinta, style: StrokeStyle(lineWidth: 1.1, dash: k == nil ? [3, 3] : []))
            var t = Path()
            t.move(to: p1)
            t.addLine(to: CGPoint(x: p1.x - 6, y: p1.y - 3.5))
            t.addLine(to: CGPoint(x: p1.x - 6, y: p1.y + 3.5))
            t.closeSubpath()
            ctx.fill(t, with: tinta)
        }

        for (i, k) in mai.keys.sorted().enumerated() {
            guard let j = arrivi.firstIndex(where: { $0.id == k }) else { continue }
            var l = Path()
            let p0 = CGPoint(x: xs.2, y: y(fermi.count + i) + hN / 2)
            let p1 = CGPoint(x: xs.1 + wN, y: y(j) + hN / 2)
            l.move(to: p0)
            let mx = (p0.x + p1.x) / 2
            l.addCurve(to: p1, control1: CGPoint(x: mx, y: p0.y), control2: CGPoint(x: mx, y: p1.y))
            ctx.stroke(l, with: tinta, style: StrokeStyle(lineWidth: 1, dash: [1, 3]))
        }
    }

    private func nodo(_ nome: String, sotto: String, colore: Color, id: String?, pieno: Bool = false, tratteggio: Bool = false) -> some View {
        HStack(spacing: 6) {
            Rectangle().fill(colore).frame(width: 3)
            VStack(alignment: .leading, spacing: 0) {
                Text(nome).font(Testo.secondario.weight(.medium)).lineLimit(1)
                if !sotto.isEmpty { Text(sotto).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1) }
            }
            Spacer(minLength: 0)
        }
        .padding(.trailing, 6)
        .frame(width: wN, height: hN)
        .background(RoundedRectangle(cornerRadius: 4).fill(pieno ? ColoreProgetto.corso.opacity(0.07) : Superficie.scheda))
        .overlay(RoundedRectangle(cornerRadius: 4).strokeBorder(Color.secondary.opacity(0.35), style: StrokeStyle(lineWidth: 1, dash: tratteggio ? [3, 2] : [])))
        .clipShape(RoundedRectangle(cornerRadius: 4))
        .contentShape(Rectangle())
        .onTapGesture { if let id { dati.apriIntera(id, store) } }
        .help(nome)
    }
}





struct QuadratiniDecidere: View {
    let finiti: [ChiusuraProposta]
    let fermi: [ChiusuraProposta]

    var rimessi: [ChiusuraProposta] = []
    let mai: [String: [ChiusuraProposta]]
    let vai: (String) -> Void
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let righe: [(String, [ChiusuraProposta], String?)] = [
            (dati.t("q_finiti", L.l("Sembrano finiti", "Look finished")), finiti, nil),
            (dati.t("q_fermi", L.l("Fermi", "Stalled")), fermi, nil),
            (dati.t("q_rimessi", L.l("Tornati nell'elenco, fermi", "Back in the list, stalled")), rimessi, "rimessi"),
        ] + mai.keys.sorted().map { k in
            (dati.t("q_mai", L.l("Non ancora partiti, dentro «{nome}»", "Not started yet, inside “{nome}”"), ["nome": mai[k]?.first?.padre?.nome ?? ""]),
             mai[k] ?? [], "mai-" + k)
        }
        let qui: Set<String> = Set((finiti + fermi + rimessi + mai.values.flatMap { $0 }).map(\.id))
        let usate: Set<String> = Set(dati.scelte.filter { qui.contains($0.key) }.map { chiave($0.value) })
        VStack(alignment: .leading, spacing: 8) {
            ForEach(Array(righe.enumerated()), id: \.offset) { _, r in
                if !r.1.isEmpty {
                    HStack(alignment: .center, spacing: 10) {
                        Text(r.0).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)
                            .frame(width: 210, alignment: .leading)
                        Text("\(r.1.count)").font(Testo.nome.monospacedDigit()).frame(width: 26, alignment: .trailing)
                        FilaACapo(spazio: 3, interlinea: 3) {
                            ForEach(VistaDecidere.perPriorita(r.1)) { c in
                                let s = dati.scelte[c.id]



                                let p = dati.riga(c.id)?.testata.priorita ?? c.priorita
                                let liv = p.map { min(max($0.livello, 0), 3) }
                                RoundedRectangle(cornerRadius: 3)
                                    .fill(s.map { colore(chiave($0)) } ?? (p?.tua == true ? TintaPriorita.fondo(liv ?? 3) : Color.clear))
                                    .overlay(RoundedRectangle(cornerRadius: 3).strokeBorder(
                                        s == .nonSo ? Color.secondary : (s != nil ? Color.clear : (liv.map { TintaPriorita.testo($0) } ?? Color.secondary.opacity(0.5))),
                                        style: StrokeStyle(lineWidth: 1, dash: s == nil && p?.tua != true ? [2.5, 2] : [])))
                                    .frame(width: 16, height: 16)
                                    .contentShape(Rectangle())
                                    .help(c.nome + (p.map { " · " + $0.nome } ?? "") + (s.map { " · " + parola(chiave($0)) } ?? ""))
                                    .onTapGesture { vai(r.2 ?? c.id) }
                            }
                        }
                    }
                }
            }


            FilaACapo(spazio: 12, interlinea: 4) {
                HStack(spacing: 5) {
                    RoundedRectangle(cornerRadius: 2).fill(Color.secondary.opacity(0.6)).frame(width: 10, height: 10)
                    Text(dati.t("priorita_progetto_tua", L.l("detta da te", "set by you")))
                }
                HStack(spacing: 5) {
                    RoundedRectangle(cornerRadius: 2).strokeBorder(Color.secondary, style: StrokeStyle(lineWidth: 1, dash: [2.5, 2]))
                        .frame(width: 10, height: 10)
                    Text(dati.t("priorita_progetto_proposta", L.l("proposta", "proposed")))
                }
                HStack(spacing: 5) {
                    RoundedRectangle(cornerRadius: 2).strokeBorder(Color.secondary.opacity(0.5), style: StrokeStyle(lineWidth: 1, dash: [2.5, 2]))
                        .frame(width: 10, height: 10)
                    Text(dati.t("priorita_progetto_senza", L.l("senza priorità", "no priority")))
                }
                HStack(spacing: 3) {
                    ForEach(0..<4, id: \.self) { n in SegnoPriorita(priorita: n, nome: "P\(n)") }
                }
                ForEach(["chiudi", "tieni", "pausa", "riprendi", "nonso"].filter { usate.contains($0) }, id: \.self) { k in
                    HStack(spacing: 5) {
                        RoundedRectangle(cornerRadius: 2).fill(colore(k)).frame(width: 10, height: 10)
                        Text(parola(k))
                    }
                }
            }
            .font(Testo.secondario).foregroundStyle(.secondary)
        }
    }

    private func chiave(_ s: SceltaDecidere) -> String {
        switch s {
        case .chiudi: "chiudi"
        case .tieni: "tieni"
        case .pausa: "pausa"
        case .riprendi: "riprendi"
        case .nonSo: "nonso"
        }
    }

    private func colore(_ k: String) -> Color {
        switch k {
        case "chiudi": ColoreProgetto.ics
        case "tieni": ColoreProgetto.corso
        case "pausa": ColoreProgetto.pallino("fermo")
        case "riprendi": ColoreProgetto.fatto
        default: Color.clear
        }
    }

    private func parola(_ k: String) -> String {
        switch k {
        case "chiudi": dati.t("riep_chiudi", L.l("chiudi", "close"))
        case "tieni": dati.t("riep_tieni", L.l("resta aperto", "keep open"))
        case "pausa": dati.t("riep_pausa", L.l("lascia fermo", "leave stalled"))
        case "riprendi": dati.t("riep_riprendi", L.l("riprendi con una task", "pick up with a task"))
        default: dati.t("riep_non_so", L.l("non so", "don't know"))
        }
    }
}
