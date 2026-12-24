import SwiftUI







struct LinguettaTask: View {
    let id: String
    let nome: String
    let task: TaskDellaScheda?
    @Environment(Store.self) private var store
    @State private var nuova = ""
    @State private var scrivendo = false
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            if let task {
                contenuto(task)
            } else {
                Text(dati.t("task_non_arrivano", L.l("Le task di questo progetto non arrivano ancora dal motore. Si vedono in Attività, filtrate sul progetto.",
                                                     "This project's tasks don't come from the engine yet. They can be seen in Tasks, filtered on the project.")))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                bottoneAttivita
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))
    }

    private var bottoneAttivita: some View {
        Button(dati.t("vedi_in_attivita_filtrate", L.l("Vedi in Attività, filtrate su questo progetto ›", "See in Tasks, filtered on this project ›"))) {
            dati.apriInAttivita(id, nome: nome, store)
        }
    }

    @ViewBuilder private func contenuto(_ t: TaskDellaScheda) -> some View {

        let aperte = (t.aperte ?? []).enumerated().sorted {
            (PillolaTask.livello($0.element.priorita) ?? 4, $0.offset) < (PillolaTask.livello($1.element.priorita) ?? 4, $1.offset)
        }.map(\.element)
        let chiuse = t.chiuse ?? []
        let nAperte = t.conti?.aperte ?? aperte.count
        let tot = nAperte + (t.conti?.chiuse ?? chiuse.count)
        HStack(alignment: .top, spacing: 20) {
            VStack(alignment: .leading, spacing: 8) {


                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Text("\(nAperte)").font(Testo.nome.monospacedDigit())
                    Text(dati.t("task_conto", L.l("aperte su {tot} task in questo progetto", "open out of {tot} tasks in this project"), ["tot": "\(tot)"]))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                }
                .help(dati.t("task_non_contano", L.l("Le task non contano nella percentuale, che guarda le tappe.", "Tasks don't count in the percentage, which looks at the stages.")))


                HStack(spacing: 3) {
                    ForEach(aperte.prefix(60)) { a in
                        let n = PillolaTask.livello(a.priorita)
                        RoundedRectangle(cornerRadius: 2).fill(n.map { TintaPriorita.fondo($0) } ?? Superficie.riquadroPremuto)
                            .overlay(RoundedRectangle(cornerRadius: 2).strokeBorder(n.map { TintaPriorita.testo($0).opacity(0.7) } ?? Color.clear))
                            .frame(width: 14, height: 14).help(a.titolo + (a.priorita.map { " · " + $0 } ?? ""))
                    }
                    ForEach(chiuse.prefix(max(60 - aperte.count, 0))) { c in
                        RoundedRectangle(cornerRadius: 2).fill(ColoreProgetto.fatto).frame(width: 14, height: 14).help(c.titolo)
                    }
                }
            }
            Spacer()
            VStack(alignment: .trailing, spacing: 8) {
                bottoneAttivita
                HStack(spacing: 6) {
                    TextField(dati.t("nuova_task_qui", L.l("Nuova task qui", "New task here")), text: $nuova)
                        .textFieldStyle(.roundedBorder).frame(width: 240)
                        .onSubmit { Task { await creaTask() } }
                    Button(dati.t("aggiungi", L.l("Aggiungi", "Add"))) { Task { await creaTask() } }
                        .disabled(nuova.trimmingCharacters(in: .whitespaces).isEmpty || scrivendo)
                }
            }
        }

        if let pf = t.per_figlio, !pf.isEmpty {
            FilaACapo(spazio: 8, interlinea: 6) {
                ForEach(pf) { f in
                    Button {
                        dati.linguette[f.id] = "task"
                        dati.apriIntera(f.id, store)
                    } label: {
                        Text("\(f.nome) · \(f.aperte ?? 0)").font(Testo.secondario)
                    }
                    .buttonStyle(.bordered).controlSize(.small)
                }
            }
        }
        if aperte.isEmpty {
            Text(dati.t("task_nessuna", L.l("Nessuna task aperta in questo progetto.", "No open tasks in this project.")))
                .font(Testo.secondario).foregroundStyle(.secondary)
        }
        VStack(spacing: 0) {
            ForEach(aperte) { a in
                Divider()
                RigaTaskProgetto(task: a, chiusa: false, progetto: ProgettoRif(id: id, nome: nome))
            }
        }
        if !chiuse.isEmpty {
            DisclosureGroup(dati.t("task_fatte", L.l("Fatte · {n}", "Done · {n}"), ["n": "\(t.conti?.chiuse ?? chiuse.count)"])) {
                VStack(spacing: 0) {
                    ForEach(chiuse) { c in
                        Divider()
                        RigaTaskProgetto(task: c, chiusa: true, progetto: ProgettoRif(id: id, nome: nome))
                    }
                }
            }
        }
    }


    private func creaTask() async {
        let titolo = nuova.trimmingCharacters(in: .whitespaces)
        guard !titolo.isEmpty, !scrivendo, !store.modoIstantanea else { return }
        scrivendo = true
        defer { scrivendo = false }

        let chiave = "nuova|\(id)|\(titolo)"
        let r = await store.motore.chiedi(["cose", "nuova", titolo, "progetto=\(id)", "--una-volta", dati.idGesto(chiave)], scadenza: 30)
        let e = try? JSONDecoder().decode(EsitoCosa.self, from: r.dati)
        if e != nil, !r.scaduto { dati.idGesti[chiave] = nil }
        if e?.ok == true {
            nuova = ""

            store.coseCambiateFuori()
            dati.esito = EsitoProgetti(testo: dati.t("task_nata", L.l("Task «{titolo}» nel progetto.", "Task “{titolo}” in the project."), ["titolo": titolo]))
            dati.rileggiDopo(store)
        } else {
            dati.esito = EsitoProgetti(testo: e?.errore ?? dati.fraseErrore(nil, r), errore: true)
        }
    }
}



