"""Unit tests for build_games_query (ES body construction, API-01)."""
from src.es.queries import build_games_query


def test_default_no_filters():
    q = build_games_query()
    assert q["from"] == 0
    assert q["size"] == 50
    assert q["query"] == {"match_all": {}}
    assert q["sort"] == [{"completed_at": "desc"}]
    assert q["track_total_hits"] is True


def test_engine_filter_matches_white_or_black():
    q = build_games_query(engine="stockfish")
    must = q["query"]["bool"]["must"]
    assert len(must) == 1
    bool_clause = must[0]["bool"]
    assert bool_clause["minimum_should_match"] == 1
    should_terms = [list(s["term"].items())[0] for s in bool_clause["should"]]
    assert ("white", "stockfish") in should_terms
    assert ("black", "stockfish") in should_terms


def test_date_range_emits_range_clause():
    q = build_games_query(date_from="2026-01-01", date_to="2026-04-05")
    must = q["query"]["bool"]["must"]
    range_clauses = [m for m in must if "range" in m]
    assert len(range_clauses) == 1
    rc = range_clauses[0]["range"]["completed_at"]
    assert rc["gte"] == "2026-01-01"
    assert rc["lte"] == "2026-04-05"


def test_eco_and_result_terms():
    q = build_games_query(opening_eco="C20", result="1-0")
    must = q["query"]["bool"]["must"]
    terms = [list(m["term"].items())[0] for m in must if "term" in m]
    assert ("opening_eco", "C20") in terms
    assert ("result", "1-0") in terms


def test_pagination():
    q = build_games_query(offset=100, limit=25)
    assert q["from"] == 100
    assert q["size"] == 25
