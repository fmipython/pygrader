"""
Measure the CPU and memory used by each check, including the processes that it starts.

The samples are taken by a separate process (this file, run as a script), so that sampling does not count as load
and does not show up in the profile.
"""

import contextlib
import json
import resource
import select
import statistics
import subprocess
import sys
import time
from collections.abc import Iterator
from typing import NamedTuple
from unittest.mock import patch

import psutil

from grader.checks.abstract_check import AbstractCheck
from grader.grader import Grader
from grader.models.check_result import CheckResult
from grader.utils.virtual_environment import VirtualEnvironment

SAMPLE_INTERVAL = 0.1
BYTES_PER_MB = 1_000_000


class ResourceUsage(NamedTuple):
    """CPU load, where 100% is one fully used core, and memory (RSS) usage."""

    average_cpu: float
    peak_cpu: float
    average_memory: float
    peak_memory: float


class Sample(NamedTuple):
    """The usage of the whole process tree. The CPU load covers the time between start and end."""

    start: float
    end: float
    cpu: float
    memory: float


class Phase(NamedTuple):
    """A part of the run, e.g. a single check."""

    name: str
    start: float
    end: float
    cpu_seconds: float
    memory_at_end: float


@contextlib.contextmanager
def monitor_resources() -> Iterator[dict[str, ResourceUsage]]:
    """
    Measure the resources used by pygrader while the context is active.

    :return: The usage per check, and for "venv" (setup and teardown) and "total". Filled in when the context exits.
    """
    usage: dict[str, ResourceUsage] = {}
    phases: list[Phase] = []
    original_run_check = Grader._Grader__run_check  # type: ignore[attr-defined]
    original_setup = VirtualEnvironment.setup
    original_teardown = VirtualEnvironment.teardown

    @contextlib.contextmanager
    def phase(name: str) -> Iterator[None]:
        start, cpu_start = time.monotonic(), _get_cpu_seconds()
        try:
            yield
        finally:
            end, cpu_end = time.monotonic(), _get_cpu_seconds()
            memory = psutil.Process().memory_info().rss / BYTES_PER_MB
            phases.append(Phase(name, start, end, cpu_end - cpu_start, memory))

    def run_check(self: Grader, check: AbstractCheck) -> CheckResult:
        with phase(check.name):
            return original_run_check(self, check)

    def setup(self: VirtualEnvironment) -> None:
        with phase("venv"):
            original_setup(self)

    def teardown(self: VirtualEnvironment) -> None:
        with phase("venv"):
            original_teardown(self)

    command = [sys.executable, "-m", "tests.performance.resource_usage", str(psutil.Process().pid)]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as sampler:
        assert sampler.stdout is not None
        sampler.stdout.readline()  # Wait for the sampler to start
        with (
            patch.object(Grader, "_Grader__run_check", run_check),
            patch.object(VirtualEnvironment, "setup", setup),
            patch.object(VirtualEnvironment, "teardown", teardown),
            phase("total"),
        ):
            yield usage
        output, _ = sampler.communicate()  # Closes stdin, which stops the sampler

    samples = [Sample(*sample) for sample in json.loads(output)]
    for name in dict.fromkeys(phase.name for phase in phases):
        usage[name] = get_usage([phase for phase in phases if phase.name == name], samples)


def get_usage(phases: list[Phase], samples: list[Sample]) -> ResourceUsage:
    """
    Combine the samples taken during the given phases.

    :param phases: The phases to measure. There are several when a check is configured more than once.
    :param samples: The samples of the whole run.
    :return: The usage during the phases.
    """
    # The average comes from the OS counters, as sampling misses the last moments of each process
    average_cpu = 100 * sum(p.cpu_seconds for p in phases) / sum(p.end - p.start for p in phases)
    cpu = [s.cpu for s in samples if any(p.start <= s.start and s.end <= p.end for p in phases)]
    # Checks shorter than the sample interval might have no samples
    memory = [s.memory for s in samples if any(p.start <= s.end <= p.end for p in phases)] or [
        p.memory_at_end for p in phases
    ]

    return ResourceUsage(average_cpu, max([*cpu, average_cpu]), statistics.mean(memory), max(memory))


def _get_cpu_seconds() -> float:
    """Return the CPU time used so far by this process and all of its finished children."""
    usages = [resource.getrusage(who) for who in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
    return sum(usage.ru_utime + usage.ru_stime for usage in usages)


def _read_process_tree(root: psutil.Process) -> tuple[dict[psutil.Process, float], float]:
    """
    Read the usage of a process and its descendants, leaving out the sampler itself.

    :param root: The process at the top of the tree.
    :return: The CPU seconds used so far by each process, and the total memory in MB.
    """
    cpu_seconds = {}
    memory = 0
    for process in [root, *root.children(recursive=True)]:
        if process == psutil.Process():
            continue
        # A process can exit after it was listed
        with contextlib.suppress(psutil.NoSuchProcess, psutil.AccessDenied), process.oneshot():
            cpu_times = process.cpu_times()
            memory += process.memory_info().rss
            cpu_seconds[process] = cpu_times.user + cpu_times.system

    return cpu_seconds, memory / BYTES_PER_MB


def _sample_until_stdin_closes(pid: int) -> None:
    """
    Sample a process tree and print the samples as JSON at the end.

    :param pid: The process at the top of the tree.
    """
    root = psutil.Process(pid)
    samples = []
    start = time.monotonic()
    previous, _ = _read_process_tree(root)
    print("ready", flush=True)

    while not select.select([sys.stdin], [], [], SAMPLE_INTERVAL)[0]:
        end = time.monotonic()
        current, memory = _read_process_tree(root)
        used = sum(seconds - previous.get(process, 0) for process, seconds in current.items())
        samples.append(Sample(start, end, 100 * used / (end - start), memory))
        start, previous = end, current

    print(json.dumps(samples))


if __name__ == "__main__":
    _sample_until_stdin_closes(int(sys.argv[1]))
