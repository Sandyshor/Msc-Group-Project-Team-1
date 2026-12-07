// The district page's right-hand panel before a district is picked (search, choose a district, what to show on the
// map, directions, compare and tour), the "Show on map" tick boxes it shares with the district view, and the small
// legend in the corner of the map.
import { useEffect, useRef, useState } from 'react';
import PlaceSearch from './PlaceSearch';
import { universities as campusList } from './cityPlaces';
import { COUNTY_AREAS, DUBLIN_DISTRICTS } from './mapShared';
import './DistrictPanels.css';

// The layers a visitor can switch on: [key, label, icon]
export const LAYERS = [
  ['luas', 'Luas', '🚋'], ['rail', 'DART & rail', '🚆'],
  ['bus', 'Bus stops', '🚌'], ['bikes', 'Dublin Bikes', '🚲'],
  ['safety', 'Safety', '🛡️'], ['housing', 'Housing', '🏠'],
];

export function LayerChecks({ layers, onToggle }) {
  return (
    <div className="dp-checks" role="group" aria-label="Show on map">
      {LAYERS.map(([k, label, icon]) => (
        <label key={k} className="dp-check">
          <input type="checkbox" checked={Boolean(layers[k])} onChange={() => onToggle(k)} />
          <span className="dp-box" aria-hidden="true" />
          <span className="dp-check-icon" aria-hidden="true">{icon}</span>
          {label}
        </label>
      ))}
    </div>
  );
}

// "Show on map ▾" for the district view: the same tick boxes in a small menu
export function LayersMenu({ layers, onToggle }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const onDown = (e) => { if (!ref.current?.contains(e.target)) setOpen(false); };
    const onKey = (e) => { if (e.key === 'Escape') setOpen(false); };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('mousedown', onDown); document.removeEventListener('keydown', onKey); };
  }, [open]);
  const on = LAYERS.filter(([k]) => layers[k] && k !== 'housing').length;
  return (
    <div className="dp-layers" ref={ref}>
      <button type="button" className="dp-layers-btn" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        🗺️ Show on map{on > 0 && <span className="dp-layers-count">{on}</span>} <span aria-hidden="true">▾</span>
      </button>
      {open && <div className="dp-layers-menu"><LayerChecks layers={layers} onToggle={onToggle} /></div>}
    </div>
  );
}

export function DistrictSelect({ data, value, onChange, placeholder = 'Or choose a district', className = '' }) {
  const hasCounty = COUNTY_AREAS.some((c) => data.profiles[c]);
  return (
    <select className={`dp-select ${className}`} aria-label="Choose a district" value={value || ''} onChange={(e) => onChange(e.target.value || null)}>
      <option value="">{placeholder}</option>
      <optgroup label="Dublin districts">
        {DUBLIN_DISTRICTS.filter((c) => data.profiles[c]).map((c) => <option key={c} value={c}>{c} · {data.profiles[c].name}</option>)}
      </optgroup>
      {hasCounty && (
        <optgroup label="County Dublin">
          {COUNTY_AREAS.filter((c) => data.profiles[c]).map((c) => <option key={c} value={c}>{c} · {data.profiles[c].name}</option>)}
        </optgroup>
      )}
    </select>
  );
}

// Suggested destinations under B: the main campuses (any place can still be typed)
const SUGGESTED = [['tcd', 'Trinity'], ['ucd', 'UCD'], ['dcu', 'DCU'], ['tu-grangegorman', 'TU Dublin'], ['maynooth', 'Maynooth']]
  .map(([id, short]) => [short, campusList.find((c) => c.id === id)]).filter(([, c]) => c)
  .map(([short, c]) => [short, { lat: c.coordinates[0], lng: c.coordinates[1], label: c.name }]);

const MODES = [['transit', '🚌', 'Bus & Luas'], ['walk', '🚶', 'Walk'], ['bike', '🚲', 'Bike']];
const pointLabel = (p) => p?.label || (p ? `${p.lat.toFixed(4)}, ${p.lng.toFixed(4)}` : '');

