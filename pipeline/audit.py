#!/usr/bin/env python3
"""Consistency audit of the built data (app/data): run after any rebuild, before publishing.

    python3 pipeline/audit.py                 # every language, quick checks
    python3 pipeline/audit.py --metrics 10    # also recompute the distance measures for 10 items per language
    python3 pipeline/audit.py swahili-sw english-en

For each language it checks that
  * the manifest's counts equal what is in the files (reference words, real-word removals, corpus size = sum of sources);
  * no bank item is a reference word, a rarer corpus form or a duplicate, and all items use only the language's letters;
  * lexicon bands agree with the Zipf values, Zipf values are in a plausible range and sorted;
  * (--metrics) nearest word / distance / OLD20 / Coltheart's N / high-frequency neighbours in bank.tsv.gz equal an
    independent recomputation (plain Levenshtein distance over the stored symbols, numpy);
  * languages.json agrees with the manifests.
Problems are printed one per line ("language: problem"); the last line gives the totals. Exit status 1 if any.
"""
import sys, os, gzip, json, random, argparse
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def rows(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        head = f.readline().rstrip("\n").split("\t")
        return head, [l.rstrip("\n").split("\t") for l in f if l.strip("\n")]


def lev_all(q, mat, lens):
    """Levenshtein distance from q (sequence of ints) to every row of mat (padded int matrix, true lengths in lens)."""
    n, width = mat.shape
    prev = np.tile(np.arange(width + 1, dtype=np.int16), (n, 1))
    for i, ch in enumerate(q, 1):
        cur = np.empty_like(prev); cur[:, 0] = i
        sub = prev[:, :-1] + (mat != ch)
        for j in range(1, width + 1):
            cur[:, j] = np.minimum(np.minimum(prev[:, j] + 1, cur[:, j - 1] + 1), sub[:, j - 1])
        prev = cur
    return prev[np.arange(n), lens]


def audit(lang, data, n_metrics, index):
    d = os.path.join(data, lang); bad = []
    say = bad.append
    m = json.load(open(os.path.join(d, "manifest.json"), encoding="utf-8"))
    lh, lex = rows(os.path.join(d, "lexicon.tsv.gz")); bh, bank = rows(os.path.join(d, "bank.tsv.gz"))
    li = {h: i for i, h in enumerate(lh)}; bi = {h: i for i, h in enumerate(bh)}
    words = [r[0] for r in lex]; zipf = np.array([float(r[li["zipf"]]) for r in lex]); wset = set(words)
    c = m["counts"]
    # --- counts and sources
    if c["reference_words"] != len(lex): say(f"manifest says {c['reference_words']} reference words, lexicon has {len(lex)}")
    if len(wset) != len(words): say(f"{len(words) - len(wset)} duplicate reference words")
    st = m.get("source_tokens") or {}
    total = (st.get("films") or 0) + sum((st.get("lists") or {}).values())
    if not total and not m.get("corpus_tokens"): say("no source sizes (source_tokens)")
    ct = m.get("corpus_tokens")     # the corpus the Zipf values come from: the subtitles, the text lists, or both
    if ct and total and not any(abs(ct - x) <= 1 for x in (st.get("films") or 0, sum((st.get("lists") or {}).values()), total)):
        say(f"corpus_tokens {ct} matches neither the subtitle size, the text lists' sum nor the total ({st})")
    e = index.get(lang)
    if e is None: say("not in languages.json")
    else:
        if e["reference_words"] != len(lex): say("languages.json reference_words differs from the lexicon")
        if e["name"] != m["name"]: say("languages.json name differs from the manifest")
    # --- lexicon
    if (np.diff(zipf) > 1e-9).any(): say("lexicon is not sorted by Zipf")
    if zipf.max() > 8.2 or zipf.min() < 0: say(f"Zipf range {zipf.min():.2f}..{zipf.max():.2f}")
    if m.get("bands_enabled") is not False and "band" in li:
        for b in m["bands"]:
            z = zipf[[r[li["band"]] == str(b["id"]) for r in lex]]
            if len(z) and (z.min() < b["zipf_min"] - 1e-6 or (b["zipf_max"] is not None and z.max() >= b["zipf_max"] + 1e-6)):
                say(f"band {b['id']} holds Zipf {z.min():.2f}..{z.max():.2f}, outside {b['zipf_min']}..{b['zipf_max']}")
    # --- bank
    items = [r[0] for r in bank]; iset = set(items)
    if len(iset) != len(items): say(f"{len(items) - len(iset)} duplicate bank items")
    both = iset & wset
    if both: say(f"{len(both)} bank items are reference words, e.g. {sorted(both)[:3]}")
    rp = os.path.join(d, "rare.txt.gz")
    if os.path.exists(rp):
        with gzip.open(rp, "rt", encoding="utf-8") as f: rare = set(f.read().split("\n"))
        r2 = iset & rare
        if r2: say(f"{len(r2)} bank items are rarer corpus forms, e.g. {sorted(r2)[:3]}")
    alpha = set(m["alphabet"]) | set(m.get("letter_classes") or {})
    odd = [w for w in items if not set(w) <= alpha]
    if odd: say(f"{len(odd)} bank items use characters outside the alphabet, e.g. {odd[:3]}")
    lo, hi = (m.get("filters") or {}).get("length", [0, 99])
    L = np.array([int(r[bi["length"]]) for r in bank])
    gap = m.get("script") == "syllables"      # tonal-gap items of one syllable are offered below the stated minimum
    if (L < (1 if gap else lo)).any() or (L > hi).any(): say(f"bank lengths {L.min()}..{L.max()} outside the stated {lo}..{hi}")
    if m.get("length_unit", "letters") == "letters" and m.get("script", "alphabet") == "alphabet":
        wrong = sum(1 for r in bank[:20000] if int(r[bi["length"]]) != len(r[0]))     # every character counts, also ь ъ and apostrophes
        if wrong: say(f"{wrong} of the first 20,000 bank items have a length that is not their number of characters")
    for col in ("logprob_model", "logprob_all"):
        v = np.array([float(r[bi[col]]) for r in bank])
        if (v > 0).any() or not np.isfinite(v).all(): say(f"{col} has positive or non-finite values")
    # --- real-word check
    rf = m.get("realword_filter"); rw = os.path.join(d, "realwords.tsv.gz")
    if rf and not os.path.exists(rw): say("manifest has a real-word check but realwords.tsv.gz is missing")
    if os.path.exists(rw) and not rf: say("realwords.tsv.gz exists but the manifest has no real-word check (the app ignores the file)")
    if rf and os.path.exists(rw):
        _, rr = rows(rw); hit = {r[0] for r in rr if r[1] != "bible-extra"}
        if len(hit & iset) != rf["removed"]: say(f"real-word check: manifest says {rf['removed']} removed, the file removes {len(hit & iset)}")
        if rf.get("bank_items") and rf["bank_items"] != len(items): say(f"real-word check was run on a bank of {rf['bank_items']} items, the bank now has {len(items)} (rerun realwords.py)")
    # --- distance measures, recomputed
    if n_metrics:
        sym = {}; enc = lambda w: [sym.setdefault(ch, len(sym) + 1) for ch in w]
        codes = [enc(w) for w in words]; lens = np.array([len(x) for x in codes]); width = int(lens.max())
        mat = np.zeros((len(codes), width), dtype=np.int32)
        for i, x in enumerate(codes): mat[i, :len(x)] = x
        high = (m.get("metrics") or {}).get("n_high_freq_neighbors", "")
        hz = float(high.split(">=")[1]) if ">=" in high else 4.0
        random.seed(7); mism = 0
        for r in random.sample(bank, min(n_metrics, len(bank))):
            dist = lev_all(enc(r[0]), mat, lens); srt = np.sort(dist)
            old = srt[:20].mean(); n1 = int((dist == 1).sum()); n1h = int(((dist == 1) & (zipf >= hz)).sum())
            near = r[bi["nearest_word"]]; ni = words.index(near) if near in wset else -1
            ok = (int(r[bi["nearest_dist"]]) == srt[0] and abs(float(r[bi["old20"]]) - old) < 0.006 and int(r[bi["coltheart_n"]]) == n1
                  and int(r[bi["n_high_freq_neighbors"]]) == n1h and ni >= 0 and dist[ni] == srt[0] and abs(float(r[bi["nearest_zipf"]]) - zipf[ni]) < 0.0015)
            if not ok:
                mism += 1
                if mism <= 2: say(f"measures differ for {r[0]!r}: file dist/OLD20/N/Nhigh {r[bi['nearest_dist']]}/{r[bi['old20']]}/{r[bi['coltheart_n']]}/{r[bi['n_high_freq_neighbors']]}, recomputed {srt[0]}/{old:.2f}/{n1}/{n1h}; nearest {near!r} at {dist[ni] if ni >= 0 else 'not a reference word'}")
        if mism > 2: say(f"measures differ for {mism} of {n_metrics} sampled items")
    return bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("langs", nargs="*"); ap.add_argument("--data", default=os.path.join(HERE, "..", "app", "data"))
    ap.add_argument("--metrics", type=int, default=0)
    a = ap.parse_args()
    idx = {l["code"]: l for l in json.load(open(os.path.join(a.data, "languages.json"), encoding="utf-8"))["languages"]}
    langs = a.langs or sorted(x for x in os.listdir(a.data) if os.path.exists(os.path.join(a.data, x, "manifest.json")))
    n = 0
    for code in set(idx) - set(langs) if not a.langs else ():
        print(f"{code}: in languages.json but has no data folder"); n += 1
    for lang in langs:
        try: probs = audit(lang, a.data, a.metrics, idx)
        except Exception as e: probs = [f"audit failed: {type(e).__name__}: {e}"]
        for p in probs: print(f"{lang}: {p}", flush=True)
        n += len(probs)
    print(f"{len(langs)} languages checked, {n} problems")
    sys.exit(1 if n else 0)
