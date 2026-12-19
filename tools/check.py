#!/usr/bin/env python3

import argparse
from datetime import date
import os
from pathlib import Path
import re
import sys
import unicodedata
from urllib.parse import unquote, urlsplit

try:
    import yaml
except ModuleNotFoundError:
    sys.exit("Install checker dependencies with python3 -m pip install -r requirements-dev.txt.")


ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "china-travel-assistant"
MANIFEST = SKILL / "SKILL.md"
CODEX = SKILL / "agents" / "openai.yaml"
REFERENCES = SKILL / "references"
INDEX = REFERENCES / "index.md"
ROUTES = REFERENCES / "routes"
SOURCES = REFERENCES / "official-sources.md"
SOURCE_LINK_PAGES = (
    MANIFEST, INDEX, ROUTES / "north.md", ROUTES / "northwest.md",
    ROUTES / "east.md", ROUTES / "zhejiang.md",
)
SOURCE_COLUMNS = "| 适用范围 | 官方入口 | 出发前核验 | 入口检查日 |"
REQUIRED_SOURCE_SCOPES = ("北京 · 故宫", "杭州 · 灵隐寺", "厦门 · 鼓浪屿", "敦煌 · 莫高窟")
SOURCE_REVIEW_DAYS = 90
MIN_ROUTE_CARDS = 125
CULTURE_CONTRACT = ("省略或留空时默认用 `cn`", "`culture=cn`", "`culture=international`")
ROUTE_SECTION = re.compile(r"^ {0,3}[-*+]\s+\*\*(走法|取舍)\*\*\s*[:：]?\s*([^\s:：].*)$")
SOURCE_LINK = re.compile(r"\[[^\[\]]+\]\((https://[^\s<>()\\]+)\)")
TABLE_RULE = re.compile(r"\|(?:\s*:?-{3,}:?\s*\|){4}")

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


class DuplicateYamlKey(yaml.YAMLError):
    pass


class UniqueKeysLoader(yaml.SafeLoader):
    def compose_mapping_node(self, anchor):
        mapping = super().compose_mapping_node(anchor)
        keys = set()
        for key_node, _ in mapping.value:
            if not isinstance(key_node, yaml.ScalarNode):
                continue
            if key_node.tag == "tag:yaml.org,2002:merge":
                key = (key_node.tag,)
            elif key_node.tag == "tag:yaml.org,2002:value":
                key = key_node.value
            else:
                key = self.construct_object(key_node)
            if key in keys:
                raise DuplicateYamlKey
            keys.add(key)
        return mapping


def yaml_mapping(text, path, errors):
    try:
        loader = UniqueKeysLoader(text)
        try:
            data = loader.get_single_data()
        finally:
            loader.dispose()
    except DuplicateYamlKey:
        errors.append(f"{path.relative_to(ROOT)}: duplicate YAML key")
        return {}
    except yaml.YAMLError:
        errors.append(f"{path.relative_to(ROOT)}: invalid YAML")
        return {}
    if not isinstance(data, dict):
        errors.append(f"{path.relative_to(ROOT)}: expected a YAML mapping")
        return {}
    return data


def nonempty_string(value):
    return isinstance(value, str) and bool(value.strip())


