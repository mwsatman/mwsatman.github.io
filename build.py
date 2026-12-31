#!/usr/bin/env python3
"""Build the homepage from src/ and data/ into plain HTML files.

    python build.py

Sources (edit these):
  src/layout.html         shared page frame (header, menu, footer)
  src/home.html           home page body: profile, bio, contact
  data/news.toml          news on the home page
  data/videos.toml        "Selected videos" on the home page (thumbnails in img/videos/)
  data/research.toml      research topics -> /research/ and /research/<slug>/
  data/projects.toml      research projects -> CV list and "Related projects" on the topic pages
  data/publications.bib   papers (made by zotero_export.py from Zotero "My Publications")
  data/extras.toml        per paper, matched by DOI: label, slug, pdf/code/video links, image
  src/<name>.html         any other page, e.g. src/teaching.html -> /teaching/, src/cv.html -> /cv/

Output (generated, don't edit by hand): index.html, 404.html, research/, publication/, and one folder per src page.
Needs Python 3.11+ and nothing else.
"""
import datetime
import html
import re
import shutil
import sys
import tomllib
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
SRC = ROOT / "src"
ME = "Atman"                     # surname to highlight in author lists
SITE = "Made Widhi Surya Atman"
PAGES = {"teaching": "Teaching", "cv": "CV"}   # src/<name>.html -> /<name>/, menu label (in this order)
GENERATED_DIRS = ("research", "publication") + tuple(PAGES)
SKIP_FIELDS = {"abstract", "file", "keywords", "urldate", "copyright", "ids", "langid",
               "annotation", "shorttitle", "issn", "isbn", "eventtitle", "note"}


# ---------------------------------------------------------------- BibTeX
def parse_bib(text):
    """Minimal BibTeX parser: returns a list of dicts with 'type', 'key' and fields."""
    entries, i = [], 0
    while True:
        at = text.find("@", i)
        if at < 0:
            return entries
        m = re.match(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", text[at:])
        if not m or m.group(1).lower() in ("comment", "string", "preamble"):
            i = at + 1
            continue
        entry = {"type": m.group(1).lower(), "key": m.group(2)}
        i = at + m.end()
        while True:
            fm = re.compile(r"\s*(\w[\w-]*)\s*=\s*").match(text, i)
            if not fm:
                break
            name, i = fm.group(1).lower(), fm.end()
            if text[i] == "{":
                depth, j = 0, i
                while True:
                    if text[j] == "{":
                        depth += 1
                    elif text[j] == "}":
                        depth -= 1
                        if depth == 0:
                            break
                    j += 1
                value, i = text[i + 1:j], j + 1
            elif text[i] == '"':
                j = text.index('"', i + 1)
                value, i = text[i + 1:j], j + 1
            else:
                vm = re.compile(r"[^,}\s]+").match(text, i)
                value, i = vm.group(0), vm.end()
            entry[name] = " ".join(value.split())
            cm = re.compile(r"\s*,").match(text, i)
            if cm:
                i = cm.end()
        close = text.find("}", i)
        i = close + 1 if close >= 0 else len(text)
        entries.append(entry)


ACCENTS = {"'": "\u0301", "`": "\u0300", '"': "\u0308", "^": "\u0302", "~": "\u0303", "c": "\u0327"}


def tex(s):
    """BibTeX value -> plain text (braces, simple accents, dashes)."""
    s = re.sub(r"\\([`'\"^~c])\s*\{?(\w)\}?", lambda m: m.group(2) + ACCENTS[m.group(1)], s)
    s = s.replace("\\&", "&").replace("---", "\u2014").replace("--", "\u2013")
    s = s.replace("{", "").replace("}", "")

    return unicodedata.normalize("NFC", s).strip()


def authors(entry):
    out = []
    for a in re.split(r"\s+and\s+", entry.get("author", "")):
        a = tex(a)
        if "," in a:
            last, first = [p.strip() for p in a.split(",", 1)]
            name = f"{first} {last}"
        else:
            name, last = a, a.split()[-1] if a else ""
        name = html.escape(name)
        out.append(f"<strong>{name}</strong>" if last.split()[-1:] == [ME] else name)
    if len(out) > 2:
        return ", ".join(out[:-1]) + ", and " + out[-1]
    return " and ".join(out)


def bibtex_text(e):
    lines = [f"@{e['type']}{{{e['key']},"]
    for k, v in e.items():
        if k not in ("type", "key", "x") and not k.startswith("_") and k not in SKIP_FIELDS:
            lines.append(f"  {k} = {{{v}}},")
    lines.append("}")
    return "\n".join(lines)


# ---------------------------------------------------------------- helpers
def md(s):
    """Tiny markdown for data files: [text](url), **bold**, *italic*."""
    s = html.escape(s, quote=False)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    return re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)


