# Personal homepage of Made Widhi Surya Atman

Plain static site (HTML + CSS, no framework), served by GitHub Pages at
<https://mwsatman.github.io>. Same page structure and URLs as the earlier Hugo site
(Home, /research/<topic>/, /publication/<paper>/), plus /teaching/ and /cv/. The Hugo version is in the git history (commit `11bbd3e`).

## What to edit

| File | What it is |
|---|---|
| `src/home.html` | Home page: photo, bio, interests, education, contact (HTML) |
| `src/teaching.html`, `src/cv.html` | Teaching and CV pages (HTML); add more in `PAGES` at the top of build.py |
| `src/layout.html` | Frame shared by all pages: header, menu, footer |
| `style.css` | All styling (colours at the top; dark mode follows the visitor's system) |
| `data/research.toml` | Research topics: title, image, summary, key results with paper labels |
| `data/projects.toml` | Research projects: list on the CV page (`show_in_cv = false` hides it) and "Related projects" on topic pages |
| `data/news.toml` | News on the home page |
| `data/extras.toml` | Per paper, matched by DOI: label (e.g. `RAL2024a`), page address (`slug`), PDF/code/video links, image, `selected = true` (★, "selected only" filter) |
| `img/` | Photo, research images, favicon (keep images ≤ ~1000 px wide) |

Generated (don't edit by hand): `index.html`, `404.html`, `research/`, `publication/`, `teaching/`, `cv/`,
and `data/publications.bib` (from Zotero).

## Update the site

1. Papers: in Zotero, keep **My Publications** up to date, then `python zotero_export.py`
   (reads a copy of `~/Zotero/zotero.sqlite`, writes `data/publications.bib`).
2. `python build.py` (Python 3.11+, no packages). It prints `ok: …` and warns about
   extras/labels that don't match a paper.
3. Preview: `python -m http.server 8000` in this folder, open <http://localhost:8000>.
4. Commit and push to `main`. `.github/workflows/publish.yaml` uploads the files as they are
   to GitHub Pages (no build on GitHub). Live after about a minute.

### Extras for a paper (`data/extras.toml`)

```toml
["10.1109/tac.2026.1234567"]     # the DOI; use the BibTeX key if there is no DOI
label = "TAC2026"                # tag before the title; research.toml refers to it
slug = "atman-2026"              # optional: page /publication/atman-2026/ (made automatically if left out)
pdf = "https://..."
code = "https://github.com/..."
video = "https://youtu.be/..."
image = "img/some-figure.webp"   # optional picture on the paper page
```

### News (`data/news.toml`)

```toml
[[news]]
date = "2026-12"
text = "Our paper on X was accepted to [ICRA 2027](https://...)."

```
