/** 路由定义。 */

import { Navigate, createBrowserRouter } from 'react-router-dom'
import { ProtectedRoute, PublicRoute } from '@/app/guards'
import { LoginPage } from '@/pages/LoginPage'
import { SquadListPage } from '@/pages/SquadListPage'
import { ChatPage } from '@/pages/ChatPage'

export const router = createBrowserRouter([
  {
    element: <PublicRoute />,
    children: [{ path: '/login', element: <LoginPage /> }],
  },
  {
    element: <ProtectedRoute />,
    children: [
      { path: '/chats', element: <SquadListPage /> },
      { path: '/chat/:squadId', element: <ChatPage /> },
    ],
  },
  { path: '/', element: <Navigate to="/chats" replace /> },
  { path: '*', element: <Navigate to="/chats" replace /> },
])
