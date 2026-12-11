"""Desktop pygrader utilities."""

import re
import uuid

# Moodle-style: <extracted_dir>/<homework_name>/<student_id>-<student_name>_<number>_assignsubmission_file/<file>.zip
DEFAULT_RUN_ID_PATTERN = r"(?:.*\/)?([0-9A-Z]*)-.*\/.*"


def extract_run_id_from_path(path: str, pattern: str = DEFAULT_RUN_ID_PATTERN) -> str:
    """
    Extract the run ID from the project root path.

    :param path: The path to a project directory or a zip archive containing one.
    :param pattern: Regex searched in the path; its first capture group is the run ID.
    :return: The run ID extracted from the path, or a random uuid if nothing was captured.
    """
    match re.search(pattern, path):
        case None:
            return str(uuid.uuid4())
        case matched:
            return matched.group(1) or str(uuid.uuid4())
