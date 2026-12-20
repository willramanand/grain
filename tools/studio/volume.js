// Cube corners use the X, Y, Z bits in that order. Each face has the
// same orientation on both sides of a shared grid plane.
const bit = (corner,axis) => (corner >> axis) & 1;
const next = axis => (axis+1)%3;
const last = axis => (axis+2)%3;
const edge = (axis,corner) => 4*axis + bit(corner,next(axis)) + 2*bit(corner,last(axis));
const edges = [], faces = [];
for (let axis=0;axis<3;axis++) {
  const a = next(axis), b = last(axis), u = 1<<a, v = 1<<b;
  for (let i=0;i<4;i++) {
    const c = (i&1 ? u : 0) | (i&2 ? v : 0);
    edges.push([c, c | (1<<axis), axis]);
  }
  for (const c of [0,1<<axis]) {
    faces.push({corners:[c,c+u,c+u+v,c+v],
      edges:[edge(a,c),edge(b,c+u),edge(a,c+v),edge(b,c)]});
  }
}

// Connect sign-changing edges on each face. A bilinear saddle is
// resolved from the same four samples for both adjoining cells.
function components(values, active, label) {
  for (let i=0;i<12;i++) label[i]=i;
  function join(a,b) {
    const from = label[b], to = label[a];
    for (let k=0;k<12;k++) if (label[k]===from) label[k]=to;
  }
  for (const face of faces) {
    const [a,b,c,d] = face.edges;
    if (active[a] && active[b] && active[c] && active[d]) {
      const [i,j,k,l] = face.corners;
      if (values[i]*values[k] >= values[j]*values[l]) {
        join(a,b);
        join(c,d);
      } else {
        join(a,d);
        join(b,c);
      }
    } else {
      let previous = -1;
      for (const e of face.edges) {
        if (!active[e]) continue;
        if (previous >= 0) join(previous,e);
        previous = e;
      }
    }
  }
}

// One interpolated vertex per connected patch inside a cube. Emit a
// quad for each internal crossing by visiting its four adjacent cells.
// Block mode moves each patch to its cell center, giving axis-aligned
// voxel faces. Boundaries stay open so translated windows can meet.
export function volumeMesh(samples, n, level, style) {
  if (n < 2 || samples.length !== n*n*n || !Number.isFinite(level)) throw Error('Invalid volume');
  const step = [1,n,n*n], block = style === 'blocks';
  const offsets = Array.from({length:8},(_,i)=>bit(i,0)+bit(i,1)*n+bit(i,2)*n*n);
  const values = new Float64Array(8), active = new Uint8Array(12), label = new Uint8Array(12);
  const vertex = new Uint32Array(12*n*n*n);
  const position = [0,0,0];
  // Flat arrays avoid allocating an object per vertex. Grow in blocks
  // because the number of crossings depends on the field.
  let xyz = new Float32Array(12288), indices = new Uint32Array(16384), points=0, count=0;
  for (let z=0;z<n-1;z++) for (let y=0;y<n-1;y++) for (let x=0;x<n-1;x++) {
    const index = x+n*(y+n*z);
    let mask=0;
    for (let k=0;k<8;k++) {
      values[k]=samples[index+offsets[k]]-level;
      if (values[k]>=0) mask|=1<<k;
    }
    if (!mask || mask===255) continue;
    position[0]=x; position[1]=y; position[2]=z;
    for (let i=0;i<12;i++) {
      const [a,b]=edges[i];
      active[i]=bit(mask,a)^bit(mask,b);
    }
    if (block) label.fill(0);
    else components(values,active,label);
    for (let patch=0;patch<12;patch++) {
      if (label[patch]!==patch || (!active[patch] && !block)) continue;
      const start=points*3;
      if (start===xyz.length) {
        const nextBuffer = new Float32Array(start*2);
        nextBuffer.set(xyz);
        xyz=nextBuffer;
      }
      let hits=0;
      for (let i=0;i<12;i++) {
        if (!active[i] || label[i]!==patch) continue;
        const [a,b,axis]=edges[i];
        vertex[12*index+i]=points;
        const t=values[a]/(values[a]-values[b]);
        for (let j=0;j<3;j++) xyz[start+j]+=j===axis ? t : bit(a,j);
        hits++;
      }
      for (let j=0;j<3;j++) {
        const offset=block ? .5 : xyz[start+j]/hits;
        xyz[start+j]=(position[j]+offset)/(n-1)-.5;
      }
      points++;
    }
    for (let axis=0;axis<3;axis++) {
      const i=4*axis, u=next(axis), v=last(axis);
      if (!active[i] || !position[u] || !position[v]) continue;
      if (count===indices.length) {
        const nextBuffer = new Uint32Array(count*2);
        nextBuffer.set(indices);
        indices=nextBuffer;
      }
      const base=12*index+i, du=12*step[u], dv=12*step[v];
      indices[count++]=vertex[base];
      indices[count++]=vertex[base-du+1];
      indices[count++]=vertex[base-du-dv+3];
      indices[count++]=vertex[base-dv+2];
    }
  }
  return {positions:xyz.subarray(0,points*3), quads:indices.subarray(0,count), length:count/4};
}
