"""Elasticsearch query builders for the api service (RESEARCH.md Pattern 2).

These functions return plain dicts that map 1:1 to Elasticsearch search
bodies. They contain no ES client calls so they can be unit-tested in
microseconds without any fixtures or mocks.

Field names match services/matchmaker/src/es/mapping.py GAMES_INDEX_MAPPING:
  white, black, result, termination, opening_eco, move_count,
  avg_eval_cp, started_at, completed_at.
"""
from __future__ import annotations

from typing import Optional


def build_games_query(
    engine: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    opening_eco: Optional[str] = None,
    result: Optional[str] = None,
    offset: int = 0,
    limit: int = 50,
) -> dict:
    """Build an ES search body for the games list endpoint.

    The engine filter matches either white or black via a bool.should
    with minimum_should_match: 1, so a single `engine` param returns
    all games that engine played as either color.

    When no filters are supplied the query collapses to a match_all so
    ES doesn't have to walk an empty bool.must clause.
    """
    must: list[dict] = []

    if engine:
        must.append(
            {
                "bool": {
                    "should": [
                        {"term": {"white": engine}},
                        {"term": {"black": engine}},
                    ],
                    "minimum_should_match": 1,
                }
            }
        )

    if opening_eco:
        must.append({"term": {"opening_eco": opening_eco}})

    if result:
        must.append({"term": {"result": result}})

    if date_from or date_to:
        range_clause: dict = {}
        if date_from:
            range_clause["gte"] = date_from
        if date_to:
            range_clause["lte"] = date_to
        must.append({"range": {"completed_at": range_clause}})

    query: dict
    if must:
        query = {"bool": {"must": must}}
    else:
        query = {"match_all": {}}

    return {
        "from": offset,
        "size": limit,
        "sort": [{"completed_at": "desc"}],
        "query": query,
        "track_total_hits": True,
    }
