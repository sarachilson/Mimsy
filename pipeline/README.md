# pipeline/

What each script is for. Each has its full description at the top of the file. See `../MAINTAINING.md` for the routine.

## Core (run for every rebuild)

| Script | Purpose |
|---|---|
| `rebuild.sh` | One command for the whole routine: build, real-word check, analyser checks, language list, audit. |
| `languages.py` | The settings of every language: alphabet, vowels, sources, rules, cautions, family. |
| `build_bank.py` | Builds a language: reference words, letter models, pseudowords, measures, manifest; `write_index` writes `languages.json`. |
| `neighbors.c` | Fast Levenshtein neighbourhood measures, compiled and called by `build_bank.py`. |
| `indic.py`, `syl.py` | Script rules for abugidas and Ethiopic; syllable-unit languages (Chinese, Cantonese, Japanese). |
| `translit.py` | Rough romanisation, used to find foreign names in scripts without capitals. |
| `realwords.py` | Real-word check with spelling dictionaries, UniMorph and Bible texts. Run after every rebuild. |
| `morphcheck.py` | Real-word check with a morphological analyser (Malayalam, Tamil). Run after `realwords.py`. |
| `morph.py` | Morphology layer for nine Turkic languages (labels, generation, real-form removal); transducers in `_morph/`. |
| `cvguess.py` | Guessed spoken CV pattern for abjads and abugidas. |
| `graphemes.py` | Writes `app/data/graphemes.json` from `graphemes_src.json`. |
| `audit.py` | Checks the built data. Run before publishing. |
| `verify_metrics.py` | Older, simpler check of the distance measures for one language. |

## Getting text (run on a computer with open internet)

| Script | Purpose |
|---|---|
| `get_leipzig.py`, `get_leipzig_extra.py`, `leipzig_inventory.py` | Download or list Leipzig Corpora Collection word lists. |
| `derive_alphabet.py` | Prints the letter inventory of a word list, for a new entry in `languages.py`. |
| `get_hplt.py`, `count_hplt.py`, `hplt_farms.py` | HPLT 3.0 web text: download, count words, list machine-translation sites. |
| `get_wura.py`, `count_wura.py` | WURA (African languages): download, count words. |
| `count_mkd.py` | Kazakh books and news. |
| `count_amharic_news.py`, `parquet_min.py` | Amharic news corpus (with a small Parquet reader). |
| `count_macocu.py` | Maltese web corpus. |
| `count_makhzan.py` | Urdu edited text. |
| `count_awadhi.py`, `count_kmi.py` | Awadhi, Braj and Magahi corpora. |
| `make_pinyin.py`, `make_jyutping.py`, `make_kana.py` | Word lists with readings for Mandarin, Cantonese and Japanese. |
| `build_name_evidence.py` | Names found across languages, used to keep names out of training. |

All `count_*.py` scripts write a word list in the Leipzig format (`rank, word, count`) to `_leipzig/<name>-words.txt`;
`languages.py` then lists `<name>` under `leipzig_extra`.

## One-off patches (kept as a record; not part of the routine)

`patch_cv.py`, `patch_reject.py`, `patch_sound_alike.py`, `patch_trusted_inventory.py`: changes once applied to existing
banks without a rebuild. Each patch is recorded in the manifest of the language it touched (`patches`).

## Data files

`films_files.json` (which FILMS file each language uses), `graphemes_src.json`, `syllables_*.json` (syllable tables),
`realwords_sources.json` (dictionary used per language and its licence, written by `realwords.py`), `_morph/` (compiled analysers).
