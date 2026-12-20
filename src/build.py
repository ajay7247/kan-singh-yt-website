#!/usr/bin/env python3
"""Static site builder for the Decoding Value review site.

python3 build.py            -> ../site-preview (relative links, opens videos on YouTube)
                               ../site          (clean URLs, plays videos on the page, sitemap)
Set SITE_URL below (or env SITE_URL) to the real domain before deploying ../site.
Optional data files next to this script:
  dates.json     {"VIDEOID": "2025-11-04", ...}  exact upload dates (replace the approximations)
  verdicts.json  {"VIDEOID": {"verdict": "...", "rating": 4.0, "pros": [...], "cons": [...],
                  "specs": {"Battery": "..."}, "buy": [{"label": "Amazon", "url": "..."}]}}
Only creator-written verdicts go in verdicts.json. Review/Product structured data is emitted
only for videos that have one, because Google expects a real rating.
"""
import html, json, os, re, shutil
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SITE_URL = os.environ.get("SITE_URL", "https://www.example.com").rstrip("/")
BASE = re.sub(r"^https?://[^/]+", "", SITE_URL)  # "" at a domain root, "/repo" for a GitHub project site
CHANNEL = "https://www.youtube.com/@DecodingValue"
CHANNEL_ID = "UCI7Fb4VJH6-pCr85Fo3TtUg"
BRAND = "Decoding Value"
TODAY = date(2026, 12, 17)
VIEWS_AS_OF = "Dec 2026"

CATS = {
    "skincare": ("Skincare & grooming", "Face washes, sunscreens, moisturisers, body washes and trimmers.", 268),
    "haircare": ("Hair care", "Hair growth serums, anti-dandruff shampoos, conditioners and styling.", 200),
    "fragrance": ("Perfumes & deodorants", "Budget perfumes, deodorants, roll-ons and attars.", 330),
    "audio": ("Audio & smart speakers", "Earbuds, neckbands, Bluetooth speakers and Echo Dot.", 220),
    "watches": ("Watches & smartwatches", "Analog watches, Casio, Armani Exchange and smartwatches.", 30),
    "tech": ("Phones, tablets & gadgets", "Phones, tablets, power banks and keyboards.", 250),
    "home": ("Home & kitchen", "Bottles, kettles, heaters, CCTV and appliances.", 150),
    "style": ("Bags, eyewear & riding gear", "Sunglasses, bags, helmets, shoes and gifts.", 15),
    "creator": ("Creator gear", "Cameras, mics, tripods and phone stands.", 290),
    "books": ("Books", "Book editions reviewed in Hindi.", 45),
    "advice": ("Buying guides & explainers", "How to choose a laptop, EMI traps and why phone prices rise.", 180),
}
CAT_ORDER = ["skincare", "haircare", "fragrance", "audio", "watches", "tech", "home", "style", "creator", "books", "advice"]

# Brand hubs: name, slug, match (lowercase substring of product)
BRANDS = [
    ("Cetaphil", "cetaphil", "cetaphil"), ("Mintop & Minokem", "minoxidil-serums", "mint|minokem"),
    ("OnePlus", "oneplus", "oneplus"), ("Marshall", "marshall", "marshall"),
    ("Amazon Echo Dot", "echo-dot", "echo dot"), ("Milton", "milton", "milton"),
    ("Man Matters", "man-matters", "man matters"), ("Mamaearth", "mamaearth", "mamaearth"),
    ("Fogg", "fogg", "fogg"), ("Realme", "realme", "realme"), ("Ambrane", "ambrane", "ambrane"),
    ("Casio", "casio", "casio"), ("Himalaya", "himalaya", "himalaya"), ("Beardo", "beardo", "beardo"),
    ("Ramsons", "ramsons", "ramsons"), ("Bella Vita", "bella-vita", "bella vita"),
    ("Sirona", "sirona", "sirona"), ("Portronics", "portronics", "portronics"),
]

GUIDES = [  # planned buying guides: title, slug, intro, matcher on (category, product)
    ("Best budget perfumes and deodorants for men", "budget-perfumes-for-men",
     "Fogg, Denver, Ramsons, Beardo, Nivea and more, all tested on the channel.", lambda v: v["cat"] == "fragrance"),
    ("Best anti-dandruff shampoos", "anti-dandruff-shampoos",
     "Man Matters, Mamaearth, Sebamed, Clinic Plus and Biotique.", lambda v: v["cat"] == "haircare" and re.search(r"dandruff|shampoo|conditioner", v["product"], re.I)),
    ("Best sunscreens for daily use", "sunscreens",
     "The Derma Co, Joy and Serenity, including the banana sun test.", lambda v: "sunscreen" in v["product"].lower()),
    ("Best face washes for oily and acne-prone skin", "face-washes",
     "Cetaphil, Sirona, Himalaya, Truderma, Khadi and the top 5 roundup.", lambda v: re.search(r"face wash|cleanser", v["product"], re.I)),
    ("Best earbuds under ₹3,000", "earbuds-under-3000",
     "OnePlus Nord Buds 3r and 3 Pro, Realme Buds Air 7 and OnePlus Bullets Z2.", lambda v: re.search(r"buds|bullets", v["product"], re.I)),
    ("Hair growth serums: what to know", "hair-growth-serums",
     "Mintop Pro Plus and Minokem N 5%, the channel's most watched topic.", lambda v: re.search(r"mintop|minokem|hair growth", v["product"], re.I)),
]

KIND_SUFFIX = {"Review": "review", "Long-term review": "long-term review", "Unboxing": "unboxing",
               "Unboxing & review": "unboxing and review", "Sound test": "sound test",
               "Comparison": "comparison", "Roundup": "", "Guide": "", "Explainer": ""}
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

esc = lambda s: html.escape(str(s), quote=True)


def slugify(s):
    s = s.lower().replace("&", " and ").replace("₹", "rs ").replace("%", " percent")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return re.sub(r"-+", "-", s)[:70].strip("-")


