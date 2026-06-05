import { motion } from 'framer-motion'

function App() {
  return (
    <main className="min-h-screen flex items-center justify-center bg-zinc-950 text-zinc-100">
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: 'easeOut' }}
        className="text-center"
      >
        <h1 className="text-5xl font-semibold tracking-tight">CohorsAI</h1>
        <p className="mt-3 text-sm text-zinc-400">AI 智囊团 · 开发中</p>
      </motion.div>
    </main>
  )
}

export default App
