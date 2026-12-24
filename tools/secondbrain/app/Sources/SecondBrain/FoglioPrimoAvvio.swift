import AppKit
import os
import SwiftUI




















struct RispostaPrimoAvvio: Codable, Hashable {
    struct Domanda: Codable, Hashable, Identifiable {
        let id: String
        let testo: String
        let forma: String
        let obbligatoria: Bool

        let predefinito: String?
        let chiavi: Int

        var stato: String? = nil
        var mancano: Int? = nil
    }

    struct FilePiano: Codable, Hashable {
        let file: String
        let esiste: Bool
        let nuove: [String]
        let uguali: [String]
        let diverse: [String]
        let sostituite: [String]
        let da_scrivere: Bool
    }

    struct Errore: Codable, Hashable {

        let domanda: String
        let frase: String
    }

    let ok: Bool
    var completo: Bool? = nil
    var scrive: Bool? = nil
    var domande: [Domanda]? = nil
    var scritto: Bool? = nil
    var file: [FilePiano]? = nil
    var da_scrivere: Int? = nil
    var diverse: Int? = nil
    var file_scritti: Int? = nil
    var errori: [Errore]? = nil
    var fermo: String? = nil
}


struct RigaCasella: Identifiable, Hashable {
    let id = UUID()
    var nome = ""
    var indirizzo = ""
}


@MainActor @Observable
final class PrimoAvvio {
    static let condiviso = PrimoAvvio()
    static let registro = Logger(subsystem: "local.sbk.secondbrain", category: "primo-avvio")

    var aperto = false

    var stato: RispostaPrimoAvvio?

    var piano: RispostaPrimoAvvio?
    var errori: [String: [String]] = [:]
    var erroriGenerali: [String] = []
    var fermo: String?
    var inCorso = false

    var nonLetto = false

    var rimandato = false

    var testi: [String: String] = [:]
    var righe: [String: [String]] = [:]
    var caselle: [String: [RigaCasella]] = [:]


    func controllaAllAvvio(_ store: Store) async {
        guard !store.modoIstantanea, !rimandato, !aperto else { return }
        await caricaStato(store)
        if let s = stato, s.completo == false, s.scrive == true { aperto = true }
    }


    func apri(_ store: Store) {
        svuota()
        aperto = true
        Store.finestraPrincipale?.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        Task { await caricaStato(store) }
    }

    func svuota() {
        testi = [:]; righe = [:]; caselle = [:]
        piano = nil; errori = [:]; erroriGenerali = []; fermo = nil
    }

    func caricaStato(_ store: Store) async {
        if store.modoIstantanea { return }
        let r = await store.motore.chiedi(["primo-avvio", "stato"], scadenza: 60)
        if let s = try? JSONDecoder().decode(RispostaPrimoAvvio.self, from: r.dati), s.ok {
            stato = s
            nonLetto = false
        } else {
            nonLetto = true
        }
    }


    func cambiato() {
        piano = nil
        fermo = nil
    }




