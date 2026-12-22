// Graph-only data. The native decoder is authoritative for all recipe bytes.
// A ? suffix marks an optional field input. A domain socket may use world coordinates.
const octave = {Octaves: 4, Gain: .5, Lacunarity: 2, Normalize: 1};
const planar = {X: 0, Y: 0, Z: 0, W: 0};
const size = {Size: 48};
const radius = {Radius: .2};
const pair = ['A', 'B'];
const source = ['Source'];
const domain = ['Domain'];
const cells = {Size: 32, Jitter: 1};
const fractal = ['Source', 'Gain field?', 'Weight field?'];
const warp = ['Source', 'Warp'];
const ranked = ['Grid jitter', 'Size jitter', 'Power'];
const modulation = [...warp, 'Amplitude', 'Gain field'];
const factors = {X: 1, Y: 1, Z: 1, W: 1};
const shift = {Scale: 1, X: 0, Y: 0, Z: 0};
// Operation tags follow the order of this list. A retired tag keeps its place as null.
const descriptions = [
  ['Perlin', domain, size], null,
  ['Perlin fBm', domain, size, octave], ['Ridged Perlin', domain, size, octave],
  ['Constant', [], {Value: .5}],
  ['Add', pair], ['Multiply', pair], ['Minimum', pair], ['Maximum', pair],
  ['Clamp', source, {Low: -1, High: 1}],
  ['Remap', source, {From: -1, To: 1, Start: 0, End: 1}],
  ['Transform domain', domain, shift],
  ['Value', domain, size], ['White', domain, {Size: 1}],
  ['Checkerboard', domain, size], ['Sine', domain, size],
  ['Simplex', domain, size], ['SuperSimplex', domain, size],
  ['Cell value', domain, cells, null, 'Metric'],
  ['Cell distance', domain, cells, null, 'Metric'],
  ['Cell lookup', source, cells, null, 'Metric'],
  ['Gradient', domain, {...planar, X: 1}], ['Distance', domain, planar, null, 'Metric'],
  ['Subtract', pair], ['Divide', pair], ['Modulus', pair], ['Power', pair],
  ['Smooth min', pair, radius], ['Smooth max', pair, radius],
  ['Blend', ['A', 'B', 'Weight']], ['Absolute', source], ['Signed root', source],
  ['Terrace', source, {Interval: .2, Smooth: 0}], ['Ping pong', source, {Frequency: 2}],
  ['Scale axes', source, {X: 1, Y: 1, Z: 1, W: 1}],
  ['Offset axes', source, planar], ['Rotate', source, {Radians: .25}, null, 'Plane'],
  ['Seed offset', source, {}, null, 'Offset'],
  ['Fractal sum', fractal, {Strength: 0}, octave],
  ['Fractal ridge', fractal, {Strength: 0}, octave],
  ['Warp', warp, {Amplitude: 12}], ['Progressive warp', warp, {Amplitude: 12}, octave],
  ['Independent warp', warp, {Amplitude: 12}, octave],
  ['Displace', ['Source', 'X', 'Y', 'Z']], ['Cache', source],
  ['Transform', source, shift], ['Add dimension', ['Source', 'Coordinate']],
  ['Remove dimension', source, {}, null, 'Axis'],
  ['Integer power', source, {}, null, 'Exponent'], ['Dynamic offset', ['Source', 'Shift'], {}, null, 'Axis'],
  ['Ranked value', ranked, size, null, 'Rank'],
  ['Ranked distance', ranked, size, null, 'Rank'],
  ['Ranked lookup', [...ranked, 'Source'], size, null, 'Rank'],
  ['Minkowski', ['Power'], planar],
  ['Terrace field', ['Source', 'Smoothness'], {Interval: .2}],
  ['Smooth min field', [...pair, 'Radius']], ['Smooth max field', [...pair, 'Radius']],
  ['Warp field', [...warp, 'Amplitude'], factors],
  ['Progressive field', modulation, factors, octave],
  ['Independent field', modulation, factors, octave],
  ['Improve plane', source, {}, null, 'Improve'],
  ['Vector', domain, size, null, 'Kernel'],
  ['Fade curve', source, {}, null, 'Interpolation'],
  ['Normalize fade', ['Control', 'Low', 'High']],
  ['Components', ['X', 'Y', 'Z', 'W']],
  ['Weight warp', ['Layered warp', 'Strength']],
];

