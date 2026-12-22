"""The docs against the code where a script can compare them, the docs lens's deterministic
part (ADR-008): the area catalogues' inputs against the published tool schemas
(REQ-001-URS-F004), every requirement ID the docs cite against the specs, and the
configuration guide's Required and Default columns against what Enterich does without the
variable (REQ-002-PRS-NF005)."""

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlsplit

import pytest

from enterich import tools
from enterich.config import KNOWN, ConfigError, Settings, load
from harness import inventory
from tests.fakes.settings import ENV

ROOT = Path(__file__).resolve().parents[2]
SPECS = ROOT / "docs" / "specs"
GUIDE = ROOT / "docs" / "guides" / "configuration.md"
SNAPSHOT = ROOT / "tests" / "snapshots" / "tools.json"

CATALOGUE_ROW = re.compile(r"^\| `([a-z_]+)` \| (.*?) \| ")
NAME = re.compile(r"`([a-z_]+)`")
REQUIRED = re.compile(r"\*\*`([a-z_]+)`\*\*")
VARIABLE_ROW = re.compile(r"^\| `ENTERICH_([A-Z_]+)` \| (yes|no) \| ([^|]*) \|")


def catalogue() -> dict[str, tuple[set[str], set[str]]]:
    """Each operation's top-level inputs and the required ones, from its area spec's first
    table row: names in the nested rows (in brackets) and in remarks (in parentheses) are
    no top-level inputs; a required input is bold."""
    found: dict[str, tuple[set[str], set[str]]] = {}
    for spec in sorted(SPECS.glob("req-*.md")):
        for line in spec.read_text(encoding="utf-8").splitlines():
            row = CATALOGUE_ROW.match(line)
            if row is None or row.group(1) in found:
                continue
            top = re.sub(r"\(.*?\)", "", re.sub(r"\\\[.*?\\\]", "", row.group(2)))
            found[row.group(1)] = (set(NAME.findall(top)), set(REQUIRED.findall(top)))
    return found


# REQ-001-D256
def test_each_operations_inputs_in_its_catalogue_are_its_published_schemas() -> None:
    published: list[dict[str, Any]] = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    listed = catalogue()
    assert sorted(t["name"] for t in published) == sorted(n for n in listed if n in tools.names())
    for tool in published:
        schema = tool["inputSchema"]
        inputs, required = listed[tool["name"]]
        assert sorted(inputs) == sorted(schema["properties"]), tool["name"]
        assert sorted(required) == sorted(schema.get("required", [])), tool["name"]


def cited_docs() -> list[Path]:
    """The docs that say what Enterich does now: archived backlog items and the changelog
    keep the IDs of their day."""
    docs = [p for p in (ROOT / "docs").rglob("*.md") if "archive" not in p.parts]
    return sorted([*docs, ROOT / "README.md", ROOT / "SECURITY.md", ROOT / "AGENTS.md"])


def test_every_requirement_id_the_docs_cite_is_in_a_spec() -> None:
    known = {r.id for r in inventory.requirements()}
    unknown = [
        f"{doc.relative_to(ROOT)}: {cited}"
        for doc in cited_docs()
        for cited in sorted(set(inventory.ID.findall(doc.read_text(encoding="utf-8"))))
        if cited not in known
    ]
    assert unknown == []


RANGE = re.compile(
    rf"(?:{inventory.ID.pattern})\s+(?:to|through|until)\s+(?:{inventory.ID.pattern})"
)


def test_requirement_ids_are_cited_by_name_never_as_a_range() -> None:
    """So that a search for an ID finds every mention (the specs index, IDs)."""
    code = [p for part in ("src", "tests") for p in (ROOT / part).rglob("*.py")]
    ranges = [
        f"{path.relative_to(ROOT)}: {' '.join(found.split())}"
        for path in [*cited_docs(), *sorted(code)]
        for found in RANGE.findall(path.read_text(encoding="utf-8"))
    ]
    assert ranges == []


NEXT_KEY = re.compile(r"^\| \*\*Next case key\*\* \| D(\d{3,}) \|$", re.M)


