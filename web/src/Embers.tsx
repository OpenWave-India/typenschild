import { useEffect, useRef } from 'react'

/** Sparks over the lava. Off for people who ask for less motion, and while the model needs the graphics card. */
export default function Embers({ rest }: { rest: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const c = canvas.current!, x = c.getContext('2d')!
    if (rest || matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const spark = () => ({ x: 0.5 + Math.random() * 0.14, y: 0.5 + Math.random() * 0.1, vx: (Math.random() - 0.5) * 0.03, vy: -0.02 - Math.random() * 0.05, life: Math.random(), size: 0.6 + Math.random() * 1.3 })
    const sparks = Array.from({ length: 26 }, spark)
    let frame = 0, last = performance.now()
    const size = () => { c.width = innerWidth; c.height = innerHeight }
    const draw = (now: number) => {
      const dt = Math.min(0.05, (now - last) / 1000)
      last = now
      x.clearRect(0, 0, c.width, c.height)
      for (const s of sparks) {
        s.life -= dt * 0.22
        if (s.life <= 0) Object.assign(s, spark(), { life: 1 })
        s.x += (s.vx + Math.sin(now / 900 + s.size * 9) * 0.006) * dt
        s.y += s.vy * dt
        x.globalAlpha = Math.sin(Math.min(1, s.life) * Math.PI) * 0.8
        x.fillStyle = s.size > 1.4 ? '#ffd9a0' : '#ff7a2f'
        x.beginPath()
        x.arc(s.x * c.width, s.y * c.height, s.size, 0, 7)
        x.fill()
      }
      frame = requestAnimationFrame(draw)
    }
    size()
    addEventListener('resize', size)
    frame = requestAnimationFrame(draw)
    return () => { cancelAnimationFrame(frame); removeEventListener('resize', size); x.clearRect(0, 0, c.width, c.height) }
  }, [rest])
  return <canvas ref={canvas} className="embers" aria-hidden="true" />
}
