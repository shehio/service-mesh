// services/dashboard/src/types/api.ts — mirrors services/api/src/schemas/*.py

export type GameResult = '1-0' | '0-1' | '1/2-1/2' | '*'
export type MoveColor = 'white' | 'black'

export interface MoveOut {
  move_number: number
  color: MoveColor
  move_uci: string
  move_san: string
  fen_after: string
  eval_cp: number | null
  depth: number
  time_ms: number
}

export interface GameSummary {
  id: string
  white: string
  black: string
  result: GameResult
  termination: string
  move_count: number
  opening_eco: string | null
  started_at: string // ISO8601
  completed_at: string
}

export interface GameDetail extends GameSummary {
  pgn: string
  time_control: Record<string, unknown> | null
  moves: MoveOut[]
}

export interface PaginatedGames {
  items: GameSummary[]
  total: number
  offset: number
  limit: number
}

export interface StandingsRow {
  rank: number
  name: string
  rating: number
  games_played: number
  wins: number
  draws: number
  losses: number
  updated_at: string
}

export interface CrossTableRow {
  white: string
  black: string
  wins: number
  draws: number
  losses: number
  games: number
}

export interface OpeningStatsRow {
  opening_eco: string
  engine: string
  wins: number
  draws: number
  losses: number
  games: number
}

export interface LiveGame {
  game_id: string
  white: string
  black: string
  fen: string
  last_move_uci: string | null
  last_move_san: string | null
  move_number: number
  last_eval_cp: number | null
  started_at: string
}
