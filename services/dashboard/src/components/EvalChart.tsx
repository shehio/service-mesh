import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from 'recharts'

import type { MoveOut } from '../types/api'

export interface EvalChartProps {
  moves: MoveOut[]
}

export function EvalChart({ moves }: EvalChartProps) {
  const data = moves
    .filter((m) => m.eval_cp !== null && m.eval_cp !== undefined)
    .map((m, idx) => ({
      ply: idx + 1,
      move_number: m.move_number,
      eval_cp: m.eval_cp!,
    }))

  if (data.length === 0) {
    return <div className="text-sm text-gray-500 p-2">No eval data available</div>
  }

  return (
    <div className="w-full h-48" data-testid="eval-chart">
      <ResponsiveContainer>
        <LineChart data={data}>
          <XAxis
            dataKey="ply"
            label={{ value: 'Ply', position: 'insideBottom', offset: -2 }}
          />
          <YAxis
            domain={[-800, 800]}
            label={{ value: 'Eval (cp)', angle: -90, position: 'insideLeft' }}
          />
          <Tooltip />
          <ReferenceLine y={0} stroke="#999" strokeDasharray="3 3" />
          <Line
            type="monotone"
            dataKey="eval_cp"
            stroke="#2563eb"
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
