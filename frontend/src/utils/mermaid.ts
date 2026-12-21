import mermaid from 'mermaid'

let initialized = false

export function initMermaid() {
  if (initialized) return
  initialized = true
  mermaid.initialize({
    startOnLoad: false,
    securityLevel: 'loose',
    theme: 'base',
    themeVariables: {
      primaryColor: '#e8f2ee',
      primaryBorderColor: '#1a7f5a',
      primaryTextColor: '#1f2421',
      lineColor: '#7b8a82',
      secondaryColor: '#fdf3e3',
      tertiaryColor: '#f4f6f4',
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
