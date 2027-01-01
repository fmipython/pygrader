# pygrader

## 2.5.0

- Add optional `steps` key to the `pylint`, `coverage` and `type-hints` checks. It sets the amount of steps the points are
  awarded in, with `0` making the score proportional. Without it, scoring is unchanged
- Add optional `ignored_files` key to the `coverage` and `similarity` checks, with files and directories that do not count
  towards the coverage, or are not compared

## 2.4.1

- Add performance benchmark tests

## 2.4.0

- Add `file` check, which fails if a given file is missing from the project
- Fatal non-scored checks now stop execution
- Add `similarity` check, which compares all submissions in a batch and fails those that are too similar. It is the first
  "group" check: it runs once over all submissions, and its results are added to each submission's report

## 2.3.0

- Run ID pattern for batch grading is now configurable via `--run-id-pattern` or the `run_id_pattern` config key
- Rename `extract_student_id_from_path` to `extract_run_id_from_path`
- Expose the loaded configuration via the `Grader.config` property

## 2.2.0

- Scored checks can now have float max scores

## 2.1.1

- Show pytest stdout as part of the exception


## 2.1.0

- Add `complexity` check, which fails if any function exceeds a cognitive complexity threshold (via complexipy)
- Ship a `py.typed` marker so library users get type information; mypy no longer ignores missing imports globally
- Migrate from `os.path` to `pathlib` internally (public signatures still take `str`)
- Migrate the test suite from `unittest` to `pytest`

## 2.0.0

- Desktop Pygrader can now grade multiple projects via globs
- `Grader.grade()` now takes `project_root`
- Refactored ResultsReporter classes to support multiple projects
- Allow running only select checks
- When project is zipped without a directory, pygrader no longer fails to grade
- Introduce assets
- Add spec check, grading a project against a markdown specification via an LLM

## 1.13.0

- Structure check now supports Cove URIs for the structure file

## 1.12.0

- Refactor exceptions

## 1.11.0

- Refactor init args

## 1.10.2

- Bump cove version

## 1.10.1

- Remove version tag from py-cove

## 1.10.0

- Wheel is now self-contained

## 1.9.0

- Results reporters moved from `desktop` to `grader` package
- Added cove integration
- Switched to `ruff` for linting and formatting

## 1.8.1

- When installing from pyproject.toml, use editable install to fix directory structure issues
- Add pygame to pylint extension package whitelist
- Update coverage report arguments

## 1.8.0

- Check results now show useful info and error messages
- The venv created by pygrader is now with a non-standard name
- Deleting existing venv is now optional
- If a zip contains only the project as a subdirectory, use the subdir instead
- Requirements check can now check for project installation

## 1.7.1

- Subpackages are now properly exported

## 1.7.0

- Pylintrc can now be part of the config
- Add total score and max score to JSON, CSV, and PlainText result displays
- Environment variables can now be passed from the config

## 1.6.0

- Pygrader now accepts zip archieves as input

## 1.5.3

- Add pyproject.toml install support

## 1.5.2

- Float comparison caused issues when there are failing tests
- Fix parsing of failed tests names

## 1.5.1

- Patch different structure from GitHub API when having a token or not

## 1.5.0

- Structure check files are now in JSON format.
- Configs accept template parameters

## 1.4.0

- Pygrader now works with config from the web.

## 1.3.0

- Internals refactoring.
- Desktop execution is now a separate package.
- Grader logic is also now a separate module.

## 1.2.0

- Introduced support for downloading tests from URLs.

## 1.1.0

- Introduced change log
- Improved grading reliability and accuracy, including better handling of virtual environments and test scoring.
- Enhanced logging and error messages for easier debugging and transparency.
- Refined the sample project and test configurations for more realistic grading scenarios.
- Upgraded the cleaning process to remove all log files automatically.
- Improved code quality by removing unused imports and refactoring internal logic.
- Expanded and improved unit and functional tests for greater coverage and correctness.
- Updated documentation and project structure for clarity.
- Various bug fixes and internal refactoring.

## 1.0.0

- Tool introduction
