"""Text extraction for the Tamarind Bank policy pages (Level 7).

Tamarind Bank is fictional, made up for the Data Engineering Workbook. Its
pages are simple HTML: a <main> with one <h1> title, then <h2> section
headings, each followed by paragraphs. Everything outside <main> (the menu,
the footer with its timestamp) is left out, because it isn't the policy.
"""

import re
from html.parser import HTMLParser


class _PolicyParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_main = False
        self.tag = None
        self.title = ""
        self.sections = []  # [heading, text]

    def handle_starttag(self, tag, attrs):
        if tag == "main":
            self.in_main = True
        elif self.in_main and tag in ("h1", "h2", "p"):
            self.tag = tag
            if tag == "h2":
                self.sections.append(["", ""])

    def handle_endtag(self, tag):
        if tag == "main":
            self.in_main = False
        if tag == self.tag:
            self.tag = None

    def handle_data(self, data):
        if not self.in_main or self.tag is None:
            return
        if self.tag == "h1":
            self.title += data
        elif self.tag == "h2" and self.sections:
            self.sections[-1][0] += data
        elif self.tag == "p" and self.sections:
            self.sections[-1][1] += data + " "


def squash(text):
    """Collapse runs of spaces and line breaks into one space."""
    return re.sub(r"\s+", " ", text).strip()


def extract(html):
    """Return {"title": ..., "sections": [(heading, text), ...]} from a policy page."""
    p = _PolicyParser()
    p.feed(html)
    return {
        "title": squash(p.title),
        "sections": [(squash(h), squash(t)) for h, t in p.sections],
    }


def extract_text(html):
    """The page's policy text as one string: title, then each heading and its text."""
    doc = extract(html)
    lines = [doc["title"]]
    for heading, text in doc["sections"]:
        lines.append(heading)
        lines.append(text)
    return "\n".join(lines)
