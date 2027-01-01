"""Module containing the file-related functions."""

import zipfile
from pathlib import Path

import grader.utils.constants as const
from grader.exceptions import InvalidConfigError
from grader.utils.structure_validator import StructureValidator


def find_all_python_files(project_root_dir: str) -> list[str]:
    """
    Find all python files in the project directory.

    :param project_root_dir: The path to the project directory
    :return: A list of all python files in the project directory
    """
    python_structure = StructureValidator(name="Python Files", required=False, patterns=["**/*.py"])
    python_files = python_structure.get_matching_files(project_root_dir)
    return [file for file in python_files if all(ignore_path not in file for ignore_path in const.IGNORE_DIRS)]


def find_all_source_files(project_root_dir: str) -> list[str]:
    """
    Find all source files in the project directory.

    :param project_root_dir: The path to the project directory
    :return: A list of all source files in the project directory
    """
    all_files = find_all_python_files(project_root_dir)
    tests_directory = get_tests_directory_name(project_root_dir)
    test_files = find_all_test_files(tests_directory)

    return [file for file in all_files if file not in test_files]


def validate_ignored_files(check_name: str, ignored_files: list[str] | None) -> list[str]:
    """
    Validate the ignored files option of a check.

    :param check_name: The name of the check, used in the error message
    :param ignored_files: The value from the configuration
    :raises InvalidConfigError: If the value is not a list of relative glob patterns
    :return: The patterns, or an empty list if there are none
    """
    if ignored_files is None:
        return []

    # A plain string is iterable as well, and would be treated as a list of one-character patterns
    if not isinstance(ignored_files, list) or any(
        not isinstance(pattern, str) or not pattern or Path(pattern).is_absolute() for pattern in ignored_files
    ):
        raise InvalidConfigError(
            f"ignored_files for {check_name} check must be a list of paths relative to the project root, "
            f"got {ignored_files!r}"
        )

    return ignored_files


def remove_ignored_files(files: list[str], project_root_dir: str, ignored_files: list[str]) -> list[str]:
    """
    Remove the files that match any of the ignored patterns, or are inside a directory that does.

    :param files: The resolved paths of the files to filter
    :param project_root_dir: The path to the project directory
    :param ignored_files: Glob patterns, relative to the project directory
    :return: The remaining files, in their original order
    """
    if not ignored_files:
        return files

    validator = StructureValidator(name="Ignored files", required=False, patterns=ignored_files)
    ignored_paths = validator.get_matching_files(project_root_dir)
    # A path is relative to itself, so this covers both ignored files and files in ignored directories
    return [file for file in files if not any(Path(file).is_relative_to(ignored) for ignored in ignored_paths)]


def find_all_test_files(tests_directory: str | None = None) -> list[str]:
    """
    Find all test files in the project directory.

    :param tests_directory: The tests directory, defaults to None
    :return: A list of all test files in the project directory. If no tests directory is found, return an empty list
    """
    if tests_directory is None:
        return []

    test_structure = StructureValidator(name="Test Files", required=False, patterns=["**/*.py"])
    return test_structure.get_matching_files(tests_directory)


def get_tests_directory_name(project_root_dir: str) -> str | None:
    """
    Check if the project directory contains a tests directory.

    :param project_root_dir: The path to the project directory
    :returns: The path to the tests directory if found, otherwise None
    """
    for possible_directory in const.POSSIBLE_TEST_DIRS:
        possible_tests_path = Path(project_root_dir) / possible_directory
        if possible_tests_path.exists():
            return str(possible_tests_path)

    return None


def find_all_files_under_directory(directory: str, extension: str) -> list[str]:
    """
    Find all files under a directory with a specific extension.

    :param directory: The directory to search in
    :param extension: The extension of the files to search for
    :return: A list of all files under the directory with the specified extension
    :rtype: list[str]
    """
    return [str(file) for file in Path(directory).rglob(f"*{extension}") if file.is_file()]


def is_path_zip(path: str) -> bool:
    """
    Check if the path is a zip file.

    :param path: The path to check.
    :return: If the path is a valid zip file
    """
    return zipfile.is_zipfile(path)


def unzip_archive(archive_path: str, target_directory: str | None = None) -> str:
    """
    Unzip the archive containing the project.

    :param archive_path: The path to the archive to unzip
    :param target_directory: The path to the target directory where the archive will be unzipped.
    :return: The path to the target directory.
    """
    archive_path_obj = Path(archive_path)
    archive_stem = archive_path_obj.stem
    # Batch processing gives every submission's archive the same filename (e.g. "project.zip"),
    # so the parent directory name (unique per submission) is included to keep extractions apart.
    submission_dir = archive_path_obj.parent.name
    working_directory = target_directory or str(const.WORK_DIR / submission_dir / archive_stem)

    with zipfile.ZipFile(archive_path, "r") as zip_ref:
        zip_ref.extractall(working_directory)

    return working_directory