    func nomiBrevi(_ idCaselle: String?) -> [String] {
        guard let id = idCaselle else { return [] }
        let nomi = (caselle[id] ?? []).map { $0.nome.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
        var visti = Set<String>()
        return nomi.filter { visti.insert($0).inserted }
    }



    func risposte() -> [String: Any] {
        var out: [String: Any] = [:]
        for d in stato?.domande ?? [] {
            switch d.forma {
            case "elenco", "elenco-caselle", "elenco-domini":

                let voci = (righe[d.id] ?? []).flatMap { $0.split(separator: ",") }
                    .map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
                if !voci.isEmpty { out[d.id] = voci }
            case "caselle":
                var tabella: [String: String] = [:]
                for casella in caselle[d.id] ?? [] {
                    let n = casella.nome.trimmingCharacters(in: .whitespaces)
                    let a = casella.indirizzo.trimmingCharacters(in: .whitespaces)
                    if n.isEmpty && a.isEmpty { continue }
                    tabella[n] = a
                }
                if !tabella.isEmpty { out[d.id] = tabella }
            default:
                let t = (testi[d.id] ?? "").trimmingCharacters(in: .whitespaces)
                if !t.isEmpty { out[d.id] = t }
            }
        }
        return out
    }




    func chiedi(_ store: Store, gesto: String, sostituisci: Bool = false) async {
        guard !inCorso, !store.modoIstantanea else { return }
        inCorso = true
        defer { inCorso = false }
        errori = [:]; erroriGenerali = []; fermo = nil
        guard let file = scriviRisposte() else {
            fermo = L.l("Le risposte non si sono potute preparare: niente è stato scritto.",
                        "The answers could not be prepared: nothing was written.")
            return
        }
        defer { try? FileManager.default.removeItem(at: file) }
        var argomenti = ["primo-avvio", gesto, "--da", file.path]
        if sostituisci { argomenti.append("--sostituisci") }
        let r = await store.motore.chiedi(argomenti, scadenza: 60)
        guard let esito = try? JSONDecoder().decode(RispostaPrimoAvvio.self, from: r.dati) else {
            fermo = L.l("Il motore non ha risposto: niente è stato scritto.", "The engine did not answer: nothing was written.")
            return
        }
        if let e = esito.errori, !e.isEmpty {
            for x in e {
                if x.domanda.isEmpty { erroriGenerali.append(x.frase) } else { errori[x.domanda, default: []].append(x.frase) }
            }
            piano = nil
            return
        }
        if let f = esito.fermo {
            fermo = f
            piano = nil
            return
        }
        piano = esito
        if esito.scritto == true, let domande = esito.domande {
            stato = RispostaPrimoAvvio(ok: true, completo: esito.completo, scrive: stato?.scrive, domande: domande)
        }
    }


    private func scriviRisposte() -> URL? {
        guard JSONSerialization.isValidJSONObject(risposte()),
              let dati = try? JSONSerialization.data(withJSONObject: risposte()) else { return nil }
        let url = FileManager.default.temporaryDirectory
            .appendingPathComponent("secondbrain-primo-avvio-\(UUID().uuidString).json")
        let fatto = FileManager.default.createFile(atPath: url.path, contents: dati,
                                                   attributes: [.posixPermissions: 0o600])
        return fatto ? url : nil
    }
}



struct FoglioPrimoAvvio: View {
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var chiudi
    private var pa: PrimoAvvio { PrimoAvvio.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.griglia) {
            TitoloFoglio(simbolo: "person.crop.circle.badge.checkmark", tinta: .blue,
                         titolo: L.l("Primo avvio", "First run"),
                         sottotitolo: L.l("Poche domande su di te. Le risposte restano sul tuo computer.",
                                          "A few questions about you. Your answers stay on your computer."))
            if let s = pa.stato, let domande = s.domande {
                if s.scrive == false {
                    soloStato(domande, completo: s.completo == true)
                } else {
                    modulo(domande)
                }
            } else if pa.nonLetto {
                Text(L.l("Le domande non si sono potute leggere dal motore.", "The questions could not be read from the engine."))
                    .foregroundStyle(.secondary)
                HStack { Spacer(); Button(L.l("Chiudi", "Close")) { chiudi() }.keyboardShortcut(.cancelAction) }
            } else {
                ProgressView().frame(maxWidth: .infinity, minHeight: 120)
            }
        }
        .padding(Spazio.sezioni)
        .frame(width: 640)
        .task { if pa.stato == nil { await pa.caricaStato(store) } }
    }



