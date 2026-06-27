export type EpisodeSection = {
  number: number
  title: string
  content: string
}

const CHINESE_DIGITS: Record<string, number> = {
  零: 0, 〇: 0, 一: 1, 二: 2, 两: 2, 三: 3, 四: 4, 五: 5,
  六: 6, 七: 7, 八: 8, 九: 9,
}

function chineseNumberToArabic(value: string) {
  if (/^\d+$/.test(value)) return Number(value)
  if (!/[十百]/.test(value)) {
    return Number([...value].map((character) => CHINESE_DIGITS[character]).join(''))
  }

  let total = 0
  let digit = 0
  for (const character of value) {
    if (character in CHINESE_DIGITS) {
      digit = CHINESE_DIGITS[character]
    } else if (character === '十') {
      total += (digit || 1) * 10
      digit = 0
    } else if (character === '百') {
      total += (digit || 1) * 100
      digit = 0
    }
  }
  return total + digit
}

function cleanHeading(line: string) {
  return line.trim().replace(/^#{1,6}\s*/, '').replace(/\s*#{1,6}$/, '').trim()
}

export function parseEpisodes(text: string): EpisodeSection[] {
  const source = text.trim()
  if (!source) return []

  const sections: EpisodeSection[] = []
  const preamble: string[] = []
  let current: EpisodeSection | null = null

  for (const line of source.split(/\r?\n/)) {
    const heading = cleanHeading(line)
    const match = heading.match(/^第\s*(\d+|[零〇一二两三四五六七八九十百]+)\s*集(?:\s*.*)?$/)
    if (match) {
      if (current) sections.push({ ...current, content: current.content.trim() })
      current = {
        number: chineseNumberToArabic(match[1]),
        title: heading,
        content: sections.length === 0 ? preamble.join('\n').trim() : '',
      }
      continue
    }

    if (current) {
      current.content += `${current.content ? '\n' : ''}${line}`
    } else {
      preamble.push(line)
    }
  }

  if (current) sections.push({ ...current, content: current.content.trim() })
  if (!sections.length) return [{ number: 1, title: '内容预览', content: source }]
  return sections
}
