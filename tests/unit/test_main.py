"""Unit tests for the main module."""

import tempfile
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, call, patch

import grader.utils.constants as const
from desktop.main import build_reporter, expand_project_root, resolve_project_root, run_grader
from desktop.utils import DEFAULT_RUN_ID_PATTERN
from grader.exceptions import GraderError
from grader.models.grading_result import GradingResult
from grader.utils.results_reporter import CSVResultsReporter, JSONResultsReporter, PlainTextResultsReporter


class TestBuildReporter:
    """Tests for the build_reporter function."""

    def test_01_build_json_reporter(self) -> None:
        """Test if the function returns a JSONResultsReporter when "json" is passed."""
        # Arrange
        reporter_format = "json"

        # Act
        reporter = build_reporter(reporter_format, is_verbose=False)

        # Assert
        assert isinstance(reporter, JSONResultsReporter)

    def test_02_build_csv_reporter(self) -> None:
        """Test if the function returns a CSVResultsReporter when "csv" is passed."""
        # Arrange
        reporter_format = "csv"

        # Act
        reporter = build_reporter(reporter_format, is_verbose=False)

        # Assert
        assert isinstance(reporter, CSVResultsReporter)

    def test_03_build_plaintext_reporter(self) -> None:
        """Test if the function returns a PlainTextResultsReporter when "text" is passed."""
        # Arrange
        reporter_format = "text"

        # Act
        reporter = build_reporter(reporter_format, is_verbose=False)

        # Assert
        assert isinstance(reporter, PlainTextResultsReporter)

    def test_04_build_default_reporter(self) -> None:
        """Test if the function returns a PlainTextResultsReporter when an unknown format is passed."""
        # Arrange
        reporter_format = "unknown_format"

        # Act
        reporter = build_reporter(reporter_format, is_verbose=False)

        # Assert
        assert isinstance(reporter, PlainTextResultsReporter)


