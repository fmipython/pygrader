Configuration
=============

The grader supports configuration files in JSON format.
These configuration files define the checks to be performed on student submissions, 
along with their parameters and scoring criteria.

The file passed via ``--config`` can be a local path, an ``http``/``https``/``ftp`` URL,
or a ``cove://`` URI pointing to a JSON item (requires the ``COVE_API_KEY`` environment variable).

Configuration Schema
--------------------

There are two kinds of JSON files:

1. **Grading configuration** - The file passed via ``--config``, with a ``checks`` array
2. **Project structure configuration** - A separate file referenced by the ``structure`` check

Grading Configuration
~~~~~~~~~~~~~~~~~~~~~

The root object must contain a key called ``checks`` with an array of check objects.
Optionally, it can also include ``environment`` and ``venv`` objects and a ``run_id_pattern`` string.
Unknown root-level keys are silently ignored, so double-check spelling.

.. code-block:: json

    {
        "environment": {
            "variables": {
                "GLOBAL_VAR": "global_value",
                "API_KEY": "global_api_key"
            }
        },
        "checks": [
            {
                "name": "requirements",
                "max_points": 1,
                "is_venv_required": false
            }
        ]
    }

Root-Level Properties
^^^^^^^^^^^^^^^^^^^^^

``environment`` (optional)
    Global environment configuration that applies to all checks.
    
    - ``variables``: Object containing key-value pairs of environment variables

``checks`` (required)
    Array of check objects defining the grading checks to perform.

``run_id_pattern`` (optional)
    Regex used in batch mode (glob ``project_root``) to extract each submission's run id from its
    path. The first capture group is the run id; if nothing is captured, a random uuid is used.
    The ``--run-id-pattern`` CLI option overrides it. Default matches Moodle-style paths:
    ``(?:.*\/)?([0-9A-Z]*)-.*\/.*``.

``venv`` (optional)
    Configuration for the virtual environment used by checks that require one.

    - ``is_keeping_existing_venv``: Boolean. If ``true``, an existing venv directory in the
      project is reused instead of being deleted and recreated. Default: ``false``.
    - ``name``: Custom name for the virtual environment directory, to avoid conflicts with a
      student's own ``.venv``. Default: ``.venv-pygrader``.

    Any other key inside ``venv`` makes the run fail. The venv is only created if at least one
    check has ``is_venv_required`` set to ``true``.

    Example:

    .. code-block:: json

        {
            "venv": {
                "is_keeping_existing_venv": true,
                "name": ".venv-custom"
            },
            "checks": [
                {
                    "name": "coverage",
                    "max_points": 5,
                    "is_venv_required": true
                }
            ]
        }

Check Object Properties
~~~~~~~~~~~~~~~~~~~~~~~

Common Properties
^^^^^^^^^^^^^^^^^

All check types support these common properties. Any key not listed here or under the
check's own section is rejected and makes the run fail.

``name`` (required)
    The name/type of the check to perform. Supported values:
    
    - ``requirements`` - Validates presence of requirements.txt
    - ``pylint`` - Runs pylint code quality checks
    - ``type-hints`` - Validates type hints using mypy
    - ``coverage`` - Checks test coverage
    - ``tests`` - Runs unit tests
    - ``structure`` - Validates project file structure
    - ``spec`` - Grades the project against a markdown specification using an LLM
    - ``complexity`` - Fails if any function exceeds a cognitive complexity threshold (via complexipy)
    - ``similarity`` - Fails submissions that are too similar to another one in the same batch (via cosimche)
    - ``file`` - Validates presence of a given file in the project

``max_points`` (required for all checks except ``structure``, ``complexity``, ``file`` and ``similarity``)
    The maximum score that can be awarded for this check.
    Can be an integer or float value.
    The ``structure``, ``complexity``, ``file`` and ``similarity`` checks are pass/fail and do not accept this field.

    The ``pylint``, ``coverage`` and ``type-hints`` checks award points in steps: the tool's
    result (pylint score 0-10, coverage 0-100%, type-hinted lines 0-100%) is split into
    ``ceil(max_points) + 1`` equal regions, awarding ``0, step, 2 * step, ..., max_points``
    with ``step = max_points / ceil(max_points)``. For example, ``"max_points": 2`` awards
    ``0``, ``1`` or ``2``, while ``"max_points": 1.5`` awards ``0``, ``0.75`` or ``1.5``.
    This means that with ``max_points`` of ``1`` or less, the check awards either nothing or full
    marks. Use ``steps`` to change that.