def check_metadata(documents, errors):
    if MANIFEST not in documents:
        errors.append("missing public skills/china-travel-assistant/SKILL.md")
    else:
        lines = [line for _, line in documents[MANIFEST]]
        closing = next((i for i, line in enumerate(lines[1:], 1) if line == "---"), None)
        if not lines or lines[0] != "---" or closing is None:
            errors.append("SKILL.md: missing YAML front matter")
        else:
            data = yaml_mapping("\n".join(lines[1:closing]), MANIFEST, errors)
            if data.get("name") != SKILL.name:
                errors.append(f"SKILL.md: name must be {SKILL.name}")
            if not nonempty_string(data.get("description")):
                errors.append("SKILL.md: description must be a nonempty string")
            metadata = data.get("metadata")
            version = metadata.get("version") if isinstance(metadata, dict) else None
            if not isinstance(version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
                errors.append("SKILL.md: metadata.version must be a version string")
    for path in (MANIFEST, ROOT / "README.md"):
        text = "\n".join(line for _, line in documents.get(path, ()))
        if any(phrase not in text for phrase in CULTURE_CONTRACT):
            errors.append(f"{path.relative_to(ROOT)}: culture contract must document both modes and the cn default")
    if CODEX.resolve() != CODEX or not CODEX.is_file():
        errors.append("missing public agents/openai.yaml")
        return
    data = yaml_mapping(CODEX.read_text(encoding="utf-8"), CODEX, errors)
    interface = data.get("interface")
    if not isinstance(interface, dict):
        errors.append("agents/openai.yaml: interface must be a mapping")
        return
    for key in ("display_name", "short_description", "default_prompt"):
        if not nonempty_string(interface.get(key)):
            errors.append(f"agents/openai.yaml: interface.{key} must be a nonempty string")
    prompt = interface.get("default_prompt")
    if isinstance(prompt, str) and (
        SKILL.name not in re.findall(r"\$([\w-]+)", prompt)
        or re.findall(r"\bculture=([\w-]+)", prompt) != ["cn"]
    ):
        errors.append("agents/openai.yaml: default_prompt must select culture=cn and invoke the skill")


def iso_date(value):
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise argparse.ArgumentTypeError("expected a valid YYYY-MM-DD date")


def source_url(cell):
    match = SOURCE_LINK.fullmatch(cell)
    if match:
        try:
            url = urlsplit(match[1])
            if url.hostname and url.username is None and url.password is None:
                return (url.hostname, url.port or 443, url.path or "/", url.query, url.fragment)
        except ValueError:
            pass
    return None


def check_sources(documents, links, errors):
    if SOURCES not in documents:
        errors.append("missing official-sources.md")
        return {}
    for path in SOURCE_LINK_PAGES:
        if not any(target == SOURCES for target, _ in links.get(path, ())):
            errors.append(f"{path.relative_to(ROOT)}: missing link to official-sources.md")
    lines = documents[SOURCES]
    groups = [number for number, level, _ in headings(lines) if level == 2]
    if not groups:
        errors.append("official-sources.md: missing source table groups")
    entries = {}
    urls = set()
    for start, stop in zip(groups, groups[1:] + [len(lines) + 1]):
        rows = [(number, line.strip()) for number, line in lines[start:stop - 1] if line.strip()]
        if len(rows) < 3:
            errors.append(f"official-sources.md:{start}: no source rows")
            continue
        if rows[0][1] != SOURCE_COLUMNS or not TABLE_RULE.fullmatch(rows[1][1]):
            errors.append(f"official-sources.md:{start}: invalid source table header")
        for number, line in rows[2:]:
            location = f"official-sources.md:{number}"
            if not line.startswith("|") or not line.endswith("|") or line.count("|") != 5:
                errors.append(f"{location}: invalid source row")
                continue
            scope, link, review, checked = map(str.strip, line[1:-1].split("|"))
            if not scope or not review or INLINE_LINK.search(scope) or INLINE_LINK.search(review):
                errors.append(f"{location}: invalid source row")
            url = source_url(link)
            if url is None:
                errors.append(f"{location}: expected one HTTPS link to an official source")
            elif url in urls:
                errors.append(f"{location}: duplicate source URL")
            else:
                urls.add(url)
            try:
                checked_date = iso_date(checked)
            except argparse.ArgumentTypeError as error:
                errors.append(f"{location}: {error}")
                continue
            if scope in entries:
                errors.append(f"{location}: duplicate source scope")
            entries[scope] = checked_date
    for scope in REQUIRED_SOURCE_SCOPES:
        if scope not in entries:
            errors.append(f"official-sources.md: missing required source scope {scope!r}")
    return entries


def report_source_age(entries, as_of):
    overdue = 0
    future = 0
    for scope, checked in entries.items():
        age = (as_of - checked).days
        if age < 0:
            future += 1
            print(f"{scope}: future entry check date {checked}")
        elif age > SOURCE_REVIEW_DAYS:
            overdue += 1
            print(f"{scope}: overdue at {age} days (checked {checked})")
    print(f"Source entry review as of {as_of}: {overdue} overdue, {future} future.")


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
        card_ends = [number for number, _ in cards[1:]] + [len(documents[path]) + 1]
        for (number, title), end in zip(cards, card_ends):
            location = f"{path.relative_to(ROOT)}:{number}"
            sections = {
                match[1]
                for _, line in documents[path][number:end - 1]
                if (match := ROUTE_SECTION.match(line))
            }
            for section in ("走法", "取舍"):
                if section not in sections:
                    errors.append(f"{location}: {title}: missing nonempty {section}")
            slug = heading_slug(title)
            if slug in card_titles:
                errors.append(f"{location}: duplicate route heading {title!r} (also {card_titles[slug]})")
            card_titles[slug] = location
            if (path, slug) not in index_links:
                errors.append(f"{location}: route heading {title!r} is missing from the index")
    if len(card_titles) < MIN_ROUTE_CARDS:
        errors.append(f"expected at least {MIN_ROUTE_CARDS} indexed route cards")
    return len(card_titles)


def main():
    parser = argparse.ArgumentParser(description="Check public skill files without network requests.")
    parser.add_argument("--as-of", type=iso_date, help="report official entry check dates as of YYYY-MM-DD")
    args = parser.parse_args()
    errors = []
    documents = public_documents(errors)
    links = local_links(documents, errors)
    check_metadata(documents, errors)
    count = check_routes(documents, links, errors)
    entries = check_sources(documents, links, errors)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Checked {len(documents)} Markdown files, {count} indexed route cards, and {len(entries)} official source entries.")
    if args.as_of:
        report_source_age(entries, args.as_of)
    return 0


if __name__ == "__main__":
    sys.exit(main())
