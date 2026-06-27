export type GenerationStage = 'inspiration' | 'outline' | 'script'
export type ModelName = 'gpt-4.1-mini' | 'gemini-3.5-flash' | 'gemini-3.1-pro-preview' | 'deepseek-v4-pro' | 'mimo-v2.5-pro'

export type CoreRequirements = {
  audience: '女频' | '男频'
  script_type: '短剧' | '漫剧' | '动态漫'
  total_episodes: number
  act1_episodes: number
  act2_episodes: number
  duration_minutes: number
  word_count: string
  format: string
  custom_format: string // 自定义格式内容
  style: string
  era: string
  theme: string
  emotion: string
  time_background: string
  has_golden_finger: boolean
  golden_finger_type: string
  title_structure: string
  heroine: string
  heroine_job: string
  hero: string
  hero_job: string
  villain: string
  core_text: string
  extra_requirements: string
  model_name: ModelName
}

export type Citation = {
  title: string
  source: string
  excerpt: string
  score: number
  chunk_id: string
  retrieval: string
}

export type AgentResult = {
  name: string
  role: string
  status: 'done' | 'skipped' | 'needs_review'
  summary: string
  findings: string[]
}

export type QualityReport = {
  stage: GenerationStage
  total_score: number
  local_score: number
  global_score: number
  dimensions: Record<string, number>
  evidence: string[]
  issues: string[]
  rewrite_instructions: string[]
  attempt: number
  passed: boolean
}

export type ScriptProject = {
  id: string
  title: string
  model_name: ModelName
  requirements: CoreRequirements
  current_stage: GenerationStage
  inspiration: string
  outline: string
  outline_until_episode: number
  script: string
  episode_scripts: Record<string, string>
  story_bible: string
  citations: Citation[]
  agents: AgentResult[]
  quality_reports: QualityReport[]
  quality_status: 'not_scored' | 'passed' | 'blocked'
  review_candidate: string
  review_status: string
  review_note: string
  created_at: string
  updated_at: string
}

export type KnowledgeDoc = {
  title: string
  source: string
  excerpt: string
  category: string
}

export type Operations = {
  model: {
    enabled: boolean
    model: string
    base_url: string
    api_key_configured: boolean
    fallback: string
    options: { value: ModelName; label: string }[]
  }
  rag_documents: number
  rag_chunks: number
  projects: number
  stages: Record<string, number>
}
