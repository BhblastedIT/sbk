import SwiftUI




struct FoglioProgettiVista: View {
    let foglio: FoglioProgetti

    var body: some View {
        switch foglio {
        case .chiudi(let id): FoglioChiudi(id: id)
        case .riapri(let id): FoglioRiapri(id: id)
        case .nuovo(let c): FoglioNuovo(da: c)
        case .nuovoNome(let n, let task): FoglioNuovo(da: nil, nomeIniziale: n, task: task)
        case .rinomina(let id): FoglioRinomina(id: id)
        case .sposta(let id): FoglioSposta(id: id)
        case .aggiungi(let id, let nato, let gruppo): FoglioAggiungi(id: id, appenaNato: nato, gruppo: gruppo)

        case .sessione(let id): FoglioSessioneProgetto(id: id)
        }
    }
}






struct FoglioChiudi: View {
    let id: String
    @Environment(Store.self) private var store
    @State private var tipo = ""
    @State private var dentro: ProgettoRif?
    @State private var prova = ""
    @State private var residuo = ""
    @State private var perTask = "resta"
    @State private var pronto = false

    @State private var sessioni: Set<String> = []

    @State private var figli: [String: String] = [:]
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    private var testata: TestataProgetto? { dati.schede[id]?.testata ?? dati.riga(id)?.testata }
    private var proposta: PropostaChiusura? { testata?.chiusura?.proposta ?? dati.chiusura(id)?.proposta }
    private var segnali: [SegnaleChiusura] { testata?.chiusura?.segnali ?? dati.chiusura(id)?.segnali ?? [] }

    private var taskAperte: [TaskDelProgetto] { (dati.schede[id]?.task?.aperte ?? []).filter { $0.personale != true } }
    private var taskPersonali: Int { (dati.schede[id]?.task?.aperte ?? []).filter { $0.personale == true }.count }
    private var vaAltrove: Bool { ["superato", "unito"].contains(tipo) }
    private var sessioniForti: [TestataProgetto.SessioneForte] { testata?.sessioni_forti ?? [] }

    private var figliAperti: [RigaProgetto] {
        (dati.riga(id)?.figli ?? []).filter { $0.stato != "chiuso" && !($0.stato_s ?? "").hasPrefix("chiuso") }
    }

