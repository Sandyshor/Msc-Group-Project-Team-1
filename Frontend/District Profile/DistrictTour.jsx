// "Take the tour" on the district page: a short walk through the page's own buttons and features, one at a time,
// with each one highlighted. page: what the page shows for that step ('start' panel, a 'district' overview, or its
// 'tabs'); spot: what gets highlighted; bottom: put the bar at the bottom of the map so it doesn't cover the spot.
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import './DistrictTour.css';

const STEPS = [
  { page: 'start', icon: '🔎', title: 'Search', spot: '.dp-start .map-search .ps',
    text: <>Type a <b>university, place, street or Eircode</b> (try “UCD” or “D01 E6C1”). It’s shown on the map, with its details in this panel.</> },
  { page: 'start', icon: '📍', title: 'Choose a district', spot: '.dp-start .dp-select',
    text: <>Pick any <b>Dublin district (D1–D24)</b> or County Dublin area to open its profile.</> },
  { page: 'start', icon: '👆', title: 'The map', spot: '.map-stage',
    text: <><b>Click a district</b> to open its profile, or <b>click any place</b> (a shop, café or bus stop) to see its photo, opening hours and reviews. Drag the <b>yellow person</b> onto a street for Street View.</> },
  { page: 'start', icon: '🛰️', title: 'Map style', spot: '.gm-mode', bottom: true,
    text: <>Switch the map between <b>Map</b>, <b>Satellite</b> and <b>Dark</b>.</> },
  { page: 'start', icon: '🧭', title: 'Explore', spot: '.gm-explore', bottom: true,
    text: <>Jump to a <b>university</b>, or show <b>supermarkets, cafés, gyms, pharmacies</b> and more on the map.</> },
  { page: 'start', icon: '☑️', title: 'Show on map', spot: '.dp-start .dp-checks',
    text: <>Tick <b>Luas, DART &amp; rail, Bus stops, Dublin Bikes, Safety</b> or <b>Housing</b> to add them to the map. Bus stops appear when you zoom in.</> },
  { page: 'start', icon: '🔑', title: 'Map key', spot: '.dp-legend',
    text: <>What the <b>pins and lines</b> on the map mean.</> },
  { page: 'start', icon: '🚌', title: 'Get directions', spot: '.dp-start .dp-dir',
    text: <>Choose <b>Bus &amp; Luas, Walk or Bike</b>, type a start (A) and destination (B), or use <b>your location</b> or a <b>suggested university</b>, then press <b>Show route</b>.</> },
  { page: 'start', icon: '⇄', title: 'Compare districts', spot: '.dp-start .compare-button',
    text: <>Put <b>two districts side by side</b>: rent, safety, amenities and distance to your campus.</> },
  { page: 'district', icon: '🏘️', title: 'A district’s overview', spot: '.dp-cards',
    text: <>When you pick a district you see its <b>rent, safety, transport and what’s nearby</b> at a glance. Press <b>More</b> on a card for the full details.</> },
  { page: 'tabs', icon: '🗂️', title: 'Full details', spot: '.pc .profile-tabs',
    text: <>The tabs: <b>Places, Journey, Rent, Amenities, Safety</b> and <b>Area</b>. <b>← overview</b> takes you back.</> },
  { page: 'district', icon: '➜', title: 'Directions and compare', spot: '.dp-acts-district',
    text: <>Get <b>directions to the district</b>, or <b>compare</b> it with another one.</> },
  { page: 'district', icon: '←', title: 'Back to all districts', spot: '.dp-top',
    text: <><b>← All districts</b> goes back to the start. You can also <b>switch district</b> or change <b>Show on map</b> here.</> },
];
const N = STEPS.length;

const GAP = 14; // space between the box and what it points at
const MARGIN = 10; // keep this far from the screen edges

