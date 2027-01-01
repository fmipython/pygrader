"""
Module containing a class representing an abstract check.

Each check should inherit from this class.
"""

import itertools
import logging
import math
from abc import ABC, abstractmethod

from grader.exceptions import CheckError, InvalidConfigError
from grader.models.check_result import CheckResult, NonScoredCheckResult
from grader.utils.external_resources import Resource
from grader.utils.logger import VERBOSE
from grader.utils.virtual_environment import VirtualEnvironment

logger = logging.getLogger("grader")


class AbstractCheck[T](ABC):
    """Each check has a name and a project root path."""

    def __init__(
        self,
        name: str,
        project_root: str,
        is_venv_required: bool = False,
        env_vars: dict[str, str] | None = None,
        assets: list[str] | None = None,
    ):
        """
        Initialize the check.

        :param name: The name of the check.
        :param project_root: The root directory of the project.
        :param is_venv_required: Whether a virtual environment is required.
        :param env_vars: Optional environment variables for the check.
        :param assets: Optional list of resource sources (paths, URLs or Cove URIs) for the check.
        """
        self._name = name
        self._project_root = project_root
        self._is_venv_required = is_venv_required
        self._env_vars = env_vars
        self._assets = [Resource(source) for source in assets] if assets else []

    @abstractmethod
    def run(self) -> CheckResult[T]:
        """
        Execute the check.

        :returns: The result of the check.
        :rtype: Optional[T]
        """

    @property
    def name(self) -> str:
        """
        Get the name of the check.

        :returns: The name of the check.
        :rtype: str
        """
        return self._name

    @property
    def env_vars(self) -> dict[str, str] | None:
        """
        Get the environment variables for the check.

        :returns: The environment variables for the check.
        :rtype: Optional[dict[str, str]]
        """
        return self._env_vars

    @property
    def assets(self) -> list[Resource]:
        """
        Get the assets for the check.

        :returns: The assets for the check.
        :rtype: list[Resource]
        """
        return self._assets

    @staticmethod
    def is_running_within_venv() -> bool:
        """
        Determine if the check is running within a virtual environment.

        :returns: True if running within a virtual environment, False otherwise.
        :rtype: bool
        """
        return VirtualEnvironment.is_initialized

    def _pre_run(self) -> None:
        """
        Pre-run checks to ensure the environment is set up correctly.

        :raises CheckError: If the check requires a virtual environment and is not running within one.
        """
        if self._is_venv_required and not self.is_running_within_venv():
            raise CheckError("Virtual environment is required for this check")

        logger.log(VERBOSE, "Running %s", self.name)


class ScoredCheck(AbstractCheck[float]):
    """Each scored check has a maximum amount of points."""

    def __init__(
        self,
        name: str,
        max_points: float,
        project_root: str,
        is_venv_requred: bool = False,
        env_vars: dict[str, str] | None = None,
        assets: list[str] | None = None,
        steps: int | None = None,
    ):
        """
        Initialize the scored check.

        :param name: The name of the check.
        :param max_points: The maximum points this check can award.
        :param project_root: The root directory of the project.
        :param is_venv_requred: Whether a virtual environment is required.
        :param env_vars: Optional environment variables for the check.
        :param assets: Optional list of resource sources (paths, URLs or Cove URIs) for the check.
        :param steps: How many steps the points are awarded in, see _translate_score.
        :raises InvalidConfigError: If steps is not a non-negative integer.
        """
        super().__init__(name, project_root, is_venv_requred, env_vars, assets)

        # bool is a subclass of int, but true/false are not valid amounts of steps
        if steps is not None and (not isinstance(steps, int) or isinstance(steps, bool) or steps < 0):
            raise InvalidConfigError(f"Steps for {name} check must be a non-negative integer, got {steps!r}")

        self._max_points = max_points
        self._steps = steps

    @property
    def max_points(self) -> float:
        """Return the maximum amount of points that can be achieved by the check."""
        return self._max_points

    def _translate_score(self, value: float, value_max: float) -> float:
        """
        Translate the raw value of a tool into points, based on the configured amount of steps.

        - ``None``: the amount of steps is derived from the max points
        - ``0``: the points are proportional to the value
        - ``N``: the points are awarded in ``N`` equal steps

        :param value: The raw value produced by the tool (e.g. pylint score, coverage percentage).
        :param value_max: The maximum raw value the tool can produce.
        :raises CheckError: If max points is set to -1.
        :return: The translated score.
        """
        if self._max_points == -1:
            raise CheckError(f"Max points for {self.name} check is set to -1")

        if self._steps is None:
            return self.__translate_by_max_points(value, value_max)

        fraction = min(max(value / value_max, 0), 1)

        if self._steps > 0:
            # N steps need N + 1 regions, as the first region awards 0 points.
            # The rounding keeps float errors from pushing a value on a boundary into the lower region.
            region = math.floor(round(fraction * (self._steps + 1), 9))
            fraction = min(region / self._steps, 1)

        return self._max_points if fraction == 1 else round(fraction * self._max_points, 2)

    def __translate_by_max_points(self, value: float, value_max: float) -> float:
        """
        Split ``[0, value_max]`` into equal regions and award points based on the region ``value`` falls in.

        There are ``ceil(max_points) + 1`` regions, awarding ``0, step, 2 * step, ..., max_points``
        where ``step = max_points / ceil(max_points)``. For an integer ``max_points`` the step is 1.

        :param value: The raw value produced by the tool (e.g. pylint score, coverage percentage).
        :param value_max: The maximum raw value the tool can produce.
        :return: The translated score.
        """
        region_count = math.ceil(self._max_points)
        points_per_region = self._max_points / region_count if region_count else 0

        step = value_max / (region_count + 1)
        steps = [i * step for i in range(region_count + 2)]

        for region, (start, end) in enumerate(itertools.pairwise(steps)):
            if round(start, 2) <= round(value, 2) < round(end, 2):
                # Keep integer scores for integer max points
                return region if points_per_region == 1 else round(region * points_per_region, 2)

        return self._max_points


class NonScoredCheck(AbstractCheck[bool]):
    """Non-scored checks do not have a maximum amount of points."""

    def __init__(
        self,
        name: str,
        project_root: str,
        is_fatal: bool,
        is_venv_requred: bool = False,
        env_vars: dict[str, str] | None = None,
        assets: list[str] | None = None,
    ):
        """
        Initialize the non-scored check.

        :param name: The name of the check.
        :param project_root: The root directory of the project.
        :param is_fatal: Whether the check is fatal.
        :param is_venv_requred: Whether a virtual environment is required.
        :param env_vars: Optional environment variables for the check.
        :param assets: Optional list of resource sources (paths, URLs or Cove URIs) for the check.
        """
        super().__init__(name, project_root, is_venv_requred, env_vars, assets)
        self._is_fatal = is_fatal

    @property
    def is_fatal(self) -> bool:
        """Return True if the check failing is fatal, False otherwise."""
        return self._is_fatal


class GroupCheck(ABC):
    """Group checks run once over all submissions, but produce a separate result for each of them."""

    def __init__(self, name: str):
        """
        Initialize the group check.

        :param name: The name of the check.
        """
        self._name = name

    @property
    def name(self) -> str:
        """Return the name of the check."""
        return self._name

    @abstractmethod
    def run(self, submissions: list[tuple[str, str]]) -> list[NonScoredCheckResult]:
        """
        Execute the check.

        :param submissions: The run ID and project root of each submission.
        :returns: The result of each submission, in the order they were given.
        """

    def _pre_run(self) -> None:
        """Log that the check is starting."""
        logger.log(VERBOSE, "Running %s", self.name)
