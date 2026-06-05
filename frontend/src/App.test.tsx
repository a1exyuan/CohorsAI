import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import App from './App'

describe('App', () => {
  it('显示 CohorsAI 标题', () => {
    render(<App />)
    expect(screen.getByText('CohorsAI')).toBeInTheDocument()
  })

  it('显示开发中标语', () => {
    render(<App />)
    expect(screen.getByText(/AI 智囊团/)).toBeInTheDocument()
  })
})
