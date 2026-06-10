(() => {
  'use strict';

  const LOAD_RADIUS_METERS = 5000;
  const OSM_TIMEOUT_MS = 10000;
  const OVERPASS_URL = 'https://overpass-api.de/api/interpreter';
  const NOMINATIM_URL = 'https://nominatim.openstreetmap.org/search?format=jsonv2&limit=1&q=';

  function hashString(text) {
    let h = 2166136261 >>> 0;
    for (let i = 0; i < text.length; i += 1) {
      h ^= text.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }

  function random(seed) {
    let s = seed >>> 0;
    return () => {
      s = (s + 0x6D2B79F5) | 0;
      let t = Math.imul(s ^ (s >>> 15), 1 | s);
      t ^= t + Math.imul(t ^ (t >>> 7), 61 | t);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function parseCoordinates(input) {
    const match = input.trim().match(/^\s*(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)\s*$/);
    if (!match) return null;
    const lat = Number(match[1]);
    const lon = Number(match[2]);
    if (Math.abs(lat) > 90 || Math.abs(lon) > 180) return null;
    return { lat, lon, label: `${lat.toFixed(6)}, ${lon.toFixed(6)}`, source: 'coordinates' };
  }

  async function fetchWithTimeout(url, options = {}, timeout = OSM_TIMEOUT_MS) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeout);
    try {
      return await fetch(url, { ...options, signal: controller.signal });
    } finally {
      clearTimeout(timer);
    }
  }

  async function geocode(input) {
    const coordinates = parseCoordinates(input);
    if (coordinates) return coordinates;

    const cacheKey = `precision-drive-geocode:${input.trim().toLowerCase()}`;
    const cached = localStorage.getItem(cacheKey);
    if (cached) return JSON.parse(cached);

    const response = await fetchWithTimeout(NOMINATIM_URL + encodeURIComponent(input), {
      headers: { Accept: 'application/json' },
    }, 8000);
    if (!response.ok) throw new Error('Place search failed. Try coordinates.');
    const data = await response.json();
    if (!data?.[0]) throw new Error('No place found. Try coordinates.');
    const result = {
      lat: Number(data[0].lat),
      lon: Number(data[0].lon),
      label: data[0].display_name || input,
      source: 'nominatim',
    };
    localStorage.setItem(cacheKey, JSON.stringify(result));
    return result;
  }

  function project(origin, lat, lon) {
    const metersPerLat = 111320;
    const metersPerLon = 111320 * Math.max(0.1, Math.cos(origin.lat * Math.PI / 180));
    return { x: (lon - origin.lon) * metersPerLon, y: -(lat - origin.lat) * metersPerLat };
  }

  function toLatLon(origin, x, y) {
    const metersPerLat = 111320;
    const metersPerLon = 111320 * Math.max(0.1, Math.cos(origin.lat * Math.PI / 180));
    return { lat: origin.lat - y / metersPerLat, lon: origin.lon + x / metersPerLon };
  }

  function roadWidth(tags = {}) {
    const type = tags.highway || 'road';
    if (['motorway', 'trunk', 'primary'].includes(type)) return 18;
    if (['secondary', 'tertiary'].includes(type)) return 14;
    if (['residential', 'unclassified', 'service'].includes(type)) return 10;
    if (['footway', 'path', 'cycleway', 'track'].includes(type)) return 5;
    return 9;
  }

  function polygonKind(tags = {}) {
    if (tags.building) return 'building';
    if (tags.natural === 'water' || tags.water || tags.waterway) return 'water';
    if (tags.leisure === 'park' || tags.landuse === 'grass' || tags.natural === 'wood') return 'green';
    return null;
  }

  async function loadOsmWorld(origin, setStatus) {
    const query = `[out:json][timeout:10];(way["highway"](around:${LOAD_RADIUS_METERS},${origin.lat},${origin.lon});way["building"](around:${LOAD_RADIUS_METERS},${origin.lat},${origin.lon});way["natural"="water"](around:${LOAD_RADIUS_METERS},${origin.lat},${origin.lon});way["leisure"="park"](around:${LOAD_RADIUS_METERS},${origin.lat},${origin.lon});way["landuse"="grass"](around:${LOAD_RADIUS_METERS},${origin.lat},${origin.lon}););out body;>;out skel qt;`;
    setStatus('Downloading 5 km surroundings from OpenStreetMap…');
    const response = await fetchWithTimeout(OVERPASS_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'text/plain;charset=UTF-8' },
      body: query,
    }, OSM_TIMEOUT_MS);
    if (!response.ok) throw new Error('OpenStreetMap is busy. Procedural fallback loaded.');
    const data = await response.json();
    const nodes = new Map();
    const ways = [];
    for (const element of data.elements || []) {
      if (element.type === 'node') nodes.set(element.id, project(origin, element.lat, element.lon));
      if (element.type === 'way') ways.push(element);
    }

    const roads = [];
    const polygons = [];
    for (const way of ways) {
      const points = (way.nodes || []).map((id) => nodes.get(id)).filter(Boolean);
      if (points.length < 2) continue;
      if (way.tags?.highway) roads.push({ points, width: roadWidth(way.tags), type: way.tags.highway });
      const kind = polygonKind(way.tags);
      if (kind && points.length > 2) polygons.push({ points, kind });
    }
    if (roads.length < 3) throw new Error('Not enough roads found. Procedural fallback loaded.');
    return { roads, polygons, source: 'osm' };
  }

  function addRoad(roads, points, width = 11, type = 'generated') {
    roads.push({ points, width, type });
  }

  function generateChunkWorld(origin) {
    const roads = [];
    const polygons = [];
    const seed = hashString(`${origin.lat.toFixed(4)},${origin.lon.toFixed(4)}`);
    const rng = random(seed);
    const spacing = 420;
    const limit = LOAD_RADIUS_METERS;

    for (let x = -limit; x <= limit; x += spacing) {
      const wobble = (rng() - 0.5) * 160;
      addRoad(roads, [{ x: x + wobble, y: -limit }, { x: x - wobble, y: limit }], x % 1260 === 0 ? 16 : 10);
    }
    for (let y = -limit; y <= limit; y += spacing) {
      const wobble = (rng() - 0.5) * 160;
      addRoad(roads, [{ x: -limit, y: y + wobble }, { x: limit, y: y - wobble }], y % 1260 === 0 ? 16 : 10);
    }
    for (let i = 0; i < 18; i += 1) {
      const cx = (rng() - 0.5) * limit * 1.6;
      const cy = (rng() - 0.5) * limit * 1.6;
      const radius = 160 + rng() * 360;
      const points = [];
      for (let a = 0; a <= Math.PI * 2 + 0.1; a += Math.PI / 8) {
        points.push({ x: cx + Math.cos(a) * radius, y: cy + Math.sin(a) * radius });
      }
      addRoad(roads, points, 9);
    }
    for (let i = 0; i < 500; i += 1) {
      const x = Math.round((rng() - 0.5) * limit * 1.9 / 40) * 40;
      const y = Math.round((rng() - 0.5) * limit * 1.9 / 40) * 40;
      const w = 30 + rng() * 90;
      const h = 30 + rng() * 90;
      const kind = rng() > 0.18 ? 'building' : rng() > 0.5 ? 'green' : 'water';
      polygons.push({ kind, points: [{ x, y }, { x: x + w, y }, { x: x + w, y: y + h }, { x, y: y + h }] });
    }
    return { roads, polygons, source: 'generated' };
  }

  function nearestRoadPoint(world, x, y) {
    let best = { d: Infinity, x: 0, y: 0, angle: 0, width: 10 };
    for (const road of world.roads) {
      for (let i = 0; i < road.points.length - 1; i += 1) {
        const a = road.points[i];
        const b = road.points[i + 1];
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const lengthSq = dx * dx + dy * dy || 1;
        const t = Math.max(0, Math.min(1, ((x - a.x) * dx + (y - a.y) * dy) / lengthSq));
        const px = a.x + dx * t;
        const py = a.y + dy * t;
        const d = Math.hypot(x - px, y - py) - road.width;
        if (d < best.d) best = { d, x: px, y: py, angle: Math.atan2(dx, -dy), width: road.width };
      }
    }
    return best;
  }

  window.PrecisionWorld = {
    LOAD_RADIUS_METERS,
    geocode,
    loadOsmWorld,
    generateChunkWorld,
    nearestRoadPoint,
    toLatLon,
    hashString,
  };
})();
