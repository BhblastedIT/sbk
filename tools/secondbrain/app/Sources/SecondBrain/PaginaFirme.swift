import SwiftUI










struct PaginaFirme: View {
    let stato: Stato
    @Environment(Store.self) private var store

    @State private var vaiA: String?

    var body: some View {
        PaginaScorrevole(stato: stato, titolo: store.firme?.t("titolo") ?? L.l("Da firmare", "To sign"),
                         sottotitolo: store.firme?.testi["sottotitolo"] ?? "", vaiA: vaiA) {
            if let f = store.firme {
                VerdettoFirme(firme: f)
                if let t = f.tessere, !t.isEmpty {

                    FilaTessere(tessere: t, suggerimento: f.testi["aiuto_tessera"], noteACapo: true) { x in clic(x, firme: f) }
                }
                GruppoContratti(firme: f, titolo: f.t("tocca_a_te"), aiuto: f.t("aiuto_tocca_a_te"),
                                voci: f.tocca_a_te, togli: true, barra: true, gruppo: GruppoFirme.toccaATe)
                    .id(GruppoFirme.toccaATe)
                if !f.da_altri_account.isEmpty {
                    GruppoContratti(firme: f, titolo: f.t("da_altri_account"), aiuto: f.t("aiuto_da_altri_account"),
                                    voci: f.da_altri_account, togli: true, barra: true, gruppo: GruppoFirme.daAltriAccount)
                        .id(GruppoFirme.daAltriAccount)
                }
                if !f.dopo_gli_altri.isEmpty {
                    GruppoContratti(firme: f, titolo: f.t("dopo_gli_altri"), aiuto: f.t("aiuto_dopo_gli_altri"),
                                    voci: f.dopo_gli_altri, togli: false, barra: false, gruppo: GruppoFirme.dopoGliAltri)
                        .id(GruppoFirme.dopoGliAltri)
                }
                if !f.esclusi.isEmpty { GruppoEsclusi(firme: f) }
            } else if let e = store.erroreFirme {
                Text(e).foregroundStyle(.secondary).scheda()
            } else {
                ProgressView().frame(maxWidth: .infinity).scheda()
            }
        }

        .task { if !store.modoIstantanea { await store.caricaFirme() } }
    }



    private func clic(_ x: DatiTessera, firme f: Firme) -> (@MainActor () -> Void)? {
        guard let a = x.azione, a.tipo == "gruppo", GruppoFirme.aVista(a.arg, f) else { return nil }
        let arg = a.arg
        return {

            vaiA = nil
            Task { @MainActor in vaiA = arg }
        }
    }
}


enum GruppoFirme {
    static let toccaATe = "tocca_a_te"
    static let daAltriAccount = "da_altri_account"
    static let dopoGliAltri = "dopo_gli_altri"


    static func aVista(_ id: String, _ f: Firme) -> Bool {
        switch id {
        case toccaATe: true
        case daAltriAccount: !f.da_altri_account.isEmpty
        case dopoGliAltri: !f.dopo_gli_altri.isEmpty
        default: false
        }
    }
}



@MainActor
enum BancoFirme {
    static var esclusiAperti = false
}



struct Firme: Codable, Hashable {
    let ok: Bool
    let verdetto: String
    let da_firmare: Int
    let letto: String
    let tocca_a_te: [ContrattoFirma]
    let da_altri_account: [ContrattoFirma]
    let dopo_gli_altri: [ContrattoFirma]
    let esclusi: [ContrattoEscluso]
    let errori: [String]
    let testi: [String: String]


    let tono: String?
    let tessere: [DatiTessera]?
    let giorni_max: Int?




    func t(_ chiave: String) -> String { testi[chiave] ?? TestiMancanti.manca(chiave) }
}

struct ContrattoFirma: Codable, Hashable, Identifiable {
    let id: String
    let titolo: String
    let da: String
    let tipo: String
    let quando: String
    let frase: String
    let mail: Int
    let link: String?


