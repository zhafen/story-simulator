"""What scripts/build_how_graph.sh --branch compares, per repository.

Runs the real script on three throwaway checkouts, with a stand-in for
`uv` that records the commits built instead of building a graph.

Components
----------
- how: How is the choice of commits behind a change view checked?
- how_parent: story_sim_project_tooling_tests
"""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "build_how_graph.sh"
REPOS = ("emc2p", "iacs", "story-simulator")
# `uv run --project DIR python SCRIPT ...`: a build writes each repo's commit, the overlay writes [old, new].
UV = """#!/usr/bin/env python3
import json, subprocess, sys
script, args = sys.argv[5], sys.argv[6:]
if script.endswith("diff_trees.py"):
    got = [json.load(open(p)) for p in args[1:3]]
else:
    got = {r: subprocess.check_output(["git", "-C", r, "log", "-1", "--format=%%s"], text=True).strip() for r in %r}
json.dump(got, open(args[0], "w"))
""" % (REPOS,)


def _git(repo, *args):
    """Run a git command in `repo`, failing on error.

    Components
    ----------
    - how_parent: test_build_how_graph
    """
    subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@example.com", "-c", "user.name=T", *args], check=True, capture_output=True)


@pytest.fixture
def built(tmp_path):
    """Three checkouts on branch `work`, one commit past main; only emc2p has `joined`, one commit past `work`.

    Components
    ----------
    - how_parent: test_build_how_graph
    """
    for r in REPOS:
        repo, origin = tmp_path / r, tmp_path / f"{r}.git"
        subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
        subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
        _git(repo, "remote", "add", "origin", str(origin))
        for branch in ("main", "work", "joined") if r == "emc2p" else ("main", "work"):
            _git(repo, "checkout", "-q", "-B", branch)
            _git(repo, "commit", "-q", "--allow-empty", "-m", branch)
            _git(repo, "push", "-q", "origin", branch)
        _git(repo, "checkout", "-q", "work")
    (tmp_path / "story-simulator/scripts").mkdir()
    script = shutil.copy(SCRIPT, tmp_path / "story-simulator/scripts")
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin/uv").write_text(UV)
    (tmp_path / "bin/uv").chmod(0o755)

    def run(*args):
        out = tmp_path / "out.json"
        subprocess.run(["bash", script, "--branch", "joined", str(out), *args], check=True, capture_output=True,
                       env={**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}"})
        return json.loads(out.read_text())

    return run


def test_a_branch_is_compared_with_where_it_left_the_working_branch(built):
    """A repository without the branch shows no change."""
    assert built() == [dict.fromkeys(REPOS, "work"), {**dict.fromkeys(REPOS, "work"), "emc2p": "joined"}]


def test_since_main_a_repository_without_the_branch_shows_the_working_branch(built):
    """Everything since main, in every repository."""
    assert built("main") == [dict.fromkeys(REPOS, "main"), {**dict.fromkeys(REPOS, "work"), "emc2p": "joined"}]


def test_a_branch_starts_from_nothing_but_main(built):
    """Any other start is an error."""
    with pytest.raises(subprocess.CalledProcessError):
        built("yesterday")
