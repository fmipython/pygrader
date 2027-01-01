"""Unit tests for the CoverageCheck class in the coverage_check module."""

from collections.abc import Callable
from pathlib import Path
from subprocess import CompletedProcess
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from grader.checks.coverage_check import CoverageCheck
from grader.exceptions import CheckError, InvalidConfigError
from grader.models.check_result import ScoredCheckResult


class TestCoverageCheck:
    """Test cases for the CoverageCheck class."""

    def setup_method(self) -> None:
        """Set up the CoverageCheck instance for testing."""
        self.coverage_check = CoverageCheck("Coverage", "sample_dir", 2, is_venv_required=False)
        # This way, we have 3 ranges: 0-33, 34-66, 67-100

    @patch("subprocess.run")
    def test_01_coverage_run_fail(self, mocked_run: MagicMock, log_output: Callable[[], list[str]]) -> None:
        """Test that a failed coverage run logs an error and raises an exception."""
        # Arrange
        mocked_run.return_value = CompletedProcess(args=["coverage", "run"], returncode=1)

        # Act
        with pytest.raises(CheckError):
            self.coverage_check.run()
        is_message_logged = "ERROR:grader:Coverage run failed. stdout:" in " ".join(log_output())

        # Assert
        assert is_message_logged

    @patch("subprocess.run")
    def test_02_coverage_report_fail(self, mocked_run: MagicMock, log_output: Callable[[], list[str]]) -> None:
        """Test that a failed coverage report logs an error and returns a score of 0.0."""

        # Arrange
        def mocked_run_side_effect(*args: list, **_: dict) -> CompletedProcess | None:
            if "run" in args[0]:
                return CompletedProcess(args=["coverage", "run"], returncode=0)
            if "report" in args[0]:
                return CompletedProcess(args=["coverage", "report"], returncode=1)
            return None

        mocked_run.side_effect = mocked_run_side_effect
        # Act
        with pytest.raises(CheckError):
            self.coverage_check.run()
        is_message_logged = "ERROR:grader:Coverage report failed" in log_output()

        # Assert
        assert is_message_logged

    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_run")
    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_report")
    def test_03_translate_score_zero(self, mocked_report: MagicMock, mocked_run: MagicMock) -> None:
        """Test that a coverage report of 0 translates to a score of 0."""
        # Arrange
        mocked_run.return_value = True
        mocked_report.return_value = 0
        expected_score = ScoredCheckResult("Coverage", 0, "Tests cover 0.00% of the code", "", 2)

        # Act
        actual_score = self.coverage_check.run()

        # Assert
        assert expected_score == actual_score

    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_run")
    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_report")
    def test_04_translate_score_inside_first_range(self, mocked_report: MagicMock, mocked_run: MagicMock) -> None:
        """Test that a coverage report inside the first range translates to a score of 0."""
        # Arrange
        mocked_run.return_value = True
        mocked_report.return_value = 22
        expected_score = ScoredCheckResult("Coverage", 0, "Tests cover 22.00% of the code", "", 2)

        # Act
        actual_score = self.coverage_check.run()

        # Assert
        assert expected_score == actual_score

    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_run")
    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_report")
    def test_05_translate_score_right_bound_first_range(self, mocked_report: MagicMock, mocked_run: MagicMock) -> None:
        """Test that a coverage report at the right bound of the first range translates to a score of 1."""
        # Arrange
        mocked_run.return_value = True
        mocked_report.return_value = 100 / 3
        expected_score = ScoredCheckResult("Coverage", 1, "Tests cover 33.33% of the code", "", 2)

        # Act
        actual_score = self.coverage_check.run()

        # Assert
        assert expected_score == actual_score

    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_run")
    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_report")
    def test_06_translate_score_left_bound_second_range(self, mocked_report: MagicMock, mocked_run: MagicMock) -> None:
        """Test that a coverage report at the left bound of the second range translates to a score of 1."""
        # Arrange
        mocked_run.return_value = True
        mocked_report.return_value = 100 / 3 + 1
        expected_score = ScoredCheckResult("Coverage", 1, "Tests cover 34.33% of the code", "", 2)

        # Act
        actual_score = self.coverage_check.run()

        # Assert
        assert expected_score == actual_score

    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_run")
    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_report")
    def test_07_translate_score_inside_bound_second_range(
        self, mocked_report: MagicMock, mocked_run: MagicMock
    ) -> None:
        """Test that a coverage report inside the second range translates to a score of 1."""
        # Arrange
        mocked_run.return_value = True
        mocked_report.return_value = 50
        expected_score = ScoredCheckResult("Coverage", 1, "Tests cover 50.00% of the code", "", 2)

        # Act
        actual_score = self.coverage_check.run()

        # Assert
        assert expected_score == actual_score

    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_run")
    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_report")
    def test_08_translate_score_right_bound_second_range(self, mocked_report: MagicMock, mocked_run: MagicMock) -> None:
        """Test that a coverage report at the right bound of the second range translates to a score of 2."""
        # Arrange
        mocked_run.return_value = True
        mocked_report.return_value = 100 / 3 * 2
        expected_score = ScoredCheckResult("Coverage", 2, "Tests cover 66.67% of the code", "", 2)

        # Act
        actual_score = self.coverage_check.run()

        # Assert
        assert expected_score == actual_score

    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_run")
    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_report")
    def test_09_translate_score_inside_bound_third_range(self, mocked_report: MagicMock, mocked_run: MagicMock) -> None:
        """Test that a coverage report inside the third range translates to a score of 2."""
        # Arrange
        mocked_run.return_value = True
        mocked_report.return_value = 75
        expected_score = ScoredCheckResult("Coverage", 2, "Tests cover 75.00% of the code", "", 2)

        # Act
        actual_score = self.coverage_check.run()

        # Assert
        assert expected_score == actual_score

    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_run")
    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_report")
    def test_10_translate_score_max(self, mocked_report: MagicMock, mocked_run: MagicMock) -> None:
        """Test that a coverage report of 100 translates to a score of 2."""
        # Arrange
        mocked_run.return_value = True
        mocked_report.return_value = 100
        expected_score = ScoredCheckResult("Coverage", 2, "Tests cover 100.00% of the code", "", 2)

        # Act
        actual_score = self.coverage_check.run()

        # Assert
        assert expected_score == actual_score

    @patch("subprocess.run")
    def test_11_coverage_report_read_properly(self, mocked_run: MagicMock) -> None:
        """Test that the coverage report is read properly and returns the correct score."""

        # Arrange
        def mocked_run_side_effect(*args: list, **_: dict) -> CompletedProcess | None:
            if "run" in args[0]:
                return CompletedProcess(args=["coverage", "run"], returncode=0)
            if "report" in args[0]:
                return CompletedProcess(args=["coverage", "report"], returncode=0, stdout="100")
            return None

        mocked_run.side_effect = mocked_run_side_effect
        # Act
        result = self.coverage_check.run()

        # Assert
        assert ScoredCheckResult("Coverage", 2, "Tests cover 100.00% of the code", "", 2) == result

    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_run")
    @patch("grader.checks.coverage_check.CoverageCheck._CoverageCheck__coverage_report")
    def test_float_max_points(self, mocked_report: MagicMock, mocked_run: MagicMock) -> None:
        """Test that a float max points value is scored in scaled steps."""
        # Arrange
        check = CoverageCheck("Coverage", "sample_dir", 1.5, is_venv_required=False)
        mocked_run.return_value = True
        mocked_report.return_value = 50
        expected_score = ScoredCheckResult("Coverage", 0.75, "Tests cover 50.00% of the code", "", 1.5)

        # Act
        actual_score = check.run()

        # Assert
        assert expected_score == actual_score


