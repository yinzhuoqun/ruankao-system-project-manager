import mermaid from 'mermaid'

type MermaidTheme = 'light' | 'dark'

const THEME_VARS: Record<MermaidTheme, Record<string, string>> = {
  light: {
    primaryColor: '#e8f2ee',
    primaryBorderColor: '#1a7f5a',
    primaryTextColor: '#1f2421',
    textColor: '#1f2421',
    lineColor: '#7b8a82',
    secondaryColor: '#fdf3e3',
    tertiaryColor: '#f4f6f4',
    background: '#ffffff',
  },
  dark: {
    primaryColor: '#1a2f27',
    primaryBorderColor: '#34b483',
    primaryTextColor: '#e4ece7',
    textColor: '#e4ece7',
    lineColor: '#84938b',
    secondaryColor: '#33280f',
    tertiaryColor: '#1c2621',
    background: '#161e1a',
    noteBkgColor: '#1c2621',
    noteTextColor: '#e4ece7',
    noteBorderColor: '#34b483',
  },
}

let currentTheme: MermaidTheme | null = null

function detectTheme(): MermaidTheme {
  return document.documentElement.classList.contains('dark') ? 'dark' : 'light'
}

export function initMermaid(theme: MermaidTheme = detectTheme()) {
  if (currentTheme === theme) return
  currentTheme = theme
  mermaid.initialize({
    startOnLoad: false,
    securityLevel: 'loose',
    theme: 'base',
    themeVariables: {
      ...THEME_VARS[theme],
      fontFamily: '"PingFang SC", "Microsoft YaHei", sans-serif',
      fontSize: '14px',
    },
    flowchart: { useMaxWidth: true, curve: 'basis' },
    sequence: { useMaxWidth: true },
  })
}

let seq = 0

export async function renderMermaidIn(root: HTMLElement) {
  initMermaid()
  const nodes = Array.from(root.querySelectorAll<HTMLElement>('pre.mermaid'))
  for (const node of nodes) {
    if (node.dataset.rendered) continue
    const code = (node.textContent || '').trim()
    if (!code) continue
    const id = `mmd-${Date.now()}-${seq++}`
    try {
      const { svg } = await mermaid.render(id, code)
      const wrapper = node.parentElement
      if (wrapper) {
        wrapper.dataset.mermaidCode = code
        wrapper.innerHTML = svg
        wrapper.classList.add('mermaid-rendered')
      }
    } catch (error) {
      node.dataset.rendered = 'error'
      const wrapper = node.parentElement
      if (wrapper) wrapper.classList.add('mermaid-error')
      const leftover =
        document.getElementById(`d${id}`) || document.getElementById(id)
      leftover?.remove()
      console.warn('mermaid render failed:', error)
    }
  }
}

/** 主题切换后按原始代码重新渲染已生成的图表 */
export async function refreshMermaidIn(root: HTMLElement) {
  const blocks = Array.from(
    root.querySelectorAll<HTMLElement>('.mermaid-block[data-mermaid-code]'),
  )
  if (!blocks.length) return
  for (const block of blocks) {
    const code = block.dataset.mermaidCode || ''
    if (!code) continue
    const pre = document.createElement('pre')
    pre.className = 'mermaid'
    pre.textContent = code
    block.innerHTML = ''
    block.appendChild(pre)
    block.classList.remove('mermaid-rendered', 'mermaid-error')
  }
  await renderMermaidIn(root)
}
