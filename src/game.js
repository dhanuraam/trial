(() => {
  'use strict';

  const canvas = document.getElementById('game');
  const ctx = canvas.getContext('2d', { alpha: false, desynchronized: true });
  const mini = document.getElementById('mini');
  const miniCtx = mini.getContext('2d');
  const menu = document.getElementById('menu');
  const hud = document.getElementById('hud');
  const miniPanel = document.getElementById('miniPanel');
  const help = document.getElementById('help');
  const statusEl = document.getElementById('status');
  const input = document.getElementById('locationInput');
  const driveBtn = document.getElementById('driveBtn');
  const gpsBtn = document.getElementById('gpsBtn');
  const speedEl = document.getElementById('speed');
  const placeName = document.getElementById('placeName');
  const mapState = document.getElementById('mapState');
  const mapBtn = document.getElementById('mapBtn');
  const resetBtn = document.getElementById('resetBtn');

  const keys = new Set();
  const state = {
    width: 0,
    height: 0,
    dpr: 1,
    running: false,
    origin: null,
    world: null,
    car: { x: 0, y: 0, angle: 0, speed: 0, steer: 0 },
    spawn: { x: 0, y: 0, angle: 0 },
    camera: { x: 0, y: 0, angle: 0, zoom: 0.72 },
    miniOpen: true,
    lastTime: performance.now(),
  };

  function setStatus(message) {
    statusEl.textContent = message;
    mapState.textContent = message;
  }

  function resize() {
    state.dpr = Math.min(devicePixelRatio || 1, 2);
    state.width = innerWidth;
    state.height = innerHeight;
    canvas.width = Math.floor(state.width * state.dpr);
    canvas.height = Math.floor(state.height * state.dpr);
    canvas.style.width = `${state.width}px`;
    canvas.style.height = `${state.height}px`;
    ctx.setTransform(state.dpr, 0, 0, state.dpr, 0, 0);
  }

  function clamp(value, min, max) {
    return Math.max(min, Math.min(max, value));
  }

  function worldToScreen(x, y) {
    const dx = x - state.camera.x;
    const dy = y - state.camera.y;
    const s = Math.sin(-state.camera.angle);
    const c = Math.cos(-state.camera.angle);
    return {
      x: state.width / 2 + (dx * c - dy * s) * state.camera.zoom,
      y: state.height * 0.58 + (dx * s + dy * c) * state.camera.zoom,
    };
  }

  function drawPolygon(points, fill) {
    const first = worldToScreen(points[0].x, points[0].y);
    ctx.beginPath();
    ctx.moveTo(first.x, first.y);
    for (let i = 1; i < points.length; i += 1) {
      const p = worldToScreen(points[i].x, points[i].y);
      ctx.lineTo(p.x, p.y);
    }
    ctx.closePath();
    ctx.fillStyle = fill;
    ctx.fill();
  }

  function drawRoad(road, stroke, extraWidth = 0, dash = null) {
    if (road.points.length < 2) return;
    const first = worldToScreen(road.points[0].x, road.points[0].y);
    ctx.beginPath();
    ctx.moveTo(first.x, first.y);
    for (let i = 1; i < road.points.length; i += 1) {
      const p = worldToScreen(road.points[i].x, road.points[i].y);
      ctx.lineTo(p.x, p.y);
    }
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.lineWidth = Math.max(1, (road.width + extraWidth) * state.camera.zoom);
    ctx.strokeStyle = stroke;
    ctx.setLineDash(dash || []);
    ctx.stroke();
    ctx.setLineDash([]);
  }

  function drawCar() {
    const p = worldToScreen(state.car.x, state.car.y);
    ctx.save();
    ctx.translate(p.x, p.y);
    ctx.rotate(state.car.angle - state.camera.angle);
    const z = state.camera.zoom;

    // Built-in low-poly Bugatti-Chiron-inspired placeholder. It keeps the game
    // runnable on GitHub Pages while a downloaded/licensed OBJ can be added later.
    ctx.scale(z, z);
    ctx.fillStyle = 'rgba(0,0,0,.35)';
    ctx.beginPath();
    ctx.ellipse(0, 10, 20, 40, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#071018';
    ctx.fillRect(-18, -36, 36, 72);
    ctx.fillStyle = '#1fa8ff';
    ctx.beginPath();
    ctx.moveTo(0, -46);
    ctx.lineTo(22, -24);
    ctx.lineTo(18, 34);
    ctx.lineTo(0, 46);
    ctx.lineTo(-18, 34);
    ctx.lineTo(-22, -24);
    ctx.closePath();
    ctx.fill();
    ctx.fillStyle = '#071018';
    ctx.fillRect(-11, -30, 22, 14);
    ctx.fillStyle = '#bff3ff';
    ctx.fillRect(-10, -18, 20, 18);
    ctx.fillStyle = '#03131f';
    ctx.fillRect(-24, -26, 8, 22);
    ctx.fillRect(16, -26, 8, 22);
    ctx.fillRect(-24, 13, 8, 22);
    ctx.fillRect(16, 13, 8, 22);
    ctx.fillStyle = '#ff315a';
    ctx.fillRect(-13, 34, 26, 5);
    ctx.restore();
  }

  function drawWorld() {
    const sky = ctx.createLinearGradient(0, 0, 0, state.height);
    sky.addColorStop(0, '#86cbff');
    sky.addColorStop(0.42, '#c9efff');
    sky.addColorStop(0.421, '#4f854d');
    sky.addColorStop(1, '#213d27');
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, state.width, state.height);

    if (!state.world) {
      ctx.fillStyle = '#eef6ff';
      ctx.textAlign = 'center';
      ctx.font = '700 18px system-ui';
      ctx.fillText('Load a location to generate the 5 km driving world', state.width / 2, state.height * 0.66);
      return;
    }

    const radius = PrecisionWorld.LOAD_RADIUS_METERS;
    const boundary = [
      { x: -radius, y: -radius },
      { x: radius, y: -radius },
      { x: radius, y: radius },
      { x: -radius, y: radius },
    ];
    drawPolygon(boundary, '#315d36');

    for (const polygon of state.world.polygons) {
      let fill = '#4f8f4f';
      if (polygon.kind === 'building') fill = '#506070';
      if (polygon.kind === 'water') fill = '#2d73a9';
      drawPolygon(polygon.points, fill);
    }

    for (const road of state.world.roads) drawRoad(road, '#151a20', 8);
    for (const road of state.world.roads) drawRoad(road, '#3a4350', 0);
    for (const road of state.world.roads) {
      if (road.width >= 9) drawRoad(road, 'rgba(255,255,255,.55)', -road.width + 1.5, [18, 18]);
    }

    drawCar();
  }

  function drawMiniMap() {
    if (!state.world || miniPanel.classList.contains('hidden')) return;
    const w = mini.width;
    const h = mini.height;
    const radius = PrecisionWorld.LOAD_RADIUS_METERS;
    const scale = w / (radius * 2);
    miniCtx.fillStyle = '#102035';
    miniCtx.fillRect(0, 0, w, h);

    const toMini = (p) => ({ x: w / 2 + p.x * scale, y: h / 2 + p.y * scale });
    miniCtx.strokeStyle = '#587087';
    miniCtx.lineCap = 'round';
    for (const road of state.world.roads) {
      if (road.points.length < 2) continue;
      const first = toMini(road.points[0]);
      miniCtx.beginPath();
      miniCtx.moveTo(first.x, first.y);
      for (let i = 1; i < road.points.length; i += 1) {
        const p = toMini(road.points[i]);
        miniCtx.lineTo(p.x, p.y);
      }
      miniCtx.lineWidth = Math.max(1, road.width * scale * 3);
      miniCtx.stroke();
    }
    const car = toMini(state.car);
    miniCtx.fillStyle = '#8dffb4';
    miniCtx.beginPath();
    miniCtx.arc(car.x, car.y, 4, 0, Math.PI * 2);
    miniCtx.fill();
  }

  function update(dt) {
    if (!state.running) return;
    const car = state.car;
    const throttle = keys.has('w') || keys.has('arrowup') ? 1 : 0;
    const brake = keys.has('s') || keys.has('arrowdown') ? 1 : 0;
    const left = keys.has('a') || keys.has('arrowleft') ? 1 : 0;
    const right = keys.has('d') || keys.has('arrowright') ? 1 : 0;
    const handbrake = keys.has(' ');

    car.speed += (throttle * 42 - brake * 34) * dt;
    if (!throttle && !brake) car.speed *= Math.pow(0.985, dt * 60);
    if (handbrake) car.speed *= Math.pow(0.94, dt * 60);
    car.speed = clamp(car.speed, -18, 72);

    const steerTarget = right - left;
    car.steer += (steerTarget - car.steer) * Math.min(1, dt * 8);
    car.angle += car.steer * dt * (1.8 / (1 + Math.abs(car.speed) / 45)) * Math.sign(car.speed || 1);
    car.x += Math.sin(car.angle) * car.speed * dt;
    car.y -= Math.cos(car.angle) * car.speed * dt;

    const limit = PrecisionWorld.LOAD_RADIUS_METERS - 40;
    car.x = clamp(car.x, -limit, limit);
    car.y = clamp(car.y, -limit, limit);

    const nearest = PrecisionWorld.nearestRoadPoint(state.world, car.x, car.y);
    if (nearest.d > 20) car.speed *= Math.pow(0.965, dt * 60);
    if (nearest.d > 80) car.speed *= Math.pow(0.91, dt * 60);

    state.camera.x += (car.x - state.camera.x) * Math.min(1, dt * 5);
    state.camera.y += (car.y - state.camera.y) * Math.min(1, dt * 5);
    state.camera.angle += ((car.angle - state.camera.angle + Math.PI * 3) % (Math.PI * 2) - Math.PI) * Math.min(1, dt * 4);
    state.camera.zoom = clamp(0.82 - Math.abs(car.speed) / 180, 0.42, 0.82);

    speedEl.textContent = Math.round(Math.abs(car.speed) * 3.6);
  }

  async function startDrive() {
    const query = input.value.trim();
    if (!query) {
      setStatus('Enter a location, coordinates, or press GPS.');
      return;
    }
    driveBtn.disabled = true;
    gpsBtn.disabled = true;
    setStatus('Finding start location…');
    try {
      const origin = await PrecisionWorld.geocode(query);
      state.origin = origin;
      placeName.textContent = origin.label.split(',').slice(0, 2).join(', ');
      let loaded;
      try {
        loaded = await PrecisionWorld.loadOsmWorld(origin, setStatus);
      } catch (error) {
        console.warn(error);
        setStatus('OSM unavailable; generated Minecraft-style chunks instead.');
        loaded = PrecisionWorld.generateChunkWorld(origin);
      }
      state.world = loaded;
      const spawn = PrecisionWorld.nearestRoadPoint(loaded, 0, 0);
      state.spawn = { x: spawn.x, y: spawn.y, angle: spawn.angle };
      Object.assign(state.car, { ...state.spawn, speed: 0, steer: 0 });
      Object.assign(state.camera, { x: state.car.x, y: state.car.y, angle: state.car.angle });
      state.running = true;
      menu.classList.add('hidden');
      hud.classList.remove('hidden');
      miniPanel.classList.remove('hidden');
      help.classList.remove('hidden');
      setStatus(loaded.source === 'osm' ? `Loaded ${loaded.roads.length} real roads in 5 km.` : 'Generated 5 km chunk world.');
    } catch (error) {
      setStatus(error.message || 'Could not start. Try coordinates like 37.7749,-122.4194.');
    } finally {
      driveBtn.disabled = false;
      gpsBtn.disabled = false;
    }
  }

  function resetCar() {
    Object.assign(state.car, { ...state.spawn, speed: 0, steer: 0 });
  }

  function useGps() {
    if (!navigator.geolocation) {
      setStatus('GPS is not available in this browser.');
      return;
    }
    gpsBtn.disabled = true;
    setStatus('Waiting for GPS permission…');
    navigator.geolocation.getCurrentPosition((pos) => {
      input.value = `${pos.coords.latitude.toFixed(6)},${pos.coords.longitude.toFixed(6)}`;
      setStatus(`GPS ready, accuracy about ${Math.round(pos.coords.accuracy)} m. Press drive.`);
      gpsBtn.disabled = false;
    }, (error) => {
      setStatus(error.message || 'GPS permission denied.');
      gpsBtn.disabled = false;
    }, { enableHighAccuracy: true, timeout: 10000, maximumAge: 15000 });
  }

  function frame(now) {
    const dt = Math.min(0.05, (now - state.lastTime) / 1000);
    state.lastTime = now;
    update(dt);
    drawWorld();
    drawMiniMap();
    requestAnimationFrame(frame);
  }

  addEventListener('resize', resize, { passive: true });
  addEventListener('keydown', (event) => {
    const key = event.key.toLowerCase();
    keys.add(key);
    if (['arrowup', 'arrowdown', 'arrowleft', 'arrowright', ' '].includes(key)) event.preventDefault();
    if (key === 'm') miniPanel.classList.toggle('hidden');
    if (key === 'r') resetCar();
  }, { passive: false });
  addEventListener('keyup', (event) => keys.delete(event.key.toLowerCase()));
  driveBtn.addEventListener('click', startDrive);
  gpsBtn.addEventListener('click', useGps);
  resetBtn.addEventListener('click', resetCar);
  mapBtn.addEventListener('click', () => miniPanel.classList.toggle('hidden'));
  input.addEventListener('keydown', (event) => { if (event.key === 'Enter') startDrive(); });

  resize();
  requestAnimationFrame(frame);
})();
