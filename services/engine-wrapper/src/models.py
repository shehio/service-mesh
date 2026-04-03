"""Pydantic v2 request/response models for the engine wrapper REST API.

Defines the contract for POST /move, GET /health, and GET /info endpoints.
All models use strict Pydantic v2 BaseModel with field validation.
"""

from pydantic import BaseModel, model_validator


class MoveRequest(BaseModel):
    """Request body for POST /move endpoint.

    Accepts a FEN position and time control parameters. Either `movetime`
    must be set (fixed time per move in milliseconds), or both `wtime` and
    `btime` must be set (clock-based time control).
    """

    fen: str
    movetime: int | None = None
    wtime: int | None = None
    btime: int | None = None
    winc: int | None = None
    binc: int | None = None

    @model_validator(mode="after")
    def validate_time_control(self) -> "MoveRequest":
        """Validate that either movetime or (wtime + btime) is provided."""
        has_movetime = self.movetime is not None
        has_clock = self.wtime is not None and self.btime is not None
        if not has_movetime and not has_clock:
            raise ValueError(
                "Either 'movetime' must be set, or both 'wtime' and 'btime' must be set"
            )
        return self


class MoveResponse(BaseModel):
    """Response body for POST /move endpoint.

    Contains the engine's best move and full evaluation data for downstream
    analysis and adjudication.
    """

    bestmove: str
    eval_cp: int | None = None
    depth: int
    pv: str
    nodes: int
    nps: int
    time_ms: int


class HealthResponse(BaseModel):
    """Response body for GET /health endpoint.

    Reports whether the UCI engine process is alive and responsive to
    the 'isready' command.
    """

    status: str
    engine: str
    ready: bool


class InfoResponse(BaseModel):
    """Response body for GET /info endpoint.

    Returns engine identification from the UCI handshake (id name, id author).
    """

    name: str
    version: str
    authors: str | None = None
