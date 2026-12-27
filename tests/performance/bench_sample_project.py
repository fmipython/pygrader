"""
Print the time (s), CPU (%) and memory (MB) used by each check when grading the sample project, as CSV.

Needs the sample project (`just setup_sample_project`):

    uv run python -m tests.performance.bench_sample_project --experiments 10
"""

import argparse
import csv
import statistics
import sys
from pathlib import Path
from typing import NamedTuple

from tests.performance.resource_usage import ResourceUsage, monitor_resources
from tests.performance.run_pygrader import profile_pygrader

PROJECT_PATH = Path(__file__).parents[2] / "pygrader-sample-project"
CONFIG_PATH = Path(__file__).parent / "config_pygrader_sample_project.json"

# The name to print, the module that is timed, and the check (or phase) whose resource usage is measured
ROWS = [
    ("Total", "desktop/main.py", "total"),
    ("Requirements", "grader/checks/requirements_check.py", "requirements"),
    ("Pylint", "grader/checks/pylint_check.py", "pylint"),
    ("Type hints", "grader/checks/type_hints_check.py", "type-hints"),
    ("Coverage", "grader/checks/coverage_check.py", "coverage"),
    ("Structure", "grader/checks/structure_check.py", "structure"),
    ("Tests", "grader/checks/run_tests_check.py", "tests"),
    ("Complexity", "grader/checks/complexity_check.py", "complexity"),
    ("File", "grader/checks/file_check.py", "file"),
    ("Virtual environment", "grader/utils/virtual_environment.py", "venv"),
]


class ModuleStats(NamedTuple):
    """Statistics of the seconds spent in a module across all experiments."""

    average: float
    percentile_90: float
    standard_deviation: float


class BenchmarkResult(NamedTuple):
    """The time per module, slowest average first, and the resource usage per check, in the order they ran."""

    modules: dict[str, ModuleStats]
    checks: dict[str, ResourceUsage]


def get_stats(times: list[float]) -> ModuleStats:
    """
    Calculate the statistics of the times measured for one module.

    :param times: The seconds measured in each experiment.
    :return: The statistics. A single measurement has a standard deviation of 0.
    """
    if len(times) == 1:
        return ModuleStats(times[0], times[0], 0.0)

    percentile_90 = statistics.quantiles(times, n=10, method="inclusive")[-1]
    return ModuleStats(statistics.mean(times), percentile_90, statistics.stdev(times))


def combine_usages(usages: list[ResourceUsage]) -> ResourceUsage:
    """
    Combine the resource usage of one check across all experiments.

    :param usages: The usage in each experiment.
    :return: The mean of the averages, and the highest of the peaks.
    """
    average_cpu, peak_cpu, average_memory, peak_memory = zip(*usages, strict=True)
    return ResourceUsage(statistics.mean(average_cpu), max(peak_cpu), statistics.mean(average_memory), max(peak_memory))


def bench_project(
    project_path: str, config_path: str, experiments: int = 1, is_failure_allowed: bool = False
) -> BenchmarkResult:
    """
    Profile pygrader on a project several times.

    :param project_path: The project to grade, or a glob matching several.
    :param config_path: The config to grade with.
    :param experiments: How many times to run pygrader.
    :param is_failure_allowed: Whether to continue when some of the projects fail grading.
    :return: The time per module and the resource usage per check.
    """
    if experiments < 1:
        raise ValueError("The number of experiments must be at least 1")

    times, usages = [], []
    for _ in range(experiments):
        with monitor_resources() as usage:
            times.append(profile_pygrader(project_path, config_path, is_failure_allowed))
        usages.append(usage)

    modules = {module: get_stats([run[module] for run in times]) for module in times[0]}
    slowest_first = dict(sorted(modules.items(), key=lambda item: item[1].average, reverse=True))
    checks = {check: combine_usages([run[check] for run in usages]) for check in usages[0]}
    return BenchmarkResult(slowest_first, checks)


def main(description: str | None, project_path: str, config_path: str, is_failure_allowed: bool = False) -> None:
    """
    Run the benchmark with the CLI arguments and print the results as CSV.

    :param description: The description to show in the CLI help.
    :param project_path: The project to grade, or a glob matching several.
    :param config_path: The config to grade with.
    :param is_failure_allowed: Whether to continue when some of the projects fail grading.
    """
    parser = argparse.ArgumentParser(description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-n", "--experiments", type=int, default=1, help="how many times to run pygrader (default: 1)")
    args = parser.parse_args()
    if args.experiments < 1:
        parser.error("--experiments must be at least 1")

    result = bench_project(project_path, config_path, args.experiments, is_failure_allowed)

    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["Name", "Average", "90th", "std dev", "avg CPU", "peak CPU", "avg mem", "peak mem"])
    for name, module, check in ROWS:
        if check not in result.checks:  # Not part of the config
            continue
        times = [f"{seconds:.3f}" for seconds in result.modules[module]]
        usage = [f"{value:.1f}" for value in result.checks[check]]
        writer.writerow([name, *times, *usage])


if __name__ == "__main__":
    main(__doc__, str(PROJECT_PATH), str(CONFIG_PATH))
