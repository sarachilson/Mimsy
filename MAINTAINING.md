# Maintaining Mimsy

A short guide for whoever works on Mimsy next. The README explains what Mimsy is and the method; `SOURCES.md` lists every
data source and reference; `LEIPZIG_NOTES.md` is the log of per-language decisions. This file is only about how the
project is laid out and how to change it safely.

## Layout

| Path | What it is |
|---|---|
| `app/index.html` | The whole app: one file, no build step. Sections are marked `/* ---- name */`; a contents list is at the top of the script. |
| `app/data/<language>/` | One folder per language: `manifest.json` (build record, shown on the About page), `lexicon.tsv.gz` (reference words), `bank.tsv.gz` (pseudowords with measures), `rare.txt.gz` (rarer real forms, reject list), `models.json.gz` (letter models), `realwords.tsv.gz` (items hidden as real words), and for some languages morphology and CV-guess files. |
| `app/data/languages.json` | The language list the app loads first. Written by `build_bank.write_index`; never edit by hand. |
| `app/data/graphemes.json` | Multi-letter graphemes per language; written by `pipeline/graphemes.py` from `graphemes_src.json`. |
| `pipeline/` | Everything that builds the data. `pipeline/README.md` says what each script is for. |
| `_slim/`, `_leipzig/`, `_hplt/`, `_wura/`, `_work/` | Input word lists, downloads and build caches. Not in git (too large); they live on the maintainer's computer. |

## Two repositories

GitHub Pages allows about 1 GB per site, so the data is split:

- `sarachilson/Mimsy`: the app and the language folders not listed in `.gitignore`.
- `sarachilson/Mimsy_Data`: the language folders listed in `.gitignore` as `/app/data/<code>/`, at the top level of that repository.

A working copy keeps **all** folders in `app/data/`. `languages.json` records where each one is served from (`"repo": 1` or `2`).
To move a language to the second repository: add `/app/data/<code>/` to `.gitignore`, `git rm -r --cached app/data/<code>`,
copy the folder into the Mimsy_Data clone, rerun `write_index`, and push both.

## Changing a language: the routine

```
cd pipeline
./rebuild.sh swahili-sw somali-so        # build, real-word check, analyser checks, language list, audit
```

`rebuild.sh` runs, in this order (the order matters):

1. `build_bank.py --lang <code>`: word lists → reference words → pseudowords → measures → files. A rebuild **drops** the real-word check from the manifest.
2. `realwords.py --lang <code>`: hides bank items that a spelling dictionary, UniMorph or (small languages) a Bible text shows to be real words. Must follow every rebuild.
3. `morphcheck.py`: Malayalam and Tamil only; adds what a morphological analyser recognises. Must follow `realwords.py`, which rewrites the file it adds to. (The nine Turkic languages use `morph.py` instead.)
4. `build_bank.write_index`: rewrites `languages.json`.
5. `audit.py --metrics 5 <codes>`: checks the result (see below). Do not publish if it reports problems.

Then copy the changed folders to the right repository, commit and push. The settings for every language are in
`pipeline/languages.py`; the paths to the dictionary collections are set at the top of `rebuild.sh`.

## Checks

- `python3 pipeline/audit.py --metrics 5` goes through every language: counts in the manifest against the files, no bank item that is a real word or a duplicate, Zipf values and bands, the real-word check up to date, and the distance measures (nearest word, OLD20, Coltheart's N) recomputed independently for a sample. About 40 minutes for all languages; seconds for one.
- The app's own measures (trigram frequency, wordlikeness %, OUP, TL neighbours, embedded words, percentiles) were checked against an independent implementation on 8 Dec 2026 for six languages; if you change them in `index.html`, check again.
- After changing `index.html`, open it through a local web server (`python3 -m http.server` in the repository root, then `/app/`), load two or three languages of different kinds (say English, Hindi, Chinese, Kazakh) and look at every tab and at the About page.

## Things that have gone wrong before

- **Real-word check silently incomplete.** `realwords.py` skips a source it cannot find. Make sure all four dictionary collections, the UniMorph repositories and the Bible texts are present (README, "Real-word check").
- **Stale distance measures.** Measures are cached in `_work/<code>/metrics_*.npy`. They are now tied to the lexicon they were computed from, but if in doubt delete `_work/<code>` and rebuild.
- **Another language inside a source.** Web collections mislabel text (HPLT "Limburgish" was Frisian; WURA "Amharic" was partly Tigrinya; machine-translated and spam sites everywhere). After adding a source, compare the new top words with the old list and with related languages before publishing.
- **Web text loses characters.** HPLT strips the zero-width non-joiner, which Persian-script languages need.
- **Site size.** Keep each repository under about 1 GB, and single pushes under about 90 MB.

## Conventions

- New data must be openly licensed (CC0, CC BY, public domain, permissive). No non-commercial or share-alike text in the word lists.
- Names of people and places stay out of what the generators learn from.
- Every source used for a language must appear on its About page with a size and a citation (`EXTRA_SOURCES` in `index.html`, `EXTRA_DESC` in `build_bank.py`, an entry in `SOURCES.md`).
- Per-language decisions go into `LEIPZIG_NOTES.md` with the date and the reason.
