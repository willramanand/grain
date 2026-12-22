import {fileURLToPath} from 'node:url';
import {spawnSync} from 'node:child_process';
import {mkdtempSync, readFileSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import test from 'node:test';
import {catalog, bases, makeNode, encode, decode, preset, presets} from './graph.js';

const runner = fileURLToPath(new URL('../../examples/studio/.agni/build/release/grain_studio' +
  (process.platform === 'win32' ? '.exe' : ''), import.meta.url));

function sample(folder, graph, label) {
  const bytes = encode(graph);
  assert.deepEqual(encode(decode(bytes)), bytes);
  writeFileSync(join(folder, 'source.grain'), Buffer.from(bytes));
  const request = Buffer.alloc(40);
  request.writeUInt32LE(4);
  request.writeInt32LE(-1729, 4);
  request.writeFloatLE(1, 8);
  request.writeUInt32LE(1, 32);
  writeFileSync(join(folder, 'view.bin'), request);
  const run = spawnSync(runner, [], {cwd: folder, encoding: 'utf8', timeout: 30000});
  assert.equal(run.status, 0, label + ' failed with ' + (run.error || run.status) + ' ' + run.stderr);
  const output = readFileSync(join(folder, 'surface.f32'));
  assert.equal(output.length, 64);
  for (let i = 0; i < 64; i += 4) assert(Number.isFinite(output.readFloatLE(i)));
}

test('native admission and rendering of presets and operation records', () => {
  const folder = mkdtempSync(join(tmpdir(), 'grain-interop-'));
  try {
    for (const name of Object.keys(presets)) sample(folder, preset(name), name);
    for (const def of catalog) {
      // Exercise each socket including optional fields. Positive constants
      // keep division, modulus and non-integral power within their domains.
      const inputs = def.inputs.map(label => label === 'Domain' ? 0 : 1);
      const nodes = [makeNode(1, 5), makeNode(2, def.tag, inputs)];
      if (def.tag === 12) nodes.push(makeNode(3, 1, [2]));
      if (def.tag === 66) {
        nodes[1] = makeNode(2,59,[1,1,1,1]);
        nodes.push(makeNode(3,66,[2,1]));
      }
      for (const dim of [2,3,4]) {
        if (dim === 2 && [48,61].includes(def.tag)) continue;
        if (dim === 4 && def.tag === 47) continue;
        sample(folder, {nodes, output:nodes.length, dim, profile:0}, def.name+' '+dim+'D');
      }
    }
    for (const [selector] of bases) {
      const nodes = [
        makeNode(1, 22, [], {X:1,Y:2,Z:4,W:8}),
        makeNode(2, 62, [], {Kernel:selector}),
        makeNode(3, 5),
        makeNode(4, 59, [1,2,3,3], {Octaves:2}),
      ];
      sample(folder,{nodes,output:4,dim:4,profile:1}, 'Vector mode '+selector);
    }
    for (const metric of [0,1,2,3,4,5]) {
      const flags = metric + 8*metric + 64*2 + 256*3;
      const nodes = [makeNode(1,5), makeNode(2,5,[],{Value:2.5}),
        makeNode(3,52,[1,1,2],{Rank:flags})];
      sample(folder,{nodes,output:3,dim:3,profile:0}, 'Ranked metric '+metric);
    }
  } finally {
    rmSync(folder, {recursive: true, force: true});
  }
});
