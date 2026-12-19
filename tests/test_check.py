import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
SKILL = Path("skills/china-travel-assistant")
MANIFEST = SKILL / "SKILL.md"
CODEX = SKILL / "agents/openai.yaml"
REFERENCES = SKILL / "references"
SOURCES = REFERENCES / "official-sources.md"
INDEX = REFERENCES / "index.md"
ROUTES = REFERENCES / "routes"
NORTHEAST = ROUTES / "northeast.md"


def copy_fixture(source, destination):
    public_names = {
        Path("."): {"README.md", "CONTRIBUTING.md", "LICENSE", "skills", "examples", "tools", "tests"},
        Path("examples"): {"behavior-checks.md", "hangzhou-three-days.md"},
        Path("tools"): {"check.py"},
        Path("tests"): {"test_check.py"},
        SKILL.parent: {SKILL.name},
        SKILL: {MANIFEST.name, "agents", "references"},
        CODEX.parent: {CODEX.name},
        REFERENCES: {INDEX.name, SOURCES.name, "routes"},
    }
    index = source / INDEX
    if index.resolve() == index and index.is_file():
        public_names[ROUTES] = set(
            re.findall(r"\]\(routes/([a-z0-9-]+\.md)#", index.read_text(encoding="utf-8"))
        )

    def ignore(folder, names):
        return set(names) - public_names.get(Path(folder).relative_to(source), set())

    shutil.copytree(source, destination, symlinks=True, ignore=ignore)


class RepositoryCheckTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.repo = Path(directory.name).resolve() / "repo"
        copy_fixture(ROOT, self.repo)

    def check(self, *args):
        return subprocess.run(
            [sys.executable, str(self.fixture_file(Path("tools/check.py"))), *args],
            cwd=self.repo,
            capture_output=True,
            text=True,
            timeout=15,
        )

    def rejects(self, message, *args, code=1):
        result = self.check(*args)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertIn(message, result.stderr)

    def fixture_file(self, path):
        target = self.repo / path
        self.assertEqual(target.resolve(), target, f"fixture path must not follow a symlink: {path}")
        return target

    def read(self, path):
        return self.fixture_file(path).read_text(encoding="utf-8")

    def write(self, path, content):
        self.fixture_file(path).write_text(content, encoding="utf-8")

    def test_public_repository(self):
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)
        count = re.search(r"(\d+) indexed route cards", result.stdout)
        self.assertIsNotNone(count, result.stdout)
        self.assertGreaterEqual(int(count[1]), 125)
        self.assertNotIn("overdue", result.stdout)

    def test_required_files(self):
        for path in (MANIFEST, CODEX, INDEX, SOURCES):
            with self.subTest(path=path):
                content = self.read(path)
                (self.repo / path).unlink()
                try:
                    self.rejects("missing")
                finally:
                    self.write(path, content)

    def test_invalid_skill_metadata(self):
        content = self.read(MANIFEST)
        for header, message in (
            ("name: [broken\n", "invalid YAML"),
            ("- china-travel-assistant\n", "expected a YAML mapping"),
            ("name: wrong-skill\ndescription: 旅行计划\n", "name must be china-travel-assistant"),
            ("name: china-travel-assistant\n", "description must be a nonempty string"),
            ("name: china-travel-assistant\ndescription: '  '\n", "description must be a nonempty string"),
            ("name: china-travel-assistant\ndescription: [旅行计划]\n", "description must be a nonempty string"),
        ):
            with self.subTest(header=header):
                self.write(MANIFEST, "---\n" + header + "---" + content.split("---", 2)[2])
                self.rejects(message)
        self.write(MANIFEST, content.removeprefix("---\n"))
        self.rejects("missing YAML front matter")
        invalid_version, count = re.subn(r"(?m)^  version: .+$", "  version: 3", content, count=1)
        self.assertEqual(count, 1)
        self.write(MANIFEST, invalid_version)
        self.rejects("metadata.version must be a version string")

    def test_invalid_codex_metadata(self):
        for yaml_text, message in (
            ("interface: [broken\n", "invalid YAML"),
            ("- interface\n", "expected a YAML mapping"),
            ("interface: null\n", "interface must be a mapping"),
            ("interface:\n  display_name: false\n", "interface.display_name must be a nonempty string"),
        ):
            with self.subTest(yaml_text=yaml_text):
                self.write(CODEX, yaml_text)
                self.rejects(message)

    def test_duplicate_yaml_keys(self):
        skill = self.read(MANIFEST)
        codex = self.read(CODEX)
        for case, path, content in (
            ("manifest name", MANIFEST, skill.replace("name:", "name: wrong-skill\nname:", 1)),
            ("manifest version", MANIFEST, skill.replace("  version:", "  version: 2\n  version:", 1)),
            ("Codex interface", CODEX, "interface: []\n" + codex),
            ("Codex prompt", CODEX, codex.replace(
                "  default_prompt:",
                '  "default_prompt": "用 $china-travel-assistant culture=international 规划"\n  default_prompt:',
                1,
            )),
        ):
            with self.subTest(case=case):
                original = self.read(path)
                try:
                    self.write(path, content)
                    self.rejects(f"{path}: duplicate YAML key")
                finally:
                    self.write(path, original)

    def test_yaml_merge_with_explicit_override(self):
        codex = self.read(CODEX)
        self.write(CODEX, codex.replace("interface:\n", "interface:\n  <<: {display_name: Default}\n", 1))
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_public_culture_contract(self):
        for path in (MANIFEST, Path("README.md")):
            content = self.read(path)
            for original, replacement in (
                ("省略或留空时默认用 `cn`", "省略或留空时默认用 `international`"),
                ("省略或留空时默认用 `cn`", "省略时默认用 `cn`"),
                ("`culture=international`", "`culture=overseas`"),
            ):
                with self.subTest(path=path, change=replacement):
                    self.assertIn(original, content)
                    self.write(path, content.replace(original, replacement))
                    self.rejects("culture contract")
            self.write(path, content)

    def test_codex_default_prompt(self):
        content = self.read(CODEX)
        self.assertIn("culture=cn", content)
        self.write(CODEX, content.replace("culture=cn", "culture=international"))
        self.rejects("default_prompt must select culture=cn")

    def test_codex_default_prompt_requires_the_full_skill_name(self):
        content = self.read(CODEX)
        invocation = "$china-travel-assistant "
        self.assertIn(invocation, content)
        self.write(CODEX, content.replace(invocation, "$china-travel-assistant-old ", 1))
        self.rejects("default_prompt must select culture=cn and invoke the skill")

    def test_empty_or_missing_route_sections(self):
        content = self.read(NORTHEAST)
        for section, replacement in (("走法", "- **走法** "), ("取舍", "")):
            with self.subTest(section=section):
                changed, count = re.subn(rf"^- \*\*{section}\*\* .*", replacement, content, count=1, flags=re.M)
                self.assertEqual(count, 1)
                self.write(NORTHEAST, changed)
                self.rejects(f"哈尔滨: missing nonempty {section}")

    def test_index_membership(self):
        content = self.read(INDEX)
        link = " · [哈尔滨](routes/northeast.md#哈尔滨)"
        self.assertIn(link, content)
        self.write(INDEX, content.replace(link, ""))
        self.rejects("route heading '哈尔滨' is missing from the index")

    def test_route_baseline(self):
        self.write(NORTHEAST, re.sub(r"\n## 哈尔滨\n.*?(?=\n## )", "\n", self.read(NORTHEAST), flags=re.S))
        self.write(INDEX, self.read(INDEX).replace(" · [哈尔滨](routes/northeast.md#哈尔滨)", ""))
        self.rejects("expected at least 125 indexed route cards")

    def test_broken_link_and_anchor(self):
        content = self.read(MANIFEST)
        self.write(MANIFEST, content + "\n[missing](references/nonexistent.md)\n[anchor](references/index.md#nonexistent)\n")
        self.rejects("broken local link")
        self.rejects("missing anchor")

    def test_required_source_links(self):
        for path in (MANIFEST, INDEX, REFERENCES / "routes/east.md"):
            with self.subTest(path=path):
                content = self.read(path)
                self.assertIn("official-sources.md", content)
                self.write(path, re.sub(r"\[[^\]]+\]\([^)]*official-sources\.md[^)]*\)", "查询入口", content))
                self.rejects("missing link to official-sources.md")
                self.write(path, content)

    def test_invalid_official_source_rows(self):
        content = self.read(SOURCES)
        row = next(line for line in content.splitlines() if "](https://" in line and line.startswith("|"))
        for replacement, message in (
            (row.replace("https://", "http://", 1), "expected one HTTPS link"),
            (re.sub(r"\(https://[^)]+\)", "(https:///missing-host)", row), "expected one HTTPS link"),
            (re.sub(r"\d{4}-\d{2}-\d{2}", "2026-02-29", row), "expected a valid YYYY-MM-DD date"),
            (re.sub(r"\d{4}-\d{2}-\d{2}", "20260228", row), "expected a valid YYYY-MM-DD date"),
            (row[:-1], "invalid source row"),
            ("broken row", "invalid source row"),
            (row + "\n" + row, "duplicate source scope"),
            (row + "\n" + re.sub(r"^\|[^|]*\|", "| 重复入口测试 |", row), "duplicate source URL"),
        ):
            with self.subTest(message=message, row=replacement):
                self.assertNotEqual(row, replacement)
                self.write(SOURCES, content.replace(row, replacement, 1))
                self.rejects(message)

    def test_required_official_source_scopes(self):
        content = self.read(SOURCES)
        for scope in ("北京 · 故宫", "杭州 · 灵隐寺", "厦门 · 鼓浪屿", "敦煌 · 莫高窟"):
            with self.subTest(scope=scope):
                without_scope, count = re.subn(rf"^\| {re.escape(scope)} \|.*\n", "", content, flags=re.M)
                self.assertEqual(count, 1)
                self.write(SOURCES, without_scope)
                self.rejects(f"missing required source scope {scope!r}")

    def test_source_table_header(self):
        content = self.read(SOURCES)
        self.write(SOURCES, content.replace("| 入口检查日 |", "| 日期 |", 1))
        self.rejects("invalid source table header")

    def test_sources_without_rows(self):
        content = self.read(SOURCES)
        self.write(SOURCES, re.sub(r"^\| .*?\]\(https://.*\n", "", content, flags=re.M))
        self.rejects("no source rows")

    def test_source_age_report(self):
        content = self.read(SOURCES)
        rows = [line for line in content.splitlines() if line.startswith("|") and "](https://" in line]
        self.assertGreaterEqual(len(rows), 3)
        checked = re.compile(r"\d{4}-\d{2}-\d{2}")
        content = checked.sub("2030-01-01", content)
        for row, date in zip(rows, ("2029-10-02", "2029-10-03", "2030-01-02")):
            content = content.replace(checked.sub("2030-01-01", row), checked.sub(date, row))
        self.write(SOURCES, content)
        result = self.check("--as-of", "2030-01-01")
        self.assertEqual(result.returncode, 0, result.stderr)
        for row, expected in zip(rows, ("91 days", None, "future")):
            scope = row.split("|")[1].strip()
            matching = [line for line in result.stdout.splitlines() if scope in line]
            if expected is None:
                self.assertEqual(matching, [])
            else:
                self.assertEqual(len(matching), 1, matching)
                self.assertIn(expected, matching[0])
        self.assertIn("1 overdue, 1 future", result.stdout)
        self.rejects("expected a valid YYYY-MM-DD date", "--as-of", "2030-02-29", code=2)

    def test_fixture_copy_preserves_links_without_copying_local_files(self):
        source = self.repo.parent / "source"
        local = source / REFERENCES / "local"
        local.mkdir(parents=True)
        (local / "notes.md").write_text("synthetic notes", encoding="utf-8")
        outside = self.repo.parent / "marker.txt"
        outside.write_text("synthetic marker", encoding="utf-8")
        (source / "README.md").symlink_to(outside)
        destination = self.repo.parent / "copy"
        copy_fixture(source, destination)
        self.assertTrue((destination / "README.md").is_symlink())
        self.assertFalse((destination / REFERENCES / "local").exists())
        (self.repo / "marker.txt").symlink_to(outside)
        with self.assertRaises(AssertionError):
            self.write(Path("marker.txt"), "test replacement")
        self.assertEqual(outside.read_text(encoding="utf-8"), "synthetic marker")

    def test_public_privacy_checks(self):
        for path, content, message in (
            (Path("draft.pdf"), "sample", "private material or PDF"),
            (REFERENCES / "local/fixture.txt", "sample", "private material or PDF"),
            (Path("fixture.txt"), "%PDF" + "-1.5", "PDF content"),
            (Path("fixture.txt"), "%2F" + "Users" + "%2Fexample", "private path"),
            (Path("fixture.txt"), "138" + "0000" + "1234", "phone number"),
        ):
            with self.subTest(message=message, path=path):
                target = self.fixture_file(path)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
                self.rejects(message)
                target.unlink()
                if target.parent.name == "local":
                    target.parent.rmdir()
        (self.repo / "linked.md").symlink_to("README.md")
        self.rejects("symlink in public repository")


if __name__ == "__main__":
    unittest.main()
