#!/usr/bin/env python3
"""Turns content.txt into a static HTML/CSS/JS site in ./docs."""
import html, json, re, sys, urllib.request
from io import BytesIO
from pathlib import Path

MAIN = "https://marrakechdesertexperiences.com/"
BRAND = "Marrakech Desert Experiences"
OUT = Path("docs")
esc = lambda s: html.escape(s, quote=True)

blocks = re.split(r"^=====[ ]*$", Path("content.txt").read_text("utf8"), flags=re.M)

def parse(b):
    head, _, body = b.strip().partition("\n\n")
    m = {}
    for line in head.splitlines():
        k, _, v = line.partition(":")
        m[k.strip()] = v.strip()
    m["body"] = body.strip()
    return m

S = parse(blocks[0])
PAGES = [parse(b) for b in blocks[1:]]
BASE = S["base"]            # "" for the root site, "/repo" for project sites
ROOT = S["origin"] + BASE
DATE = S["date"]
POSTS = [p for p in PAGES if p["type"] == "post"]
BY = {p["slug"]: p for p in PAGES}

def path(p):
    return BASE + "/" if p["type"] == "home" else BASE + "/" + p["slug"] + "/"

def url(p):
    return S["origin"] + path(p)

for p in PAGES:
    f, alt, title = [x.strip() for x in p["img"].split("|")]
    p["src"], p["alt"], p["ititle"] = f, alt, title
    p["file"] = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")

def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    def link(m):
        kind, target, text = m.groups()
        if kind == "T":
            return '<a href="%stour.php?t=%s">%s</a>' % (MAIN, target, text)
        if kind == "M":
            return '<a href="%s%s">%s</a>' % (MAIN, target, text)
        return '<a href="%s">%s</a>' % (path(BY[target]), text)
    return re.sub(r"\{([TML]):([^|}]*)\|([^}]+)\}", link, s)

def plain(s):
    return re.sub(r"<[^>]+>", "", html.unescape(inline(s)))

def picture(p, sizes, eager=False):
    f = BASE + "/img/" + p["file"]
    load = 'fetchpriority="high"' if eager else 'loading="lazy" decoding="async"'
    return ('<img src="%s.jpg" srcset="%s-600.jpg 600w, %s.jpg 1200w" sizes="%s" width="1200" height="800" alt="%s" title="%s" %s>'
            % (f, f, f, sizes, esc(p["alt"]), esc(p["ititle"]), load))

def cards(items):
    out = []
    for p in items:
        out.append('<article class="card" data-text="%s"><a href="%s">%s<div class="card-t"><p class="tag">%s</p><h3>%s</h3><p>%s</p></div></a></article>'
                   % (esc((p["h1"] + " " + p["desc"] + " " + p["kw"]).lower()), path(p),
                      picture(p, "(max-width:700px) 100vw, 380px"), esc(p["tag"]), esc(p["h1"]), esc(p["desc"])))
    return '<div class="cards">' + "".join(out) + "</div>"

FORM = """<form class="wa" id="wa"><label>Your name<input name="name" autocomplete="name" required></label>
<label>Travel date<input name="date" type="date"></label>
<label>Travellers<input name="people" type="number" min="1" max="20" value="2"></label>
<label class="wide">Your question<textarea name="msg" rows="4" required></textarea></label>
<button type="submit">Send on WhatsApp</button></form>"""

