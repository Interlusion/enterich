"""What the code in `src/` never does, read from its text. Not among the unit tests: mutmut
runs those on a copy whose lines it changed."""

import re
from pathlib import Path

PACKAGE = Path(__file__).parents[2] / "src" / "enterich"


# REQ-002-D096
def test_only_the_entry_point_reads_the_environment_and_only_for_the_settings() -> None:
    reads = {
        (path.relative_to(PACKAGE).as_posix(), line.strip())
        for path in PACKAGE.rglob("*.py")
        for line in path.read_text(encoding="utf-8").splitlines()
        if re.search(r"os\.environ|getenv", line)
    }
    assert reads == {("__main__.py", "settings = load(os.environ, tools.names())")}
