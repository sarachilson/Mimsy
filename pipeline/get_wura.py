#!/usr/bin/env python3
"""Download WURA document files (Oladipo et al. 2023; huggingface.co/datasets/castorini/wura; Apache-2.0) for the
African languages where WURA adds a useful amount of text to what Mimsy already has (7 Dec 2026).

WURA was made by checking the mC4 web crawl by hand for 16 African languages and adding pages from verified news
sites. Each file has one document per line: {"headline", "content", "category", "url"}. count_wura.py turns a file into
a word list.

Usage (on your own computer, Python 3.8+, no extra packages), from the Pseudowords folder:
    python pipeline\\get_wura.py              # all languages below, smallest first
    python pipeline\\get_wura.py swa som orm  # chosen languages
Files go to _wura/<code>.jsonl. A stopped download continues where it stopped when the script is run again.
"""
import os, sys, time, urllib.request, urllib.error

BASE = "https://huggingface.co/datasets/castorini/wura/resolve/main/documents-v1.0/train/"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_wura")
UA = {"User-Agent": "Mozilla/5.0 (Mimsy pseudoword generator; mimsy.pseudowords@gmail.com)"}
# code: size in bytes as listed on Hugging Face (approximate), Mimsy language
LANGS = {
    "orm": (52.4e6, "Oromo"), "xho": (116e6, "Xhosa"), "ibo": (197e6, "Igbo"), "sna": (229e6, "Shona"),
    "nya": (264e6, "Chichewa"), "zul": (283e6, "Zulu"), "mlg": (572e6, "Malagasy"), "arz": (677e6, "Egyptian Arabic"),
    "hau": (925e6, "Hausa"), "amh": (1.12e9, "Amharic"), "som": (2.21e9, "Somali"), "swa": (3.42e9, "Swahili"),
    "afr": (4.61e9, "Afrikaans"),
}


def fetch(code):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, code + ".jsonl"); part = path + ".part"
    if os.path.exists(path):
        print(f"{code}: already downloaded"); return
    for attempt in range(20):
        have = os.path.getsize(part) if os.path.exists(part) else 0
        req = urllib.request.Request(BASE + code + ".jsonl", headers=dict(UA, **({"Range": f"bytes={have}-"} if have else {})))
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                if have and r.status != 206: have = 0          # server ignored the range: start again
                total = have + int(r.headers.get("Content-Length") or 0)
                with open(part, "ab" if have else "wb") as f:
                    t0 = time.time(); got = have
                    while True:
                        b = r.read(1 << 20)
                        if not b: break
                        f.write(b); got += len(b)
                        if time.time() - t0 > 2:
                            print(f"\r{code}: {got / 1e6:,.0f} of {total / 1e6:,.0f} MB", end="", flush=True); t0 = time.time()
            if total and os.path.getsize(part) < total: raise IOError("connection closed early")
            os.replace(part, path); print(f"\r{code}: done, {os.path.getsize(path) / 1e6:,.0f} MB" + " " * 20); return
        except (urllib.error.URLError, IOError, TimeoutError) as e:
            if isinstance(e, urllib.error.HTTPError) and e.code == 416:   # already complete
                os.replace(part, path); print(f"\r{code}: done"); return
            print(f"\n{code}: {e}; trying again in 10 s"); time.sleep(10)
    print(f"{code}: gave up after 20 attempts; run the script again later")


if __name__ == "__main__":
    want = sys.argv[1:] or sorted(LANGS, key=lambda k: LANGS[k][0])
    bad = [c for c in want if c not in LANGS]
    if bad: sys.exit("unknown code(s): " + " ".join(bad) + "; choose from " + " ".join(LANGS))
    print(f"Downloading {len(want)} file(s), about {sum(LANGS[c][0] for c in want) / 1e9:.1f} GB, to {OUT}")
    for c in want: fetch(c)
