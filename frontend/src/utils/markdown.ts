import hljs from 'highlight.js'
import 'highlight.js/styles/github.css'
import MarkdownIt from 'markdown-it'

const md = new MarkdownIt({
  html: false,
  linkify: true,
  breaks: false,
  highlight(code: string, lang: string): string {
    if (lang && hljs.getLanguage(lang)) {
      try {
        const result = hljs.highlight(code, { language: lang, ignoreIllegals: true })
        return `<pre class="hljs"><code>${result.value}</code></pre>`
      } catch {
        // fall through
      }
    }
    return `<pre class="hljs"><code>${md.utils.escapeHtml(code)}</code></pre>`
  },
})

const defaultFence = md.renderer.rules.fence!
md.renderer.rules.fence = (tokens, idx, options, env, self) => {
  const token = tokens[idx]
  const lang = (token.info || '').trim().split(/\s+/)[0]
  if (lang === 'mermaid') {
    return `<div class="mermaid-block"><pre class="mermaid">${md.utils.escapeHtml(token.content)}</pre></div>\n`
  }
  return defaultFence(tokens, idx, options, env, self)
}

md.renderer.rules.table_open = () => '<div class="table-wrap"><table>\n'
md.renderer.rules.table_close = () => '</table></div>\n'

const defaultLinkOpen =
  md.renderer.rules.link_open ||
  ((tokens, idx, options, env, self) => self.renderToken(tokens, idx, options))
md.renderer.rules.link_open = (tokens, idx, options, env, self) => {
  const href = String(tokens[idx].attrGet('href') || '')
  if (/^https?:\/\//.test(href)) {
    tokens[idx].attrSet('target', '_blank')
    tokens[idx].attrSet('rel', 'noopener noreferrer')
  }
  return defaultLinkOpen(tokens, idx, options, env, self)
}

const CALLOUT_TYPES = ['口诀', '考点', '易错', '辨析', '公式', '补充', '归纳', '拓展']
const CALLOUT_CLASS: Record<string, string> = {
  口诀: 'mnemonic',
  考点: 'exam',
  易错: 'pitfall',
  辨析: 'compare',
  公式: 'formula',
  补充: 'note',
  归纳: 'note',
  拓展: 'note',
}
const CALLOUT_RE = new RegExp(`【(${CALLOUT_TYPES.join('|')})】`, 'g')

md.core.ruler.after('inline', 'callout_tags', (state) => {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const core = state as any
  for (const blockToken of core.tokens) {
    if (blockToken.type !== 'inline' || !blockToken.children) continue
    const next: unknown[] = []
    for (const child of blockToken.children) {
      if (child.type !== 'text') {
        next.push(child)
        continue
      }
      const text: string = child.content
      let lastIndex = 0
      let matched = false
      let match: RegExpExecArray | null
      CALLOUT_RE.lastIndex = 0
      while ((match = CALLOUT_RE.exec(text))) {
        matched = true
        if (match.index > lastIndex) {
          const token = new core.Token('text', '', 0)
          token.content = text.slice(lastIndex, match.index)
          next.push(token)
        }
        const htmlToken = new core.Token('html_inline', '', 0)
        const cls = CALLOUT_CLASS[match[1]] || 'note'
        htmlToken.content = `<span class="callout-tag callout-${cls}">【${match[1]}】</span>`
        next.push(htmlToken)
        lastIndex = match.index + match[0].length
      }
      if (!matched) {
        next.push(child)
        continue
      }
      if (lastIndex < text.length) {
        const token = new core.Token('text', '', 0)
        token.content = text.slice(lastIndex)
        next.push(token)
      }
    }
    blockToken.children = next
  }
})

const CITATION_RE = /\[(\d{1,2})\]/g

md.core.ruler.after('inline', 'citation_refs', (state) => {
  // 仅当调用方声明了引用数量（AI 回答）时，才把正文里的 [n] 渲染成可点击引用
  const env = state.env as { citationCount?: number } | undefined
  const max = Number(env?.citationCount || 0)
  if (max <= 0) return
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const core = state as any
  for (const blockToken of core.tokens) {
    if (blockToken.type !== 'inline' || !blockToken.children) continue
    const next: unknown[] = []
    for (const child of blockToken.children) {
      if (child.type !== 'text') {
        next.push(child)
        continue
      }
      const text: string = child.content
      let lastIndex = 0
      let matched = false
      let match: RegExpExecArray | null
      CITATION_RE.lastIndex = 0
      while ((match = CITATION_RE.exec(text))) {
        const index = Number(match[1])
        if (index < 1 || index > max) continue
        matched = true
        if (match.index > lastIndex) {
          const token = new core.Token('text', '', 0)
          token.content = text.slice(lastIndex, match.index)
          next.push(token)
        }
        const htmlToken = new core.Token('html_inline', '', 0)
        htmlToken.content = `<button type="button" class="citation-ref" data-citation="${index}" title="查看引用 [${index}]">${index}</button>`
        next.push(htmlToken)
        lastIndex = match.index + match[0].length
      }
      if (!matched) {
        next.push(child)
        continue
      }
      if (lastIndex < text.length) {
        const token = new core.Token('text', '', 0)
        token.content = text.slice(lastIndex)
        next.push(token)
      }
    }
    blockToken.children = next
  }
})

export function renderMarkdown(
  source: string,
  options?: { citationCount?: number },
): string {
  return md.render(source || '', { citationCount: options?.citationCount || 0 })
}

function balanceBoldMarkers(text: string): string {
  // 行内代码片段原样保留，其余片段中若 ** 数量为奇数，去掉最后一个未配对的 **
  return text
    .split(/(`+[^`]*`+)/g)
    .map((segment, index) => {
      if (index % 2 === 1) return segment
      const count = (segment.match(/\*\*/g) || []).length
      if (count % 2 === 0) return segment
      const last = segment.lastIndexOf('**')
      return segment.slice(0, last) + segment.slice(last + 2)
    })
    .join('')
}

export function renderHighlight(text: string): string {
  let source = (text || '').replace(/^【[^】]+】\s*/, '')
  // 去掉失效的相对图片引用
  source = source.replace(/!\[[^\]]*\]\([^)]*\)/g, '')
  // 非 http 链接只保留文字，避免跳到无效地址
  source = source.replace(/\[([^\]]+)\]\(([^)]+)\)/g, (match, label: string, url: string) =>
    /^https?:\/\//.test(url) ? match : label,
  )
  // 列表行统一成圆点，换行转硬换行后按行内 Markdown 渲染
  source = source
    .split('\n')
    .map((line) => line.replace(/^\s*[-*+•]\s+/, '• '))
    .join('\n')
    .replace(/\n/g, '  \n')
  source = balanceBoldMarkers(source)
  return md.renderInline(source).replace(/\*\*/g, '')
}

export function escapeHtml(text: string): string {
  return md.utils.escapeHtml(text || '')
}

export function stripMarkdown(text: string): string {
  return (text || '')
    .replace(/!\[[^\]]*\]\([^)]*\)/g, '')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/\*\*([^*\n]+)\*\*/g, '$1')
    .replace(/`([^`\n]+)`/g, '$1')
    .replace(/\*\*/g, '')
    .replace(/^#{1,6}\s+/gm, '')
    .replace(/\s+/g, ' ')
    .trim()
}
