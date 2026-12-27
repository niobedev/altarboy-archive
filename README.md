# Altarboy Story Archive

[![Build and Publish](https://github.com/niobedev/altarboy-archive/actions/workflows/build-and-publish.yml/badge.svg)](https://github.com/niobedev/altarboy-archive/actions/workflows/build-and-publish.yml)
![License](https://img.shields.io/badge/License-BSD_3--Clause-blue.svg)

A serverless web archive of [Altairboy's Chastity Belt Site](https://tpe.serve101.org/altarboy/newstuff.php) (1996–2018).

**Live Website:** https://altarboy.housetoral.uk

> 🔞 This site contains adult content intended for mature audiences only.

> **This is a frozen archive.** The original site is no longer updated, so there is no automatic sync.
> The site is rebuilt only when something in this repository changes.

## What was left out

Pictures, contact details of the people who wrote in, personal ads, and pages that mention minors in a
sexual context. The files in `pages/` have contact details removed too.

## Project structure

```
pages/                  # The original pages, without contact details
categories.json         # Pages sorted into a category by hand
sections.json           # Which menu page(s) of the original site each page was in
website/                # Hugo static site
  content/stories/      # Fiction; the front page lists only these
  content/reviews/      # Product reviews
  content/letters/      # Letters and experiences
  content/home-built/   # Home-built designs
  content/information/  # Link lists, FAQs, makers and catalogs
  layouts/              # Custom templates (kept close to utopiastories-archive)
  data/series.yaml      # Which pages form a series, in reading order
save_pages.py           # Copies downloaded pages into pages/, hiding contact details
convert_to_markdown.py  # pages/ → website/content
story_text.py           # Page HTML → Markdown that reads like the original
check_site.py           # Checks links and series in a built site
.github/workflows/
  check-site.yml        # Builds and checks other branches without publishing
  build-and-publish.yml # Runs on push to main: build → deploy to Pages → release
```

## Development

Needs Python 3 and [Hugo Extended](https://gohugo.io/installation/) 0.146+.

```bash
git clone --recurse-submodules https://github.com/niobedev/altarboy-archive.git
cd altarboy-archive
make convert   # pages/ → website content
make check     # build the site, then check every internal link and series
cd website && hugo server
```

## License & Copyright

The tooling is licensed under the [BSD-3-Clause License](LICENSE). **Stories and letters are copyrighted
by their respective authors.** This archive exists for preservation only.
