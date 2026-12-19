// MELTS 3D world: a cozy study room with a window onto the cosmos, a day/night
// toggle, and tilting 3D cards. The UI works even if WebGL or the CDN is missing;
// the page then keeps the existing cosmic background.
const THREE_URL = 'https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js';
const root = document.documentElement;
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
const finePointer = matchMedia('(hover: hover) and (pointer: fine)');
const currentTheme = () => (root.dataset.theme === 'day' ? 'day' : 'night');

/* ---------- Day / night toggle ---------- */
function setTheme(theme) {
  root.dataset.theme = theme;
  try { localStorage.setItem('melts-theme', theme); } catch (_) { /* private mode */ }
  document.querySelectorAll('[data-theme-choice]').forEach((button) => {
    button.setAttribute('aria-pressed', String(button.dataset.themeChoice === theme));
  });
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.content = theme === 'day' ? '#3c261a' : '#0e0a1e';
  window.dispatchEvent(new CustomEvent('melts-theme', { detail: theme }));
}

function buildToggle() {
  const toggle = document.createElement('div');
  toggle.className = 'theme-toggle';
  toggle.setAttribute('role', 'group');
  toggle.setAttribute('aria-label', 'Color theme');
  toggle.innerHTML =
    '<button type="button" data-theme-choice="day"><span aria-hidden="true">☀</span>Day</button>' +
    '<button type="button" data-theme-choice="night"><span aria-hidden="true">☾</span>Night</button>';
  toggle.addEventListener('click', (event) => {
    const button = event.target.closest('[data-theme-choice]');
    if (button) setTheme(button.dataset.themeChoice);
  });

  const header = document.querySelector('.site-header');
  if (header && getComputedStyle(header).display !== 'none') {
    let actions = header.querySelector('.user-actions');
    if (!actions) {
      actions = document.createElement('div');
      actions.className = 'user-actions';
      header.appendChild(actions);
    }
    actions.prepend(toggle);
  } else {
    toggle.classList.add('is-floating');
    document.body.appendChild(toggle);
  }
  setTheme(currentTheme());
}

/* ---------- Tilting 3D cards ---------- */
const TILT_SELECTOR = [
  '.info-card', '.feature-item', '.panel-card', '.stat-card', '.member-card',
  '.department-card', '.impact-stat', '.impact-secondary article', '.involved-card',
].join(',');

function enableTilt() {
  document.addEventListener('pointermove', (event) => {
    if (!finePointer.matches || reduceMotion.matches) return;
    const card = event.target.closest(TILT_SELECTOR);
    if (!card) return;
    const rect = card.getBoundingClientRect();
    const x = (event.clientX - rect.left) / rect.width;
    const y = (event.clientY - rect.top) / rect.height;
    card.style.setProperty('--ry', `${((x - 0.5) * 12).toFixed(2)}deg`);
    card.style.setProperty('--rx', `${((0.5 - y) * 10).toFixed(2)}deg`);
    card.style.setProperty('--mx', `${(x * 100).toFixed(1)}%`);
    card.style.setProperty('--my', `${(y * 100).toFixed(1)}%`);
  });
  document.addEventListener('pointerout', (event) => {
    const card = event.target.closest(TILT_SELECTOR);
    if (!card || card.contains(event.relatedTarget)) return;
    ['--rx', '--ry', '--mx', '--my'].forEach((name) => card.style.removeProperty(name));
  });
}

