import { NavLink } from 'react-router-dom'

const NAV_ITEMS = [
  { to: '/live', label: 'Live' },
  { to: '/games', label: 'Games' },
  { to: '/standings', label: 'Standings' },
  { to: '/cross-table', label: 'Cross-table' },
] as const

export function TopNav() {
  return (
    <nav className="flex items-center gap-6 px-6 py-4 bg-gray-900 text-white" aria-label="Main">
      <span className="font-bold text-lg">Chess Engine Arena</span>
      <ul className="flex gap-4">
        {NAV_ITEMS.map((item) => (
          <li key={item.to}>
            <NavLink
              to={item.to}
              className={({ isActive }) =>
                isActive ? 'text-yellow-300 font-semibold' : 'text-gray-300 hover:text-white'
              }
            >
              {item.label}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  )
}
