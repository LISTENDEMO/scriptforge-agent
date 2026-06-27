import { expect, test } from '@playwright/test'

import { parseEpisodes } from '../src/episodeParser'

test('splits Arabic episode headings and keeps preamble with the first episode', () => {
  const parsed = parseEpisodes(`集数：60\n### 第1单元 ###\n第1集 她被推下马车\n主要人物：沈知意\n第2集 第一口腐肉\n剧情细纲：危机升级`)

  expect(parsed).toEqual([
    {
      number: 1,
      title: '第1集 她被推下马车',
      content: '集数：60\n### 第1单元 ###\n主要人物：沈知意',
    },
    {
      number: 2,
      title: '第2集 第一口腐肉',
      content: '剧情细纲：危机升级',
    },
  ])
})

test('understands Chinese-number episode headings', () => {
  const parsed = parseEpisodes('第一集\n1-1 礼堂 日 内\n人物：容遇\n\n第二集\n2-1 宴会 夜 内\n人物：容遇')

  expect(parsed.map(({ number, title }) => ({ number, title }))).toEqual([
    { number: 1, title: '第一集' },
    { number: 2, title: '第二集' },
  ])
})

test('returns one readable document when no episode heading exists', () => {
  expect(parseEpisodes('尚未形成分集标题')).toEqual([
    { number: 1, title: '内容预览', content: '尚未形成分集标题' },
  ])
})
