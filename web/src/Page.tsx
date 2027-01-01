import { useEffect, useRef, useState } from 'react'
import * as pdfjs from 'pdfjs-dist'
import worker from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import type { Value } from './data'
import { type Lang, say } from './text'

pdfjs.GlobalWorkerOptions.workerSrc = worker

/** One PDF page with the quoted place lit up. Turning to a value's page happens by itself. */
export default function Page({ lang, file, value }: { lang: Lang; file: Blob; value: Value | null }) {
  const canvas = useRef<HTMLCanvasElement>(null), frame = useRef<HTMLDivElement>(null), spot = useRef<HTMLDivElement>(null)
  const [doc, setDoc] = useState<pdfjs.PDFDocumentProxy | null>(null)
  const [number, setNumber] = useState(1), [size, setSize] = useState<[number, number] | null>(null), [width, setWidth] = useState(0)

  useEffect(() => {
    let task: pdfjs.PDFDocumentLoadingTask | undefined, gone = false
    file.arrayBuffer().then((data) => {
      if (gone) return
      task = pdfjs.getDocument({ data })
      task.promise.then((d) => { if (!gone) { setNumber(1); setDoc(d) } }, () => {})
    })
    return () => { gone = true; task?.destroy() }
  }, [file])
  useEffect(() => {
    const watch = new ResizeObserver(([e]) => setWidth(Math.round(e.contentRect.width)))
    watch.observe(frame.current!)
    return () => watch.disconnect()
  }, [])
  useEffect(() => { if (value?.page) setNumber(value.page) }, [value])

  useEffect(() => {
    if (!doc || !width) return
    let task: pdfjs.RenderTask | undefined, gone = false
    doc.getPage(Math.min(number, doc.numPages)).then((page) => {
      if (gone) return
      const plain = page.getViewport({ scale: 1 }), view = page.getViewport({ scale: (width / plain.width) * Math.min(devicePixelRatio, 2) })
      const c = canvas.current!
      c.width = view.width; c.height = view.height
      setSize([plain.width, plain.height])
      task = page.render({ canvas: c, viewport: view })
      task.promise.catch(() => {}) // cancelled because another page was asked for
    })
    return () => { gone = true; task?.cancel() }
  }, [doc, number, width])

  const box = value?.page === number ? value.box : null
  useEffect(() => {
    if (box && size) spot.current?.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  }, [box, size])
  const at = box && size && { left: `${((box[0] - 3) / size[0]) * 100}%`, top: `${((box[1] - 3) / size[1]) * 100}%`, width: `${((box[2] - box[0] + 6) / size[0]) * 100}%`, height: `${((box[3] - box[1] + 6) / size[1]) * 100}%` }

  return (
    <section className="glass paper" aria-label="PDF">
      <div className="paper-scroll" tabIndex={0}>
        <div className="paper-page" ref={frame} style={{ aspectRatio: size ? `${size[0]} / ${size[1]}` : '210 / 297' }}>
          <canvas ref={canvas} />
          {at && <div key={value!.id} ref={spot} className="spotlight" style={at} />}
        </div>
      </div>
      {doc && doc.numPages > 1 && (
        <div className="pager">
          {Array.from({ length: Math.min(doc.numPages, 12) }, (_, i) => (
            <button key={i} aria-label={`${say(lang, 'page')} ${i + 1}`} aria-current={number === i + 1} onClick={() => setNumber(i + 1)}>{i + 1}</button>
          ))}
        </div>
      )}
    </section>
  )
}
