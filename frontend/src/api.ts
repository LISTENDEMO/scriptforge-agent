import type { AgentResult, CoreRequirements, GenerationStage, KnowledgeDoc, ModelName, Operations, ScriptProject } from './types'

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...options?.headers },
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: '服务暂时不可用' }))
    throw new Error(body.detail ?? '请求失败')
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const api = {
  operations: () => request<Operations>('/api/operations'),
  knowledge: () => request<KnowledgeDoc[]>('/api/knowledge'),
  projects: () => request<ScriptProject[]>('/api/projects'),
  deleteProject: (id: string) => request<void>(`/api/projects/${id}`, { method: 'DELETE' }),
  createProject: (payload: CoreRequirements) =>
    request<ScriptProject>('/api/projects', { method: 'POST', body: JSON.stringify(payload) }),
  streamProject: (payload: CoreRequirements, onEvent: (event: StreamEvent) => void) =>
    streamRequest('/api/projects/stream', { method: 'POST', body: JSON.stringify(payload) }, onEvent),
  generate: (id: string, payload: GeneratePayload) =>
    request<ScriptProject>(`/api/projects/${id}/generate`, { method: 'POST', body: JSON.stringify(payload) }),
  streamGenerate: (
    id: string,
    payload: GeneratePayload,
    onEvent: (event: StreamEvent) => void,
  ) => streamRequest(`/api/projects/${id}/generate/stream`, { method: 'POST', body: JSON.stringify(payload) }, onEvent),
  review: (id: string, payload: { decision: 'approve' | 'revise' | 'return'; reviewer: string; note: string }) =>
    request<ScriptProject>(`/api/projects/${id}/review`, { method: 'POST', body: JSON.stringify(payload) }),
}

type GeneratePayload = {
  stage: GenerationStage
  notes?: string
  episode_number?: number
  episode_start?: number
  episode_end?: number
  model_name?: ModelName
}

export type StreamEvent =
  | { type: 'start'; stage: GenerationStage; project: ScriptProject }
  | { type: 'agent_plan'; stage: GenerationStage; nodes: string[] }
  | { type: 'agent_progress'; stage: GenerationStage; sequence: number; agent: AgentResult }
  | { type: 'meta'; stage: GenerationStage; project: ScriptProject }
  | { type: 'chunk'; stage: GenerationStage; content: string; mode?: 'live' | 'final' }
  | { type: 'episode_done'; stage: GenerationStage; episode: number; script: string }
  | { type: 'done'; stage: GenerationStage; project: ScriptProject }
  | { type: 'error'; stage: GenerationStage; detail: string }

async function streamRequest(path: string, options: RequestInit, onEvent: (event: StreamEvent) => void) {
  const response = await fetch(path, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...options.headers },
  })
  if (!response.ok || !response.body) {
    const body = await response.json().catch(() => ({ detail: '服务暂时不可用' }))
    throw new Error(body.detail ?? '请求失败')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() ?? ''
    for (const line of lines) {
      if (!line.trim()) continue
      const event = JSON.parse(line) as StreamEvent
      if (event.type === 'error') throw new Error(event.detail)
      onEvent(event)
    }
  }
  if (buffer.trim()) {
    const event = JSON.parse(buffer) as StreamEvent
    if (event.type === 'error') throw new Error(event.detail)
    onEvent(event)
  }
}
