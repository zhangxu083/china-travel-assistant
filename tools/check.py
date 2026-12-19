#!/usr/bin/env python3

import os
from pathlib import Path
import re
import sys
import unicodedata
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parent.parent
REFERENCES = ROOT / "skills" / "china-travel-assistant" / "references"
INDEX = REFERENCES / "index.md"
ROUTES = REFERENCES / "routes"

PRIVATE_NAME = re.compile(
    r"(^|[._-])(?:transcripts?|verbatim|extracted|ocr|raw|private|source[-_]pdfs?)([._-]|$)",
    re.IGNORECASE,
)
PRIVATE_PATH = re.compile(
    r"file:///|(?:^|[^\w/])/(?:Users/|home/|private/|tmp/|var/folders/)|"
    r"[A-Z]:[\\/](?:Users|Documents and Settings)[\\/]|"
    r"(?:^|[(/\s])guides/(?:raw|transcripts?)/",
    re.IGNORECASE,
)
PHONE = re.compile(
    r"(?<!\d)(?:"
    r"(?:\+?86[ -]?)?1[3-9]\d[ -]?\d{4}[ -]?\d{4}|"
    r"(?:(?:\+?86[ -]?)?(?:\(0\d{2,3}\)|0\d{2,3}[ -]))\d{7,8}|"
    r"[48]00[ -]?\d{3}[ -]?\d{4}"
    r")(?!\d)"
)
PDF = re.compile(r"data:application/pdf|%PDF-\d|JVBERi0|^\s*#+\s+PDF\s+第\s*\d+\s*页", re.I)
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*?)(?:[ \t]+#+[ \t]*)?$")
INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")
DESTINATION = r'(?:<([^<>]*)>|((?:\\.|[^\s()<>\\]|\([^()\n]*\))*))'
INLINE_LINK = re.compile(
    r"(?<!\\)\[(?:\\.|[^\[\]\\]|\[[^\[\]]*\])*\]\(\s*"
    + DESTINATION
    + r"""(?:\s+(?:"[^"]*"|'[^']*'|\([^)]*\)))?\s*\)"""
)
LINK_DEFINITION = re.compile(r"^ {0,3}\[([^\]]+)\]:\s*" + DESTINATION + r"(?=\s|$)")
REFERENCE_LINK = re.compile(r"(?<!\\)\[([^\]]+)\](?:\[([^\]]*)\])?(?![\[(])")


def markdown_lines(lines):
    fence = ""
    for number, line in enumerate(lines, 1):
        match = FENCE.match(line)
        if fence:
            if match and match[1].startswith(fence) and not match[2].strip():
                fence = ""
            yield number, ""
        elif match and (match[1][0] == "~" or "`" not in match[2]):
            fence = match[1]
            yield number, ""
        else:
            yield number, line


def heading_slug(title):
    title = re.sub(r"!?(\[([^\]]+)\])\([^)]+\)", r"\2", title)
    title = re.sub(r"<[^>]*>", "", title)
    return "".join(
        "-" if char == " " else char
        for char in title.strip().lower()
        if char in " -_" or unicodedata.category(char)[0] in "LMN"
    )


def headings(lines):
    for number, line in lines:
        match = HEADING.match(line)
        if match:
            yield number, len(match[1]), match[2].strip()


def anchors(lines):
    used = set()
    for _, _, title in headings(lines):
        base = heading_slug(title)
        slug = base
        suffix = 1
        while slug in used:
            slug = f"{base}-{suffix}"
            suffix += 1
        used.add(slug)
    return used


def public_documents(errors):
    documents = {}
    for folder, directories, files in os.walk(ROOT):
        if Path(folder) == ROOT:
            for entries in (directories, files):
                if ".git" in entries:
                    entries.remove(".git")
        for name in list(directories) + files:
            path = Path(folder) / name
            relative = path.relative_to(ROOT)
            if path.is_symlink():
                errors.append(f"{relative}: symlink in public repository")
            elif (
                path.suffix.lower() == ".pdf"
                or PRIVATE_NAME.search(name)
                or relative.parts[:4] == ("skills", "china-travel-assistant", "references", "local")
            ):
                errors.append(f"{relative}: private material or PDF in public repository")
            elif name in directories:
                continue
            elif path != Path(__file__).resolve():
                content = path.read_bytes()
                if content.startswith(b"%PDF-"):
                    errors.append(f"{relative}: PDF content in public repository")
                lines = content.decode("utf-8", errors="replace").splitlines()
                for number, line in enumerate(lines, 1):
                    line = unquote(line)
                    for pattern, issue in (
                        (PRIVATE_PATH, "private path"),
                        (PHONE, "phone number"),
                        (PDF, "embedded PDF"),
                    ):
                        if pattern.search(line):
                            errors.append(f"{relative}:{number}: {issue} in public repository")
                if path.suffix.lower() == ".md":
                    documents[path] = list(markdown_lines(lines))
            if name in directories:
                directories.remove(name)
    return documents


def local_links(documents, errors):
    document_anchors = {path: anchors(lines) for path, lines in documents.items()}
    links = {}
    for source, lines in documents.items():
        lines = [(number, INLINE_CODE.sub("", line)) for number, line in lines]
        references = {
            " ".join((label or text).casefold().split())
            for _, line in lines
            if not LINK_DEFINITION.match(line)
            for text, label in REFERENCE_LINK.findall(INLINE_LINK.sub("", line))
        }
        destinations = set()
        for number, line in lines:
            definition = LINK_DEFINITION.match(line)
            used = True
            if definition:
                label, angle, bare = definition.groups()
                used = " ".join(label.casefold().split()) in references
                candidates = [(angle, bare)]
            else:
                candidates = [match.groups() for match in INLINE_LINK.finditer(line)]
            for angle, bare in candidates:
                raw = angle if angle is not None else re.sub(r"\\(.)", r"\1", bare)
                try:
                    url = urlsplit(raw)
                except ValueError:
                    errors.append(f"{source.relative_to(ROOT)}:{number}: invalid link target")
                    continue
                if url.scheme or url.netloc:
                    continue
                fragment = unquote(url.fragment)
                if url.path:
                    target = (source.parent / unquote(url.path)).resolve()
                else:
                    target = source
                location = f"{source.relative_to(ROOT)}:{number}"
                if not target.is_relative_to(ROOT) or not target.exists():
                    errors.append(f"{location}: broken local link {raw!r}")
                elif fragment and fragment not in document_anchors.get(target, set()):
                    errors.append(f"{location}: missing anchor {fragment!r} in {target.relative_to(ROOT)}")
                elif used:
                    destinations.add((target, fragment))
        links[source] = destinations
    return links


def check_routes(documents, links, errors):
    card_titles = {}
    route_files = [path for path in documents if path.is_relative_to(ROUTES)]
    if not route_files:
        errors.append("no public route cards found")
    if INDEX not in documents:
        errors.append("missing public destination index")
    index_links = links.get(INDEX, set())
    for path in route_files:
        cards = [(number, title) for number, level, title in headings(documents[path]) if level == 2]
        if not cards:
            errors.append(f"{path.relative_to(ROOT)}: route file has no level-two card headings")
        for number, title in cards:
            location = f"{path.relative_to(ROOT)}:{number}"
            slug = heading_slug(title)
            if slug in card_titles:
                errors.append(f"{location}: duplicate route heading {title!r} (also {card_titles[slug]})")
            card_titles[slug] = location
            if (path, slug) not in index_links:
                errors.append(f"{location}: route heading {title!r} is missing from the index")
    return len(card_titles)


def main():
    errors = []
    documents = public_documents(errors)
    links = local_links(documents, errors)
    count = check_routes(documents, links, errors)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Checked {len(documents)} Markdown files and {count} indexed route cards.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