struct RigaTaskProgetto: View {
    let task: TaskDelProgetto
    let chiusa: Bool

    var progetto: ProgettoRif? = nil
    @Environment(Store.self) private var store

    @State private var sopra = false
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        HStack(spacing: 10) {
            Button {
                Task {

                    if let p = progetto {
                        await dati.cerchioTask(task, chiusa: chiusa, progetto: p.id, store)
                    } else {
                        let e = await store.gestoTask(chiusa ? "riapri" : "fatta", [task.id])
                        if e?.ok == true { dati.rileggiDopo(store) }
                    }
                }
            } label: {
                Image(systemName: chiusa ? "checkmark.circle.fill" : "circle")
                    .font(.system(size: 15))
                    .foregroundStyle(chiusa ? ColoreProgetto.fatto : Color.secondary)
            }
            .buttonStyle(.plain)
            .disabled(store.modoIstantanea)
            .help(chiusa ? dati.t("task_riapri", L.l("Riapri la task", "Reopen the task")) : dati.t("task_fatta", L.l("Segna fatta", "Mark done")))

            PillolaTask(id: task.id, priorita: task.priorita, cambia: !chiusa)
            VStack(alignment: .leading, spacing: 1) {
                Text(task.titolo).font(Testo.corpo).foregroundStyle(chiusa ? .secondary : .primary).lineLimit(2)
                Text(sotto).font(Testo.secondario).foregroundStyle(.secondary).lineLimit(1)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            Button(dati.t("apri_in_attivita", L.l("Apri in Attività ›", "Open in Tasks ›"))) {

                if let p = progetto, !store.modoIstantanea { dati.apriInAttivita(p.id, nome: p.nome, store) }
                Task { await store.apriTaskInAttivita(task.id) }
            }
            .controlSize(.small)
            .opacity(sopra ? 1 : 0)
        }
        .padding(.vertical, 7)
        .contentShape(Rectangle())
        .onHover { sopra = $0 }
    }

    private var sotto: String {
        [task.progetto_nome, task.stato?.nome,
         task.scadenza, task.chiusa_il, task.ereditato == true ? dati.t("ereditata", L.l("dalla sessione", "from the session")) : nil]
            .compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " · ")
    }
}



