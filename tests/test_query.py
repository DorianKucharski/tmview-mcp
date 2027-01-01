from __future__ import annotations

import unittest
from datetime import date

from tmview_mcp.models import SearchCriteria
from tmview_mcp.query import build_query


class TestBuildQuery(unittest.TestCase):
    def test_exact_name_has_no_wildcards(self) -> None:
        query = build_query(SearchCriteria(name="Blue Night", name_match="exact"))
        self.assertEqual('wordMarkSpecification.verbalElement=="Blue Night"', query)

    def test_contains_name_is_wrapped_in_wildcards(self) -> None:
        query = build_query(SearchCriteria(name="Blue Night"))
        self.assertEqual('wordMarkSpecification.verbalElement=="*Blue Night*"', query)

    def test_similar_name_uses_fuzzy_operator(self) -> None:
        query = build_query(SearchCriteria(name="Allegro", name_match="similar"))
        self.assertEqual('wordMarkSpecification.verbalElement=fuzzy="Allegro"', query)

    def test_all_filters_are_joined_with_and(self) -> None:
        query = build_query(
            SearchCriteria(
                applicant="Acme",
                nice_classes=(9, 42),
                countries=("PL",),
                offices=("EM", "PL"),
                statuses=("REGISTERED",),
                applied_from=date(2020, 1, 2),
                applied_to=date(2021, 3, 4),
            )
        )
        self.assertEqual(
            'applicants.name=="*Acme*" and niceClasses=in=(9,42) and territories=in=(PL)'
            " and registrationOffice=in=(EM,PL) and status=in=(REGISTERED)"
            " and applicationDate>=2020-01-02 and applicationDate<=2021-03-04",
            query,
        )

    def test_quotes_and_backslashes_cannot_break_out_of_the_value(self) -> None:
        query = build_query(SearchCriteria(name='a" or status==ENDED\\', name_match="exact"))
        self.assertEqual('wordMarkSpecification.verbalElement=="a\\" or status==ENDED\\\\"', query)


if __name__ == "__main__":
    unittest.main()
