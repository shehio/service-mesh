"""Elasticsearch index mapping for chess-games index (per D-09)."""

GAMES_INDEX_MAPPING: dict = {
    "properties": {
        "game_id": {"type": "keyword"},
        "white": {"type": "keyword"},
        "black": {"type": "keyword"},
        "result": {"type": "keyword"},
        "termination": {"type": "keyword"},
        "move_count": {"type": "integer"},
        "opening_eco": {"type": "keyword"},
        "avg_eval_cp": {"type": "float"},
        "started_at": {"type": "date"},
        "completed_at": {"type": "date"},
    }
}
