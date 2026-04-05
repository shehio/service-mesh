import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, it, expect } from 'vitest'

import { TopNav } from '../../src/components/TopNav'

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <TopNav />
    </MemoryRouter>
  )
}

describe('TopNav', () => {
  it('renders all four nav links', () => {
    renderAt('/live')
    expect(screen.getByRole('link', { name: 'Live' })).toHaveAttribute('href', '/live')
    expect(screen.getByRole('link', { name: 'Games' })).toHaveAttribute('href', '/games')
    expect(screen.getByRole('link', { name: 'Standings' })).toHaveAttribute('href', '/standings')
    expect(screen.getByRole('link', { name: 'Cross-table' })).toHaveAttribute('href', '/cross-table')
  })

  it('marks active link with aria-current=page when on /live', () => {
    renderAt('/live')
    expect(screen.getByRole('link', { name: 'Live' })).toHaveAttribute('aria-current', 'page')
  })

  it('marks active link with aria-current=page when on /games', () => {
    renderAt('/games')
    expect(screen.getByRole('link', { name: 'Games' })).toHaveAttribute('aria-current', 'page')
  })
})
