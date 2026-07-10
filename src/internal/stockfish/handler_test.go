package stockfish

import (
	"os/exec"
	"testing"
)

// requireStockfish skips the test if the stockfish binary is not installed
func requireStockfish(t *testing.T) {
	t.Helper()
	if _, err := exec.LookPath("stockfish"); err != nil {
		t.Skip("stockfish binary not found in PATH")
	}
}

func TestNewHandler(t *testing.T) {
	requireStockfish(t)
	handler, err := NewHandler()
	if err != nil {
		t.Fatalf("Failed to create handler: %v", err)
	}
	defer handler.Close()

	if handler == nil {
		t.Error("Handler is nil")
	}
}

func TestGetMove(t *testing.T) {
	requireStockfish(t)
	handler, err := NewHandler()
	if err != nil {
		t.Fatalf("Failed to create handler: %v", err)
	}
	defer handler.Close()

	tests := []struct {
		name        string
		fen         string
		expectError bool
	}{
		{
			name:        "Starting position",
			fen:         "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
			expectError: false,
		},
		{
			name:        "Invalid FEN",
			fen:         "invalid",
			expectError: true,
		},
	}

	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			move, err := handler.GetMove(test.fen)
			if test.expectError {
				if err == nil {
					t.Error("Expected error but got none")
				}
				return
			}

			if err != nil {
				t.Errorf("Unexpected error: %v", err)
			}

			if move == "" {
				t.Error("Expected a move but got empty string")
			}

			// Verify move format (e.g., "e2e4")
			if len(move) != 4 {
				t.Errorf("Invalid move format: %s", move)
			}
		})
	}
} 