def load_toml(name):
    p = DATA / name
    return tomllib.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def esc(s):
    return html.escape(str(s))


LAYOUT = (SRC / "layout.html").read_text(encoding="utf-8")
MENU = [("/", "Home"), ("/research/", "Research"), ("/publication/", "Publications")] \
    + [(f"/{n}/", label) for n, label in PAGES.items() if (SRC / f"{n}.html").exists()]


def write_page(rel, title, content, active="", description=""):
    nav = "\n".join(f'    <a href="{u}"{" class=active aria-current=page" if u == active else ""}>{t}</a>'
                    for u, t in MENU)
    page = (LAYOUT.replace("{title}", esc(title))
                  .replace("{description}", esc(description or f"{SITE}, University of Turku"))
                  .replace("{nav}", nav)
                  .replace("{year}", str(datetime.date.today().year))
                  .replace("{content}", content))
    out = ROOT / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")


# ---------------------------------------------------------------- publications
KIND = {"article": "Journal", "inproceedings": "Conference", "conference": "Conference",
        "incollection": "Book chapter", "book": "Book", "phdthesis": "Thesis",
        "mastersthesis": "Thesis", "thesis": "Thesis", "misc": "Preprint", "unpublished": "Preprint"}
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def load_pubs():
    pubs = parse_bib((DATA / "publications.bib").read_text(encoding="utf-8"))
    extras = {k.lower(): v for k, v in load_toml("extras.toml").items()}
    known = {p["key"].lower() for p in pubs} | {p.get("doi", "").lower() for p in pubs if p.get("doi")}
    unknown = set(extras) - known
    if unknown:
        print("warning: extras.toml entries not in publications.bib:", ", ".join(sorted(unknown)))
    slugs = set()
    for p in pubs:
        p["x"] = extras.get(p.get("doi", "").lower()) or extras.get(p["key"].lower(), {})
        p["_year"] = int(re.sub(r"\D", "", p.get("year", "0"))[:4] or 0)
        m = p.get("month", "").lower()[:3]
        p["_month"] = MONTHS.index(m) + 1 if m in MONTHS else (int(m) if m.isdigit() else 0)
    pubs.sort(key=lambda p: (p["_year"], p["_month"], p["key"]), reverse=True)
    for p in sorted(pubs, key=lambda p: not p["x"].get("slug")):    # fixed slugs first
        slug = p["x"].get("slug")
        if not slug:
            first = re.split(r"\s+and\s+", p.get("author", "x"))[0]
            last = tex(first.split(",")[0] if "," in first else first.split()[-1])
            base = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", last).encode("ascii", "ignore")
                          .decode().lower()).strip("-") + f"-{p['_year']}"
            slug, n = base, 0
            while slug in slugs:
                n += 1
                slug = f"{base}-{'abcdefghij'[n - 1]}"
        slugs.add(slug)
        p["slug"] = slug
    return pubs


def title_of(p):
    return p["x"].get("title") or tex(p.get("title", ""))


def venue_of(p):
    return p["x"].get("venue") or tex(p.get("journal") or p.get("booktitle")
                                      or p.get("publisher") or p.get("school", ""))


