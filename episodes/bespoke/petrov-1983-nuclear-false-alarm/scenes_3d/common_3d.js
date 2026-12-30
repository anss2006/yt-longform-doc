import * as THREE from "./assets/3d/three.module.min.js";

/**
 * Convert geographic latitude/longitude (degrees) to a 3D unit vector on Three.js SphereGeometry.
 * Matches Three.js equirectangular UV mapping (lon=-180 at u=0, lon=0 at u=0.5, lon=+180 at u=1).
 */
export function latLonToVec3(latDeg, lonDeg, radius = 1) {
  const phi = THREE.MathUtils.degToRad(90 - latDeg);
  const theta = THREE.MathUtils.degToRad(lonDeg + 180);
  const x = -radius * Math.sin(phi) * Math.cos(theta);
  const z = radius * Math.sin(phi) * Math.sin(theta);
  const y = radius * Math.cos(phi);
  return new THREE.Vector3(x, y, z);
}

export function createRenderer(canvas, w = 1920, h = 1080) {
  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: false,
    preserveDrawingBuffer: true,
    powerPreference: "default",
  });
  renderer.setSize(w, h, false);
  renderer.setPixelRatio(1);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.18;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  return renderer;
}

export function createStarfield(count = 2600, minR = 18, maxR = 44) {
  const positions = new Float32Array(count * 3);
  const colors = new Float32Array(count * 3);
  let seed = 19830926;
  const rand = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  for (let i = 0; i < count; i++) {
    const u = rand();
    const v = rand();
    const theta = u * Math.PI * 2;
    const phi = Math.acos(2 * v - 1);
    const r = minR + rand() * (maxR - minR);
    positions[i * 3] = r * Math.sin(phi) * Math.cos(theta);
    positions[i * 3 + 1] = r * Math.cos(phi);
    positions[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);
    const temp = rand();
    const br = 0.45 + rand() * 0.55;
    if (temp < 0.25) {
      colors[i * 3] = 0.72 * br;
      colors[i * 3 + 1] = 0.85 * br;
      colors[i * 3 + 2] = 1.0 * br;
    } else if (temp > 0.82) {
      colors[i * 3] = 1.0 * br;
      colors[i * 3 + 1] = 0.90 * br;
      colors[i * 3 + 2] = 0.76 * br;
    } else {
      colors[i * 3] = 0.92 * br;
      colors[i * 3 + 1] = 0.94 * br;
      colors[i * 3 + 2] = 0.98 * br;
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geo.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  const mat = new THREE.PointsMaterial({
    size: 0.085,
    vertexColors: true,
    transparent: true,
    opacity: 0.9,
    sizeAttenuation: true,
    depthWrite: false,
  });
  return new THREE.Points(geo, mat);
}

/**
 * Procedural soft drifting cloud texture (deterministic fBm, zero network fetch).
 */
export function createCloudTexture(w = 1024, h = 512) {
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  const ctx = c.getContext("2d");
  const img = ctx.createImageData(w, h);
  const hash = (ix, iy) => {
    const n = Math.sin(ix * 127.1 + iy * 311.7) * 43758.5453123;
    return n - Math.floor(n);
  };
  const noise = (x, y, px) => {
    const ix = Math.floor(x);
    const iy = Math.floor(y);
    const fx = x - ix;
    const fy = y - iy;
    const ux = fx * fx * (3 - 2 * fx);
    const uy = fy * fy * (3 - 2 * fy);
    const x0 = ((ix % px) + px) % px;
    const x1 = ((ix + 1) % px + px) % px;
    const a = hash(x0, iy);
    const b = hash(x1, iy);
    const cc = hash(x0, iy + 1);
    const d = hash(x1, iy + 1);
    return a + (b - a) * ux + (cc - a) * uy + (a - b - cc + d) * ux * uy;
  };
  for (let y = 0; y < h; y++) {
    const v = y / h;
    const latWeight = Math.sin(v * Math.PI);
    for (let x = 0; x < w; x++) {
      const u = x / w;
      let f = 0;
      f += 0.52 * noise(u * 8, v * 5, 8);
      f += 0.28 * noise(u * 16 + 3.1, v * 10 + 1.7, 16);
      f += 0.14 * noise(u * 32 + 7.4, v * 20 + 4.2, 32);
      f += 0.06 * noise(u * 64 + 1.2, v * 40 + 8.9, 64);
      const band = Math.max(0, (f - 0.49) * 2.55) * (0.45 + 0.55 * latWeight);
      const a = Math.max(0, Math.min(255, Math.round(band * 235)));
      const idx = (y * w + x) * 4;
      img.data[idx] = 242;
      img.data[idx + 1] = 246;
      img.data[idx + 2] = 255;
      img.data[idx + 3] = a;
    }
  }
  ctx.putImageData(img, 0, 0);
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/**
 * Day/Night physically blended NASA Earth with bump shading, ocean glint, clouds, and Rayleigh rim.
 */
export async function createEarthGroup({
  radius = 2.0,
  sunDir = new THREE.Vector3(1, 0.35, 0.5).normalize(),
  darkMode = false,
  withClouds = true,
  assetBase = "./assets/3d",
} = {}) {
  const loader = new THREE.TextureLoader();
  const [dayTex, nightTex, bumpTex, waterTex] = await Promise.all([
    loader.loadAsync(`${assetBase}/earth-day.jpg`),
    loader.loadAsync(`${assetBase}/earth-night.jpg`),
    loader.loadAsync(`${assetBase}/earth-bump.png`),
    loader.loadAsync(`${assetBase}/earth-water.png`),
  ]);
  dayTex.colorSpace = THREE.SRGBColorSpace;
  nightTex.colorSpace = THREE.SRGBColorSpace;
  [dayTex, nightTex, bumpTex, waterTex].forEach((t) => {
    t.anisotropy = 4;
  });

  const group = new THREE.Group();
  const earthGeo = new THREE.SphereGeometry(radius, 96, 96);
  const earthMat = new THREE.ShaderMaterial({
    uniforms: {
      uDay: { value: dayTex },
      uNight: { value: nightTex },
      uBump: { value: bumpTex },
      uWater: { value: waterTex },
      uSunDir: { value: sunDir.clone().normalize() },
      uDarkMode: { value: darkMode ? 1.0 : 0.0 },
    },
    vertexShader: `
      varying vec2 vUv;
      varying vec3 vWorldNormal;
      varying vec3 vWorldPos;
      void main() {
        vUv = uv;
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        vWorldNormal = normalize(mat3(modelMatrix) * normal);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: `
      uniform sampler2D uDay;
      uniform sampler2D uNight;
      uniform sampler2D uWater;
      uniform vec3 uSunDir;
      uniform float uDarkMode;
      varying vec2 vUv;
      varying vec3 vWorldNormal;
      varying vec3 vWorldPos;
      void main() {
        vec3 N = normalize(vWorldNormal);
        vec3 L = normalize(uSunDir);
        vec3 V = normalize(cameraPosition - vWorldPos);
        float ndl = dot(N, L);
        float dayMask = smoothstep(-0.18, 0.22, ndl);
        vec3 dayCol = texture2D(uDay, vUv).rgb;
        vec3 nightCol = texture2D(uNight, vUv).rgb;
        float waterMask = texture2D(uWater, vUv).r;
        // Cool strategic slate tint for the polar command globe while keeping real continents crisp.
        float lum = dot(dayCol, vec3(0.299, 0.587, 0.114));
        vec3 tacCol = mix(vec3(0.035, 0.06, 0.095), vec3(0.14, 0.20, 0.26), smoothstep(0.05, 0.45, lum));
        vec3 baseDay = mix(dayCol * (0.28 + 1.05 * max(ndl, 0.0)), tacCol * (0.65 + 0.55 * max(ndl, 0.0)), uDarkMode);
        // Subtle ocean specular reflection on sunlit sea.
        vec3 H = normalize(L + V);
        float spec = pow(max(dot(N, H), 0.0), 42.0) * waterMask * smoothstep(0.0, 0.25, ndl);
        baseDay += vec3(0.35, 0.55, 0.78) * spec * (uDarkMode > 0.5 ? 0.18 : 0.42);
        // Warm city lights on the night hemisphere.
        float cityGain = uDarkMode > 0.5 ? 1.55 : 1.35;
        vec3 nightLit = nightCol * vec3(1.18, 0.88, 0.52) * cityGain * (uDarkMode > 0.5 ? 1.0 : (1.0 - dayMask));
        vec3 col = mix(nightLit + dayCol * 0.045, baseDay, uDarkMode > 0.5 ? 0.74 : dayMask);
        if (uDarkMode > 0.5) {
          col = baseDay + nightLit * 0.72;
        }
        // Thin blue atmospheric scattering sheen near the limb.
        float fres = pow(1.0 - max(dot(N, V), 0.0), 3.4);
        vec3 rimCol = uDarkMode > 0.5 ? vec3(0.24, 0.56, 0.88) : vec3(0.32, 0.66, 1.0);
        float rimSun = uDarkMode > 0.5 ? 0.55 : (0.28 + 0.72 * smoothstep(-0.35, 0.45, ndl));
        col += rimCol * fres * rimSun * 0.78;
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
  const earth = new THREE.Mesh(earthGeo, earthMat);
  group.add(earth);

  // Outer volumetric atmosphere shell.
  const atmosMat = new THREE.ShaderMaterial({
    uniforms: {
      uSunDir: { value: sunDir.clone().normalize() },
      uDarkMode: { value: darkMode ? 1.0 : 0.0 },
    },
    transparent: true,
    blending: THREE.AdditiveBlending,
    side: THREE.BackSide,
    depthWrite: false,
    vertexShader: `
      varying vec3 vNormal;
      varying vec3 vWorldNormal;
      void main() {
        vNormal = normalize(normalMatrix * normal);
        vWorldNormal = normalize(mat3(modelMatrix) * normal);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform vec3 uSunDir;
      uniform float uDarkMode;
      varying vec3 vNormal;
      varying vec3 vWorldNormal;
      void main() {
        float intensity = pow(clamp(0.68 - dot(vNormal, vec3(0.0, 0.0, 1.0)), 0.0, 1.0), 3.8);
        float sunSide = uDarkMode > 0.5 ? 0.62 : (0.22 + 0.78 * smoothstep(-0.4, 0.5, dot(vWorldNormal, normalize(uSunDir))));
        vec3 c = uDarkMode > 0.5 ? vec3(0.22, 0.55, 0.92) : vec3(0.30, 0.66, 1.0);
        gl_FragColor = vec4(c, 1.0) * intensity * sunSide * 1.15;
      }
    `,
  });
  const atmos = new THREE.Mesh(new THREE.SphereGeometry(radius * 1.075, 72, 72), atmosMat);
  group.add(atmos);

  let clouds = null;
  if (withClouds) {
    const cloudTex = createCloudTexture(1024, 512);
    clouds = new THREE.Mesh(
      new THREE.SphereGeometry(radius * 1.012, 72, 72),
      new THREE.MeshStandardMaterial({
        map: cloudTex,
        transparent: true,
        opacity: darkMode ? 0.14 : 0.62,
        depthWrite: false,
        roughness: 0.95,
      })
    );
    group.add(clouds);
  }
  return { group, earth, earthMat, atmosMat, clouds };
}

/**
 * Procedural crinkled gold MLI thermal foil texture for authentic satellite bus shading.
 */
function createGoldFoilTexture() {
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 256;
  const ctx = c.getContext("2d");
  ctx.fillStyle = "#c89632";
  ctx.fillRect(0, 0, 256, 256);
  let s = 4219;
  const r = () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
  for (let i = 0; i < 420; i++) {
    const x = r() * 256;
    const y = r() * 256;
    const rad = 6 + r() * 24;
    const bright = r() > 0.45 ? "rgba(255,222,130,0.30)" : "rgba(110,70,12,0.32)";
    ctx.fillStyle = bright;
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x + rad * (r() - 0.5), y + rad * (r() - 0.5));
    ctx.lineTo(x + rad * (r() - 0.5), y + rad * (r() - 0.5));
    ctx.closePath();
    ctx.fill();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/**
 * Detailed silicon solar-cell grid texture with silver busbars & deep sapphire-blue sheen.
 */
function createSolarCellTexture() {
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 256;
  const ctx = c.getContext("2d");
  const grad = ctx.createLinearGradient(0, 0, 512, 256);
  grad.addColorStop(0, "#0b1a36");
  grad.addColorStop(0.5, "#112b57");
  grad.addColorStop(1, "#0a162d");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 512, 256);
  ctx.strokeStyle = "rgba(165,198,240,0.52)";
  ctx.lineWidth = 2;
  for (let x = 0; x <= 512; x += 32) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, 256);
    ctx.stroke();
  }
  for (let y = 0; y <= 256; y += 64) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(512, y);
    ctx.stroke();
  }
  ctx.strokeStyle = "rgba(210,226,255,0.22)";
  ctx.lineWidth = 1;
  for (let y = 16; y < 256; y += 16) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(512, y);
    ctx.stroke();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

/**
 * Detailed 3D Soviet Oko (US-K) early-warning satellite inspired by NPO Lavochkin hardware:
 * octagonal gold-MLI bus, 4.5m flared IR telescope hood & recessed sapphire lens, twin articulated
 * solar wings on aluminum trusses, parabolic downlink dish, attitude thrusters, and sensor glint.
 */
export function buildOkoSatellite() {
  const sat = new THREE.Group();
  const foilTex = createGoldFoilTexture();
  const solarTex = createSolarCellTexture();

  const goldMat = new THREE.MeshStandardMaterial({
    map: foilTex,
    bumpMap: foilTex,
    bumpScale: 0.018,
    metalness: 0.86,
    roughness: 0.30,
  });
  const gunmetalMat = new THREE.MeshStandardMaterial({
    color: 0x3b444e,
    metalness: 0.78,
    roughness: 0.34,
  });
  const darkAnodizedMat = new THREE.MeshStandardMaterial({
    color: 0x161a20,
    metalness: 0.65,
    roughness: 0.48,
  });
  const aluminumMat = new THREE.MeshStandardMaterial({
    color: 0xb8c2cc,
    metalness: 0.88,
    roughness: 0.24,
  });
  const solarMat = new THREE.MeshStandardMaterial({
    map: solarTex,
    metalness: 0.72,
    roughness: 0.22,
    emissive: 0x051026,
    emissiveIntensity: 0.35,
  });

  // Main cylindrical-octagonal pressurized instrumentation bus.
  const bus = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.20, 0.38, 12), goldMat);
  bus.rotation.x = Math.PI / 2;
  sat.add(bus);

  // Aft structural radiator ring + collar bands.
  [-0.17, 0.02, 0.17].forEach((zPos, i) => {
    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(i === 0 ? 0.205 : 0.188, 0.014, 10, 32),
      aluminumMat
    );
    ring.position.z = zPos;
    sat.add(ring);
  });

  // Long 4.5m-class infrared telescope housing extending forward (+Z points toward target).
  const tube = new THREE.Mesh(new THREE.CylinderGeometry(0.105, 0.145, 0.56, 28), gunmetalMat);
  tube.rotation.x = Math.PI / 2;
  tube.position.z = 0.42;
  sat.add(tube);

  // Structural stiffening ribs along telescope barrel.
  [0.24, 0.38, 0.52, 0.66].forEach((zPos, i) => {
    const r = 0.138 - i * 0.008;
    const rib = new THREE.Mesh(new THREE.TorusGeometry(r, 0.009, 8, 32), aluminumMat);
    rib.position.z = zPos;
    sat.add(rib);
  });

  // Flared thermal sun-baffle hood at front of IR telescope.
  const hood = new THREE.Mesh(new THREE.CylinderGeometry(0.165, 0.108, 0.28, 32, 1, true), darkAnodizedMat);
  hood.rotation.x = Math.PI / 2;
  hood.position.z = 0.80;
  hood.material.side = THREE.DoubleSide;
  sat.add(hood);

  // Beveled aperture lip.
  const lip = new THREE.Mesh(new THREE.TorusGeometry(0.165, 0.009, 10, 36), aluminumMat);
  lip.position.z = 0.94;
  sat.add(lip);

  // Recessed infrared germanium/sapphire lens + subtle red sensor glint.
  const lens = new THREE.Mesh(
    new THREE.CircleGeometry(0.10, 32),
    new THREE.MeshStandardMaterial({
      color: 0x0b1628,
      metalness: 0.95,
      roughness: 0.08,
      emissive: 0x451218,
      emissiveIntensity: 0.95,
    })
  );
  lens.position.z = 0.69;
  sat.add(lens);

  // Twin articulated solar panel wings extending along +-X.
  [-1, 1].forEach((side) => {
    const wing = new THREE.Group();
    const yoke = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.025, 0.04), aluminumMat);
    yoke.position.set(side * 0.24, 0, -0.02);
    wing.add(yoke);
    for (let seg = 0; seg < 2; seg++) {
      const panelW = 0.42;
      const panelH = 0.28;
      const frame = new THREE.Mesh(new THREE.BoxGeometry(panelW + 0.018, 0.014, panelH + 0.018), aluminumMat);
      const cell = new THREE.Mesh(new THREE.BoxGeometry(panelW, 0.017, panelH), solarMat);
      const xPos = side * (0.50 + seg * 0.46);
      frame.position.set(xPos, 0, -0.02);
      cell.position.set(xPos, 0, -0.02);
      wing.add(frame, cell);
      if (seg === 0) {
        const hinge = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.011, 0.14, 10), gunmetalMat);
        hinge.rotation.x = Math.PI / 2;
        hinge.position.set(side * 0.73, 0, -0.02);
        wing.add(hinge);
      }
    }
    wing.rotation.x = 0.24;
    sat.add(wing);
  });

  // Top S-band parabolic downlink dish pointing toward Serpukhov-15.
  const dishPts = [];
  for (let i = 0; i <= 10; i++) {
    const r = (i / 10) * 0.12;
    dishPts.push(new THREE.Vector2(r, r * r * 3.8));
  }
  const dish = new THREE.Mesh(new THREE.LatheGeometry(dishPts, 28), aluminumMat);
  dish.material.side = THREE.DoubleSide;
  dish.position.set(0, 0.23, -0.08);
  dish.rotation.x = -0.55;
  sat.add(dish);
  const feed = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.012, 0.10, 10), gunmetalMat);
  feed.position.set(0, 0.27, -0.105);
  feed.rotation.x = -0.55;
  sat.add(feed);

  // Subtle rear engine bell / vernier thruster pack.
  const bell = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.075, 0.10, 20), darkAnodizedMat);
  bell.rotation.x = Math.PI / 2;
  bell.position.z = -0.24;
  sat.add(bell);

  // Tiny crimson operational beacon light on bus collar.
  const beacon = new THREE.Mesh(
    new THREE.SphereGeometry(0.012, 12, 12),
    new THREE.MeshBasicMaterial({ color: 0xff3b42 })
  );
  beacon.position.set(0.16, 0.11, 0.14);
  sat.add(beacon);

  return { sat, beacon };
}

