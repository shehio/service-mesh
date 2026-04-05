import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'

import { ReplayControls } from '../../src/components/ReplayControls'

describe('ReplayControls', () => {
  it('Next calls onPlyChange with currentPly+1', () => {
    const onPlyChange = vi.fn()
    render(<ReplayControls currentPly={2} totalPlies={10} onPlyChange={onPlyChange} />)
    fireEvent.click(screen.getByLabelText('Next move'))
    expect(onPlyChange).toHaveBeenCalledWith(3)
  })

  it('Prev calls onPlyChange with currentPly-1', () => {
    const onPlyChange = vi.fn()
    render(<ReplayControls currentPly={5} totalPlies={10} onPlyChange={onPlyChange} />)
    fireEvent.click(screen.getByLabelText('Previous move'))
    expect(onPlyChange).toHaveBeenCalledWith(4)
  })

  it('First calls onPlyChange with -1', () => {
    const onPlyChange = vi.fn()
    render(<ReplayControls currentPly={5} totalPlies={10} onPlyChange={onPlyChange} />)
    fireEvent.click(screen.getByLabelText('First position'))
    expect(onPlyChange).toHaveBeenCalledWith(-1)
  })

  it('Last calls onPlyChange with totalPlies-1', () => {
    const onPlyChange = vi.fn()
    render(<ReplayControls currentPly={2} totalPlies={10} onPlyChange={onPlyChange} />)
    fireEvent.click(screen.getByLabelText('Last position'))
    expect(onPlyChange).toHaveBeenCalledWith(9)
  })

  it('Prev and First are disabled at start (-1)', () => {
    render(<ReplayControls currentPly={-1} totalPlies={10} onPlyChange={vi.fn()} />)
    expect(screen.getByLabelText('Previous move')).toBeDisabled()
    expect(screen.getByLabelText('First position')).toBeDisabled()
  })

  it('Next and Last are disabled at end', () => {
    render(<ReplayControls currentPly={9} totalPlies={10} onPlyChange={vi.fn()} />)
    expect(screen.getByLabelText('Next move')).toBeDisabled()
    expect(screen.getByLabelText('Last position')).toBeDisabled()
  })
})
