"""A shell script's entry node is not an id it shares with other scripts.

Every script gets a ``<file id>__entry`` node. The partner search read that as a
path-salted copy of the id ``_entry``, so one changed script re-extracted every
other script, and their dependants, without the cache.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from tests.test_incremental_id_collision import _LLM_ENV_KEYS, _shape, _touch


def _update(project: Path) -> str:
    env = {k: v for k, v in os.environ.items() if k not in _LLM_ENV_KEYS}
    env["GRAPHIFY_BACKEND"] = "none"
    result = subprocess.run(
        [sys.executable, "-m", "graphify", "update", "."],
        cwd=project, capture_output=True, text=True, env=env,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def _write(root: Path, names: list[str]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for name in names:
        fn = "fn_" + name.replace(".", "_")
        (root / name).write_text(
            f"#!/usr/bin/env bash\n{fn}() {{ echo hi; }}\n{fn}\n", encoding="utf-8"
        )


def test_one_changed_script_is_the_only_one_extracted(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    _write(project, ["one.sh", "two.sh", "three.sh"])
    _update(project)
    _touch(project / "one.sh")
    assert "0/1 files served from cache" in _update(project)


def test_an_edited_script_keeps_its_calls_into_an_unchanged_library(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    (project / "lib").mkdir(parents=True)
    (project / "cr").mkdir()
    (project / "lib" / "tmp.sh").write_text(
        "#!/usr/bin/env bash\nscratch_root() { echo /x; }\n", encoding="utf-8"
    )
    (project / "cr" / "t.sh").write_text(
        '#!/usr/bin/env bash\nDIR="$(cd "$(dirname "$0")" && pwd)"\n'
        '. "$DIR/../lib/tmp.sh"\nroot="$(scratch_root)"\n',
        encoding="utf-8",
    )
    _update(project)
    full = _shape(project)
    _touch(project / "cr" / "t.sh")
    assert "0/1 files served from cache" in _update(project)
    assert _shape(project) == full


def test_scripts_that_really_share_an_id_are_still_extracted_together(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    _write(project, ["run.sh", "run.bash", "other.sh"])
    _update(project)
    _touch(project / "run.sh")
    assert "0/2 files served from cache" in _update(project)

    full = tmp_path / "full"
    _write(full, ["run.sh", "run.bash", "other.sh"])
    _touch(full / "run.sh")
    _update(full)
    assert _shape(project) == _shape(full)
