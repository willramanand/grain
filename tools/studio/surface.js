// All heights come from Grain's native fill_grid. Normalization is display-only.
const clamp = x => Math.max(0, Math.min(1, x));
const ramp = [
  [16, 38, 57], [20, 75, 91], [37, 115, 115], [113, 158, 129],
  [178, 188, 138], [216, 195, 160], [204, 196, 185], [250, 251, 240]
];
function paint(image, index, value, mode, shade = 1) {
  const k = index * 4;
  const t = clamp(value);
  if (mode === 'gray') {
    image[k] = image[k + 1] = image[k + 2] = t * 255 * shade;
  } else {
    const u = t * (ramp.length - 1);
    const i = Math.min(Math.floor(u), ramp.length - 2);
    if (mode === 'contours' && (t*18)%1 < .07) shade *= .55;
    for (let c = 0; c < 3; c++) {
      image[k+c] = (ramp[i][c] + (ramp[i+1][c]-ramp[i][c])*(u-i))*shade;
    }
  }
  image[k+3] = 255;
}

// Rasterize the two triangles in each heightfield cell with a depth buffer.
// Linear barycentric interpolation is exact for this orthographic projection.
function triangle(image, depth, a, b, c, mode) {
  const n = image.width;
  const left = Math.max(0, Math.ceil(Math.min(a.x, b.x, c.x)));
  const right = Math.min(n-1, Math.floor(Math.max(a.x, b.x, c.x)));
  const top = Math.max(0, Math.ceil(Math.min(a.y, b.y, c.y)));
  const bottom = Math.min(n-1, Math.floor(Math.max(a.y, b.y, c.y)));
  const ux = b.x - a.x, uy = b.y - a.y, vx = c.x - a.x, vy = c.y - a.y;
  const det = ux*vy - uy*vx;
  if (Math.abs(det) < 1e-8) return;
  for (let y = top; y <= bottom; y++) {
    for (let x = left; x <= right; x++) {
      const v = ((x-a.x)*vy - (y-a.y)*vx)/det;
      const w = ((y-a.y)*ux - (x-a.x)*uy)/det;
      const u = 1-v-w;
      if (u < -1e-7 || v < -1e-7 || w < -1e-7) continue;
      const d = a.z*u + b.z*v + c.z*w;
      const j = x+y*n;
      if (depth[j] >= d) continue;
      depth[j] = d;
      paint(image.data, j, u*a.h+v*b.h+w*c.h, mode, u*a.light+v*b.light+w*c.light);
    }
  }
}

function renderVolume(image, view) {
  const {positions,quads} = view.geometry;
  const size = image.width, scale = size*.56;
  const depth = new Float32Array(size*size).fill(-Infinity);
  const sy = Math.sin(view.yaw), cy = Math.cos(view.yaw);
  const sp = Math.sin(view.pitch), cp = Math.cos(view.pitch);
  const projected = new Float32Array(positions.length);
  for (let i=0;i<positions.length;i+=3) {
    const x=positions[i], y=positions[i+1], z=positions[i+2];
    const h=sy*x+cy*y;
    projected[i]=size/2+(cy*x-sy*y)*scale;
    projected[i+1]=size/2+(h*sp-z*cp)*scale;
    projected[i+2]=(h*cp+z*sp)*scale;
  }
  const face=[{},{},{},{}];
  function shaded(a,b,c) {
    const u=b.x-a.x, v=b.y-a.y, w=b.z-a.z;
    const p=c.x-a.x, q=c.y-a.y, r=c.z-a.z;
    const x=v*r-w*q, y=w*p-u*r, z=u*q-v*p;
    const dot=(.46*x+.56*y+.68*z)*Math.sign(z);
    const light=.38+.7*Math.max(0,dot/Math.max(1e-12,Math.hypot(x,y,z)));
    a.light=b.light=c.light=light;
    triangle(image, depth, a,b,c,view.mode);
  }
  for (let j=0;j<quads.length;j+=4) {
    for (let k=0;k<4;k++) {
      const i=3*quads[j+k], vertex=face[k];
      vertex.x=projected[i];
      vertex.y=projected[i+1];
      vertex.z=projected[i+2];
      vertex.h=positions[i+2]+.5;
    }
    shaded(face[0],face[1],face[2]);
    shaded(face[0],face[2],face[3]);
  }
}

export function draw(canvas, pixels, plan, view) {
  const n = plan.side;
  const mesh = view.mesh && n > 1;
  const size = mesh ? (view.moving ? 320 : 640) : n;
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext('2d');
  const image = ctx.createImageData(size, size);
  const low = view.stretch ? plan.min : -1;
  const high = view.stretch ? plan.max : 1;
  const norm = index => high === low ? .5 : clamp((pixels[index] - low)/(high - low));
  if (view.geometry) {
    renderVolume(image, view);
  } else if (!mesh) {
    for (let i = 0; i < pixels.length; i++) paint(image.data, i, norm(i), view.mode);
  } else {
    const depth = new Float32Array(size*size).fill(-Infinity);
    const rows = Math.min(n, view.moving ? 72 : 240);
    const last = rows - 1;
    const gridIndex = i => Math.round(i * (n-1) / last);
    const height = (i, j) => norm(gridIndex(i) + n*gridIndex(j));
    const sy = Math.sin(view.yaw), cy = Math.cos(view.yaw);
    const sp = Math.sin(view.pitch), cp = Math.cos(view.pitch);
    const scale = size * .605;
    let previous = [];
    for (let j = 0; j <= last; j++) {
      const row = [];
      for (let i = 0; i <= last; i++) {
        const h = height(i, j);
        const x = gridIndex(i)/(n-1) - .5, y = gridIndex(j)/(n-1) - .5;
        const z = sy*x + cy*y;
        const elevation = (h - .5)*view.relief;
        const dx = (height(Math.min(i+1,last), j) - height(Math.max(i-1,0), j))*view.relief*last/2;
        const dy = (height(i, Math.min(j+1,last)) - height(i, Math.max(j-1,0)))*view.relief*last/2;
        const lambert = (dx*.55 + dy*.45 + .7)/Math.hypot(dx, dy, 1);
        row.push({x: size/2 + (cy*x-sy*y)*scale, y: size/2 + (z*sp-elevation*cp)*scale,
          z: z*cp + elevation*sp, h, light: .52 + .64*Math.max(0, lambert)});
        if (i && j) {
          triangle(image, depth, previous[i-1], row[i-1], row[i], view.mode);
          triangle(image, depth, previous[i-1], previous[i], row[i], view.mode);
        }
      }
      previous = row;
    }
  }
  ctx.putImageData(image, 0, 0);
}
