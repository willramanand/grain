import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {catalog, makeNode, ordered, encode, decode, presets, preset, fromText, toText} from './graph.js';
import {volumeMesh} from './volume.js';

test('clipboard text is canonical standard base64 of the binary recipe', () => {
  const bytes = encode(preset('Marble'));
  assert.equal(toText(bytes), Buffer.from(bytes).toString('base64'));
  assert.deepEqual(fromText(toText(bytes)), bytes);
  assert.throws(() => fromText('x'.repeat(20000)));
  assert.throws(() => fromText('x'.repeat(64)+'?'));
});

test('dual surface and voxel geometry cross one plane along each axis', () => {
  const size=6;
  for (const axis of [0,1,2]) {
    const field=Float32Array.from({length:size**3}, (_,i) => Math.floor(i/size**axis)%size);
    for (const style of ['smooth','blocks']) {
      const surface=volumeMesh(field,size,2.25,style);
      assert.equal(surface.length,(size-2)**2);
      const target = style==='smooth' ? 2.25/(size-1)-.5 : 0;
      for (const i of surface.quads) {
        assert(Math.abs(surface.positions[3*i+axis]-target)<1e-6);
      }
      assert.equal(volumeMesh(field,size,7,style).length,0);
    }
  }
});

test('every contour edge on a closed sphere has two incident faces', () => {
  const size=11;
  const field=Float32Array.from({length:size**3}, (_,i) => {
    const [x,y,z]=[0,1,2].map(a=>Math.floor(i/size**a)%size-5);
    return x*x+y*y+z*z;
  });
  const {quads}=volumeMesh(field,size,12.25,'smooth');
  const counts=new Map();
  for (let i=0;i<quads.length;i+=4) {
    for (let j=0;j<4;j++) {
      const a=quads[i+j], b=quads[i+(j+1)%4];
      assert.notEqual(a,b);
      const key=Math.min(a,b)+','+Math.max(a,b);
      counts.set(key,(counts.get(key)||0)+1);
    }
  }
  assert(counts.size>0);
  for (const count of counts.values()) assert.equal(count,2);
});

test('revision 1 fixture re-encodes byte for byte', () => {
  const file = readFileSync(new URL('../../fixtures/replay/tile.grain', import.meta.url));
  const graph = decode(Uint8Array.from(file).buffer);
  assert.deepEqual(Buffer.from(encode(graph)), file);
});

test('all presets round trip with typed sockets in 2D, 3D and 4D', () => {
  for (const name of Object.keys(presets)) {
    for (const dim of [2,3,4]) {
      const bytes = encode({...preset(name), dim});
      assert.deepEqual(encode(decode(bytes)), bytes);
    }
  }
});

test('retired operation is neither offered nor decoded', () => {
  assert(catalog.every(def => def.tag !== 2));
  assert.deepEqual(catalog.filter(def => def.name === 'Simplex').map(def => def.tag), [17]);
  const data = encode({nodes: [makeNode(1, 1)], output: 1, dim: 2, profile: 0});
  new DataView(data).setUint32(32, 2, true);
  assert.throws(() => decode(data), /Unknown operation/);
});

test('graph constraints, cycle detection and pruning', () => {
  const graph = preset('Highlands');
  const baseline = encode(graph);
  graph.nodes.push(makeNode(6, 5));
  assert.deepEqual(encode(graph), baseline);
  graph.nodes[3].words[1] = 5;
  assert.throws(() => encode(graph), /cycle/);
  graph.nodes[3].words[1] = 0;
  assert.throws(() => encode(graph), /Connect A/);
  graph.nodes[3].words[1] = 1;
  graph.nodes[2].words[1] = 1;
  assert.throws(() => ordered(graph.nodes, graph.output), /Incompatible/);
});

test('all records preserve signed offsets, links and parameters', () => {
  for (const def of catalog) {
    if (def.tag === 12) continue;
    const graph = {dim: 4, output: 2, profile: 1, nodes: [
      makeNode(1, 5), makeNode(2, def.tag, def.inputs.map(label => label === 'Domain' ? 0 : 1))
    ]};
    if (def.tag === 66) {
      assert.throws(() => encode(graph), /Incompatible/);
      graph.nodes.push(makeNode(3, 60, [1,1,1,1]));
      graph.nodes[1].words[1] = 3;
    }
    if (def.tag === 38) graph.nodes[1].words[13] = -2147483648;
    const data = encode(graph);
    assert.deepEqual(encode(decode(data)), data);
  }
});
