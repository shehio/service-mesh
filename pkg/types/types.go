package types

// MoveRequest is the payload sent to a player service to request a move.
type MoveRequest struct {
	FEN string `json:"fen"`
}

// MoveResponse is the payload returned by a player service with its move.
type MoveResponse struct {
	Move string `json:"move"`
}
