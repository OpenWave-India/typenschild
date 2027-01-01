import { useState } from 'react'
import { buildShell, Problem, type ExportResult, type Sheet, type Value } from './data'
import { isWord, say, type Lang } from './text'

const EXTRA = ['postal_code', 'city', 'country', 'product_uri'] as const

function download(name: string, data: BlobPart, type: string) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([data], { type }))
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}

export default function Export({ lang, sheet, values }: { lang: Lang; sheet: Sheet; values: Value[] }) {
  const [extra, setExtra] = useState<Record<string, string>>({}), [busy, setBusy] = useState(false)
  const [result, setResult] = useState<ExportResult | null>(null), [problem, setProblem] = useState('')
  const country = extra.country ?? ''
  const countryInvalid = country !== '' && !/^[A-Z]{2}$/.test(country)
  const ready = values.filter((v) => v.review === 'accepted' || v.review === 'edited').length
  const name = String(values.find((v) => v.id === 'type_code')?.value ?? 'sensor').replace(/[^\w.-]+/g, '_')

  const build = async () => {
    setBusy(true); setProblem(''); setResult(null)
    try {
      setResult(await buildShell(values, { name: sheet.name.slice(0, 200), sha256: sheet.sha256 }, extra))
    } catch (e) {
      const key = `e_${(e as Problem).code}`
      setProblem(`${say(lang, isWord(key) ? key : 'e_offline')} ${(e as Problem).detail ?? ''}`)
    }
    setBusy(false)
  }
  return (
    <div className="export">
      <section className="glass panel lit-side">
        <p className="big-number">{ready}<small>{say(lang, 'accepted_count')}</small></p>
        <p className="dim">{say(lang, 'export_note')}</p>
        <form onSubmit={(e) => { e.preventDefault(); build() }}>
          <h2>{say(lang, 'extra')}</h2>
          <p className="dim">{say(lang, 'extra_note')}</p>
          <div className="fields">
            {EXTRA.map((k) => (
              <label key={k} className={k}>{say(lang, k)}
                <input className="field" value={extra[k] ?? ''} type={k === 'product_uri' ? 'url' : 'text'} maxLength={k === 'country' ? 2 : 200}
                  pattern={k === 'country' ? '[A-Za-z]{2}' : undefined}
                  aria-invalid={k === 'country' && countryInvalid ? true : undefined}
                  title={k === 'country' && countryInvalid ? say(lang, 'country_invalid') : undefined}
                  onChange={(e) => setExtra({ ...extra, [k]: k === 'country' ? e.target.value.toUpperCase() : e.target.value })} />
              </label>
            ))}
          </div>
          <button className="btn solid wide" disabled={busy || !ready}>{say(lang, busy ? 'building' : 'build')}</button>
        </form>
        {problem && <p className="alert" role="alert">{problem}</p>}
      </section>
      {result && (
        <section className="glass panel arrive" aria-live="polite">
          <ul className="checks">
            {result.checks.map((c) => (
              <li key={c.tool} className={c.ok ? 'ok' : 'bad'}><b>{c.tool}</b><span>{say(lang, c.ok ? 'passed' : 'failed')}</span>{!c.ok && <pre>{c.detail}</pre>}</li>
            ))}
          </ul>
          <h2>{say(lang, result.missing.length ? 'gaps' : 'complete')}</h2>
          <ul className="gaps">{result.missing.map((m) => <li key={m}>{m.split('/').join(' / ')}</li>)}</ul>
          <div className="foot">
            <button className="btn solid" onClick={() => download(`${name}.aasx`, Uint8Array.from(atob(result.aasx), (c) => c.charCodeAt(0)), 'application/asset-administration-shell-package')}>{name}.aasx</button>
            <button className="btn" onClick={() => download(`${name}.json`, result.json, 'application/json')}>JSON</button>
          </div>
          <p className="dim">{say(lang, 'no_promise')}</p>
        </section>
      )}
    </div>
  )
}