/**
 * Add crisp real Natural Earth country borders from vendored world-atlas/countries-110m.json.
 */
export async function addCountryBorders(parent, radius = 2.008, assetBase = "./assets/3d") {
  const res = await fetch(`${assetBase}/countries-110m.json`);
  const topo = await res.json();
  const countries = window.topojson.feature(topo, topo.objects.countries);

  const verts = [];
  const hiVerts = [];
  const pushRing = (ring, target) => {
    for (let i = 0; i < ring.length - 1; i++) {
      const a = latLonToVec3(ring[i][1], ring[i][0], radius);
      const b = latLonToVec3(ring[i + 1][1], ring[i + 1][0], radius);
      target.push(a.x, a.y, a.z, b.x, b.y, b.z);
    }
  };
  for (const feat of countries.features) {
    const id = String(feat.id || "");
    // Highlight USA (840) and Russia/USSR bloc core (643, 804, 112, 398) subtly.
    const isMajor = id === "840" || id === "643" || id === "804" || id === "112" || id === "398";
    const target = isMajor ? hiVerts : verts;
    const geom = feat.geometry;
    if (!geom) continue;
    if (geom.type === "Polygon") {
      geom.coordinates.forEach((ring) => pushRing(ring, target));
    } else if (geom.type === "MultiPolygon") {
      geom.coordinates.forEach((poly) => poly.forEach((ring) => pushRing(ring, target)));
    }
  }
  const makeLines = (arr, color, opacity) => {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(arr, 3));
    return new THREE.LineSegments(
      g,
      new THREE.LineBasicMaterial({ color, transparent: true, opacity, depthWrite: false })
    );
  };
  parent.add(makeLines(verts, 0x6ea6c9, 0.24));
  parent.add(makeLines(hiVerts, 0xbfe2ff, 0.56));
}

