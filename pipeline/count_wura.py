#!/usr/bin/env python3
"""Word counts from a WURA document file (get_wura.py; Apache-2.0) in the Leipzig "-words.txt" format (rank, word,
count), for languages.py `leipzig_extra` as "<code>_wura" (7 Dec 2026).

WURA documents have no per-line language labels or machine-translation scores (unlike HPLT), so:
  * a document whose address was already counted from HPLT is skipped (url list made with --hplt-urls), and so is an
    exact repeat of a document already counted (same text);
  * documents from translation farms are skipped (site address starting with the language code, WURA_CODES; and
    the sites in _hplt/farms.tsv);
  * documents from jw.org and other religious publishers, spam documents (three or more adult, pill, gambling or
    forex-trading words), sites named in WURA_DROP_HOSTS, and documents in another language (Tigrinya in the Amharic file)
    are skipped;
  * text lines of fewer than MIN_LINE words are left out (menus, captions);
  * a line is left out when half or more of its words of 3+ letters are common English or French words (Zipf >= 3 in
    Mimsy's English and French lists, and not nearly as common in the language's own list);
  * words found on fewer than MIN_SITES different web sites are left out at the end, as in count_hplt.py
    (WURA_MIN_SITES; 2 was used, because the news part comes from a handful of sites).
Capitalisation is kept, so the loader can treat capitalised-only forms as names.

Resumable, because the PC shell allows about three minutes per command:
    python3 count_wura.py --hplt-urls _hplt/swh_Latn ~/wura/swa.urls        # once per language (optional)
    python3 count_wura.py _wura/swa.jsonl swa swahili-sw [~/wura/swa.urls]  # repeat until it reports done
    python3 count_wura.py --merge swa _leipzig/swa_wura-words.txt
"""
import sys, os, re, json, time, gzip, pickle, glob, hashlib, collections, subprocess

D = os.path.expanduser("~/wura"); os.makedirs(D, exist_ok=True)
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIN_LINE, MIN_SITES, LIMIT = 5, int(os.environ.get("WURA_MIN_SITES", 3)), float(os.environ.get("WURA_LIMIT", 150))
NORM = re.compile(r"^(?:www\d?|m|mobile|amp)\.")


def host_of(u):
    return NORM.sub("", u.split("/")[2].lower()) if u.count("/") >= 2 else ""


def url_key(u):
    return re.sub(r"^https?://(?:www\d?\.)?", "", u.strip().lower()).rstrip("/")


if sys.argv[1] == "--hplt-urls":        # addresses of the HPLT pages already counted for this language
    folder, out = sys.argv[2], sys.argv[3]; n = 0
    with open(out, "w", encoding="utf-8") as f:
        for z in sorted(glob.glob(os.path.join(folder, "*.jsonl.zst"))):
            p = subprocess.Popen(["zstd", "-dcq", z], stdout=subprocess.PIPE)
            for line in p.stdout:
                m = re.search(rb'"u"\s*:\s*"([^"]*)"', line)
                if m: f.write(url_key(m.group(1).decode("utf-8", "replace")) + "\n"); n += 1
            p.wait()
    print(n, "addresses"); sys.exit()

if sys.argv[1] == "--merge":
    tag, out = sys.argv[2], sys.argv[3]
    c = collections.Counter(); sites = {}; stats = collections.Counter()
    for p in sorted(glob.glob(f"{D}/{tag}.part*.pkl")):
        pc, ps, pst = pickle.load(open(p, "rb"))
        c.update(pc); stats.update(pst)
        for w, hs in ps.items():
            t = sites.get(w, ())
            if len(t) < MIN_SITES: sites[w] = tuple(sorted(set(t) | set(hs)))[:MIN_SITES]
    few = [w for w in c if len(sites.get(w, ())) < MIN_SITES]
    stats["types_on_too_few_sites"] = len(few); stats["words_on_too_few_sites"] = sum(c[w] for w in few)
    for w in few: del c[w]
    with open(out, "w", encoding="utf-8") as f:
        for i, (w, n) in enumerate(c.most_common(), 1): f.write(f"{i}\t{w}\t{n}\n")
    stats["types"] = len(c); stats["words_counted"] = sum(c.values())
    json.dump(dict(stats), open(out + ".stats.json", "w"), indent=1); print(json.dumps(dict(stats))); sys.exit()

src, tag, lang = sys.argv[1], sys.argv[2], sys.argv[3]
hplt_urls = sys.argv[4] if len(sys.argv) > 4 else None
stp = f"{D}/{tag}.state.json"
st = json.load(open(stp)) if os.path.exists(stp) else {"offset": 0, "part": 0, "done": False}
if st["done"]: print("already done", json.dumps(st)); sys.exit()


def zipfs(code):
    p = os.path.join(HERE, "app", "data", code, "lexicon.tsv.gz")
    out = {}
    if os.path.exists(p):
        with gzip.open(p, "rt", encoding="utf-8") as f:
            next(f)
            for l in f:
                w, z = l.split("\t")[:2]
                if len(w) >= 3: out[w] = float(z)
    return out


# A word counts as foreign when it is common in English or French (Zipf >= 3) and not at least as common in the
# language's own list less one Zipf step (web lists of African languages contain many English words themselves).
own = zipfs(lang); FOREIGN = set()
for code in ("english-en", "french-fr"):
    for w, z in zipfs(code).items():
        if z >= 3 and own.get(w, 0) < z - 1: FOREIGN.add(w)
