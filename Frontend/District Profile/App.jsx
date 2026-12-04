import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import JourneyBaseMap from './JourneyBaseMap';
import GoogleBaseMap from './GoogleBaseMap';
import { hasGoogleMaps } from './googleMaps';
import { ACTIVE_DISTRICTS } from './mapShared';
import DistrictProfile, { TABS } from './DistrictProfile';
import JourneyPlannerPanel, { routeTabLabel } from './JourneyPlannerPanel';
import { fetchRoutes } from './journey';
import { chainShops as buildChainShops, loadAmenityRecords, loadVerifiedAmenityCounts, loadVerifiedChainShops } from './amenityData';

import { addDistrictPlaces } from './placeIndex';
import { districtProfiles } from './districtProfiles';
import DistrictTour from './DistrictTour';
import CompareDistricts from './CompareDistricts';
import PlacePanel from './PlacePanel';
import { StartPanel, LayersMenu, DistrictSelect, MapLegend } from './DistrictPanels';
import './PlacePanel.css';
import { setChatContext } from '../chatContext';
import { earn, seeDistrict } from '../badgeStore';
import './App.css';
import './Safety.css';
import './Chains.css';
// Bundled with the page, so it always loads with the right path
import profilesUrl from './district-profiles.json?url';

const DATA_URL = profilesUrl;


const LANDMARK_LOCATIONS = {
  'Herbert Park': [-6.2352, 53.3261],
  'Aviva Stadium': [-6.2285, 53.3352],
  "St Anne's Park": [-6.1785, 53.3737],
  'North Bull Island': [-6.1500, 53.3680],
  'Rathmines Town Hall': [-6.2650, 53.3225],
  Ranelagh: [-6.2565, 53.3253],
  'Phoenix Park': [-6.3298, 53.3559],
  'National Museum at Collins Barracks': [-6.2860, 53.3480],
  'Kilmainham Gaol': [-6.3095, 53.3419],
  'Guinness Storehouse': [-6.2867, 53.3419],
  'National Botanic Gardens': [-6.2700, 53.3727],
  'Croke Park': [-6.2512, 53.3607],
  Ballyfermot: [-6.3600, 53.3430],
  'Cherry Orchard': [-6.3780, 53.3440],
};


const PLACE_ICONS = {
  'Herbert Park': 'park', 'Aviva Stadium': 'stadium', "St Anne's Park": 'park', 'North Bull Island': 'nature',
  'Rathmines Town Hall': 'tower', Ranelagh: 'village', 'Phoenix Park': 'park', 'National Museum at Collins Barracks': 'museum',
  'Kilmainham Gaol': 'castle', 'Guinness Storehouse': 'landmark', 'National Botanic Gardens': 'garden', 'Croke Park': 'stadium',
  Ballyfermot: 'village', 'Cherry Orchard': 'park',
};