const operations = descriptions.map((entry, i) => {
  if (!entry) return null;
  const [name, inputs, floats = {}, octaves, integer] = entry;
  const tag = i + 1;
  const group = tag <= 5 || (tag >= 13 && tag <= 23) || (tag >= 51 && tag <= 54) || [62,65].includes(tag) ? 'Generators'
    : tag === 12 || (tag >= 35 && tag <= 38) || [46, 47, 48, 50, 61].includes(tag) ? 'Coordinates'
    : (tag >= 39 && tag <= 44) || (tag >= 58 && tag <= 60) || tag === 66 ? 'Fractals & warps' : 'Operators';
  const parameters = [];
  const append = (label, slot, value) => parameters.push({label, slot, value});
  Object.keys(floats).forEach((k, n) => append(k, 3+n, floats[k]));
  if (octaves) Object.keys(octaves).forEach((k, n) => append(k, 7+n, octaves[k]));
  if (integer) append(integer, 13, tag === 49 ? 2 : integer === 'Rank' ? 256 : 0);
  return {name, inputs, parameters, group, tag};
});

export const catalog = operations.filter(Boolean);
// Numbers stored for the Kernel parameter. One and two are retired.
export const bases = [
  [0, 'Gradient'], [5, 'Simplex matrix'], [6, 'Simplex outer'], [3, 'Super matrix'], [4, 'Super outer'],
];

export const slots = [1, 2, 11, 12];
export const spec = node => operations[node.words[0] - 1];
export function compatible(node, label) {
  if (label === 'Layered warp') return [59,60].includes(node.words[0]);
  return (node.words[0] === 12) === (label === 'Domain');
}

// Canonical padded base64 transports the native binary recipe unchanged.
export const toText = bytes => btoa(String.fromCharCode(...new Uint8Array(bytes)));
export function fromText(input) {
  const text = input.trim();
  if (text.length < 44 || text.length > 19160) throw Error('Invalid recipe text length');
  const raw = atob(text);
  if (btoa(raw) !== text) throw Error('Expected canonical base64');
  return Uint8Array.from(raw, c => c.charCodeAt(0)).buffer;
}

export function makeNode(id, tag, inputs = [], values = {}) {
  const words = [tag, 0, 0, 0, 0, 0, 0, 1, .5, 2, 1, 0, 0, 0];
  for (const {slot, value, label} of operations[tag-1].parameters) words[slot] = values[label] ?? value;
  inputs.forEach((source, i) => words[slots[i]] = source);
  return {id, words, x: 0, y: 0};
}

export const presets = {
  'Highlands': [[3, [], {Size: 92, Octaves: 5}], [4, [], {Size: 42, Octaves: 3}],
    [1, [], {Size: 68}], [7, [2, 3]], [6, [1, 4]]],
  'Folded hills': [[12, [], {Scale: 1.3, X: -20}], [3, [1], {Size: 64}],
    [17, [], {Size: 94}], [8, [2, 3]], [11, [4], {From: -.55, To: .55, Start: -1, End: 1}]],
  'Ridgeline': [[4, [], {Octaves: 5, Size: 70}], [11, [1], {From: 0, To: 1, Start: -1, End: 1}]],
  'Marble': [[17, [], {Size: 60}], [1, [], {Size: 46}], [42, [1, 2], {Amplitude: 20, Octaves: 3}]],
  'Basalt': [[20, [], {Size: 30}], [33, [1], {Interval: .1}]],
  'Simplex': [[17, [], {Size: 56}]],
};