def link_buttons(p):
    x, doi = p["x"], p.get("doi", "")
    links = [f'<a href="https://doi.org/{esc(doi)}">DOI</a>'] if doi else []
    links += [f'<a href="{esc(x[k])}">{label}</a>' for k, label in
              (("pdf", "PDF"), ("code", "Code"), ("video", "Video")) if x.get(k)]
    return f'<p class="pub-links">{" ".join(links)}</p>' if links else ""


def tag(p):
    return f'<span class="tag">{esc(p["x"]["label"])}</span> ' if p["x"].get("label") else ""


def pub_item(p):
    sel = p["x"].get("selected")
    return "\n".join([
        f'<li class="pub{" selected" if sel else ""}">',
        f'  <p class="pub-title">{tag(p)}<a href="/publication/{p["slug"]}/">{esc(title_of(p))}</a>'
        + (' <span class="star" title="Selected publication">&#9733;</span>' if sel else "") + "</p>",
        f'  <p class="pub-meta">{authors(p)}. <em>{esc(venue_of(p))}</em>, {esc(p.get("year", ""))}.</p>',
        f'  {link_buttons(p)}',
        "</li>"])


def build_publications(pubs):
    papers = [p for p in pubs if KIND.get(p["type"]) != "Thesis"]
    theses = [p for p in pubs if KIND.get(p["type"]) == "Thesis"]
    parts, year = [], None
    for p in papers:
        if p["_year"] != year:
            if year is not None:
                parts.append("</ol>\n</div>")
            year = p["_year"]
            parts.append(f'<div class="year-group">\n<h2 class="year" id="y{year}">{year}</h2>\n<ol class="pubs">')
        parts.append(pub_item(p))
    parts.append("</ol>\n</div>")
    if theses:
        parts.append('<div class="year-group theses">\n<h2 class="year" id="theses">Theses</h2>\n<ol class="pubs">\n'
                     + "\n".join(pub_item(p) for p in theses) + "\n</ol>\n</div>")
    counts = {}
    for p in papers:
        k = KIND.get(p["type"], "Other")
        counts[k] = counts.get(k, 0) + 1
    order = ["Journal", "Conference", "Book chapter", "Book", "Other"]
    n_pre = counts.pop("Preprint", 0)
    summary = ", ".join(f"{counts[k]} {k.lower()}" for k in sorted(counts, key=lambda k: order.index(k) if k in order else 99))
    n_sel = sum(1 for p in papers if p["x"].get("selected"))
    jump = " ".join(f'<a href="#y{y}">{y}</a>' for y in sorted({p["_year"] for p in papers}, reverse=True))
    if theses:
        jump += ' <a href="#theses">Theses</a>'
    filt = (f'<p class="filter"><label><input type="checkbox" id="only-selected"> Show only the {n_sel} selected '
            f'publications (&#9733;)</label></p>\n') if n_sel else ""
    content = (f'<section>\n<h1>Publications</h1>\n'
               f'<p class="muted">{len(papers) - n_pre} peer-reviewed publications ({summary})'
               + (f", {n_pre} preprint{'s' if n_pre > 1 else ''}" if n_pre else "")
               + (f" and {len(theses)} theses" if theses else "") + f'.<br>Jump to: {jump}</p>\n'
               f'<p class="muted">Also on <a href="https://scholar.google.com/citations?user=prk2x00AAAAJ&amp;hl=en">Google Scholar</a> '
               f'and <a href="https://orcid.org/0000-0003-0929-2604">ORCID</a>.</p>\n{filt}'
               + "\n".join(parts) + "\n</section>")
    write_page("publication/index.html", f"Publications · {SITE}", content, "/publication/")

    for p in pubs:
        x = p["x"]
        img = (f'<figure class="paper-figure"><img src="/{esc(x["image"])}" alt=""></figure>'
               if x.get("image") else "")
        abstract = f'<h2>Abstract</h2>\n<p class="abstract">{esc(tex(p["abstract"]))}</p>' if p.get("abstract") else ""
        content = f"""<article class="paper">
<p class="crumbs"><a href="/publication/">Publications</a> / {esc(p.get("year", ""))}</p>
<h1>{tag(p)}{esc(title_of(p))}</h1>
<p class="pub-meta">{authors(p)}</p>
<p class="pub-meta"><em>{esc(venue_of(p))}</em>, {esc(p.get("year", ""))} · {KIND.get(p["type"], "Other")}</p>
{link_buttons(p)}
{img}
{abstract}
<details class="cite"><summary>BibTeX</summary><pre>{esc(bibtex_text(p))}</pre></details>
</article>"""
        write_page(f"publication/{p['slug']}/index.html", f"{title_of(p)} · {SITE}", content,
                   "/publication/", title_of(p))


