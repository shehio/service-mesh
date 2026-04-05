import { createBrowserRouter, Navigate } from 'react-router-dom'

import { App } from './App'
import { LivePage } from './pages/LivePage'
import { GamesListPage } from './pages/GamesListPage'
import { GameDetailPage } from './pages/GameDetailPage'
import { StandingsPage } from './pages/StandingsPage'
import { CrossTablePage } from './pages/CrossTablePage'
import { PlaceholderPage } from './pages/PlaceholderPage'

export const router = createBrowserRouter([
  {
    path: '/',
    element: <App />,
    children: [
      { index: true, element: <Navigate to="/live" replace /> },
      { path: 'live', element: <LivePage /> },
      { path: 'games', element: <GamesListPage /> },
      { path: 'games/:id', element: <GameDetailPage /> },
      { path: 'standings', element: <StandingsPage /> },
      { path: 'cross-table', element: <CrossTablePage /> },
      { path: '*', element: <PlaceholderPage title="Not Found" /> },
    ],
  },
])
