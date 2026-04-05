import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'

import { EvalBar } from '../../src/components/EvalBar'

describe('EvalBar', () => {
  it('renders neutral bar when eval is null', () => {
    render(<EvalBar evalCp={null} />)
    expect(screen.getByTestId('eval-bar-neutral')).toBeInTheDocument()
  })

  it('renders 75% white width for eval_cp=400', () => {
    render(<EvalBar evalCp={400} />)
    const whiteDiv = screen.getByTestId('eval-bar-white')
    expect(whiteDiv.style.width).toBe('75%')
  })

  it('clamps eval_cp=-800 to 0% white width', () => {
    render(<EvalBar evalCp={-800} />)
    const whiteDiv = screen.getByTestId('eval-bar-white')
    expect(whiteDiv.style.width).toBe('0%')
  })

  it('clamps eval_cp=1500 to 100% white width (max)', () => {
    render(<EvalBar evalCp={1500} />)
    const whiteDiv = screen.getByTestId('eval-bar-white')
    expect(whiteDiv.style.width).toBe('100%')
  })
})
