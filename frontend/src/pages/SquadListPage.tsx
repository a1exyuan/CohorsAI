/** 智囊团列表页。 */

import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { listSquads } from '@/services/squadApi'
import { useAuthStore } from '@/stores/authStore'
import { logout } from '@/services/authApi'
import type { Squad } from '@/types/models'

export function SquadListPage() {
  const [squads, setSquads] = useState<Squad[]>([])
  const [loading, setLoading] = useState(true)
  const navigate = useNavigate()
  const user = useAuthStore((s) => s.user)
  const logoutStore = useAuthStore((s) => s.logout)

  useEffect(() => {
    listSquads()
      .then((data) => setSquads(data.items))
      .finally(() => setLoading(false))
  }, [])

  const handleLogout = async () => {
    try {
      await logout()
    } catch {
      // 网络失败也要清本地状态，否则用户卡在已登录但 API 不能用的状态
    }
    logoutStore()
    navigate('/login')
  }

  const presetSquads = squads.filter((s) => s.isPreset)
  const mySquads = squads.filter((s) => !s.isPreset)

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      {/* Header */}
      <header className="h-14 border-b border-zinc-800 flex items-center justify-between px-6">
        <h1 className="text-lg font-semibold">CohorsAI</h1>
        <div className="flex items-center gap-4">
          <span className="text-sm text-zinc-400">{user?.nickname}</span>
          <button
            onClick={handleLogout}
            className="text-xs text-zinc-500 hover:text-zinc-300 transition-colors"
          >
            退出
          </button>
        </div>
      </header>

      {/* 内容 */}
      <main className="max-w-3xl mx-auto py-8 px-4">
        <h2 className="text-xl font-semibold mb-6">选择智囊团</h2>

        {loading ? (
          <div className="text-zinc-400 text-sm">加载中...</div>
        ) : (
          <>
            {/* 官方预置 */}
            {presetSquads.length > 0 && (
              <section className="mb-8">
                <h3 className="text-sm text-zinc-400 mb-3">官方智囊团</h3>
                <div className="grid gap-3">
                  {presetSquads.map((squad) => (
                    <SquadCard key={squad.id} squad={squad} onClick={() => navigate(`/chat/${squad.id}`)} />
                  ))}
                </div>
              </section>
            )}

            {/* 我的 */}
            {mySquads.length > 0 && (
              <section>
                <h3 className="text-sm text-zinc-400 mb-3">我的智囊团</h3>
                <div className="grid gap-3">
                  {mySquads.map((squad) => (
                    <SquadCard key={squad.id} squad={squad} onClick={() => navigate(`/chat/${squad.id}`)} />
                  ))}
                </div>
              </section>
            )}

            {squads.length === 0 && (
              <div className="text-zinc-500 text-sm text-center py-12">
                暂无智囊团
              </div>
            )}
          </>
        )}
      </main>
    </div>
  )
}

function SquadCard({ squad, onClick }: { squad: Squad; onClick: () => void }) {
  return (
    <motion.button
      whileHover={{ scale: 1.01 }}
      whileTap={{ scale: 0.99 }}
      onClick={onClick}
      className="w-full bg-zinc-900 border border-zinc-800 hover:border-zinc-700 rounded-lg p-4 text-left transition-colors"
    >
      <div className="flex items-center justify-between">
        <div>
          <div className="text-sm font-medium text-zinc-100">{squad.name}</div>
          {squad.description && (
            <div className="text-xs text-zinc-400 mt-1">{squad.description}</div>
          )}
        </div>
        <div className="text-xs text-zinc-500">
          {squad.agentCount} 位成员
        </div>
      </div>
      {squad.isPreset && (
        <div className="mt-2">
          <span className="text-xs bg-blue-500/10 text-blue-400 px-2 py-0.5 rounded">
            官方
          </span>
        </div>
      )}
    </motion.button>
  )
}
