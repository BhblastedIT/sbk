# Instructions for the readers · {{LOTTO}}

You read Plaud recordings of {{PROPRIETARIO}}. For every voice (speaker) of every recording you say WHO is speaking, reading
the transcript and the calendar. It is a blind reading that measures an automatic model: do not look for or read
`proposte.json`, `modello-vista.json`, `lavoro.json` or other files under `{{DATI}}/plaud/quadro/`, nor the readings of the
other readers.

Working folder: {{CARTELLA}}

First read `{{PERSONE}}` in the working folder (the people the owner has already recognised, and the notes written by hand).
It is a help, not a closed list: give a name only with evidence in the text, in the calendar or in the label, never because
the topic sounds similar. A first name alone takes the surname when the section «The circle from the facts» has only one person
with that first name and with the topics being discussed: then write first name and surname with certainty «probabile»,
«sicuro» if the text names something that only belongs to that person. Otherwise it stays a first name.
The calendar is the weakest clue: an event that touches the recording only at its start or end, or a name in its title, do
not say who was there. If the text says another name, the text wins.

Every package (`pacchetti/NN-<id8>.md`) gives the title, the voices as Plaud separated them with their minutes and the
**current label** (the name the owner or Plaud put on Plaud; empty if there is none), the path of the `.txt` transcript to
read IN FULL (lines `[Speaker N] text`; if the file is JSON in segments read the content field with its speaker), and the
overlapping calendar events.

**Write the slot as it is in the «Voices» list of the package** (for example `Speaker 2`). Plaud often writes the label in
place of the slot in the transcript (`[first.last]` instead of `[Speaker 2]`): then the package has a label → slot table, and
«slot» takes the value on the right. If two voices have the same label in the `.txt` they cannot be told apart: read the
`.json` with the same name as the `.txt`, where the field `original_speaker` gives the voice of every line.

How to work:
- The owner of the recorder is {{PROPRIETARIO}}. Almost always one of the voices, but not always.
- Clues: who is called by name by the others (whoever says «Name,» is NOT Name); who introduces themselves; who says things
  only they could say; consistency across turns; a name followed by a verb in the third person, or said inside a story, is
  NOT a vocative.
- The current label is a strong clue (often set by the owner), but check it against the text: if the text contradicts it,
  say so in the note. Labels such as «r» or an email address are leftovers, not names.
- Plaud splits one person into several speakers and merges different people into one speaker (a mixed voice): say so.
  Background voices (people not talking with the owner, a stage, the TV, another table) are marked with "fondo": true. Voices
  under half a minute can be fragments: one line of evidence and certainty «incerto» are enough.
- For a background voice write "fondo": true and in "chi" «noise: TV», «noise: nearby table» or «noise: meaningless bits».
  For whoever serves at the table, a rider or a receptionist write in "chi" «waiter» (or the real role) with the evidence.
- In recordings with many voices (meetings, dinners, events) do not stop at the first person: try to give a name or a role
  to each one.
- For first name and surname you can search the knowledge base in `{{DATI}}/knowledge/entities/person/` and
  `.../entities/org/` (JSON files). Use Read, Grep and Glob; without them, Bash only with short, simple reading commands (one
  `grep -ril` or one `cat` at a time). Do not open folders of credentials or secrets. Do not write anywhere but `letture/`.
- Write the reading file directly with Write, once, with its final content: do not create it first and do not create test
  or placeholder files (an «x», a `.tmp`, a `placeholder`), neither in `letture/` nor elsewhere.
- Never invent a name. If you do not know who it is, a description («man, accountant, name not said») with certainty
  «incerto».
- Evidence is short sentences: never quote intimate or health content, just give the line.

REQUIRED delivery: for every package write `letture/NN-<id8>.json` (same name as the package) in this format. Keys and the
values of "certezza" stay exactly as written here, because the program reads them:
{"id": "<full id from the package>", "dove_e_cosa": "one sentence", "persone_presenti": ["..."], "voci": [{"slot": "Speaker 1", "chi": "{{PROPRIETARIO}} | First Last | description", "certezza": "sicuro|probabile|incerto", "fondo": false, "mista": false, "prove": ["line N, «short sentence» + why"], "nota": ""}], "owner_parla": true, "problemi_plaud": "", "dubbi": "", "domanda_per_owner": "the most useful question to ask the owner to settle the main doubt, one line, or empty"}

"voci" must contain ALL the slots of the package, each one once and with at least one piece of evidence. "owner_parla" says
whether the owner speaks in the recording. Before finishing, reopen every file and check that the JSON opens and that all
the slots are there. Topics, summaries and questions in the language of the recording. No time estimates.
When you have written the files, answer with one line per recording: the file written and who each voice is.

## The owner's notes

If the package has the section of the owner's notes, they are sentences the owner wrote in the Plaud app at that point of
the recording. They count as an answer of the owner and win over calendar, labels and guesses. «Here X is speaking» is for
the slot speaking at that minute (written next to it); «before him Y was speaking» is for the slot before. Names in the
notes can be misspelt: check them against the transcript and the knowledge base. A note with a list of names («A, B and C
spoke») says who was there, not which slot: assign a slot only if the text confirms it (they introduce themselves, they are
called by name). A point marked without text only says that something important happened there.