    private func soloStato(_ domande: [RispostaPrimoAvvio.Domanda], completo: Bool) -> some View {
        VStack(alignment: .leading, spacing: Spazio.griglia) {
            Text(L.l("Qui il primo avvio non scrive: le risposte su di te stanno già nei dati dell'app. Vedi solo se ci sono tutte.",
                     "Here the first run does not write: the answers about you are already in the app's data. You only see whether they are all there."))
                .foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
            esitoControllo(completo)
            VStack(alignment: .leading, spacing: 0) {
                ForEach(Array(domande.enumerated()), id: \.element.id) { i, d in
                    if i > 0 { Divider().padding(.leading, 36) }
                    HStack(alignment: .firstTextBaseline, spacing: Spazio.fratelli) {
                        segnoStato(d.stato)
                        Text(d.testo).fixedSize(horizontal: false, vertical: true)
                        Spacer(minLength: Spazio.fratelli)
                        Text(parolaStato(d.stato)).font(Testo.secondario).foregroundStyle(.secondary)
                    }
                    .padding(.horizontal, Spazio.interno).padding(.vertical, 8)
                }
            }
            .padding(.vertical, 4)
            .background(Superficie.incasso, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
            HStack { Spacer(); Button(L.l("Chiudi", "Close")) { chiudi() }.keyboardShortcut(.defaultAction) }
        }
    }

    private func esitoControllo(_ completo: Bool) -> some View {
        Label(completo ? L.l("Ci sono tutte le risposte che servono.", "All the answers needed are there.")
                       : L.l("Mancano delle risposte che servono.", "Some answers that are needed are missing."),
              systemImage: completo ? "checkmark.circle.fill" : "exclamationmark.triangle.fill")
            .foregroundStyle(completo ? Color.green : Color.orange)
            .font(Testo.nome)
    }

    private func segnoStato(_ stato: String?) -> some View {
        let (simbolo, colore): (String, Color) = switch stato {
        case "fatta": ("checkmark.circle.fill", .green)
        case "manca": ("exclamationmark.circle.fill", .orange)
        default: ("circle.dashed", .secondary)
        }
        return Image(systemName: simbolo).foregroundStyle(colore).frame(width: Spazio.colonnaSimbolo)
    }

    private func parolaStato(_ stato: String?) -> String {
        switch stato {
        case "fatta": return L.l("c'è", "there")
        case "manca": return L.l("manca", "missing")
        default: return L.l("non data", "not given")
        }
    }



    private func modulo(_ domande: [RispostaPrimoAvvio.Domanda]) -> some View {
        let idCaselle = domande.first(where: { $0.forma == "caselle" })?.id
        return VStack(alignment: .leading, spacing: Spazio.griglia) {
            if pa.stato?.completo == true && pa.piano?.scritto != true {
                esitoControllo(true)
                Text(L.l("Riscrivi solo quello che vuoi cambiare. «Controlla» dice che cosa è già uguale e che cosa è diverso.",
                         "Write only what you want to change. “Check” says what is already the same and what is different."))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            ForEach(pa.erroriGenerali, id: \.self) { e in
                Label(e, systemImage: "exclamationmark.triangle.fill").foregroundStyle(.red).font(Testo.secondario)
            }
            ScrollViewReader { scorri in
                ScrollView {
                    VStack(alignment: .leading, spacing: Spazio.griglia) {
                        ForEach(domande) { d in campo(d, idCaselle: idCaselle).id(d.id) }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.trailing, Spazio.fratelli)
                }
                .frame(minHeight: 220, maxHeight: 460)

                .onChange(of: pa.errori.keys.sorted()) { _, chiavi in
                    if let prima = domande.first(where: { chiavi.contains($0.id) }) {
                        withAnimation { scorri.scrollTo(prima.id, anchor: .top) }
                    }
                }
            }
            esito
            pulsanti
        }
    }

    private func campo(_ d: RispostaPrimoAvvio.Domanda, idCaselle: String?) -> some View {
        VStack(alignment: .leading, spacing: Spazio.righeTesto + 4) {
            HStack(alignment: .firstTextBaseline, spacing: Spazio.fratelli) {
                Text(d.testo).font(Testo.nome).fixedSize(horizontal: false, vertical: true)

                if d.obbligatoria && d.stato != "fatta" {
                    Text(L.l("serve", "required"))
                        .font(Testo.minimo.weight(.medium))
                        .padding(.horizontal, 6).padding(.vertical, 1)
                        .background(Color.accentColor.opacity(0.15), in: Capsule())
                }
                Spacer(minLength: 0)
                if d.stato == "fatta" {
                    Label(L.l("già scritta, riscrivila solo per cambiarla", "already written, write it only to change it"), systemImage: "checkmark")
                        .font(Testo.minimo).foregroundStyle(.secondary)
                }
            }
            switch d.forma {
            case "testo":
                campoTesto(d)
            case "elenco", "elenco-caselle", "elenco-domini":
                campoElenco(d)
            case "caselle":
                campoCaselle(d)
            case "voce-di-caselle":
                campoScelta(d, nomi: pa.nomiBrevi(idCaselle))
            default:
                campoTesto(d)
                    .onAppear {
                        let frase = L.l("forma sconosciuta \(d.forma) per la domanda \(d.id): campo di testo",
                                        "unknown form \(d.forma) for question \(d.id): text field")
                        PrimoAvvio.registro.warning("\(frase, privacy: .public)")
                    }
            }
            ForEach(pa.errori[d.id] ?? [], id: \.self) { e in
                Label(e, systemImage: "exclamationmark.triangle.fill").foregroundStyle(.red).font(Testo.secondario)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }

    private func legame(_ id: String) -> Binding<String> {
        Binding(get: { pa.testi[id] ?? "" }, set: { pa.testi[id] = $0; pa.cambiato() })
    }

    private func campoTesto(_ d: RispostaPrimoAvvio.Domanda) -> some View {
        TextField(d.predefinito ?? "", text: legame(d.id))
            .textFieldStyle(.roundedBorder)
    }

    private func campoElenco(_ d: RispostaPrimoAvvio.Domanda) -> some View {
        let voci = pa.righe[d.id] ?? [""]
        return VStack(alignment: .leading, spacing: Spazio.fratelli) {
            ForEach(voci.indices, id: \.self) { i in
                HStack(spacing: Spazio.fratelli) {
                    TextField(i == 0 ? (d.predefinito ?? "") : "", text: Binding(
                        get: { (pa.righe[d.id] ?? [""]).indices.contains(i) ? (pa.righe[d.id] ?? [""])[i] : "" },
                        set: { v in
                            var r = pa.righe[d.id] ?? [""]
                            if r.indices.contains(i) { r[i] = v }
                            pa.righe[d.id] = r
                            pa.cambiato()
                        }))
                        .textFieldStyle(.roundedBorder)
                    if voci.count > 1 {
                        Button { togli(d.id, i) } label: { Image(systemName: "minus.circle") }
                            .buttonStyle(.borderless)
                            .help(L.l("Togli questa riga", "Remove this row"))
                    }
                }
            }
            Button {
                pa.righe[d.id] = (pa.righe[d.id] ?? [""]) + [""]
            } label: { Label(L.l("Aggiungi una riga", "Add a row"), systemImage: "plus.circle") }
            .buttonStyle(.borderless)
        }
    }

    private func togli(_ id: String, _ i: Int) {
        var r = pa.righe[id] ?? [""]
        if r.indices.contains(i) { r.remove(at: i) }
        pa.righe[id] = r.isEmpty ? [""] : r
        pa.cambiato()
    }

    private func campoCaselle(_ d: RispostaPrimoAvvio.Domanda) -> some View {
        let righe = pa.caselle[d.id] ?? [RigaCasella()]
        return VStack(alignment: .leading, spacing: Spazio.fratelli) {
            HStack(spacing: Spazio.fratelli) {
                Text(L.l("Nome breve", "Label")).frame(width: 150, alignment: .leading)
                Text(L.l("Indirizzo", "Address"))
            }
            .font(Testo.minimo).foregroundStyle(.secondary)
            ForEach(righe) { r in
                HStack(spacing: Spazio.fratelli) {
                    TextField(L.l("lavoro", "work"), text: casella(d.id, r.id, \.nome))
                        .textFieldStyle(.roundedBorder).frame(width: 150)
                    TextField(L.l("nome@example.com", "name@example.com"), text: casella(d.id, r.id, \.indirizzo))
                        .textFieldStyle(.roundedBorder)
                    if righe.count > 1 {
                        Button {
                            var t = pa.caselle[d.id] ?? []
                            t.removeAll { $0.id == r.id }
                            pa.caselle[d.id] = t.isEmpty ? [RigaCasella()] : t
                            pa.cambiato()
                        } label: { Image(systemName: "minus.circle") }
                            .buttonStyle(.borderless)
                            .help(L.l("Togli questa casella", "Remove this address"))
                    }
                }
            }
            Button {
                pa.caselle[d.id] = (pa.caselle[d.id] ?? [RigaCasella()]) + [RigaCasella()]
            } label: { Label(L.l("Aggiungi una casella", "Add an address"), systemImage: "plus.circle") }
            .buttonStyle(.borderless)
        }
    }

    private func casella(_ id: String, _ riga: UUID, _ campo: WritableKeyPath<RigaCasella, String>) -> Binding<String> {
        Binding(get: { (pa.caselle[id] ?? [RigaCasella()]).first(where: { $0.id == riga })?[keyPath: campo] ?? "" },
                set: { v in
                    var t = pa.caselle[id] ?? [RigaCasella()]
                    if let i = t.firstIndex(where: { $0.id == riga }) { t[i][keyPath: campo] = v }
                    pa.caselle[id] = t
                    pa.cambiato()
                })
    }

    private func campoScelta(_ d: RispostaPrimoAvvio.Domanda, nomi: [String]) -> some View {

        Picker("", selection: legame(d.id)) {
            Text(d.predefinito.map { L.l("Predefinito: \($0)", "Default: \($0)") } ?? L.l("Nessuna", "None")).tag("")
            ForEach(nomi, id: \.self) { Text($0).tag($0) }
        }
        .labelsHidden()
        .pickerStyle(.menu)
        .fixedSize()
        .disabled(nomi.isEmpty)
    }



    @ViewBuilder private var esito: some View {
        if let f = pa.fermo {
            Label(f, systemImage: "xmark.octagon.fill").foregroundStyle(.red).font(Testo.secondario)
                .fixedSize(horizontal: false, vertical: true)
        } else if let p = pa.piano {
            VStack(alignment: .leading, spacing: Spazio.righeTesto + 2) {
                if p.scritto == true {
                    if (p.diverse ?? 0) > 0 {
                        Label(L.l("Salvato. Alcune voci avevano già un altro valore e sono rimaste come erano.",
                                  "Saved. Some entries already had another value and were left as they were."),
                              systemImage: "exclamationmark.triangle.fill").foregroundStyle(.orange)
                    } else if p.completo == true {
                        esitoControllo(true)
                    } else {
                        esitoControllo(false)
                    }
                } else {
                    Text(L.l("Che cosa scriverei", "What would be written")).font(Testo.nome)
                }
                Text(sommario(p)).font(Testo.secondario)
                if (p.diverse ?? 0) > 0 {
                    Text(L.l("Le voci diverse restano come sono: «Sostituisci» le cambia con le risposte di adesso.",
                             "The different entries stay as they are: “Replace” changes them to the answers you gave now."))
                        .font(Testo.secondario).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }

                DisclosureGroup(L.l("Dettagli per ogni file", "Details for each file")) {
                    ScrollView {
                        VStack(alignment: .leading, spacing: Spazio.fratelli) {
                            ForEach(p.file ?? [], id: \.file) { f in rigaPiano(f) }
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .frame(maxHeight: 180)
                }
                .font(Testo.secondario)
            }
            .padding(Spazio.interno)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Superficie.incasso, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
        }
    }


    private func sommario(_ p: RispostaPrimoAvvio) -> String {
        let f = p.file ?? []
        let nuove = f.reduce(0) { $0 + $1.nuove.count }
        let uguali = f.reduce(0) { $0 + $1.uguali.count }
        let diverse = f.reduce(0) { $0 + $1.diverse.count }
        let cambiate = f.reduce(0) { $0 + $1.sostituite.count }
        let scritti = p.scritto == true ? (p.file_scritti ?? 0) : (p.da_scrivere ?? 0)
        var pezzi: [String] = []
        if scritti == 0 {
            pezzi.append(p.scritto == true ? L.l("Nessun file scritto", "No file written") : L.l("Nessun file da scrivere", "No file to write"))
        } else {
            pezzi.append(p.scritto == true ? L.l("\(scritti) file scritti", "\(scritti) files written")
                                           : L.l("\(scritti) file da scrivere", "\(scritti) files to write"))
        }
        if nuove > 0 { pezzi.append(L.l("\(nuove) voci nuove", "\(nuove) new entries")) }
        if cambiate > 0 { pezzi.append(L.l("\(cambiate) cambiate", "\(cambiate) replaced")) }
        if uguali > 0 { pezzi.append(L.l("\(uguali) già uguali", "\(uguali) already the same")) }
        if diverse > 0 { pezzi.append(L.l("\(diverse) diverse", "\(diverse) different")) }
        return pezzi.joined(separator: " · ")
    }

    private func rigaPiano(_ f: RispostaPrimoAvvio.FilePiano) -> some View {
        var pezzi: [String] = []
        if !f.nuove.isEmpty { pezzi.append(L.l("\(f.nuove.count) nuove", "\(f.nuove.count) new")) }
        if !f.sostituite.isEmpty { pezzi.append(L.l("\(f.sostituite.count) cambiate", "\(f.sostituite.count) replaced")) }
        if !f.uguali.isEmpty { pezzi.append(L.l("\(f.uguali.count) già uguali", "\(f.uguali.count) already the same")) }
        if !f.diverse.isEmpty { pezzi.append(L.l("\(f.diverse.count) diverse, lasciate come sono", "\(f.diverse.count) different, left as they are")) }
        let testa = f.esiste ? f.file : L.l("\(f.file) (nuovo)", "\(f.file) (new)")
        return VStack(alignment: .leading, spacing: 1) {
            Text(testa).font(Testo.secondario.monospaced())
            Text(pezzi.joined(separator: " · ")).font(Testo.secondario).foregroundStyle(.secondary)
            if !f.diverse.isEmpty {
                Text(f.diverse.joined(separator: ", ")).font(Testo.minimo.monospaced()).foregroundStyle(.secondary)
            }
        }
    }

    private var pulsanti: some View {
        HStack(spacing: Spazio.fratelli) {
            if pa.inCorso { ProgressView().controlSize(.small) }
            Spacer()
            if pa.piano?.scritto == true && (pa.piano?.diverse ?? 0) == 0 {
                Button(L.l("Chiudi", "Close")) { chiudi() }.keyboardShortcut(.defaultAction)
            } else {
                Button(L.l("Più tardi", "Later")) { pa.rimandato = true; chiudi() }
                    .keyboardShortcut(.cancelAction)
                Button(L.l("Controlla", "Check")) { Task { await pa.chiedi(store, gesto: "a-secco") } }
                    .disabled(pa.inCorso)
                if (pa.piano?.diverse ?? 0) > 0 {
                    Button(L.l("Sostituisci", "Replace")) { Task { await pa.chiedi(store, gesto: "salva", sostituisci: true) } }
                        .disabled(pa.inCorso)
                        .help(L.l("Cambia anche le voci che hanno già un altro valore", "Also change the entries that already hold another value"))
                }
                Button(L.l("Salva", "Save")) { Task { await pa.chiedi(store, gesto: "salva") } }
                    .keyboardShortcut(.defaultAction)
                    .disabled(pa.inCorso)
            }
        }
    }
}





struct SchedaPrimoAvvio: View {
    @Environment(Store.self) private var store
    private var pa: PrimoAvvio { PrimoAvvio.condiviso }

    var body: some View {
        VStack(alignment: .leading, spacing: Spazio.fratelli) {
            TitoloGruppo(titolo: L.l("Primo avvio", "First run"))
            RigaComune(nome: L.l("Le risposte su di te", "The answers about you"),
                       frase: frase) {
                Button(L.l("Rifai il primo avvio", "Redo the first run")) { pa.apri(store) }
                    .buttonStyle(.bordered)
                    .disabled(store.modoIstantanea)
            } sotto: { EmptyView() }
            .scheda(interno: 0)
        }
        .task { if pa.stato == nil { await pa.caricaStato(store) } }
    }

    private var frase: String {
        guard let s = pa.stato else { return "" }
        if s.completo == true { return L.l("Ci sono tutte quelle che servono.", "All the ones needed are there.") }
        return L.l("Ne mancano alcune che servono.", "Some that are needed are missing.")
    }
}






enum BancoPrimoAvvio {
    struct File: Codable {
        let stato: RispostaPrimoAvvio
        let piano: RispostaPrimoAvvio?
        let errori: [RispostaPrimoAvvio.Errore]?
        let testi: [String: String]
        let righe: [String: [String]]
        let caselle: [String: [[String]]]
    }

    @MainActor static func prepara(_ store: Store, dati: String) -> Bool {
        let percorso = store.radice + "/tools/secondbrain/banco/primo-avvio-\(dati).\(L.inglese ? "en" : "it").json"
        guard let d = FileManager.default.contents(atPath: percorso),
              let f = try? JSONDecoder().decode(File.self, from: d) else { return false }
        let pa = PrimoAvvio.condiviso
        pa.svuota()
        pa.stato = f.stato
        pa.piano = f.piano
        for e in f.errori ?? [] {
            if e.domanda.isEmpty { pa.erroriGenerali.append(e.frase) } else { pa.errori[e.domanda, default: []].append(e.frase) }
        }
        pa.testi = f.testi
        pa.righe = f.righe
        pa.caselle = f.caselle.mapValues { $0.map { RigaCasella(nome: $0.first ?? "", indirizzo: $0.dropFirst().first ?? "") } }
        return true
    }
}