``steps`` (optional, only for ``pylint``, ``coverage`` and ``type-hints``)
    Controls how the tool's result is turned into points. Must be a non-negative integer.

    - Not set (or ``null``): the amount of steps is derived from ``max_points``, as described above.
    - ``0``: no steps, the points are proportional to the result. For example, 73% coverage with
      ``"max_points": 2`` awards ``1.46``.
    - ``N``: the points are awarded in ``N`` equal steps. The result is split into ``N + 1`` equal
      regions, awarding ``0, max_points / N, 2 * max_points / N, ..., max_points``.

    Scores are rounded to 2 decimal places.

    Example, awarding ``0``, ``0.1``, ``0.2``, ``0.3``, ``0.4`` or ``0.5`` points:

    .. code-block:: json

        {
            "name": "coverage",
            "max_points": 0.5,
            "steps": 5,
            "is_venv_required": true
        }

``is_venv_required`` (required)
    Boolean indicating if the check should be run within a virtual environment.
    Must be a JSON boolean (``true``/``false``). Strings are not parsed - ``"false"``
    is a non-empty string and is treated as ``true``.

``environment`` (optional)
    Check-specific environment configuration that overrides global environment variables.

    - ``variables``: Object containing key-value pairs of environment variables

``assets`` (optional)
    Array of resource sources available to the check.
    Each entry can be a local path, a URL, or a ``cove://`` URI, and is exposed to the
    check as a ``Resource`` object via the check's ``assets`` property.
    Cove URIs require the ``COVE_API_KEY`` environment variable.

    Example:

    .. code-block:: json

        {
            "name": "coverage",
            "max_points": 5,
            "is_venv_required": true,
            "assets": [
                "${{config_dir}}/reference_data.json",
                "cove://fmi-python/some-asset"
            ]
        }

Check-Specific Properties
^^^^^^^^^^^^^^^^^^^^^^^^^^

Requirements Check
""""""""""""""""""

``is_checking_install`` (optional)
    Boolean indicating whether to also verify that the dependencies listed in
    ``requirements.txt`` can actually be installed, in addition to checking that the file
    is present. Default: ``false``.

    Example:

    .. code-block:: json

        {
            "name": "requirements",
            "max_points": 1,
            "is_venv_required": false,
            "is_checking_install": true
        }

File Check
""""""""""

``file_name`` (required)
    Path to the file, relative to the project root. The check passes if it exists
    (directories do not count) and fails otherwise.

    Example:

    .. code-block:: json

        {
            "name": "file",
            "is_venv_required": false,
            "file_name": "docs/README.md"
        }

``is_fatal`` (optional)
    Boolean marking the check as fatal. Default: ``false``. Not acted upon yet.

Pylint Check
""""""""""""

``pylintrc_path`` (optional)
    Local path to a custom pylint configuration file.
    Supports template variables like ``${{config_dir}}``.
    URLs and Cove URIs are not supported. Default: the bundled ``config/2024.pylintrc``.
    If the file does not exist, pylint runs with its own defaults.

    Example:
    
    .. code-block:: json
    
        {
            "name": "pylint",
            "max_points": 3,
            "is_venv_required": true,
            "pylintrc_path": "${{config_dir}}/2024.pylintrc"
        }

Coverage Check
""""""""""""""

``ignored_files`` (optional)
    Array of files and directories that do not count towards the coverage, such as GUI code or an
    entry point that is not meant to be tested. Entries are glob patterns, relative to the project
    root. Ignoring a directory ignores everything in it. Default: ``[]``.

    - ``main.py`` only matches the file in the project root, use ``**/main.py`` to match it anywhere
    - Entries that match nothing are skipped
    - If no source files are left, the check fails with 0 points

    The project's tests are never counted, so there is no need to list them.

    Example:

    .. code-block:: json

        {
            "name": "coverage",
            "max_points": 5,
            "is_venv_required": true,
            "ignored_files": ["main.py", "src/gui", "**/*_view.py"]
        }

Tests Check
"""""""""""