struct LinguettaStoria: View {
    let storia: [FattoStoria]?
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            if let s = storia, !s.isEmpty {
                Text(dati.t("storia_titolo", L.l("Gli ultimi {n} fatti del progetto", "The project's last {n} facts"), ["n": "\(s.count)"]))
                    .font(Testo.titoloGruppo)

                    .help(dati.t("storia_nota", L.l("Un punto per fatto, dal più vecchio a sinistra al più nuovo a destra.",
                                                    "One dot per fact, from the oldest on the left to the newest on the right.")))
                FiguraStoria(voci: s)
                ForEach(giorni(s), id: \.0) { g in
                    VStack(alignment: .leading, spacing: 4) {
                        Text(g.0).font(Testo.nome)
                        ForEach(Array(raggruppa(g.1).enumerated()), id: \.offset) { _, v in
                            RigaStoria(voci: v)
                        }
                    }
                }
            } else {
                Text(storia == nil
                     ? dati.t("storia_non_arriva", L.l("La storia di questo progetto non arriva ancora dal motore.", "This project's history doesn't come from the engine yet."))
                     : dati.t("storia_vuota", L.l("Nessun fatto ancora.", "No facts yet.")))
                    .font(Testo.secondario).foregroundStyle(.secondary)
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).fill(Superficie.scheda))
        .overlay(RoundedRectangle(cornerRadius: Raggio.piccolo + 2).strokeBorder(Superficie.bordo))
    }


    private func giorni(_ s: [FattoStoria]) -> [(String, [FattoStoria])] {
        var out: [(String, [FattoStoria])] = []
        for v in s {
            let g = StoriaTempo.giorno(v)
            if out.last?.0 == g { out[out.count - 1].1.append(v) } else { out.append((g, [v])) }
        }
        return out
    }


    private func raggruppa(_ s: [FattoStoria]) -> [[FattoStoria]] {
        var out: [[FattoStoria]] = []
        for v in s {
            if let u = out.last?.last, u.tipo == v.tipo, u.quando == v.quando { out[out.count - 1].append(v) } else { out.append([v]) }
        }
        return out.flatMap { g in g.count >= 3 ? [g] : g.map { [$0] } }
    }
}


enum StoriaTempo {
    static func giorno(_ v: FattoStoria) -> String {
        if let g = v.giorno, !g.isEmpty { return g }
        let q = (v.quando ?? "").split(separator: " ")
        return q.count > 1 ? q.dropLast().joined(separator: " ") : (v.quando ?? "")
    }

    static func ora(_ v: FattoStoria) -> String {
        let q = (v.quando ?? "").split(separator: " ")
        return q.count > 1 ? String(q.last ?? "") : ""
    }


    static func corsia(_ tipo: String?) -> String {
        switch tipo {
        case "pagina": "pagine"
        case "sessione", "turno": "sessioni"
        case "task": "task"
        case "commit", "pr": "repo"
        case "stato", "legame", "lettura", "detto", "nato": "registro"
        default: "altre"
        }
    }

    static func colore(_ corsia: String) -> Color {
        switch corsia {
        case "pagine": ColoreProgetto.corso
        case "sessioni": ColoreProgetto.pallino("altri")
        case "task": ColoreProgetto.viola
        case "repo": Color(red: 0.25, green: 0.27, blue: 0.3)
        case "registro": ColoreProgetto.fatto
        default: Color.secondary
        }
    }
}

struct RigaStoria: View {
    let voci: [FattoStoria]
    @Environment(Store.self) private var store
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    var body: some View {
        let v = voci[0]
        let c = StoriaTempo.colore(StoriaTempo.corsia(v.tipo))
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            Text(StoriaTempo.ora(v)).font(Testo.secondario.monospacedDigit()).foregroundStyle(.secondary).frame(width: 40, alignment: .leading)
            Circle().fill(c).frame(width: 8, height: 8)
            if voci.count > 1 {
                DisclosureGroup(dati.t("storia_gruppo", L.l("{n} fatti · {primo}", "{n} facts · {primo}"), ["n": "\(voci.count)", "primo": v.testo])) {
                    VStack(alignment: .leading, spacing: 2) {
                        ForEach(Array(voci.enumerated()), id: \.offset) { _, x in Text(x.testo).font(Testo.secondario) }
                    }
                }
                .font(Testo.secondario)
            } else {
                testo(v)
            }
            Spacer(minLength: 0)
        }
    }

    @ViewBuilder private func testo(_ v: FattoStoria) -> some View {
        let chi = Text(v.chi.map { " · " + $0 } ?? "").font(Testo.secondario).foregroundStyle(.secondary)
        let riga = Text("\(Text(v.testo).font(Testo.secondario))\(chi)")
        if let l = v.link, ApriLink.apribile(l) {
            Button { ApriLink.apri(l, store) } label: { riga }
                .buttonStyle(.plain).foregroundStyle(Color.accentColor).help(l)
        } else {
            riga.fixedSize(horizontal: false, vertical: true)
        }
    }
}