class TestCoverageCheckIgnoredFiles:
    """Test cases for the ignored_files option of the CoverageCheck class."""

    @staticmethod
    def _run_check(project_root: Path, ignored_files: list[str] | None) -> set[str]:
        """Run the check on a sample project and return the files that were passed to coverage report."""
        for file in ("main.py", "src/logic.py", "src/main.py", "src/gui/window.py", "tests/test_logic.py"):
            path = project_root / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()

        check = CoverageCheck("coverage", str(project_root), 2, False, ignored_files=ignored_files)

        with patch("grader.checks.coverage_check.run") as mocked_run:
            mocked_run.return_value = CompletedProcess(args=[], returncode=0, stdout="100")
            check.run()

        reports = [call.args[0] for call in mocked_run.call_args_list if "report" in call.args[0]]
        reported = [{arg for arg in report if arg.endswith(".py")} for report in reports]
        assert len(reported) == 2
        assert reported[0] == reported[1]

        return {Path(file).relative_to(project_root.resolve()).as_posix() for file in reported[0]}

    @pytest.mark.parametrize(
        ("ignored_files", "expected"),
        [
            (None, {"main.py", "src/logic.py", "src/main.py", "src/gui/window.py"}),
            ([], {"main.py", "src/logic.py", "src/main.py", "src/gui/window.py"}),
            (["main.py"], {"src/logic.py", "src/main.py", "src/gui/window.py"}),
            (["**/main.py"], {"src/logic.py", "src/gui/window.py"}),
            (["src/gui"], {"main.py", "src/logic.py", "src/main.py"}),
            (["src/gui/", "src/l*.py"], {"main.py", "src/main.py"}),
            (["missing.py"], {"main.py", "src/logic.py", "src/main.py", "src/gui/window.py"}),
        ],
    )
    def test_01_ignored_files_are_not_reported(
        self, tmp_path: Path, ignored_files: list[str] | None, expected: set[str]
    ) -> None:
        """Test that the ignored files and directories are not passed to the coverage report."""
        assert self._run_check(tmp_path, ignored_files) == expected

    def test_02_all_files_ignored(self, tmp_path: Path) -> None:
        """Test that ignoring every source file raises a CheckError, instead of reporting on all files."""
        with pytest.raises(CheckError, match="No source files left"):
            self._run_check(tmp_path, ["**/*.py"])

    @pytest.mark.parametrize("ignored_files", ["main.py", [1], [""], ["/main.py"]])
    def test_03_invalid_ignored_files(self, ignored_files: Any) -> None:
        """Test that anything but a list of relative patterns raises an InvalidConfigError."""
        with pytest.raises(InvalidConfigError):
            CoverageCheck("coverage", "sample_dir", 2, False, ignored_files=ignored_files)