    let giorni: Int?
    let giorni_frase: String?
    let mail_frase: String?
}

struct ContrattoEscluso: Codable, Hashable, Identifiable {
    let id: String
    let titolo: String
    let frase: String
}





struct VerdettoFirme: View {
    let firme: Firme
    @Environment(Store.self) private var store

    var body: some View {

        let tono = firme.tono ?? (firme.da_firmare == 0 && firme.errori.isEmpty ? Tono.neutro.rawValue : Tono.attenzione.rawValue)
        let righe = [RigaVerdetto(testo: firme.letto)].filter { !$0.testo.isEmpty }
            + firme.errori.map { RigaVerdetto(testo: $0, simbolo: "clock.badge.exclamationmark") }


        VerdettoPagina(frase: firme.verdetto, tono: tono, righe: righe, aiuto: firme.t("aiuto_tocca_a_te")) {
            if store.firmeInLettura {
                ProgressView().controlSize(.small).help(firme.t("aiuto_rileggi"))
            }
            Button(firme.t("rileggi")) { Task { await store.caricaFirme(rileggi: true) } }
                .disabled(store.firmeInLettura || store.gestiSpentiNelBanco)
                .help(firme.t("aiuto_rileggi"))
        }
    }
}




enum MisureFirme {
    static let barraLarga: CGFloat = 120
    static let barraAlta: CGFloat = 8
}

struct GruppoContratti: View {
    let firme: Firme
    let titolo: String
    let aiuto: String
    let voci: [ContrattoFirma]

    let togli: Bool

    let barra: Bool

    var gruppo: String? = nil
    @State private var daTogliere: ContrattoFirma?

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            TitoloGruppo(titolo: titolo, conteggio: conteggio)
                .help(aiuto)
            VStack(spacing: 0) {
                ForEach(Array(voci.enumerated()), id: \.element.id) { i, c in
                    if i > 0 { Separatore().padding(.leading, 52) }
                    riga(c)
                }
                if voci.isEmpty {
                    Text(vuoto).font(Testo.secondario).foregroundStyle(.secondary)
                        .padding(14)
                }
            }
            .scheda(interno: 0)
        }
        .sheet(item: $daTogliere) { c in FoglioNonFirmo(firme: firme, contratto: c) }
    }







    private var conteggio: String {
        let tessera = firme.tessere?.first { $0.azione?.tipo == "gruppo" && $0.azione?.arg == gruppo }
        if let v = tessera?.valore, Int(v) == nil { return "" }
        return "\(voci.count)"
    }

    private var vuoto: String {
        if firme.tono == Tono.errore.rawValue, let f = firme.testi["nessuno_docusign_giu"], !f.isEmpty { return f }
        return firme.t("nessuno")
    }

    private func riga(_ c: ContrattoFirma) -> some View {
        HStack(alignment: .top, spacing: 12) {
            TesseraIcona(simbolo: c.tipo == "dopo" ? "person.2.fill" : "signature",
                         colore: c.tipo == "dopo" ? .gray : .orange, lato: 26)
                .help(aiuto)
            VStack(alignment: .leading, spacing: 2) {
                Text(c.titolo).font(Testo.corpo).fixedSize(horizontal: false, vertical: true)
                Text([c.da, c.frase].filter { !$0.isEmpty }.joined(separator: ". "))
                    .font(Testo.secondario).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
                if barra { barraGiorni(c) }
            }
            Spacer(minLength: Spazio.fratelli)
            if c.mail > 0 {

                Text(c.mail_frase.flatMap { $0.isEmpty ? nil : $0 } ?? "\(c.mail) mail")
                    .font(Testo.cifreInColonna).foregroundStyle(.secondary)
                    .help(firme.t("aiuto_promemoria"))
            }
            if let s = c.link, let url = URL(string: s) {
                Button(firme.t("apri")) { NSWorkspace.shared.open(url) }
                    .help(firme.t("aiuto_apri"))
            } else if c.tipo != "dopo" {

                Text(firme.t("senza_mail")).font(Testo.minimo).foregroundStyle(.secondary)
            }
            if togli {
                Button(firme.t("non_firmo")) { daTogliere = c }
                    .help(firme.t("aiuto_non_firmo"))
            }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 8)
    }






    @ViewBuilder private func barraGiorni(_ c: ContrattoFirma) -> some View {
        if let g = c.giorni, let massimo = firme.giorni_max, massimo >= 0 {
            let parte = massimo > 0 ? min(1, Double(max(0, g)) / Double(massimo)) : 0
            HStack(spacing: Spazio.fratelli) {
                ZStack(alignment: .leading) {
                    Capsule().fill(Superficie.traccia)
                    Capsule().fill(Color.gray)
                        .frame(width: max(2, MisureFirme.barraLarga * parte))
                }
                .frame(width: MisureFirme.barraLarga, height: MisureFirme.barraAlta)
                if let f = c.giorni_frase, !f.isEmpty {
                    Text(f).font(Testo.secondario).foregroundStyle(.secondary).monospacedDigit()
                }
            }
            .padding(.top, Spazio.simboloTesto)
            .accessibilityElement(children: .combine)
        }
    }
}


