/* Nav-Bharat 3D — single-file WebGL build.
   Real boundaries and SRTM relief baked into the file; everything below the district level is
   generated deterministically from that district's seed, exactly like the Unity build. */
(function () {
  'use strict';
  var D = window.__NB3D__;
  function b64u8(s) { var b = atob(s), a = new Uint8Array(b.length); for (var i = 0; i < b.length; i++) a[i] = b.charCodeAt(i); return a; }

  var GW = D.gw, GH = D.gh, HGT = b64u8(D.heights), IDS = b64u8(D.ids), BB = D.bbox;
  var STATES = D.states, DISTS = D.districts, TYPES = D.types, EVENTS = D.events;

  var MIDLAT = (BB.n + BB.s) / 2, MIDLON = (BB.w + BB.e) / 2;
  var COSL = Math.cos(MIDLAT * Math.PI / 180);
  var DEGW = 44;                                  // world units per degree of latitude
  var RELIEF = 118;                               // world height at 6000 m (raised-relief exaggeration)

  function ll2w(lat, lon) { return [(lon - MIDLON) * DEGW * COSL, -(lat - MIDLAT) * DEGW]; }
  function w2ll(x, z) { return [MIDLAT - z / DEGW, MIDLON + x / (DEGW * COSL)]; }

  // ---------------------------------------------------------------- renderer
  var canvas = document.getElementById('c');
  var renderer = new THREE.WebGLRenderer({ canvas: canvas, antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputEncoding = THREE.sRGBEncoding;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;

  var scene = new THREE.Scene();
  var camera = new THREE.PerspectiveCamera(52, 1, 0.5, 6000);

  var sun = new THREE.DirectionalLight(0xffffff, 1.3);
  sun.position.set(120, 220, 90);
  scene.add(sun);
  var hemi = new THREE.HemisphereLight(0x93a7c4, 0x2b2318, 0.65);
  scene.add(hemi);

  // ---------------------------------------------------------------- terrain from the embedded grid
  var verts = [], cols = [], idx = [];
  var cellH = new Float32Array(GW * GH);
  var c = new THREE.Color();

  for (var j = 0; j < GH; j++) {
    for (var i = 0; i < GW; i++) {
      var k = j * GW + i;
      var lat = BB.n + (BB.s - BB.n) * (j / (GH - 1));
      var lon = BB.w + (BB.e - BB.w) * (i / (GW - 1));
      var p = ll2w(lat, lon);
      var id = IDS[k], h = HGT[k] / 255;
      var y = id > 0 ? h * RELIEF : -0.8;
      cellH[k] = y;
      verts.push(p[0], y, p[1]);

      if (id > 0) {
        // elevation ramp: coastal green -> alluvium -> laterite -> rock -> snow
        var t = Math.min(1, h * 1.15);
        if (t < 0.18) c.setRGB(0.16 + t, 0.34 + t * 0.7, 0.18 + t * 0.5);
        else if (t < 0.42) c.setRGB(0.36 + t * 0.5, 0.38 + t * 0.35, 0.20 + t * 0.25);
        else if (t < 0.72) c.setRGB(0.55 + t * 0.25, 0.44 + t * 0.22, 0.30 + t * 0.15);
        else c.setRGB(0.78 + t * 0.15, 0.78 + t * 0.15, 0.80 + t * 0.15);
        // per-state tint so boundaries read without drawing lines everywhere
        var si = (id - 1) % STATES.length;
        var tint = 0.94 + ((si * 37) % 11) / 100;
        c.multiplyScalar(tint);
      } else {
        c.setRGB(0.05, 0.10, 0.15);
      }
      cols.push(c.r, c.g, c.b);
    }
  }
  for (var jj = 0; jj < GH - 1; jj++) {
    for (var ii = 0; ii < GW - 1; ii++) {
      var a = jj * GW + ii, b = a + 1, cc = a + GW, dd = cc + 1;
      if (IDS[a] === 0 && IDS[b] === 0 && IDS[cc] === 0 && IDS[dd] === 0) continue;
      idx.push(a, cc, b, b, cc, dd);
    }
  }
  var tg = new THREE.BufferGeometry();
  tg.setAttribute('position', new THREE.Float32BufferAttribute(verts, 3));
  tg.setAttribute('color', new THREE.Float32BufferAttribute(cols, 3));
  tg.setIndex(idx);
  tg.computeVertexNormals();
  var terrain = new THREE.Mesh(tg, new THREE.MeshStandardMaterial({
    vertexColors: true, roughness: 0.92, metalness: 0.02, flatShading: false
  }));
  scene.add(terrain);

  // state boundaries: segments wherever the id raster changes
  var segs = [];
  function pushSeg(x1, z1, x2, z2) {
    var lat1 = MIDLAT - z1 / DEGW, lon1 = MIDLON + x1 / (DEGW * COSL);
    var lat2 = MIDLAT - z2 / DEGW, lon2 = MIDLON + x2 / (DEGW * COSL);
    segs.push(x1, hAt(x1, z1) + 0.25, z1, x2, hAt(x2, z2) + 0.25, z2);
  }
  function cellCenter(i, j) {
    var lat = BB.n + (BB.s - BB.n) * (j / (GH - 1));
    var lon = BB.w + (BB.e - BB.w) * (i / (GW - 1));
    return ll2w(lat, lon);
  }
  function hAt(x, z) {
    var ll = w2ll(x, z);
    var i = Math.round((ll[1] - BB.w) / (BB.e - BB.w) * (GW - 1));
    var j = Math.round((ll[0] - BB.n) / (BB.s - BB.n) * (GH - 1));
    if (i < 0 || j < 0 || i >= GW || j >= GH) return 0;
    return cellH[j * GW + i];
  }
  for (var y2 = 0; y2 < GH - 1; y2++) {
    for (var x2 = 0; x2 < GW - 1; x2++) {
      var p0 = cellCenter(x2, y2), p1 = cellCenter(x2 + 1, y2);
      var p2 = cellCenter(x2, y2 + 1);
      var a0 = IDS[y2 * GW + x2], ar = IDS[y2 * GW + x2 + 1], ad = IDS[(y2 + 1) * GW + x2];
      if (a0 > 0 && ar > 0 && a0 !== ar) pushSeg(p0[0], p0[1], p1[0], p1[1]);
      if (a0 > 0 && ad > 0 && a0 !== ad) pushSeg(p0[0], p0[1], p2[0], p2[1]);
    }
  }
  var sg = new THREE.BufferGeometry();
  sg.setAttribute('position', new THREE.Float32BufferAttribute(segs, 3));
  var outlines = new THREE.LineSegments(sg, new THREE.LineBasicMaterial({ color: 0x2a4a66, transparent: true, opacity: 0.9 }));
  scene.add(outlines);

  // coastal water
  var water = new THREE.Mesh(
    new THREE.PlaneGeometry(4200, 4200, 1, 1),
    new THREE.MeshStandardMaterial({ color: 0x0b2136, roughness: 0.18, metalness: 0.55, transparent: true, opacity: 0.94 })
  );
  water.rotation.x = -Math.PI / 2;
  water.position.y = -0.7;
  scene.add(water);

  // ---------------------------------------------------------------- camera rig (touch-first)
  // land centroid from the id raster: the bbox centre sits in the Bay of Bengal
  var cxs = 0, czs = 0, cn = 0;
  for (var ci2 = 0; ci2 < GH; ci2++) for (var cj2 = 0; cj2 < GW; cj2++) {
    if (IDS[ci2 * GW + cj2] > 0) {
      var lp = cellCenter(cj2, ci2); cxs += lp[0]; czs += lp[1]; cn++;
    }
  }
  var LANDX = cn ? cxs / cn : 0, LANDZ = cn ? czs / cn : 0;

  var rig = { target: new THREE.Vector3(LANDX, 0, LANDZ), dist: 1780, az: -0.5, pol: 0.98 };
  var goal = { target: new THREE.Vector3(LANDX, 0, LANDZ), dist: 1780, az: -0.5, pol: 0.98 };
  var flying = 0, flyFrom = null, flyTo = null;

  function applyCam() {
    var sp = Math.sin(rig.pol), cp = Math.cos(rig.pol);
    camera.position.set(
      rig.target.x + rig.dist * sp * Math.sin(rig.az),
      rig.target.y + rig.dist * cp,
      rig.target.z + rig.dist * sp * Math.cos(rig.az)
    );
    camera.lookAt(rig.target);
  }
  var SNAP = /snap=1/.test(location.hash || '');
  function flyToState(st) {
    flyFrom = { t: rig.target.clone(), d: rig.dist, p: rig.pol };
    flyTo = { t: st.t.clone(), d: st.d, p: st.p };
    flying = 0;
    if (SNAP) {                        // deep links can arrive without an animation
      rig.target.copy(st.t); rig.dist = st.d; rig.pol = st.p;
      flyTo = null; flying = 1;
    }
  }
  function updateFly(dt) {
    if (!flyTo) return;
    flying = Math.min(1, flying + dt / 1.15);
    var e = flying * flying * (3 - 2 * flying);
    rig.target.lerpVectors(flyFrom.t, flyTo.t, e);
    rig.dist = flyFrom.d + (flyTo.d - flyFrom.d) * e + Math.sin(flying * Math.PI) * Math.min(flyFrom.d, 120);
    rig.pol = flyFrom.p + (flyTo.p - flyFrom.p) * e;
    if (flying >= 1) flyTo = null;
  }

  var ptrs = {}, lastDist = 0, moved = 0, downAt = 0;
  function onDown(e) {
    for (var i = 0; i < e.changedTouches.length; i++) {
      var t = e.changedTouches[i];
      ptrs[t.identifier] = { x: t.clientX, y: t.clientY };
    }
    if (e.changedTouches.length === 1) { moved = 0; downAt = Date.now(); }
    flyTo = null;
  }
  function onMove(e) {
    e.preventDefault();
    if (e.touches.length === 1) {
      var t = e.touches[0], prev = ptrs[t.identifier];
      if (prev) {
        var dx = t.clientX - prev.x, dy = t.clientY - prev.y;
        moved += Math.abs(dx) + Math.abs(dy);
        rig.az -= dx * 0.006;
        rig.pol = Math.max(0.18, Math.min(1.45, rig.pol - dy * 0.005));
        ptrs[t.identifier] = { x: t.clientX, y: t.clientY };
      }
    } else if (e.touches.length === 2) {
      var a = e.touches[0], b = e.touches[1];
      var d = Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
      if (lastDist) rig.dist = Math.max(30, Math.min(3200, rig.dist * (lastDist / d)));
      lastDist = d;
      moved += 10;
    }
  }
  function onUp(e) {
    lastDist = 0;
    var wasTap = moved < 14 && (Date.now() - downAt) < 420;
    for (var i = 0; i < e.changedTouches.length; i++) delete ptrs[e.changedTouches[i].identifier];
    if (wasTap && e.changedTouches.length) pick(e.changedTouches[0].clientX, e.changedTouches[0].clientY);
  }
  canvas.addEventListener('touchstart', onDown, { passive: true });
  canvas.addEventListener('touchmove', onMove, { passive: false });
  canvas.addEventListener('touchend', onUp, { passive: true });
  canvas.addEventListener('mousedown', function (e) { moved = 0; downAt = Date.now(); flyTo = null; ptrs.m = { x: e.clientX, y: e.clientY }; });
  canvas.addEventListener('mousemove', function (e) {
    if (!ptrs.m) return;
    var dx = e.clientX - ptrs.m.x, dy = e.clientY - ptrs.m.y;
    moved += Math.abs(dx) + Math.abs(dy);
    rig.az -= dx * 0.006;
    rig.pol = Math.max(0.18, Math.min(1.45, rig.pol - dy * 0.005));
    ptrs.m = { x: e.clientX, y: e.clientY };
  });
  canvas.addEventListener('mouseup', function (e) {
    if (ptrs.m && moved < 14 && (Date.now() - downAt) < 420) pick(e.clientX, e.clientY);
    ptrs.m = null;
  });
  canvas.addEventListener('wheel', function (e) {
    e.preventDefault();
    rig.dist = Math.max(30, Math.min(3200, rig.dist * (1 + Math.sign(e.deltaY) * 0.12)));
  }, { passive: false });

  // ---------------------------------------------------------------- picking
  var ray = new THREE.Raycaster();
  function pick(cx, cy) {
    var r = canvas.getBoundingClientRect();
    var ndc = new THREE.Vector2(((cx - r.left) / r.width) * 2 - 1, -((cy - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, camera);
    var hits = ray.intersectObject(terrain, false);
    if (!hits.length) return;
    var p = hits[0].point;
    var ll = w2ll(p.x, p.z);
    var i = Math.round((ll[1] - BB.w) / (BB.e - BB.w) * (GW - 1));
    var j = Math.round((ll[0] - BB.n) / (BB.s - BB.n) * (GH - 1));
    var id = 0;
    if (i >= 0 && j >= 0 && i < GW && j < GH) id = IDS[j * GW + i];
    if (!id) id = nearestLand(i, j);
    if (id) enterState(id - 1);
  }
  function nearestLand(i, j) {
    for (var r = 1; r <= 6; r++) {
      for (var dj = -r; dj <= r; dj++) for (var di = -r; di <= r; di++) {
        var x = i + di, y = j + dj;
        if (x < 0 || y < 0 || x >= GW || y >= GH) continue;
        if (IDS[y * GW + x] > 0) return IDS[y * GW + x];
      }
    }
    return 0;
  }
  window.__NB3D_PICK = pick;

  // ---------------------------------------------------------------- levels
  var level = 'india', curState = -1, curDistrict = -1;
  var pins = new THREE.Group(); scene.add(pins);
  var street = new THREE.Group(); scene.add(street); street.visible = false;

  var PHASES = ['DETECT', 'CLASSIFY', 'DECIDE', 'NUDGE', 'DEPLOY', 'ACT', 'VERIFY', 'LEDGER'];
  var TYPE_LABEL = {
    FLOODING: 'Urban flooding', AIR_POLLUTION: 'Air pollution', POTHOLES: 'Road condition',
    TRAFFIC: 'Traffic congestion', WATER_CRISIS: 'Water supply', WASTE_MANAGEMENT: 'Solid waste',
    WATER_POLLUTION: 'Water pollution', POWER_OUTAGE: 'Power supply', PUBLIC_HEALTH: 'Public health',
    HEAT_STRESS: 'Heat stress', JUDICIAL_BACKLOG: 'Judicial backlog', STRAY_ANIMALS: 'Stray animals'
  };
  var TYPE_COLOR = {
    FLOODING: 0x3b82f6, AIR_POLLUTION: 0x94a3b8, POTHOLES: 0x6b7280, TRAFFIC: 0xf59e0b,
    WATER_CRISIS: 0x38bdf8, WASTE_MANAGEMENT: 0xa3a341, WATER_POLLUTION: 0x22c55e,
    POWER_OUTAGE: 0xfacc15, PUBLIC_HEALTH: 0xef4444, HEAT_STRESS: 0xf97316,
    JUDICIAL_BACKLOG: 0x8b5cf6, STRAY_ANIMALS: 0xd97706
  };

  function rngFrom(seed) {
    var s = seed >>> 0;
    return function () {
      s ^= s << 13; s >>>= 0; s ^= s >> 17; s ^= s << 5; s >>>= 0;
      return s / 4294967296;
    };
  }

  function districtWorld(di) {
    var d = DISTS[di];
    return ll2w(d[1], d[2]);
  }

  function enterState(si) {
    var st = STATES[si];
    var b = st.b;
    var mid = ll2w((b[0] + b[2]) / 2, (b[1] + b[3]) / 2);
    var span = Math.max(Math.abs(b[2] - b[0]), Math.abs(b[3] - b[1])) * DEGW;
    flyToState({ t: new THREE.Vector3(mid[0], 0, mid[1]), d: Math.max(120, span * 2.6), p: 0.88 }); setFog('state');
    level = 'state'; curState = si;
    buildPins(si);
    hud();
  }

  function buildPins(si) {
    while (pins.children.length) { var o = pins.children.pop(); pins.remove(o); o.geometry.dispose(); o.material.dispose(); }
    var geo = new THREE.ConeGeometry(1.1, 3.2, 6);
    for (var i = 0; i < DISTS.length; i++) {
      if (DISTS[i][3] !== si) continue;
      var p = districtWorld(i);
      var m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0x4a9eed, emissive: 0x123a5a, roughness: 0.5 }));
      m.position.set(p[0], hAt(p[0], p[1]) + 2.4, p[1]);
      m.userData.di = i;
      m.rotation.x = Math.PI;
      pins.add(m);
    }
    pins.visible = true;
  }

  function enterStreet(di) {
    curDistrict = di; level = 'street';
    pins.visible = false;
    terrain.visible = false; water.visible = false;
    buildStreet(di);
    street.visible = true;
    flyToState({ t: new THREE.Vector3(0, 10, 0), d: 190, p: 0.74 }); setFog('street'); outlines.visible = false;
    hud();
  }

  function goBack() {
    if (level === 'street') {
      street.visible = false; terrain.visible = true; water.visible = true; outlines.visible = true;
      level = 'state';
      if (curState >= 0) enterState(curState);
    } else if (level === 'state') {
      pins.visible = false;
      flyToState({ t: new THREE.Vector3(LANDX, 0, LANDZ), d: 1780, p: 0.98 }); setFog('india'); outlines.visible = true;
      level = 'india'; curState = -1;
      hud();
    }
  }

  // ---------------------------------------------------------------- procedural street
  var citizens = [], problems = [], propsGroup = null;
  var MAT = {};
  function mat(k, col, rough, metal, emis) {
    if (!MAT[k]) MAT[k] = new THREE.MeshStandardMaterial({ color: col, roughness: rough || 0.8, metalness: metal || 0.05, emissive: emis || 0x000000 });
    return MAT[k];
  }
  function box(w, h, d, m, x, y, z, parent) {
    var g = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m);
    g.position.set(x, y, z); (parent || street).add(g); return g;
  }

  function buildStreet(di) {
    while (street.children.length) { var o = street.children.pop(); if (o.geometry) o.geometry.dispose(); }
    citizens.length = 0; problems.length = 0;
    var rnd = rngFrom(DISTS[di][4] * 2654435761 + di);
    var asphalt = mat('asphalt', 0x1d2126, 0.95), ground = mat('ground', 0x2e2e28, 1),
        wall = mat('wall', 0xa89e8c, 0.9), wall2 = mat('wall2', 0x8f9aa6, 0.9), wall3 = mat('wall3', 0xc4a882, 0.9), glass = mat('glass', 0x2d4a5e, 0.25, 0.6),
        metal = mat('metal', 0x8b939c, 0.5, 0.7), panel = mat('panel', 0x122444, 0.35, 0.5),
        canopy = mat('canopy', 0x2f6b34, 0.95), trunk = mat('trunk', 0x4a3626, 1),
        wetb = mat('wetb', 0x3f7a3f, 0.8), dryb = mat('dryb', 0x3f5a8a, 0.8),
        paint = mat('paint', 0xe8e2d0, 0.8), road = mat('road', 0x14171b, 0.95);

    var gg = new THREE.Mesh(new THREE.PlaneGeometry(240, 240), ground);
    gg.rotation.x = -Math.PI / 2; street.add(gg);

    for (var i = -3; i <= 2; i++) {
      var rz = i * 44 + 22;
      box(240, 0.12, 9, road, 0, 0.06, rz);
      box(9, 0.12, 240, road, rz, 0.06, 0);
      for (var s = -110; s < 110; s += 12) box(5, 0.04, 0.5, paint, s, 0.14, rz);
    }
    // buildings
    for (var b = 0; b < 46; b++) {
      var bx = (Math.floor(rnd() * 11) - 5) * 22 + (rnd() - 0.5) * 7;
      var bz = (Math.floor(rnd() * 11) - 5) * 22 + (rnd() - 0.5) * 7;
      // keep buildings off the carriageways (which now sit at 22 + k*44)
      var offRoad = function (v) { var m = ((v - 22) % 44 + 44) % 44; return m > 8; };
      if (!offRoad(bx) || !offRoad(bz)) continue;
      var h = 4 + rnd() * 20, w = 6 + rnd() * 9, d = 6 + rnd() * 9;
      var wm = [wall, wall2, wall3][Math.floor(rnd() * 3)];
      box(w, h, d, wm, bx, h / 2, bz);
      box(w * 0.8, h * 0.5, d * 0.2, glass, bx, h * 0.55, bz + d / 2 + 0.02);
    }
    // props: solar smart-poles, EV autos, bins, RWH, trees, bus shelter
    for (var p = 0; p < 9; p++) {
      var px = (rnd() - 0.5) * 180, pz = (rnd() - 0.5) * 180;
      box(0.5, 13, 0.5, metal, px, 6.5, pz);
      box(4.2, 0.25, 1.8, panel, px + 1.2, 13.1, pz);
      box(0.9, 1.1, 0.9, metal, px, 12, pz);
    }
    for (var a = 0; a < 6; a++) {
      var ax = (rnd() - 0.5) * 170, az = (rnd() - 0.5) * 170;
      box(4.2, 2.6, 8, glass, ax, 1.4, az);
      box(3.6, 1.3, 3.4, metal, ax, 3.1, az);
    }
    for (var bi = 0; bi < 5; bi++) {
      var qx = (rnd() - 0.5) * 170, qz = (rnd() - 0.5) * 170;
      box(1.7, 2.6, 1.7, wetb, qx - 0.9, 1.3, qz);
      box(1.7, 2.6, 1.7, dryb, qx + 0.9, 1.3, qz);
      box(4, 0.25, 2, metal, qx, 2.8, qz);
    }
    for (var t = 0; t < 14; t++) {
      var tx = (rnd() - 0.5) * 200, tz = (rnd() - 0.5) * 200;
      box(0.9, 7, 0.9, trunk, tx, 3.5, tz);
      var sp = 4 + rnd() * 3;
      box(sp, sp * 0.8, sp, canopy, tx, 8, tz);
      box(sp * 0.7, sp * 0.6, sp * 0.7, canopy, tx + 1, 10, tz - 1);
    }
    box(11, 0.4, 4, metal, 30, 6.4, -20);
    box(0.5, 6, 0.5, metal, 25.5, 3, -18.5); box(0.5, 6, 0.5, metal, 34.5, 3, -18.5);
    box(10.4, 3.2, 0.3, glass, 30, 4.6, -18.4);

    // citizens walking the grid
    for (var ci = 0; ci < 22; ci++) {
      var cm = new THREE.Mesh(new THREE.CapsuleGeometry(0.42, 1.1, 4, 8),
        new THREE.MeshStandardMaterial({ color: new THREE.Color().setHSL(rnd(), 0.42, 0.55), roughness: 0.9 }));
      var tx2 = (Math.floor(rnd() * 8) - 4) * 22, tz2 = (Math.floor(rnd() * 8) - 4) * 22;
      cm.position.set(tx2, 1, tz2);
      cm.userData = { gx: (Math.floor(rnd() * 8) - 4) * 22, gz: (Math.floor(rnd() * 8) - 4) * 22, sp: 3 + rnd() * 4 };
      street.add(cm); citizens.push(cm);
    }

    // problems from the embedded corpus for this district (fallback: nearest district's)
    var mine = [];
    for (var e = 0; e < EVENTS.length; e++) if (EVENTS[e][1] === di) mine.push(EVENTS[e]);
    if (!mine.length) for (var e2 = 0; e2 < 18; e2++) mine.push([Math.floor(rnd() * 12), di, 30 + Math.floor(rnd() * 60)]);
    for (var k = 0; k < Math.min(8, mine.length); k++) {
      var ev = mine[k];
      var type = TYPES[ev[0]];
      var pos = [(rnd() - 0.5) * 150, (rnd() - 0.5) * 150];
      var mk = new THREE.Mesh(new THREE.CylinderGeometry(2.4, 2.4, 0.6, 14),
        new THREE.MeshStandardMaterial({ color: TYPE_COLOR[type], emissive: TYPE_COLOR[type], emissiveIntensity: 0.5, roughness: 0.6 }));
      mk.position.set(pos[0], 0.4, pos[1]);
      mk.userData = { type: type, sev: ev[2] / 100, di: di, idx: k, resolved: false };
      street.add(mk);
      problems.push(mk);
    }
    if (problems.length) selectProblem(problems[0]);
  }

  // ---------------------------------------------------------------- fix chains
  var activeChain = null, ledger = [], telemetry = [];
  var METRIC = { FLOODING: ['water_level_mm', 240, 20], AIR_POLLUTION: ['pm25_ugm3', 180, 60],
    POTHOLES: ['pothole_mm', 74, 0], TRAFFIC: ['queue_m', 220, 90], WATER_CRISIS: ['pressure_bar', 0.8, 1.6],
    WASTE_MANAGEMENT: ['bin_fill_pct', 96, 15], WATER_POLLUTION: ['do_mgl', 2.1, 5.0],
    POWER_OUTAGE: ['meters_down', 11, 0], PUBLIC_HEALTH: ['cases_index', 3.4, 0.9],
    HEAT_STRESS: ['wbgt_c', 34.2, 30.1], JUDICIAL_BACKLOG: ['days_to_disposal', 1140, 300],
    STRAY_ANIMALS: ['sightings', 14, 2] };
  var selected = null, selectedProblem = null;

  function selectProblem(m) { selectedProblem = m; hud(); }

  function runChain(m) {
    if (!m || activeChain || m.userData.resolved) return;
    var type = m.userData.type, mm = METRIC[type] || ['severity', 100, 10];
    activeChain = { m: m, type: type, phase: -1, t: 0, dur: 1.15, attempts: 1, metric: mm,
                    actors: [], passed: null, start: performance.now() };
    m.material.emissiveIntensity = 1.4;
    hud();
  }

  function spawnActor(kind, at) {
    var g;
    if (kind === 'SENSOR') {
      g = new THREE.Mesh(new THREE.RingGeometry(0.8, 1.0, 24),
        new THREE.MeshBasicMaterial({ color: 0x5eead4, side: THREE.DoubleSide, transparent: true, opacity: 0.9 }));
      g.rotation.x = -Math.PI / 2; g.position.set(at.x, 0.6, at.z);
    } else if (kind === 'DRONE') {
      g = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.6, 2.2), new THREE.MeshStandardMaterial({ color: 0xcfd6dd, emissive: 0x223344 }));
      g.position.set(at.x - 18, 26, at.z - 18);
      g.userData.hover = true;
    } else if (kind === 'BOLLARD') {
      g = new THREE.Mesh(new THREE.CylinderGeometry(0.55, 0.55, 3, 10), new THREE.MeshStandardMaterial({ color: 0xf5c542, emissive: 0x3a2c00 }));
      g.position.set(at.x + 3, -1.5, at.z);
      g.userData.rise = true;
    } else if (kind === 'PAVER') {
      g = new THREE.Mesh(new THREE.BoxGeometry(5, 1.6, 3), new THREE.MeshStandardMaterial({ color: 0xf59e0b, emissive: 0x3a2200 }));
      g.position.set(at.x - 10, 1, at.z);
      g.userData.sweep = true;
    } else {
      g = new THREE.Mesh(new THREE.PlaneGeometry(6, 3),
        new THREE.MeshBasicMaterial({ color: 0x4a9eed, transparent: true, opacity: 0.85, side: THREE.DoubleSide }));
      g.position.set(at.x, 7, at.z);
      g.userData.nudge = true;
    }
    street.add(g);
    return g;
  }
  var ACTOR_OF = ['SENSOR', 'SENSOR', 'NUDGE', 'NUDGE', 'DRONE', 'PAVER', 'SENSOR', 'SENSOR'];

  function stepChain(dt) {
    if (!activeChain) return;
    activeChain.t += dt;
    if (activeChain.t < activeChain.dur) return;
    activeChain.t = 0;
    activeChain.phase++;
    var ac = activeChain, at = ac.m.position;

    // retire the previous actor
    for (var i = street.children.length - 1; i >= 0; i--) {
      var o = street.children[i];
      if (o.userData && o.userData.actor) { street.remove(o); if (o.geometry) o.geometry.dispose(); }
    }

    if (ac.phase >= PHASES.length) {
      var verified = ac.passed !== false;
      ac.m.userData.resolved = verified;
      if (verified) { ac.m.material.color.set(0x22c55e); ac.m.material.emissive.set(0x0d3b22); }
      else { ac.m.material.color.set(0xef4444); ac.m.material.emissive.set(0x3b0d0d); }
      ledger.unshift({ type: ac.type, metric: ac.metric[0], before: ac.metric[1],
                       after: verified ? ac.metric[2] : ac.metric[1], verified: verified,
                       attempts: ac.attempts });
      if (ledger.length > 40) ledger.pop();
      log('fix.complete', { type: ac.type, metric: ac.metric[0], verified: verified });
      activeChain = null;
      hud(); return;
    }

    var kind = ACTOR_OF[ac.phase];
    var actor = spawnActor(kind, at);
    actor.userData.actor = true;
    ac.actor = actor;

    if (ac.phase === 6) {
      // verification is a real check, and it can fail once
      ac.passed = Math.random() < 0.86 || ac.attempts > 1;
      log('fix.verify', { type: ac.type, passed: ac.passed, attempt: ac.attempts });
      if (!ac.passed) { ac.attempts++; ac.phase = 4; }
    } else {
      log('fix.step', { type: ac.type, phase: PHASES[ac.phase] });
    }
    hud();
  }

  function animateActors(dt, time) {
    for (var i = 0; i < street.children.length; i++) {
      var o = street.children[i];
      if (!o.userData || !o.userData.actor) continue;
      if (o.geometry.type === 'RingGeometry') {
        var s = 1 + (o.userData.k || 0) * 6;
        o.userData.k = (o.userData.k || 0) + dt * 1.2;
        if (o.userData.k > 1) o.userData.k = 0;
        o.scale.set(s, s, s);
        o.material.opacity = 0.9 * (1 - o.userData.k);
      } else if (o.userData.hover) {
        var tx = o.position.x + (activeChain ? (activeChain.m.position.x - o.position.x) : 0) * dt * 1.4;
        var tz = o.position.z + (activeChain ? (activeChain.m.position.z - o.position.z) : 0) * dt * 1.4;
        o.position.x = tx; o.position.z = tz;
        o.position.y = 20 + Math.sin(time * 3) * 1.2;
      } else if (o.userData.rise) {
        o.position.y = Math.min(1.5, o.position.y + dt * 3);
      } else if (o.userData.sweep) {
        o.position.x += dt * 9;
      } else if (o.userData.nudge) {
        o.position.y = 7 + Math.sin(time * 5) * 0.6;
      }
    }
  }

  // ---------------------------------------------------------------- lighting presets
  var PRESETS = {
    'Golden Hour': { sun: 0xffd9a0, si: 1.45, el: 12, az: 112, amb: 0x6b6a5f, ai: 0.55, fog: 0xd8c4a0, near: 260, far: 1500, bg: 0x1a1a24, exp: 1.05 },
    'Midday': { sun: 0xfff6e8, si: 1.75, el: 62, az: 140, amb: 0x9fb4cf, ai: 0.75, fog: 0xbcd0e4, near: 600, far: 2600, bg: 0x101722, exp: 1.0 },
    'Monsoon': { sun: 0xb9cfe0, si: 0.85, el: 38, az: 205, amb: 0x7b8a94, ai: 0.9, fog: 0x8fa0a8, near: 160, far: 1100, bg: 0x121a1e, exp: 0.95 },
    'Night': { sun: 0x5a78c8, si: 0.30, el: 28, az: 300, amb: 0x1b2440, ai: 0.45, fog: 0x0a1020, near: 200, far: 1300, bg: 0x05080f, exp: 0.8 }
  };
  var presetNames = Object.keys(PRESETS), presetIdx = 0;
  function setFog(lvl) {
    var p = PRESETS[presetNames[presetIdx]];
    var near, far;
    if (lvl === 'india') { near = 1500; far = 5200; }
    else if (lvl === 'state') { near = 320; far = 2400; }
    else { near = 90; far = 520; }
    scene.fog = new THREE.Fog(p.fog, near, far);
  }

  function applyPreset(name) {
    var p = PRESETS[name];
    sun.color.setHex(p.sun); sun.intensity = p.si;
    var el = p.el * Math.PI / 180, az = p.az * Math.PI / 180;
    sun.position.set(Math.cos(el) * Math.sin(az) * 400, Math.sin(el) * 400, Math.cos(el) * Math.cos(az) * 400);
    hemi.color.setHex(p.amb); hemi.intensity = p.ai;
    setFog(level);
    scene.background = new THREE.Color(p.bg);
    renderer.toneMappingExposure = p.exp;
    document.getElementById('tod').textContent = name.toUpperCase();
    log('lighting.preset', { preset: name });
  }

  // ---------------------------------------------------------------- observer (read-only view)
  function log(kind, extra) {
    telemetry.unshift({ t: performance.now() / 1000, kind: kind, extra: extra || {} });
    if (telemetry.length > 200) telemetry.pop();
  }

  // ---------------------------------------------------------------- HUD
  function hud() {
    var bc = document.getElementById('bc');
    if (level === 'india') bc.textContent = 'India';
    else if (level === 'state') bc.textContent = 'India / ' + STATES[curState].n;
    else bc.textContent = 'India / ' + STATES[curState].n + ' / ' + DISTS[curDistrict][0];

    var lp = document.getElementById('list');
    if (level !== 'street') {
      lp.innerHTML = level === 'india'
        ? '<div class="hint">Tap the relief map to enter a state.<br>Drag to orbit, pinch to zoom.</div>'
        : '<div class="hint">' + STATES[curState].nd + ' districts. Tap a blue pin to drop into the street.</div>';
    } else {
      var rows = '';
      for (var i = 0; i < problems.length; i++) {
        var m = problems[i], u = m.userData;
        rows += '<div class="row' + (m === selectedProblem ? ' sel' : '') + '" data-i="' + i + '">' +
          '<span class="dot" style="background:#' + TYPE_COLOR[u.type].toString(16).padStart(6, '0') + '"></span>' +
          '<span class="nm">' + TYPE_LABEL[u.type] + '</span>' +
          '<span class="sev">' + u.sev.toFixed(2) + '</span>' +
          (u.resolved ? '<span class="ok">fixed</span>' : '') + '</div>';
      }
      lp.innerHTML = rows || '<div class="hint">No problems here.</div>';
      var els = lp.querySelectorAll('.row');
      for (var k = 0; k < els.length; k++) {
        els[k].addEventListener('click', (function (n) {
          return function () { selectProblem(problems[n]); };
        })(parseInt(els[k].getAttribute('data-i'), 10)));
      }
    }

    var ch = document.getElementById('chain');
    if (activeChain) {
      var ac = activeChain, mm = ac.metric;
      ch.innerHTML = '<div class="chh">CIVIC OS · ' + TYPE_LABEL[ac.type] + '</div>' +
        '<div class="ph">' + PHASES.map(function (p, i) {
          return '<span class="chip' + (i <= ac.phase ? ' on' : '') + '">' + p + '</span>';
        }).join('') + '</div>' +
        '<div class="ba"><span class="bad">' + mm[0] + ' ' + mm[1] + '</span> → <span class="good">' + mm[2] + '</span></div>';
    } else if (selectedProblem) {
      var u2 = selectedProblem.userData, mm2 = METRIC[u2.type] || ['severity', 100, 10];
      ch.innerHTML = '<div class="chh">SELECTED · ' + TYPE_LABEL[u2.type] + '</div>' +
        '<div class="ba"><span class="bad">' + mm2[0] + ' ' + mm2[1] + '</span> → <span class="good">' + mm2[2] + '</span></div>' +
        '<button id="run">' + (u2.resolved ? 'Replay fix chain' : 'Run fix chain') + '</button>';
      var rb = document.getElementById('run');
      if (rb) rb.addEventListener('click', function () { selectedProblem.userData.resolved = false; runChain(selectedProblem); });
    } else {
      ch.innerHTML = '<div class="hint">Select a problem to see its fix chain.</div>';
    }

    diag();
    var ob = document.getElementById('obsbody');
    var verified = ledger.filter(function (l) { return l.verified; }).length;
    var failed = ledger.length - verified;
    ob.innerHTML =
      '<div class="kpis">' +
      kpi('CHAINS', ledger.length) + kpi('VERIFIED', verified, 'ok') + kpi('FAILED', failed, failed ? 'bad' : '') +
      kpi('TELEMETRY', telemetry.length) + '</div>' +
      '<div class="lg">' + (ledger.slice(0, 6).map(function (l) {
        return '<div class="lrow"><span>' + TYPE_LABEL[l.type] + '</span><span>' + l.metric + ' ' +
          l.before + '→' + l.after + '</span><span class="' + (l.verified ? 'ok' : 'bad') + '">' +
          (l.verified ? 'verified' : 'UNVERIFIED') + '</span></div>';
      }).join('') || '<div class="hint">No fixes yet.</div>') + '</div>' +
      '<div class="badge">READ-ONLY · no write path into the sim</div>';
  }
  function diag() {
    var el = document.getElementById('diag');
    if (!el) return;
    el.textContent = JSON.stringify({
      level: level, streetKids: street.children.length, visible: street.visible,
      dist: Math.round(rig.dist), pol: +rig.pol.toFixed(2), problems: problems.length,
      citizens: citizens.length, pins: pins.children.length, terr: terrain.visible
    });
  }

  function kpi(k, v, cls) {
    return '<div class="kpi"><div class="kk">' + k + '</div><div class="kv ' + (cls || '') + '">' + v + '</div></div>';
  }

  // ---------------------------------------------------------------- loop
  var last = performance.now();
  function resize() {
    var w = canvas.clientWidth || window.innerWidth, h = canvas.clientHeight || window.innerHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h; camera.updateProjectionMatrix();
  }
  window.addEventListener('resize', resize);

  function frame(now) {
    var dt = Math.min(0.05, (now - last) / 1000); last = now;
    var t = now / 1000;
    updateFly(dt);
    applyCam();
    animateActors(dt, t);
    stepChain(dt);

    for (var i = 0; i < citizens.length; i++) {
      var cm = citizens[i], u = cm.userData;
      var dx = u.gx - cm.position.x, dz = u.gz - cm.position.z;
      var d = Math.hypot(dx, dz);
      if (d < 2) { u.gx = (Math.floor(Math.random() * 8) - 4) * 22; u.gz = (Math.floor(Math.random() * 8) - 4) * 22; }
      else { cm.position.x += dx / d * u.sp * dt; cm.position.z += dz / d * u.sp * dt; cm.rotation.y = Math.atan2(dx, dz); }
    }
    for (var p = 0; p < problems.length; p++) {
      var pr = problems[p];
      if (!pr.userData.resolved) pr.material.emissiveIntensity = 0.4 + 0.35 * (0.5 + 0.5 * Math.sin(t * 2.2 + p));
    }
    water.position.y = -0.7 + Math.sin(t * 0.6) * 0.05;
    renderer.render(scene, camera);
    requestAnimationFrame(frame);
  }

  // ---------------------------------------------------------------- boot
  document.getElementById('back').addEventListener('click', goBack);
  document.getElementById('todbtn').addEventListener('click', function () {
    presetIdx = (presetIdx + 1) % presetNames.length;
    applyPreset(presetNames[presetIdx]);
  });
  document.getElementById('tabchain').addEventListener('click', function () { setTab('chain'); });
  document.getElementById('tabobs').addEventListener('click', function () { setTab('obs'); });
  function setTab(w) {
    document.getElementById('chain').style.display = w === 'chain' ? 'block' : 'none';
    document.getElementById('obsbody').style.display = w === 'obs' ? 'block' : 'none';
    document.getElementById('tabchain').classList.toggle('on', w === 'chain');
    document.getElementById('tabobs').classList.toggle('on', w === 'obs');
  }

  applyPreset('Golden Hour');
  resize();
  (function () {
    var h = (location.hash || '').replace('#', '');
    var m = /s=(\d+)/.exec(h), d = /d=(\d+)/.exec(h);
    if (d) { var di = parseInt(d[1], 10); if (DISTS[di]) { enterState(DISTS[di][3]); enterStreet(di); } }
    else if (m) { var si = parseInt(m[1], 10); if (STATES[si]) enterState(si); }
  })();
  log('session.start', { events: EVENTS.length, districts: DISTS.length });
  hud();
  requestAnimationFrame(frame);

  // test hooks
  window.__NB3D = { enterState: enterState, enterStreet: enterStreet, goBack: goBack,
                    runChain: runChain, state: function () { return { level: level, state: curState, district: curDistrict }; } };
})();
