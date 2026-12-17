"""Unit tests for the FileCheck class in the file_check module."""

from pathlib import Path

from grader.checks.file_check import FileCheck
from grader.models.check_result import NonScoredCheckResult


class TestFileCheck:
    """Unit tests for the FileCheck class."""

    def test_01_file_exists(self, tmp_path: Path) -> None:
        """Test that the check passes when the file exists."""
        # Arrange
        (tmp_path / "docs").mkdir()
        (tmp_path / "docs" / "README.md").touch()
        check = FileCheck("file", str(tmp_path), file_name="docs/README.md")
        expected_result = NonScoredCheckResult("file", True, "", "")

        # Act
        actual_result = check.run()

        # Assert
        assert expected_result == actual_result

    def test_02_file_does_not_exist(self, tmp_path: Path) -> None:
        """Test that the check fails when the file is missing."""
        # Arrange
        check = FileCheck("file", str(tmp_path), file_name="docs/README.md")
        expected_result = NonScoredCheckResult("file", False, "docs/README.md not found", "")

        # Act
        actual_result = check.run()

        # Assert
        assert expected_result == actual_result

    def test_03_directory_is_not_a_file(self, tmp_path: Path) -> None:
        """Test that a directory with the given name does not count as the file."""
        # Arrange
        (tmp_path / "docs").mkdir()
        check = FileCheck("file", str(tmp_path), file_name="docs")
        expected_result = NonScoredCheckResult("file", False, "docs not found", "")

        # Act
        actual_result = check.run()

        # Assert
        assert expected_result == actual_result
