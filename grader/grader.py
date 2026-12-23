"""Module containing the Grader class."""

import os
import shutil
from logging import Logger
from pathlib import Path

import grader.utils.constants as const
from grader.checks.abstract_check import AbstractCheck, NonScoredCheck, ScoredCheck
from grader.checks.checks_factory import create_checks, create_group_checks
from grader.exceptions import (
    CheckError,
    InvalidCheckError,
    InvalidConfigError,
    InvalidProjectRootError,
    VirtualEnvironmentError,
)
from grader.models.check_result import CheckResult, NonScoredCheckResult, ScoredCheckResult
from grader.models.grading_result import GradingResult
from grader.utils.config import load_config
from grader.utils.logger import setup_logger
from grader.utils.virtual_environment import VirtualEnvironment


class Grader:
    """Main grader class that orchestrates the grading process."""

    def __init__(
        self,
        logger: Logger | None = None,
        config_path: str | None = None,
        is_keeping_venv: bool = False,
        is_skipping_venv_creation: bool = False,
        selected_checks: list[str] | None = None,
    ):
        """
        Initialize the Grader.

        :param logger: The logger instance for output.
        :param config_path: Optional path to configuration file.
        :param is_keeping_venv: Whether to keep the virtual environment after grading.
        :param is_skipping_venv_creation: Whether to skip virtual environment creation.
        :param selected_checks: If provided, only checks with a matching name will be run.
        """
        self.__logger = logger or setup_logger()

        self.__logger.info("Python project grader, %s", const.VERSION)
        self.__is_keeping_venv = is_keeping_venv
        self.__is_skipping_venv_creation = is_skipping_venv_creation
        self.__selected_checks = selected_checks
        try:
            if config_path is None:
                raise InvalidConfigError("No configuration source provided")

            self.__logger.info("Loading configuration from file: %s", config_path)
            self.__config = load_config(config_path)

            self.__logger.debug(f"Config contents: {self.__config}")
        except InvalidConfigError:
            self.__logger.error("Error with the configuration file")
            self.__logger.exception("Error with the configuration file")
            raise

        self.__logger.debug("Configuration file: %s", config_path)
        self.__logger.debug("Keeping virtual environment: %s", is_keeping_venv)
        self.__logger.debug("Skipping virtual environment creation: %s", is_skipping_venv_creation)
        self.__logger.debug("Selected checks: %s", selected_checks)
        self.__logger.debug("PYTHONPATH: %s", os.environ.get("PYTHONPATH", "Not set"))

    @property
    def config(self) -> dict:
        """The loaded configuration."""
        return self.__config

    def grade(self, project_root: str, run_id: str) -> GradingResult:
        """
        Run all checks against a project and return their results.

        :param project_root: The root directory of the project to grade.
        :param run_id: Optional ID of the current run, used for logging.
        :return: A list of CheckResult objects containing the results of the checks.
        """
        if run_id is not None:
            self.__logger.info("Running checks for student %s", run_id)
        self.__logger.debug("Project root: %s", project_root)

        if not Path(project_root).exists():
            self.__logger.error("Project root directory does not exist")
            raise InvalidProjectRootError("Project root directory does not exist")

        try:
            scores = self.__run_checks(project_root)
        except (InvalidCheckError, VirtualEnvironmentError):
            self.__logger.error("Grading failed for project %s", project_root)
            self.__logger.exception("Grading failed for project %s", project_root)
            raise
        finally:
            self.__cleanup(project_root)

        total_score = sum(score.result for score in scores if isinstance(score, ScoredCheckResult))
        max_score = sum(score.max_score for score in scores if isinstance(score, ScoredCheckResult))

        return GradingResult(run_id, total_score, max_score, scores)

    def run_group_checks(self, submissions: list[tuple[str, str]]) -> list[list[CheckResult]]:
        """
        Run the checks that compare submissions with each other.

        :param submissions: The run ID and project root of each submission.
        :raises InvalidConfigError: If the configuration of the checks is invalid.
        :raises InvalidCheckError: If a selected check is not in the configuration.
        :return: The check results of each submission, in the order the submissions were given.
        """
        results: list[list[CheckResult]] = [[] for _ in submissions]
        checks = create_group_checks(self.__config, self.__selected_checks)

        if checks and len(submissions) < 2:
            self.__logger.warning("Skipping %s: at least two submissions are needed", ", ".join(c.name for c in checks))
            return results

        for check in checks:
            try:
                check_results = check.run(submissions)
            except CheckError as error:
                self.__logger.error("Check failed: %s", error)
                check_results = [NonScoredCheckResult(check.name, False, "", str(error)) for _ in submissions]

            for submission_results, check_result in zip(results, check_results, strict=True):
                submission_results.append(check_result)

        return results

    def __run_checks(self, project_root: str) -> list[CheckResult]:
        """
        Run all checks against a project and return their results.

        :param project_root: The root directory of the project to grade.
        :return: A list of CheckResult objects containing the results of the checks.
        """
        non_venv_checks, venv_checks = create_checks(
            self.__config, project_root, selected_checks=self.__selected_checks
        )

        scores = []
        for check in non_venv_checks:
            check_result = self.__run_check(check)

            # TODO - Not really a fan of this, but for now can't think of a better way to do it
            if (
                isinstance(check_result, NonScoredCheckResult)
                and isinstance(check, NonScoredCheck)
                and check.is_fatal
                and check_result.result is False
            ):
                return [check_result]

            scores.append(check_result)

        if self.__is_skipping_venv_creation or len(venv_checks) == 0:
            return scores

        venv_config = self.__config.get("venv", {})

        with VirtualEnvironment(
            project_root,
            is_keeping_venv_after_run=self.__is_keeping_venv,
            **venv_config,
        ):
            for check in venv_checks:
                check_result = self.__run_check(check)

                # TODO - Not really a fan of this, but for now can't think of a better way to do it
                if (
                    isinstance(check_result, NonScoredCheckResult)
                    and isinstance(check, NonScoredCheck)
                    and check.is_fatal
                    and check_result.result is False
                ):
                    return [check_result]

                scores.append(check_result)
        return scores

    def __run_check(self, check: AbstractCheck) -> CheckResult:
        """
        Run a single check and return the result.

        :param check: The check to run, which can be either a scored or non-scored check.
        :raises TypeError: If the check is of an unknown type.
        :return: The result of the check.
        """
        try:
            check_result = check.run()
        except CheckError as error:
            self.__logger.error("Check failed: %s", error)

            # TODO - Pass the information from the exception
            match check:
                case ScoredCheck():
                    check_result = ScoredCheckResult(check.name, 0, "", str(error), check.max_points)
                case NonScoredCheck():
                    check_result = NonScoredCheckResult(check.name, False, "", str(error))
                case _:
                    raise TypeError(f"Unknown check type: {type(check)}") from error

        self.__logger.debug("Check result: %s", check_result)
        return check_result

    def __cleanup(self, project_root: str) -> None:
        """
        Cleanup temporary files created during the grading process.

        This is called at the end of grading to ensure no temporary files are left behind.

        :param project_root: The root directory of the project that was graded.
        """
        shutil.rmtree(const.TEMP_FILES_DIR, ignore_errors=True)

        (Path(project_root) / const.COVERAGE_FILE).unlink(missing_ok=True)
        shutil.rmtree(Path(project_root) / const.PYTEST_CACHE, ignore_errors=True)
