import { expect, test } from '@playwright/test'

test('scriptforge editorial workflow renders cleanly', async ({ page }) => {
  const consoleErrors: string[] = []
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text())
  })

  await page.goto('/')
  await page.waitForLoadState('networkidle')

  await expect(page.getByRole('button', { name: /ScriptForge/ })).toBeVisible()
  await expect(page.getByText("Writers' Room")).toBeVisible()
  await expect(page.locator('h1').filter({ hasText: '核心要求' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Brief 核心要求 ready' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Concept 剧本灵感 empty' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Beat Sheet 分集大纲 empty' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Draft 剧本正文 empty' })).toBeVisible()
  await expect(page.getByRole('button', { name: /生成剧本灵感/ }).first()).toBeVisible()
  await expect(page.getByRole('button', { name: '随机' }).first()).toBeVisible()
  await expect(page.locator('textarea').first()).toContainText('题材：玄幻')
  await expect(page.getByText('标题不在此处填写')).toBeVisible()
  await expect(page.getByText('更多详细设定')).toBeVisible()

  expect(consoleErrors).toEqual([])
})

test('outline and scripts render as collapsible episode documents', async ({ page }) => {
  const project = {
    id: 'episode-project',
    title: '折叠测试',
    model_name: 'gpt-4.1-mini',
    requirements: {
      audience: '女频', script_type: '短剧', total_episodes: 2, act1_episodes: 1,
      act2_episodes: 2, duration_minutes: 1, word_count: '450-800字', format: '标准格式',
      style: '爽文', era: '现代', theme: '都市', emotion: '优雅打脸',
      time_background: '现代都市', has_golden_finger: false, golden_finger_type: '无',
      title_structure: '情绪事件 + 反差', heroine: '高冷', heroine_job: '科学家',
      hero: '沉稳', hero_job: '律师', villain: '伪善型', core_text: '',
      extra_requirements: '', model_name: 'gpt-4.1-mini',
    },
    current_stage: 'outline',
    inspiration: '标题：《折叠测试》',
    outline: '集数：2\n第1集 礼堂惊变\n主要出场人物：容遇\n剧情细纲：领奖时发生意外。\n第2集 宴会重生\n主要出场人物：容遇、容若瑶\n剧情细纲：容遇在宴会醒来。',
    outline_until_episode: 2,
    script: '第二集\n2-1 宴会 夜 内\n人物：容遇、容若瑶',
    episode_scripts: {
      1: '第一集\n1-1 礼堂 日 内\n人物：容遇\n△架子突然坠落。',
      2: '第二集\n2-1 宴会 夜 内\n人物：容遇、容若瑶\n△容遇突然醒来。',
    },
    story_bible: '', citations: [], agents: [], review_status: 'draft', review_note: '',
    quality_status: 'passed',
    quality_reports: [{
      stage: 'outline', total_score: 9.1, local_score: 9.2, global_score: 8.9, attempt: 2, passed: true,
      dimensions: { requirement_fit: 1.4, pacing_hooks: 1.8, character_logic: 1.4, global_continuity: 1.3, emotion_conflict: 1.4, filmability: 0.9, originality_rag: 0.9 },
      evidence: ['每集都有动作钩子'], issues: [], rewrite_instructions: [],
    }],
  }

  await page.route('**/api/operations', (route) => route.fulfill({ json: {
    model: { enabled: true, name: 'gpt-4.1-mini', options: [{ value: 'gpt-4.1-mini', label: 'GPT-4.1 Mini' }] },
    rag_documents: 0, rag_chunks: 0,
  } }))
  await page.route('**/api/knowledge', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/projects', (route) => route.fulfill({ json: [project] }))

  await page.goto('/')
  await page.getByRole('button', { name: /《折叠测试》/ }).click()

  await expect(page.getByTestId('episode-card-1')).toBeVisible()
  await expect(page.getByTestId('episode-card-2')).toBeVisible()
  await expect(page.getByRole('button', { name: '折叠第1集' })).toHaveAttribute('aria-expanded', 'true')
  await expect(page.getByText('质量审校')).toBeVisible()
  await expect(page.getByText('9.1/10')).toBeVisible()
  await expect(page.getByText('第 2 轮 · 质量通过')).toBeVisible()
  await page.getByRole('button', { name: '折叠全部' }).click()
  await expect(page.getByRole('button', { name: '展开第1集' })).toHaveAttribute('aria-expanded', 'false')

  await page.getByRole('button', { name: 'Draft 剧本正文 ready' }).click()
  await page.getByRole('button', { name: '展开第1集' }).click()
  await expect(page.getByTestId('episode-card-1')).toContainText('1-1 礼堂 日 内')
  await expect(page.getByTestId('episode-card-2')).toContainText('2-1 宴会 夜 内')
})

test('random keeps fixed episode timing parameters unchanged', async ({ page }) => {
  await page.goto('/')
  await page.waitForLoadState('networkidle')

  const coreBox = page.locator('textarea').first()
  await expect(coreBox).toContainText('集数：60;')
  await expect(coreBox).toContainText('每集时长：1分钟;')
  await expect(coreBox).toContainText('一卡集数：10;')
  await expect(coreBox).toContainText('二卡集数：30;')

  await page.getByRole('button', { name: '随机' }).first().click()

  await expect(coreBox).toContainText('集数：60;')
  await expect(coreBox).toContainText('每集时长：1分钟;')
  await expect(coreBox).toContainText('一卡集数：10;')
  await expect(coreBox).toContainText('二卡集数：30;')
})

test('history search and batch script controls are available', async ({ page }) => {
  const baseProject = {
    id: 'batch-project',
    title: '批量正文测试',
    model_name: 'gpt-4.1-mini',
    requirements: {
      audience: '女频', script_type: '短剧', total_episodes: 6, act1_episodes: 2,
      act2_episodes: 4, duration_minutes: 1, word_count: '450-800字', format: '标准格式',
      style: '爽文', era: '现代', theme: '都市', emotion: '优雅打脸',
      time_background: '现代都市', has_golden_finger: false, golden_finger_type: '无',
      title_structure: '情绪事件 + 反差', heroine: '高冷', heroine_job: '科学家',
      hero: '沉稳', hero_job: '律师', villain: '伪善型', core_text: '',
      extra_requirements: '', model_name: 'gpt-4.1-mini',
    },
    current_stage: 'script',
    inspiration: '标题：《批量正文测试》',
    outline: '第1集 开局\n主要出场人物：容遇\n剧情细纲：容遇醒来。',
    outline_until_episode: 6,
    script: '第1集\n1-1 宴会 夜 内\n人物：容遇',
    episode_scripts: { 1: '第1集\n1-1 宴会 夜 内\n人物：容遇' },
    story_bible: '', citations: [], agents: [], review_status: 'draft', review_note: '',
    quality_status: 'passed', quality_reports: [],
  }
  const otherProject = { ...baseProject, id: 'other-project', title: '末世荒城' }

  await page.route('**/api/operations', (route) => route.fulfill({ json: {
    model: { enabled: true, name: 'gpt-4.1-mini', options: [{ value: 'gpt-4.1-mini', label: 'GPT-4.1 Mini' }] },
    rag_documents: 0, rag_chunks: 0,
  } }))
  await page.route('**/api/knowledge', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/projects', (route) => route.fulfill({ json: [baseProject, otherProject] }))

  await page.goto('/')
  await page.getByPlaceholder('标题 / 题材 / 情节').fill('批量')

  await expect(page.getByRole('button', { name: /《批量正文测试》/ })).toBeVisible()
  await expect(page.getByRole('button', { name: /《末世荒城》/ })).toHaveCount(0)

  await page.getByRole('button', { name: /《批量正文测试》/ }).click()
  await page.getByRole('button', { name: 'Draft 剧本正文 ready' }).click()

  await expect(page.getByText('批量正文', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: /生成第 1-1 集/ })).toBeVisible()
})

test('quality warning keeps outline visible and renders the agent chain', async ({ page }) => {
  const requirements = {
    audience: '女频', script_type: '短剧', total_episodes: 2, act1_episodes: 1,
    act2_episodes: 2, duration_minutes: 1, word_count: '450-800字', format: '标准格式',
    style: '爽文', era: '现代', theme: '都市', emotion: '优雅打脸',
    time_background: '现代都市', has_golden_finger: false, golden_finger_type: '无',
    title_structure: '情绪事件 + 反差', heroine: '高冷', heroine_job: '科学家',
    hero: '沉稳', hero_job: '律师', villain: '伪善型', core_text: '',
    extra_requirements: '', model_name: 'gpt-4.1-mini',
  }
  const baseProject = {
    id: 'live-chain', title: '链路测试', model_name: 'gpt-4.1-mini', requirements,
    current_stage: 'outline', inspiration: '标题：《链路测试》', outline: '', outline_until_episode: 0,
    script: '', episode_scripts: {}, story_bible: '', citations: [], agents: [],
    review_status: 'draft', review_note: '', review_candidate: '', quality_status: 'not_scored', quality_reports: [],
    created_at: '2026-06-20T00:00:00Z', updated_at: '2026-06-20T00:00:00Z',
  }
  const outline = '第1集 当众反击\n主要出场人物：林晚棠、周叙白\n剧情细纲：林晚棠拿出证据。\n结尾钩子：监控备份出现。'
  const agents = [
    { name: 'Requirement Analyst Agent', role: '需求分析与验收标准', status: 'done', summary: '约束已建立。', findings: [] },
    { name: 'Outline Agent', role: '分集大纲生成', status: 'done', summary: '候选稿已生成。', findings: [] },
    { name: 'Publisher Agent', role: '质量告警发布', status: 'done', summary: '已保留并发布最高分候选稿。', findings: ['交由主编判断'] },
  ]
  const doneProject = {
    ...baseProject, outline, outline_until_episode: 1, agents, quality_status: 'blocked',
    review_status: 'quality_review', review_candidate: outline,
    quality_reports: [{
      stage: 'outline', total_score: 7.8, local_score: 7.9, global_score: 7.7, attempt: 3, passed: false,
      dimensions: { requirement_fit: 1.2, pacing_hooks: 1.4, character_logic: 1.2, global_continuity: 1.1, emotion_conflict: 1.1, filmability: 0.8, originality_rag: 1.0 },
      evidence: ['已生成完整分集内容'], issues: ['第二集钩子仍可加强'], rewrite_instructions: ['强化钩子'],
    }],
  }

  await page.route('**/api/operations', (route) => route.fulfill({ json: {
    model: { enabled: true, name: 'gpt-4.1-mini', options: [{ value: 'gpt-4.1-mini', label: 'GPT-4.1 Mini' }] },
    rag_documents: 0, rag_chunks: 0,
  } }))
  await page.route('**/api/knowledge', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/projects', (route) => route.fulfill({ json: [baseProject] }))
  await page.route('**/api/projects/live-chain/generate/stream', (route) => {
    const events = [
      { type: 'start', stage: 'outline', project: baseProject },
      { type: 'agent_plan', stage: 'outline', nodes: ['Requirement Analyst Agent', 'Outline Agent', 'Quality Scoring Agent', 'Publisher Agent'] },
      ...agents.map((agent, sequence) => ({ type: 'agent_progress', stage: 'outline', sequence: sequence + 1, agent })),
      { type: 'meta', stage: 'outline', project: { ...doneProject, outline: '' } },
      { type: 'chunk', stage: 'outline', content: outline, mode: 'final' },
      { type: 'done', stage: 'outline', project: doneProject },
    ]
    return route.fulfill({
      status: 200,
      contentType: 'application/x-ndjson; charset=utf-8',
      body: `${events.map((event) => JSON.stringify(event)).join('\n')}\n`,
    })
  })

  await page.goto('/')
  await page.getByRole('button', { name: /《链路测试》/ }).click()
  await page.getByRole('button', { name: /生成至第 2 集/ }).click()
  await page.getByRole('button', { name: '确认生成' }).click()

  await expect(page.getByTestId('episode-card-1')).toContainText('监控备份出现')
  await expect(page.getByText('Agent 执行链')).toBeVisible()
  await expect(page.getByText('Requirement Analyst Agent')).toBeVisible()
  await expect(page.getByText('质量告警发布')).toBeVisible()
  await expect(page.getByText('第 3 轮 · 已发布，建议复核')).toBeVisible()
})

test('outline generation keeps the live agent node visible in the viewport', async ({ page }) => {
  const requirements = {
    audience: '女频', script_type: '短剧', total_episodes: 2, act1_episodes: 1,
    act2_episodes: 2, duration_minutes: 1, word_count: '450-800字', format: '标准格式', custom_format: '',
    style: '爽文', era: '现代', theme: '都市', emotion: '优雅打脸',
    time_background: '现代都市', has_golden_finger: false, golden_finger_type: '无',
    title_structure: '情绪事件 + 反差', heroine: '高冷', heroine_job: '科学家',
    hero: '沉稳', hero_job: '律师', villain: '伪善型', core_text: '',
    extra_requirements: '', model_name: 'gpt-4.1-mini',
  }
  const project = {
    id: 'live-node-project', title: '实时节点测试', model_name: 'gpt-4.1-mini', requirements,
    current_stage: 'outline', inspiration: '标题：《实时节点测试》', outline: '', outline_until_episode: 0,
    script: '', episode_scripts: {}, story_bible: '', citations: [], agents: [],
    review_status: 'draft', review_note: '', review_candidate: '', quality_status: 'not_scored', quality_reports: [],
    created_at: '2026-06-20T00:00:00Z', updated_at: '2026-06-20T00:00:00Z',
  }

  await page.route('**/api/operations', (route) => route.fulfill({ json: {
    model: { enabled: true, name: 'gpt-4.1-mini', options: [{ value: 'gpt-4.1-mini', label: 'GPT-4.1 Mini' }] },
    rag_documents: 0, rag_chunks: 0,
  } }))
  await page.route('**/api/knowledge', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/projects', (route) => route.fulfill({ json: [project] }))
  await page.addInitScript(({ initialProject }) => {
    const nativeFetch = window.fetch.bind(window)
    window.fetch = async (input, init) => {
      const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
      if (!url.includes('/api/projects/live-node-project/generate/stream')) return nativeFetch(input, init)
      const encoder = new TextEncoder()
      const events = [
        { type: 'start', stage: 'outline', project: initialProject },
        { type: 'agent_plan', stage: 'outline', nodes: ['Requirement Analyst Agent', 'Outline Agent', 'Quality Scoring Agent'] },
      ]
      const stream = new ReadableStream({
        start(controller) {
          controller.enqueue(encoder.encode(`${events.map((event) => JSON.stringify(event)).join('\n')}\n`))
          window.setTimeout(() => {
            controller.enqueue(encoder.encode(`${JSON.stringify({
              type: 'agent_progress', stage: 'outline', sequence: 1,
              agent: { name: 'Requirement Analyst Agent', role: '需求分析', status: 'done', summary: '约束已建立', findings: [] },
            })}\n`))
          }, 1200)
          window.setTimeout(() => controller.close(), 5000)
        },
      })
      return new Response(stream, { status: 200, headers: { 'Content-Type': 'application/x-ndjson' } })
    }
  }, { initialProject: project })

  await page.goto('/')
  await page.getByRole('button', { name: /《实时节点测试》/ }).click()
  await page.getByRole('button', { name: /生成至第 2 集/ }).click()
  await page.getByRole('button', { name: '确认生成' }).click()

  const chain = page.getByTestId('agent-execution-chain')
  await expect(chain).toHaveClass(/running-active/)
  await expect(chain).toBeInViewport()
  await expect(chain.getByText('Requirement Analyst Agent')).toBeVisible()
  await expect(chain.getByText('正在处理当前节点…')).toBeVisible()
})