function DirectionsBox({ trip, setTrip, onShowRoute }) {
  const set = (patch) => setTrip((t) => ({ ...t, ...patch }));
  const [locating, setLocating] = useState(false);
  const [locError, setLocError] = useState('');
  const useMyLocation = () => {
    setLocError('');
    if (!navigator.geolocation) { setLocError('Your browser cannot share your location. Type your start instead.'); return; }
    setLocating(true);
    navigator.geolocation.getCurrentPosition((pos) => {
      setLocating(false);
      const { latitude: lat, longitude: lng } = pos.coords;
      if (lat < 53.1 || lat > 53.65 || lng < -6.65 || lng > -5.95) { setLocError('You seem to be outside Dublin. Type your start instead.'); return; }
      set({ from: { lat, lng, label: 'Your location' } });
    }, () => { setLocating(false); setLocError('Location is blocked or unavailable. Allow it for this site, or type your start.'); }, { enableHighAccuracy: true, timeout: 10000 });
  };
  const ready = trip.from && trip.to;
  return (
    <div className="dp-dir">
      <div className="dp-modes" role="radiogroup" aria-label="Travel mode">
        {MODES.map(([v, icon, label]) => (
          <button type="button" key={v} role="radio" aria-checked={trip.mode === v} onClick={() => set({ mode: v })}>
            <span aria-hidden="true">{icon}</span> {label}
          </button>
        ))}
      </div>
      <div className={`dp-dir-row${trip.from ? '' : ' has-loc'}`}>
        <PlaceSearch className="is-a dp-dir-field" badge="A" label="Start point" placeholder="From: a place, street or Eircode"
          value={trip.from ? pointLabel(trip.from) : ''}
          onPick={(p) => set({ from: { lat: p.lat, lng: p.lng, label: p.label } })}
          onClear={() => set({ from: null, status: 'idle', itineraries: [] })} />
        {!trip.from && (
          <button type="button" className="dp-loc" onClick={useMyLocation} disabled={locating}>{locating ? 'Finding you…' : '◎ Use my location'}</button>
        )}
      </div>
      {locError && <p className="dp-loc-error" role="alert">{locError}</p>}
      <PlaceSearch className="is-b dp-dir-field" badge="B" label="Destination" placeholder="To: a place, street, university or Eircode"
        value={trip.to ? pointLabel(trip.to) : ''}
        onPick={(p) => set({ to: { lat: p.lat, lng: p.lng, label: p.label } })}
        onClear={() => set({ to: null, status: 'idle', itineraries: [] })} />
      {!trip.to && (
        <div className="dp-suggest" role="group" aria-label="Suggested destinations">
          <span>Suggested:</span>
          {SUGGESTED.map(([label, point]) => <button type="button" key={label} onClick={() => set({ to: point })}>🎓 {label}</button>)}
        </div>
      )}
      <button type="button" className="dp-btn dp-btn-dark dp-show-route" disabled={!ready} onClick={onShowRoute}>
        {ready ? 'Show route →' : 'Pick a start and destination'}
      </button>
    </div>
  );
}

export function StartPanel({ data, onSearchPick, onSearchClear, onSelectDistrict, layers, onToggleLayer, trip, setTrip, onShowRoute, onCompare, onTour, touring }) {
  return (
    <aside className="profile-card dp-panel dp-start" aria-label="District profiles">
      <div className="dp-intro">
        <div className="dp-intro-top">
          <p className="dp-kicker">District profiles</p>
          <button type="button" className="dp-tour" aria-pressed={touring} onClick={onTour}>
            {touring ? '■ Stop the tour' : <><span aria-hidden="true">▶</span> New here? Take the tour</>}
          </button>
        </div>
        <h2 className="dp-title">Find the right area to live in Dublin</h2>
        <p className="dp-lead">Click a district on the map to see its rent, safety, shops and transport.</p>
      </div>
      <div className="map-search">
        <PlaceSearch className="ps-hero dp-search" label="Search the map" placeholder="Search a place, street or Eircode"
          onPick={onSearchPick} onClear={onSearchClear} />
      </div>
      <DistrictSelect data={data} value="" onChange={(c) => c && onSelectDistrict(c)} />

      <section className="dp-sec">
        <h3>Show on map</h3>
        <LayerChecks layers={layers} onToggle={onToggleLayer} />
      </section>

      <section className="dp-sec">
        <h3>Get directions</h3>
        <DirectionsBox trip={trip} setTrip={setTrip} onShowRoute={onShowRoute} />
      </section>

      <div className="dp-acts dp-acts-start">
        <button type="button" className="dp-btn dp-btn-ghost compare-button" onClick={onCompare}>⇄ Compare districts</button>
      </div>
    </aside>
  );
}

// The key in the bottom-left corner of the map
export function MapLegend({ selectedId, layers }) {
  return (
    <div className="dp-legend" aria-label="Map key">
      <span><i className="dp-leg-uni">🎓</i>University</span>
      {layers.housing && <span><i className="dp-leg-house">🏠 5</i>Student housing</span>}
      {selectedId && <span><i className="dp-leg-line" />Selected district</span>}
      {layers.luas && <span><i className="dp-leg-bar" style={{ background: '#e0312b' }} /><i className="dp-leg-bar" style={{ background: '#00a651' }} />Luas</span>}
      {layers.rail && <span><i className="dp-leg-bar" style={{ background: '#7ac143' }} />DART</span>}
      {layers.safety && <span className="dp-leg-safety">More crime <i /> Less crime</span>}
    </div>
  );
}
