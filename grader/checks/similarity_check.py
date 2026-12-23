"""
Module containing the similarity check.

It uses the cosimche library to compare the code of every pair of submissions.
"""

import logging
import re
from pathlib import Path

import cosimche

from grader.checks.abstract_check import GroupCheck
from grader.exceptions import CheckError
from grader.models.check_result import NonScoredCheckResult
from grader.utils import files

logger = logging.getLogger("grader")

DEFAULT_MAX_SIMILARITY = 0.9


class SimilarityCheck(GroupCheck):
    """The code similarity check class."""

    def __init__(self, name: str, max_similarity: float = DEFAULT_MAX_SIMILARITY):
        """
        Initialize the similarity check.

        :param name: The name of the check.
        :param max_similarity: The highest similarity (0 to 1) to any other submission that still passes.
        """
        super().__init__(name)
        self.__max_similarity = max_similarity

    def run(self, submissions: list[tuple[str, str]]) -> list[NonScoredCheckResult]:
        """
        Compare all submissions with each other.

        A submission fails when its similarity to another one, ignoring identifier names, is above the maximum.

        :param submissions: The run ID and project root of each submission.
        :raises CheckError: If the source files cannot be read.
        :returns: The result of each submission, in the order they were given.
        """
        self._pre_run()

        # Run IDs are not guaranteed to be unique, so submissions are identified by their position
        exclude = re.compile(cosimche.DEFAULT_EXCLUDE_FILES)
        try:
            loaded, _ = cosimche.load_submissions_from_dict(
                {
                    str(index): [
                        file for file in files.find_all_source_files(root) if not exclude.match(Path(file).name)
                    ]
                    for index, (_, root) in enumerate(submissions)
                }
            )
        except OSError as error:
            raise CheckError("Error while reading the source files") from error

        matches: list[list[tuple[float, str]]] = [[] for _ in submissions]
        for pair in cosimche.compare_all(loaded, use_focus=False):
            scores = f"(renamed {pair.renamed} raw {pair.raw} rare tokens {pair.rare})"
            a, b = int(pair.a), int(pair.b)
            matches[a].append((pair.renamed, f"{submissions[b][0]} {scores}"))
            matches[b].append((pair.renamed, f"{submissions[a][0]} {scores}"))

        return [self.__build_result(submission_matches) for submission_matches in matches]

    def __build_result(self, matches: list[tuple[float, str]]) -> NonScoredCheckResult:
        """
        Build the result of a single submission.

        :param matches: The score and description of each comparison with another submission.
        :returns: The result, listing the matches above the maximum, or the closest one if there are none.
        """
        if not matches:
            return NonScoredCheckResult(self.name, True, "Nothing to compare", "")

        matches = sorted(matches, reverse=True)
        offenders = [description for score, description in matches if score > self.__max_similarity]
        if offenders:
            info = f"Similarity above {self.__max_similarity}: " + "; ".join(offenders)
            return NonScoredCheckResult(self.name, False, info, "")

        return NonScoredCheckResult(self.name, True, f"Closest submission: {matches[0][1]}", "")