struct FiguraStoria: View {
    let voci: [FattoStoria]
    private var dati: ProgettiDati { ProgettiDati.condiviso }

    private func nome(_ corsia: String) -> String {
        switch corsia {
        case "pagine": dati.t("corsia_pagine", L.l("Pagine", "Pages"))
        case "sessioni": dati.t("corsia_sessioni", L.l("Sessioni", "Sessions"))
        case "task": dati.t("corsia_task", L.l("Task", "Tasks"))
        case "repo": dati.t("corsia_repo", L.l("Codice", "Code"))
        case "registro": dati.t("corsia_registro", L.l("Registro", "Register"))
        default: dati.t("corsia_altre", L.l("Altro", "Other"))
        }
    }

    var body: some View {
        let ordine = ["pagine", "sessioni", "task", "repo", "registro", "altre"]
        let corsie = ordine.filter { c in voci.contains { StoriaTempo.corsia($0.tipo) == c } }
        let date = voci.map { ProgettiDati.data($0.iso) }
        let conData = date.compactMap { $0 }
        let minimo = conData.min(), massimo = conData.max()
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 0) {
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(corsie, id: \.self) { c in
                        Text(nome(c)).font(Testo.secondario).frame(height: 22, alignment: .leading)
                    }
                }
                .frame(width: 80, alignment: .leading)
                GeometryReader { g in
                    let w = g.size.width - 10
                    ZStack(alignment: .topLeading) {


                        ForEach(giorni(minimo, massimo), id: \.self) { d in
                            let x = posizione(d, 0, minimo, massimo) * w
                            Rectangle().fill(Superficie.traccia).frame(width: 1, height: CGFloat(corsie.count) * 22 + 14)
                                .offset(x: x + 4, y: -14)
                            Text(d.formatted(.dateTime.day().month(.abbreviated).locale(Locale(identifier: L.inglese ? "en_GB" : "it_IT"))))
                                .font(.system(size: 11)).foregroundStyle(.secondary).fixedSize()
                                .offset(x: x + 7, y: -16)
                        }
                        ForEach(Array(corsie.enumerated()), id: \.offset) { i, _ in
                            Rectangle().fill(Superficie.traccia).frame(width: w, height: 1).offset(y: CGFloat(i) * 22 + 11)
                        }


                        ForEach(Array(mucchi(corsie, date, minimo, massimo, w).enumerated()), id: \.offset) { _, m in
                            let v = voci[m.indici[0]]
                            let colore = StoriaTempo.colore(StoriaTempo.corsia(v.tipo))
                            HStack(spacing: 3) {
                                Circle().fill(colore).frame(width: m.indici.count > 1 ? 10 : 8, height: m.indici.count > 1 ? 10 : 8)
                                if m.indici.count > 1 {
                                    Text("\(m.indici.count)").font(.system(size: 11, weight: .semibold)).foregroundStyle(.secondary)
                                        .monospacedDigit().fixedSize()
                                }
                            }
                            .help(m.indici.prefix(12).map { j in [voci[j].quando ?? "", voci[j].testo].filter { !$0.isEmpty }.joined(separator: " · ") }
                                .joined(separator: "\n") + (m.indici.count > 12 ? "\n…" : ""))
                            .offset(x: min(m.x, w - (m.indici.count > 1 ? 22 : 8)) + 1, y: CGFloat(m.corsia) * 22 + (m.indici.count > 1 ? 6 : 7))
                        }
                    }
                }
                .frame(height: CGFloat(corsie.count) * 22)
            }
            .padding(.top, giorni(minimo, massimo).isEmpty ? 0 : 16)
        }
    }


    struct Mucchio {
        let corsia: Int
        let x: CGFloat
        var indici: [Int]
    }


    private func mucchi(_ corsie: [String], _ date: [Date?], _ minimo: Date?, _ massimo: Date?, _ w: CGFloat) -> [Mucchio] {
        var out: [Mucchio] = []
        var ultimo: [Int: Int] = [:]
        for (i, v) in voci.enumerated().reversed() {
            let k = corsie.firstIndex(of: StoriaTempo.corsia(v.tipo)) ?? 0
            let x = posizione(date[i], i, minimo, massimo) * w
            if let j = ultimo[k], abs(out[j].x - x) < 6 {
                out[j].indici.append(i)
            } else {
                ultimo[k] = out.count
                out.append(Mucchio(corsia: k, x: x, indici: [i]))
            }
        }
        return out
    }



    private func giorni(_ minimo: Date?, _ massimo: Date?) -> [Date] {
        guard let a = minimo, let b = massimo, b > a else { return [] }
        if b.timeIntervalSince(a) > 31 * 86_400 {
            return (0...4).map { a.addingTimeInterval(b.timeIntervalSince(a) * Double($0) / 4) }
        }
        let cal = Calendar.current
        var d = cal.startOfDay(for: a)
        var out: [Date] = []
        while d <= b, out.count < 14 {
            if d >= a { out.append(d) }
            guard let dopo = cal.date(byAdding: .day, value: 1, to: d) else { break }
            d = dopo
        }
        return out
    }


    private func posizione(_ d: Date?, _ i: Int, _ minimo: Date?, _ massimo: Date?) -> CGFloat {
        if let d, let a = minimo, let b = massimo, b > a {
            return CGFloat(d.timeIntervalSince(a) / b.timeIntervalSince(a))
        }
        return voci.count > 1 ? CGFloat(voci.count - 1 - i) / CGFloat(voci.count - 1) : 0.5
    }
}




