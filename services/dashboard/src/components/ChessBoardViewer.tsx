/**
 * ChessBoardViewer — isolates react-chessboard v5 from the rest of the app.
 *
 * PITFALL 1: react-chessboard v5 uses a single `options` prop. Do NOT
 * write <Chessboard position={fen} />. Always: <Chessboard options={{...}} />.
 * This wrapper is the single place the rest of the codebase touches
 * react-chessboard — if v5 field names change in a minor update, only
 * this file needs editing.
 *
 * Verified against services/dashboard/node_modules/react-chessboard/
 * dist/ChessboardProvider.d.ts (v5.10.0): ChessboardOptions exposes
 * `position`, `allowDragging`, `showNotation`, `boardOrientation`, `id`.
 */
import { Chessboard, type ChessboardOptions } from 'react-chessboard'

export interface ChessBoardViewerProps {
  fen: string
  readOnly?: boolean
  orientation?: 'white' | 'black'
  id?: string
}

export function ChessBoardViewer({
  fen,
  readOnly = true,
  orientation = 'white',
  id,
}: ChessBoardViewerProps) {
  const options: ChessboardOptions = {
    position: fen,
    allowDragging: !readOnly,
    showNotation: true,
    boardOrientation: orientation,
    ...(id ? { id } : {}),
  }
  return <Chessboard options={options} />
}