# Translation farms, as in count_hplt.py: sites whose address starts with the language code (WURA_CODES=sw,swa;
# Wikimedia exempt) and the sites in _hplt/farms.tsv (hplt_farms.py).
CODES = [c for c in os.environ.get("WURA_CODES", "").split(",") if c]
farm = re.compile(r"^(?:%s)\." % "|".join(map(re.escape, CODES))) if CODES else None
WIKI = ("wikipedia.org", "wikisource.org", "wiktionary.org", "wikibooks.org", "wikiquote.org", "wikimedia.org")
# Religious publisher present in most files (Mimsy does not use religious-heavy text), and spam: a document with three or
# more of the words below (adult, pills, gambling) is skipped; so is a site whose address contains one.
DROP_HOST = re.compile(r"(?:^|\.)jw\.org$|vatican|tewahdo")
# Further sites to leave out for one language (WURA_DROP_HOSTS, a regular expression on the site address). Used 7 Dec 2026:
#   afr  "\.info$"                   (hundreds of machine-made .info spam sites: forex, pills, dating)
#   mlg  "wikipedia|wiktionary"      (bot-written stubs on asteroids and communes; a dictionary of other languages' words)
XHOST = re.compile(os.environ["WURA_DROP_HOSTS"]) if os.environ.get("WURA_DROP_HOSTS") else None
# Another language inside the file: a document is skipped when the other language's commonest words outnumber the
# language's own (WURA's "amh" file holds about 8% Tigrinya: Eritrean news, VOA Tigrigna).
OTHER = {"amh": (set("ነው ላይ እና ወደ ውስጥ ጋር ነበር ደግሞ አንድ ይህ እንደ ብቻ ናቸው ሲሆን ወይም በኋላ ሁሉ በዚህ".split()),
                 set("ኣብ ናይ እዩ ካብ እቲ ከም ድማ ምስ ናብ ዘሎ ነቲ ከኣ ኣሎ ኢዩ እቶም ኣብቲ እዮም ኣብዚ ነዚ ድሕሪ".split()))}
SPAM = re.compile(r"\b(?:milf|bbw|shemale|porno?|xxx|tits|hentai|viagra|cialis|casino|escorts?|sexcam|webcam|dating|blowjob|anal|forex|bitcoin|binêre|binere|trading|garcinia|phen375)\b", re.I)
SPAM_HOST = re.compile(r"milf|porn|xxx|sex|dating|casino|escort|videochat|webcam|viagra|cialis|pharma")
fp = os.path.join(HERE, "_hplt", "farms.tsv")
FARMS = {l.split("\t")[0].strip() for l in open(fp, encoding="utf-8")} if os.path.exists(fp) else set()
seen_urls = set(l.strip() for l in open(hplt_urls, encoding="utf-8")) if hplt_urls else set()
hp = f"{D}/{tag}.hashes.pkl"
hashes = pickle.load(open(hp, "rb")) if os.path.exists(hp) else set()
WORD = re.compile("[^\\W\\d_](?:[^\\W\\d_]|[\u0300-\u036f\u064b-\u065f\u0670\u135d-\u135f]|['\u2019](?=[^\\W\\d_]))*")
cnt = collections.Counter(); sites = {}; s = collections.Counter(); t0 = time.time()
with open(src, "rb") as f:
    f.seek(st["offset"])
    while True:
        line = f.readline()
        if not line: st["done"] = True; break
        try: d = json.loads(line)
        except Exception: s["bad_lines"] += 1; continue
        s["documents"] += 1
        u = d.get("url") or ""; host = host_of(u)
        text = "\n".join(x for x in (d.get("headline"), d.get("content")) if x)
        if (farm and farm.match(host) and not host.endswith(WIKI)) or host in FARMS:
            s["documents_farm"] += 1; continue
        if DROP_HOST.search(host): s["documents_religious_site"] += 1; continue
        if XHOST and XHOST.search(host): s["documents_dropped_site"] += 1; continue
        if tag in OTHER:
            toks = text.split(); own_n = sum(x in OTHER[tag][0] for x in toks); oth_n = sum(x in OTHER[tag][1] for x in toks)
            if oth_n > own_n: s["documents_other_language"] += 1; continue
        if SPAM_HOST.search(host) or len(SPAM.findall(text)) >= 3: s["documents_spam"] += 1; continue
        if u and url_key(u) in seen_urls: s["documents_in_hplt"] += 1; continue
        h = hashlib.md5(text.encode("utf-8")).digest()[:8]
        if h in hashes: s["documents_repeated"] += 1; continue
        hashes.add(h)
        words = []
        for ln in text.split("\n"):
            ws = WORD.findall(ln)
            if len(ws) < MIN_LINE: s["words_short_lines"] += len(ws); continue
            long_ = [w.lower() for w in ws if len(w) >= 3]
            if long_ and sum(w in FOREIGN for w in long_) * 2 >= len(long_): s["words_foreign_lines"] += len(ws); continue
            words.extend(w.replace("’", "'") for w in ws)
        s["documents_kept"] += 1; s["words"] += len(words); cnt.update(words)
        for w in set(words):
            t = sites.get(w, ())
            if len(t) < MIN_SITES and host not in t: sites[w] = t + (host,)
        if time.time() - t0 > LIMIT: break
    st["offset"] = f.tell()
pickle.dump((cnt, sites, s), open(f"{D}/{tag}.part{st['part']:04d}.pkl", "wb")); st["part"] += 1
pickle.dump(hashes, open(hp, "wb"))
for k, v in s.items(): st[k] = st.get(k, 0) + v
json.dump(st, open(stp, "w")); print(json.dumps(st), round(time.time() - t0), "s")