struct PillolaTask: View {
    let id: String
    let priorita: String?
    var cambia = true
    @Environment(Store.self) private var store
    @State private var aperto = false
    private var dati: ProgettiDati { ProgettiDati.condiviso }


    static func livello(_ p: String?) -> Int? {
        guard let p, let n = Int(p.uppercased().replacingOccurrences(of: "P", with: "")), (0...3).contains(n) else { return nil }
        return n
    }

    var body: some View {
        let n = Self.livello(priorita)
        let pillola = Group {
            if let n { SegnoPriorita(priorita: n, nome: "P\(n)") } else { PillolaPrioritaProgetto(priorita: nil) }
        }
        if cambia && !store.modoIstantanea {
            Button { aperto = true } label: { pillola }
                .buttonStyle(.plain)
                .help(dati.t("priorita_progetto_aiuto", L.l("P0 è un'emergenza, lasci tutto e fai quella. P1 alta, P2 media, P3 bassa.",
                                                            "P0 is an emergency, you drop everything and do that. P1 high, P2 medium, P3 low.")))
                .popover(isPresented: $aperto, arrowEdge: .bottom) {
                    VStack(alignment: .leading, spacing: 0) {
                        ForEach(0..<4, id: \.self) { k in
                            Button {
                                aperto = false
                                Task {
                                    if (await store.gestoTask("priorita", [id], ["\(k)"]))?.ok == true { dati.rileggiDopo(store) }
                                }
                            } label: {
                                HStack(spacing: 8) {
                                    SegnoPriorita(priorita: k, nome: "P\(k)")
                                    Text(dati.t("priorita_parola_\(k)", ["emergenza", "alta", "media", "bassa"][k]))
                                    Spacer()
                                    if n == k { Image(systemName: "checkmark").font(.system(size: 11, weight: .semibold)) }
                                }
                                .padding(.horizontal, 8).frame(height: 24).contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                        }
                    }
                    .font(Testo.corpo)
                    .padding(5)
                    .frame(width: 200)
                }
        } else {
            pillola
        }
    }
}