    var body: some View {
        let nome = testata?.nome ?? dati.chiusura(id)?.nome ?? ""
        VStack(alignment: .leading, spacing: 12) {
            TitoloFoglioProgetto(id: id, titolo: dati.t("chiudere_titolo", L.l("✖ Chiudere «{nome}»", "✖ Close “{nome}”"), ["nome": nome]),
                                 conScala: true)
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    domanda
                    sceltaTipo
                    if vaAltrove { arrivo(nome) }
                    campo(dati.t("la_prova", L.l("La prova", "The proof")), $prova, righe: 2)

                    campo(dati.t("che_cosa_non_fatto", L.l("Che cosa non è fatto", "What is not done")), $residuo, righe: 2)
                    tappe
                    task
                    sessioniDiLa
                    programma
                }
                .padding(.trailing, 6)
            }
            HStack {
                Text(dati.t("si_riapre", L.l("Si riapre dalla scheda, con «Riapri». Niente si cancella.", "It reopens from the card, with “Reopen”. Nothing is deleted.")))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                Spacer()
                if dati.inScrittura {
                    ProgressView().controlSize(.small)
                    Text(dati.t("sto_scrivendo", L.l("sto scrivendo", "writing"))).font(Testo.secondario).foregroundStyle(.secondary)
                } else if dati.schede[id] == nil {

                    ProgressView().controlSize(.small)
                    Text(dati.t("task_in_lettura", L.l("leggo le task del progetto", "reading the project's tasks"))).font(Testo.secondario).foregroundStyle(.secondary)
                }
                Button(dati.t("annulla_foglio", L.l("Annulla", "Cancel"))) { dati.foglio = nil }
                    .keyboardShortcut(.cancelAction)
                Button {
                    Task {
                        let ok = await dati.chiudi(id, tipo: tipo, prova: prova.trimmingCharacters(in: .whitespacesAndNewlines),
                                                   residuo: residuo.trimmingCharacters(in: .whitespacesAndNewlines),
                                                   dentro: vaAltrove ? dentro?.id : nil,
                                                   task: taskAperte.map(\.id), perTask: perTask,
                                                   sessioni: sessioniForti.map(\.chiave).filter { sessioni.contains($0) },
                                                   figli: figli.filter { $0.value != "dentro" }, store)
                        if ok { dati.foglio = nil }
                    }
                } label: {


                    Text(dati.t("chiudi_il_progetto", L.l("✖ Chiudi il progetto", "✖ Close the project")))
                        .fontWeight(.semibold).foregroundStyle(.white)
                        .padding(.horizontal, 12).padding(.vertical, 5)
                        .background(RoundedRectangle(cornerRadius: 6).fill(ColoreProgetto.ics.opacity(puoChiudere && !dati.inScrittura ? 1 : 0.4)))
                }
                .buttonStyle(.plain)
                .disabled(!puoChiudere || dati.inScrittura)
            }
        }
        .padding(20)


        .frame(width: 720, height: store.modoIstantanea && ProgettiDati.bancoVar("SB_PROGETTI_FOGLIO_ALTO") == "1" ? 1100 : 640)
        .onAppear(perform: prepara)
    }

    private var puoChiudere: Bool {
        dati.schede[id] != nil && !tipo.isEmpty && !prova.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
            && !residuo.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty && (tipo != "unito" || dentro != nil)
    }


    private func prepara() {
        guard !pronto else { return }
        pronto = true
        if let t = proposta?.tipo, tiposValidi.contains(t) { tipo = t }

        if let t = dati.tipoChiesto, tiposValidi.contains(t) { tipo = t }
        dati.tipoChiesto = nil
        dentro = proposta?.superato_da
        prova = segnali.first.map { s in [s.testo, s.prova ?? ""].filter { !$0.isEmpty }.joined(separator: ". ") } ?? ""
        let mancano = dati.segmenti(testata, id).filter { $0.quota < 1 }.compactMap(\.titolo)
        residuo = proposta?.residuo ?? (mancano.isEmpty ? dati.t("residuo_niente", L.l("niente", "nothing")) : mancano.joined(separator: "; "))
        perTask = vaAltrove && dentro != nil ? "sposta" : "resta"
        sessioni = Set(sessioniForti.map(\.chiave))

        figli = Dictionary(uniqueKeysWithValues: figliAperti.map { ($0.id, "fuori") })

        if dati.schede[id] == nil, !store.modoIstantanea { Task { await dati.caricaScheda(id, store, anche: true) } }
    }

    private var tiposValidi: Set<String> { Set(tipiChiusura) }


    @ViewBuilder private var sessioniDiLa: some View {
        if vaAltrove, let d = dentro, !sessioniForti.isEmpty {
            VStack(alignment: .leading, spacing: 4) {
                Text(dati.t("sessioni_vanno", L.l("Le sessioni che ci lavorano vanno in «{nome}»", "The sessions working on it go to “{nome}”"), ["nome": d.nome]))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                ForEach(sessioniForti) { s in
                    Toggle(s.nome ?? dati.t("sessione_senza_nome", L.l("una sessione senza nome", "a session without a name")),
                           isOn: Binding(get: { sessioni.contains(s.chiave) },
                                         set: { si in if si { sessioni.insert(s.chiave) } else { sessioni.remove(s.chiave) } }))
                        .font(Testo.secondario)
                }
            }
        }
    }


    @ViewBuilder private var programma: some View {
        if !figliAperti.isEmpty {
            VStack(alignment: .leading, spacing: 6) {
                Text(dati.t("figli_aperti", L.l("I {n} progetti dentro ancora aperti", "The {n} projects inside still open"), ["n": "\(figliAperti.count)"]))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                ForEach(figliAperti) { f in
                    HStack(spacing: 8) {
                        Text(f.nome).font(Testo.secondario).lineLimit(1).frame(maxWidth: .infinity, alignment: .leading)
                        Picker("", selection: Binding(get: { figli[f.id] ?? "dentro" }, set: { figli[f.id] = $0 })) {
                            Text(dati.t("figlio_chiudi", L.l("chiudi anche lui", "close it too"))).tag("chiudi")
                            Text(dati.t("figlio_fuori", L.l("tiralo fuori", "take it out"))).tag("fuori")
                            Text(dati.t("figlio_dentro", L.l("lascialo dentro", "leave it inside"))).tag("dentro")
                        }
                        .pickerStyle(.segmented).labelsHidden().fixedSize().controlSize(.small)
                    }
                }
                if figli.values.contains("dentro") {
                    Text(dati.t("figlio_dentro_aiuto", L.l("Chiuso il programma, un progetto lasciato dentro non si vede più dall'elenco.",
                                                           "Once the programme is closed, a project left inside no longer shows in the list.")))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                }
            }
        }
    }

    @ViewBuilder private var domanda: some View {
        if let a = testata?.attesa, ["te", "dentro"].contains(a.tipo ?? "") || (a.tipo == nil && a.forse != true) {
            VStack(alignment: .leading, spacing: 2) {
                Text(dati.t("chiudi_domanda", L.l("Questo progetto ha una domanda che aspetta te. Chiuso, non conta più.",
                                                  "This project has a question waiting for you. Once closed, it no longer counts.")))
                    .font(Testo.secondario.weight(.semibold)).foregroundStyle(ColoreProgetto.parola("attesa"))
                Text(a.testo).font(Testo.secondario).fixedSize(horizontal: false, vertical: true)
            }
            .padding(8)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: Raggio.piccolo).fill(ColoreProgetto.pallino("attesa").opacity(0.08)))
        }
    }

    private var sceltaTipo: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(dati.t("come_si_chiude", L.l("Come si chiude", "How it closes"))).font(Testo.secondario).foregroundStyle(.secondary)
            FilaACapo(spazio: 6, interlinea: 6) {
                ForEach(tipiChiusura, id: \.self) { t in
                    Button {
                        tipo = t
                        if ["superato", "unito"].contains(t), dentro != nil { perTask = "sposta" } else if perTask == "sposta" { perTask = "resta" }
                    } label: {

                        Text(dati.parolaTipo(t)).fontWeight(tipo == t ? .semibold : .regular)
                            .foregroundStyle(tipo == t ? Color(nsColor: .textBackgroundColor) : .primary)
                            .padding(.horizontal, 9).padding(.vertical, 4)
                            .background(RoundedRectangle(cornerRadius: 5).fill(tipo == t ? Color.primary : Color.clear))
                            .overlay(RoundedRectangle(cornerRadius: 5).strokeBorder(Color.secondary.opacity(tipo == t ? 0 : 0.4)))
                    }
                    .buttonStyle(.plain)
                }
            }
            .controlSize(.small)
        }
    }

    private func arrivo(_ nome: String) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 8) {
                Text(tipo == "unito" ? dati.t("in_quale", L.l("In quale progetto", "Into which project"))
                     : dati.t("da_chi", L.l("Da chi è assorbito", "Absorbed by"))).font(Testo.secondario).foregroundStyle(.secondary)

                ScegliProgettoCerca(proposte: proposta?.superato_da.flatMap { $0.id.isEmpty ? nil : [$0] } ?? [],
                                    titolo: dentro?.nome ?? dati.t("scegli_progetto", L.l("Scegli un progetto", "Choose a project")),
                                    tranne: id) { p in
                    dentro = p
                    perTask = "sposta"
                }
                .controlSize(.small)
                if dentro != nil && tipo == "superato" {

                    Button(dati.t("nessuno_assorbe_chiaro", L.l("nessuno, il lavoro si chiude qui", "none, the work closes here"))) { dentro = nil; perTask = "resta" }
                        .buttonStyle(.link).font(Testo.secondario)
                }
            }
            if let d = dentro {
                FiguraAssorbe(nome: nome, percentuale: testata?.percentuale.valore, arrivo: d)
            }
        }
    }

    private func campo(_ etichetta: String, _ testo: Binding<String>, righe: Int) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(etichetta).font(Testo.secondario).foregroundStyle(.secondary)
            TextField("", text: testo, axis: .vertical)
                .lineLimit(righe...6)
                .textFieldStyle(.roundedBorder)
        }
    }


    @ViewBuilder private var tappe: some View {
        let segmenti = dati.segmenti(testata, id)
        if !segmenti.isEmpty {
            VStack(alignment: .leading, spacing: 6) {
                Text(vaAltrove && dentro != nil
                     ? dati.t("resta_passa", L.l("Che cosa resta qui e che cosa passa a «{nome}»", "What stays here and what moves to “{nome}”"), ["nome": dentro?.nome ?? ""])
                     : dati.t("tappe_del_progetto", L.l("Le tappe del progetto", "The project's steps")))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                BarraTappe(segmenti: segmenti, altezza: 10)
                ForEach(Array(segmenti.enumerated()), id: \.offset) { _, s in
                    HStack(spacing: 8) {
                        Text(s.titolo ?? "").font(Testo.secondario).frame(maxWidth: .infinity, alignment: .leading)
                            .fixedSize(horizontal: false, vertical: true)
                        BarraTappe(segmenti: [s], altezza: 6).frame(width: 60)
                        Text(TappeComeBarre(segmenti: []).parolaQuota(s)).font(Testo.secondario).foregroundStyle(.secondary).frame(width: 52, alignment: .leading)
                        Text(s.quota >= 1 || !(vaAltrove && dentro != nil)
                             ? dati.t("resta_qui", L.l("resta qui", "stays here"))
                             : dati.t("passa_di_la", L.l("passa di là ›", "moves over ›")))
                            .font(Testo.secondario)
                            .foregroundStyle(s.quota >= 1 || !(vaAltrove && dentro != nil) ? ColoreProgetto.parola("chiuso") : ColoreProgetto.parola("corso"))
                            .frame(width: 80, alignment: .leading)
                    }
                    Divider()
                }
            }
        }
    }


    @ViewBuilder private var task: some View {
        VStack(alignment: .leading, spacing: 6) {
            if dati.schede[id] == nil {
                HStack(spacing: 6) {
                    ProgressView().controlSize(.small)
                    Text(dati.t("task_in_lettura", L.l("leggo le task del progetto", "reading the project's tasks"))).font(Testo.secondario).foregroundStyle(.secondary)
                }
            } else if taskAperte.isEmpty {
                Text(dati.t("task_nessuna_aperta", L.l("Le task del progetto · nessuna aperta", "The project's tasks · none open")))
                    .font(Testo.secondario).foregroundStyle(.secondary)
            } else {
                Text(dati.t("task_aperte_foglio", L.l("Le {n} task aperte del progetto", "The project's {n} open tasks"), ["n": "\(taskAperte.count)"]))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                Picker("", selection: $perTask) {
                    if vaAltrove, let d = dentro {
                        Text(dati.t("task_vanno", L.l("vanno in «{nome}»", "go to “{nome}”"), ["nome": d.nome])).tag("sposta")
                    }
                    Text(dati.t("task_restano", L.l("restano qui, aperte", "stay here, open"))).tag("resta")
                    Text(dati.t("task_non_serve", L.l("non servono più", "no longer needed"))).tag("non_serve")
                }
                .pickerStyle(.radioGroup)
                .labelsHidden()
                .fixedSize()
                ForEach(taskAperte.prefix(8)) { t in
                    Text("• " + t.titolo).font(Testo.secondario).lineLimit(1)
                }
                if taskAperte.count > 8 {
                    Text(dati.t("e_altre", L.l("e altre {n}", "and {n} more"), ["n": "\(taskAperte.count - 8)"])).font(Testo.secondario).foregroundStyle(.secondary)
                }
            }
            if taskPersonali > 0 {
                Text(dati.t("task_personali_fuori", L.l("Più {n} task personali: restano come sono, le decidi in Attività.",
                                                        "Plus {n} personal tasks: they stay as they are, you decide them in Tasks."),
                            ["n": "\(taskPersonali)"]))
                    .font(Testo.secondario).foregroundStyle(.secondary)
            }
        }
    }
}




