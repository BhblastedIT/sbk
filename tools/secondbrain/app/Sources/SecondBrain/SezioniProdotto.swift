import SwiftUI







enum SezioniProdotto {
    static func schede() -> [SchedaSezione] {
        [



            SchedaSezione(sezione: .progetti,
                          nome: { L.l("Progetti", "Projects") },
                          aiuto: { L.l("I tuoi progetti, a che punto è ognuno e che cosa aspetta te. Il numero dice quanti aspettano una tua risposta.", "Your projects, where each one stands and what is waiting for you. The number says how many are waiting for your answer.") },
                          simbolo: "square.stack.3d.up",
                          tasto: nil,


                          pagina: { _ in AnyView(PaginaProgetti()) },
                          conto: { _, _ in ProgettiDati.condiviso.aspettanoTe },


                          indirizzo: { store, resto, _ in
                              let dati = ProgettiDati.condiviso
                              guard let primo = resto.first, !primo.isEmpty else { return }
                              if let v = VistaProgetti(rawValue: primo) {
                                  dati.intero = nil
                                  dati.vista = v
                              } else {
                                  dati.vista = .avanzamento
                                  dati.intero = nil
                                  dati.apriIntera(primo, store)
                              }
                          }),
            SchedaSezione(sezione: .cose,
                          nome: { L.l("Attività", "Tasks") },


                          aiuto: { L.l("Le task che devi fare tu, quelle che tieni qui nell'app. Il numero dice quante ne hai davanti adesso (⌘T).", "The tasks you have to do, the ones you keep here in the app. The number says how many are in front of you right now (⌘T).") },
                          simbolo: "checklist",
                          tasto: ("t", .command),
                          pagina: { AnyView(PaginaCose(stato: $0)) },


                          conto: { store, _ in BancoOverview.numeri(store)?.cose ?? store.cose?.davanti ?? 0 }),
            SchedaSezione(sezione: .panoramica,
                          nome: { L.l("Panoramica", "Overview") },
                          aiuto: { L.l("Se puoi fidarti dei dati e cosa c'è da sistemare.", "Whether you can trust the data and what needs fixing.") },
                          simbolo: "gauge.with.dots.needle.67percent",
                          tasto: ("1", .command),
                          pagina: { AnyView(Panoramica(stato: $0)) },
                          conto: { store, _ in store.conteggioMotore(.panoramica) }),
            SchedaSezione(sezione: .fonti,
                          nome: { L.l("Fonti", "Sources") },
                          aiuto: { L.l("Da dove arrivano i dati e quanto sono freschi. Il numero dice quante fonti sono da guardare.", "Where the data comes from and how fresh it is. The number says how many sources need a look.") },
                          simbolo: "tray.and.arrow.down.fill",
                          tasto: ("2", .command),
                          pagina: { AnyView(PaginaFonti(stato: $0)) },


                          conto: { store, _ in store.conteggioMotore(.fonti) }),
            SchedaSezione(sezione: .pipeline,
                          nome: { L.l("Pipeline", "Pipeline") },
                          aiuto: { L.l("Tutti gli step, fase per fase, con l'ultima volta di ciascuno. Il numero dice quanti non sono riusciti.", "All the steps, phase by phase, with the last time of each. The number says how many failed.") },
                          simbolo: "point.3.filled.connected.trianglepath.dotted",
                          tasto: ("3", .command),
                          pagina: { AnyView(PaginaPipeline(stato: $0)) },
                          conto: { store, _ in store.conteggioMotore(.pipeline) }),
            SchedaSezione(sezione: .run,
                          nome: { L.l("Run", "Run") },
                          aiuto: { L.l("Quello che gira adesso, con le corsie e il registro, e i run di prima.", "What is running now, with the lanes and the log, and the earlier runs.") },
                          simbolo: "play.circle.fill",
                          tasto: ("4", .command),
                          pagina: { AnyView(PaginaRun(stato: $0)) }),


            SchedaSezione(sezione: .spesa,
                          nome: {
                              ModoSpesa.corrente == .chiave ? L.l("Spesa e chiave API", "Cost and API key")
                                  : L.l("Stadi coi modelli", "Model steps")
                          },
                          aiuto: {
                              ModoSpesa.corrente == .chiave
                                  ? L.l("La stima degli step a pagamento e se la tua ANTHROPIC_API_KEY è impostata.", "The estimate of the paid steps and whether your ANTHROPIC_API_KEY is set.")
                                  : L.l("Il lavoro che aspetta gli stadi che chiamano il modello e la quota degli abbonamenti che hanno usato.", "The work waiting for the steps that call the model and the subscription quota they used.")
                          },


                          simbolo: "text.magnifyingglass",
                          tasto: ("5", .command),
                          pagina: { AnyView(PaginaSpesa(stato: $0)) }),
            SchedaSezione(sezione: .regole,
                          nome: { L.l("Regole", "Rules") },
                          aiuto: { L.l("Come scarica ogni fonte e cosa fa ogni step, con le tue regole e se il codice le rispetta.", "How each source downloads and what each step does, with your rules and whether the code respects them.") },
                          simbolo: "book.closed.fill",
                          tasto: ("6", .command),
                          pagina: { AnyView(PaginaRegole(stato: $0)) }),
            SchedaSezione(sezione: .strumenti,
                          nome: { L.l("Stato del Mac", "Mac status") },
                          aiuto: { L.l("La memoria, il disco e cosa parte da solo sul Mac.", "The Mac's memory, the disk and what starts on its own.") },
                          simbolo: "desktopcomputer",
                          tasto: ("7", .command),
                          pagina: { AnyView(PaginaStrumenti(stato: $0)) }),
            SchedaSezione(sezione: .posta,
                          nome: { L.l("Posta", "Mail") },
                          aiuto: { L.l("Le regole delle tue caselle di posta, chi resta in Principale e chi va in un'etichetta. Da qui sposti un mittente e porti le regole su Gmail.", "The rules of your mailboxes, who stays in Primary and who goes to a label. From here you move a sender and carry the rules over to Gmail.") },
                          simbolo: "envelope.fill",
                          tasto: ("8", .command),
                          pagina: { AnyView(PaginaPosta(stato: $0)) }),
            SchedaSezione(sezione: .firme,
                          nome: { L.l("Da firmare", "To sign") },
                          aiuto: { L.l("I contratti che aspettano la tua firma, anche se la mail l'hai archiviata. Si aprono da qui.", "The contracts waiting for your signature, even if you archived the email. They open from here.") },
                          simbolo: "signature",
                          tasto: ("9", .command),
                          pagina: { AnyView(PaginaFirme(stato: $0)) }),
            SchedaSezione(sezione: .pagine,
                          nome: { L.l("Pagine", "Pages") },
                          aiuto: { L.l("Le pagine che ti ho preparato, con l'account che serve per aprirle online. Qui dentro si leggono senza accesso (⇧⌘P).", "The pages I prepared for you, with the account needed to open them online. In here they are read without sign-in (⇧⌘P).") },
                          simbolo: "books.vertical.fill",
                          tasto: ("p", [.command, .shift]),
                          pagina: { AnyView(PaginaPagine(stato: $0)) }),
            SchedaSezione(sezione: .inspiration,
                          nome: { L.l("Inspiration", "Inspiration") },
                          aiuto: { L.l("Le cose che salvi perché ti ispirano, reel, post e siti, in una bacheca. Si aprono qui, col video quando c'è (⌘0).", "The things you save because they inspire you, reels, posts and sites, on a board. They open here, with the video when there is one (⌘0).") },
                          simbolo: "sparkles",
                          tasto: ("0", .command),
                          pagina: { AnyView(PaginaInspiration(stato: $0)) },
                          conto: { store, s in
                              guard s != nil else { return 0 }


                              if let n = BancoOverview.numeri(store)?.inspiration { return n }


                              return store.inspiration?.aspettanoInBarra ?? 0
                          }),
            SchedaSezione(sezione: .plaud,



                          nome: { L.l("Audio", "Audio") },

                          aiuto: { L.l("Le tue registrazioni, le call, le riunioni e i memo, da Plaud e dagli altri strumenti, con chi parla in ognuna. Il numero dice quante domande ti aspettano.", "Your recordings, calls, meetings and memos, from Plaud and the other tools, with who speaks in each one. The number says how many questions are waiting for you.") },
                          simbolo: "waveform",

                          pagina: { AnyView(PaginaRegistrazioni(stato: $0)) },
                          conto: { store, s in
                              guard s != nil else { return 0 }


                              if let n = BancoOverview.numeri(store)?.domande { return n }

                              return ZonaRegistrazioni.domandeInBarra
                          }),
            SchedaSezione(sezione: .dati,
                          nome: { L.l("Dati", "Data") },
                          aiuto: { L.l("Il motore dei dati in un posto solo. Fiducia, fonti, pipeline, run, regole e stadi coi modelli, ognuno nel suo foglietto. Il numero dice quante cose ci sono da guardare (⌘1).", "The data engine in one place. Trust, sources, pipeline, run, rules and model steps, each in its own sheet. The number says how many things need a look (⌘1).") },
                          simbolo: "cylinder.split.1x2.fill",

                          tasto: nil,
                          pagina: { AnyView(PaginaDati(stato: $0)) },

                          conto: { store, _ in store.conteggioDati }),
            SchedaSezione(sezione: .generale,
                          nome: { "Overview" },

                          aiuto: { L.l("Che cosa ti chiede attenzione in tutta \(NomeApp.sigla()), e come sta ogni parte.", "What needs your attention across \(NomeApp.sigla()), and how each part is doing.") },
                          simbolo: "rectangle.3.group",


                          tasto: nil,

                          pagina: { AnyView(PaginaGenerale(stato: $0)) },

                          conto: { store, s in s.flatMap { store.contoOverview($0) } ?? 0 }),
        ]
    }
}

extension Inspiration {




    var aspettanoInBarra: Int {
        aspettano_te_nuovi ?? aspettano_te ?? fasi?.first { $0.id == "tutti" }?.aspettano_te ?? 0
    }
}
