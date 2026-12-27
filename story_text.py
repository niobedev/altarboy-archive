"""Turns a page's HTML into Markdown that renders exactly like the original.

The source pages have stray and invented tags, and use characters Markdown
gives a meaning to, so everything is escaped and written out explicitly.
"""

import re
import sys

from bs4 import BeautifulSoup, Comment, NavigableString

# Unclosed <p> tags nest, one level per paragraph
sys.setrecursionlimit(20000)

TAGS = "a|b|big|blockquote|br|center|cite|code|dd|div|dl|dt|em|font|form|h[1-6]|hr|i|iframe|img|input|li|ol|p|script|small|span|strong|sub|sup|table|tbody|td|th|tr|tt|u|ul"
VOID = ["br", "hr", "img"]
BLOCKS = {"blockquote", "center", "dd", "div", "dl", "dt", "h1", "h2", "h3", "h4", "h5", "h6", "li", "ol", "p", "table", "td", "tr", "ul"}
STYLES = {"b": "b", "strong": "b", "i": "i", "em": "i", "cite": "i", "u": "u"}
BYLINE = re.compile(r"(?!.*(?:e-?mail at|contacted|https?:|copied from|based on))"
                    r"(?:[\w ©,-]{0,30}\b)?"
                    r"(?:submit\w*|written|fiction|story|review(?:ed)?|posted|compiled|guestbook entry|report provided)?[^:.]{0,24}?\bby\b\s*:?.{1,110}$", re.I)
BREAK, PARAGRAPH = object(), object()