def keyed() -> dict[str, tuple[int, list[inventory.Requirement]]]:
    """The specs whose cases have keys, by ID (`REQ-003`): the number of the header's next
    key, and the product requirements. A spec without the header's row has no keys yet."""
    found: dict[str, tuple[int, list[inventory.Requirement]]] = {}
    for spec in sorted(SPECS.glob("req-*.md")):
        if following := NEXT_KEY.search(spec.read_text(encoding="utf-8")):
            prs = [r for r in inventory.requirements() if r.spec == spec.name and "-PRS-" in r.id]
            found[spec.name[:7].upper()] = (int(following[1]), prs)
    return found


def case_keys() -> set[str]:
    return {key for _, prs in keyed().values() for r in prs for key in r.keys}


def test_each_case_of_a_keyed_spec_has_a_key_of_its_own_and_names_no_test() -> None:
    for spec, (following, prs) in keyed().items():
        keys = [key for r in prs for key in r.keys]
        assert [r.id for r in prs if not r.dod] == [], f"{spec}: without a case"
        assert [r.id for r in prs if len(r.keys) != len(r.dod)] == [], f"{spec}: without a key"
        assert len(set(keys)) == len(keys), f"{spec}: a key given twice"
        assert max(int(key.rpartition("D")[2]) for key in keys) < following, spec
        named = [case for r in prs for case in r.dod if re.search(r"`(?:test_|Test)\w+`", case)]
        assert named == [], f"{spec}: names a test"


def test_every_case_key_cited_exists() -> None:
    code = [p for part in ("src", "tests") for p in (ROOT / part).rglob("*.py")]
    known = case_keys()
    unknown = [
        f"{path.relative_to(ROOT)}: {key}"
        for path in [*cited_docs(), *sorted(p for p in code if p not in inventory.LEFT_OUT)]
        for key in sorted(set(inventory.CASE.findall(path.read_text(encoding="utf-8"))))
        # A placeholder in the rules (AGENTS.md, the specs index) until its spec has keys
        if key not in known and key[:7] in keyed()
    ]
    assert unknown == []


def test_a_test_cites_each_case() -> None:
    """In a comment line above what it proves, except a case marked "(inspection)"."""
    comments = "\n".join(
        line
        for path in (ROOT / "tests").rglob("*.py")
        if path not in inventory.LEFT_OUT
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.lstrip().startswith("# REQ-")
    )
    cited = set(inventory.CASE.findall(comments))
    uncited = [
        f"{key}: {case}"
        for _, prs in keyed().values()
        for r in prs
        for key, case in zip(r.keys, r.dod, strict=True)
        if not case.endswith("(inspection)") and key not in cited
    ]
    assert uncited == []


def variables() -> list[tuple[str, bool, str]]:
    rows = [VARIABLE_ROW.match(line) for line in GUIDE.read_text(encoding="utf-8").splitlines()]
    return [(r.group(1), r.group(2) == "yes", r.group(3).strip()) for r in rows if r]


def unset(name: str) -> Settings:
    return load({k: v for k, v in ENV.items() if k != f"ENTERICH_{name}"}, tools.names())


def shown(value: object) -> str:
    """A setting as the guide writes its default."""
    if isinstance(value, tuple):
        return ",".join(str(v) for v in cast("tuple[object, ...]", value))
    return str(getattr(value, "key", value))


# Defaults the guide gives in words, each as what the setting is without the variable
IN_WORDS: dict[str, Callable[[Settings], bool]] = {
    "all operations": lambda s: s.tools == tools.names(),
    "no limit": lambda s: s.max_drafts_per_hour is None,
    "host of `ENTERICH_ERPNEXT_URL`": lambda s: s.erpnext_host == urlsplit(s.erpnext_url).netloc,
}


@pytest.mark.parametrize(("name", "required", "default"), variables(), ids=lambda v: str(v))
def test_the_guides_required_and_default_columns_are_what_enterich_does(
    name: str, required: bool, default: str
) -> None:
    if required:
        with pytest.raises(ConfigError, match=f"ENTERICH_{name}: required"):
            unset(name)
        assert default == ""
        return
    settings = unset(name)
    if default in IN_WORDS:
        assert IN_WORDS[default](settings)
    else:
        assert default == f"`{shown(getattr(settings, name.lower()))}`"


# REQ-002-D095
def test_the_guide_has_one_row_for_each_variable() -> None:
    names = [name for name, _, _ in variables()]
    assert sorted(names) == sorted(KNOWN)