const storage = {
  get(k, d) { try { return localStorage.getItem(k) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { /* ignore */ } },
};


function districtFromUrl() {
  const { pathname, search, hash } = window.location;
  const params = new URLSearchParams(search);
  
  const fromResults = window.history.state?.usr?.district;
  const raw = [fromResults, params.get('district'), params.get('d'), params.get('code'), params.get('search'), pathname, hash].filter(Boolean).join(' ');
  const m = decodeURIComponent(raw).match(/(?:^|[^A-Za-z0-9])(?:D|Dublin[\s_-]*)0?(\d{1,2})(W?)(?![0-9])/i);
  if (m) {
    const id = `D${Number(m[1])}${m[2].toUpperCase()}`;
    if (ACTIVE_DISTRICTS.includes(id)) return id;
  }
  const county = decodeURIComponent(raw).match(/(?:^|[^A-Za-z0-9])([AK]\d{2})(?![0-9])/i); // e.g. ?district=K67
  if (county && ACTIVE_DISTRICTS.includes(county[1].toUpperCase())) return county[1].toUpperCase();
  try {
    // Set when an "Explore district profile" button is clicked on the results page
    const saved = JSON.parse(localStorage.getItem('explore-district') || 'null');
    if (saved && Date.now() - saved.t < 120000 && ACTIVE_DISTRICTS.includes(saved.id)) return saved.id;
  } catch { /* ignore */ }
  return null; // no district until the user picks one
}


if (typeof window !== 'undefined' && !window.__districtExploreClicks) {
  window.__districtExploreClicks = true;
  const CODE_RE = /(?:^|[^A-Za-z0-9])D(\d{1,2})(W?)(?![0-9A-Za-z])/i;
  document.addEventListener('click', (e) => {
    const target = e.target.closest?.('a, button');
    // menus, the footer and the tour only link to the explorer itself, never to a particular district
    if (!target || target.closest('.mini-map, .district-page') || target.closest('header, nav, footer, .navbar, .site-tour, .cmp')) return;
    if (!/district|profile|explore/i.test(target.textContent || '')) return;
    
    let m = (target.textContent || '').match(CODE_RE);
    // look in the card around the button only: stop once the text is bigger than a card (a whole page
    // section mentions many districts, e.g. the FAQ's "D1, D2")
    for (let node = target.parentElement, level = 0; !m && node && level < 8; node = node.parentElement, level += 1) {
      const text = node.innerText || node.textContent || '';
      if (text.length > 600) break;
      m = text.match(CODE_RE);
    }
    if (!m) return;
    const id = `D${Number(m[1])}${m[2].toUpperCase()}`;
    try { localStorage.setItem('explore-district', JSON.stringify({ id, t: Date.now() })); } catch { /* ignore */ }
    window.dispatchEvent(new CustomEvent('explore-district', { detail: id }));
  }, true);
}


// Checked photo for each place (public/data/place-images.json). A place listed with null has no trustworthy
// photo: it shows its icon rather than a guessed picture. Places not in the file keep their own image.
function withPhoto(place, photos) {
  if (!photos || !(place.name in photos)) return place;
  const photo = photos[place.name];
  return { ...place, image: photo?.src || null, sourceUrl: photo?.page, imageCredit: photo?.credit, photoChecked: true };
}

function buildPlaces(profileData, photos) {
  const byDistrict = {};
  ACTIVE_DISTRICTS.forEach((code) => {
    const sample = (profileData.profiles[code]?.places || []).map(([name, cat, description, lat, lng]) => ({
      name, cat, description, lngLat: [lng, lat], sample: true,
    }));
    const team = districtProfiles?.[code]?.famousPlaces || [];
    if (!team.length) { byDistrict[code] = sample.map((p) => withPhoto(p, photos)); return; }
    byDistrict[code] = team.map((p) => {
      const match = sample.find((s) => s.name.toLowerCase() === String(p.name).toLowerCase());
      return {
        ...p,
        cat: p.cat || PLACE_ICONS[p.name] || match?.cat || 'landmark',
        lngLat: p.coordinates || LANDMARK_LOCATIONS[p.name] || match?.lngLat || null,
        sample: false,
      };
    }).map((p) => withPhoto(p, photos));
  });
  return byDistrict;
}

/* ---------------- page ---------------- */

const EMPTY_TRIP = { from: null, to: null, mode: 'transit', timeType: 'now', time: '', status: 'idle', error: '', itineraries: [], selected: 0, queryMode: 'transit' };

// A journey another page asked for, e.g. the results page's "From the airport" tab:
// navigate('/districts', { state: { district, journey: { from, to, timeType, time } } }), from and to as { lat, lng, label }.
// The district then opens on its Journey tab with A and B filled in, and the route drawn on the map.
function journeyFromPage() {
  const j = typeof window !== 'undefined' ? window.history.state?.usr?.journey : null;
  const isPoint = (p) => p && Number.isFinite(p.lat) && Number.isFinite(p.lng);
  if (!j || !isPoint(j.from) || !isPoint(j.to)) return null;
  const timeType = ['now', 'depart', 'arrive'].includes(j.timeType) ? j.timeType : 'now';
  return { ...EMPTY_TRIP, from: j.from, to: j.to, timeType, time: timeType === 'now' ? '' : String(j.time || '') };
}

export default function App() {
  const [data, setData] = useState(null);
  const [comparing, setComparing] = useState(false); // the "Compare two districts" window
  const [placePhotos, setPlacePhotos] = useState(null);
  const [error, setError] = useState('');
  const [selectedId, setSelectedId] = useState(districtFromUrl);
  const [filter] = useState('all'); // Northside / Southside filter (the page now always shows every district)
  // Badges: opening districts counts towards District explorer / Crossed the Liffey; the compare window gives Smart comparer
  useEffect(() => { if (selectedId && data) seeDistrict(selectedId, data.profiles[selectedId]?.side); }, [selectedId, data]);
  useEffect(() => { if (comparing) earn('comparer'); }, [comparing]);
  const [touring, setTouring] = useState(false);
  // Transport layers: all off until switched on with the buttons above the map
  const [showLuas, setShowLuas] = useState(false);
  const [showBus, setShowBus] = useState(false);
  const [showBikes, setShowBikes] = useState(false);
  const [showRail, setShowRail] = useState(false);
  const [showHousing, setShowHousing] = useState(true); // student residences, shown from the start
  const [showSafety, setShowSafety] = useState(false);
  // A saved tab that no longer exists (Commute, Universities) falls back to Places
  // Each district opens on its overview (Rent, Safety, Transport, Nearby...); "More" opens the full tab.
  // A journey sent from another page (e.g. the results page's "From the airport") opens the Journey tab instead.
  const [tab, setTabState] = useState(() => (journeyFromPage() ? 'journey' : 'overview'));
  const [rentMode, setRentMode] = useState('rooms');
  const [chain, setChain] = useState(null); // supermarket chain shown on the map (Tesco, Lidl...)
  const [hoverPlace, setHoverPlace] = useState(null);
  // Journey planner trip: A and B come from the place panel's Directions / Start here buttons or are typed
  const [trip, setTrip] = useState(() => journeyFromPage() || EMPTY_TRIP);
  // Like Google Maps: the place clicked on the map is shown in the side panel; "directions" shows the route planner there
  const [place, setPlace] = useState(null);
  const [directions, setDirections] = useState(false);
  const [csvRecords, setCsvRecords] = useState(null); // amenities_osm.csv: shops in every district
  const [verifiedShops, setVerifiedShops] = useState(null); // chain shops checked against the district boundaries
  const [amenityCounts, setAmenityCounts] = useState(null);
  const mapApi = useRef(null);
  // Google Maps when the site has a key (VITE_GOOGLE_MAPS_API_KEY); our own map if not, or if Google refuses it
  const [useGoogle, setUseGoogle] = useState(hasGoogleMaps);
  const BaseMap = useGoogle ? GoogleBaseMap : JourneyBaseMap;
  // Map / Satellite / Dark (remembered on this device); a light or dark map is set when the map is made
  const [mapStyle, setMapStyle] = useState(() => { try { return JSON.parse(localStorage.getItem('fmd-map-style')) || {}; } catch { return {}; } });
  const changeMapStyle = (next) => {
    setMapStyle(next);
    try { localStorage.setItem('fmd-map-style', JSON.stringify({ mapType: next.mapType, scheme: next.scheme })); } catch { /* private mode */ }
  };

  useEffect(() => {
    fetch(DATA_URL)
      .then((r) => { if (!r.ok) throw new Error(`${DATA_URL} returned ${r.status}`); return r.json(); })
      // County Dublin areas (A/K keys) are kept in their own file and merged in; the page still works without it
      .then((d) => fetch('/data/county-dublin-profiles.json')
        .then((r) => (r.ok ? r.json() : null))
        .catch(() => null)
        .then((county) => {
          if (county) ['profiles', 'labels', 'census', 'safety', 'rtb', 'walk'].forEach((k) => { d[k] = { ...(d[k] || {}), ...(county[k] || {}) }; });
          if (county?.roomReport) d.roomReport = county.roomReport; // Daft report room rents for County Dublin
          addDistrictPlaces(d); // districts, neighbourhoods and Luas stops for the search box
          setData(d);
        }))
      .catch((e) => setError(e.message));
  }, []);

  // Scrolling near the map settles with the map and the side panel lined up at the top of the screen (CSS scroll
  // snapping, computers only: JourneyBaseMap.css), like a full-screen map app
  // The site header stays stuck at the top of the screen: pin the map and the panel just below it (--dp-top), and
  // never snap the page (snapping kept pulling the page back while scrolling)
  useEffect(() => {
    const setTop = () => {
      const nav = document.querySelector('.navbar');
      const bottom = nav && /sticky|fixed/.test(getComputedStyle(nav).position) ? nav.getBoundingClientRect().bottom : 0;
      document.documentElement.style.setProperty('--dp-top', `${Math.max(12, Math.round(bottom) + 12)}px`);
    };
    setTop();
    window.addEventListener('resize', setTop);
    return () => { window.removeEventListener('resize', setTop); document.documentElement.style.removeProperty('--dp-top'); };
  }, []);

  // Computers: when a place or district opens, line the map and the side panel up with the top of the screen, so
  // the panel's top (photo, name, buttons) is never scrolled out of view beside the map
  useEffect(() => {
    if (typeof window === 'undefined' || window.innerWidth <= 1100 || (!place && !selectedId)) return;
    const layout = document.querySelector('.district-layout');
    const top = layout?.getBoundingClientRect().top;
    const want = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--dp-top')) || 12; // just below the header
    // a little scrolled (or not yet scrolled down to the map): line it up, so the whole map and panel are on screen
    if (top != null && Math.abs(top - want) > 4 && top < 400) window.scrollBy({ top: top - want, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  }, [place, selectedId]);

  // The saved "Explore" choice is used once
  useEffect(() => { try { localStorage.removeItem('explore-district'); } catch { /* ignore */ } }, []);

  // An "Explore D7 district profile" button clicked while this page is already open
  useEffect(() => {
    const onExplore = (e) => {
      if (!ACTIVE_DISTRICTS.includes(e.detail)) return;
      setTouring(false);
      setSelectedId(e.detail);
      try { localStorage.removeItem('explore-district'); } catch { /* ignore */ }
    };
    window.addEventListener('explore-district', onExplore);
    return () => window.removeEventListener('explore-district', onExplore);
  }, []);

  // If the address changes while this page is open, show that district
  useEffect(() => {
    let last = window.location.href;
    const id = setInterval(() => {
      if (window.location.href === last) return;
      last = window.location.href;
      setTouring(false);
      setSelectedId(districtFromUrl());
    }, 400);
    return () => clearInterval(id);
  }, []);

  // Ask the journey planner backend (/route) whenever A, B, the mode or the time changes
  useEffect(() => {
    if (!trip.from || !trip.to) return undefined;
    if (trip.timeType !== 'now' && !trip.time) return undefined;
    const ctrl = new AbortController();
    const mode = trip.mode;
    setTrip((t) => ({ ...t, status: 'loading', error: '', itineraries: [], selected: 0 }));
    fetchRoutes({ from: trip.from, to: trip.to, mode, timeType: trip.timeType, time: trip.time }, ctrl.signal)
      .then((itineraries) => { if (!ctrl.signal.aborted) setTrip((t) => ({ ...t, status: 'done', itineraries, selected: 0, queryMode: mode })); })
      .catch((e) => { if (e.name !== 'AbortError' && !ctrl.signal.aborted) setTrip((t) => ({ ...t, status: 'error', error: e.message })); });
    return () => ctrl.abort();
  }, [trip.from?.lat, trip.from?.lng, trip.to?.lat, trip.to?.lng, trip.mode, trip.timeType, trip.time]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadAmenityRecords().then(setCsvRecords).catch((e) => console.error('Could not load amenities_osm.csv', e));
    loadVerifiedChainShops().then(setVerifiedShops).catch((e) => console.error('Could not load dublin-chain-shops.json', e));
    loadVerifiedAmenityCounts().then(setAmenityCounts).catch((e) => console.error('Could not load dublin-amenity-counts.json', e));
  }, []);

  useEffect(() => {
    fetch('/data/place-images.json').then((r) => (r.ok ? r.json() : null)).then((d) => setPlacePhotos(d?.images || {})).catch(() => setPlacePhotos({}));
  }, []);
  const placesByDistrict = useMemo(() => (data && placePhotos ? buildPlaces(data, placePhotos) : {}), [data, placePhotos]);
  // Verified list first; the older CSV + profile list only if that file cannot load
  const chainShops = useMemo(() => verifiedShops || (data ? buildChainShops(csvRecords, data.amenities) : []), [verifiedShops, csvRecords, data]);
  const isVisible = useCallback((c) => filter === 'all' || data?.profiles[c]?.side === filter, [filter, data]);

  // Clicking the chosen district again clears it: back to the plain map with the universities
  const clearDistrict = useCallback(() => {
    setTouring(false);
    setPlace(null);
    setSelectedId(null);
    setHoverPlace(null);
    setChain(null);
  }, []);
  const toggleDistrict = useCallback((code) => {
    if (code === selectedId) clearDistrict(); else { setTouring(false); setPlace(null); setDirections(false); setSelectedId(code); setHoverPlace(null); setTabState('overview'); }
  }, [selectedId, clearDistrict]);

  const selectDistrict = useCallback((code, fromTour = false) => {
    if (!fromTour) setTouring(false);
    setTabState('overview'); // every district opens on its overview (a tour step then opens its own tab)
    setPlace(null);
    setDirections(false);
    setSelectedId(code);
    setHoverPlace(null);
  }, []);

  const setTab = (t) => { setTabState(t); storage.set('district-tab', t); };

  // Tell the AI assistant which district the student is looking at (and the journey they planned), so "is it safe
  // here?" or "how long to college from here?" are about this district
  useEffect(() => {
    const profile = data?.profiles?.[selectedId];
    if (!profile) { setChatContext(null); return undefined; }
    const tabName = (TABS.find(([k]) => k === tab) || [])[1];
    setChatContext([
      `The student is looking at the district profile for ${selectedId} ${profile.name}${tabName ? ` (the ${tabName} tab)` : ''} on Explore districts.`,
      place ? `On the map they opened the details of ${place.name || 'a spot'}${place.district ? ` (in ${place.district})` : ''}.` : '',
      trip.from && trip.to ? `They planned a journey from ${trip.from.label || 'a point on the map'} to ${trip.to.label || 'a point on the map'}.` : '',
    ].filter(Boolean).join('\n'));
    return () => setChatContext(null);
  }, [data, selectedId, tab, place?.name, trip.from?.label, trip.to?.label]); // eslint-disable-line react-hooks/exhaustive-deps

  // Leaving the Amenities tab (to Rent, Journey...) clears the chosen chain, so its shops leave the map
  useEffect(() => { if (tab !== 'amen') setChain(null); }, [tab]);

  useEffect(() => {
    if (data && selectedId && !isVisible(selectedId)) selectDistrict(ACTIVE_DISTRICTS.find(isVisible));
  }, [filter]); // eslint-disable-line react-hooks/exhaustive-deps

  // "Take the tour": a short walk through the page's buttons. Each step asks for the view it explains:
  // the start panel, a district's overview (D7 as the example) or its tabs. Finishing goes back to the start.
  const showTourPage = (page) => {
    setPlace(null);
    setDirections(false);
    if (page === 'start') { setSelectedId(null); return; }
    if (selectedId !== 'D7') selectDistrict('D7', true);
    setTabState(page === 'tabs' ? 'rent' : 'overview');
  };
  const endTour = useCallback(() => { setTouring(false); setSelectedId(null); setPlace(null); setDirections(false); }, []);

  // A start typed into the planner: bring it into view (with both ends set, the route is fitted instead)
  useEffect(() => {
    const end = trip.to && !trip.from ? trip.to : trip.from && !trip.to ? trip.from : null;
    if (end) mapApi.current?.reveal(end.lat, end.lng);
  }, [trip.from?.lat, trip.from?.lng, trip.to?.lat, trip.to?.lng]); // eslint-disable-line react-hooks/exhaustive-deps
  const layers = { luas: showLuas, rail: showRail, bus: showBus, bikes: showBikes, safety: showSafety, housing: showHousing };
  const toggleLayer = (k) => ({ luas: setShowLuas, rail: setShowRail, bus: setShowBus, bikes: setShowBikes, safety: setShowSafety, housing: setShowHousing })[k]?.((v) => !v);
  if (error) return <div className="district-page"><p className="empty-note">Could not load district data: {error}</p></div>;
  if (!data) return <div className="district-page"><p className="empty-note">Loading district map…</p></div>;

  // The district's name is the one used everywhere else (search, map, Compare districts, the assistant)
  const team = null;
  const places = placesByDistrict[selectedId] || [];

  // A famous place picked on the map or in the Places tab: its details in the side panel
  const onPlaceClick = (code, i) => {
    setTouring(false);
    if (code !== selectedId) setSelectedId(code);
    setTab('places');
    setHoverPlace(i);
    const p = (placesByDistrict[code] || [])[i];
    if (p?.lngLat) setPlace({ kind: 'famous', name: p.name, description: p.description, image: p.image, category: p.cat, lat: p.lngLat[1], lng: p.lngLat[0], district: code });
    mapApi.current?.flyToPlace(code, i);
  };

  // The route is on the map while the directions panel or the Journey tab is open
  const planning = directions || (Boolean(selectedId) && tab === 'journey');
  const onPlace = (p) => { setTouring(false); setPlace(p); };
  const closePlace = () => setPlace(null);
  const openDirections = (patch) => {
    setTouring(false);
    setTrip((t) => ({ ...t, ...patch }));
    setPlace(null);
    setDirections(true);
  };
  const closeDirections = () => setDirections(false);
  const resetTrip = () => setTrip((t) => ({ ...EMPTY_TRIP, mode: t.mode, timeType: t.timeType, time: t.time }));

  // The search box above the map: a district opens its profile; anything else opens in the place panel
  const onSearchPick = (p) => {
    if ((p.kind === 'district' || (p.kind === 'eircode' && p.approx)) && data.profiles[p.code]) { selectDistrict(p.code); return; }
    const kind = { uni: 'campus', place: 'landmark', housing: 'residence', amenity: 'amenity' }[p.kind] || 'search';
    setPlace({ kind, name: p.label, category: p.cat || p.sub, lat: p.lat, lng: p.lng, zoom: true, district: mapApi.current?.districtAt(p.lat, p.lng) || undefined,
      plain: p.kind === 'address' || p.kind === 'eircode' }); // a street or an Eircode: not a business to look up by name
  };

  const centre = data.labels[selectedId];
  const journeyQuickStarts = [
    ...(centre ? [[`Start from the centre of ${selectedId}`, { lat: centre[0], lng: centre[1], label: `Centre of ${selectedId}` }]] : []),
    ...(data.profiles[selectedId]?.areas || []).slice(0, 3).map(([name, lat, lng]) => [`Start from ${name}`, { lat, lng, label: `${name}, ${selectedId}` }]),
  ];

  return (
    <div className="district-page">
      {/* The page's heading for screen readers; the panel on the right shows the visible title */}
      <h1 className="dp-sr">Dublin district profiles</h1>
      <div className="district-layout">
        <section className="map-card">
          <div className={`map-stage${touring ? ' is-touring' : ''}`}>
          <BaseMap
            key={useGoogle ? `google-${mapStyle.scheme || 'light'}` : 'own'}
            mapType={mapStyle.mapType || 'roadmap'}
            scheme={mapStyle.scheme || 'light'}
            initialView={mapStyle.center ? { center: mapStyle.center, zoom: mapStyle.zoom } : null}
            onMapStyle={changeMapStyle}
            ref={mapApi}
            onUnavailable={() => setUseGoogle(false)}
            profileData={data}
            placesByDistrict={placesByDistrict}
            selectedDistrict={selectedId}
            onSelectDistrict={(c) => toggleDistrict(c)}
            filter={filter}
            chain={chain}
            chainShops={chainShops}
            showLuas={showLuas}
            showBus={showBus}
            showBikes={showBikes}
            showRail={showRail}
            showHousing={showHousing}
            onHousingChange={setShowHousing}
            showSafety={showSafety}
            hoverPlace={hoverPlace}
            onHoverPlace={setHoverPlace}
            onPlaceClick={onPlaceClick}
            trip={trip}
            planning={planning}
            selectedPlace={place}
            onPlace={onPlace}
            onSelectItinerary={(i) => setTrip((t) => ({ ...t, selected: i }))}
            routeTabLabel={(it) => routeTabLabel(it, trip.queryMode)}
          />
          {comparing && (
            <CompareDistricts
              data={data}
              amenityCounts={amenityCounts}
              first={selectedId}
              onOpen={(c) => { setComparing(false); selectDistrict(c); }}
              onClose={() => setComparing(false)}
            />
          )}
          {touring && <DistrictTour onStep={showTourPage} onEnd={endTour} />}
          <MapLegend selectedId={selectedId} layers={layers} />
          </div>

        </section>

        {place && (
          <PlacePanel
            google={useGoogle}
            place={place}
            data={data}
            mapApi={mapApi.current}
            placesByDistrict={placesByDistrict}
            selectedId={selectedId}
            hasDirections={directions}
            onClose={closePlace}
            onDirectionsTo={(p) => openDirections({ to: p })}
            onDirectionsFrom={(p) => openDirections({ from: p })}
            onRoute={(from, to) => openDirections({ from, to })}
            onOpen={onPlace}
            onOpenDistrict={(c) => selectDistrict(c)}
          />
        )}
        {!place && directions && (
          <aside className="profile-card side-panel directions-panel" aria-label="Directions">
            <div className="pp-top">
              <button type="button" className="pp-back" onClick={closeDirections}>← {selectedId ? `${selectedId} profile` : 'Back'}</button>
              <h2>Directions</h2>
              <button type="button" className="pp-close" aria-label="Close directions" onClick={closeDirections}>×</button>
            </div>
            <div className="dir-scroll">
              <JourneyPlannerPanel trip={trip} setTrip={setTrip} onReset={resetTrip} quickStarts={selectedId ? journeyQuickStarts : []} />
            </div>
          </aside>
        )}
        {!place && !directions && !selectedId && (
          <StartPanel
            data={data}
            onSearchPick={onSearchPick}
            onSearchClear={closePlace}
            onSelectDistrict={(c) => selectDistrict(c)}
            layers={layers}
            onToggleLayer={toggleLayer}
            trip={trip}
            setTrip={setTrip}
            onShowRoute={() => openDirections({})}
            onCompare={() => setComparing(true)}
            onTour={() => setTouring((t) => !t)}
            touring={touring}
          />
        )}
        {!place && !directions && selectedId && <DistrictProfile
          key={selectedId}
          selectedId={selectedId}
          data={data}
          team={team}
          places={places}
          tab={tab}
          setTab={setTab}
          rentMode={rentMode}
          setRentMode={setRentMode}
          chain={chain}
          setChain={setChain}
          hoverPlace={hoverPlace}
          setHoverPlace={setHoverPlace}
          onPlaceClick={onPlaceClick}
          onSelect={(c) => selectDistrict(c)}
          trip={trip}
          setTrip={setTrip}
          onTripReset={resetTrip}
          journeyQuickStarts={journeyQuickStarts}
          chainShops={chainShops}
          amenityCounts={amenityCounts}
          onCompare={() => setComparing(true)}
          onClear={clearDistrict}
          onDirections={centre ? () => openDirections({ to: { lat: centre[0], lng: centre[1], label: `${selectedId} · ${data.profiles[selectedId].name}` } }) : undefined}
          layersMenu={<LayersMenu layers={layers} onToggle={toggleLayer} />}
          districtSelect={<DistrictSelect data={data} value={selectedId} placeholder="All districts" className="dp-select-sm" onChange={(c) => (c ? selectDistrict(c) : clearDistrict())} />}
        />}
      </div>
    </div>
  );
}
