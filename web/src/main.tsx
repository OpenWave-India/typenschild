import '@fontsource-variable/archivo/index.css'
import './style.css'
import { lazy, StrictMode, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { getInfo, GROUPS, Problem, readSheet, show, type Event, type Group, type Info, type Sheet, type Value } from './data'
import Embers from './Embers'
import Export from './Export'
import Review from './Review'
import Score from './Score'
import { isWord, say, type Lang } from './text'
import { Icon, Mark, Ring } from './ui'

const Sensor = lazy(() => import('./Sensor'))
const VIEWS = ['home', 'review', 'export', 'score'] as const
type View = (typeof VIEWS)[number]

function App() {
  const [lang, setLang] = useState<Lang>(() => (localStorage.lang ?? navigator.language).startsWith('de') ? 'de' : 'en')
  const [view, setView] = useState<View>('home')
  const [info, setInfo] = useState<Info | null>(null), [engine, setEngine] = useState('rules')
  const [file, setFile] = useState<Blob | null>(null), [sheet, setSheet] = useState<Sheet | null>(null)
  const [values, setValues] = useState<Value[]>([]), [cut, setCut] = useState(false)
  const [busy, setBusy] = useState<'reading' | 'thinking' | null>(null), [problem, setProblem] = useState('')
  const [active, setActive] = useState<string | null>(null), [group, setGroup] = useState<Group | null>(null), [over, setOver] = useState(false)
  const picker = useRef<HTMLInputElement>(null), run = useRef(0)

  useEffect(() => { document.documentElement.lang = localStorage.lang = lang }, [lang])
  useEffect(() => {
    getInfo().then((i) => {
      setInfo(i)
      if (i.models?.length) setEngine(i.models.includes(i.default_model) ? i.default_model : i.models[0])
    }, () => setProblem('offline'))
  }, [])

  const open = useCallback(async (pdf: Blob, name: string, feed: (on: (e: Event) => void) => Promise<void>) => {
    const mine = ++run.current // a newer file makes an older answer worthless
    setProblem(''); setValues([]); setSheet(null); setActive(null); setCut(false); setFile(pdf); setBusy('reading'); setGroup(null)
    try {
      await feed((e) => {
        if (mine !== run.current) return
        if (e.event === 'document') { setSheet({ ...e, name }); setBusy('thinking') }
        if (e.event === 'value') { setValues((v) => [...v, e.value]); setActive(e.value.id) }
        if (e.event === 'done') { setValues(e.values); setCut(e.cut); setActive(null) }
        if (e.event === 'error') throw new Problem(e.error)
      })
    } catch (e) {
      if (mine === run.current) { setProblem((e as Problem).code ?? 'offline'); setValues([]); setFile(null) }
    }
    if (mine === run.current) setBusy(null)
  }, [])
  const openFile = (f?: File) => f && open(f, f.name, (on) => readSheet(f, f.name, engine, on))
  const openSample = async () => {
    const [pdf, events] = await Promise.all([fetch('/sample.pdf').then((r) => r.blob()), fetch('/sample.json').then((r) => r.json() as Promise<Event[]>)])
    open(pdf, 'sample.pdf', async (on) => events.forEach(on))
  }

  const fields = info?.fields ?? []
  const done = !busy && sheet !== null && values.length > 0
  const good = (v: Value) => v.status === 'found' || v.review === 'edited'
  const share = Object.fromEntries(GROUPS.map((g) => {
    const ids = fields.filter((f) => f.group === g).map((f) => f.id)
    return [g, ids.length ? values.filter((v) => ids.includes(v.id) && good(v)).length / ids.length : 0]
  })) as Record<Group, number>
  const problemKey = `e_${problem}`
  const shown = group ? fields.filter((f) => f.group === group && values.some((v) => v.id === f.id)) : fields.filter((f) => values.some((v) => v.id === f.id))

  return (
    <div className="app" data-view={view}
      onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={(e) => { if (!e.relatedTarget) setOver(false) }}
      onDrop={(e) => { e.preventDefault(); setOver(false); setView('home'); openFile(e.dataTransfer.files[0]) }}>
      <div className="scene" aria-hidden="true"><div className="photo" /><div className="glow" /><div className="shade" /></div>
      <Embers rest={busy === 'thinking' || view !== 'home'} />

      <nav className="rail glass" aria-label="Typenschild">
        {VIEWS.map((v) => <button key={v} aria-current={view === v ? 'page' : undefined} onClick={() => setView(v)}><Icon name={v} />{say(lang, `nav_${v}`)}</button>)}
        <button className="lang" onClick={() => setLang(lang === 'en' ? 'de' : 'en')} lang={lang === 'en' ? 'de' : 'en'}><b>{lang === 'en' ? 'DE' : 'EN'}</b>{lang === 'en' ? 'Deutsch' : 'English'}</button>
      </nav>

      <main>
        <header>
          <p>{view === 'home' ? say(lang, 'eyebrow') : sheet ? sheet.name : 'Typenschild'}</p>
          <h1>{say(lang, view === 'home' ? 'title' : view === 'review' ? 'to_review' : view === 'export' ? 'export_title' : 'score_title')}</h1>
        </header>

        {view === 'home' && (
          <div className="home">
            <div className="intake">
              <div className={`pill glass ${over ? 'over' : ''}`}>
                <span className="pill-text" role="status">{busy ? say(lang, busy) : sheet && file ? sheet.name : say(lang, 'drop')}{busy && <i className="scan" />}</span>
                {info?.models?.length ? (
                  <select aria-label={say(lang, 'engine')} value={engine} disabled={!!busy} onChange={(e) => setEngine(e.target.value)}>
                    {info.models.map((m) => <option key={m}>{m}</option>)}<option value="rules">{say(lang, 'rules')}</option>
                  </select>) : null}
                <button className="btn add" disabled={!!busy || !info} onClick={() => picker.current!.click()}>{say(lang, 'choose')}</button>
                <input ref={picker} type="file" accept="application/pdf" hidden onChange={(e) => { openFile(e.target.files?.[0]); e.target.value = '' }} />
              </div>
              <p className="under">
                <button className="example" disabled={!!busy} onClick={openSample}>{say(lang, 'sample')}</button>
                <span>{say(lang, sheet?.name === 'sample.pdf' ? 'sample_note' : info && !info.models?.length ? 'no_models' : 'local')}</span>
              </p>
              {problem && <p className="alert" role="alert">{say(lang, isWord(problemKey) ? problemKey : 'e_offline')}</p>}
              {sheet && sheet.hidden_chars > 0 && <p className="notice">{sheet.hidden_chars} {say(lang, 'hidden')}</p>}
              {sheet && sheet.orders.length > 0 && <div className="alert">{say(lang, 'orders')}{sheet.orders.slice(0, 3).map((o) => <q key={o}>{o}</q>)}</div>}
              {cut && <p className="notice">{say(lang, 'cut')}</p>}
              {sheet && sheet.total_pages > 12 && <p className="notice">{say(lang, 'cut_pages')}</p>}
            </div>

            <div className="centre">
              <Ring lang={lang} share={share} open={group} onOpen={(g) => setGroup(group === g ? null : g)}>
                {values.length ? <><b>{values.filter(good).length}<i>/{fields.length}</i></b><span>{say(lang, 'ring_found')}</span></> : <span>{say(lang, 'ring_empty')}</span>}
              </Ring>
              {values.length > 0 && (
                <section className="glass panel live" aria-label={say(lang, 'values')}>
                  <ul className="scroll" onPointerLeave={() => !busy && setActive(null)}>
                    {shown.map((f) => {
                      const v = values.find((x) => x.id === f.id)!
                      return (
                        <li key={f.id}><button className={active === f.id ? 'on' : ''} onPointerEnter={() => !busy && setActive(f.id)} onFocus={() => !busy && setActive(f.id)} onClick={() => { if (done) { setActive(f.id); setView('review') } }}>
                          <span className="row-name">{f[lang]}</span><span className="row-value">{show(f, v.value) || '–'}</span><Mark lang={lang} value={v} />
                        </button></li>)
                    })}
                  </ul>
                  {done && <button className="btn solid" onClick={() => setView('review')}>{say(lang, 'to_review')}</button>}
                </section>
              )}
            </div>

            <section className="stage glass" aria-label={say(lang, 'sensor')}>
              <h2>{say(lang, 'sensor')}</h2>
              <p>{say(lang, 'sensor_hint')}</p>
              <Suspense fallback={null}><Sensor lang={lang} active={active} fields={fields} values={values} /></Suspense>
            </section>
          </div>
        )}
        {(view === 'review' || view === 'export') && !done && (
          <section className="glass panel nothing"><p>{say(lang, 'open_first')}</p><button className="btn solid" onClick={() => setView('home')}>{say(lang, 'nav_home')}</button></section>
        )}
        {view === 'review' && done && <Review lang={lang} fields={fields} values={values} file={file!} active={active} onActive={setActive} onChange={setValues} onExport={() => setView('export')} />}
        {view === 'export' && done && <Export lang={lang} sheet={sheet!} values={values} />}
        {view === 'score' && <Score lang={lang} fields={fields} />}
        <footer>{say(lang, 'photo')}: Jeferson Argueta, Unsplash</footer>
      </main>
    </div>
  )
}

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)
