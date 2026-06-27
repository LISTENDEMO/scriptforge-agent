import { useEffect, useMemo, useState } from 'react'
import { ChevronDown, ChevronsDownUp, ChevronsUpDown, FileDown } from 'lucide-react'

import { parseEpisodes } from './episodeParser'

type EpisodeDocumentProps = {
  text: string
  emptyText: string
  activeEpisode?: number
  projectTitle?: string
}

export function EpisodeDocument({ text, emptyText, activeEpisode, projectTitle }: EpisodeDocumentProps) {
  const episodes = useMemo(() => parseEpisodes(text), [text])
  const [expanded, setExpanded] = useState<Set<number>>(() => new Set([activeEpisode ?? 1]))

  useEffect(() => {
    if (!activeEpisode) return
    setExpanded((current) => {
      if (current.has(activeEpisode)) return current
      return new Set([...current, activeEpisode])
    })
  }, [activeEpisode])

  if (!episodes.length) return <p className="episode-document-empty">{emptyText}</p>

  const toggleEpisode = (number: number) => {
    setExpanded((current) => {
      const next = new Set(current)
      if (next.has(number)) next.delete(number)
      else next.add(number)
      return next
    })
  }

  const exportToWord = () => {
    const title = projectTitle || '剧本正文'
    const htmlContent = `
<!DOCTYPE html>
<html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w="urn:schemas-microsoft-com:office:word" xmlns="http://www.w3.org/TR/REC-html40">
<head>
<meta charset="utf-8">
<title>${title}</title>
<style>
  body { font-family: "宋体", SimSun, serif; font-size: 14pt; line-height: 1.8; }
  h1 { font-size: 22pt; font-weight: bold; text-align: center; margin: 20pt 0; border-bottom: 2px solid #333; padding-bottom: 10pt; }
  h2 { font-size: 18pt; font-weight: bold; margin: 16pt 0 8pt; color: #333; }
  .episode-title { font-size: 16pt; font-weight: bold; margin: 14pt 0; color: #b22d24; }
  pre { font-family: "宋体", SimSun, serif; white-space: pre-wrap; word-wrap: break-word; margin: 0; padding: 0; font-size: 14pt; line-height: 2; }
  .separator { margin: 20pt 0; border-top: 1px dashed #999; }
</style>
</head>
<body>
<h1>${title}</h1>
${episodes.map((episode, index) => `
<div class="episode-section">
  <p class="episode-title">${episode.title}</p>
  <pre>${episode.content || '本集内容正在生成中…'}</pre>
  ${index < episodes.length - 1 ? '<div class="separator"></div>' : ''}
</div>
`).join('')}
</body>
</html>
    `.trim()

    const blob = new Blob([htmlContent], { type: 'application/msword;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${title}.doc`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
  }

  return (
    <div className="episode-document">
      <div className="episode-document-actions">
        <span>{episodes.length} 集内容</span>
        <div>
          <button type="button" className="export-btn" aria-label="导出 Word" onClick={exportToWord}>
            <FileDown size={15} />导出 Word
          </button>
          <button type="button" aria-label="展开全部" onClick={() => setExpanded(new Set(episodes.map((episode) => episode.number)))}>
            <ChevronsUpDown size={15} />展开全部
          </button>
          <button type="button" aria-label="折叠全部" onClick={() => setExpanded(new Set())}>
            <ChevronsDownUp size={15} />折叠全部
          </button>
        </div>
      </div>

      <div className="episode-document-list">
        {episodes.map((episode, index) => {
          const isOpen = expanded.has(episode.number)
          return (
            <article className={isOpen ? 'episode-card open' : 'episode-card'} data-testid={`episode-card-${episode.number}`} key={`${episode.number}-${index}`}>
              <button
                type="button"
                className="episode-card-heading"
                aria-expanded={isOpen}
                aria-label={`${isOpen ? '折叠' : '展开'}第${episode.number}集`}
                onClick={() => toggleEpisode(episode.number)}
              >
                <span className="episode-index">EP {String(episode.number).padStart(2, '0')}</span>
                <strong>{episode.title}</strong>
                <small>{episode.content.length} 字</small>
                <ChevronDown size={18} />
              </button>
              {isOpen ? <pre>{episode.content || '本集内容正在生成中…'}</pre> : null}
            </article>
          )
        })}
      </div>
    </div>
  )
}
