import { lazy, Suspense, useState } from 'react'
import { GROUPS, show, type FieldInfo, type Value } from './data'
import { isWord, say, type Lang } from './text'
import { Icon, Mark } from './ui'

const Page = lazy(() => import('./Page'))
const CHOICES: Record<string, string[]> = {
  mounting: ['flush', 'non-flush', 'quasi-flush'], output_type: ['PNP', 'NPN', 'PNP/NPN', 'push-pull'], switching_function: ['NO', 'NC', 'NO+NC'],
}

export default function Review({ lang, fields, values, file, active, onActive, onChange, onExport }: {
  lang: Lang; fields: FieldInfo[]; values: Value[]; file: Blob; active: string | null
  onActive: (id: string) => void; onChange: (values: Value[]) => void; onExport: () => void
}) {
  const [editing, setEditing] = useState<string | null>(null)
  const change = (id: string, patch: Partial<Value>) => onChange(values.map((v) => (v.id === id ? { ...v, ...patch } : v)))
  const waiting = values.filter((v) => v.status === 'found' && !v.review).length
  const ready = values.filter((v) => v.review === 'accepted' || v.review === 'edited').length

  return (
    <div className="review">
      <section className="glass panel" aria-label={say(lang, 'values')}>
        <div className="scroll">
          {GROUPS.map((group) => (
            <div key={group} className="group">
              <h2><Icon name={group} />{say(lang, group)}</h2>
              <ul>
                {fields.filter((f) => f.group === group).map((f) => {
                  const v = values.find((x) => x.id === f.id)!
                  const problem = v.reason && v.review !== 'edited' ? `r_${v.reason}` : ''
                  return (
                    <li key={f.id} className={`row ${v.review ?? ''}`} aria-current={active === f.id}>
                      {editing === f.id ? (
                        <Editor lang={lang} field={f} value={v} onCancel={() => setEditing(null)}
                          onSave={(value) => { change(f.id, { value, review: 'edited' }); setEditing(null) }} />
                      ) : (
                        <>
                          <button className="row-main" onClick={() => onActive(f.id)}>
                            <span className="row-name">{f[lang]}</span>
                            <span className="row-value">{show(f, v.value) || v.raw || '–'}</span>
                            <Mark lang={lang} value={v} />
                            {isWord(problem) && <span className="row-why">{say(lang, problem)}</span>}
                          </button>
                          <span className="row-do">
                            {v.value !== null && (
                              <>
                                <button className="tick" title={say(lang, 'accept')} aria-label={`${say(lang, 'accept')}: ${f[lang]}`} aria-pressed={v.review === 'accepted' || v.review === 'edited'}
                                  onClick={() => change(f.id, { review: v.review === 'accepted' ? undefined : 'accepted' })}><Icon name="review" /></button>
                                <button className="tick no" title={say(lang, 'reject')} aria-label={`${say(lang, 'reject')}: ${f[lang]}`} aria-pressed={v.review === 'rejected'}
                                  onClick={() => change(f.id, { review: v.review === 'rejected' ? undefined : 'rejected' })}><Icon name="close" /></button>
                              </>
                            )}
                            <button className="tick plain" title={say(lang, 'edit')} aria-label={`${say(lang, 'edit')}: ${f[lang]}`} onClick={() => { onActive(f.id); setEditing(f.id) }}><Icon name="pen" /></button>
                          </span>
                        </>
                      )}
                    </li>
                  )
                })}
              </ul>
            </div>
          ))}
        </div>
        <div className="foot">
          {waiting > 0 && <button className="btn" onClick={() => onChange(values.map((v) => (v.status === 'found' && !v.review ? { ...v, review: 'accepted' } : v)))}>{say(lang, 'accept_found')} ({waiting})</button>}
          <button className="btn solid" disabled={!ready} onClick={onExport}>{say(lang, 'to_export')}</button>
        </div>
      </section>
      <Suspense fallback={<section className="glass paper" />}><Page lang={lang} file={file} value={values.find((v) => v.id === active) ?? null} /></Suspense>
    </div>
  )
}

function Editor({ lang, field, value, onSave, onCancel }: { lang: Lang; field: FieldInfo; value: Value; onSave: (v: Value['value']) => void; onCancel: () => void }) {
  const start = Array.isArray(value.value) ? value.value : [value.value ?? '', '']
  const [a, setA] = useState(String(start[0])), [b, setB] = useState(String(start[1]))
  const number = field.kind === 'number' || field.kind === 'range'
  const input = (v: string, set: (x: string) => void, focus: boolean, label: string) => (
    <input className="field" required autoFocus={focus} aria-label={label} type={number ? 'number' : 'text'} step="any" value={v} maxLength={200} onChange={(e) => set(e.target.value)} />
  )
  return (
    <form className="editor" onKeyDown={(e) => e.key === 'Escape' && onCancel()} onSubmit={(e) => {
      e.preventDefault()
      onSave(field.kind === 'range' ? [Math.min(+a, +b), Math.max(+a, +b)] : number ? +a : a.trim())
    }}>
      <span className="row-name">{field[lang]}</span>
      <div className="editor-line">
        {field.kind === 'choice' ? (
          <select className="field" required autoFocus aria-label={field[lang]} value={a} onChange={(e) => setA(e.target.value)}>
            <option value="" disabled />{CHOICES[field.id].map((c) => <option key={c}>{c}</option>)}
          </select>
        ) : input(a, setA, true, field.kind === 'range' ? `${field[lang]}, min` : field[lang])}
        {field.kind === 'range' && <>–{input(b, setB, false, `${field[lang]}, max`)}</>}
        {field.unit && <span>{field.unit}</span>}
        <button className="btn small solid">{say(lang, 'save')}</button>
        <button type="button" className="btn small ghost" onClick={onCancel}>{say(lang, 'cancel')}</button>
      </div>
    </form>
  )
}