class TestRunGrader:
    """Tests for the run_grader function."""

    @patch("desktop.main.get_args")
    def test_01_get_args_called(self, mock_get_args: MagicMock) -> None:
        """Test if get_args is called when run_grader is executed."""
        # Arrange
        mock_get_args.return_value = {
            "student_id": "test_student",
            "project_root": "/path/to/project",
            "config": "/path/to/config",
            "report_format": "text",
            "verbosity": 1,
            "suppress_info": False,
            "keep_venv": False,
            "skip_venv_creation": False,
            "checks": None,
            "run_id_pattern": DEFAULT_RUN_ID_PATTERN,
        }
        # Act
        with patch("desktop.main.Grader"), patch("desktop.main.setup_logger"):
            run_grader()

        # Assert
        mock_get_args.assert_called_once()

    @patch("desktop.main.get_args")
    @patch("desktop.main.setup_logger")
    def test_02_is_suppressing_info_json(self, mock_setup_logger: MagicMock, mock_get_args: MagicMock) -> None:
        """Test if is_suppressing_info is set to a proper value when report info is JSON."""
        # Arrange
        mock_get_args.return_value = {
            "student_id": "test_student",
            "project_root": "/path/to/project",
            "config": "/path/to/config",
            "report_format": "json",
            "verbosity": 1,
            "suppress_info": False,
            "keep_venv": False,
            "skip_venv_creation": False,
            "checks": None,
            "run_id_pattern": DEFAULT_RUN_ID_PATTERN,
        }

        expected_suppress_info = True
        # Act
        with patch("desktop.main.Grader") as mock_grader:
            mock_grader.return_value.grade.return_value = GradingResult("test_student", 0, 0, [])
            run_grader()

        actual_suppress_info = mock_setup_logger.call_args_list[0].kwargs["suppress_info"]

        # Assert
        assert actual_suppress_info == expected_suppress_info

    @patch("desktop.main.get_args")
    @patch("desktop.main.setup_logger")
    def test_03_is_suppressing_info_csv(self, mock_setup_logger: MagicMock, mock_get_args: MagicMock) -> None:
        """Test if is_suppressing_info is set to a proper value when report info is JSON."""
        # Arrange
        mock_get_args.return_value = {
            "student_id": "test_student",
            "project_root": "/path/to/project",
            "config": "/path/to/config",
            "report_format": "csv",
            "verbosity": 1,
            "suppress_info": False,
            "keep_venv": False,
            "skip_venv_creation": False,
            "checks": None,
            "run_id_pattern": DEFAULT_RUN_ID_PATTERN,
        }

        expected_suppress_info = True
        # Act
        with patch("desktop.main.Grader"):
            run_grader()

        actual_suppress_info = mock_setup_logger.call_args_list[0].kwargs["suppress_info"]

        # Assert
        assert actual_suppress_info == expected_suppress_info

    @patch("desktop.main.get_args")
    @patch("desktop.main.setup_logger")
    def test_04_is_suppressing_info_passed_true(self, mock_setup_logger: MagicMock, mock_get_args: MagicMock) -> None:
        """Test if is_suppressing_info is set to a proper value when report info is JSON."""
        # Arrange
        mock_get_args.return_value = {
            "student_id": "test_student",
            "project_root": "/path/to/project",
            "config": "/path/to/config",
            "report_format": "text",
            "verbosity": 1,
            "suppress_info": True,
            "keep_venv": False,
            "skip_venv_creation": False,
            "checks": None,
            "run_id_pattern": DEFAULT_RUN_ID_PATTERN,
        }

        expected_suppress_info = True
        # Act
        with patch("desktop.main.Grader"):
            run_grader()

        actual_suppress_info = mock_setup_logger.call_args_list[0].kwargs["suppress_info"]

        # Assert
        assert actual_suppress_info == expected_suppress_info

    @patch("desktop.main.get_args")
    @patch("desktop.main.setup_logger")
    def test_04_is_suppressing_info_not_passed(self, mock_setup_logger: MagicMock, mock_get_args: MagicMock) -> None:
        """Test if is_suppressing_info is set to a proper value when report info is JSON."""
        # Arrange
        mock_get_args.return_value = {
            "student_id": "test_student",
            "project_root": "/path/to/project",
            "config": "/path/to/config",
            "report_format": "text",
            "verbosity": 1,
            "suppress_info": False,
            "keep_venv": False,
            "skip_venv_creation": False,
            "checks": None,
            "run_id_pattern": DEFAULT_RUN_ID_PATTERN,
        }

        expected_suppress_info = False
        # Act
        with patch("desktop.main.Grader"):
            run_grader()

        actual_suppress_info = mock_setup_logger.call_args_list[0].kwargs["suppress_info"]

        # Assert
        assert actual_suppress_info == expected_suppress_info

    @patch("desktop.main.get_args")
    @patch("desktop.main.setup_logger")
    def test_05_setup_logger_called(self, mock_setup_logger: MagicMock, mock_get_args: MagicMock) -> None:
        """Test if is_suppressing_info is set to a proper value when report info is JSON."""
        # Arrange
        expected_student_id = "test_student"
        expected_verbosity = 2
        expected_suppress_info = True

        mock_get_args.return_value = {
            "student_id": expected_student_id,
            "project_root": "/path/to/project",
            "config": "/path/to/config",
            "report_format": "text",
            "verbosity": expected_verbosity,
            "suppress_info": expected_suppress_info,
            "keep_venv": False,
            "skip_venv_creation": False,
            "checks": None,
            "run_id_pattern": DEFAULT_RUN_ID_PATTERN,
        }

        # Act
        with patch("desktop.main.Grader"):
            run_grader()

        # Assert
        mock_setup_logger.assert_called_once_with(
            expected_student_id, verbosity=expected_verbosity, suppress_info=expected_suppress_info
        )

    @patch("desktop.main.get_args")
    @patch("desktop.main.Grader")
    @patch("desktop.main.setup_logger")
    def test_06_grader_instantiated(
        self, mock_logger: MagicMock, mock_grader: MagicMock, mock_get_args: MagicMock
    ) -> None:
        """Test if is_suppressing_info is set to a proper value when report info is JSON."""
        # Arrange
        expected_student_id = "test_student"
        expected_project_root = "/path/to/project"
        expected_config_path = "/path/to/config"
        expected_keep_venv = False
        expected_skip_venv_creation = False
        expected_checks = ["pylint", "coverage"]

        mock_get_args.return_value = {
            "student_id": expected_student_id,
            "project_root": expected_project_root,
            "config": expected_config_path,
            "report_format": "text",
            "verbosity": 1,
            "suppress_info": False,
            "keep_venv": expected_keep_venv,
            "skip_venv_creation": expected_skip_venv_creation,
            "checks": expected_checks,
            "run_id_pattern": DEFAULT_RUN_ID_PATTERN,
        }

        # Act
        run_grader()

        # Assert
        mock_grader.assert_called_once_with(
            mock_logger.return_value,
            is_keeping_venv=expected_keep_venv,
            is_skipping_venv_creation=expected_skip_venv_creation,
            config_path=expected_config_path,
            selected_checks=expected_checks,
        )
        mock_grader.return_value.grade.assert_called_once_with(expected_project_root, expected_student_id)

    @patch("desktop.main.get_args")
    @patch("desktop.main.build_reporter")
    def test_07_build_reporter_called(self, mock_build_reporter: MagicMock, mock_get_args: MagicMock) -> None:
        """Test if get_args is called when run_grader is executed."""
        # Arrange
        expected_report_format = "text"
        mock_get_args.return_value = {
            "student_id": "test_student",
            "project_root": "/path/to/project",
            "config": "/path/to/config",
            "report_format": expected_report_format,
            "verbosity": 1,
            "suppress_info": False,
            "keep_venv": False,
            "skip_venv_creation": False,
            "checks": None,
            "run_id_pattern": DEFAULT_RUN_ID_PATTERN,
        }
        # Act
        with patch("desktop.main.Grader"), patch("desktop.main.setup_logger"):
            run_grader()

        # Assert
        mock_build_reporter.assert_called_once_with(expected_report_format, is_verbose=True)

    @patch("desktop.main.get_args")
    @patch("desktop.main.build_reporter")
    @patch("desktop.main.Grader")
    @patch("desktop.main.ResultsReporter")
    def test_08_results_reporter_called(
        self,
        mock_results_reporter: MagicMock,
        mock_grader: MagicMock,
        mock_build_reporter: MagicMock,
        mock_get_args: MagicMock,
    ) -> None:
        """Test if get_args is called when run_grader is executed."""
        # Arrange
        expected_report_format = "text"
        mock_get_args.return_value = {
            "student_id": "test_student",
            "project_root": "/path/to/project",
            "config": "/path/to/config",
            "report_format": expected_report_format,
            "verbosity": 1,
            "suppress_info": False,
            "keep_venv": False,
            "skip_venv_creation": False,
            "checks": None,
            "run_id_pattern": DEFAULT_RUN_ID_PATTERN,
        }
        mock_build_reporter.return_value = mock_results_reporter

        mocked_grade = GradingResult("test_student", 0, 0, [])
        mock_grader.return_value.grade.return_value = mocked_grade

        # Act
        with patch("desktop.main.setup_logger"):
            run_grader()

        # Assert
        mock_results_reporter.add_result.assert_called_once_with(mocked_grade)
        mock_results_reporter.to_string.assert_called_once()

    @patch("desktop.main.get_args")
    @patch("desktop.main.Grader")
    @patch("desktop.main.setup_logger")
    @patch("desktop.main.extract_run_id_from_path", side_effect=lambda p, _: Path(p).name)
    def test_09_glob_project_root_grades_each_match(
        self,
        _mock_extract_run_id: MagicMock,
        _mock_logger: MagicMock,
        mock_grader: MagicMock,
        mock_get_args: MagicMock,
    ) -> None:
        """Test that a glob project_root grades every matched directory, using its name as the run id."""
        # Arrange
        with tempfile.TemporaryDirectory() as batch_dir:
            student_a = str(Path(batch_dir, "student_a"))
            student_b = str(Path(batch_dir, "student_b"))
            Path(student_a).mkdir(parents=True)
            Path(student_b).mkdir(parents=True)

            mock_get_args.return_value = {
                "student_id": "test_student",
                "project_root": str(Path(batch_dir, "*")),
                "config": "/path/to/config",
                "report_format": "text",
                "verbosity": 1,
                "suppress_info": False,
                "keep_venv": False,
                "skip_venv_creation": False,
                "checks": None,
                "run_id_pattern": DEFAULT_RUN_ID_PATTERN,
            }

            # Act
            run_grader()

            # Assert
            assert mock_grader.return_value.grade.call_args_list == [
                call(student_a, "student_a"),
                call(student_b, "student_b"),
            ]

    @patch("desktop.main.get_args")
    @patch("desktop.main.Grader")
    @patch("desktop.main.setup_logger")
    @patch("desktop.main.extract_run_id_from_path", side_effect=lambda p, _: Path(p).name)
    def test_10_grader_error_for_one_project_does_not_stop_the_batch(
        self,
        _mock_extract_run_id: MagicMock,
        mock_setup_logger: MagicMock,
        mock_grader: MagicMock,
        mock_get_args: MagicMock,
    ) -> None:
        """Test that a GraderError for one project is logged and grading continues with the next one."""
        # Arrange
        with tempfile.TemporaryDirectory() as batch_dir:
            student_a = str(Path(batch_dir, "student_a"))
            student_b = str(Path(batch_dir, "student_b"))
            Path(student_a).mkdir(parents=True)
            Path(student_b).mkdir(parents=True)

            mock_get_args.return_value = {
                "student_id": "test_student",
                "project_root": str(Path(batch_dir, "*")),
                "config": "/path/to/config",
                "report_format": "text",
                "verbosity": 1,
                "suppress_info": False,
                "keep_venv": False,
                "skip_venv_creation": False,
                "checks": None,
                "run_id_pattern": DEFAULT_RUN_ID_PATTERN,
            }
            mock_grader.return_value.grade.side_effect = [
                GraderError("boom"),
                GradingResult("student_b", 0, 0, []),
            ]

            # Act
            return_code = run_grader()

            # Assert
            assert return_code == 1
            assert mock_grader.return_value.grade.call_count == 2
            mock_setup_logger.return_value.error.assert_called_once()

    @patch("desktop.main.get_args")
    @patch("desktop.main.Grader")
    @patch("desktop.main.setup_logger")
    @patch("desktop.main.extract_run_id_from_path", side_effect=lambda p, _: Path(p).name)
    @patch("desktop.main.resolve_project_root")
    def test_10b_bad_zip_for_one_project_does_not_stop_the_batch(
        self,
        mock_resolve_project_root: MagicMock,
        _mock_extract_run_id: MagicMock,
        mock_setup_logger: MagicMock,
        mock_grader: MagicMock,
        mock_get_args: MagicMock,
    ) -> None:
        """Test that a corrupted zip for one project is logged and grading continues with the next one."""
        # Arrange
        with tempfile.TemporaryDirectory() as batch_dir:
            student_a = str(Path(batch_dir, "student_a"))
            student_b = str(Path(batch_dir, "student_b"))
            Path(student_a).mkdir(parents=True)
            Path(student_b).mkdir(parents=True)

            mock_get_args.return_value = {
                "student_id": "test_student",
                "project_root": str(Path(batch_dir, "*")),
                "config": "/path/to/config",
                "report_format": "text",
                "verbosity": 1,
                "suppress_info": False,
                "keep_venv": False,
                "skip_venv_creation": False,
                "checks": None,
                "run_id_pattern": DEFAULT_RUN_ID_PATTERN,
            }
            mock_resolve_project_root.side_effect = [zipfile.BadZipFile("boom"), student_b]
            mock_grader.return_value.grade.return_value = GradingResult("student_b", 0, 0, [])

            # Act
            return_code = run_grader()

            # Assert
            assert return_code == 1
            assert mock_grader.return_value.grade.call_count == 1
            mock_setup_logger.return_value.error.assert_called_once()

    @patch("desktop.main.get_args")
    @patch("desktop.main.Grader")
    @patch("desktop.main.setup_logger")
    @patch("desktop.main.shutil.rmtree")
    @patch("pathlib.Path.exists")
    def test_11_work_dir_is_removed_when_present(
        self,
        mock_exists: MagicMock,
        mock_rmtree: MagicMock,
        _mock_logger: MagicMock,
        mock_grader: MagicMock,
        mock_get_args: MagicMock,
    ) -> None:
        """Test that run_grader removes the WORK_DIR temp directory when it exists after grading."""
        # Arrange
        mock_get_args.return_value = {
            "student_id": "test_student",
            "project_root": "/path/to/project",
            "config": "/path/to/config",
            "report_format": "text",
            "verbosity": 1,
            "suppress_info": False,
            "keep_venv": False,
            "skip_venv_creation": False,
            "checks": None,
            "run_id_pattern": DEFAULT_RUN_ID_PATTERN,
        }
        mock_exists.return_value = True
        mock_grader.return_value.grade.return_value = GradingResult("test_student", 0, 0, [])

        # Act
        run_grader()

        # Assert
        mock_rmtree.assert_called_once_with(const.WORK_DIR)

    @patch("desktop.main.get_args")
    @patch("desktop.main.Grader")
    @patch("desktop.main.setup_logger")
    def test_12_run_id_pattern_falls_back_to_config(
        self, _mock_logger: MagicMock, mock_grader: MagicMock, mock_get_args: MagicMock
    ) -> None:
        """Test that the config's run_id_pattern is used for batch run ids when the CLI option is not set."""
        # Arrange
        with tempfile.TemporaryDirectory() as batch_dir:
            student_a = str(Path(batch_dir, "fn111_a"))
            student_b = str(Path(batch_dir, "fn222_b"))
            Path(student_a).mkdir(parents=True)
            Path(student_b).mkdir(parents=True)

            mock_get_args.return_value = {
                "student_id": None,
                "project_root": str(Path(batch_dir, "*")),
                "config": "/path/to/config",
                "report_format": "text",
                "verbosity": 1,
                "suppress_info": False,
                "keep_venv": False,
                "skip_venv_creation": False,
                "checks": None,
                "run_id_pattern": None,
            }
            mock_grader.return_value.config = {"run_id_pattern": r"fn(\d+)_"}

            # Act
            run_grader()

            # Assert
            assert mock_grader.return_value.grade.call_args_list == [
                call(student_a, "111"),
                call(student_b, "222"),
            ]

    @patch("desktop.main.get_args")
    @patch("desktop.main.Grader")
    @patch("desktop.main.setup_logger")
    def test_13_run_id_pattern_without_group_fails(
        self, _mock_logger: MagicMock, mock_grader: MagicMock, mock_get_args: MagicMock
    ) -> None:
        """Test that a run_id_pattern without a capture group aborts the run before grading."""
        # Arrange
        mock_get_args.return_value = {
            "student_id": "test_student",
            "project_root": "/path/to/project",
            "config": "/path/to/config",
            "report_format": "text",
            "verbosity": 1,
            "suppress_info": False,
            "keep_venv": False,
            "skip_venv_creation": False,
            "checks": None,
            "run_id_pattern": r"fn\d+",
        }

        # Act
        exit_code = run_grader()

        # Assert
        assert exit_code == 1
        mock_grader.return_value.grade.assert_not_called()