``tests_path`` (required)
    Array of test files to run.
    Each entry can be a local path, a URL, or a ``cove://`` URI pointing to a Python item
    (requires the ``COVE_API_KEY`` environment variable).

``default_test_score`` (optional)
    Default score assigned to each test if not specified in ``test_score_mapping``.
    Default: ``0``.

``test_score_mapping`` (optional)
    Object mapping test class or test function names to their point values.
    Keys can be test class names (e.g., ``TestCalculator``) or test function names (e.g., ``test_add``).

Example:

.. code-block:: json

    {
        "name": "tests",
        "max_points": 13.5,
        "is_venv_required": true,
        "tests_path": [
            "https://raw.githubusercontent.com/fmipython/pygrader-sample-project/refs/heads/main/tests/test_sample_code.py"
        ],
        "default_test_score": 1,
        "test_score_mapping": {
            "TestCalculator": 0.5,
            "test_add": 2,
            "test_divide": 2,
            "test_main_invalid_choice": 2.5
        }
    }

Structure Check
"""""""""""""""

``is_fatal`` (optional)
    Boolean marking the check as fatal. Default: ``false``.

    .. note::
        The flag is stored on the check but not acted upon yet - a failing structure check
        does not currently abort the grading run.

``structure_file`` (required)
    Path, URL or Cove URI to a JSON file defining the required project structure.
    Supports template variables like ``${{config_dir}}``.
    Can be a local path, a URL to a remote structure definition, or a ``cove://`` URI
    pointing to a JSON item. Cove URIs require the ``COVE_API_KEY`` environment variable.

Example:

.. code-block:: json

    {
        "name": "structure",
        "is_venv_required": false,
        "structure_file": "${{config_dir}}/project_structure.json"
    }

Example with a Cove URI:

.. code-block:: json

    {
        "name": "structure",
        "is_venv_required": false,
        "structure_file": "cove://fmi-python/project-structure"
    }

Complexity Check
""""""""""""""""

Runs complexipy on the project's source files (tests are excluded). The check passes when no
function is more complex than the threshold, and lists the offending functions otherwise.

``max_complexity`` (optional)
    The highest cognitive complexity a single function may have. Default: ``15``.

``is_fatal`` (optional)
    Boolean marking the check as fatal. Default: ``false``. Not acted upon yet.

Example:

.. code-block:: json

    {
        "name": "complexity",
        "is_venv_required": false,
        "max_complexity": 15
    }

Similarity Check
""""""""""""""""

Compares the source files of every pair of submissions in a batch (glob ``project_root``) with
`cosimche <https://github.com/fmipython/cosimche>`_. Test files are excluded. With fewer than
two submissions the check is skipped with a warning.

Unlike the other checks, it runs once for all submissions and adds a result to each of them. It accepts only ``name``,
``is_venv_required`` (must be ``false``) and the properties below.

``max_similarity`` (optional)
    The highest similarity, from 0 to 1, to any other submission that still passes. Identifier names are ignored, so
    renamed copies are caught. Default: ``0.9``. Submissions of a narrow assignment are naturally similar, so tune this
    to the assignment, and read the reported pairs before drawing conclusions.

``ignored_files`` (optional)
    Array of files and directories that are not compared, such as starter code given to everyone. Entries are glob
    patterns, relative to the root of each submission, and work the same way as in the ``coverage`` check.
    Default: ``[]``. A submission with no files left is not compared, and passes with ``Nothing to compare``.

With ``-v``, the report lists the run ids and scores of the submissions above the limit, or of the closest one if there
are none. Remove them before sharing a report with students.

Example:

.. code-block:: json

    {
        "name": "similarity",
        "is_venv_required": false,
        "max_similarity": 0.9,
        "ignored_files": ["starter_code.py", "provided"]
    }

Type Hints Check
""""""""""""""""

The ``type-hints`` check takes no options beyond the common properties.

