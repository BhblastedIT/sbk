# File di prova per `tools/lettura_documenti.py`

Solo i tipi che nessuno strumento del Mac sa scrivere dentro una prova (Excel 97-2003, PowerPoint 97-2003, msg di
Outlook). Gli altri tipi le prove li creano da sole.

Vengono dai dati di prova del progetto Apache POI (licenza Apache-2.0), https://github.com/apache/poi, cartella
`test-data/`, scaricati il 19/10/2026. Nessun dato del titolare.

In `SampleSS.xls` e `basic_test_ppt_file.ppt` i metadati sono cambiati da noi il 24/12/2026: dove c'era il nome di una
persona vera (l'autore, chi ha salvato per ultimo, l'utente del foglio) c'e' `Alex Demo`, dove c'era il nome di una
societa' vera c'e' `Acme`. Contenuto, testo, celle e grandezza dei file sono quelli di Apache POI; le impronte qui sotto
sono dei file cambiati. Nella presentazione anche l'autore e chi ha salvato per ultimo, che erano un nome inventato
del file di partenza, sono `John Doe`, un nome d'esempio che la guardia d'uscita ammette.

| File | Origine | sha256 |
|---|---|---|
| `SampleSS.xls` | `test-data/spreadsheet/SampleSS.xls`, metadati cambiati | 13ce74e725d60498… |
| `basic_test_ppt_file.ppt` | `test-data/slideshow/basic_test_ppt_file.ppt`, metadati cambiati | e214efc684079992… |
| `Password_Protected-hello.ppt` | `test-data/slideshow/Password_Protected-hello.ppt` | 8d0dd9f53317a720… |
| `clusterfuzz-testcase-minimized-POIFuzzer-5429732352851968.ppt` | `test-data/slideshow/`, un caso di fuzzing | 3c7cc047fae52016… |
