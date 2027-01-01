import { useEffect, useState } from 'react'
import type { FieldInfo } from './data'
import { say, type Lang } from './text'

type Count = { right: number; wrong: number; missed: number; invented: number; absent: number }
type Run = { engine: string; sheets: number; total: Count; fields: Record<string, Count>; seconds: number }
const PARTS = ['right', 'wrong', 'missed', 'invented'] as const

export default function Score({ lang, fields }: { lang: Lang; fields: FieldInfo[] }) {
  const [runs, setRuns] = useState<Run[] | null>(null), [pick, setPick] = useState(0)
  useEffect(() => { fetch('/benchmark.json').then((r) => (r.ok ? r.json() : [])).then(setRuns, () => setRuns([])) }, [])
  if (!runs) return null
  if (!runs.length) return <p className="glass panel">{say(lang, 'score_none')}</p>
  const run = runs[pick] ?? runs[0]
  const stated = (c: Count) => c.right + c.wrong + c.missed
  return (
    <div className="score">
      <section className="glass panel lit-side">
        <p className="dim">{say(lang, 'score_note')}</p>
        <table>
          <thead><tr><th>{say(lang, 'reader')}</th>{PARTS.map((p) => <th key={p}>{say(lang, p)}</th>)}</tr></thead>
          <tbody>{runs.map((r, i) => (
            <tr key={r.engine} aria-selected={i === pick}>
              <th><button onClick={() => setPick(i)}>{r.engine === 'rules' ? say(lang, 'rules') : r.engine}</button></th>
              <td><b>{((100 * r.total.right) / stated(r.total)).toFixed(0)}%</b> {r.total.right}/{stated(r.total)}</td>
              <td>{r.total.wrong}</td><td>{r.total.missed}</td><td>{r.total.invented}</td>
            </tr>))}
          </tbody>
        </table>
        <p className="dim">{run.sheets} {say(lang, 'sheets')}. {say(lang, 'labels_note')}</p>
      </section>
      <section className="glass panel">
        <div className="scroll"><table className="by-field">
          <tbody>{fields.map((f) => {
            const c = run.fields[f.id], n = stated(c)
            return <tr key={f.id}><th>{f[lang]}</th><td className="bar"><i style={{ width: `${n ? (100 * c.right) / n : 0}%` }} /></td><td>{c.right}/{n}</td></tr>
          })}</tbody>
        </table></div>
      </section>
    </div>
  )
}