export function preset(name) {
  const nodes = presets[name].map(([tag, edges, values], i) => makeNode(i+1, tag, edges, values));
  return {nodes, output: nodes.length, dim: 2, profile: 0};
}

// Topological order validates all links including disconnected working nodes.
// Only ancestors of the chosen output are serialized.
export function ordered(nodes, output, includeAll = false) {
  const index = new Map(nodes.map(n => [n.id, n]));
  const seen = new Set(), active = new Set(), result = [];
  function visit(id) {
    if (active.has(id)) throw Error('This connection would form a cycle');
    if (seen.has(id)) return;
    const n = index.get(id);
    if (!n) throw Error('Select a field as output');
    active.add(id);
    spec(n).inputs.forEach((label, i) => {
      const link = n.words[slots[i]];
      if (link) {
        const target = index.get(link);
        if (!target || !compatible(target, label)) throw Error('Incompatible node types');
        visit(link);
      } else if (!includeAll && label !== 'Domain' && !label.endsWith('?')) {
        throw Error('Connect ' + label + ' on ' + spec(n).name + ' #' + id);
      }
    });
    active.delete(id);
    seen.add(id);
    result.push(n);
  }
  if (includeAll) nodes.forEach(n => visit(n.id));
  else visit(output);
  return result;
}

const floatSlot = i => (i >= 3 && i <= 6) || i === 8 || i === 9;
export function connected(graph) {
  const reachable = new Set(ordered(graph.nodes, graph.output));
  return ordered(graph.nodes, graph.output, true).filter(n => reachable.has(n));
}

export function encode(graph) {
  const nodes = connected(graph);
  if (nodes.length > 256 || graph.output === 0) throw Error('Choose at most 256 connected nodes');
  if (nodes.at(-1).words[0] === 12) throw Error('The result must be a field');
  const revision = graph.dim === 4 || nodes.some(n => n.words[0] > 12) ? 2 : 1;
  const stride = revision === 1 ? 44 : 56;
  const bytes = new DataView(new ArrayBuffer(32 + stride*nodes.length));
  [0x4e415247, revision, revision, revision, graph.dim, graph.profile, nodes.length, nodes.length]
    .forEach((word, i) => bytes.setUint32(i*4, word, true));
  const ids = new Map([[0, 0]]);
  nodes.forEach((n, j) => {
    ids.set(n.id, j+1);
    for (let i = 0; i < stride/4; i++) {
      let v = n.words[i];
      if (slots.includes(i)) v = ids.get(v);
      const at = 32 + stride*j + 4*i;
      if (floatSlot(i)) {
        if (!Number.isFinite(Math.fround(v))) throw Error('Parameters must fit finite binary32');
        bytes.setFloat32(at, v, true);
      } else {
        if (!Number.isInteger(v) || v < -2147483648 || v > 2147483647) throw Error('Expected signed 32-bit integer');
        bytes.setInt32(at, v, true);
      }
    }
  });
  return bytes.buffer;
}

// Parse recipes only after native validation. Preserve exact float bits, including signed zeros.
export function decode(buffer) {
  const bytes = new DataView(buffer);
  const rev = bytes.getUint32(4, true), stride = rev === 1 ? 44 : 56;
  const dim = bytes.getUint32(16, true), profile = bytes.getUint32(20, true);
  const output = bytes.getUint32(24, true);
  if (output < 1 || output > 256 || buffer.byteLength !== 32 + stride*output) throw Error('Invalid recipe size');
  const nodes = [];
  for (let j = 0; j < output; j++) {
    const n = makeNode(j+1, 1);
    for (let i = 0; i < stride/4; i++) {
      const at = 32 + stride*j + 4*i;
      n.words[i] = floatSlot(i) ? bytes.getFloat32(at, true) : bytes.getInt32(at, true);
    }
    if (!spec(n)) throw Error('Unknown operation');
    nodes.push(n);
  }
  return {nodes, output, dim, profile};
}
