// Shapes shared with the Python server, and the calls to it.
export type Group = 'identity' | 'sensing' | 'electrical' | 'mechanical'
export const GROUPS: Group[] = ['identity', 'sensing', 'electrical', 'mechanical']

export type FieldInfo = { id: string; group: Group; en: string; de: string; kind: 'text' | 'number' | 'range' | 'choice'; unit: string }
export type Value = {
  id: string
  raw: string | null
  value: string | number | [number, number] | null
  status: 'found' | 'check' | 'unverified' | 'missing'
  reason: string | null
  page: number | null
  box: [number, number, number, number] | null
  line: string | null
  review?: 'accepted' | 'rejected' | 'edited'
}
export type Sheet = { name: string; sha256: string; total_pages: number; hidden_chars: number; orders: string[] }
export type Info = { fields: FieldInfo[]; models: string[] | null; default_model: string }
export type Event =
  | ({ event: 'document' } & Sheet)
  | { event: 'value'; value: Value }
  | { event: 'done'; values: Value[]; model: string | null; cut: boolean }
  | { event: 'error'; error: string }
export type ExportResult = { aasx: string; json: string; checks: { tool: string; ok: boolean; detail: string }[]; missing: string[] }

export class Problem extends Error {
  constructor(public code: string, public detail = '') { super(code) }
}

async function call(path: string, init?: RequestInit) {
  const reply = await fetch(path, init).catch(() => { throw new Problem('offline') })
  if (!reply.ok) {
    const body = await reply.json().catch(() => ({}))
    throw new Problem(body.error ?? 'offline', body.detail)
  }
  return reply
}

export const getInfo = (): Promise<Info> => call('/api/info').then((r) => r.json())

export async function readSheet(file: Blob, name: string, engine: string, onEvent: (e: Event) => void) {
  const reply = await call(`/api/extract?engine=${encodeURIComponent(engine)}`, {
    method: 'POST', body: file,
    headers: { 'content-type': 'application/pdf', 'x-file-name': encodeURIComponent(name) },
  })
  const reader = reply.body!.pipeThrough(new TextDecoderStream()).getReader()
  let rest = ''
  for (;;) {
    const { done, value } = await reader.read()
    const rows = (rest + (value ?? '')).split('\n')
    rest = rows.pop()!
    for (const row of rows) if (row) onEvent(JSON.parse(row))
    if (done) return
  }
}

export const buildShell = (values: Value[], source: { name: string; sha256: string }, extra: Record<string, string>): Promise<ExportResult> =>
  call('/api/export', {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ values, source, extra }),
  }).then((r) => r.json())

export const show = (field: FieldInfo, value: Value['value']): string => {
  if (value === null) return ''
  const unit = field.unit ? ` ${field.unit}` : ''
  return Array.isArray(value) ? `${value[0]} … ${value[1]}${unit}` : `${value}${unit}`
}
