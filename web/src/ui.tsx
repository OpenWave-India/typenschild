// Small pieces used on several screens.
import type { ReactNode } from 'react'
import type { Group, Value } from './data'
import { type Lang, type Word, say } from './text'

const PATHS: Record<string, string> = {
  home: 'M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h6',
  review: 'M4 12l5 5L20 6',
  export: 'M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9',
  score: 'M5 20V11M12 20V4M19 20v-6',
  identity: 'M4 6h16v12H4zM8 10h8M8 14h5',
  sensing: 'M12 20v-8M8.5 9a5 5 0 017 0M5.5 6a9.2 9.2 0 0113 0',
  electrical: 'M13 3L5 14h6l-1 7 9-12h-6z',
  mechanical: 'M12 3l7.8 4.5v9L12 21l-7.8-4.5v-9zM12 8.5a3.5 3.5 0 100 7 3.5 3.5 0 000-7',
  close: 'M6 6l12 12M18 6L6 18',
  pen: 'M4 20l1-4L16 5l3 3L8 19z',
}
export const Icon = ({ name }: { name: string }) => <svg className="icon" viewBox="0 0 24 24" aria-hidden="true"><path d={PATHS[name]} /></svg>

const MARKS: Record<Value['status'] | 'edited', Word> = { found: 'found', check: 'check', unverified: 'unverified', missing: 'missing', edited: 'edited' }
export const Mark = ({ lang, value }: { lang: Lang; value: Value }) => {
  const key = value.review === 'edited' ? 'edited' : value.status
  return <span className={`mark ${key}`}>{say(lang, MARKS[key])}</span>
}

const SPOTS: [Group, number][] = [['sensing', -90], ['electrical', 0], ['mechanical', 90], ['identity', 180]]

/** Four arcs, one per group of values. An arc is as full as its share of values found in the PDF. */
export function Ring({ lang, share, open, onOpen, children }: {
  lang: Lang; share: Record<Group, number>; open: Group | null; onOpen: (g: Group) => void; children: ReactNode
}) {
  const r = 150, span = 72, length = (2 * Math.PI * r * span) / 360
  return (
    <div className="ring">
      <svg viewBox="0 0 400 400" aria-hidden="true">
        {SPOTS.map(([g, angle]) => (
          <g key={g} transform={`rotate(${angle - span / 2} 200 200)`}>
            <circle className="arc" cx="200" cy="200" r={r} strokeDasharray={`${length} 2000`} />
            <circle className="arc fill" cx="200" cy="200" r={r} strokeDasharray={`${length} 2000`}
              style={{ strokeDashoffset: length * (1 - share[g]), opacity: share[g] ? 1 : 0 }} />
          </g>
        ))}
      </svg>
      <div className="ring-text">{children}</div>
      {SPOTS.map(([g]) => (
        <button key={g} className={`spot ${g}`} aria-pressed={open === g} onClick={() => onOpen(g)}><Icon name={g} />{say(lang, g)}</button>
      ))}
    </div>
  )
}