struct FoglioNonFirmo: View {
    let firme: Firme
    let contratto: ContrattoFirma
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var chiudi
    @State private var perche = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("\(firme.t("foglio_titolo")) \(contratto.titolo)").font(Testo.titoloSezione)
                .fixedSize(horizontal: false, vertical: true)
            TextField(firme.t("foglio_perche"), text: $perche, axis: .vertical)
                .textFieldStyle(.roundedBorder)
                .lineLimit(2...4)
            Text(firme.t("foglio_nota"))
                .font(Testo.secondario).foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
            HStack {
                Spacer()
                Button(firme.t("foglio_annulla"), role: .cancel) { chiudi() }
                    .keyboardShortcut(.cancelAction)
                Button(firme.t("foglio_conferma")) {
                    let c = contratto
                    let p = perche
                    chiudi()
                    Task { await store.escludiFirma(c, perche: p) }
                }
                .buttonStyle(.borderedProminent)
                .disabled(perche.trimmingCharacters(in: .whitespaces).isEmpty)
                .keyboardShortcut(.defaultAction)
            }
        }
        .padding(20)
        .frame(width: 460)
    }
}





struct GruppoEsclusi: View {
    let firme: Firme
    @Environment(Store.self) private var store
    @State private var aperto = BancoFirme.esclusiAperti

    var body: some View {


        ApribileSulTitolo(titolo: "\(titoloEsclusi) (\(firme.esclusi.count))", aperto: $aperto,
                          aiuto: firme.t("aiuto_esclusi")) {
            VStack(spacing: 0) {
                ForEach(Array(firme.esclusi.enumerated()), id: \.element.id) { i, c in
                    if i > 0 { Separatore().padding(.leading, 14) }
                    HStack(alignment: .top, spacing: 12) {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(c.titolo).font(Testo.corpo).fixedSize(horizontal: false, vertical: true)
                            Text(c.frase).font(Testo.secondario).foregroundStyle(.secondary)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                        Spacer(minLength: Spazio.fratelli)
                        Button(firme.t("rimetti")) { Task { await store.riammettiFirma(c.id) } }
                            .disabled(store.gestiSpentiNelBanco)
                            .help(firme.t("aiuto_rimetti"))
                    }
                    .padding(.horizontal, 14)
                    .padding(.vertical, 8)
                }
            }
            .scheda(interno: 0)
            .padding(.top, 10)
        }
    }

    private var titoloEsclusi: String {
        if firme.esclusi.count == 1, let uno = firme.testi["esclusi_1"], !uno.isEmpty { return uno }
        return firme.t("esclusi")
    }
}