def render(body):
    out, faqs, toc = [], [], []
    for b in re.split(r"\n\s*\n", body):
        b = b.strip()
        if not b:
            continue
        if b.startswith("## "):
            t = b[3:]
            i = re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
            toc.append((i, t))
            out.append('<h2 id="%s">%s</h2>' % (i, inline(t)))
        elif b == "!cards":
            out.append(cards(POSTS))
        elif b == "!search":
            out.append('<label class="find">Search the guides<input type="search" id="find" placeholder="%s"></label>' % esc(S["searchhint"]))
        elif b == "!form":
            out.append(FORM)
        elif b.startswith("Q: "):
            q, _, a = b.partition("\nA: ")
            faqs.append((q[3:].strip(), a.strip()))
        elif b.startswith("- "):
            out.append("<ul>" + "".join("<li>%s</li>" % inline(l[2:]) for l in b.splitlines()) + "</ul>")
        elif b.startswith("| "):
            rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in re.sub(r"\{[^}]*\}", lambda m: m.group().replace("|", "\0"), b).splitlines()]
            rows = [[c.replace("\0", "|") for c in x] for x in rows]
            h = "".join('<th scope="col">%s</th>' % inline(c) for c in rows[0])
            r = "".join("<tr>" + "".join("<td>%s</td>" % inline(c) for c in x) + "</tr>" for x in rows[1:])
            out.append('<div class="tbl"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (h, r))
        elif b.startswith("> "):
            out.append('<p class="note">%s</p>' % inline(b[2:]))
        else:
            out.append("<p>%s</p>" % inline(" ".join(b.splitlines())))
    return "\n".join(out), faqs, toc

def schema(p, faqs):
    org = {"@type": "Organization", "@id": MAIN + "#organization", "name": BRAND, "url": MAIN,
           "logo": {"@type": "ImageObject", "url": MAIN + "assets/img/logo-gold.svg"},
           "email": "contact@marrakechdesertexperiences.com", "telephone": "+212601666821"}
    site = {"@type": "WebSite", "@id": ROOT + "/#website", "url": ROOT + "/", "name": S["name"],
            "description": S["tagline"], "inLanguage": "en", "publisher": {"@id": org["@id"]}}
    img = {"@type": "ImageObject", "url": ROOT + "/img/" + p["file"] + ".jpg", "width": 1200, "height": 800, "caption": p["alt"]}
    u = url(p)
    kind = {"home": "WebPage", "blog": "CollectionPage", "about": "AboutPage", "contact": "ContactPage", "post": "WebPage"}[p["type"]]
    page = {"@type": kind, "@id": u + "#webpage", "url": u, "name": p["title"], "description": p["desc"],
            "isPartOf": {"@id": site["@id"]}, "primaryImageOfPage": img, "inLanguage": "en", "dateModified": DATE}
    g = [org, site, page]
    if p["type"] == "blog":
        page["mainEntity"] = {"@type": "ItemList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "url": url(x), "name": x["h1"]} for i, x in enumerate(POSTS)]}
    if p["type"] == "post":
        g.append({"@type": "BlogPosting", "@id": u + "#article", "headline": p["h1"], "description": p["desc"],
                  "keywords": p["kw"], "articleSection": p["tag"], "image": img, "datePublished": DATE, "dateModified": DATE,
                  "author": {"@id": org["@id"]}, "publisher": {"@id": org["@id"]}, "mainEntityOfPage": {"@id": u + "#webpage"},
                  "inLanguage": "en"})
    if p["type"] != "home":
        trail = [("Home", ROOT + "/")] + ([("Guides", url(BY["guides"]))] if p["type"] == "post" else []) + [(p["h1"], u)]
        g.append({"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": v} for i, (n, v) in enumerate(trail)]})
    if faqs:
        g.append({"@type": "FAQPage", "@id": u + "#faq", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in faqs]})
    return json.dumps({"@context": "https://schema.org", "@graph": g}, ensure_ascii=False).replace("</", "<\\/")