// Where the box goes: below what it explains, else above, else beside it, else inside its top (e.g. the whole map)
function placeBox(target, box) {
  const vw = window.innerWidth, vh = window.innerHeight;
  const w = box.offsetWidth, h = box.offsetHeight;
  if (!target) return { top: vh - h - MARGIN, left: (vw - w) / 2, side: 'none' };
  const r = target.getBoundingClientRect();
  const clampX = (x) => Math.max(MARGIN, Math.min(x, vw - w - MARGIN));
  const clampY = (y) => Math.max(MARGIN, Math.min(y, vh - h - MARGIN));
  const alignX = clampX(r.left + Math.min(r.width, w) / 2 - w / 2 + (r.width > w ? 0 : 0));
  const arrowX = (left) => Math.max(18, Math.min(r.left + Math.min(r.width, 160) / 2 - left, w - 18));
  const big = r.height > vh * 0.6;
  const below = () => (r.bottom + GAP + h <= vh - MARGIN ? { top: r.bottom + GAP, left: clampX(r.left), side: 'below', arrow: arrowX(clampX(r.left)) } : null);
  const above = () => (r.top - GAP - h >= MARGIN ? { top: r.top - GAP - h, left: clampX(r.left), side: 'above', arrow: arrowX(clampX(r.left)) } : null);
  // things in the lower half of the screen get the box above them, the rest below
  const lower = r.top + r.height / 2 > vh / 2;
  const fit = !big && (lower ? above() || below() : below() || above());
  if (fit) return fit;
  if (r.left - GAP - w >= MARGIN) return { top: clampY(r.top + 20), left: r.left - GAP - w, side: 'left', arrow: 24 };
  if (r.right + GAP + w <= vw - MARGIN) return { top: clampY(r.top + 20), left: r.right + GAP, side: 'right', arrow: 24 };
  // no room around it (e.g. a phone): at the bottom of the screen
  return { top: vh - h - MARGIN, left: clampX((vw - w) / 2), side: 'inside' };
}

export default function DistrictTour({ onStep, onEnd }) {
  const [step, setStep] = useState(0);
  const [pos, setPos] = useState(null);
  const boxRef = useRef(null);
  const spotRef = useRef(null);
  const s = STEPS[step];

  // show the right view, highlight the step's part, bring it into view, then put the box beside it
  useEffect(() => {
    onStep?.(s.page);
    setPos(null);
    const smooth = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth';
    let spot = null;
    const timer = setTimeout(() => {
      spot = document.querySelector(s.spot);
      spotRef.current = spot;
      if (spot) {
        spot.classList.add('dt-spot');
        const r = spot.getBoundingClientRect();
        const onScreen = r.top >= 8 && r.bottom <= window.innerHeight - 8;
        if (!onScreen) spot.scrollIntoView({ block: r.height > window.innerHeight * 0.6 ? 'start' : 'nearest', behavior: smooth });
      }
      if (boxRef.current) setPos(placeBox(spot, boxRef.current));
    }, 280);
    return () => { clearTimeout(timer); spot?.classList.remove('dt-spot'); spotRef.current = null; };
  }, [step]); // eslint-disable-line react-hooks/exhaustive-deps

  // keep the box next to its part while the page or the panel scrolls, or the window changes size
  useLayoutEffect(() => {
    let frame = 0;
    const update = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => { if (boxRef.current && spotRef.current) setPos(placeBox(spotRef.current, boxRef.current)); });
    };
    window.addEventListener('scroll', update, true);
    window.addEventListener('resize', update);
    const settle = setInterval(update, 400); // smooth scrolling and the map moving
    return () => { window.removeEventListener('scroll', update, true); window.removeEventListener('resize', update); clearInterval(settle); cancelAnimationFrame(frame); };
  }, []);

  useEffect(() => {
    const onKey = (e) => {
      if (e.target.closest?.('input, textarea, select')) return;
      if (e.key === 'ArrowRight') setStep((v) => Math.min(v + 1, N - 1));
      else if (e.key === 'ArrowLeft') setStep((v) => Math.max(v - 1, 0));
      else if (e.key === 'Escape') onEnd();
      else return;
      e.preventDefault();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onEnd]);

  const lastStep = step === N - 1;
  return createPortal(
    <aside ref={boxRef} key={step} className={`dt-pop is-${pos?.side || 'none'}${pos ? ' is-shown' : ''}`} role="dialog" aria-label={`Page tour: ${s.title}`} aria-live="polite"
      style={{ top: pos?.top ?? -9999, left: pos?.left ?? -9999, '--arrow': `${pos?.arrow ?? 24}px`, visibility: pos ? 'visible' : 'hidden' }}>
      <div className="dt-row" key={step}>
        <span className="dt-badge is-feature" aria-hidden="true">{s.icon}</span>
        <div className="dt-copy">
          <span className="dt-label"><b className="is-feature">{s.title}</b> · {step + 1} of {N}</span>
          <p>{s.text}</p>
        </div>
      </div>
      <div className="dt-actions">
        <button type="button" className="dt-icon" onClick={() => setStep((v) => Math.max(v - 1, 0))} disabled={step === 0} aria-label="Previous">‹</button>
        <button type="button" className="dt-next" onClick={() => (lastStep ? onEnd() : setStep((v) => v + 1))}>
          {lastStep ? 'Finish' : 'Next'} <span aria-hidden="true">›</span>
        </button>
        {!lastStep && <button type="button" className="dt-skip" onClick={onEnd}>Skip tour</button>}
      </div>
      <div className="dt-progress" aria-hidden="true"><span style={{ width: `${((step + 1) / N) * 100}%` }} /></div>
    </aside>,
    document.body,
  );
}
