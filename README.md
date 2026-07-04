# service-mesh

A distributed chess system written in Go, built as a playground for service-mesh-style
deployments. A **coordinator** service drives a game between two **player** services over
HTTP: it sends each player the current position (as a [FEN](https://en.wikipedia.org/wiki/Forsyth%E2%80%93Edwards_Notation)
string), receives a move back, applies it to its own board, and alternates turns. Players
can be anything that speaks the simple JSON protocol — the included Stockfish handler wraps
the [Stockfish](https://stockfishchess.org/) engine via UCI.

## Architecture

- `src/cmd/coordinator` — HTTP service that relays moves between the white and black
  players and maintains the authoritative board state. Also serves an ASCII board
  visualization.
- `src/internal/board` — chess board implementation: FEN parsing/generation, move
  parsing (UCI notation), move execution (including castling, en passant, and
  promotion), and game-over detection.
- `src/internal/stockfish` — a player backed by a local Stockfish process, communicating
  over UCI.
- `pkg/types` — shared JSON request/response types for the move protocol.

## Move protocol

Player services accept a POST with the current position and reply with a move in UCI
long algebraic notation:

```json
// request
{"fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"}
// response
{"move": "e2e4"}
```

## Coordinator endpoints

| Endpoint     | Method | Description                                                        |
|--------------|--------|--------------------------------------------------------------------|
| `/move`      | POST   | Requests a move from the player whose turn it is and applies it    |
| `/visualize` | POST   | Renders the given FEN position as an ASCII board                   |

## Running

```sh
go build ./...

WHITE_PLAYER_URL=http://localhost:8081/move \
BLACK_PLAYER_URL=http://localhost:8082/move \
PORT=8080 \
go run ./src/cmd/coordinator
```

Environment variables:

- `WHITE_PLAYER_URL` — URL of the white player's move endpoint
- `BLACK_PLAYER_URL` — URL of the black player's move endpoint
- `PORT` — coordinator listen port (default `8080`)

## Testing

```sh
go test ./...
```

The Stockfish tests require a `stockfish` binary on your `PATH` and are skipped
automatically if it is not installed (`brew install stockfish` on macOS,
`apt-get install stockfish` on Debian/Ubuntu).

## Board package

`src/internal/board` is self-contained (no external dependencies):

- `piece.go` — piece types, validation, and FEN character conversion
- `board.go` — board structure, state, and initialization
- `fen.go` — FEN string parsing and generation
- `move.go` — move parsing (UCI), validation, and execution
- `game.go` — game-over detection and result determination

Each file has a corresponding `_test.go` with unit tests.

Note: the board applies moves and tracks state (turn, castling rights, en passant,
move clocks) but does not fully validate piece movement legality — it trusts the
engines to produce legal moves.