# ---------------------------------------------------------------- projects
def project_item(p, full=False):
    """One <li>. full (CV) also shows who led it and the amount."""
    title = f'<a href="{esc(p["url"])}">{esc(p["title"])}</a>' if p.get("url") else esc(p["title"])
    funder = esc(p["funder"]) + (f', grant {esc(p["grant"])}' if p.get("grant") else "") + "."
    more = ""
    if full:
        more = "".join(f" <br> {esc(line)}." for line in
                       (p.get("lead"), f'Funding: {p["amount"]}' if p.get("amount") else "") if line)
    return (f'  <li><span class="when">{esc(p["years"])}</span><div><strong>{title}</strong>'
            f'<p>{funder}{more}</p></div></li>')


def projects_cv():
    data = load_toml("projects.toml")
    if not data.get("show_in_cv") or not data.get("project"):
        return ""
    return ('<h2>Participation in research projects</h2>\n<ul class="entries">\n'
            + "\n".join(project_item(p, full=True) for p in data["project"]) + "\n</ul>")


# ---------------------------------------------------------------- research
def build_research(pubs):
    by_label = {p["x"]["label"]: p for p in pubs if p["x"].get("label")}
    topics = load_toml("research.toml").get("topic", [])
    projects = {p["id"]: p for p in load_toml("projects.toml").get("project", [])}
    cards = []
    for t in topics:
        url = f"/research/{t['slug']}/"
        alt = esc(t.get("caption") or t["title"])
        cards.append(f"""<article class="topic">
  <a href="{url}"><img src="/{esc(t['image'])}" alt="{alt}" loading="lazy"></a>
  <div>
    <h2><a href="{url}">{esc(t['title'])}</a></h2>
    <p>{md(t['summary'])}</p>
    <p><a class="more" href="{url}">Read more &rarr;</a></p>
  </div>
</article>""")
        items = []
        for r in t.get("papers", []):
            tags = []
            for lab in r.get("tags", []):
                p = by_label.get(lab)
                if not p:
                    print(f"warning: research.toml ({t['slug']}): no paper with label {lab}")
                tags.append(f'<a class="tag" href="/publication/{p["slug"]}/">{esc(lab)}</a>' if p
                            else f'<span class="tag">{esc(lab)}</span>')
            items.append(f'  <li>{" ".join(tags)} {md(r.get("text", ""))}</li>')
        body = "".join(f"<p>{md(b)}</p>\n" for b in t.get("body", "").split("\n\n") if b.strip())
        caption = f"<figcaption>{esc(t['caption'])}</figcaption>" if t.get("caption") else ""
        results = (f'<h2>Key results</h2>\n<ul class="findings">\n' + "\n".join(items) + "\n</ul>") if items else ""
        for i in t.get("projects", []):
            if i not in projects:
                print(f"warning: research.toml ({t['slug']}): no project with id {i}")
        related = [project_item(projects[i]) for i in t.get("projects", []) if i in projects]
        if related:
            results += '\n<h2>Related projects</h2>\n<ul class="entries">\n' + "\n".join(related) + "\n</ul>"
        content = f"""<article class="topic-page">
<p class="crumbs"><a href="/research/">Research</a></p>
<h1>{esc(t['title'])}</h1>
<figure><img src="/{esc(t['image'])}" alt="{alt}">{caption}</figure>
<p>{md(t['summary'])}</p>
{body}{results}
</article>"""
        write_page(f"research/{t['slug']}/index.html", f"{t['title']} · {SITE}", content, "/research/", t["title"])
    write_page("research/index.html", f"Research · {SITE}",
               '<section>\n<h1>Research</h1>\n' + "\n".join(cards) + "\n</section>", "/research/")