struct FoglioRiapri: View {
    let id: String
    @Environment(Store.self) private var store
    @State private var riporta = false
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let t = dati.schede[id]?.testata ?? dati.riga(id)?.testata
        VStack(alignment: .leading, spacing: 12) {
            TitoloFoglioProgetto(id: id, titolo: dati.t("riapri_titolo", L.l("Riaprire «{nome}»?", "Reopen “{nome}”?"), ["nome": t?.nome ?? ""]))
            Text(dati.t("riapri_testo", L.l("Torna come prima della chiusura: lo stato lo ricalcola la lettura dopo.",
                                            "It goes back to how it was before closing: the next reading works out the status again.")))
                .font(Testo.secondario).foregroundStyle(.secondary)
            if let s = t?.stato {

                Text([s.parola, s.dal ?? "", s.chiave == "attesa" ? "" : (s.perche ?? "")].filter { !$0.isEmpty }.joined(separator: " · "))
                    .font(Testo.secondario).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
            if let d = t?.chiusura_detta { ChiusuraDettaVista(detta: d) }



            if let sp = t?.chiusura_detta?.spostati, !(sp.task ?? []).isEmpty || !(sp.chiavi ?? []).isEmpty || !(sp.chiuse ?? []).isEmpty {
                Toggle(isOn: $riporta) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(dati.t("riporta_titolo", L.l("Riporta qui quello che la chiusura aveva spostato", "Bring back what the closure had moved")))
                        Text(riportaParti(sp)).foregroundStyle(.secondary)
                    }
                }
                .font(Testo.secondario)
            }
            HStack {
                Spacer()
                if dati.inScrittura { ProgressView().controlSize(.small) }
                Button(dati.t("annulla_foglio", L.l("Annulla", "Cancel"))) { dati.foglio = nil }.keyboardShortcut(.cancelAction)
                Button(dati.t("gesto_riapri", L.l("Riapri", "Reopen"))) {
                    Task {
                        await dati.riapri(id, riporta: riporta, store)
                        if dati.esito?.errore != true { dati.foglio = nil }
                    }
                }
                .buttonStyle(.borderedProminent)
                .keyboardShortcut(.defaultAction)
                .disabled(dati.inScrittura)
            }
        }
        .padding(20)
        .frame(width: 460)
    }


    private func riportaParti(_ sp: SpostatiChiusura) -> String {
        var parti: [String] = []
        if let n = sp.task?.count, n > 0 { parti.append(dati.t("riporta_task", L.l("{n} task tornano qui", "{n} tasks come back here"), ["n": "\(n)"])) }
        if let n = sp.chiuse?.count, n > 0 { parti.append(dati.t("riporta_chiuse", L.l("{n} task da riaprire", "{n} tasks to reopen"), ["n": "\(n)"])) }
        if let n = sp.chiavi?.count, n > 0 { parti.append(dati.t("riporta_sessioni", L.l("{n} sessioni tornano qui", "{n} sessions come back here"), ["n": "\(n)"])) }
        return parti.joined(separator: " · ")
    }
}






