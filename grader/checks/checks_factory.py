"""Factory for creating the checks objects."""

from grader.checks.abstract_check import AbstractCheck, GroupCheck
from grader.checks.complexity_check import ComplexityCheck
from grader.checks.coverage_check import CoverageCheck
from grader.checks.file_check import FileCheck
from grader.checks.pylint_check import PylintCheck
from grader.checks.requirements_check import RequirementsCheck
from grader.checks.run_tests_check import RunTestsCheck
from grader.checks.similarity_check import SimilarityCheck
from grader.checks.spec_check import SpecCheck
from grader.checks.structure_check import StructureCheck
from grader.checks.type_hints_check import TypeHintsCheck
from grader.exceptions import InvalidCheckError, InvalidConfigError
from grader.utils.environment import merge_environment_variables

NAME_TO_CHECK: dict[str, type[AbstractCheck]] = {
    "coverage": CoverageCheck,
    "pylint": PylintCheck,
    "requirements": RequirementsCheck,
    "type-hints": TypeHintsCheck,
    "structure": StructureCheck,
    "tests": RunTestsCheck,
    "spec": SpecCheck,
    "complexity": ComplexityCheck,
    "file": FileCheck,
}

NAME_TO_GROUP_CHECK: dict[str, type[GroupCheck]] = {
    "similarity": SimilarityCheck,
}


def create_checks(
    config: dict, project_root: str, selected_checks: list[str] | None = None
) -> tuple[list[AbstractCheck], list[AbstractCheck]]:
    """
    Build two lists, containing the non-venv checks and the venv checks.

    Group checks are left out, see create_group_checks.

    :param config: The configuration dictionary.
    :type config: dict
    :param project_root: The root of the project.
    :type project_root: str
    :param selected_checks: If provided, only checks whose "name" is in this list are built.
    :type selected_checks: Optional[list[str]]
    :raises InvalidConfigError: If no checks are found in the configuration file.
    :raises InvalidCheckError: If the check name is unknown, or a requested check is not in the config.
    :return: A tuple containing the non-venv checks and the venv checks.
    :rtype: tuple[list[AbstractCheck], list[AbstractCheck]]
    """
    checks = __get_checks(config, selected_checks)

    global_env = config.get("environment", {}).get("variables", {})

    non_venv_checks = []
    venv_checks = []

    expected_keys = {"name", "is_venv_required"}
    for check in checks:
        if check.get("name") in NAME_TO_GROUP_CHECK:
            continue

        created_check = __create_check(project_root, expected_keys, check, global_env)

        is_venv = check.get("is_venv_required", False)
        if is_venv:
            venv_checks.append(created_check)
        else:
            non_venv_checks.append(created_check)

    return non_venv_checks, venv_checks


def create_group_checks(config: dict, selected_checks: list[str] | None = None) -> list[GroupCheck]:
    """
    Build the checks that run over all submissions at once.

    :param config: The configuration dictionary.
    :param selected_checks: If provided, only checks whose "name" is in this list are built.
    :raises InvalidConfigError: If there are no checks in the configuration, or a group check requires a venv.
    :raises InvalidCheckError: If a requested check is not in the config.
    :return: The group checks, in their original order.
    """
    group_checks = []
    for check in __get_checks(config, selected_checks):
        if check.get("name") not in NAME_TO_GROUP_CHECK:
            continue

        options = {**check}
        name = options.pop("name")
        if options.pop("is_venv_required", False):
            raise InvalidConfigError(f"The {name} check cannot run in a virtual environment")

        group_checks.append(NAME_TO_GROUP_CHECK[name](name, **options))

    return group_checks


def __get_checks(config: dict, selected_checks: list[str] | None) -> list[dict]:
    """
    Get the check configurations that should be built.

    :param config: The configuration dictionary.
    :param selected_checks: If provided, only checks whose "name" is in this list are returned.
    :raises InvalidConfigError: If no checks are found in the configuration file.
    :raises InvalidCheckError: If a requested check is not in the config.
    :return: The list of check configurations.
    """
    if "checks" not in config:
        raise InvalidConfigError("No checks found in the configuration file")

    if selected_checks is None:
        return config["checks"]

    return __filter_checks(config["checks"], selected_checks)


def __filter_checks(checks: list[dict], selected_checks: list[str]) -> list[dict]:
    """
    Filter the checks to only those whose "name" is in selected_checks.

    :param checks: The full list of check configurations.
    :param selected_checks: The names of the checks that should be kept.
    :raises InvalidCheckError: If a requested check name is not present in the configuration.
    :return: The filtered list of check configurations, in their original order.
    """
    available_names = {check["name"] for check in checks if "name" in check}
    unknown = set(selected_checks) - available_names

    if len(unknown) > 0:
        raise InvalidCheckError(
            f"Unknown check(s) requested: {', '.join(sorted(unknown))}. "
            f"Available in config: {', '.join(sorted(available_names))}"
        )

    return [check for check in checks if check.get("name") in selected_checks]


def __create_check(project_root: str, expected_keys: set[str], check: dict, global_env: dict) -> AbstractCheck:
    if any(key not in check for key in expected_keys):
        raise InvalidConfigError("Invalid check configuration")

    name = check["name"]

    if name not in NAME_TO_CHECK:
        raise InvalidCheckError(f"Unknown check name: {name}")

    check_env = check.get("environment", {}).get("variables", {})

    merged_env = merge_environment_variables(global_env, check_env)

    other_args = {**check}
    del other_args["name"]

    other_args.pop("environment", None)

    other_args["env_vars"] = merged_env

    check_class = NAME_TO_CHECK[name]
    created_check = check_class(name, project_root, **other_args)

    return created_check
