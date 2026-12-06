# Changelog

All notable changes to SBK are listed here. After you pull a new version, rebuild
and reinstall the SecondBrain app so you are running the new code. Your own data
and settings are kept.

## 0.3.1 — 2026-12-06

A security release: dependency updates and the code changes they need. No new
features.

- On 2026-12-06 GitHub listed 219 open security advisories against the two lockfiles
  (209 in `uv.lock`, 10 in `dashboard/package-lock.json`). Every locked package is now
  outside all of them, and the same day a check of every package in both lockfiles
  against the OSV advisory database found no known advisory left.
- In `uv.lock` 42 packages moved up, 17 were added and 18 removed (15 of the removed
  ones are PyTorch's CUDA 12 packages, replaced by CUDA 13 ones). No package moved
  down. In `dashboard/package-lock.json` five packages used only to rebuild the
  dashboard CSS moved up within their ranges; the rebuilt CSS is the same file.
- Dashboard: with the dashboard login turned on, a request with a crafted `Host`
  header could reach the pages without the password, also through the real server.
  It now gets 401.
- The chat page now loads DOMPurify 3.5.1 instead of 3.2.4. DOMPurify is the library
  that cleans the HTML of each chat answer before the page shows it; 3.2.4 has
  published advisories.

### What may change for you
- Search reranking scores are slightly different: the reranker now receives the
  question and the text as a pair built the way the model itself declares it.
  Measured on two sample queries, the right text stayed first with a slightly higher
  score, and only two unrelated texts with almost equal scores swapped places.
- Your search index stays valid and does not need rebuilding. On an Apple Silicon
  Mac the vectors are identical with the default model (Qwen3 on MLX) and with
  bge-m3 and MiniLM on the CPU, and differ by less than 0.00001 in cosine on the
  Apple GPU.
- Entity extraction (GLiNER) finds the same entities, with the same scores as SBK
  stores them.
- A script of your own that calls the dashboard API with a JSON body but without a
  `Content-Type: application/json` header now gets 422. The dashboard's own pages
  always send that header.
- In form posts a raw `;` no longer separates fields (an encoded `%3B`, which
  browsers send, works as before). In file uploads the `filename*` parameter is
  ignored and the plain `filename` is used.
- URL-encoded form fields now have a size limit: 8 MB per field on the two search
  result forms, 1 MB on the others. A larger field gets 400.
- Gmail attachment download: when one attachment's response cannot be read (the new
  httplib2 stops a compressed response that inflates too much), that attachment is
  marked as an error and the run goes on with the others. Without this change it
  would have stopped the whole run, at every run. Refused credentials still stop the
  run at once.

### Linux with an NVIDIA GPU
- PyTorch is now 2.13, which on Linux comes with CUDA 13. PyTorch's release notes
  say that a system with only CUDA 12.x drivers may get errors, and that CUDA 13
  supports only Turing (SM 7.5) and newer GPUs, so Maxwell, Pascal and Volta GPUs
  are no longer supported.
- On Linux ARM the CUDA packages are now installed too. On a Mac there is no CUDA,
  so none of this applies.
- If your GPU is not supported, you can build the index on the CPU by adding
  `--device cpu` to `tools/cross-source/xs-l3-index.py`. Search has no such option:
  it uses the GPU whenever PyTorch reports one.

### How to update your copy
1. `git pull` this repository.
2. Run any command with `uv run`, for example
   `uv run python tools/sbk_cli.py --help`. The first `uv run` installs the new
   package versions by itself, so you do not need `uv sync`. Do it before you open
   the macOS app: the app starts the engine with `.venv/bin/python` and does not
   update packages itself.
3. Restart the dashboard and the app if they are running. You do not need to
   rebuild the app: its code did not change.

To go back to 0.3.0, check out commit `50a112b` and run any `uv run` command: your
environment returns to the previous packages, and to their advisories. Run
`git switch main` before you pull again.

## 0.3.0 — 2026-12-04

Your own personal folder, outside the repo.

- SBK now reads your settings from `~/.sbk-data/personal/data/sbk.config.json`. If you
  configured SBK before this, nothing moves: your old `sbk.config.json` (in the data
  root or at the repo root) is still read as a fallback, in that order.
- You can drop your own engine commands and on-screen words into
  `~/.sbk-data/personal/features/` (`sb_comandi_<name>.py`, `sb_parole_<name>.py`); the
  engine finds them at start, and an update never touches that folder.
- See **Your personal folder** in `docs/GETTING-STARTED.md`.

### How to update your copy
1. `git pull` this repository.
2. Move your settings to `~/.sbk-data/personal/data/sbk.config.json` when convenient
   (optional; the old location keeps working).
3. Rebuild and reinstall the SecondBrain app and restart it.

## 0.2.0 — 2026-11-28

Navigation and Settings overhaul of the SecondBrain app.

- New **Data** section that groups the six data-engine pages (Overview, Sources,
  Pipeline, Run, Rules, Cost and API key) into tabs, so the sidebar is shorter.
  The pages themselves are unchanged.
- A single **Settings** window with six tabs (General, with a Language picker,
  Alerts, Tasks, Inspiration, Permissions, Advanced). Open it with the system
  Settings shortcut or from the button at the bottom of the sidebar.
- **Tools** is now **Mac status**, monitoring only (memory, disk, automations);
  the preferences that used to live there moved into Settings.
- Keyboard shortcuts are now bound to the section, not to its position, so
  reordering the sidebar no longer moves them.

### How to update your copy
1. `git pull` this repository.
2. Rebuild and reinstall the SecondBrain app (see the app build notes under
   `tools/secondbrain/app`).
3. Restart the app. It picks up the new navigation and Settings on next launch.

## 0.1.0 — 2026-11-25

First open-source release.
