/**
 * EvalBar — CSS gradient driven by eval_cp, clamped to ±800 cp.
 * Pure presentational; no dependencies.
 */
export interface EvalBarProps {
  evalCp: number | null
}

export function EvalBar({ evalCp }: EvalBarProps) {
  if (evalCp === null || evalCp === undefined) {
    return <div data-testid="eval-bar-neutral" className="w-full h-2 bg-gray-300" />
  }
  const clamped = Math.max(-800, Math.min(800, evalCp))
  const whitePct = ((clamped + 800) / 1600) * 100
  return (
    <div data-testid="eval-bar" className="w-full h-2 bg-black">
      <div
        data-testid="eval-bar-white"
        className="h-full bg-white transition-all duration-200"
        style={{ width: `${whitePct}%` }}
      />
    </div>
  )
}