struct FoglioNuovo: View {
    let da: CosaDaCollegare?

    var nomeIniziale: String? = nil

    var task: [String] = []
    @Environment(Store.self) private var store

    @State private var nome = Store.bancoConStatoFinto ? (ProgettiDati.bancoVar("SB_PROGETTI_NOME") ?? "") : ""
    @State private var padre: ProgettoRif?
    @State private var area = ""
    @State private var dove = ""
    @State private var pronto = false

    @State private var chiave = "nasce|" + UUID().uuidString.lowercased()
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    private var programmi: [ProgettoRif] {
        (dati.elenco?.aree ?? []).flatMap(\.progetti).filter { $0.chip != nil && $0.stato != "chiuso" }.map { ProgettoRif(id: $0.id, nome: $0.nome) }
    }



    private var doppione: ProgettoRif? {
        let k = ProgettiDati.piega(nome)
        guard !k.isEmpty else { return nil }
        if let tutti = dati.elenco?.nomi_progetti {
            return tutti.first { ($0.piegato ?? ProgettiDati.piega($0.nome)) == k }.map { ProgettoRif(id: $0.id, nome: $0.nome) }
        }
        return dati.righeTutte.first { ProgettiDati.piega($0.nome) == k }.map { ProgettoRif(id: $0.id, nome: $0.nome) }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(dati.t("nuovo_titolo", L.l("Nuovo progetto", "New project"))).font(Testo.titoloSezione)
            if let c = da {
                Text(dati.t("legato_a", L.l("Legato a {tipo} «{nome}»", "Linked to {tipo} “{nome}”"), ["tipo": c.tipo, "nome": c.nome]))
                    .font(Testo.secondario).foregroundStyle(.secondary)
            }
            VStack(alignment: .leading, spacing: 4) {
                Text(dati.t("nuovo_nome", L.l("Nome, con le tue parole", "Name, in your words"))).font(Testo.secondario).foregroundStyle(.secondary)
                TextField("", text: $nome).textFieldStyle(.roundedBorder)
                if let d = doppione {
                    HStack(spacing: 8) {
                        Text(dati.t("doppione", L.l("C'è già «{nome}». È quello?", "“{nome}” already exists. Is it that one?"), ["nome": d.nome]))
                            .font(Testo.secondario).foregroundStyle(ColoreProgetto.parola("attesa"))
                        Button(dati.t("apri_quello", L.l("Apri quello", "Open that one"))) {
                            dati.foglio = nil
                            if dati.riga(d.id) != nil {

                                dati.vista = .avanzamento
                                dati.scelto = d.id
                            } else {

                                dati.apriIntera(d.id, store)
                            }
                        }
                        .buttonStyle(.link).font(Testo.secondario)
                    }
                }
            }
            HStack(spacing: 16) {
                VStack(alignment: .leading, spacing: 4) {


                    Text(dati.t("nuovo_dentro", L.l("Dentro a un progetto", "Inside a project"))).font(Testo.secondario).foregroundStyle(.secondary)
                    HStack(spacing: 6) {
                        ScegliProgettoCerca(proposte: programmi, titolo: padre?.nome ?? dati.t("nessun_programma", L.l("nessuno", "none"))) { p in
                            padre = p
                        }
                        if padre != nil {
                            Button {
                                padre = nil
                            } label: {
                                Image(systemName: "xmark.circle.fill").foregroundStyle(.secondary)
                            }
                            .buttonStyle(.plain)
                        }
                    }
                    .fixedSize()
                }
                VStack(alignment: .leading, spacing: 4) {
                    Text(dati.t("nuovo_area", L.l("Area", "Area"))).font(Testo.secondario).foregroundStyle(.secondary)
                    Menu(area.isEmpty ? dati.t("area_scegli", L.l("scegli", "choose")) : area) {
                        ForEach(dati.elenco?.aree ?? []) { a in Button(a.nome) { area = a.nome } }
                    }
                    .fixedSize()
                }
            }
            VStack(alignment: .leading, spacing: 4) {
                Text(dati.t("nuovo_dove", L.l("Dove si deve arrivare (se lo sai già)", "Where it has to get to (if you know already)")))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                TextField("", text: $dove, axis: .vertical).lineLimit(1...4).textFieldStyle(.roundedBorder)
            }
            HStack {
                Spacer()
                if dati.inScrittura { ProgressView().controlSize(.small) }
                Button(dati.t("annulla_foglio", L.l("Annulla", "Cancel"))) { dati.foglio = nil }.keyboardShortcut(.cancelAction)
                Button(doppione == nil ? dati.t("crea", L.l("Crea", "Create")) : dati.t("crea_lo_stesso", L.l("Crea lo stesso", "Create anyway"))) {
                    Task {
                        let n = nome.trimmingCharacters(in: .whitespaces)
                        let id = await dati.nasce(nome: n, padre: padre?.id,
                                                  area: area.isEmpty ? nil : area, dove: dove.trimmingCharacters(in: .whitespacesAndNewlines),
                                                  chiavi: da?.chiavi ?? [], chiave: chiave, store)
                        guard let id else { return }

                        if !task.isEmpty { _ = await dati.aggiungi(task: task, chiavi: [], a: id, nome: n, store) }

                        dati.foglio = .aggiungi(id, appenaNato: true)
                    }
                }
                .buttonStyle(.borderedProminent)
                .keyboardShortcut(.defaultAction)
                .disabled(nome.trimmingCharacters(in: .whitespaces).isEmpty || dati.inScrittura)
            }
        }
        .padding(20)
        .frame(width: 520)
        .onAppear {
            guard !pronto else { return }
            pronto = true

            if let c = da { nome = c.nome }
            if let n = nomeIniziale, !n.isEmpty { nome = n }
        }
        .onChange(of: padre) { _, p in

            if area.isEmpty, let p, let a = dati.elenco?.aree?.first(where: { $0.progetti.contains { $0.id == p.id } }) { area = a.nome }
        }
    }
}




struct TitoloFoglioProgetto: View {
    let id: String
    let titolo: String
    var conScala = false
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let p = dati.schede[id]?.testata?.priorita ?? dati.riga(id)?.testata.priorita
        HStack(alignment: .center, spacing: 8) {
            if p != nil { PillolaPrioritaProgetto(priorita: p) }
            Text(titolo).font(Testo.titoloSezione).fixedSize(horizontal: false, vertical: true)
            if conScala, let p, p.tua == true, p.livello <= 1 {

                Text(dati.t("chiudere_priorita", L.l("priorità {voce}, detta da te", "{voce} priority, set by you"),
                            ["voce": dati.t("priorita_parola_\(p.livello)", L.inglese ? ["emergency", "high", "medium", "low"][p.livello]
                                                                                  : ["emergenza", "alta", "media", "bassa"][p.livello])]))
                    .font(Testo.secondario).foregroundStyle(TintaPriorita.testo(p.livello))
            }
        }
    }
}
