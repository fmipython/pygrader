"""Module containing the pylint check.

It uses the pylint python library directly to run the check.
"""

import logging
import re
from io import StringIO
from pathlib import Path

from pylint.reporters.text import TextReporter

import grader.utils.constants as const
from grader.checks.abstract_check import ScoredCheck
from grader.exceptions import CheckError
from grader.models.check_result import ScoredCheckResult

# import grader.utils.files as files
from grader.utils import files, process

logger = logging.getLogger("grader")


class PylintCheck(ScoredCheck):
    """The Pylint check class."""

    def __init__(
        self,
        name: str,
        project_root: str,
        max_points: float,
        is_venv_required: bool,
        pylintrc_path: str | None = None,
        env_vars: dict[str, str] | None = None,
        assets: list[str] | None = None,
        steps: int | None = None,
    ):
        """
        Initialize the pylint check.

        :param name: The name of the check.
        :param project_root: The root directory of the project.
        :param max_points: The maximum points this check can award.
        :param is_venv_required: Whether a virtual environment is required.
        :param pylintrc_path: Optional path to custom pylintrc configuration.
        :param env_vars: Optional environment variables for the check.
        :param assets: Optional list of resource sources (paths, URLs or Cove URIs) for the check.
        :param steps: How many steps the points are awarded in. None derives them from max_points, 0 is proportional.
        """
        super().__init__(name, max_points, project_root, is_venv_required, env_vars, assets, steps)
        self.__pylint_max_score = 10
        self.__pylintrc_path = pylintrc_path or const.PYLINTRC

    def run(self) -> ScoredCheckResult:
        """
        Run the pylint check on the project.

        First, find all python files in the project, then create a custom reporter (to suppress all output).
        Run the pylint check itself and map the score within the desired bounds.

        :returns: The score from the pylint check.
        :rtype: float
        """
        self._pre_run()

        try:
            pylint_args = files.find_all_python_files(self._project_root)
        except OSError as error:
            logger.error("Error while finding python files: %s", error)
            raise CheckError("Error while finding python files") from error

        logger.debug("Running pylint check on files: %s", pylint_args)
        pylint_args.append("--fail-under=0")
        pylint_args.append("--extension-pkg-whitelist=pygame")

        if Path(self.__pylintrc_path).exists():
            pylint_args.extend(["--rcfile", self.__pylintrc_path])

        command = [str(const.PYLINT_PATH)] + pylint_args  # Current working directory is set in the process.run method
        try:
            results = process.run(command, current_directory=self._project_root, env_vars=self.env_vars)
        except (OSError, ValueError) as error:
            logger.error("Error while running pylint: %s", error)
            raise CheckError("Error while running pylint") from error

        if results.returncode != 0:
            raise CheckError("Pylint check failed")

        pylint_score = self.__get_pylint_score(results.stdout)

        logger.debug("Pylint score: %s", pylint_score)
        score = self._translate_score(pylint_score, self.__pylint_max_score)

        short_output = self.__summarize_output(results.stdout)

        return ScoredCheckResult(self.name, score, short_output, "", self.max_points)

    def __get_pylint_score(self, pylint_output: str) -> float:
        """
        Get the score from the pylint output.

        The score is the last value in the output.

        :param pylint_output: The output from the pylint check
        :return: The score from the pylint check
        """
        expression = re.compile(r"[a-zA-Z ]*(\d*.\d*)\/.*")

        for line in pylint_output.strip().split("\n"):
            if "Your code has been rated at" in line:
                match expression.match(line):
                    case re.Match() as match_result:
                        score = match_result.group(1)
                        return float(score)
                    case None:
                        logger.error("Pylint score not found")
                        raise CheckError("Pylint score not found")

        logger.error("Pylint score not found")
        raise CheckError("Pylint score not found")

    def __summarize_output(self, pylint_output: str) -> str:
        """
        Summarize the pylint output to only include the messages.

        :param pylint_output: The output from the pylint check
        :return: The summarized output
        """
        # TODO: Improve parsing to handle Windows paths (C:\path) and complex pylint output format
        # Current implementation may break with multiple colons in paths or line:column:code:message format
        summarized_output = []
        for line in pylint_output.strip().split("\n"):
            parts = line.split(":")

            if len(parts) < 2:
                continue

            file, message = parts[0], parts[-1]
            summarized_output.append(f"{file.strip()}: {message.strip()}")
        return "\n".join(summarized_output)


class PylintCustomReporter(TextReporter):
    """
    Custom reported to suppress all output.

    By default, the pylint library shows everything on the stdout.
    """

    def __init__(self) -> None:
        """Initialize the custom pylint reporter."""
        self.output = StringIO()
        super().__init__(self.output)

    def display_messages(self, layout) -> None:  # type: ignore
        """Suppress all output (custom reporter behavior)."""

    def display_reports(self, layout) -> None:  # type: ignore
        """Suppress all report output (custom reporter behavior)."""
