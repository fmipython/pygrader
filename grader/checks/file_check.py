"""
Module containing the file check.

It checks if a given file exists in the project.
"""

from pathlib import Path

from grader.checks.abstract_check import NonScoredCheck
from grader.models.check_result import NonScoredCheckResult


class FileCheck(NonScoredCheck):
    """The file check class."""

    def __init__(
        self,
        name: str,
        project_root: str,
        file_name: str,
        is_fatal: bool = False,
        is_venv_required: bool = False,
        env_vars: dict[str, str] | None = None,
        assets: list[str] | None = None,
    ):
        """
        Initialize the file check.

        :param name: The name of the check.
        :param project_root: The root directory of the project.
        :param file_name: Path to the file, relative to the project root.
        :param is_fatal: Whether the check is fatal.
        :param is_venv_required: Whether a virtual environment is required.
        :param env_vars: Optional environment variables for the check.
        :param assets: Optional list of resource sources (paths, URLs or Cove URIs) for the check.
        """
        super().__init__(name, project_root, is_fatal, is_venv_required, env_vars, assets)

        self.__file_name = file_name

    def run(self) -> NonScoredCheckResult:
        """
        Run the file check on the project.

        :return: The result of the file check.
        """
        self._pre_run()

        if (Path(self._project_root) / self.__file_name).is_file():
            return NonScoredCheckResult(self.name, True, "", "")

        return NonScoredCheckResult(self.name, False, f"{self.__file_name} not found", "")