Spec Check
""""""""""

Grades the project's source against a markdown specification using an LLM, via an
OpenAI-compatible chat completions endpoint (`OpenRouter <https://openrouter.ai>`_ by default).
The specification is passed via the check's ``assets`` list (see ``assets`` above) and
must be the first entry.

``model`` (optional)
    The model id to grade with, as accepted by the completions endpoint.
    Default: ``anthropic/claude-opus-5``.

``base_url`` (optional)
    The base URL of the OpenAI-compatible chat completions API.
    Default: ``https://openrouter.ai/api/v1``.

``api_key_env`` (optional)
    The environment variable holding the API key for ``base_url``.
    Default: ``OPENROUTER_API_KEY``.

Example:

.. code-block:: json

    {
        "name": "spec",
        "max_points": 10,
        "is_venv_required": false,
        "assets": [
            "${{config_dir}}/spec.md"
        ]
    }

.. note::
    A single spec file is shared across every project in a batch run - per-project spec
    resolution is not supported yet.

Project Structure Configuration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A separate configuration format is used to define required project file structures.
This file is referenced by the ``structure`` check via the ``structure_file`` property.

Each top-level key represents a structure category with the following properties:

``name`` (required)
    Human-readable name for this structure category.

``required`` (required)
    Boolean indicating if this structure category is mandatory.

``patterns`` (required)
    Array of glob patterns to match files.
    Supports wildcards like ``**/*.py`` for recursive matching.

Example:

.. code-block:: json

    {
        "source": {
            "name": "Source files",
            "required": true,
            "patterns": [
                "src/**/*.py"
            ]
        },
        "init": {
            "name": "Init files",
            "required": true,
            "patterns": [
                "src/**/__init__.py"
            ]
        },
        "tests": {
            "name": "Test files",
            "required": false,
            "patterns": [
                "tests/**/*.py",
                "tst/**/*.py"
            ]
        },
        "requirements": {
            "name": "Requirements file",
            "required": false,
            "patterns": [
                "requirements.txt"
            ]
        },
        "main": {
            "name": "Main file",
            "required": true,
            "patterns": [
                "main.py"
            ]
        },
        "readme": {
            "name": "Readme file",
            "required": false,
            "patterns": [
                "README.md"
            ]
        }
    }

Template Variables
~~~~~~~~~~~~~~~~~~

Configuration files support template variables for dynamic path resolution:

``${{config_dir}}``
    Expands to the directory containing the configuration file.
    Useful for referencing other config files relative to the main config.
    For remote and Cove configs, this is the temporary directory the config was downloaded to.

Any other ``${{...}}`` placeholder in the file is an error.

Example:

.. code-block:: json

    {
        "checks": [
            {
                "name": "structure",
                "is_venv_required": false,
                "structure_file": "${{config_dir}}/project_structure.json"
            },
            {
                "name": "pylint",
                "max_points": 1,
                "is_venv_required": true,
                "pylintrc_path": "${{config_dir}}/2024.pylintrc"
            }
        ]
    }

Complete Example
~~~~~~~~~~~~~~~~

Here's a comprehensive example demonstrating multiple check types:

.. code-block:: json

    {
        "environment": {
            "variables": {
                "GLOBAL_VAR": "global_value",
                "API_KEY": "global_api_key"
            }
        },
        "checks": [
            {
                "name": "structure",
                "is_venv_required": false,
                "structure_file": "${{config_dir}}/project_structure.json"
            },
            {
                "name": "requirements",
                "max_points": 1,
                "is_venv_required": false
            },
            {
                "name": "pylint",
                "max_points": 3,
                "is_venv_required": true,
                "pylintrc_path": "${{config_dir}}/2024.pylintrc"
            },
            {
                "name": "type-hints",
                "max_points": 3,
                "is_venv_required": false
            },
            {
                "name": "coverage",
                "max_points": 5,
                "is_venv_required": true
            },
            {
                "name": "tests",
                "max_points": 13.5,
                "is_venv_required": true,
                "tests_path": [
                    "https://raw.githubusercontent.com/example/repo/main/tests/test_sample.py"
                ],
                "default_test_score": 1,
                "test_score_mapping": {
                    "TestExample": 0.5,
                    "test_function": 2
                },
                "environment": {
                    "variables": {
                        "TEST_VAR": "test_value"
                    }
                }
            }
        ]
    }
