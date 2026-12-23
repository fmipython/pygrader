"""Unit tests for the Grader class."""

import tempfile
from pathlib import Path
from unittest.mock import ANY, MagicMock, patch

import pytest

import grader.utils.constants as const
from grader.checks.abstract_check import NonScoredCheck, ScoredCheck
from grader.exceptions import CheckError, InvalidCheckError, InvalidConfigError, InvalidProjectRootError
from grader.grader import Grader
from grader.models.check_result import NonScoredCheckResult, ScoredCheckResult


class TestGrader:
    """Unit tests for the Grader class."""

    @patch("grader.utils.config.load_config")
    def test_01_load_config_fails(self, mock_load_config: MagicMock) -> None:
        """Test that Grader exits with SystemExit when the configuration file is not found."""
        # Arrange
        mock_load_config.side_effect = FileNotFoundError("Config file not found")

        # Act
        with pytest.raises(InvalidConfigError):
            Grader(config_path="config_path", logger=MagicMock())

    @patch("pathlib.Path.exists")
    def test_02_project_root_does_not_exist(self, mock_exists: MagicMock) -> None:
        """Test that Grader exits with SystemExit when the project root directory does not exist."""
        # Arrange
        mock_exists.return_value = False
        config_path = str(Path("config", "full_single_point.json"))
        grader = Grader(config_path=config_path, logger=MagicMock())

        # Act & Assert
        with pytest.raises(InvalidProjectRootError):
            grader.grade("nonexistent_project_root", "student_id")

    @patch("grader.grader.create_checks")
    def test_03_create_checks_is_called(self, mock_create_checks: MagicMock) -> None:
        """Test that create_checks is called when grade() is called."""
        # Arrange
        sample_config_path = str(Path("config", "full_single_point.json"))

        mock_create_checks.return_value = ([], [])
        grader = Grader(config_path=sample_config_path, logger=MagicMock())

        # Act
        with tempfile.TemporaryDirectory() as sample_project_path:
            grader.grade(sample_project_path, "student_id")

        # Assert
        mock_create_checks.assert_called_once()

    @patch("grader.grader.create_checks")
    def test_04_non_venv_checks_run_called(self, mock_create_checks: MagicMock) -> None:
        """Test that the run method of each non_venv_check is called when grade() is executed."""
        # Arrange
        sample_config_path = str(Path("config", "full_single_point.json"))

        mock_check1 = MagicMock()
        mock_check2 = MagicMock()
        mock_check1.run.return_value = "result1"
        mock_check2.run.return_value = "result2"
        mock_create_checks.return_value = ([mock_check1, mock_check2], [])

        grader = Grader(config_path=sample_config_path, logger=MagicMock())

        # Act
        with tempfile.TemporaryDirectory() as sample_project_path:
            grader.grade(sample_project_path, "student_id")

        # Assert
        mock_check1.run.assert_called_once()
        mock_check2.run.assert_called_once()

    @patch("grader.grader.create_checks")
    def test_05_non_venv_checks_results_are_returned(self, mock_create_checks: MagicMock) -> None:
        """Test that the results from non_venv_checks are returned by grade()."""
        # Arrange
        sample_config_path = str(Path("config", "full_single_point.json"))

        mock_check1 = MagicMock()
        mock_check2 = MagicMock()
        result1 = "result1"
        result2 = "result2"
        mock_check1.run.return_value = result1
        mock_check2.run.return_value = result2
        mock_create_checks.return_value = ([mock_check1, mock_check2], [])

        grader = Grader(config_path=sample_config_path, logger=MagicMock())

        # Act
        with tempfile.TemporaryDirectory() as sample_project_path:
            results = grader.grade(sample_project_path, "student_id")

        # Assert
        assert results.results == [result1, result2]

    @patch("grader.grader.create_checks")
    def test_06_skipping_venv_creation_returns_only_non_venv_checks(self, mock_create_checks: MagicMock) -> None:
        """
        Test that when is_skipping_venv_creation is True and venv_checks is not empty.

        Only non_venv_checks results are returned by grade().
        """
        # Arrange
        sample_config_path = str(Path("config", "full_single_point.json"))

        mock_non_venv_check1 = MagicMock()
        mock_non_venv_check2 = MagicMock()
        mock_venv_check1 = MagicMock()
        mock_venv_check2 = MagicMock()
        result1 = "non_venv_result1"
        result2 = "non_venv_result2"
        mock_non_venv_check1.run.return_value = result1
        mock_non_venv_check2.run.return_value = result2
        mock_venv_check1.run.return_value = "venv_result1"
        mock_venv_check2.run.return_value = "venv_result2"
        mock_create_checks.return_value = (
            [mock_non_venv_check1, mock_non_venv_check2],
            [mock_venv_check1, mock_venv_check2],
        )

        grader = Grader(
            config_path=sample_config_path,
            logger=MagicMock(),
            is_skipping_venv_creation=True,
        )

        # Act
        with tempfile.TemporaryDirectory() as sample_project_path:
            results = grader.grade(sample_project_path, "student_id")

        # Assert
        assert results.results == [result1, result2]

    @patch("grader.grader.VirtualEnvironment")
    @patch("grader.grader.create_checks")
    def test_07_venv_checks_run_called_in_context_manager(
        self, mock_create_checks: MagicMock, mock_virtualenv: MagicMock
    ) -> None:
        """Test that the run method of each venv_check is called inside the VirtualEnvironment context manager."""
        # Arrange
        sample_config_path = str(Path("config", "full_single_point.json"))

        mock_non_venv_check = MagicMock()
        mock_venv_check1 = MagicMock()
        mock_venv_check2 = MagicMock()
        mock_non_venv_check.run.return_value = "non_venv_result"
        mock_venv_check1.run.return_value = "venv_result1"
        mock_venv_check2.run.return_value = "venv_result2"
        mock_create_checks.return_value = ([mock_non_venv_check], [mock_venv_check1, mock_venv_check2])

        mock_context_manager = MagicMock()
        mock_virtualenv.return_value.__enter__.return_value = mock_context_manager
        mock_virtualenv.return_value.__exit__.return_value = None

        grader = Grader(config_path=sample_config_path, logger=MagicMock())

        # Act
        with tempfile.TemporaryDirectory() as sample_project_path:
            grader.grade(sample_project_path, "student_id")

        # Assert
        mock_venv_check1.run.assert_called_once()
        mock_venv_check2.run.assert_called_once()
        mock_virtualenv.assert_called_once_with(sample_project_path, is_keeping_venv_after_run=False)

    @patch("grader.grader.VirtualEnvironment")
    @patch("grader.grader.create_checks")
    def test_08_venv_checks_results_are_returned(
        self, mock_create_checks: MagicMock, mock_virtualenv: MagicMock
    ) -> None:
        """Test that the results from venv_checks are returned by grade()."""
        # Arrange
        sample_config_path = str(Path("config", "full_single_point.json"))

        mock_non_venv_check = MagicMock()
        mock_venv_check1 = MagicMock()
        mock_venv_check2 = MagicMock()
        non_venv_result = "non_venv_result"
        venv_result1 = "venv_result1"
        venv_result2 = "venv_result2"
        mock_non_venv_check.run.return_value = non_venv_result
        mock_venv_check1.run.return_value = venv_result1
        mock_venv_check2.run.return_value = venv_result2
        mock_create_checks.return_value = ([mock_non_venv_check], [mock_venv_check1, mock_venv_check2])

        mock_context_manager = MagicMock()
        mock_virtualenv.return_value.__enter__.return_value = mock_context_manager
        mock_virtualenv.return_value.__exit__.return_value = None

        grader = Grader(config_path=sample_config_path, logger=MagicMock())

        # Act
        with tempfile.TemporaryDirectory() as sample_project_path:
            results = grader.grade(sample_project_path, "student_id")

        # Assert
        assert results.results == [non_venv_result, venv_result1, venv_result2]

    @patch("grader.grader.create_checks")
    def test_09_scored_checkerror_returns_scored_result(self, mock_create_checks: MagicMock) -> None:
        """Test that if a ScoredCheck raises CheckError, grade returns a ScoredCheckResult with score 0."""
        # Arrange

        sample_config_path = str(Path("config", "full_single_point.json"))

        mock_scored_check = MagicMock(spec=ScoredCheck)
        mock_scored_check.name = "scored_check"
        mock_scored_check.max_points = 10
        mock_scored_check.run.side_effect = CheckError("fail")
        mock_create_checks.return_value = ([mock_scored_check], [])

        grader = Grader(config_path=sample_config_path, logger=MagicMock())

        # Act
        with tempfile.TemporaryDirectory() as sample_project_path:
            results = grader.grade(sample_project_path, "student_id")

        # Assert
        assert len(results.results) == 1
        assert isinstance(results.results[0], ScoredCheckResult)
        assert results.results[0].name == "scored_check"
        assert results.results[0].result == 0
        assert results.results[0].max_score == 10

    @patch("grader.grader.create_checks")
    def test_10_nonscored_checkerror_returns_nonscored_result(self, mock_create_checks: MagicMock) -> None:
        """Test that if a NonScoredCheck raises CheckError, grade returns a NonScoredCheckResult with result=False."""
        sample_config_path = str(Path("config", "full_single_point.json"))

        mock_nonscored_check = MagicMock(spec=NonScoredCheck)
        mock_nonscored_check.name = "nonscored_check"
        mock_nonscored_check.is_fatal = False
        mock_nonscored_check.run.side_effect = CheckError("fail")
        mock_create_checks.return_value = ([mock_nonscored_check], [])

        grader = Grader(config_path=sample_config_path, logger=MagicMock())

        # Act
        with tempfile.TemporaryDirectory() as sample_project_path:
            results = grader.grade(sample_project_path, "student_id")

        # Assert
        assert len(results.results) == 1
        assert isinstance(results.results[0], NonScoredCheckResult)
        assert results.results[0].name == "nonscored_check"
        assert not results.results[0].result

    @patch("grader.grader.create_checks")
    def test_11_unknown_checkerror_raises_typeerror(self, mock_create_checks: MagicMock) -> None:
        """Test that if a check is neither ScoredCheck nor NonScoredCheck and raises CheckError, grade raises TypeError."""
        sample_config_path = str(Path("config", "full_single_point.json"))

        class UnknownCheck:
            """Dummy check for the test."""

            def run(self) -> None:
                """Run the unknown check."""
                raise CheckError("fail")

        mock_unknown_check = UnknownCheck()
        mock_create_checks.return_value = ([mock_unknown_check], [])

        grader = Grader(config_path=sample_config_path, logger=MagicMock())

        # Act & Assert
        with tempfile.TemporaryDirectory() as sample_project_path, pytest.raises(TypeError):
            grader.grade(sample_project_path, "student_id")

    @patch("grader.grader.create_checks")
    def test_12_one_grader_grades_multiple_projects(self, mock_create_checks: MagicMock) -> None:
        """Test that a single Grader instance can grade multiple project roots via separate grade() calls."""
        # Arrange
        sample_config_path = str(Path("config", "full_single_point.json"))

        mock_create_checks.return_value = ([], [])
        grader = Grader(config_path=sample_config_path, logger=MagicMock())

        # Act
        with tempfile.TemporaryDirectory() as first_project_path, tempfile.TemporaryDirectory() as second_project_path:
            grader.grade(first_project_path, "student_1")
            grader.grade(second_project_path, "student_2")

        # Assert
        assert mock_create_checks.call_count == 2
        graded_project_roots = [call.args[1] for call in mock_create_checks.call_args_list]
        assert graded_project_roots == [first_project_path, second_project_path]

    def test_13_missing_config_path_raises(self) -> None:
        """Test that Grader raises InvalidConfigError when no config_path is provided at all."""
        # Act & Assert
        with pytest.raises(InvalidConfigError):
            Grader(config_path=None, logger=MagicMock())

    @patch("grader.grader.create_checks")
    def test_14_run_checks_error_is_logged_and_reraised(self, mock_create_checks: MagicMock) -> None:
        """Test that an InvalidCheckError from __run_checks is logged and re-raised by grade()."""
        # Arrange
        sample_config_path = str(Path("config", "full_single_point.json"))

        mock_create_checks.side_effect = InvalidCheckError("Unknown check name: bogus")
        mock_logger = MagicMock()
        grader = Grader(config_path=sample_config_path, logger=mock_logger)

        # Act & Assert
        with tempfile.TemporaryDirectory() as sample_project_path, pytest.raises(InvalidCheckError):
            grader.grade(sample_project_path, "student_id")

        mock_logger.error.assert_called_once()
        mock_logger.exception.assert_called_once()

    @patch("grader.grader.create_checks")
    def test_15_cleanup_removes_existing_coverage_file(self, mock_create_checks: MagicMock) -> None:
        """Test that grade() removes a leftover coverage file from the project root after running."""
        # Arrange
        sample_config_path = str(Path("config", "full_single_point.json"))

        mock_create_checks.return_value = ([], [])
        grader = Grader(config_path=sample_config_path, logger=MagicMock())

        # Act
        with tempfile.TemporaryDirectory() as sample_project_path:
            coverage_file_path = str(Path(sample_project_path, const.COVERAGE_FILE))
            with open(coverage_file_path, "w", encoding="utf-8"):
                pass

            grader.grade(sample_project_path, "student_id")

            # Assert
            assert not Path(coverage_file_path).exists()

    @patch("grader.grader.create_checks")
    def test_16_selected_checks_forwarded_to_create_checks(self, mock_create_checks: MagicMock) -> None:
        """Test that selected_checks passed to Grader is forwarded to create_checks."""
        # Arrange
        sample_config_path = str(Path("config", "full_single_point.json"))

        mock_create_checks.return_value = ([], [])
        grader = Grader(config_path=sample_config_path, logger=MagicMock(), selected_checks=["pylint", "coverage"])

        # Act
        with tempfile.TemporaryDirectory() as sample_project_path:
            grader.grade(sample_project_path, "student_id")

        # Assert
        mock_create_checks.assert_called_once_with(ANY, sample_project_path, selected_checks=["pylint", "coverage"])

    @patch("grader.grader.create_checks")
    def test_17_selected_checks_defaults_to_none(self, mock_create_checks: MagicMock) -> None:
        """Test that create_checks receives selected_checks=None when Grader is not given a selection."""
        # Arrange
        sample_config_path = str(Path("config", "full_single_point.json"))

        mock_create_checks.return_value = ([], [])
        grader = Grader(config_path=sample_config_path, logger=MagicMock())

        # Act
        with tempfile.TemporaryDirectory() as sample_project_path:
            grader.grade(sample_project_path, "student_id")

        # Assert
        mock_create_checks.assert_called_once_with(ANY, sample_project_path, selected_checks=None)

    @staticmethod
    def _nonscored_check(name: str, is_fatal: bool, result: bool) -> MagicMock:
        """Build a NonScoredCheck mock returning the given result."""
        check = MagicMock(spec=NonScoredCheck)
        check.name = name
        check.is_fatal = is_fatal
        check.run.return_value = NonScoredCheckResult(name, result, "", "")
        return check

    @patch("grader.grader.VirtualEnvironment")
    @patch("grader.grader.create_checks")
    def test_18_fatal_non_venv_failure_stops_grading(
        self, mock_create_checks: MagicMock, mock_virtualenv: MagicMock
    ) -> None:
        """Test that a failing fatal non-venv check returns only its result and skips everything after it."""
        # Arrange
        sample_config_path = str(Path("config", "full_single_point.json"))

        first_check = self._nonscored_check("first", is_fatal=False, result=True)
        fatal_check = self._nonscored_check("fatal", is_fatal=True, result=False)
        later_check = MagicMock()
        venv_check = MagicMock()
        mock_create_checks.return_value = ([first_check, fatal_check, later_check], [venv_check])

        grader = Grader(config_path=sample_config_path, logger=MagicMock())

        # Act
        with tempfile.TemporaryDirectory() as sample_project_path:
            results = grader.grade(sample_project_path, "student_id")

        # Assert
        assert results.results == [NonScoredCheckResult("fatal", False, "", "")]
        assert results.total_score == 0
        assert results.max_score == 0
        later_check.run.assert_not_called()
        venv_check.run.assert_not_called()
        mock_virtualenv.assert_not_called()

    @patch("grader.grader.VirtualEnvironment")
    @patch("grader.grader.create_checks")
    def test_19_fatal_venv_failure_stops_grading(
        self, mock_create_checks: MagicMock, mock_virtualenv: MagicMock
    ) -> None:
        """Test that a failing fatal venv check returns only its result and skips the remaining venv checks."""
        # Arrange
        sample_config_path = str(Path("config", "full_single_point.json"))

        non_venv_check = MagicMock()
        non_venv_check.run.return_value = ScoredCheckResult("scored", 1, "", "", 1)
        fatal_check = self._nonscored_check("fatal", is_fatal=True, result=False)
        later_check = MagicMock()
        mock_create_checks.return_value = ([non_venv_check], [fatal_check, later_check])

        grader = Grader(config_path=sample_config_path, logger=MagicMock())

        # Act
        with tempfile.TemporaryDirectory() as sample_project_path:
            results = grader.grade(sample_project_path, "student_id")

        # Assert
        assert results.results == [NonScoredCheckResult("fatal", False, "", "")]
        later_check.run.assert_not_called()
        mock_virtualenv.return_value.__exit__.assert_called_once()

    @patch("grader.grader.create_checks")
    def test_20_fatal_checkerror_stops_grading(self, mock_create_checks: MagicMock) -> None:
        """Test that a fatal check raising CheckError is treated as a failure and stops grading."""
        # Arrange
        sample_config_path = str(Path("config", "full_single_point.json"))

        fatal_check = self._nonscored_check("fatal", is_fatal=True, result=True)
        fatal_check.run.side_effect = CheckError("boom")
        later_check = MagicMock()
        mock_create_checks.return_value = ([fatal_check, later_check], [])

        grader = Grader(config_path=sample_config_path, logger=MagicMock())

        # Act
        with tempfile.TemporaryDirectory() as sample_project_path:
            results = grader.grade(sample_project_path, "student_id")

        # Assert
        assert results.results == [NonScoredCheckResult("fatal", False, "", "boom")]
        later_check.run.assert_not_called()

    @pytest.mark.parametrize(("is_fatal", "result"), [(False, False), (True, True)])
    @patch("grader.grader.create_checks")
    def test_21_non_fatal_or_passing_check_continues(
        self, mock_create_checks: MagicMock, is_fatal: bool, result: bool
    ) -> None:
        """Test that a non-fatal failing check, or a passing fatal check, does not stop grading."""
        # Arrange
        sample_config_path = str(Path("config", "full_single_point.json"))

        check = self._nonscored_check("nonscored", is_fatal=is_fatal, result=result)
        later_check = MagicMock()
        later_check.run.return_value = "later_result"
        mock_create_checks.return_value = ([check, later_check], [])

        grader = Grader(config_path=sample_config_path, logger=MagicMock())

        # Act
        with tempfile.TemporaryDirectory() as sample_project_path:
            results = grader.grade(sample_project_path, "student_id")

        # Assert
        assert results.results == [NonScoredCheckResult("nonscored", result, "", ""), "later_result"]