def layout(p, main, faqs, robots="index, follow, max-image-preview:large, max-snippet:-1"):
    u = url(p)
    img = ROOT + "/img/" + p["file"] + ".jpg"
    og = "article" if p["type"] == "post" else "website"
    props = [("og:type", og), ("og:site_name", S["name"]), ("og:title", p["title"]), ("og:description", p["desc"]), ("og:url", u),
             ("og:image", img), ("og:image:width", "1200"), ("og:image:height", "800"), ("og:image:alt", p["alt"]), ("og:locale", "en_GB")]
    if og == "article":
        props += [("article:published_time", DATE), ("article:modified_time", DATE), ("article:section", p["tag"])]
    names = [("description", p["desc"]), ("keywords", p["kw"]), ("author", BRAND), ("robots", robots),
             ("twitter:card", "summary_large_image"), ("twitter:title", p["title"]), ("twitter:description", p["desc"]), ("twitter:image", img)]
    if S.get("gverify"):
        names.append(("google-site-verification", S["gverify"]))
    if S.get("bverify"):
        names.append(("msvalidate.01", S["bverify"]))
    head = "\n".join('<meta name="%s" content="%s">' % (k, esc(v)) for k, v in names)
    head += "\n" + "\n".join('<meta property="%s" content="%s">' % (k, esc(v)) for k, v in props)
    nav = "".join('<a href="%s"%s>%s</a>' % (path(BY[s]), ' aria-current="page"' if BY[s] is p else "", t)
                  for s, t in [("home", "Home"), ("guides", "Guides"), ("about", "About"), ("contact", "Contact")])
    foot = "".join('<li><a href="%s">%s</a></li>' % (path(x), esc(x["h1"])) for x in POSTS)
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s</title>
%s
<link rel="canonical" href="%s">
<link rel="icon" href="%s/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?%s&amp;display=swap">
<link rel="stylesheet" href="%s/style.css">
<script type="application/ld+json">%s</script>
</head>
<body class="%s">
<a class="skip" href="#main">Skip to content</a>
<header class="top"><a class="logo" href="%s/">%s</a><button id="menu" aria-expanded="false" aria-controls="nav">Menu</button><nav id="nav">%s</nav></header>
<main id="main">%s</main>
<footer><div class="foot"><div><p class="logo">%s</p><p>%s</p><p>Published by %s, a local tour operator in Marrakech, Morocco.</p></div><div><p class="fh">Guides</p><ul>%s</ul></div></div><p class="credit">Photos: Unsplash contributors. Prices checked in December 2026.</p></footer>
<script src="%s/script.js" defer></script>
</body>
</html>
""" % (esc(p["title"]), head, u, BASE, S["fonts"], BASE, schema(p, faqs), S["theme"] + " t-" + p["type"], BASE, esc(S["name"]), nav, main,
       esc(S["name"]), esc(S["tagline"]), BRAND, foot, BASE)

def faq_html(faqs):
    if not faqs:
        return ""
    return '<section class="faq"><h2 id="faq">Questions and answers</h2>' + "".join(
        "<details%s><summary>%s</summary><p>%s</p></details>" % (" open" if i == 0 else "", inline(q), inline(a)) for i, (q, a) in enumerate(faqs)) + "</section>"

def build(p):
    body, faqs, toc = render(p["body"])
    lead = '<p class="lead">%s</p>' % inline(p["lead"])
    if p["type"] == "post":
        minutes = max(2, round(len(re.findall(r"\w+", plain(p["body"]))) / 200))
        n = POSTS.index(p)
        rel = [POSTS[(n + k) % len(POSTS)] for k in (1, 2, 3)]
        t = "".join('<li><a href="#%s">%s</a></li>' % (i, inline(x)) for i, x in toc)
        main = ('<div id="bar"></div><article class="post"><header class="ph"><nav class="crumb" aria-label="Breadcrumb"><a href="%s/">Home</a> / <a href="%s">Guides</a></nav>'
                '<h1>%s</h1>%s<p class="meta">%s &middot; %d min read &middot; <time datetime="%s">Updated December 2026</time></p></header>'
                '<figure class="lead-img">%s<figcaption>%s</figcaption></figure><div class="cols"><aside class="toc"><p class="fh">In this guide</p><ol>%s</ol></aside><div class="prose">%s%s</div></div></article>'
                '<section class="more"><h2>Keep reading</h2>%s</section>'
                % (BASE, path(BY["guides"]), esc(p["h1"]), lead, esc(p["tag"]), minutes, DATE, picture(p, "(max-width:1100px) 100vw, 1100px", True), esc(p["alt"]), t, body, faq_html(faqs), cards(rel)))
    else:
        main = '<section class="hero"><div class="ht"><h1>%s</h1>%s</div><div class="hi">%s</div></section><div class="prose wide">%s%s</div>' % (
            esc(p["h1"]), lead, picture(p, "100vw", True), body, faq_html(faqs))
    return layout(p, main, faqs)

CSS = """*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;font:400 1.0625rem/1.7 var(--body);color:var(--ink);background:var(--bg)}
img{max-width:100%;height:auto;display:block}a{color:var(--link);text-underline-offset:.18em}h1,h2,h3,.logo{font-family:var(--head);font-weight:var(--hw);line-height:1.12;text-wrap:balance;margin:0}
h1{font-size:clamp(2.2rem,5.4vw,4.1rem)}h2{font-size:clamp(1.5rem,2.8vw,2.1rem);margin:2.6rem 0 .8rem}h3{font-size:1.25rem}p{margin:0 0 1.1rem}
:focus-visible{outline:3px solid var(--accent);outline-offset:3px}.skip{position:absolute;left:-999px}.skip:focus{left:1rem;top:1rem;background:var(--bg);padding:.6rem 1rem;z-index:9}
.top{display:flex;align-items:center;gap:1.5rem;padding:1.1rem clamp(1.1rem,4vw,3.5rem)}.logo{font-size:1.3rem;text-decoration:none;color:inherit}.top nav{margin-left:auto;display:flex;gap:1.6rem}.top nav a{color:inherit;text-decoration:none;padding:.4rem 0}.top nav a[aria-current],.top nav a:hover{box-shadow:0 2px 0 var(--accent)}
#menu{display:none;margin-left:auto;font:inherit;background:none;border:1px solid currentColor;color:inherit;padding:.45rem 1rem;border-radius:var(--r)}
.prose{max-width:42rem}.prose.wide{max-width:72rem;margin:0 auto;padding:1rem clamp(1.1rem,4vw,3.5rem) 4rem}.prose.wide>p,.prose.wide>ul,.prose.wide>.faq,.prose.wide>.tbl{max-width:44rem}.lead{font-size:1.22rem;line-height:1.55}
ul{padding-left:1.2rem}li{margin:.35rem 0}.tbl{overflow-x:auto;margin:1.4rem 0}table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:.7rem .9rem .7rem 0;border-bottom:1px solid var(--line);vertical-align:top}th{font-weight:700}
.note{background:var(--soft);padding:1.1rem 1.3rem;border-radius:var(--r)}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,19rem),1fr));gap:2rem 1.6rem;margin:1.6rem 0 2.6rem}.card a{color:inherit;text-decoration:none;display:block}.card img{aspect-ratio:3/2;object-fit:cover;width:100%;border-radius:var(--r)}.card h3{margin:.2rem 0 .5rem}.card p{margin:0;font-size:.98rem}.card .tag{color:var(--link);margin-top:.9rem;font-size:.9rem}.card a:hover h3{text-decoration:underline;text-decoration-color:var(--accent)}.card[hidden]{display:none}
.ph{max-width:68rem;margin:0 auto;padding:2.5rem clamp(1.1rem,4vw,3.5rem) 1.6rem}.ph .lead{margin-top:1.1rem;max-width:44rem}.crumb,.meta,figcaption,.credit{font-size:.92rem;opacity:.85}.crumb{margin-bottom:1rem}
.lead-img{margin:0 auto;max-width:68rem;padding:0 clamp(0rem,4vw,3.5rem)}.lead-img img{width:100%;aspect-ratio:2/1;object-fit:cover;border-radius:var(--r)}figcaption{padding:.6rem 0}
.cols{display:grid;grid-template-columns:14rem minmax(0,42rem);gap:3.5rem;max-width:68rem;margin:0 auto;padding:1.4rem clamp(1.1rem,4vw,3.5rem) 2rem}.toc{position:sticky;top:1.5rem;align-self:start;margin-top:2.6rem;font-size:.95rem}.toc ol{padding-left:1.1rem;margin:0}.toc a{color:inherit;text-decoration:none}.toc a:hover{text-decoration:underline}.fh{font-weight:700;margin-bottom:.5rem}.prose>h2:first-child{margin-top:2.4rem}
.more{max-width:72rem;margin:0 auto;padding:1rem clamp(1.1rem,4vw,3.5rem) 3rem}
details{border-bottom:1px solid var(--line);padding:1rem 0}summary{cursor:pointer;font-weight:700}details p{margin:.7rem 0 0}
.find{display:block;font-weight:700;max-width:30rem}input,textarea{display:block;width:100%;margin-top:.4rem;font:inherit;color:inherit;background:var(--field);border:1px solid var(--edge);border-radius:var(--r);padding:.7rem .9rem}
.wa{display:grid;grid-template-columns:repeat(auto-fit,minmax(12rem,1fr));gap:1.2rem;max-width:44rem;margin:1.5rem 0 2rem}.wa .wide{grid-column:1/-1}.wa button{justify-self:start;font:inherit;font-weight:700;background:var(--btn);color:var(--btnt);border:0;border-radius:var(--r);padding:.85rem 1.6rem;cursor:pointer}
footer{background:var(--fb);color:var(--ft);padding:3rem clamp(1.1rem,4vw,3.5rem) 1.6rem}footer a{color:inherit}.foot{display:grid;grid-template-columns:1fr 1.3fr;gap:3rem;max-width:72rem;margin:0 auto}.foot ul{list-style:none;padding:0;margin:0}.credit{max-width:72rem;margin:2rem auto 0}
#bar{position:fixed;top:0;left:0;height:4px;width:0;background:var(--accent);z-index:5}
@media(max-width:820px){#menu{display:block}.top{flex-wrap:wrap}.top nav{display:none;flex-basis:100%;flex-direction:column;gap:.2rem;margin:0}.top nav.open{display:flex}.cols{grid-template-columns:minmax(0,1fr);gap:0}.toc{position:static;margin-top:1rem}.foot{grid-template-columns:1fr;gap:1.6rem}figcaption{padding:.6rem 1.1rem}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
"""
THEMES = {
"dusk": """:root{--head:'Marcellus',Georgia,serif;--body:'Karla',system-ui,sans-serif;--hw:400;--bg:#fbf6f0;--ink:#2a2233;--link:#9a3b12;--accent:#e8792b;--line:#e3d5c8;--soft:#f4e6d8;--field:#fff;--edge:#a08c7c;--btn:#2b2447;--btnt:#fff;--fb:#221c3a;--ft:#f3e7dc;--r:4px}
.hero{position:relative;color:#fff;background:#221c3a}.hi img{width:100%;height:min(72vh,42rem);object-fit:cover}.ht{position:absolute;inset:auto 0 0;z-index:1;padding:7rem clamp(1.1rem,4vw,3.5rem) 2.6rem;background:linear-gradient(transparent,rgba(27,20,48,.88) 62%)}.ht .lead{max-width:40rem;margin:1rem 0 0}.t-about .hi img,.t-contact .hi img,.t-blog .hi img{height:min(56vh,30rem)}
""",
"coast": """:root{--head:'Bricolage Grotesque',system-ui,sans-serif;--body:'Figtree',system-ui,sans-serif;--hw:700;--bg:#fff;--ink:#10292e;--link:#04606c;--accent:#ffc53d;--line:#cfe0e1;--soft:#e4f3f3;--field:#fff;--edge:#6f9093;--btn:#04606c;--btnt:#fff;--fb:#063f49;--ft:#e4f3f3;--r:18px}
.top{background:#063f49;color:#fff}.hero{background:#063f49;color:#fff;display:grid;grid-template-columns:1.05fr 1fr;gap:3rem;align-items:center;padding:2.2rem clamp(1.1rem,4vw,3.5rem) 0}.ht{padding-bottom:3rem}.ht .lead{margin:1.3rem 0 0}.hi{align-self:end;margin-bottom:-3.5rem}.hi img{width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:18px}.hero+.prose{padding-top:4.5rem}@media(max-width:820px){.hero{grid-template-columns:1fr;gap:0}.ht{padding-bottom:1.8rem}}
""",
"notebook": """:root{--head:'Archivo Narrow',system-ui,sans-serif;--body:'Source Sans 3',system-ui,sans-serif;--hw:700;--bg:#eef1ea;--ink:#1f2a22;--link:#2c5a34;--accent:#c2452d;--line:#c4cdbd;--soft:#dfe6d7;--field:#fafbf8;--edge:#76836f;--btn:#1f2a22;--btnt:#fff;--fb:#1f2a22;--ft:#e6ebe0;--r:0px}
.top{border-bottom:1px solid var(--line)}.hero{max-width:72rem;margin:0 auto;padding:3rem clamp(1.1rem,4vw,3.5rem) 0}.ht{display:grid;grid-template-columns:1.4fr 1fr;gap:3rem;align-items:end;margin-bottom:2rem}.ht .lead{margin:0}.hi img{width:100%;aspect-ratio:3/1;object-fit:cover}.cards{grid-template-columns:1fr;gap:0}.card a{display:grid;grid-template-columns:13rem 1fr;gap:1.8rem;padding:1.5rem 0;border-top:1px solid var(--line)}.card .tag{margin-top:0}.card h3{font-size:1.6rem}@media(max-width:820px){.ht{grid-template-columns:1fr;gap:1.1rem}.card a{grid-template-columns:7rem 1fr;gap:1rem}.card h3{font-size:1.25rem}.hi img{aspect-ratio:3/2}}
"""}

JS = """(function(){
var m=document.getElementById('menu'),n=document.getElementById('nav');
m.addEventListener('click',function(){var o=n.classList.toggle('open');m.setAttribute('aria-expanded',o)});
var f=document.getElementById('find');
if(f)f.addEventListener('input',function(){var q=f.value.trim().toLowerCase();document.querySelectorAll('.card').forEach(function(c){c.hidden=!!q&&c.dataset.text.indexOf(q)<0})});
var b=document.getElementById('bar');
if(b)addEventListener('scroll',function(){var h=document.documentElement;b.style.width=100*h.scrollTop/(h.scrollHeight-h.clientHeight)+'%'},{passive:true});
var w=document.getElementById('wa');
if(w)w.addEventListener('submit',function(e){e.preventDefault();var d=new FormData(w);
var t='Hello, my name is '+d.get('name')+'. '+(d.get('date')?'Travel date: '+d.get('date')+'. ':'')+'Travellers: '+d.get('people')+'. '+d.get('msg');
window.open('https://wa.me/212601666821?text='+encodeURIComponent(t),'_blank','noopener')});
})();
"""

def images():
    from PIL import Image, ImageOps
    (OUT / "img").mkdir(parents=True, exist_ok=True)
    for p in PAGES:
        big = OUT / "img" / (p["file"] + ".jpg")
        if big.exists():
            continue
        req = urllib.request.Request(MAIN + "assets/img/" + p["src"] + ".jpg", headers={"User-Agent": "Mozilla/5.0 (site builder)"})
        data = urllib.request.urlopen(req, timeout=60).read()
        im = ImageOps.exif_transpose(Image.open(BytesIO(data))).convert("RGB")
        ImageOps.fit(im, (1200, 800), Image.LANCZOS).save(big, quality=80, optimize=True, progressive=True)
        ImageOps.fit(im, (600, 400), Image.LANCZOS).save(OUT / "img" / (p["file"] + "-600.jpg"), quality=78, optimize=True, progressive=True)

def main():
    OUT.mkdir(exist_ok=True)
    bad = []
    for p in PAGES:
        h = build(p)
        n = h.count('<a href="' + MAIN)
        words = len(re.findall(r"\w+", plain(p["body"])))
        print("%-46s links=%d title=%d desc=%d words=%d" % (path(p), n, len(p["title"]), len(p["desc"]), words))
        if n != 3:
            bad.append("%s has %d links" % (path(p), n))
        if len(p["title"]) > 62 or not 110 <= len(p["desc"]) <= 160:
            bad.append("%s title/description length" % path(p))
        d = OUT if p["type"] == "home" else OUT / p["slug"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(h, "utf8")
    nf = dict(BY["home"], title="Page not found | " + S["name"], h1="This page does not exist")
    (OUT / "404.html").write_text(layout(nf, '<div class="prose wide"><h1>This page does not exist</h1><p>The link may be old. Try one of these guides instead.</p>%s</div>' % cards(POSTS), [], "noindex"), "utf8")
    (OUT / "style.css").write_text(CSS + THEMES[S["theme"]], "utf8")
    (OUT / "script.js").write_text(JS, "utf8")
    (OUT / "favicon.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="6" fill="%s"/><circle cx="21" cy="11" r="4" fill="%s"/><path d="M0 26Q9 12 17 21T32 20V32H0Z" fill="%s"/></svg>' % tuple(S["icon"].split()), "utf8")
    (OUT / ".nojekyll").write_text("")
    sm = "".join("<url><loc>%s</loc><lastmod>%s</lastmod><image:image><image:loc>%s/img/%s.jpg</image:loc></image:image></url>\n" % (url(p), DATE, ROOT, p["file"]) for p in PAGES)
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n' + sm + "</urlset>\n", "utf8")
    maps = [ROOT + "/sitemap.xml"] + S.get("othermaps", "").split()
    (OUT / "robots.txt").write_text("User-agent: *\nAllow: /\n\n" + "".join("Sitemap: %s\n" % m for m in maps), "utf8")
    (OUT / "llms.txt").write_text("# %s\n\n> %s\n\n" % (S["name"], S["tagline"]) + "".join("- [%s](%s): %s\n" % (p["h1"], url(p), p["desc"]) for p in PAGES), "utf8")
    if S.get("indexnow"):
        if not BASE:
            (OUT / (S["indexnow"] + ".txt")).write_text(S["indexnow"])
        host = S["origin"].split("//")[1]
        Path("indexnow.json").write_text(json.dumps({"host": host, "key": S["indexnow"], "keyLocation": S["origin"] + "/" + S["indexnow"] + ".txt", "urlList": [url(p) for p in PAGES]}))
    if bad:
        print("\n".join(bad))
        sys.exit(1)
    if "--no-images" not in sys.argv:
        images()

main()
