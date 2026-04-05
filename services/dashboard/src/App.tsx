import { Outlet } from 'react-router-dom'

import { TopNav } from './components/TopNav'

export function App() {
  return (
    <div className="min-h-screen bg-gray-50">
      <TopNav />
      <main>
        <Outlet />
      </main>
    </div>
  )
}
