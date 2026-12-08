export const BADGES = [
  { id: 'failte', name: 'Fáilte!', how: 'Finish the website tour', shape: 'door', color: '#6aa36f', icon: '👋' },
  { id: 'welcome', name: 'Welcome aboard', how: 'Create an account', shape: 'ticket', color: '#3f7a8c', icon: '🙌' },
  { id: 'first_match', name: 'Found my first match', how: 'Complete the questionnaire', shape: 'pin', color: '#c8553d', icon: '🎯' },
  { id: 'explorer', name: 'District explorer', how: 'Open 5 district profiles', shape: 'map', color: '#5b8f6a', icon: '🗺️' },
  { id: 'liffey', name: 'Crossed the Liffey', how: 'Look at a Northside and a Southside district', shape: 'bridge', color: '#4a6fa5', icon: '🌉' },
  { id: 'comparer', name: 'Smart comparer', how: 'Compare two areas side by side', shape: 'circles', color: '#8a6bb0', icon: '⚖️' },
  { id: 'journey', name: 'Journey planner', how: 'Plan a journey on the map', shape: 'sign', color: '#d08a2e', icon: '🚌' },
  { id: 'campus', name: 'Campus scout', how: "Open a university's website or area", shape: 'crest', color: '#2f5d50', icon: '🎓' },
  { id: 'multilingual', name: 'Multilingual', how: 'Use the site in another language', shape: 'bubble', color: '#2e8b8b', icon: '🌍' },
  { id: 'shortlister', name: 'Shortlister', how: 'Save 3 areas', shape: 'bookmark', color: '#b5487a', icon: '🔖' },
  { id: 'grand_so', name: 'Dubin champion', how: 'Earn every other badge', shape: 'rosette', color: '#b8962e', icon: '🏆' },
]

const KEY = 'fmd-badges'
const EXPLORER_TARGET = 5
const SAVES_TARGET = 3

function load() {
  try {
    const s = JSON.parse(localStorage.getItem(KEY)) || {}
    return { earned: s.earned || {}, districts: s.districts || [], sides: s.sides || [], saves: s.saves || 0 }
  } catch {
    return { earned: {}, districts: [], sides: [], saves: 0 }
  }
}

function store(s) {
  try { localStorage.setItem(KEY, JSON.stringify(s)) } catch { }
}

export function earnedBadges() {
  return load().earned
}

export function badgeProgress() {
  const s = load()
  return { districts: s.districts.length, districtsTarget: EXPLORER_TARGET, saves: s.saves, savesTarget: SAVES_TARGET }
}

export function earn(id, state = load()) {
  if (state.earned[id] || !BADGES.some((b) => b.id === id)) { store(state); return }
  state.earned[id] = Date.now()
  store(state)
  window.dispatchEvent(new CustomEvent('fmd-badge', { detail: id }))
  const rest = BADGES.filter((b) => b.id !== 'grand_so')
  if (id !== 'grand_so' && rest.every((b) => state.earned[b.id])) earn('grand_so', state)
}

export function seeDistrict(code, side) {
  if (!code) return
  const s = load()
  if (!s.districts.includes(code)) s.districts.push(code)
  if (side && !s.sides.includes(side)) s.sides.push(side)
  store(s)
  if (s.districts.length >= EXPLORER_TARGET) earn('explorer', s)
  if (s.sides.includes('Northside') && s.sides.includes('Southside')) earn('liffey', s)
}

export function countSave() {
  const s = load()
  s.saves += 1
  store(s)
  if (s.saves >= SAVES_TARGET) earn('shortlister', s)
}
