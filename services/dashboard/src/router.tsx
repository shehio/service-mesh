import { createBrowserRouter, Navigate } from 'react-router-dom'

import { App } from './App'
import { PlaceholderPage } from './pages/PlaceholderPage'

export const router = createBrowserRouter([
  {
    path: '/',
    element: <App />,
    children: [
      { index: true, element: <Navigate to="/live" replace /> },
      { path: 'live', element: <PlaceholderPage title="Live Games" /> },
      { path: 'games', element: <PlaceholderPage title="Games" /> },
      { path: 'games/:id', element: <PlaceholderPage title="Game Detail" /> },
      { path: 'standings', element: <PlaceholderPage title="Standings" /> },
      { path: 'cross-table', element: <PlaceholderPage title="Cross-table" /> },
      { path: '*', element: <PlaceholderPage title="Not Found" /> },
    ],
  },
])
