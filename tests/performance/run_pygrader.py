"""Profile a full pygrader run, measuring the time spent in each module."""

import contextlib
import io
import pstats
import sys
from pathlib import Path
from unittest.mock import patch

from desktop.main import run_grader

try:
    from profiling import tracing  # type: ignore[import-not-found]
except ImportError:  # Python < 3.15, where the same profiler is called cProfile
    import cProfile as tracing

REPO_ROOT = Path(__file__).parents[2]


def profile_pygrader(project_path: str, config_path: str, is_failure_allowed: bool = False) -> dict[str, float]:
    """
    Profile run_pygrader and measure the time spent in each module.

    :param project_path: The project to grade, as accepted by the CLI.
    :param config_path: The config to grade with, as accepted by the CLI (local path, URL or Cove URI).
    :param is_failure_allowed: Whether to only warn when some of the projects fail grading, instead of exiting.
    :return: The seconds per module path, relative to the repo root, slowest first.
    """
    profiler = tracing.Profile()
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        return_code = profiler.runcall(_run_pygrader, project_path, config_path)

    if return_code != 0 and is_failure_allowed:
        print("Some projects failed grading, see the log above", file=sys.stderr)
    elif return_code != 0:
        sys.exit(f"{output.getvalue()}\nGrading failed, not showing timings")

    times = _get_module_times(pstats.Stats(profiler))
    slowest_first = sorted(times.items(), key=lambda item: item[1], reverse=True)
    return {str(Path(path).relative_to(REPO_ROOT)): seconds for path, seconds in slowest_first}


def _run_pygrader(project_path: str, config_path: str) -> int:
    """
    Run the grader with mocked CLI arguments.

    :param project_path: The project to grade, as accepted by the CLI.
    :param config_path: The config to grade with, as accepted by the CLI (local path, URL or Cove URI).
    :return: The return code of the grader.
    """
    with patch("sys.argv", ["pygrader.py", project_path, "--config", config_path]):
        return run_grader()


def _get_module_times(stats: pstats.Stats) -> dict[str, float]:
    """
    Sum the time spent in each desktop and grader module, including everything the module calls.

    Only calls coming from another module are counted, so functions calling each other within a module are not
    counted twice.

    :param stats: The stats of the profiled run.
    :return: The seconds per module path. Modules that did not run have 0.
    """
    paths = [path for package in ("desktop", "grader") for path in (REPO_ROOT / package).rglob("*.py")]
    times = {str(path): 0.0 for path in paths if path.name != "__init__.py"}

    # ponytail: calls made through the stdlib (e.g. logging calling our formatter) are not counted, and a module
    # re-entered through another one is counted twice. Track the call stack if that ever matters.
    for (filename, _, _), (_, _, _, _, callers) in stats.stats.items():  # type: ignore[attr-defined]
        if filename not in times:
            continue
        for (caller, _, _), (_, _, _, cumulative_time) in callers.items():
            if caller != filename and (caller in times or caller == __file__):
                times[filename] += cumulative_time

    return times