# ---------------------------------------------------------------- home, teaching, 404
def videos_html(pubs):
    vids = load_toml("videos.toml").get("video", [])
    if not vids:
        return ""
    by_label = {p["x"]["label"]: p for p in pubs if p["x"].get("label")}
    cards = []
    for v in vids:
        vid, url = esc(v["id"]), f"https://www.youtube.com/watch?v={esc(v['id'])}"
        if not (ROOT / "img" / "videos" / f"{v['id']}.webp").exists():
            print(f"warning: videos.toml: no thumbnail img/videos/{v['id']}.webp")
        p = by_label.get(v.get("paper", ""))
        if v.get("paper") and not p:
            print(f"warning: videos.toml: no paper with label {v['paper']}")
        paper = f'<a class="tag" href="/publication/{p["slug"]}/">{esc(v["paper"])}</a>' if p else ""
        cards.append(f"""  <li>
    <a class="thumb" href="{url}"><img src="/img/videos/{vid}.webp" width="480" height="270" loading="lazy" alt=""><span class="play" aria-hidden="true">&#9654;</span></a>
    <p><a href="{url}">{esc(v['title'])}</a> {paper}</p>
  </li>""")
    return ('<section id="videos">\n<h2>Selected videos</h2>\n<ul class="videos">\n' + "\n".join(cards)
            + '\n</ul>'
            # + '\n<p class="muted">More on <a href="https://www.youtube.com/@tuni-iines">youtube.com/@tuni-iines</a>.</p>'
            + '\n</section>')


def build_home(pubs):
    items = sorted(load_toml("news.toml").get("news", []), key=lambda n: str(n.get("date", "")), reverse=True)
    news = ""
    if items:
        li = "\n".join(f'  <li><span class="date">{esc(n.get("date", ""))}</span> <span>{md(n.get("text", ""))}</span></li>'
                       for n in items)
        news = f'<section id="news">\n<h2>News</h2>\n<ul class="news">\n{li}\n</ul>\n</section>'
    body = (SRC / "home.html").read_text(encoding="utf-8")
    body = re.sub(r"\A\s*<!--.*?-->\s*", "", body, flags=re.S)     # drop the instructions comment
    body = body.replace("<!-- build:news -->", news).replace("<!-- build:videos -->", videos_html(pubs))
    write_page("index.html", SITE, body, "/",
               f"{SITE}, Assistant Professor in Robotics and Autonomous Systems at the University of Turku.")


def build_pages():
    for name, label in PAGES.items():
        src = SRC / f"{name}.html"
        if src.exists():
            body = re.sub(r"\A\s*<!--.*?-->\s*", "", src.read_text(encoding="utf-8"), flags=re.S)
            body = body.replace("<!-- build:projects -->", projects_cv())
            write_page(f"{name}/index.html", f"{label} · {SITE}", body, f"/{name}/")


def build_404():
    write_page("404.html", f"Page not found · {SITE}",
               '<section>\n<h1>Page not found</h1>\n<p>Try the <a href="/">home page</a>, '
               '<a href="/research/">research</a> or <a href="/publication/">publications</a>.</p>\n</section>')


if __name__ == "__main__":
    for d in GENERATED_DIRS:
        shutil.rmtree(ROOT / d, ignore_errors=True)
    pubs = load_pubs()
    build_home(pubs)
    build_research(pubs)
    build_publications(pubs)
    build_pages()
    build_404()
    print(f"ok: home, {len(load_toml('research.toml').get('topic', []))} research topics, "
          f"{len(pubs)} publications, pages: " + ", ".join(n for n in PAGES if (SRC / f"{n}.html").exists()))