def page_parts(text):
    """Splits a page into (title, byline, body, footer), each as HTML."""
    start = re.search(r"<body[^>]*>", text, re.I)
    body = text[start.end():] if start else text
    body = re.sub(r"</?(?:body|html)[^>]*>", "", body, flags=re.I)
    body = re.sub(r"<h3>\s*Short cuts to:.*?</h3>", "", body, count=1, flags=re.I | re.S)

    footer = ""
    updated = re.search(r"(?:<[^>]+>\s*)*(?:Page\s+)?last\s+up\w*\s+[\w/-]*\d.{0,200}$", body, re.I | re.S)
    end = updated.start() if updated else len(body)
    rule = list(re.finditer(r"<hr[^>]*>", body[:end], re.I))
    if rule and len(re.sub(r"<[^>]+>|\s+", " ", body[rule[-1].end():end])) < 700 and \
            re.search(r"\[\s*(?:Back|Return|Story|More|Next|See)|>\s*(?:Back|Return)\b", body[rule[-1].end():end], re.I):
        end = rule[-1].start()
    body, footer = body[:end], body[end:]

    title = byline = ""
    heading = re.search(r"<h([1-3])[^>]*>(.*?)</h\1[^>]*>", body, re.I | re.S)
    if heading and len(heading[2]) < 400:
        title = heading[2]
        rest = body[heading.end():]
        first = re.match(r"(?:\s|<p>|<center>)*(?:(?!<p[\s>]|<table).){0,600}", rest, re.I | re.S)[0]
        lines = re.split(r"(<br[^>]*>|</h\d>|(?:</[ib]>\s*)+)", first, flags=re.I)
        for i, line in enumerate(lines):
            if BYLINE.match(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", line)).strip()):
                byline = line
                rest = "".join(lines[:i] + lines[i + 2:]) + rest[len(first):]
                break
        body = body[:heading.start()] + "<p>" + rest
    return title, byline, body, footer


def is_part_link(label):
    """"[ Story continues in part 2 ]", "Back to Chapter 1": the series box replaces these."""
    return bool(re.search(r"continue|conclude|next|\bprevious (?:part|chapter)|\b(?:back|return|go) to (?:the )?(?:part|chapter|book|day|first|prev)", label, re.I))


def story_element(html, link=lambda href: href):
    """The page body as a tree. link() gives the address to use, or None to keep only the text."""
    # Damaged tags such as <p.> and <b<i>
    html = re.sub(r"<(/?)(p|br|b|i)[.,;]+>", r"<\1\2>", html, flags=re.I)
    html = re.sub(r"<(/?)(p|br|b|i|hr)(?=<)", r"<\1\2>", html, flags=re.I)
    html = re.sub(r"<pre[^>]*>(.*?)(?:</pre>|$)", lambda m: "<p>" + re.sub(r"\r?\n", "<br>", m[1].strip()) + "<p>", html, flags=re.I | re.S)
    # Leftovers of word processors, and heads that were pasted into the body
    html = re.sub(r"<(head|title|style)\b[^>]*>.*?</\1>|</?(?:head|title|meta|dir|o:p|link|!doctype)\b[^>]*>", "", html, flags=re.I | re.S)
    # Authors write <grin>; only real tags are markup
    html = re.sub(rf"<(?!/?(?:{TAGS})(?:[\s/>])|!--)", "&lt;", html, flags=re.I)
    story = BeautifulSoup(balance_styles(html), "html.parser")
    for tag in story.find_all(["script", "iframe", "form"]):
        tag.decompose()
    # Text sometimes ends up inside tags that can't have any
    for tag in reversed(story.find_all(VOID)):
        for child in reversed(list(tag.contents)):
            tag.insert_after(child.extract())
    # Pictures show real people and were not archived
    for img in story.find_all("img"):
        alt = re.sub(r"\s+", " ", img.get("alt", "")).strip()
        named = alt and not re.search(r"\.(?:jpe?g|gif|png)\b|^\W*$|^[\w-]*\d[\w-]*$", alt, re.I)
        note = story.new_tag("i")
        note.string = f"[picture: {alt}]" if named else "[picture]"
        img.replace_with(note)
    for a in story.find_all("a"):
        href = a.get("href")
        target = link(href.strip()) if href else None
        if target:
            a["href"] = target
        else:
            a.unwrap()
    return story


def balance_styles(html):
    """Rewrites bold and italic tags so each one is closed where it was meant to be.

    Common slips: "<em>word<em>", and an <em> that is never closed.
    """
    parts = re.split(r"(<!--.*?-->|</?[a-zA-Z][^>]*>)", html, flags=re.S)
    kinds = []
    for part in parts:
        tag = re.match(r"<(/?)(\w+)", part)
        name = tag[2].lower() if tag else ""
        kinds.append((name, STYLES.get(name) if name in ("b", "strong", "i", "em") else None, bool(tag and tag[1])))

    def closes_later(at, style):
        return next((closing for _, s, closing in kinds[at + 1:] if s == style), False)

    out, is_open, breaks = [], {"b": False, "i": False}, 0
    for at, (part, (name, style, closing)) in enumerate(zip(parts, kinds)):
        if style:
            if closing or not is_open[style]:
                is_open[style] = not closing
            else:
                before = "".join(parts[max(0, at - 1):at])[-1:]
                after = "".join(parts[at + 1:at + 2])[:1]
                if before.strip() and before != ">" and not after.isalnum():
                    is_open[style] = False
            continue
        if name == "br" or name in BLOCKS:
            breaks += 1 if name == "br" else 2
            if breaks >= 2:
                for s in is_open:
                    is_open[s] = is_open[s] and closes_later(at, s)
        elif not name and part.strip() and not part.startswith("<!--"):
            breaks = 0
            for s in is_open:
                part = f"<{s}>{part}</{s}>" if is_open[s] else part
        out.append(part)
    return "".join(out)


def tokens(node, styles=frozenset(), href=None, quote=0):
    """Flattens the tree into text runs, line breaks and paragraph ends."""
    for child in node.children:
        if isinstance(child, Comment):
            continue
        if isinstance(child, NavigableString):
            yield re.sub(r"[ \t\r\n\f]+", " ", str(child)), styles, href, quote
            continue
        name = child.name
        if name == "br":
            yield BREAK
        elif name == "hr":
            yield PARAGRAPH
            yield "---", frozenset({"rule"}), None, quote
            yield PARAGRAPH
        elif name in BLOCKS:
            yield PARAGRAPH
            if name == "li":
                yield "• ", styles, None, quote
            heading = {"b"} if re.fullmatch(r"h\d", name) else set()
            yield from tokens(child, styles | heading, href, quote + (name == "blockquote"))
            yield PARAGRAPH
        else:
            style = {STYLES[name]} if name in STYLES else set()
            link = child.get("href", "").strip() if name == "a" else ""
            yield from tokens(child, styles | style, link or href, quote)


def paragraphs(story):
    """Lists of lines; a line is a list of text runs."""
    lines, breaks = [[]], 0
    for token in tokens(story):
        if token is BREAK or token is PARAGRAPH:
            breaks = 2 if token is PARAGRAPH else breaks + 1
            continue
        if not token[0].strip():
            if not breaks and token[0]:
                lines[-1].append(token)
            continue
        if breaks >= 2:
            yield lines
            lines = [[]]
        elif breaks:
            lines.append([])
        breaks = 0
        lines[-1].append(token)
    yield lines


def escape(text):
    text = re.sub(r"([\\`*_\[\]<>~|])", r"\\\1", text)
    return re.sub(r"&(?=#?\w+;)", "&amp;", text)


def escape_start(line):
    """Stops a line from becoming a list, heading or rule."""
    line = re.sub(r"^([#+=-])", r"\\\1", line)
    return re.sub(r"^(\d+)([.)])", r"\1\\\2", line)


def mark(text, styles, before, after):
    """Emphasis marks if Markdown would accept them here, HTML tags otherwise."""
    if "u" in styles:
        text = f"<u>{text}</u>"
    if not styles & {"b", "i"}:
        return text
    word = re.compile(r"\w")
    fits = (not before or before.isspace() or (word.match(text) and not word.match(before) and before != "*")) and \
           (not after or after.isspace() or (word.match(text[-1]) and not word.match(after) and after != "*"))
    if fits:
        if "b" in styles:
            text = f"**{text}**"
        return f"_{text}_" if "i" in styles else text
    for style, tag in (("i", "em"), ("b", "strong")):
        if style in styles:
            text = f"<{tag}>{text}</{tag}>"
    return text


def render_line(line):
    runs = []
    for text, styles, href, _ in line:
        # Spaces go outside the emphasis, where Markdown needs them
        core = text.strip()
        plain = frozenset()
        parts = [(text, plain, href)] if not core else [
            (text[:len(text) - len(text.lstrip())], plain, None),
            (core, styles, href),
            (text[len(text.rstrip()):], plain, None),
        ]
        for part in parts:
            if not part[0]:
                continue
            if runs and runs[-1][1:] == part[1:]:
                runs[-1] = (runs[-1][0] + part[0], *part[1:])
            elif len(runs) > 1 and runs[-1][0].isspace() and runs[-2][1:] == part[1:]:
                space = runs.pop()[0]
                runs[-1] = (runs[-1][0] + space + part[0], *part[1:])
            else:
                runs.append(part)
    while runs and runs[0][0].isspace():
        runs.pop(0)
    while runs and runs[-1][0].isspace():
        runs.pop()
    out = ""
    for i, (text, styles, href) in enumerate(runs):
        if i == 0:
            text = text.lstrip()
        if i == len(runs) - 1:
            text = text.rstrip()
        if "rule" in styles:
            return "---"
        before = runs[i - 1][0][-1] if i else ""
        after = runs[i + 1][0][0] if i + 1 < len(runs) else ""
        # Two emphasised runs touching each other would merge their marks
        if i and runs[i - 1][1]:
            before = "*"
        if i + 1 < len(runs) and runs[i + 1][1]:
            after = "*"
        text = re.sub(r" {2,}", " ", text)
        body = escape(text)
        if i == 0 and not styles and not href:
            body = escape_start(body)
        body = mark(body, styles, before, after)
        if href:
            body = f"[{body}](<{href}>)"
        out += body
    return out


def story_markdown(html, link=lambda href: href):
    out = []
    for lines in paragraphs(story_element(html, link)):
        rendered = [r for r in map(render_line, lines) if r]
        if not rendered:
            continue
        quote = "> " * min(run[3] for line in lines for run in line)
        block = "\\\n".join(rendered)
        if quote:
            block = "\n".join(quote + part for part in block.split("\n"))
            if out and out[-1].startswith("> "):
                block = out.pop() + "\n>\n" + block
        out.append(block)
    return "\n\n".join(out)
