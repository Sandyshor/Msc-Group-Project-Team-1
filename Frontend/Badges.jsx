import { useEffect, useState } from 'react'
import { BADGES, earnedBadges, badgeProgress } from './badgeStore'
import './Badges.css'

const SHAPES = {
  door: { d: 'M24 112 V52 A36 36 0 0 1 96 52 V112 Z', iconY: 76 },
  ticket: { d: 'M10 32 H110 V50 A10 10 0 0 0 110 70 V88 H10 V70 A10 10 0 0 0 10 50 Z', iconY: 66 },
  pin: { d: 'M60 112 C40 86 20 70 20 48 A40 40 0 0 1 100 48 C100 70 80 86 60 112 Z', iconY: 56 },
  map: { d: 'M10 26 L42 16 L78 26 L110 16 V96 L78 106 L42 96 L10 106 Z', iconY: 68 },
  bridge: { d: 'M4 44 Q60 18 116 44 V108 H98 A38 38 0 0 0 22 108 H4 Z', iconY: 61, r: 20 },
  circles: { d: 'M44 60 m-36 0 a36 36 0 1 0 72 0 a36 36 0 1 0 -72 0 M76 60 m-36 0 a36 36 0 1 0 72 0 a36 36 0 1 0 -72 0', iconY: 68 },
  sign: { d: 'M60 6 L114 60 L60 114 L6 60 Z', iconY: 68 },
  crest: { d: 'M60 6 L108 20 V62 C108 92 84 106 60 114 C36 106 12 92 12 62 V20 Z', iconY: 68 },
  bubble: { d: 'M16 18 H104 A10 10 0 0 1 114 28 V78 A10 10 0 0 1 104 88 H52 L30 108 V88 H16 A10 10 0 0 1 6 78 V28 A10 10 0 0 1 16 18 Z', iconY: 60 },
  bookmark: { d: 'M28 6 H92 V114 L60 90 L28 114 Z', iconY: 52 },
  rosette: { d: 'M60 6 L72 34 L102 30 L88 58 L110 80 L80 84 L72 114 L60 92 L48 114 L40 84 L10 80 L32 58 L18 30 L48 34 Z', iconY: 68 },
}

export function BadgeIcon({ badge, locked = false, size = 76 }) {
  const shape = SHAPES[badge.shape]
  return (
    <svg className={`badge-icon${locked ? ' is-locked' : ''}`} viewBox="0 0 120 120" width={size} height={size} aria-hidden="true">
      <path d={shape.d} fill={badge.color} stroke="#fff" strokeWidth="5" strokeLinejoin="round" />
      <circle cx="60" cy={shape.iconY - 10} r={shape.r || 24} fill="#fff" />
      <text x="60" y={shape.iconY} textAnchor="middle" fontSize="28">{badge.icon}</text>
    </svg>
  )
}

function useEarned() {
  const [earned, setEarned] = useState(earnedBadges)
  useEffect(() => {
    const update = () => setEarned(earnedBadges())
    window.addEventListener('fmd-badge', update)
    return () => window.removeEventListener('fmd-badge', update)
  }, [])
  return earned
}

export function MenuBadgeCard({ onOpen }) {
  const earned = useEarned()
  const got = BADGES.filter((b) => earned[b.id]).sort((a, b) => earned[b.id] - earned[a.id]) // newest first
  const shown = got.slice(0, 5)
  return (
    <button type="button" role="menuitem" className="menu-badges" onClick={onOpen}>
      <span className="menu-badges-top">
        <b>🏅 My badges</b>
        <span><b>{got.length}</b> / {BADGES.length}</span>
      </span>
      <span className="menu-badges-row">
        {shown.length ? shown.map((b) => <BadgeIcon key={b.id} badge={b} size={36} />) : <small>None yet. Take the tour to earn your first!</small>}
        {got.length > shown.length && <small>+{got.length - shown.length}</small>}
      </span>
      <span className="badges-bar"><i style={{ width: `${(got.length / BADGES.length) * 100}%` }} /></span>
      <span className="menu-badges-link">See all badges →</span>
    </button>
  )
}

function lockedHint(badge, progress) {
  if (badge.id === 'explorer') return `${badge.how} (${progress.districts} of ${progress.districtsTarget} so far)`
  if (badge.id === 'shortlister') return `${badge.how} (${progress.saves} of ${progress.savesTarget} so far)`
  return badge.how
}

export function BadgesWindow({ onClose }) {
  const earned = useEarned()
  const progress = badgeProgress()
  const count = BADGES.filter((b) => earned[b.id]).length
  const next = BADGES.find((b) => !earned[b.id] && b.id !== 'grand_so')

  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="badges-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose() }}>
      <section className="badges-window" role="dialog" aria-modal="true" aria-labelledby="badges-title">
        <div className="badges-head">
          <div>
            <p className="badges-kicker">My badges</p>
            <h2 id="badges-title">You’ve earned {count} of {BADGES.length}</h2>
          </div>
          <button type="button" className="badges-close" aria-label="Close" onClick={onClose}>✕</button>
        </div>
        <span className="badges-bar badges-bar-big"><i style={{ width: `${(count / BADGES.length) * 100}%` }} /></span>
        {next && <p className="badges-next">Next up: <b>{next.name}</b>: {lockedHint(next, progress).toLowerCase()}</p>}
        <ul className="badges-grid">
          {BADGES.map((b) => {
            const has = Boolean(earned[b.id])
            return (
              <li key={b.id} className={has ? '' : 'is-locked'}>
                <BadgeIcon badge={b} locked={!has} />
                <b>{b.name}</b>
                <small>{has ? b.how : `🔒 ${lockedHint(b, progress)}`}</small>
              </li>
            )
          })}
        </ul>
      </section>
    </div>
  )
}

export function BadgeToast() {
  const [queue, setQueue] = useState([])
  useEffect(() => {
    const add = (e) => setQueue((q) => [...q, e.detail])
    window.addEventListener('fmd-badge', add)
    return () => window.removeEventListener('fmd-badge', add)
  }, [])
  useEffect(() => {
    if (!queue.length) return undefined
    const t = setTimeout(() => setQueue((q) => q.slice(1)), 5000)
    return () => clearTimeout(t)
  }, [queue])

  const badge = BADGES.find((b) => b.id === queue[0])
  if (!badge) return null
  return (
    <div className="badge-toast" role="status" key={badge.id}>
      <BadgeIcon badge={badge} size={54} />
      <div>
        <p className="badge-toast-kicker">Badge earned</p>
        <b>{badge.name}</b>
        <small>{badge.how}</small>
      </div>
      <button type="button" aria-label="Close" onClick={() => setQueue((q) => q.slice(1))}>×</button>
    </div>
  )
}
