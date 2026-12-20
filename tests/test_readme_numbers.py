import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import check_readme  # noqa: E402


def test_readme_matches_results():
    assert check_readme.check() == {}
