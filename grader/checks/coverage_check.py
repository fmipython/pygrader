"""Module containing the unit test code coverage check."""

import logging

from grader.checks.abstract_check import ScoredCheck
from grader.exceptions import CheckError
from grader.models.check_result import ScoredCheckResult
from grader.utils.constants import (
    COVERAGE_PATH,
    COVERAGE_REPORT_ARGS,
    COVERAGE_REPORT_ARGS_NO_FORMAT,
    COVERAGE_RUN_ARGS,
    COVERAGE_RUN_PYTEST_ARGS,
)
from grader.utils.files import find_all_source_files, remove_ignored_files, validate_ignored_files
from grader.utils.process import run

logger = logging.getLogger("grader")


class CoverageCheck(ScoredCheck):
    """The Coverage check class."""

    def __init__(
        self,
        name: str,
        project_root: str,
        max_points: float,
        is_venv_required: bool,
        env_vars: dict[str, str] | None = None,
        assets: list[str] | None = None,
        steps: int | None = None,
        ignored_files: list[str] | None = None,
    ):
        """
        Initialize the coverage check.

        :param name: The name of the check.
        :param project_root: The root directory of the project.
        :param max_points: The maximum points this check can award.
        :param is_venv_required: Whether a virtual environment is required.
        :param env_vars: Optional environment variables for the check.
        :param assets: Optional list of resource sources (paths, URLs or Cove URIs) for the check.
        :param steps: How many steps the points are awarded in. None derives them from max_points, 0 is proportional.
        :param ignored_files: Glob patterns, relative to the project root, of files and directories to leave out.
        :raises InvalidConfigError: If ignored_files is not a list of relative glob patterns.
        """
        super().__init__(name, max_points, project_root, is_venv_required, env_vars, assets, steps)

        self.__coverage_full_path = str(COVERAGE_PATH)
        self.__ignored_files = validate_ignored_files(name, ignored_files)

    def run(self) -> ScoredCheckResult:
        """
        Run the coverage check on the project.

        :returns: The score from the coverage check.
        :rtype: float
        """
        self._pre_run()

        self.__coverage_run()

        coverage_report_result = self.__coverage_report()

        if coverage_report_result is None:
            raise CheckError("Coverage report generation failed")

        score = self._translate_score(coverage_report_result, 100)
        return ScoredCheckResult(
            self.name, score, f"Tests cover {coverage_report_result:.2f}% of the code", "", self.max_points
        )

    def __coverage_run(self) -> None:
        """Run the coverage tool on the project."""
        command = [self.__coverage_full_path] + COVERAGE_RUN_ARGS + COVERAGE_RUN_PYTEST_ARGS

        try:
            output = run(command, current_directory=self._project_root, env_vars=self.env_vars)
        except (OSError, ValueError) as e:
            logger.error("Coverage run failed: %s", e)
            raise CheckError("Coverage run failed") from e

        if output.returncode != 0:
            logger.error("Coverage run failed. stdout: %s. stderr: %s", output.stdout, output.stderr)
            raise CheckError(f"Coverage run failed: {output.stdout}")

    def __find_files_to_report(self) -> list[str]:
        """
        Find the source files that count towards the coverage.

        :raises CheckError: If all source files are ignored.
        :return: The source files, without the ignored ones.
        """
        source_files = find_all_source_files(self._project_root)

        remaining_files = remove_ignored_files(source_files, self._project_root, self.__ignored_files)
        logger.debug("Files ignored by coverage: %s", sorted(set(source_files) - set(remaining_files)))

        # Without any files as arguments, coverage would report on everything, including the ignored files
        if source_files and not remaining_files:
            raise CheckError("No source files left to check for coverage, after removing the ignored ones")

        return remaining_files

    def __coverage_report(self) -> int:
        """Generate a report from the coverage tool."""
        source_files = self.__find_files_to_report()

        try:
            command = [self.__coverage_full_path] + COVERAGE_REPORT_ARGS_NO_FORMAT + source_files
            _ = run(command, current_directory=self._project_root, env_vars=self.env_vars)
        except (OSError, ValueError) as e:
            logger.error("Coverage report (no format) failed: %s", e)
            raise CheckError("Coverage report (no format) failed") from e

        try:
            command = [self.__coverage_full_path] + COVERAGE_REPORT_ARGS + source_files
            output = run(command, current_directory=self._project_root, env_vars=self.env_vars)
        except (OSError, ValueError) as e:
            logger.error("Coverage report (with format) failed: %s", e)
            raise CheckError("Coverage report (with format) failed") from e

        if output.returncode != 0:
            logger.error("Coverage report failed")
            raise CheckError("Coverage report failed")

        return int(output.stdout)
