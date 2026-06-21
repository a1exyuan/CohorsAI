/** 角色头像组件。 */

const ROLE_COLORS: Record<string, string> = {
  host: 'bg-blue-500',
  member: 'bg-emerald-500',
  leader: 'bg-amber-500',
  user: 'bg-violet-500',
}

const ROLE_LABELS: Record<string, string> = {
  host: '主持人',
  member: '成员',
  leader: '团长',
  user: '我',
}

interface Props {
  role: string
  name?: string
  size?: 'sm' | 'md'
}

export function AgentAvatar({ role, name, size = 'md' }: Props) {
  const color = ROLE_COLORS[role] ?? 'bg-zinc-500'
  const label = name ?? ROLE_LABELS[role] ?? role
  const sizeClass = size === 'sm' ? 'w-6 h-6 text-xs' : 'w-8 h-8 text-sm'

  return (
    <div
      className={`${color} ${sizeClass} rounded-full flex items-center justify-center text-white font-medium shrink-0`}
      title={label}
    >
      {label.charAt(0)}
    </div>
  )
}