/**
 * Add subtle latitude/longitude tactical graticule lines around the globe.
 */
export function addGraticule(parent, radius = 2.004) {
  const verts = [];
  for (let lat = -60; lat <= 75; lat += 15) {
    for (let lon = -180; lon < 180; lon += 4) {
      const a = latLonToVec3(lat, lon, radius);
      const b = latLonToVec3(lat, lon + 4, radius);
      verts.push(a.x, a.y, a.z, b.x, b.y, b.z);
    }
  }
  for (let lon = -180; lon < 180; lon += 30) {
    for (let lat = -75; lat < 85; lat += 4) {
      const a = latLonToVec3(lat, lon, radius);
      const b = latLonToVec3(lat + 4, lon, radius);
      verts.push(a.x, a.y, a.z, b.x, b.y, b.z);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(verts, 3));
  parent.add(
    new THREE.LineSegments(
      g,
      new THREE.LineBasicMaterial({ color: 0x3ee68a, transparent: true, opacity: 0.085, depthWrite: false })
    )
  );
}

/**
 * Build a true 3D geodesic elevated arc curve from (lat1,lon1) to (lat2,lon2).
 */
export function makeBallisticCurve(lat1, lon1, lat2, lon2, radius = 2.01, peakExtra = 0.72, segs = 96) {
  const a = latLonToVec3(lat1, lon1, 1).normalize();
  const b = latLonToVec3(lat2, lon2, 1).normalize();
  const pts = [];
  for (let i = 0; i <= segs; i++) {
    const t = i / segs;
    const p = new THREE.Vector3().copy(a).lerp(b, t).normalize();
    const h = radius + Math.sin(t * Math.PI) * peakExtra;
    pts.push(p.multiplyScalar(h));
  }
  return new THREE.CatmullRomCurve3(pts);
}