/* ---------- The 3D room ---------- */
async function buildWorld() {
  let THREE;
  try { THREE = await import(THREE_URL); } catch (_) { return; }

  const canvas = document.createElement('canvas');
  canvas.id = 'world-3d';
  canvas.setAttribute('aria-hidden', 'true');
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'low-power' });
  } catch (_) { return; }
  document.body.prepend(canvas);
  root.classList.add('has-3d');

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 120);
  const lookTarget = new THREE.Vector3(0, 2.7, -4);

  // Everything that changes between day and night registers here.
  const tones = [];
  const tone = (target, key, night, day) => {
    tones.push({ target, key, night: new THREE.Color(night), day: new THREE.Color(day) });
  };
  const levels = [];
  const level = (target, key, night, day) => levels.push({ target, key, night, day });

  const clay = (color, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.78, metalness: 0, ...extra });
  const glow = (color, intensity = 1.6) => new THREE.MeshStandardMaterial({
    color, emissive: color, emissiveIntensity: intensity, roughness: 0.4,
  });
  const add = (mesh, { cast = true, receive = true } = {}, parent = scene) => {
    mesh.castShadow = cast;
    mesh.receiveShadow = receive;
    parent.add(mesh);
    return mesh;
  };
  const box = (w, h, d, material, x, y, z, parent) => {
    const mesh = add(new THREE.Mesh(new THREE.BoxGeometry(w, h, d), material), {}, parent);
    mesh.position.set(x, y, z);
    return mesh;
  };
  const canvasTexture = (width, height, draw) => {
    const c = document.createElement('canvas');
    c.width = width; c.height = height;
    draw(c.getContext('2d'), width, height);
    const texture = new THREE.CanvasTexture(c);
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.anisotropy = 4;
    return texture;
  };

  /* Sky outside the window */
  const skyUniforms = {
    top: { value: new THREE.Color() },
    bottom: { value: new THREE.Color() },
  };
  tone(skyUniforms.top, 'value', '#0a0926', '#7fb8f2');
  tone(skyUniforms.bottom, 'value', '#3b2a72', '#ffd8c4');
  const sky = new THREE.Mesh(
    new THREE.PlaneGeometry(60, 30),
    new THREE.ShaderMaterial({
      uniforms: skyUniforms,
      depthWrite: false,
      vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
      fragmentShader: 'uniform vec3 top;\nuniform vec3 bottom;\nvarying vec2 vUv;\nvoid main() {\n  gl_FragColor = vec4(mix(bottom, top, smoothstep(0.3, 0.6, vUv.y)), 1.0);\n  #include <colorspace_fragment>\n}',
    }),
  );
  sky.position.set(0, 6, -16);
  scene.add(sky);

  const starGeometry = new THREE.BufferGeometry();
  const starPositions = [];
  for (let i = 0; i < 420; i += 1) {
    starPositions.push((Math.random() - 0.5) * 34, Math.random() * 15 + 0.5, -15 + Math.random() * 1.5);
  }
  starGeometry.setAttribute('position', new THREE.Float32BufferAttribute(starPositions, 3));
  const starMaterial = new THREE.PointsMaterial({ color: '#f4ecff', size: 0.09, transparent: true, depthWrite: false });
  level(starMaterial, 'opacity', 1, 0);
  scene.add(new THREE.Points(starGeometry, starMaterial));

  const moonMaterial = new THREE.MeshBasicMaterial({ color: '#fff4d6', transparent: true });
  level(moonMaterial, 'opacity', 1, 0);
  const moon = new THREE.Mesh(new THREE.SphereGeometry(0.85, 40, 24), moonMaterial);
  moon.position.set(2.7, 5.9, -13);
  scene.add(moon);
  const halo = new THREE.Mesh(
    new THREE.CircleGeometry(1.9, 48),
    new THREE.MeshBasicMaterial({ color: '#b9a6ff', transparent: true, opacity: 0.18, depthWrite: false }),
  );
  halo.position.set(2.7, 5.9, -13.2);
  level(halo.material, 'opacity', 0.2, 0);
  scene.add(halo);

  const sunMaterial = new THREE.MeshBasicMaterial({ color: '#ffe6a3', transparent: true });
  level(sunMaterial, 'opacity', 0, 1);
  const sun = new THREE.Mesh(new THREE.SphereGeometry(1, 40, 24), sunMaterial);
  sun.position.set(-2.4, 6, -13);
  scene.add(sun);
  const sunHalo = new THREE.Mesh(
    new THREE.CircleGeometry(2.4, 48),
    new THREE.MeshBasicMaterial({ color: '#fff1c9', transparent: true, depthWrite: false }),
  );
  sunHalo.position.set(-2.4, 6, -13.2);
  level(sunHalo.material, 'opacity', 0, 0.35);
  scene.add(sunHalo);

  // A ringed planet: the MELTS universe peeking in.
  const planet = new THREE.Group();
  const planetMaterial = clay('#b48cff', { roughness: 0.55, emissive: '#5b3fa8', emissiveIntensity: 0.35 });
  tone(planetMaterial, 'color', '#b48cff', '#f2a7c8');
  planet.add(new THREE.Mesh(new THREE.SphereGeometry(0.75, 40, 24), planetMaterial));
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(1.25, 0.07, 12, 72),
    clay('#ffd98a', { emissive: '#7a5a20', emissiveIntensity: 0.3 }),
  );
  ring.rotation.x = Math.PI / 2.3;
  planet.add(ring);
  planet.position.set(-2.9, 3.4, -12);
  planet.rotation.z = 0.35;
  scene.add(planet);

  // Rolling hills on the horizon.
  [[-5.5, -4.4, -12.5, 6, '#2c2560', '#9fd3a8'], [4.5, -4.9, -12, 6.2, '#251f52', '#86c49a'], [0, -6.2, -11, 7, '#352b6e', '#b6e0b0']]
    .forEach(([x, y, z, r, night, day]) => {
      const material = clay(night, { flatShading: true });
      tone(material, 'color', night, day);
      const hill = new THREE.Mesh(new THREE.IcosahedronGeometry(r, 2), material);
      hill.position.set(x, y, z);
      scene.add(hill);
    });

  // Soft clouds for the daytime sky.
  const cloudMaterial = new THREE.MeshStandardMaterial({ color: '#ffffff', roughness: 1, transparent: true, emissive: '#ffffff', emissiveIntensity: 0.25 });
  level(cloudMaterial, 'opacity', 0, 0.95);
  const clouds = [[-1, 4.6, -12.4], [3.6, 3.7, -12.6], [-4.2, 5.4, -12.8]].map(([x, y, z]) => {
    const cloud = new THREE.Group();
    [[0, 0, 0.55], [0.55, 0.12, 0.45], [-0.55, 0.05, 0.4], [0.2, 0.35, 0.42]].forEach(([cx, cy, r]) => {
      const puff = new THREE.Mesh(new THREE.SphereGeometry(r, 20, 14), cloudMaterial);
      puff.position.set(cx, cy, 0);
      cloud.add(puff);
    });
    cloud.position.set(x, y, z);
    cloud.userData.baseX = x;
    scene.add(cloud);
    return cloud;
  });

  /* The room */
  const wallMaterial = clay('#3b2d5c');
  tone(wallMaterial, 'color', '#3a2c5e', '#f4d9c6');
  const trimMaterial = clay('#2a1f44');
  tone(trimMaterial, 'color', '#2a1f46', '#c9906a');
  const woodMaterial = clay('#6b4a7a');
  tone(woodMaterial, 'color', '#5c4170', '#b9825a');

  const planks = canvasTexture(512, 512, (ctx, w, h) => {
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, w, h);
    for (let row = 0; row < 8; row += 1) {
      const y = row * (h / 8);
      ctx.fillStyle = row % 2 ? '#f1ece8' : '#fbf8f5';
      ctx.fillRect(0, y, w, h / 8);
      ctx.fillStyle = 'rgba(70,40,30,.35)';
      ctx.fillRect(0, y, w, 3);
      const offset = (row * 137) % w;
      ctx.fillRect(offset, y, 3, h / 8);
      ctx.fillRect((offset + w / 2) % w, y, 3, h / 8);
    }
  });
  planks.wrapS = planks.wrapT = THREE.RepeatWrapping;
  planks.repeat.set(3, 3);
  const floorMaterial = clay('#5a3f66', { map: planks });
  tone(floorMaterial, 'color', '#5b4068', '#d29a6c');
  const floor = add(new THREE.Mesh(new THREE.PlaneGeometry(13, 13), floorMaterial), { cast: false });
  floor.rotation.x = -Math.PI / 2;
  floor.position.set(0, 0, 2.4);

  const ceiling = add(new THREE.Mesh(new THREE.PlaneGeometry(13, 13), wallMaterial), { cast: false });
  ceiling.rotation.x = Math.PI / 2;
  ceiling.position.set(0, 6.4, 2.4);
  [-1.5, 1.5].forEach((z) => box(12.4, 0.3, 0.35, trimMaterial, 0, 6.25, z));

  [-6.2, 6.2].forEach((x) => {
    const side = add(new THREE.Mesh(new THREE.PlaneGeometry(13, 6.4), wallMaterial), { cast: false });
    side.rotation.y = x < 0 ? Math.PI / 2 : -Math.PI / 2;
    side.position.set(x, 3.2, 2.4);
  });

  // Back wall, built around a big window opening (x -2.7..2.7, y 1.6..5.1).
  const wallZ = -4;
  box(3.5, 6.4, 0.3, wallMaterial, -4.45, 3.2, wallZ);
  box(3.5, 6.4, 0.3, wallMaterial, 4.45, 3.2, wallZ);
  box(5.4, 1.6, 0.3, wallMaterial, 0, 0.8, wallZ);
  box(5.4, 1.3, 0.3, wallMaterial, 0, 5.75, wallZ);
  box(12.4, 0.35, 0.12, trimMaterial, 0, 0.17, wallZ + 0.2); // skirting board

  // Window frame and panes.
  box(6, 0.18, 0.7, woodMaterial, 0, 1.6, wallZ + 0.2);
  box(5.8, 0.16, 0.3, woodMaterial, 0, 5.1, wallZ);
  [-2.75, 2.75].forEach((x) => box(0.16, 3.6, 0.3, woodMaterial, x, 3.35, wallZ));
  box(0.1, 3.5, 0.12, woodMaterial, 0, 3.35, wallZ);
  box(5.4, 0.1, 0.12, woodMaterial, 0, 3.35, wallZ);
  const glass = new THREE.Mesh(
    new THREE.PlaneGeometry(5.4, 3.5),
    new THREE.MeshPhysicalMaterial({ color: '#ffffff', transparent: true, opacity: 0.06, roughness: 0.05, depthWrite: false }),
  );
  glass.position.set(0, 3.35, wallZ - 0.02);
  scene.add(glass);

  // Curtains, gathered at each side.
  const curtainMaterial = clay('#7a5bc2', { side: THREE.DoubleSide });
  tone(curtainMaterial, 'color', '#6d52b4', '#e88fa8');
  const curtains = [-3.25, 3.25].map((x) => {
    const geometry = new THREE.CylinderGeometry(0.32, 0.5, 4.6, 16, 6, true);
    const curtain = add(new THREE.Mesh(geometry, curtainMaterial));
    curtain.position.set(x, 3.25, wallZ + 0.4);
    curtain.scale.z = 0.4;
    return curtain;
  });
  box(7.2, 0.08, 0.08, trimMaterial, 0, 5.55, wallZ + 0.4);

  // Framed pieces on the back wall.
  const sign = canvasTexture(512, 320, (ctx, w, h) => {
    const g = ctx.createLinearGradient(0, 0, w, h);
    g.addColorStop(0, '#2c2150'); g.addColorStop(1, '#4a2d58');
    ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
    ctx.textAlign = 'center';
    ctx.fillStyle = '#ffe7a6';
    ctx.font = 'bold 128px Georgia, serif';
    ctx.fillText('MELTS', w / 2, h / 2 + 30);
    ctx.font = '600 26px Georgia, serif';
    ctx.fillStyle = '#d9c9ff';
    ctx.fillText('learn · build · lead', w / 2, h / 2 + 86);
    ['#ff8fb1', '#8fd0ff', '#ffd27a', '#8fe0b0', '#c9a6ff'].forEach((c, i) => {
      ctx.fillStyle = c;
      ctx.beginPath(); ctx.arc(w / 2 - 120 + i * 60, 56, 12, 0, Math.PI * 2); ctx.fill();
    });
  });
  const starMap = canvasTexture(320, 400, (ctx, w, h) => {
    ctx.fillStyle = '#16133a'; ctx.fillRect(0, 0, w, h);
    const points = [[60, 80], [130, 120], [200, 90], [250, 170], [180, 230], [110, 300], [220, 330]];
    ctx.strokeStyle = 'rgba(200,180,255,.7)'; ctx.lineWidth = 3;
    ctx.beginPath(); points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); ctx.stroke();
    ctx.fillStyle = '#fff6d6';
    points.forEach(([x, y]) => { ctx.beginPath(); ctx.arc(x, y, 7, 0, Math.PI * 2); ctx.fill(); });
    for (let i = 0; i < 60; i += 1) ctx.fillRect(Math.random() * w, Math.random() * h, 2, 2);
  });
  [[sign, -4.35, 3.7, 2.1, 1.3], [starMap, 4.35, 3.6, 1.3, 1.6]].forEach(([map, x, y, w, h]) => {
    box(w + 0.22, h + 0.22, 0.1, woodMaterial, x, y, wallZ + 0.2);
    const art = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshStandardMaterial({ map, roughness: 0.6 }));
    art.position.set(x, y, wallZ + 0.26);
    scene.add(art);
  });

  /* Desk and the things on it */
  const deskMaterial = clay('#7a5534');
  tone(deskMaterial, 'color', '#6a4a7c', '#a86f45');
  const deskY = 1.32;
  box(4.6, 0.14, 1.3, deskMaterial, 0, deskY, -3.05);
  [[-2.15, -3.55], [2.15, -3.55], [-2.15, -2.5], [2.15, -2.5]].forEach(([x, z]) => box(0.12, deskY, 0.12, deskMaterial, x, deskY / 2, z));
  box(1.2, 0.5, 1.1, deskMaterial, 1.5, 0.95, -3.05); // drawer
  const knob = new THREE.Mesh(new THREE.SphereGeometry(0.05, 12, 8), glow('#ffd27a', 0.3));
  knob.position.set(1.5, 0.95, -2.48);
  scene.add(knob);
  const top = deskY + 0.07;

  // Books in the five division colours.
  const division = ['#ff8fb1', '#7fc4ff', '#ffcf6e', '#7fe0a8', '#b993ff'];
  division.forEach((color, i) => {
    const book = box(0.95 - i * 0.06, 0.13, 0.66, clay(color, { roughness: 0.6 }), -1.55, top + 0.065 + i * 0.13, -3.05);
    book.rotation.y = (i % 2 ? 1 : -1) * 0.12 * (i + 1) * 0.5;
  });

  // Desk lamp.
  const lampMetal = clay('#e8d9ff', { metalness: 0.2, roughness: 0.4 });
  tone(lampMetal, 'color', '#cdb8ff', '#ffe0b0');
  const lamp = new THREE.Group();
  add(new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.3, 0.07, 24), lampMetal), {}, lamp);
  const arm = add(new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 0.95, 10), lampMetal), {}, lamp);
  arm.position.set(0.12, 0.46, 0); arm.rotation.z = -0.28;
  const shade = add(new THREE.Mesh(new THREE.ConeGeometry(0.32, 0.38, 28, 1, true), new THREE.MeshStandardMaterial({ color: '#ffb46b', side: THREE.DoubleSide, roughness: 0.5, emissive: '#ff9a4a', emissiveIntensity: 0.25 })), {}, lamp);
  shade.position.set(0.3, 0.92, 0); shade.rotation.z = -0.5;
  const bulbMaterial = glow('#fff0c2', 2);
  level(bulbMaterial, 'emissiveIntensity', 2.4, 0.6);
  const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.09, 16, 10), bulbMaterial);
  bulb.position.set(0.24, 0.86, 0);
  lamp.add(bulb);
  lamp.position.set(1.55, top, -3.15);
  scene.add(lamp);
  const lampLight = new THREE.PointLight('#ffb36b', 18, 9, 1.6);
  lampLight.position.set(1.9, top + 0.8, -3.0);
  level(lampLight, 'intensity', 20, 4);
  scene.add(lampLight);

  // Globe on a stand.
  const globe = new THREE.Group();
  const globeMaterial = clay('#6fb6f0', { flatShading: true, roughness: 0.55 });
  const earth = new THREE.Mesh(new THREE.IcosahedronGeometry(0.3, 2), globeMaterial);
  earth.castShadow = true;
  const landMaterial = clay('#7fe0a8', { flatShading: true });
  for (let i = 0; i < 6; i += 1) {
    const land = new THREE.Mesh(new THREE.IcosahedronGeometry(0.12, 0), landMaterial);
    const a = i * 1.1;
    land.position.set(Math.cos(a) * 0.23, Math.sin(i * 2.1) * 0.16, Math.sin(a) * 0.23);
    earth.add(land);
  }
  earth.position.y = 0.48;
  earth.rotation.z = 0.4;
  globe.add(earth);
  const globeArc = new THREE.Mesh(new THREE.TorusGeometry(0.36, 0.02, 8, 40, Math.PI * 1.2), lampMetal);
  globeArc.position.y = 0.48; globeArc.rotation.z = -1.2;
  globe.add(globeArc);
  add(new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.2, 8), lampMetal), {}, globe);
  const globeBase = add(new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.2, 0.05, 20), lampMetal), {}, globe);
  globeBase.position.y = 0.02;
  globe.position.set(-0.4, top, -3.25);
  scene.add(globe);

  // Mug with rising steam: a nod to the café that inspired this.
  const mugMaterial = clay('#fff0cf', { roughness: 0.45 });
  tone(mugMaterial, 'color', '#e6dcff', '#fff0cf');
  const mug = new THREE.Group();
  add(new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.11, 0.26, 24), mugMaterial), {}, mug);
  const handle = new THREE.Mesh(new THREE.TorusGeometry(0.07, 0.022, 8, 20), mugMaterial);
  handle.position.x = 0.14;
  mug.add(handle);
  const coffee = new THREE.Mesh(new THREE.CircleGeometry(0.115, 20), clay('#5a2f17'));
  coffee.rotation.x = -Math.PI / 2; coffee.position.y = 0.11;
  mug.add(coffee);
  mug.position.set(0.55, top + 0.13, -2.75);
  scene.add(mug);
  const steamMaterial = new THREE.MeshBasicMaterial({ color: '#ffffff', transparent: true, opacity: 0.4, depthWrite: false });
  const steam = [0, 1, 2].map((i) => {
    const puff = new THREE.Mesh(new THREE.SphereGeometry(0.06, 12, 8), steamMaterial.clone());
    puff.userData.phase = i / 3;
    scene.add(puff);
    return puff;
  });

  /* Shelf with books and an atom model on the left wall */
  const shelfMaterial = woodMaterial;
  box(0.7, 0.1, 3.2, shelfMaterial, -5.85, 3.3, -1.3);
  box(0.7, 0.1, 3.2, shelfMaterial, -5.85, 2.2, -1.3);
  [3.3, 2.2].forEach((y, row) => {
    for (let i = 0; i < 7; i += 1) {
      const h = 0.45 + ((i * 7 + row * 3) % 5) * 0.06;
      const book = box(0.42, h, 0.14, clay(division[(i + row * 2) % 5], { roughness: 0.65 }), -5.85, y + 0.05 + h / 2, -2.7 + i * 0.17 + row * 0.1);
      if (i === 6) book.rotation.x = 0.3;
    }
  });
  const atom = new THREE.Group();
  atom.add(new THREE.Mesh(new THREE.SphereGeometry(0.12, 20, 14), glow('#ff8fb1', 0.6)));
  const orbits = [0, 1, 2].map((i) => {
    const orbit = new THREE.Group();
    const path = new THREE.Mesh(new THREE.TorusGeometry(0.34, 0.012, 8, 48), glow('#c9b6ff', 0.5));
    orbit.add(path);
    const electron = new THREE.Mesh(new THREE.SphereGeometry(0.045, 12, 8), glow('#9df06a', 1.4));
    electron.position.x = 0.34;
    orbit.add(electron);
    orbit.rotation.set(i * 1.05, i * 0.6, 0);
    atom.add(orbit);
    return orbit;
  });
  atom.position.set(-5.8, 3.8, -0.1);
  scene.add(atom);

  /* Plants */
  const potMaterial = clay('#d98a6a');
  tone(potMaterial, 'color', '#a06a8a', '#d98a6a');
  const leafMaterial = clay('#6fcf8a', { flatShading: true, side: THREE.DoubleSide });
  tone(leafMaterial, 'color', '#3f8f7a', '#6fcf8a');
  const plants = [[4.9, -2.9, 1.25], [-4.6, -3.1, 0.95], [5.3, 1.6, 1.05]].map(([x, z, scale]) => {
    const plant = new THREE.Group();
    const pot = add(new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.3, 0.7, 20), potMaterial), {}, plant);
    pot.position.y = 0.35;
    const leaves = [];
    for (let i = 0; i < 9; i += 1) {
      const stem = new THREE.Group();
      const leaf = add(new THREE.Mesh(new THREE.SphereGeometry(0.22, 10, 8), leafMaterial), {}, stem);
      leaf.scale.set(0.55, 1.7, 0.18);
      leaf.position.y = 0.38;
      stem.position.y = 0.68;
      stem.rotation.set(Math.sin(i * 2.4) * 0.55, (i / 9) * Math.PI * 2, Math.cos(i * 1.7) * 0.55);
      stem.userData.base = stem.rotation.x;
      plant.add(stem);
      leaves.push(stem);
    }
    plant.position.set(x, 0, z);
    plant.scale.setScalar(scale);
    scene.add(plant);
    return leaves;
  }).flat();

  /* Rug */
  const rugMaterial = clay('#4c3a86');
  tone(rugMaterial, 'color', '#4a3884', '#f2b8a0');
  const rug = add(new THREE.Mesh(new THREE.CircleGeometry(2.8, 64), rugMaterial), { cast: false });
  rug.rotation.x = -Math.PI / 2; rug.position.set(0, 0.012, 0.6);
  const rugRingMaterial = clay('#c9b6ff');
  tone(rugRingMaterial, 'color', '#b49cff', '#fff0cf');
  const rugRing = add(new THREE.Mesh(new THREE.RingGeometry(2.25, 2.45, 64), rugRingMaterial), { cast: false });
  rugRing.rotation.x = -Math.PI / 2; rugRing.position.set(0, 0.016, 0.6);

  /* Fairy lights across the window */
  const curve = new THREE.QuadraticBezierCurve3(
    new THREE.Vector3(-3.4, 5.35, wallZ + 0.45), new THREE.Vector3(0, 4.3, wallZ + 0.5), new THREE.Vector3(3.4, 5.35, wallZ + 0.45),
  );
  scene.add(new THREE.Mesh(new THREE.TubeGeometry(curve, 40, 0.012, 6), clay('#2a2040')));
  const fairyLights = [];
  for (let i = 0; i <= 18; i += 1) {
    const material = glow(division[i % 5], 1.8);
    const bead = new THREE.Mesh(new THREE.SphereGeometry(0.06, 12, 8), material);
    bead.position.copy(curve.getPoint(i / 18));
    bead.position.y -= 0.05;
    bead.userData.phase = i * 0.7;
    scene.add(bead);
    fairyLights.push(bead);
  }
  const fairyGlow = new THREE.PointLight('#ffb6e0', 6, 6, 1.8);
  fairyGlow.position.set(0, 4.6, -3.2);
  level(fairyGlow, 'intensity', 7, 1);
  scene.add(fairyGlow);

  /* Floating dust / fireflies */
  const moteCount = 90;
  const moteGeometry = new THREE.BufferGeometry();
  const motes = new Float32Array(moteCount * 3);
  const moteSeeds = new Float32Array(moteCount);
  for (let i = 0; i < moteCount; i += 1) {
    motes[i * 3] = (Math.random() - 0.5) * 10;
    motes[i * 3 + 1] = Math.random() * 5.6 + 0.3;
    motes[i * 3 + 2] = Math.random() * 7 - 3.6;
    moteSeeds[i] = Math.random() * Math.PI * 2;
  }
  moteGeometry.setAttribute('position', new THREE.BufferAttribute(motes, 3));
  const moteMaterial = new THREE.PointsMaterial({ color: '#ffe6a8', size: 0.05, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
  level(moteMaterial, 'opacity', 0.85, 0.35);
  scene.add(new THREE.Points(moteGeometry, moteMaterial));

  /* Lights */
  const hemi = new THREE.HemisphereLight('#7b6cc4', '#2a1830', 1);
  tone(hemi, 'color', '#7b6cc4', '#fff0dc');
  tone(hemi, 'groundColor', '#2a1830', '#b07a5a');
  level(hemi, 'intensity', 0.95, 1.7);
  scene.add(hemi);

  const key = new THREE.DirectionalLight('#a9b8ff', 1.4);
  key.position.set(-2.5, 9, -14);
  key.target.position.set(0.5, 0, 1.5);
  tone(key, 'color', '#a9b8ff', '#fff0cf');
  level(key, 'intensity', 1.5, 3.4);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.camera.left = -8; key.shadow.camera.right = 8;
  key.shadow.camera.top = 8; key.shadow.camera.bottom = -8;
  key.shadow.camera.near = 1; key.shadow.camera.far = 30;
  key.shadow.bias = -0.0008;
  key.shadow.radius = 4;
  scene.add(key, key.target);

  const fill = new THREE.PointLight('#c7a6ff', 4, 14, 1.5);
  fill.position.set(0, 4.5, 4.5);
  level(fill, 'intensity', 4, 2);
  tone(fill, 'color', '#b79aff', '#ffd9b8');
  scene.add(fill);

  /* Theme blending */
  let mix = currentTheme() === 'day' ? 1 : 0;
  let mixTarget = mix;
  const applyMix = () => {
    tones.forEach(({ target, key: k, night, day }) => {
      const color = target[k];
      if (color && color.isColor) color.copy(night).lerp(day, mix);
    });
    levels.forEach(({ target, key: k, night, day }) => { target[k] = night + (day - night) * mix; });
  };
  applyMix();

  /* Camera, resize, pointer, scroll */
  const pointer = { x: 0, y: 0, tx: 0, ty: 0 };
  window.addEventListener('pointermove', (event) => {
    pointer.tx = event.clientX / window.innerWidth - 0.5;
    pointer.ty = event.clientY / window.innerHeight - 0.5;
  }, { passive: true });

  const isEntrance = document.body.classList.contains('entrance-page');
  const resize = () => {
    const w = canvas.clientWidth || window.innerWidth;
    const h = canvas.clientHeight || window.innerHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.fov = camera.aspect < 0.8 ? 62 : camera.aspect < 1.2 ? 52 : 42;
    camera.updateProjectionMatrix();
  };
  window.addEventListener('resize', resize);
  resize();

  const placeCamera = () => {
    const scroll = isEntrance ? 0 : Math.min(window.scrollY / Math.max(document.body.scrollHeight - window.innerHeight, 1), 1);
    camera.position.set(pointer.x * 1.1, 2.75 - pointer.y * 0.5 + scroll * 0.4, 7.6 - scroll * 1.6);
    camera.lookAt(lookTarget);
  };

  /* Animation */
  const clock = new THREE.Clock();
  let running = false;
  let frameId = 0;

  const animate = (time) => {
    leaves(time);
    earth.rotation.y = time * 0.35;
    planet.rotation.y = time * 0.15;
    planet.position.y = 3.4 + Math.sin(time * 0.5) * 0.12;
    atom.rotation.y = time * 0.4;
    orbits.forEach((orbit, i) => { orbit.rotation.z = time * (1.2 + i * 0.35); });
    clouds.forEach((cloud, i) => { cloud.position.x = cloud.userData.baseX + Math.sin(time * 0.05 + i * 2) * 1.2; });
    curtains.forEach((curtain, i) => { curtain.rotation.z = Math.sin(time * 0.6 + i) * 0.015; });
    fairyLights.forEach((bead) => {
      bead.material.emissiveIntensity = (1.1 + Math.sin(time * 2 + bead.userData.phase) * 0.7) * (1 - mix * 0.6);
    });
    steam.forEach((puff) => {
      const t = (time * 0.35 + puff.userData.phase) % 1;
      puff.position.set(0.55 + Math.sin(t * 6 + puff.userData.phase * 9) * 0.05, top + 0.32 + t * 0.7, -2.75);
      puff.scale.setScalar(0.6 + t * 1.6);
      puff.material.opacity = Math.sin(t * Math.PI) * 0.42;
    });
    const position = moteGeometry.attributes.position;
    for (let i = 0; i < moteCount; i += 1) {
      position.array[i * 3 + 1] += Math.sin(time * 0.6 + moteSeeds[i]) * 0.0016;
      position.array[i * 3] += Math.cos(time * 0.4 + moteSeeds[i]) * 0.0012;
    }
    position.needsUpdate = true;
  };
  function leaves(time) {
    plants.forEach((stem, i) => { stem.rotation.x = stem.userData.base + Math.sin(time * 1.1 + i) * 0.06; });
  }

  const renderFrame = () => {
    const still = reduceMotion.matches;
    pointer.x += (pointer.tx * (still ? 0 : 1) - pointer.x) * 0.05;
    pointer.y += (pointer.ty * (still ? 0 : 1) - pointer.y) * 0.05;
    if (Math.abs(mixTarget - mix) > 0.001) {
      mix += (mixTarget - mix) * (still ? 1 : 0.08);
      applyMix();
    }
    if (!still) animate(clock.getElapsedTime());
    placeCamera();
    renderer.render(scene, camera);
  };

  const loop = () => {
    renderFrame();
    frameId = requestAnimationFrame(loop);
  };
  const start = () => {
    if (running || document.hidden) return;
    running = true;
    frameId = requestAnimationFrame(loop);
  };
  const stop = () => { running = false; cancelAnimationFrame(frameId); };

  // With reduced motion, draw one still frame and redraw only when something changes.
  const update = () => {
    if (reduceMotion.matches) { stop(); renderFrame(); } else start();
  };
  window.addEventListener('melts-theme', (event) => {
    mixTarget = event.detail === 'day' ? 1 : 0;
    if (reduceMotion.matches) renderFrame();
  });
  window.addEventListener('scroll', () => { if (reduceMotion.matches) renderFrame(); }, { passive: true });
  document.addEventListener('visibilitychange', () => (document.hidden ? stop() : update()));
  reduceMotion.addEventListener('change', update);
  if (reduceMotion.matches) animate(0);
  update();
}

// On small screens the menu scrolls sideways: bring the current page's pill into view.
function revealCurrentNavItem() {
  const nav = document.querySelector('.main-nav');
  const current = nav && nav.querySelector('a[aria-current="page"]');
  if (!current || nav.scrollWidth <= nav.clientWidth) return;
  nav.scrollLeft = current.offsetLeft - (nav.clientWidth - current.offsetWidth) / 2;
}

buildToggle();
revealCurrentNavItem();
enableTilt();
buildWorld();
