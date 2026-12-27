"""Turns pages/ into Hugo pages: website/content/{stories,reviews,home-built,letters,information}."""

import collections
import glob
import json
import os
import re
from datetime import date
from urllib.parse import urljoin

import yaml
from bs4 import BeautifulSoup

from story_text import is_part_link, page_parts, story_markdown

SOURCE = "https://tpe.serve101.org/altarboy/"
TARGET = "website/content"
# Every address the site has had
OLD_HOMES = re.compile(r"^https?://(?:www\.)?(?:tpe\.serve101\.org/altarboy|tpe\.com/~altarboy|(?:www\.)?io\.com/~altair)/?", re.I)
# What replaces the old menu pages
MENUS = {"fiction.htm": "/stories/", "reviews.htm": "/reviews/", "homebilt.htm": "/home-built/",
         "male.htm": "/tags/male/", "f-index.htm": "/tags/female/", "other.htm": "/tags/either/"}
# Category of a page: set by hand in categories.json, else the first of these it was listed under, else a letter
CATEGORIES = {"Fiction": "stories", "Reviews": "reviews", "Home Built": "home-built"}
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def story_id(name):
    return re.sub(r"\.(?:html?|txt|php)$", "", name.lower()).replace("__", "-").replace("/", "-")


def category(sid, sections, by_hand):
    return by_hand.get(sid) or next((folder for name, folder in CATEGORIES.items() if name in sections), "letters")


def plain(html):
    if "<" in html or "&" in html:
        html = BeautifulSoup(html, "html.parser").get_text(" ")
    return re.sub(r"\s+", " ", html).strip()


def page_date(name, footer):
    """(date, precision) from "Page last updated 05-Jun-14", or from the file name."""
    text = plain(footer)
    m = re.search(r"last\s+up\w*\s+(\d{2,4})-(\w{3})\w*-(\d{1,2})", text, re.I)
    us = re.search(r"last\s+up\w*\s+(\d{1,2})/(\d{1,2})/(\d{2,4})", text, re.I)
    named = re.match(r"nt(\d\d)(0[1-9]|1[0-2])", name)
    nineties = re.match(r"not([89])(0[1-9]|1[0-2])", name)
    try:
        if m and m[2].lower() in MONTHS:
            year, day = int(m[1]) % 100, int(m[3])
            if 18 < year < 96:  # written the other way round
                year, day = day, year
            return date(year + (1900 if year > 90 else 2000), MONTHS.index(m[2].lower()) + 1, day), None
        if us:
            year = int(us[3])
            return date(year if year > 99 else year + 1900, int(us[1]), int(us[2])), None
    except ValueError:
        pass
    if named:
        return date(2000 + int(named[1]), int(named[2]), 1), "month"
    if nineties:
        return date(1990 + int(nineties[1]), int(nineties[2]), 1), "month"
    return date(1997, 1, 1), "year"


def author(byline):
    name = re.split(r"\bby\b\s*:?", plain(byline), flags=re.I)[-1]
    name = re.sub(r"\[email hidden\]|\s*\(\s*\)", "", name).strip(" -–:,;<>\"'")
    if plain(byline).lower().startswith("submitted from"):
        return "Anonymous"
    if re.fullmatch(r"anon\w*\.?|a\. nonymous|unknown|name withheld|", name, re.I):
        return "Anonymous"
    if name.lower() in ("ab", "altairboy", "altarboy"):
        return "Altairboy"
    # The author line sometimes runs on into the text
    return re.split(r"\s+(?:Chapter \d|What is |Editing by)|, (?:slave to|maintained by|translation by)", name, flags=re.I)[0]


def main():
    names = {os.path.basename(p): p for p in glob.glob("pages/*")}
    ids = {name.lower().replace("__", "/"): story_id(name) for name in names}
    assert len(set(ids.values())) == len(names), "two pages would share an address"
    with open("sections.json", encoding="utf-8") as f:
        sections = json.load(f)

    with open("categories.json") as f:
        by_hand = {sid: folder for folder, sids in json.load(f).items() for sid in sids}
    page_ids = {name: ids[name.lower().replace("__", "/")] for name in names}
    folders = {sid: category(sid, sections.get(name, []), by_hand) for name, sid in page_ids.items()}

    stories, authors = {}, collections.defaultdict(collections.Counter)
    for name, path in names.items():
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        here = SOURCE + name.replace("__", "/")

        def link(href):
            url = urljoin(here, href).split("#")[0]
            if url == here:
                return None
            if not OLD_HOMES.match(url):
                return href if re.match(r"https?://\w", href) else None
            page = OLD_HOMES.sub("", url).lower()
            if page in MENUS:
                return MENUS[page]
            return f"/{folders[ids[page]]}/{ids[page]}/" if page in ids else None

        title, byline, body, footer = page_parts(text)
        head = re.search(r"<title>(.*?)</title>", text, re.I | re.S)
        # Links to other parts are in the series box
        body = re.sub(r"<a\s[^>]*>((?:(?!</a>).){0,120})</a>(?:\s*<br>)?", lambda m: "" if is_part_link(plain(m[1])) and len(plain(m[1])) < 80 else m[0], body, flags=re.I | re.S)
        text_body = story_markdown(body, link)
        more = []
        for a in BeautifulSoup(footer, "html.parser").find_all("a", href=True):
            label = re.sub(r"\s+", " ", a.get_text(" ")).strip(" []")
            target = link(a["href"].strip())
            if label and target and target not in MENUS.values() and not is_part_link(label):
                more.append(f"[{label}](<{target}>)")
        if more:
            text_body += "\n\n---\n\n" + "\\\n".join(more)

        day, precision = page_date(name.lower(), footer or text)
        meta = {"original_url": here, "title": plain(title) or plain(head[1] if head else "") or story_id(name)}
        if byline:
            meta["authors"] = [author(byline)]
            authors[meta["authors"][0].lower()][meta["authors"][0]] += 1
        meta["tags"] = [s for s in sections.get(name, []) if s not in CATEGORIES]
        meta["date"] = day
        if precision:
            meta["date_precision"] = precision
        stories[story_id(name)] = (meta, text_body)

    for folder in {*CATEGORIES.values(), "letters", "information"}:
        os.makedirs(f"{TARGET}/{folder}", exist_ok=True)
        for old in glob.glob(f"{TARGET}/{folder}/*.md"):
            if folders.get(os.path.basename(old)[:-3]) != folder and not old.endswith("_index.md"):
                os.remove(old)
    for sid, (meta, text_body) in stories.items():
        if "authors" in meta:  # one spelling per author
            meta["authors"] = [authors[meta["authors"][0].lower()].most_common(1)[0][0]]
        with open(f"{TARGET}/{folders[sid]}/{sid}.md", "w", encoding="utf-8") as f:
            f.write("---\n" + yaml.dump(meta, sort_keys=False, allow_unicode=True) + "---\n\n" + text_body + "\n")
    print(f"Converted {len(stories)} pages")


if __name__ == "__main__":
    main()
