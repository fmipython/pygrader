"""Unit tests for the similarity check and the group checks flow."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from desktop.main import run_grader
from grader.checks.checks_factory import create_checks, create_group_checks
from grader.checks.similarity_check import SimilarityCheck
from grader.exceptions import CheckError, InvalidConfigError
from grader.grader import Grader
from grader.models.check_result import NonScoredCheckResult

COSIMCHE = "grader.checks.similarity_check.cosimche"
CONFIG = {"checks": [{"name": "similarity", "is_venv_required": False, "max_similarity": 0.8}]}


def fake_cosimche(*pairs: tuple[str, str, float]) -> MagicMock:
    """Build a cosimche replacement, reporting the given (a, b, renamed score) pairs."""
    module = MagicMock(DEFAULT_EXCLUDE_FILES=r"^test_.*\.py$")
    module.load_submissions_from_dict.return_value = ([], [])
    module.compare_all.return_value = [SimpleNamespace(a=a, b=b, renamed=s, raw=0.5, rare=7) for a, b, s in pairs]
    return module


class TestSimilarityCheck:
    """Unit tests for the SimilarityCheck class."""

    def test_01_results_are_mapped_to_submissions(self) -> None:
        """Test that only scores above the limit fail, even when run IDs repeat."""
        # Arrange
        submissions = [("ana", "/a"), ("bob", "/b"), ("bob", "/c"), ("dan", "/d")]
        cosimche = fake_cosimche(("0", "1", 0.95), ("0", "2", 0.8), ("1", "2", 0.3))

        # Act
        with patch(COSIMCHE, cosimche):
            results = SimilarityCheck("similarity", max_similarity=0.8).run(submissions)

        # Assert
        assert results == [
            NonScoredCheckResult(
                "similarity", False, "Similarity above 0.8: bob (renamed 0.95 raw 0.5 rare tokens 7)", ""
            ),
            NonScoredCheckResult(
                "similarity", False, "Similarity above 0.8: ana (renamed 0.95 raw 0.5 rare tokens 7)", ""
            ),
            NonScoredCheckResult("similarity", True, "Closest submission: ana (renamed 0.8 raw 0.5 rare tokens 7)", ""),
            NonScoredCheckResult("similarity", True, "Nothing to compare", ""),
        ]

    def test_02_test_files_are_excluded(self, tmp_path: Path) -> None:
        """Test that only the solution files are compared."""
        # Arrange
        (tmp_path / "main.py").touch()
        (tmp_path / "test_main.py").touch()
        cosimche = fake_cosimche()

        # Act
        with patch(COSIMCHE, cosimche):
            SimilarityCheck("similarity").run([("ana", str(tmp_path))])

        # Assert
        cosimche.load_submissions_from_dict.assert_called_once_with({"0": [str(tmp_path / "main.py")]})

    def test_03_unreadable_files(self) -> None:
        """Test that a file which cannot be read raises a CheckError."""
        cosimche = fake_cosimche()
        cosimche.load_submissions_from_dict.side_effect = PermissionError

        with patch(COSIMCHE, cosimche), pytest.raises(CheckError):
            SimilarityCheck("similarity").run([])

    def test_04_renamed_copy_is_found(self, tmp_path: Path) -> None:
        """Test the check against the real cosimche package."""
        # Arrange
        sources = {
            "ana": "def total(items):\n    result = 0\n    for item in items:\n        result += item\n    return result\n",
            "bob": "def suma(xs):\n    acc = 0\n    for x in xs:\n        acc += x\n    return acc\n",
            "cat": "class Stack:\n    def push(self, value):\n        self.values = [*self.values, value]\n",
        }
        for name, source in sources.items():
            (tmp_path / name).mkdir()
            (tmp_path / name / "main.py").write_text(source, encoding="utf-8")

        # Act
        results = SimilarityCheck("similarity").run([(name, str(tmp_path / name)) for name in sources])

        # Assert
        assert [result.result for result in results] == [False, False, True]
        assert "bob (renamed 1.0" in results[0].info

    def test_05_ignored_files_are_not_compared(self, tmp_path: Path) -> None:
        """Test that the ignored files and directories are left out of every submission that has them."""
        # Arrange
        for file in ("ana/main.py", "ana/given.py", "ana/lib/util.py", "bob/main.py"):
            path = tmp_path / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        cosimche = fake_cosimche()
        check = SimilarityCheck("similarity", ignored_files=["given.py", "lib"])

        # Act
        with patch(COSIMCHE, cosimche):
            check.run([(name, str(tmp_path / name)) for name in ("ana", "bob")])

        # Assert
        cosimche.load_submissions_from_dict.assert_called_once_with(
            {"0": [str(tmp_path / "ana" / "main.py")], "1": [str(tmp_path / "bob" / "main.py")]}
        )

    def test_06_shared_code_is_ignored(self, tmp_path: Path) -> None:
        """Test that ignoring a file given to everyone changes the verdict of the real cosimche package."""
        # Arrange
        given = "".join(f"def helper_{i}(a, b):\n    return [a * {i}, b + {i}, a - b]\n" for i in range(30))
        sources = {
            "ana": "def total(items):\n    result = 0\n    for item in items:\n        result += item\n    return result\n",
            "cat": "class Stack:\n    def push(self, value):\n        self.values = [*self.values, value]\n",
        }
        for name, source in sources.items():
            (tmp_path / name).mkdir()
            (tmp_path / name / "main.py").write_text(source, encoding="utf-8")
            (tmp_path / name / "given.py").write_text(given, encoding="utf-8")
        submissions = [(name, str(tmp_path / name)) for name in sources]

        # Act
        compared = SimilarityCheck("similarity", max_similarity=0.8).run(submissions)
        ignored = SimilarityCheck("similarity", max_similarity=0.8, ignored_files=["given.py"]).run(submissions)

        # Assert
        assert [result.result for result in compared] == [False, False]
        assert [result.result for result in ignored] == [True, True]


class TestGroupChecks:
    """Unit tests for running group checks through the factory, the grader and the CLI."""

    def test_01_factory_separates_group_checks(self) -> None:
        """Test that group checks are created only by create_group_checks."""
        assert create_checks(CONFIG, "/project") == ([], [])
        assert [check.name for check in create_group_checks(CONFIG)] == ["similarity"]

    def test_02_venv_is_rejected(self) -> None:
        """Test that a group check cannot require a virtual environment."""
        with pytest.raises(InvalidConfigError):
            create_group_checks({"checks": [{"name": "similarity", "is_venv_required": True}]})

    def test_06_invalid_ignored_files(self) -> None:
        """Test that ignored_files which is not a list is rejected."""
        config = {"checks": [{"name": "similarity", "is_venv_required": False, "ignored_files": "main.py"}]}

        with pytest.raises(InvalidConfigError):
            create_group_checks(config)

    @patch("grader.grader.load_config", return_value=CONFIG)
    def test_03_single_submission_is_skipped(self, _mock_load_config: MagicMock) -> None:
        """Test that a single submission gets no result and a warning is logged."""
        logger = MagicMock()

        assert Grader(logger, "config").run_group_checks([("ana", "/a")]) == [[]]
        logger.warning.assert_called_once()

    @patch("grader.grader.load_config", return_value=CONFIG)
    def test_04_check_error_is_reported_for_everyone(self, _mock_load_config: MagicMock) -> None:
        """Test that a CheckError becomes a failed result of each submission."""
        with patch.object(SimilarityCheck, "run", side_effect=CheckError("boom")):
            results = Grader(MagicMock(), "config").run_group_checks([("ana", "/a"), ("bob", "/b")])

        assert results == [[NonScoredCheckResult("similarity", False, "", "boom")]] * 2

    @pytest.mark.parametrize(
        ("is_venv_required", "expected_code", "expected_results"), [(False, 0, [False, False]), (True, 1, [])]
    )
    def test_05_batch_run(
        self,
        is_venv_required: bool,
        expected_code: int,
        expected_results: list[bool],
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """Test that results reach each report, and that invalid group checks do not lose the reports."""
        # Arrange
        for name in ("ana", "bob"):
            (tmp_path / name).mkdir()
        config = tmp_path / "config.json"
        config.write_text(json.dumps({"checks": [{"name": "similarity", "is_venv_required": is_venv_required}]}))
        argv = ["pygrader", str(tmp_path / "[ab]*"), "-c", str(config), "--report-format", "json"]
        argv += ["--run-id-pattern", r"([^/]+)$"]

        # Act
        with patch(COSIMCHE, fake_cosimche(("0", "1", 1.0))), patch.object(sys, "argv", argv):
            code = run_grader()

        # Assert
        output = capsys.readouterr().out
        reports = json.loads(output[output.index("[\n") :])  # Errors are logged to stdout, before the report
        assert code == expected_code
        assert [report["run_id"] for report in reports] == ["ana", "bob"]
        assert [check["result"] for report in reports for check in report["results"]] == expected_results
