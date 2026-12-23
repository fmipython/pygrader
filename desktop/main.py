"""
Main entry point of the program.

Calls all the checks, and stores their results.
"""

import glob
import logging
import re
import shutil
import zipfile
from pathlib import Path

import grader.utils.constants as const
from desktop.cli import get_args
from desktop.utils import DEFAULT_RUN_ID_PATTERN, extract_run_id_from_path
from grader.exceptions import GraderError
from grader.grader import Grader
from grader.models.check_result import CheckResult
from grader.utils.files import is_path_zip, unzip_archive
from grader.utils.logger import setup_logger
from grader.utils.results_reporter import (
    CSVResultsReporter,
    JSONResultsReporter,
    PlainTextResultsReporter,
    ResultsReporter,
)


def build_reporter(report_format: str, is_verbose: bool) -> ResultsReporter:
    """
    Build a results reporter based on the specified report format.

    :param report_format: The format of the report (e.g., "json", "csv", "text").
    :return: An instance of a ResultsReporter subclass.
    """
    match report_format:
        case "json":
            return JSONResultsReporter(is_verbose)
        case "csv":
            return CSVResultsReporter(is_verbose)
        case "text":
            return PlainTextResultsReporter(is_verbose)
        case _:
            return PlainTextResultsReporter(is_verbose)


def expand_project_root(pattern: str) -> list[str]:
    """
    Expand project_root into the list of paths to grade.

    Only patterns containing glob metacharacters (``*``, ``?``, ``[``) are treated as globs; a
    pattern with none of these characters is returned as-is. A path containing ``[`` (e.g.
    "[test]") is therefore treated as a glob (a character class), not a literal directory name.
    A glob that matches nothing falls back to the raw pattern, so a bad pattern still surfaces
    InvalidProjectRootError from grade() below instead of silently grading zero projects.

    :param pattern: The CLI project_root argument - a literal path or a glob pattern.
    :return: The list of paths to grade.
    """
    if not any(char in pattern for char in "*?["):
        return [pattern]

    return sorted(glob.glob(pattern, recursive=True)) or [pattern]


def resolve_project_root(path: str) -> str:
    """
    Resolve a single project path or archive to the directory that should be graded.

    :param path: The path to a project directory or a zip archive containing one.
    :return: The path to the directory to grade.
    """
    if not is_path_zip(path):
        return path

    project_root = unzip_archive(path)

    # If the unzipped folder contains only one subfolder (except MACOS subdirectories), use that as the project root
    project_root_dir = Path(project_root)
    subdirs = [
        directory
        for directory in project_root_dir.iterdir()
        if directory.is_dir() and directory.name not in const.IGNORE_DIRS
    ]

    file_extensions = {file.suffix for file in project_root_dir.iterdir() if file.is_file()}

    if len(subdirs) == 1 and ".py" not in file_extensions:
        project_root = str(subdirs[0])

    return project_root


def collect_submissions(
    paths: list[str], student_id: str, run_id_pattern: str, logger: logging.Logger
) -> list[tuple[str, str]]:
    """
    Resolve each path to a run ID and a directory to grade, leaving out the ones that cannot be resolved.

    :param paths: The paths to the project directories or zip archives.
    :param student_id: The run ID to use when there is only one path.
    :param run_id_pattern: Regex extracting the run ID from each path when there are several.
    :param logger: The logger for the paths that cannot be resolved.
    :return: The run ID and project root of each submission.
    """
    submissions = []

    for path in paths:
        try:
            project_root = resolve_project_root(path)
        except (OSError, zipfile.BadZipFile) as error:
            logger.error("Could not resolve project root for %s: %s", path, error)
            continue

        run_id = extract_run_id_from_path(path, run_id_pattern) if len(paths) > 1 else student_id
        submissions.append((run_id, project_root))

    return submissions


def run_grader() -> int:
    """Run the grader application."""
    args = get_args()
    is_suppressing_info = args["report_format"] == "json" or args["report_format"] == "csv" or args["suppress_info"]

    matched_paths = expand_project_root(args["project_root"])
    is_batch = len(matched_paths) > 1

    logger = setup_logger(
        args["student_id"] if not is_batch else None,
        verbosity=args["verbosity"],
        suppress_info=is_suppressing_info,
    )

    grader = Grader(
        logger,
        is_keeping_venv=args["keep_venv"],
        is_skipping_venv_creation=args["skip_venv_creation"],
        config_path=args["config"],
        selected_checks=args["checks"],
    )

    run_id_pattern = args["run_id_pattern"] or grader.config.get("run_id_pattern", DEFAULT_RUN_ID_PATTERN)
    try:
        if re.compile(run_id_pattern).groups < 1:
            raise re.error("pattern needs a capture group for the run id")
    except re.error as error:
        logger.error("Invalid run id pattern %r: %s", run_id_pattern, error)
        return 1

    reporter = build_reporter(args["report_format"], is_verbose=args["verbosity"] >= 1)

    submissions = collect_submissions(matched_paths, args["student_id"], run_id_pattern, logger)
    has_failure = len(submissions) < len(matched_paths)

    # Run first, so a submission that later fails its own grading is still compared with the others
    group_results: list[list[CheckResult]] = [[] for _ in submissions]
    try:
        group_results = grader.run_group_checks(submissions)
    except GraderError as error:
        logger.error("Group checks failed: %s", error)
        has_failure = True

    for index, (run_id, project_root) in enumerate(submissions):
        try:
            grade = grader.grade(project_root, run_id)

        except GraderError:
            logger.error("Grading failed for project %s", project_root)
            has_failure = True
            continue

        grade.results.extend(group_results[index])
        reporter.add_result(grade)

    # TODO - Add output to a file
    print(reporter.to_string())

    if const.WORK_DIR.exists():
        shutil.rmtree(const.WORK_DIR)

    return 1 if has_failure else 0
