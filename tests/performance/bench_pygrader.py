"""
Print the time (s), CPU (%) and memory (MB) used by each check when grading pygrader itself, as CSV.

Uses the config of the sample project. Needs a clone of pygrader at PROJECT_PATH:

    git clone https://github.com/fmipython/pygrader ~/pygrader-bench
    uv run python -m tests.performance.bench_pygrader --experiments 10
"""

from pathlib import Path

from tests.performance.bench_sample_project import CONFIG_PATH, main

PROJECT_PATH = Path.home() / "pygrader-bench"

if __name__ == "__main__":
    main(__doc__, str(PROJECT_PATH), str(CONFIG_PATH))
