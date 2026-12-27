"""
Print the time (s), CPU (%) and memory (MB) used by each check when grading all homework 3 submissions, as CSV.

All submissions are graded in one batch, so the times are for the whole batch. Submissions that fail are skipped.

    uv run python -m tests.performance.bench_hw3 --experiments 10
"""

from tests.performance.bench_sample_project import main

PROJECT_PATH = "/Users/lyubolp/homeworks-solutions-2026/hw3/hw3_bench/**/*.zip"
CONFIG_PATH = "/Users/lyubolp/homeworks-2026/homework3/tests/pygrader_config3.json"

if __name__ == "__main__":
    main(__doc__, PROJECT_PATH, CONFIG_PATH, is_failure_allowed=True)
