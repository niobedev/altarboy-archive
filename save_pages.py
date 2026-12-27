"""Copies downloaded pages into pages/, with contact details hidden.

Usage: python3 save_pages.py <folder with the original files>

Email addresses and phone numbers of the people who wrote to the site are
removed here, so neither the website nor this repository contains them.
"""

import os
import re
import sys

EMAIL = re.compile(r"[\w.+-]+(?:@|&#0*64;|%40)[\w-]+(?:\.[\w-]+)+", re.I)
PHONE = re.compile(r"(?<![\w.-])(?:\+?1[-. ])?(?:\(\d{3}\) ?|\d{3}[-. ])\d{3}[-. ]\d{4}(?![\w-])")
# Menus and lists that the archive replaces, forms, and personal ads
SKIP = {"newstuff.php", "newstuf1.htm", "search.htm", "submit.htm", "fiction.htm", "male.htm", "f-index.htm",
        "other.htm", "reviews.htm", "homebilt.htm", "forsale.htm", "wanted.htm", "index.htm", "index.html", "guestbook.html", "female.htm"}


def decode(raw):
    raw = raw.replace(b"\0", b"")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="ignore")


def hide_contacts(text):
    # In a byline the address is the author's name; keep the part before the @
    def byline(match):
        return re.sub(r"(>|\bby:?\s*)([\w.+-]+)@[\w.-]+\w", r"\1\2", match[0], flags=re.I)

    text = re.sub(r"<a\s[^>]*mailto:[^>]*>(.*?)</a>", r"\1", text, flags=re.I | re.S)
    text = re.sub(r"<a\s[^>]*mailto:[^>]*>", "", text, flags=re.I)
    text = re.sub(r"</h[1-3]>.{0,250}", byline, text, count=1, flags=re.I | re.S)
    text = text.replace("10 Tarpon Dr.", "[address hidden]")  # a private home
    text = EMAIL.sub("[email hidden]", text)
    return PHONE.sub("[phone hidden]", text)


def main(source):
    os.makedirs("pages", exist_ok=True)
    saved = 0
    for name in sorted(os.listdir(source)):
        if name in SKIP:
            continue
        with open(os.path.join(source, name), "rb") as f:
            text = hide_contacts(decode(f.read()))
        with open(os.path.join("pages", name), "w", encoding="utf-8", newline="") as f:
            f.write(text)
        saved += 1
    print(f"Saved {saved} pages")


if __name__ == "__main__":
    main(sys.argv[1])
