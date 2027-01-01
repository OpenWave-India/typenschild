import { useEffect, useRef, useState } from 'react'
import type { Value, FieldInfo } from './data'
import { show } from './data'
import { type Lang, say } from './text'
import { mount, PART_OF, type Stage } from './sensor3d'

/** The 3D sensor. `active` is the value being looked at; its part lights up. */
export default function Sensor({ lang, active, fields, values }: { lang: Lang; active: string | null; fields: FieldInfo[]; values: Value[] }) {
  const host = useRef<HTMLDivElement>(null), tag = useRef<HTMLSpanElement>(null), stage = useRef<Stage>(null)
  const [apart, setApart] = useState(false), [broken, setBroken] = useState(false)

  useEffect(() => {
    try {
      stage.current = mount(host.current!, tag.current!, matchMedia('(prefers-reduced-motion: reduce)').matches)
    } catch {
      setBroken(true) // no WebGL: the rest of the app works without the model
    }
    return () => stage.current?.dispose()
  }, [])
  useEffect(() => stage.current?.apart(apart), [apart])
  useEffect(() => {
    stage.current?.light(active ? (PART_OF[active] ?? []) : [])
    const field = fields.find((f) => f.id === active), value = values.find((v) => v.id === active)?.value ?? null
    const what = active === 'sensing_distance' ? 'distance' : active === 'housing_length' ? 'length' : null
    stage.current?.measure(value === null ? null : what, field && value !== null ? show(field, value) : '')
  }, [active, fields, values])

  return (
    <div className="sensor">
      <div className="sensor-view" ref={host} />
      <span className="ruler" ref={tag} hidden />
      {!broken && <button className="btn small" aria-pressed={apart} onClick={() => setApart(!apart)}>{say(lang, apart ? 'assemble' : 'explode')}</button>}
    </div>
  )
}