class TestExpandProjectRoot:
    """Tests for the expand_project_root function."""

    def test_01_literal_path_returned_unchanged(self) -> None:
        """Verify a plain path with no glob metacharacters is never passed to glob.glob."""
        assert expand_project_root("some/literal/path") == ["some/literal/path"]

    def test_02_glob_returns_sorted_matches(self) -> None:
        """Verify a wildcard pattern expands to every match, sorted."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            student_a = str(Path(tmp_dir, "student_a"))
            student_b = str(Path(tmp_dir, "student_b"))
            Path(student_b).mkdir(parents=True)
            Path(student_a).mkdir(parents=True)

            result = expand_project_root(str(Path(tmp_dir, "*")))

            assert result == [student_a, student_b]

    def test_03_glob_with_no_matches_falls_back_to_pattern(self) -> None:
        """Verify a wildcard pattern that matches nothing falls back to the raw pattern."""
        pattern = "/nonexistent/pygrader_test_dir/*"

        assert expand_project_root(pattern) == [pattern]

    def test_04_literal_path_with_brackets_not_treated_as_character_class(self) -> None:
        """Verify a literal path containing '[' is returned as-is instead of matched as a glob."""
        pattern = "projects/[final]"

        assert expand_project_root(pattern) == [pattern]


class TestResolveProjectRoot:
    """Tests for the resolve_project_root function."""

    def test_01_non_zip_path_returned_unchanged(self) -> None:
        """Verify a plain directory path is returned unchanged, without touching the filesystem."""
        assert resolve_project_root("some/project/dir") == "some/project/dir"

    @patch("desktop.main.unzip_archive")
    @patch("desktop.main.is_path_zip", return_value=True)
    def test_02_zip_with_single_subfolder_is_flattened(self, _mock_is_zip: MagicMock, mock_unzip: MagicMock) -> None:
        """Verify that a single top-level subfolder in the extracted archive becomes the project root."""
        with tempfile.TemporaryDirectory() as extracted_dir:
            project_dir = str(Path(extracted_dir, "project"))
            Path(project_dir).mkdir(parents=True)
            mock_unzip.return_value = extracted_dir

            result = resolve_project_root("archive.zip")

            assert result == project_dir

    @patch("desktop.main.unzip_archive")
    @patch("desktop.main.is_path_zip", return_value=True)
    def test_03_zip_with_multiple_subfolders_is_not_flattened(
        self, _mock_is_zip: MagicMock, mock_unzip: MagicMock
    ) -> None:
        """Verify that multiple top-level subfolders leave the extraction root untouched."""
        with tempfile.TemporaryDirectory() as extracted_dir:
            Path(str(Path(extracted_dir, "src"))).mkdir(parents=True)
            Path(str(Path(extracted_dir, "tests"))).mkdir(parents=True)
            mock_unzip.return_value = extracted_dir

            result = resolve_project_root("archive.zip")

            assert result == extracted_dir