def fmt_views(n):
    if not n:
        return ""
    return f"{n/1000:.1f}K".replace(".0K", "K") if n >= 1000 else str(n)


def price_text(p):
    if not p:
        return ""
    p = p.strip()
    if p.startswith("under "):
        return "under ₹" + p[6:]
    return "₹" + p.replace(" vs ", " vs ₹")


def iso_dur(d):
    m, s = d.split(":")
    return f"PT{int(m)}M{int(s)}S"


def load_videos():
    rows = []
    for line in open(os.path.join(HERE, "videos.txt"), encoding="utf-8"):
        if not line.strip() or line.startswith("#"):
            continue
        f = line.rstrip("\n").split("|", 10)
        vid, dur, views, mo, cat, product, key, kind, price, covers, yt = f
        rows.append(dict(id=vid, dur=dur, views=int(views) if views else 0, months=int(mo), cat=cat,
                         product=product, key=key, kind=kind, price=price, covers=covers, yt_title=yt))
    # approximate upload dates from YouTube's "N months ago" labels; "1 year ago" group interpolated by order
    exact = {"CsjzMsOJohk": "2025-11-04"}
    p = os.path.join(HERE, "dates.json")
    if os.path.exists(p):
        exact.update(json.load(open(p)))
    year = [r for r in rows if r["months"] >= 12]
    for r in rows:
        if r["id"] in exact:
            r["date"], r["date_exact"] = date.fromisoformat(exact[r["id"]]), True
            continue
        if r["months"] < 12:
            m = TODAY.year * 12 + TODAY.month - 1 - r["months"]
            r["date"] = date(m // 12, m % 12 + 1, 15)
        else:
            i = year.index(r)
            frac = i / max(1, len(year) - 1)
            m = (2025 * 12 + 11) - round(frac * 11)  # Dec 2025 back to Jan 2025
            r["date"] = date(m // 12, m % 12 + 1, 15)
        r["date_exact"] = False
    verdicts = {}
    p = os.path.join(HERE, "verdicts.json")
    if os.path.exists(p):
        verdicts = json.load(open(p, encoding="utf-8"))
    for r in rows:
        r["verdict"] = verdicts.get(r["id"])
    return rows


HEADLINES = {  # tell apart two videos on the same product
    "Kf70IJsSLFk": "Realme Pad 2 review: online study, streaming and work",
    "VQSl1QFySmU": "Mamaearth anti-dandruff shampoo: does it remove dandruff?",
}


def headline(v):
    if v["id"] in HEADLINES:
        return HEADLINES[v["id"]]
    suf = KIND_SUFFIX.get(v["kind"], "review")
    if v["kind"] == "Comparison":
        return v["product"] if " vs " in v["product"] else v["product"] + ": comparison"
    if not suf:
        return v["product"]
    if v["kind"] == "Long-term review":
        return f"{v['product']}: long-term review"
    return f"{v['product']} {suf}"


def date_label(v):
    d = v["date"]
    return f"{d.day} {MONTHS[d.month-1]} {d.year}" if v["date_exact"] else f"approx. {MONTHS[d.month-1]} {d.year}"


CAT_SHORT = {"skincare": "Skincare", "haircare": "Hair care", "fragrance": "Perfumes", "audio": "Audio",
             "watches": "Watches", "tech": "Tech", "home": "Home", "style": "Style & gear",
             "creator": "Creator gear", "books": "Books", "advice": "Guides"}
SUBS = "2.18K"  # subscribers shown on the channel, Dec 2026
YT_SVG = ('<svg class="yt" viewBox="0 0 24 17" aria-hidden="true"><rect width="24" height="17" rx="4.5" fill="#e5251f"/>'
          '<path d="M9.7 4.9v7.2l6.1-3.6z" fill="#fff"/></svg>')
SEARCH_SVG = ('<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round">'
              '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m20 20-4.6-4.6"/></svg>')


def age_label(v):
    m = v["months"]
    if m <= 0:
        return "this month"
    if m >= 12:
        return "1 year ago"
    return "1 month ago" if m == 1 else f"{m} months ago"


def min_price(v):
    nums = [int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*", v["price"] or "")]
    return min(nums) if nums else None


def load_shorts():
    out = []
    p = os.path.join(HERE, "shorts.txt")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            if line.strip() and not line.startswith("#"):
                sid, cat, title = line.rstrip("\n").split("|", 2)
                out.append(dict(id=sid, cat=cat, title=title))
    return out


class Site:
    def __init__(self, mode, outdir, videos):
        self.mode, self.out, self.videos = mode, outdir, videos
        self.preview = mode == "preview"
        self.pages = []  # (path, priority) for sitemap
        self._brands = None

    # path is a logical page id like "index", "reviews/slug", "category/x"
    def href(self, path, frm):
        if self.preview:
            return "../" * frm.count("/") + path + ".html"
        return BASE + ("/" if path == "index" else "/" + path + "/")

    def asset(self, name, frm):
        return ("../" * frm.count("/") + "assets/" + name) if self.preview else BASE + "/assets/" + name

    def url(self, path):
        return SITE_URL + ("/" if path == "index" else "/" + path + "/")

    def write(self, path, body, priority="0.6"):
        fn = (path + ".html") if self.preview else ("index.html" if path == "index" else path + "/index.html")
        full = os.path.join(self.out, fn)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        open(full, "w", encoding="utf-8").write(body)
        self.pages.append((path, priority))

    # ---------- shared fragments ----------
    def thumb(self, v, frm, alt="", eager=False, small=False, badge=True):
        load = 'fetchpriority="high"' if eager else 'loading="lazy"'
        return (f'<span class="thumb{" thumb-sm" if small else ""}">'
                f'<img src="{self.asset("thumbs/" + v["id"] + ".jpg", frm)}" alt="{esc(alt)}" width="640" height="360" {load} decoding="async">'
                f'<span class="play" aria-hidden="true"></span>'
                + (f'<span class="badge">{v["dur"]}</span>' if badge else "") + "</span>")

    def player(self, v, frm, pid=""):
        h1 = headline(v)
        watch = f"https://www.youtube.com/watch?v={v['id']}"
        idattr = f' id="{pid}"' if pid else ""
        img = self.thumb(v, frm, alt=f"{h1}: video thumbnail", eager=True)
        if self.preview:
            return (f'<a class="player"{idattr} href="{watch}" target="_blank" rel="noopener" '
                    f'aria-label="Play {esc(h1)} on YouTube">{img}</a>')
        return (f'<div class="player"{idattr} data-yt="{v["id"]}" data-title="{esc(h1)}">'
                f'<button type="button" class="player-btn" aria-label="Play video: {esc(h1)}">{img}</button>'
                f'<noscript><a href="{watch}">Watch on YouTube</a></noscript></div>')

    def card(self, v, frm):
        line = []
        if v["price"]:
            line.append(f'<span class="g">{esc(price_text(v["price"]))}</span>')
        line.append(f'<span class="a">{esc(v["kind"])}</span>')
        meta = ([fmt_views(v["views"]) + " views"] if v["views"] else []) + [age_label(v)]
        mp = min_price(v)
        search = (v["product"] + " " + v["yt_title"] + " " + CATS[v["cat"]][0] + " " + v["kind"]).lower()
        return (f'<article class="card" data-cat="{v["cat"]}" data-cmp="{1 if v["kind"] == "Comparison" else 0}" '
                f'data-p="{mp if mp is not None else ""}" data-search="{esc(search)}">'
                f'<a href="{self.href("reviews/" + v["slug"], frm)}">{self.thumb(v, frm)}'
                f'<div class="card-body"><span class="card-cat">{CAT_SHORT[v["cat"]]}</span>'
                f'<h3>{esc(headline(v))}</h3>'
                f'<p class="card-line">{" · ".join(line)}</p>'
                f'<p class="card-meta">{" · ".join(meta)}</p></div></a></article>')

    def grid(self, vids, frm, pager=0, extra=""):
        pg = f' data-pager="{pager}"' if pager else ""
        cls = "grid" + (" " + extra if extra else "")
        out = f'<div class="{cls}"{pg}>' + "".join(self.card(v, frm) for v in vids) + "</div>"
        if pager and len(vids) > pager:
            out += '<div class="more"><button class="btn btn-ghost" type="button" data-more>Show more reviews</button></div>'
        return out

    def pills(self, frm, vids):
        def count(fn):
            return sum(1 for v in vids if fn(v))
        items = [("all", "All reviews", len(vids))]
        items += [("cat:" + c, CAT_SHORT[c], count(lambda v, c=c: v["cat"] == c)) for c in CAT_ORDER]
        items += [("cmp", "Comparisons", count(lambda v: v["kind"] == "Comparison")),
                  ("u500", "Under ₹500", count(lambda v: (min_price(v) or 10**9) <= 500))]
        items = [i for i in items if i[2]]
        return ('<div class="pillbar" role="toolbar" aria-label="Filter reviews">' + "".join(
            f'<button class="pill" type="button" data-pill="{k}" aria-pressed="{"true" if k == "all" else "false"}">'
            f'{esc(n)} <span>{c}</span></button>' for k, n, c in items) + "</div>")

    def crumbs(self, items, frm):
        out = []
        for i, (name, path) in enumerate(items):
            if path and i < len(items) - 1:
                out.append(f'<a href="{self.href(path, frm)}">{esc(name)}</a>')
            else:
                out.append(f'<span aria-current="page">{esc(name)}</span>')
        ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, **({"item": self.url(p)} if p else {})}
            for i, (n, p) in enumerate(items)]}
        return '<nav class="crumbs" aria-label="Breadcrumb">' + '<span class="sep">/</span>'.join(out) + "</nav>", ld

    def logo(self, frm):
        return (f'<a class="logo" href="{self.href("index", frm)}">'
                f'<img src="{self.asset("channel-icon.png", frm)}" alt="Decoding Value channel icon" width="40" height="40">'
                f'<span class="logo-txt"><b>DECODING VALUE</b><small>REVIEWS &amp; GUIDES</small></span></a>')

    def layout(self, path, title, desc, main, ld=None, og_type="website", og_image=None, search_hint=""):
        frm = path
        canonical = self.url(path)
        og_image = og_image or "https://i.ytimg.com/vi/CsjzMsOJohk/hqdefault.jpg"
        lds = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>'
                      for x in (ld or []))
        nav = [("All reviews", "reviews"), ("Skincare", "category/skincare"), ("Hair care", "category/haircare"),
               ("Perfumes", "category/fragrance"), ("Audio", "category/audio"), ("Watches", "category/watches"),
               ("Tech", "category/tech"), ("Home", "category/home"), ("Buying guides", "guides"),
               ("Comparisons", "comparisons"), ("All categories", "categories"), ("About", "about")]
        if self.preview:
            nav.append(("Draft notes", "draft-notes"))
        navhtml = "".join(f'<a href="{self.href(p, frm)}"{" aria-current=page" if p == path else ""}>{n}</a>' for n, p in nav)
        banner = ""
        if self.preview:
            banner = (f'<div class="draftbar">Private draft. In this preview, videos open on YouTube; '
                      f'on the live site they play right on the page. '
                      f'<a href="{self.href("draft-notes", frm)}">What is left to do</a></div>')
        robots = '<meta name="robots" content="noindex">' if self.preview else '<meta name="robots" content="index,follow,max-image-preview:large">'
        foot_cats = "".join(f'<li><a href="{self.href("category/" + c, frm)}">{esc(CATS[c][0])}</a></li>'
                            for c in ["skincare", "haircare", "fragrance", "audio", "watches", "tech"])
        res = [("All reviews", "reviews"), ("Buying guides", "guides"), ("Comparisons", "comparisons"),
               ("All categories", "categories"), ("About and how we review", "about")]
        if self.preview:
            res.append(("Draft notes", "draft-notes"))
        foot_res = "".join(f'<li><a href="{self.href(p, frm)}">{n}</a></li>' for n, p in res)
        return f"""<!DOCTYPE html>
<html lang="en-IN">
<head>
<meta charset="utf-8">
<title>{esc(title)}</title>
<meta name="claude:search" content="{esc(search_hint or desc)}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{esc(desc)}">
{robots}
<link rel="canonical" href="{canonical}">
<link rel="icon" type="image/png" href="{self.asset('favicon.png', frm)}">
<link rel="apple-touch-icon" href="{self.asset('channel-icon.png', frm)}">
<meta property="og:site_name" content="{BRAND}">
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{og_image}">
<meta property="og:locale" content="en_IN">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#ffffff">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Mukta:wght@400;500;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{self.asset('style.css', frm)}">
{lds}
</head>
<body data-mode="{self.mode}">
{banner}
<header class="top">
  <div class="wrap top-in">
    {self.logo(frm)}
    <form class="search" role="search" onsubmit="return false">
      <label for="q" class="sr">Search reviews</label>{SEARCH_SVG}
      <input id="q" type="search" placeholder="Search reviews, products, brands…" autocomplete="off">
      <div class="results" id="results" hidden></div>
    </form>
    <a class="subs" href="{CHANNEL}" target="_blank" rel="noopener" aria-label="YouTube channel, {SUBS} subscribers">{YT_SVG}<span>{SUBS}</span></a>
    <a class="btn btn-red btn-sm sub-btn" href="{CHANNEL}?sub_confirmation=1" target="_blank" rel="noopener">Subscribe<span class="sub-long">&nbsp;on YouTube</span></a>
  </div>
  <nav class="nav" aria-label="Main"><div class="wrap nav-in">{navhtml}</div></nav>
</header>
<main class="wrap">
{main}
</main>
<footer class="foot">
  <div class="wrap">
    <div class="foot-cols">
      <div>{self.logo(frm)}
        <p>Hindi video reviews of everyday products bought in India, judged on value for money.</p></div>
      <div><h3>Categories</h3><ul>{foot_cats}</ul></div>
      <div><h3>Resources</h3><ul>{foot_res}<li><a href="{CHANNEL}" target="_blank" rel="noopener">YouTube channel</a></li></ul></div>
      <div><h3>Follow</h3><p>New reviews go up on YouTube first.</p>
        <div class="social"><a href="{CHANNEL}" target="_blank" rel="noopener">{YT_SVG}YouTube · {SUBS}</a></div></div>
    </div>
    <div class="foot-bottom"><span>© {TODAY.year} {BRAND}</span>
      <span class="slot-inline"><b>Affiliate disclosure.</b> Draft slot: some links on this site may earn a commission. The creator should confirm the exact wording before launch.</span></div>
  </div>
</footer>
<script src="{self.asset('search-index.js', frm)}"></script>
<script src="{self.asset('app.js', frm)}"></script>
</body>
</html>"""

    # ---------- pages ----------
    def build(self):
        if os.path.exists(self.out):
            shutil.rmtree(self.out)
        a = os.path.join(self.out, "assets")
        os.makedirs(a)
        for f in ("style.css", "app.js", "channel-icon.png", "favicon.png"):
            shutil.copy(os.path.join(HERE, f), os.path.join(a, f))
        os.makedirs(os.path.join(a, "thumbs"))
        for v in self.videos:
            shutil.copy(os.path.join(HERE, "thumbs", v["id"] + ".jpg"), os.path.join(a, "thumbs"))
        os.makedirs(os.path.join(a, "shorts"))
        for s in load_shorts():
            shutil.copy(os.path.join(HERE, "shorts", s["id"] + ".jpg"), os.path.join(a, "shorts"))
        idx = [{"t": headline(v), "k": v["kind"], "c": CAT_SHORT[v["cat"]], "s": v["slug"], "i": v["id"],
                "q": (v["product"] + " " + v["yt_title"] + " " + CATS[v["cat"]][0]).lower()} for v in self.videos]
        open(os.path.join(a, "search-index.js"), "w", encoding="utf-8").write(
            "window.DV_INDEX=" + json.dumps(idx, ensure_ascii=False) + ";")
        self.home()
        self.all_reviews()
        for c in CAT_ORDER:
            self.category(c)
        self.categories()
        for b in self.brands():
            self.brand(*b)
        self.comparisons()
        self.guides()
        self.about()
        if self.preview:
            self.draft_notes()
        for v in self.videos:
            self.review(v)
        if not self.preview:
            self.sitemap()

    def brands(self):
        if self._brands is None:
            self._brands = []
            for name, slug, pat in BRANDS:
                vids = [v for v in self.videos if re.search(r"\b(?:" + pat + ")", v["product"].lower())]
                if len(vids) >= 2:
                    self._brands.append((name, slug, vids))
        return self._brands

    def org_ld(self):
        return {"@context": "https://schema.org", "@type": "Organization", "name": BRAND, "url": SITE_URL + "/",
                "logo": SITE_URL + "/assets/channel-icon.png",
                "sameAs": [CHANNEL, f"https://www.youtube.com/channel/{CHANNEL_ID}"]}

    def home(self):
        p = "index"
        vids = self.videos
        top = sorted([v for v in vids if v["views"]], key=lambda v: -v["views"])
        feat = top[0]
        checks = []
        if feat["price"]:
            checks.append(f"Price in the video: {price_text(feat['price'])}")
        checks += [f"{feat['kind']} in Hindi", f"Uploaded {date_label(feat)}", f"{feat['dur']} video"]
        watch = f"https://www.youtube.com/watch?v={feat['id']}"
        picks = ""
        for c in ["skincare", "haircare", "fragrance", "audio"]:
            best = max((v for v in vids if v["cat"] == c), key=lambda v: v["views"])
            picks += (f'<a class="pick" href="{self.href("reviews/" + best["slug"], p)}">{self.thumb(best, p, small=True, badge=False)}'
                      f'<span><small>Most watched · {CAT_SHORT[c]}</small><b>{esc(best["product"])}</b>'
                      f'<span class="g">{fmt_views(best["views"])} views</span><span class="go">Watch review →</span></span></a>')
        comps = sorted([v for v in vids if v["kind"] == "Comparison"], key=lambda v: -v["views"])
        adv = sorted([v for v in vids if v["cat"] == "advice"], key=lambda v: -v["views"])
        wides = ""
        for v in comps[:2] + adv[:2]:
            label = "Comparison" if v["kind"] == "Comparison" else "Buying guide"
            wides += (f'<a class="wide" href="{self.href("reviews/" + v["slug"], p)}"><div>'
                      f'<span class="card-cat">{label}</span><h3>{esc(headline(v))}</h3><p>{esc(v["covers"])}.</p>'
                      f'<p class="small"><span class="g">{fmt_views(v["views"])} views</span> · {v["dur"]}</p></div>'
                      f'{self.thumb(v, p, small=True)}</a>')
        shorts = "".join(
            f'<a class="short" href="https://www.youtube.com/shorts/{s["id"]}" target="_blank" rel="noopener">'
            f'<span class="thumb thumb-sm"><img src="{self.asset("shorts/" + s["id"] + ".jpg", p)}" alt="" width="270" height="480" loading="lazy" decoding="async">'
            f'<span class="play" aria-hidden="true"></span></span>'
            f'<span class="short-body"><b>{esc(s["title"])}</b><small>Short · opens on YouTube</small></span></a>'
            for s in load_shorts())
        brand_links = "".join(f'<a class="pill" href="{self.href("brand/" + s, p)}">{esc(n)} <span>{len(vv)}</span></a>'
                              for n, s, vv in sorted(self.brands(), key=lambda b: -len(b[2])))
        main = f"""
<section class="intro">
  <span class="eyebrow">{len(vids)} video reviews · Hindi · Bought in India</span>
  <h1>Honest Hindi reviews of everyday products, judged on value for money</h1>
  <p>Skincare, hair care, perfumes, earbuds, watches and gadgets, many tested over months of real use.</p>
</section>

<section class="box feature" aria-label="Featured review">
  <div class="feature-copy">
    <span class="star-tag">★ Featured review</span>
    <h2><a href="{self.href('reviews/' + feat['slug'], p)}">{esc(headline(feat))}</a></h2>
    <p class="score-line"><span class="g">{feat['views']:,} views</span> · <span class="a">Most watched on the channel</span></p>
    <p class="feature-desc">{esc(feat['covers'])}.</p>
    <ul class="checks">{"".join(f"<li>{esc(c)}</li>" for c in checks)}</ul>
    <div class="btns">
      <a class="btn btn-red" href="{watch}" target="_blank" rel="noopener" data-play="feat-player"><span class="tri"></span>Watch the video ({feat['dur']})</a>
      <a class="btn" href="{self.href('reviews/' + feat['slug'], p)}#buy">Check price</a>
    </div>
  </div>
  <div class="feature-media">{self.player(feat, p, "feat-player")}</div>
</section>

<section class="sec" id="latest">
  <div class="sec-head"><h2>Latest reviews</h2><a href="{self.href('reviews', p)}">All {len(vids)} reviews →</a></div>
  {self.pills(p, vids)}
  <div style="height:16px"></div>
  {self.grid(vids, p, pager=9)}
</section>

<section class="sec">
  <div class="sec-head"><h2>Most watched picks</h2><a href="{self.href('categories', p)}">All categories →</a></div>
  <div class="picks">{picks}</div>
</section>

<section class="sec">
  <div class="sec-head"><h2>Buying guides &amp; comparisons</h2><a href="{self.href('guides', p)}">All guides →</a></div>
  <div class="wides">{wides}</div>
</section>

<section class="sec">
  <div class="sec-head"><h2 class="shorts-title">{YT_SVG}YouTube Shorts &amp; quick tips</h2><a href="{CHANNEL}/shorts" target="_blank" rel="noopener">All Shorts →</a></div>
  <div class="shorts">{shorts}</div>
</section>

<section class="sec">
  <div class="sec-head"><h2>Brands covered most</h2></div>
  <div class="pillbar">{brand_links}</div>
</section>

<section class="band">
  <div>
    <h2>Don't waste money on bad products</h2>
    <p>Watch the tests before you buy. New reviews go up on the YouTube channel first.</p>
    <span class="slot-inline">Draft slot: an email sign-up for new reviews can go here once an email service is chosen.</span>
  </div>
  <div class="band-cta">
    <a class="btn btn-red" href="{CHANNEL}?sub_confirmation=1" target="_blank" rel="noopener">Subscribe on YouTube</a>
    <a class="subs-big" href="{CHANNEL}" target="_blank" rel="noopener">{YT_SVG}<span><b>{SUBS}</b><small>subscribers</small></span></a>
  </div>
</section>"""
        ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": BRAND, "url": SITE_URL + "/", "inLanguage": "en-IN"},
              self.org_ld()]
        self.write(p, self.layout(p, f"{BRAND}: Honest Hindi product reviews, judged on value",
                                  f"Hindi video reviews of {len(vids)} everyday products bought in India: skincare, hair care, perfumes, earbuds, watches, gadgets and home goods.",
                                  main, ld, search_hint="Home page of the Decoding Value product review site draft"), "1.0")

    def listing_ld(self, path, name, vids):
        return {"@context": "https://schema.org", "@type": "CollectionPage", "name": name, "url": self.url(path),
                "mainEntity": {"@type": "ItemList", "itemListElement": [
                    {"@type": "ListItem", "position": i + 1, "url": self.url("reviews/" + v["slug"]), "name": headline(v)}
                    for i, v in enumerate(vids)]}}

    def all_reviews(self):
        p = "reviews"
        vids = self.videos
        cr, crld = self.crumbs([("Home", "index"), ("All reviews", None)], p)
        main = f"""{cr}
<header class="page-head"><h1>All {len(vids)} product reviews</h1><p class="lead">Every product video on the channel, newest first. Tap a filter to narrow the list.</p></header>
<div class="page-pills">{self.pills(p, vids)}</div>
{self.grid(vids, p, pager=24)}"""
        self.write(p, self.layout(p, f"All {len(vids)} Hindi product reviews | {BRAND}",
                                  f"All {len(vids)} Hindi video reviews from {BRAND}: skincare, hair care, perfumes, audio, watches, gadgets, home and more.",
                                  main, [crld, self.listing_ld(p, "All reviews", vids)]), "0.9")

    def cat_pills(self, frm, current):
        return ('<nav class="pillbar page-pills" aria-label="Categories">' + "".join(
            f'<a class="pill" href="{self.href("category/" + c, frm)}"{" aria-current=page" if c == current else ""}>{CAT_SHORT[c]}</a>'
            for c in CAT_ORDER) + "</nav>")

    def category(self, c):
        p = "category/" + c
        name, blurb, _ = CATS[c]
        vids = [v for v in self.videos if v["cat"] == c]
        cr, crld = self.crumbs([("Home", "index"), ("Categories", "categories"), (name, None)], p)
        comps = [v for v in vids if v["kind"] == "Comparison"]
        filt = (f'<div class="filter"><input type="search" placeholder="Filter these {len(vids)} reviews" aria-label="Filter reviews" data-filter></div>'
                if len(vids) > 6 else "")
        main = f"""{cr}
<header class="page-head"><h1>{esc(name)} reviews</h1><p class="lead">{esc(blurb)} {len(vids)} videos{f", including {len(comps)} comparisons" if comps else ""}.</p></header>
{self.cat_pills(p, c)}
{filt}
{self.grid(vids, p)}
<p class="empty" data-empty hidden>No review in this category matches that yet.</p>"""
        self.write(p, self.layout(p, f"{name} reviews in Hindi | {BRAND}",
                                  f"{len(vids)} Hindi video reviews in {name.lower()}: {blurb}", main,
                                  [crld, self.listing_ld(p, name + " reviews", vids)]), "0.8")

    def categories(self):
        p = "categories"
        cr, crld = self.crumbs([("Home", "index"), ("Categories", None)], p)
        blocks = ""
        for c in CAT_ORDER:
            vids = [v for v in self.videos if v["cat"] == c]
            top3 = sorted(vids, key=lambda v: -v["views"])[:3]
            imgs = "".join(f'<img src="{self.asset("thumbs/" + v["id"] + ".jpg", p)}" alt="" width="640" height="360" loading="lazy">' for v in top3)
            blocks += (f'<a class="cat" href="{self.href("category/" + c, p)}"><span class="cat-thumbs">{imgs}</span>'
                       f'<b>{esc(CATS[c][0])}</b><span>{esc(CATS[c][1])}</span><span class="g">{len(vids)} videos</span></a>')
        main = f'{cr}<header class="page-head"><h1>All categories</h1><p class="lead">Browse the reviews by what you want to buy.</p></header><div class="cats">{blocks}</div>'
        self.write(p, self.layout(p, f"All review categories | {BRAND}", "Browse Decoding Value's Hindi product reviews by category.", main, [crld]), "0.7")

    def brand(self, name, slug, vids):
        p = "brand/" + slug
        cr, crld = self.crumbs([("Home", "index"), (name, None)], p)
        main = f"""{cr}
<header class="page-head"><h1>{esc(name)} reviews</h1><p class="lead">Every {esc(name)} video on the channel in one place: {len(vids)} videos, newest first.</p></header>
<div class="slot"><span class="slot-tag">Draft slot</span>A short summary of the {esc(name)} range and which product suits whom, written from these videos. Hub pages like this help one strong page rank instead of {len(vids)} weak ones.</div>
{self.grid(vids, p)}"""
        self.write(p, self.layout(p, f"{name} reviews in Hindi | {BRAND}",
                                  f"All {len(vids)} {name} video reviews and comparisons from {BRAND}, in Hindi.", main,
                                  [crld, self.listing_ld(p, name + " reviews", vids)]), "0.7")

    def comparisons(self):
        p = "comparisons"
        vids = [v for v in self.videos if v["kind"] == "Comparison"]
        cr, crld = self.crumbs([("Home", "index"), ("Comparisons", None)], p)
        main = f"""{cr}
<header class="page-head"><h1>Product comparisons</h1><p class="lead">{len(vids)} head-to-head videos, such as “Fogg Marco vs Royal”, so you can pick between two products quickly.</p></header>
{self.grid(vids, p)}"""
        self.write(p, self.layout(p, f"Product comparisons in Hindi (A vs B) | {BRAND}",
                                  f"{len(vids)} Hindi comparison videos: perfumes, shampoos, sunscreens, earbuds, face washes and more.", main,
                                  [crld, self.listing_ld(p, "Comparisons", vids)]), "0.8")

    def guides(self):
        p = "guides"
        cr, crld = self.crumbs([("Home", "index"), ("Buying guides", None)], p)
        adv = [v for v in self.videos if v["cat"] == "advice"]
        planned = ""
        for title, slug, intro, fn in GUIDES:
            vv = [v for v in self.videos if fn(v)]
            planned += (f'<section class="guide" id="{slug}"><div class="guide-head"><h3>{esc(title)}</h3>'
                        f'<span class="chip chip-plan">Planned</span></div><p>{esc(intro)} The guide would draw on these {len(vv)} videos.</p>'
                        f'{self.grid(vv[:6], p)}</section>')
        main = f"""{cr}
<header class="page-head"><h1>Buying guides</h1><p class="lead">How-to videos from the channel, plus “best of” guides planned from existing reviews.</p></header>
<section class="sec"><div class="sec-head"><h2>Guides and explainers on video</h2></div>{self.grid(adv, p)}</section>
<section class="sec"><div class="sec-head"><h2>Planned “best of” guides</h2></div>
<div class="slot"><span class="slot-tag">Draft slot</span>These guides are not written yet. Each needs a ranked shortlist, a comparison table and a pick for each budget, all from the creator's own testing.</div>
{planned}</section>"""
        self.write(p, self.layout(p, f"Buying guides and explainers | {BRAND}",
                                  "Hindi buying guides: laptops, EMI traps, phone prices, plus best perfumes, shampoos, sunscreens and earbuds.", main, [crld]), "0.7")

    def about(self):
        p = "about"
        cr, crld = self.crumbs([("Home", "index"), ("About", None)], p)
        main = f"""{cr}
<header class="page-head"><h1>About {BRAND}</h1><p class="lead">{BRAND} is a Hindi YouTube channel reviewing everyday products bought in India, with a focus on whether they are worth the money. It has {SUBS} subscribers and {len(self.videos)} product videos so far.</p></header>
<div class="two">
<div class="slot"><span class="slot-tag">Draft slot</span><b>About the reviewer.</b> Who makes the videos, since when, and why. A photo and a short bio build trust with readers and with Google.</div>
<div class="slot"><span class="slot-tag">Draft slot</span><b>How we review.</b> How products are picked, whether they are bought or sent by brands, how long each is used, and what is tested (battery, sound, longevity of a scent, results on skin).</div>
<div class="slot"><span class="slot-tag">Draft slot</span><b>Affiliate and sponsorship policy.</b> Which links earn a commission and how sponsored videos are marked.</div>
<div class="slot"><span class="slot-tag">Draft slot</span><b>Contact.</b> A business email or form for readers and brands.</div>
</div>
<p style="margin-top:20px"><a class="btn btn-red" href="{CHANNEL}" target="_blank" rel="noopener">Visit the YouTube channel</a></p>"""
        ld = [crld, {"@context": "https://schema.org", "@type": "AboutPage", "name": f"About {BRAND}", "url": self.url(p)}, self.org_ld()]
        self.write(p, self.layout(p, f"About {BRAND} and how we review", f"About {BRAND}, a Hindi product review channel, and how its reviews are made.", main, ld), "0.5")

    def review(self, v):
        p = "reviews/" + v["slug"]
        cat = CATS[v["cat"]][0]
        h1 = headline(v)
        cr, crld = self.crumbs([("Home", "index"), (cat, "category/" + v["cat"]), (h1, None)], p)
        watch = f"https://www.youtube.com/watch?v={v['id']}"
        player = self.player(v, p)
        if self.preview:
            player += '<p class="note">In this preview the video opens on YouTube. On the live site it plays here, on phone and desktop.</p>'
        facts = [("Video type", v["kind"]), ("Length", v["dur"]), ("Uploaded", date_label(v))]
        if v["price"]:
            facts.append(("Price said in the video", price_text(v["price"]) + " (may have changed)"))
        if v["views"]:
            facts.append(("Views on YouTube", f"{v['views']:,} ({VIEWS_AS_OF})"))
        facts.append(("Language", "Hindi"))
        facts_html = "".join(f"<tr><th>{esc(a)}</th><td>{esc(b)}</td></tr>" for a, b in facts)

        vd = v["verdict"]
        if vd:
            verdict = (f'<section class="verdict"><h2>Verdict</h2><p class="score">{vd.get("rating", "")}<span>/5</span></p>'
                       f'<p>{esc(vd["verdict"])}</p></section>')
            pros = "".join(f"<li>{esc(x)}</li>" for x in vd.get("pros", []))
            cons = "".join(f"<li>{esc(x)}</li>" for x in vd.get("cons", []))
            proscons = f'<div class="pc"><div><h3>Pros</h3><ul>{pros}</ul></div><div><h3>Cons</h3><ul>{cons}</ul></div></div>'
            specs = "".join(f"<tr><th>{esc(k)}</th><td>{esc(x)}</td></tr>" for k, x in vd.get("specs", {}).items())
            specs = f'<section><h2>Key specs</h2><table class="facts">{specs}</table></section>' if specs else ""
            buy = "".join(f'<a class="btn" href="{esc(b["url"])}" target="_blank" rel="sponsored noopener">Check price on {esc(b["label"])}</a>'
                          for b in vd.get("buy", []))
        else:
            verdict = ('<section class="verdict verdict-empty"><span class="slot-tag">Draft slot</span><h2>Quick verdict</h2>'
                       '<p>The creator\'s one-line verdict and a score out of 5 go here. They are not filled in yet, because the site only shows what the video says.</p></section>')
            proscons = ('<div class="pc"><div><h3>Pros</h3><p class="muted">To be added from the video.</p></div>'
                        '<div><h3>Cons</h3><p class="muted">To be added from the video.</p></div></div>')
            specs = ""
            buy = ('<span class="slot-inline">Draft slot: “Check price” buttons. The video description already has an Amazon link that can go here.</span>')
        related = [x for x in self.videos if x is not v and x["key"] == v["key"]]
        related += [x for x in self.videos if x is not v and x not in related and x["cat"] == v["cat"]][: max(0, 3 - len(related))]
        brand_link = ""
        for name, slug, vids in self.brands():
            if v in vids:
                brand_link = f'<p class="hub-link">More on this brand: <a href="{self.href("brand/" + slug, p)}">{"both" if len(vids) == 2 else "all " + str(len(vids))} {esc(name)} videos</a></p>'
                break
        meta = [f'<a href="{self.href("category/" + v["cat"], p)}">{CAT_SHORT[v["cat"]]}</a>']
        if v["views"]:
            meta.append(f'<span class="g">{fmt_views(v["views"])} views</span>')
        meta += [age_label(v), v["dur"]]
        main = f"""{cr}
<article class="review">
<header class="page-head">
  <span class="chip">{esc(v['kind'])}</span>
  <h1>{esc(h1)}</h1>
  <p class="review-meta">{" · ".join(meta)}</p>
  <p class="lead">{esc(v['covers'])}.</p>
</header>
<div class="review-grid">
  <div class="review-main">
    {player}
    {verdict}
    {proscons}
    <section><h2>What this video covers</h2>
      <p>{esc(v['covers'])}. <span class="muted">(From the video title.)</span></p>
      <p class="yt-title" lang="hi"><span>Original title on YouTube</span>{esc(v['yt_title'])}</p>
    </section>
    {specs}
    <div class="slot"><span class="slot-tag">Draft slot</span>A short written review: who it is for, what stood out in testing, and what to buy instead. A transcript of the video is a good starting point.</div>
  </div>
  <aside class="review-side">
    <h2>At a glance</h2>
    <table class="facts">{facts_html}</table>
    <div class="buy" id="buy">{buy}</div>
    {brand_link}
    <a class="btn btn-ghost" href="{watch}" target="_blank" rel="noopener">Open on YouTube</a>
    <a class="btn btn-red" href="{CHANNEL}?sub_confirmation=1" target="_blank" rel="noopener">Subscribe for more reviews</a>
  </aside>
</div>
</article>
<section class="sec"><div class="sec-head"><h2>Related reviews</h2></div>{self.grid(related[:3], p)}</section>"""
        desc = f"Hindi video {KIND_SUFFIX.get(v['kind']) or 'guide'} of {v['product']}" + \
               (f" ({price_text(v['price'])})" if v["price"] else "") + f": {v['covers'][0].lower() + v['covers'][1:]}."
        if len(desc) > 158:
            desc = desc[:155].rsplit(" ", 1)[0] + "…"
        title = f"{h1} (Hindi) | {BRAND}"
        if len(title) > 70:
            title = f"{h1} | {BRAND}"
        thumb = f"https://i.ytimg.com/vi/{v['id']}/hqdefault.jpg"
        video_ld = {"@context": "https://schema.org", "@type": "VideoObject", "name": h1,
                    "description": f"{v['covers']}. Original title: {v['yt_title']}",
                    "thumbnailUrl": [f"https://i.ytimg.com/vi/{v['id']}/maxresdefault.jpg", thumb],
                    "uploadDate": v["date"].isoformat(), "duration": iso_dur(v["dur"]),
                    "embedUrl": f"https://www.youtube.com/embed/{v['id']}", "inLanguage": "hi",
                    "author": {"@type": "Organization", "name": BRAND, "url": CHANNEL}}
        if v["views"]:
            video_ld["interactionStatistic"] = {"@type": "InteractionCounter",
                                                "interactionType": {"@type": "WatchAction"}, "userInteractionCount": v["views"]}
        ld = [crld, video_ld]
        if vd and vd.get("rating"):
            ld.append({"@context": "https://schema.org", "@type": "Review", "name": h1,
                       "itemReviewed": {"@type": "Product", "name": v["product"]},
                       "author": {"@type": "Organization", "name": BRAND},
                       "reviewRating": {"@type": "Rating", "ratingValue": vd["rating"], "bestRating": 5},
                       "reviewBody": vd["verdict"], "datePublished": v["date"].isoformat()})
        self.write(p, self.layout(p, title, desc, main, ld, og_type="video.other", og_image=thumb,
                                  search_hint=f"{h1}: review page with video"), "0.6")

    def draft_notes(self):
        p = "draft-notes"
        main = open(os.path.join(HERE, "draft-notes.html"), encoding="utf-8").read()
        main = main.replace("{{N}}", str(len(self.videos)))
        self.write(p, self.layout(p, f"Draft notes: what is left before launch | {BRAND}",
                                  "Benchmark, SEO setup and gaps for the Decoding Value site draft.", main,
                                  search_hint="Draft notes: benchmark, SEO plan and gaps"), "0.1")

    def sitemap(self):
        urls = "".join(f"<url><loc>{self.url(path)}</loc><priority>{pr}</priority></url>" for path, pr in self.pages)
        open(os.path.join(self.out, "sitemap.xml"), "w").write(
            f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')
        open(os.path.join(self.out, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
        open(os.path.join(self.out, "404.html"), "w").write(
            '<!DOCTYPE html><html lang="en-IN"><head><meta charset="utf-8"><title>Page not found | Decoding Value</title>'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<meta name="robots" content="noindex"><link rel="icon" href="{BASE}/assets/favicon.png"><link rel="stylesheet" href="{BASE}/assets/style.css"></head>'
            f'<body><main class="wrap"><h1>Page not found</h1><p><a href="{BASE}/reviews/">See all reviews</a> or <a href="{BASE}/">go to the home page</a>.</p></main></body></html>')
        open(os.path.join(self.out, ".nojekyll"), "w").close()


def main():
    vids = [v for v in load_videos() if v["cat"] != "offtopic"]
    seen = set()
    for v in vids:
        base = slugify(headline(v))
        s, i = base, 2
        while s in seen:
            s, i = f"{base}-{i}", i + 1
        seen.add(s)
        v["slug"] = s
    only = os.environ.get("BUILD")  # "production" or "preview" to build just one
    for mode, out in (("preview", "site-preview"), ("production", "site")):
        if only and mode != only:
            continue
        site = Site(mode, os.path.join(ROOT, out), vids)
        site.build()
        print(mode, len(site.pages), "pages ->", out)
    print("videos:", len(vids))


if __name__ == "__main__":
    main()
