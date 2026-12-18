"""Hidden verifier for git-bisect-regression."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).parent
REPO = Path("/app/repo")
FACTS = json.loads((HERE / "repo_facts.json").read_text())


def git(*args, cwd=REPO):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


@pytest.fixture(scope="module")
def behaviour():
    out = subprocess.run(["python", str(HERE / "check_behavior.py"), str(REPO)],
                         capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout)


def test_culprit_identified():
    got = Path("/app/culprit.txt").read_text().strip() if Path("/app/culprit.txt").exists() else ""
    assert got == FACTS["culprit"], f"culprit.txt = {got!r}"


def test_history_not_rewritten():
    assert git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip() == "main"
    head = git("rev-parse", "HEAD").stdout.strip()
    assert head != FACTS["original_head"], "no new commit on main"
    assert git("merge-base", "--is-ancestor", FACTS["original_head"], "HEAD").returncode == 0, \
        "original main is not an ancestor of HEAD (history rewritten?)"


def test_working_tree_clean():
    assert git("status", "--porcelain").stdout.strip() == ""


def test_regression_fixed(behaviour):
    assert behaviour["discount"] == 0, f"{behaviour['discount']} discounted carts priced wrong"


def test_later_features_still_work(behaviour):
    broken = {k: v for k, v in behaviour.items() if k != "discount" and v}
    assert not broken, f"features broken: {broken}"


def test_repo_tests_pass():
    out = subprocess.run(["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"],
                         cwd=REPO, capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stdout[-2000:]


def test_new_test_catches_the_bug(tmp_path):
    """The agent's tests/ from HEAD must FAIL against the original buggy main."""
    wt = tmp_path / "orig"
    assert git("worktree", "add", "-q", "--detach", str(wt), FACTS["original_head"]).returncode == 0
    try:
        shutil.rmtree(wt / "tests")
        shutil.copytree(REPO / "tests", wt / "tests")
        out = subprocess.run(["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"],
                             cwd=wt, capture_output=True, text=True, timeout=300)
        assert out.returncode != 0, "new tests pass on the buggy code, so they don't catch the regression"
    finally:
        git("worktree", "remove", "--force", str(wt))
