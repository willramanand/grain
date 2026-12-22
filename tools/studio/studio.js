import {catalog, bases, makeNode, slots, spec, ordered, connected, compatible, encode, decode, presets, preset, toText, fromText} from './graph.js';
import {draw} from './surface.js';
import {volumeMesh} from './volume.js';

const $ = id => document.getElementById(id);
const el = (tag, cls, text = '') => {
  const element = document.createElement(tag);
  element.className = cls;
  element.textContent = text;
  return element;
};
const get = id => graph.nodes.find(n => n.id === id);
const fmt = n => Number(n.toPrecision(5)).toString();
let graph = preset('Highlands'), selected = graph.output, pending = 0;
let zoom = 1, tx = 0, ty = 0, request = 0, timer, surface, drawing;
let importing = 0, running = Promise.resolve();
const camera = {mesh: false, yaw: .66, pitch: .63, relief: .38, moving: false};
let density = false, profiling = false, probeGeneration = 0;
const probes = new Map();
const metrics = ['Euclidean', 'Squared', 'Manhattan', 'Hybrid', 'Maximum', 'Minkowski'];
const combinations = ['First', 'Second', 'Difference', 'Sum', 'Product', 'Ratio'];
const undo = [], redo = [];
const defaultHint = 'Click an output, then an input to connect';
const viewFields = ['side', 'seed', 'step', 'x', 'y', 'z', 'w'];
const short = item => '#' + item.id + ' ' + spec(item).name;

function status(message, error = false) {
  $('status').textContent = message;
  $('status').classList.toggle('error', error);
}

function remember() {
  if (undo.length >= 80) undo.shift();
  undo.push(structuredClone(graph));
  redo.length = 0;
}

function history(from, to) {
  if (!from.length) return;
  to.push(graph);
  graph = from.pop();
  selected = graph.output || graph.nodes.at(-1)?.id;
  pending = 0;
  refresh();
  fit();
}

function arrange() {
  const levels = new Map([[0, -1]]), columns = [];
  const spacing = profiling ? 242 : 184;
  for (const n of ordered(graph.nodes, graph.output, true)) {
    const col = 1 + Math.max(-1, ...slots.map(i => levels.get(n.words[i])));
    levels.set(n.id, col);
    (columns[col] ??= []).push(n);
  }
  columns.forEach((nodes, col) => {
    nodes.forEach((n, i) => {
      n.x = col * 232;
      const inputs = slots.map(slot => get(n.words[slot])).filter(Boolean);
      const center = inputs.length ? inputs.reduce((sum, item) => sum + item.y, 0) / inputs.length
        : (i - (nodes.length-1)/2)*spacing - 50;
      n.y = i ? Math.max(center, nodes[i-1].y + spacing) : center;
    });
  });
  renderNodes();
  fit();
}

function transform() {
  $('layer').style.transform = 'translate(' + tx + 'px,' + ty + 'px) scale(' + zoom + ')';
}

function fit() {
  const nodes = graph.nodes;
  if (!nodes.length) return;
  const minX = Math.min(...nodes.map(n => n.x)), minY = Math.min(...nodes.map(n => n.y));
  const w = Math.max(...nodes.map(n => n.x + 184)) - minX;
  const h = Math.max(...nodes.map(n => n.y + 68 + spec(n).inputs.length*25)) - minY + (profiling ? 58 : 0);
  const b = $('board');
  zoom = Math.max(.045, Math.min(1.25, (b.clientWidth-60)/w, (b.clientHeight-84)/h));
  tx = (b.clientWidth - w*zoom)/2 - minX*zoom;
  ty = (b.clientHeight - h*zoom)/2 - minY*zoom - 12;
  transform();
}

function rescale(mult, x = $('board').clientWidth/2, y = $('board').clientHeight/2) {
  const next = Math.max(.045, Math.min(2, zoom * mult));
  tx = x - (x-tx)*next/zoom;
  ty = y - (y-ty)*next/zoom;
  zoom = next;
  transform();
}

function wires() {
  const links = $('links');
  links.replaceChildren();
  for (const dest of graph.nodes) {
    spec(dest).inputs.forEach((_, i) => {
      const src = get(dest.words[slots[i]]);
      if (!src) return;
      const x = src.x + 184, y = src.y + 50, u = dest.x, v = dest.y + 50 + 25*i;
      const bow = Math.max(36, Math.abs(x-u)*.42);
      const path = document.createElementNS(links.namespaceURI, 'path');
      path.setAttribute('d', ['M',x,y,'C',x+bow,y,u-bow,v,u,v].join(' '));
      if (selected === src.id || selected === dest.id) path.classList.add('active');
      links.append(path);
    });
  }
}

function connect(n, i, id) {
  const source = get(id), label = spec(n).inputs[i];
  if (source && !compatible(source, label)) {
    status(label === 'Layered warp' ? 'Choose a Progressive field or Independent field'
      : 'Domain sockets accept a Transform domain. Field sockets accept scalar values.', true);
    return;
  }
  const slot = slots[i], old = n.words[slot];
  n.words[slot] = id;
  try {
    ordered(graph.nodes, graph.output, true);
  } catch (err) {
    n.words[slot] = old;
    status(err.message, true);
    inspect();
    return;
  }
  n.words[slot] = old;
  remember();
  n.words[slot] = id;
  if ((n.words[0] === 39 || n.words[0] === 40) && slot === 11 && id) n.words[3] = 0;
  pending = 0;
  selected = n.id;
  refresh();
}

function socket(label, callback) {
  const b = el('button', 'socket');
  b.title = label;
  b.setAttribute('aria-label', label);
  b.onclick = callback;
  return b;
}

function focusNode(id) {
  selected = id;
  pending = 0;
  renderNodes();
  inspect();
}

function renderNodes() {
  $('hint').textContent = pending ? 'Linking #' + pending + ' · choose an input or press Esc' : defaultHint;
  const container = $('nodes');
  container.replaceChildren();
  for (const n of graph.nodes) {
    const def = spec(n);
    const card = el('div', 'node');
    card.dataset.group = def.group;
    card.classList.toggle('chosen', selected === n.id);
    card.classList.toggle('result', graph.output === n.id);
    card.style.left = n.x + 'px';
    card.style.top = n.y + 'px';
    const header = el('button', 'name', def.name);
    header.append(el('small','', '#' + n.id));
    header.onclick = () => focusNode(n.id);
    header.onpointerdown = e => drag(e, n, card);
    card.append(header);
    def.inputs.forEach((label, i) => {
      const row = el('div', 'row');
      const port = socket('Connect ' + label + ' of #' + n.id, () => {
        if (pending) connect(n, i, pending);
        else focusNode(n.id);
      });
      const id = n.words[slots[i]];
      port.classList.toggle('linked', !!id);
      const fallback = label === 'Domain' ? 'world' : label.endsWith('?') ? 'optional' : 'unlinked';
      row.append(port, label.replace('?', ''), el('small','', id ? '#' + id : fallback));
      card.append(row);
    });
    const output = socket('Link from #' + n.id, () => {
      pending = pending === n.id ? 0 : n.id;
      renderNodes();
    });
    output.classList.add('source');
    output.classList.toggle('pending', pending === n.id);
    const first = def.parameters[0];
    const text = first ? first.label + ' ' + fmt(n.words[first.slot]) : def.group;
    card.append(output, el('div', 'summary', (graph.output === n.id ? 'OUT · ' : '') + text));
    if (profiling && def.tag !== 12) {
      const probe = probes.get(n.id) || el('div', 'probe', 'Waiting…');
      probes.set(n.id, probe);
      card.append(probe);
    }
    container.append(card);
  }
  wires();
}

function choices(label, entries, current, change) {
  const control = el('select', '');
  for (const [id, name] of entries) control.add(new Option(name, id));
  control.value = current;
  control.onchange = () => change(+control.value);
  field(label, control);
}

function field(label, control) {
  const wrapper = el('label', '', label);
  wrapper.append(control);
  $('controls').append(wrapper);
}

function inspect() {
  const n = get(selected);
  $('selected').textContent = n ? short(n) : 'Select a node';
  $('controls').replaceChildren();
  $('result').disabled = !n || selected === graph.output || n.words[0] === 12;
  $('remove').disabled = !n;
  $('help').textContent = 'Only connected ancestors of the output are saved. Drag node headers to move them.';
  showProfile();
  if (!n) return;
  const def = spec(n);
  def.inputs.forEach((label, i) => {
    const candidates = graph.nodes.filter(v => n !== v && compatible(v, label));
    const zero = label === 'Domain' ? 'World' : label.endsWith('?') ? 'Default' : 'Choose…';
    choices(label.replace('?', ''), [[0, zero], ...candidates.map(v => [v.id, short(v)])],
      n.words[slots[i]], id => connect(n, i, id));
  });
  function change(slot, value) {
    remember();
    n.words[slot] = value;
    refresh();
  }
  for (const {label, slot} of def.parameters) {
    if (label === 'Strength' && n.words[11]) continue;
    if (label === 'Gain' && ([59,60].includes(def.tag) || ([39,40].includes(def.tag) && n.words[2]))) continue;
    if (label === 'Rank') {
      const value = n.words[slot];
      const part = (title, values, shift, mask) => {
        const entries = values.map((name,i) => [i,name]);
        choices(title, entries, (value >> shift) & mask,
          v => change(slot, (value & ~(mask << shift)) | (v << shift)));
      };
      const ranks = ['Nearest', 'Second', 'Third', 'Fourth'];
      part('Metric', metrics, 0, 7);
      part('First rank', ranks, 6, 3);
      if (def.tag === 52) {
        part('Second rank', ranks, 8, 3);
        part('Distance', combinations, 3, 7);
      }
      continue;
    }
    if (label === 'Kernel') {
      choices(label, bases, n.words[slot], v => change(slot, v));
      continue;
    }
    const options = {
      Normalize: ['Raw', 'Normalized'],
      Plane: ['XY', 'XZ', 'YZ', 'XW', 'YW', 'ZW'],
      Axis: ['X', 'Y', 'Z', 'W'],
      Metric: metrics,
      Improve: ['XY', 'XZ'],
      Interpolation: ['Linear', 'Hermite', 'Quintic']
    }[label];
    if (options) {
      const extra = label === 'Metric' && def.tag === 20;
      const value = n.words[slot];
      choices(label, options.map((text, i) => [i, text]), extra ? value % 8 : value,
        v => change(slot, extra ? value - value%8 + v : v));
      if (extra) {
        choices('Distance', combinations.map((text, i) => [i, text]), Math.floor(value/8),
          v => change(slot, 8*v + value%8));
      }
    } else {
      const input = el('input', '');
      input.type = 'number';
      input.step = slot === 7 || slot === 13 ? '1' : 'any';
      input.value = n.words[slot];
      input.onchange = () => {
        if (!Number.isFinite(input.valueAsNumber)) input.value = n.words[slot];
        else change(slot, input.valueAsNumber);
      };
      field(label, input);
    }
  }
}

function showProfile() {
  const probe = probes.get(selected);
  $('timing').textContent = profiling && probe?.title ? probe.title : '';
}

function drag(e, node, card) {
  if (e.button !== 0) return;
  const handle = e.currentTarget;
  handle.setPointerCapture(e.pointerId);
  const x0 = node ? node.x : tx, y0 = node ? node.y : ty;
  let moved = false;
  handle.onpointermove = p => {
    const dx = p.clientX - e.clientX, dy = p.clientY - e.clientY;
    if (!moved && Math.hypot(dx,dy) < 3) return;
    if (!moved && node) remember();
    moved = true;
    if (node) {
      node.x = x0 + dx/zoom;
      node.y = y0 + dy/zoom;
      card.style.left = node.x + 'px';
      card.style.top = node.y + 'px';
      wires();
    } else {
      tx = x0 + dx;
      ty = y0 + dy;
      transform();
    }
  };
  handle.onlostpointercapture = () => {
    handle.onpointermove = null;
    $('undo').disabled = !undo.length;
    $('redo').disabled = !redo.length;
  };
}

function updateView() {
  $('tileable').disabled = graph.dim !== 4;
  const tile = graph.dim === 4 && $('tileable').checked;
  $('x').disabled = $('y').disabled = tile;
  $('z').disabled = tile || graph.dim < 3;
  $('w').disabled = tile || graph.dim < 4;
  $('density').disabled = tile || graph.dim < 3;
  if (density && $('density').disabled) mode('map', false);
}

function refresh() {
  $('dim').value = graph.dim;
  $('profile').value = graph.profile;
  updateView();
  $('undo').disabled = !undo.length;
  $('redo').disabled = !redo.length;
  inspect();
  renderNodes();
  queue();
}

function bind() {
  $('profileNodes').onclick = () => {
    profiling = !profiling;
    $('profileNodes').setAttribute('aria-pressed', String(profiling));
    arrange();
    queue();
  };
  for (const name of Object.keys(presets)) $('presets').add(new Option(name, name));
  for (const name of new Set(catalog.map(d => d.group))) {
    const group = el('optgroup', '');
    group.label = name;
    for (const def of catalog.filter(d => d.group === name)) group.append(new Option(def.name, def.tag));
    $('catalog').add(group);
  }
  $('load').onclick = () => replaceGraph(preset($('presets').value));
  $('undo').onclick = () => history(undo, redo);
  $('redo').onclick = () => history(redo, undo);
  $('board').onpointerdown = e => {
    if (e.target === $('board')) drag(e);
  };
  $('board').onwheel = e => {
    e.preventDefault();
    const b = $('board').getBoundingClientRect();
    rescale(Math.exp(-e.deltaY*.001), e.clientX-b.left, e.clientY-b.top);
  };
  $('in').onclick = () => rescale(1.2);
  $('out').onclick = () => rescale(1/1.2);
  $('fit').onclick = fit;
  $('layout').onclick = () => { remember(); arrange(); refresh(); };
  window.addEventListener('resize', fit);
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') { pending = 0; renderNodes(); }
    if ($('recipeText').open || ['INPUT','SELECT','TEXTAREA'].includes(e.target.tagName)) return;
    if (e.key === 'Delete') $('remove').click();
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
      e.preventDefault();
      $(e.shiftKey ? 'redo' : 'undo').click();
    }
  });
  $('add').onclick = () => {
    if (graph.nodes.length >= 256) return status('The editor holds up to 256 nodes', true);
    remember();
    const tag = +$('catalog').value;
    const n = makeNode(1+Math.max(0,...graph.nodes.map(v => v.id)), tag);
    const src = get(selected);
    const label = spec(n).inputs[0];
    if (src && label && compatible(src, label)) n.words[1] = src.id;
    if (tag !== 12 && (!graph.output || n.words[1] === graph.output)) graph.output = n.id;
    graph.nodes.push(n);
    selected = n.id;
    pending = 0;
    arrange();
    refresh();
  };
  $('remove').onclick = () => {
    remember();
    graph.nodes = graph.nodes.filter(n => n.id !== selected);
    for (const n of graph.nodes) {
      for (const slot of slots) if (n.words[slot] === selected) n.words[slot] = 0;
    }
    if (graph.output === selected) graph.output = graph.nodes.filter(n => n.words[0] !== 12).at(-1)?.id || 0;
    selected = graph.output || graph.nodes.at(-1)?.id;
    pending = 0;
    refresh();
  };
  $('result').onclick = () => { remember(); graph.output = selected; refresh(); };
  for (const id of ['dim','profile']) $(id).onchange = () => {
    remember();
    graph[id] = +$(id).value;
    refresh();
  };
  $('next').onclick = () => {
    $('seed').value = crypto.getRandomValues(new Int32Array(1))[0];
    queue();
  };
  for (const key of viewFields) $(key).oninput = queue;
  $('tileable').oninput = () => { updateView(); queue(); };
  for (const key of ['palette','stretch','relief']) $(key).oninput = redraw;
  for (const id of ['map','mesh','density']) $(id).onclick = () => mode(id);
  for (const key of ['backend','cube']) $(key).oninput = queue;
  $('level').oninput = $('style').oninput = redraw;
  $('back').onclick = () => scrollVolume(-1);
  $('forward').onclick = () => scrollVolume(1);
  const image = $('image');
  image.onwheel = e => {
    if (!e.deltaY || $('x').disabled || e.ctrlKey) return;
    e.preventDefault();
    if (density) {
      scrollVolume(Math.sign(e.deltaY));
      return;
    }
    // Keep the selected sample stationary as the domain spacing changes.
    const step = +$('step').value, next = step * Math.exp(Math.sign(e.deltaY)*.14);
    if (!(next > 0 && Number.isFinite(next))) return;
    const box = image.getBoundingClientRect();
    const delta = (step - next)*+$('side').value;
    const x = camera.mesh ? .5 : (e.clientX-box.left)/box.width;
    const y = camera.mesh ? .5 : (e.clientY-box.top)/box.height;
    $('x').value = +$('x').value + x*delta;
    $('y').value = +$('y').value + y*delta;
    $('step').value = next;
    queue();
  };
  image.onpointerdown = e => {
    if (!camera.mesh && $('x').disabled) return;
    image.setPointerCapture(e.pointerId);
    camera.moving = true;
  };
  image.onpointermove = e => {
    if (camera.mesh && camera.moving) {
      camera.yaw += e.movementX*.009;
      camera.pitch = Math.min(1.55, Math.max(.03, camera.pitch+e.movementY*.009));
      redraw();
    }
    if (camera.mesh || !surface || surface.plan.depth > 1) return;
    const n = surface.plan.side;
    const bounds = image.getBoundingClientRect();
    if (camera.moving && !$('x').disabled && (e.movementX || e.movementY)) {
      const size = n * +$('step').value;
      $('x').value = +$('x').value - e.movementX*size/bounds.width;
      $('y').value = +$('y').value - e.movementY*size/bounds.height;
      queue();
      return;
    }
    if ($('save').disabled) return;
    const index = v => Math.max(0, Math.min(n-1, Math.floor(n*v)));
    const x = index((e.clientX-bounds.left)/bounds.width);
    const y = index((e.clientY-bounds.top)/bounds.height);
    $('readout').textContent = '[' + x + ', ' + y + ']  ' + fmt(surface.pixels[x+n*y]);
  };
  image.onlostpointercapture = () => { camera.moving = false; redraw(); };
  image.onpointerleave = () => { if (!camera.mesh) $('readout').textContent = ''; };
  $('save').onclick = () => download('field.grain', new Blob([surface.recipe]));
  $('raw').onclick = () => download('surface.f32', new Blob([surface.raw]));
  $('png').onclick = () => image.toBlob(blob => download('surface.png', blob));
  $('open').onclick = () => $('file').click();
  $('text').onclick = () => {
    $('textStatus').textContent = '';
    $('encoded').value = $('save').disabled ? '' : toText(surface.recipe);
    $('recipeText').showModal();
    $('encoded').select();
  };
  $('closeText').onclick = () => $('recipeText').close();
  $('recipeText').onclose = () => { importing++; };
  $('copyText').onclick = async () => {
    try {
      await navigator.clipboard.writeText($('encoded').value);
      $('textStatus').textContent = 'Copied';
    } catch {
      $('encoded').select();
      $('textStatus').textContent = 'Use your browser’s Copy command';
    }
  };
  $('importText').onclick = async () => {
    const current = ++importing;
    try {
      const bytes = fromText($('encoded').value);
      await render(bytes, {side:1}, '/validate');
      if (!$('recipeText').open || current !== importing) return;
      replaceGraph(decode(bytes));
      $('recipeText').close();
    } catch (err) {
      if (current === importing) $('textStatus').textContent = err.message;
    }
  };
  $('file').onchange = async () => {
    const file = $('file').files[0];
    $('file').value = '';
    if (!file) return;
    const token = request, current = ++importing;
    try {
      if (file.size > 32 + 256 * 56) throw Error('File exceeds the graph limit');
      const bytes = await file.arrayBuffer();
      await render(bytes, {side:1}, '/validate');
      if (token === request && current === importing) replaceGraph(decode(bytes));
    } catch (err) {
      if (token === request && current === importing) status(err.message, true);
    }
  };
}

function download(name, blob) {
  const link = el('a','');
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function replaceGraph(next) {
  remember();
  graph = next;
  pending = 0;
  selected = graph.output;
  arrange();
  refresh();
}

function scrollVolume(direction) {
  const delta = direction * +$('step').value * +$('cube').value / 4;
  $('z').value = +$('z').value + delta;
  queue();
}

function mode(id, resample = true) {
  const wasVolume = density;
  density = id === 'density';
  camera.mesh = id !== 'map';
  $('height').hidden = id !== 'mesh';
  $('volumeTools').hidden = $('volumeSide').hidden = !density;
  $('side').parentElement.hidden = density;
  $('stretch').parentElement.hidden = density;
  for (const key of ['map','mesh','density']) $(key).setAttribute('aria-pressed', String(key === id));
  $('image').classList.toggle('terrain', camera.mesh);
  $('readout').textContent = density ? 'Drag to orbit · Scroll Z' : camera.mesh ? 'Drag to orbit' : '';
  if (resample && wasVolume !== density) queue();
  else redraw();
}

function redraw() {
  if (!surface || drawing) return;
  drawing = requestAnimationFrame(() => {
    drawing = 0;
    if (density !== (surface.plan.depth > 1)) return;
    const level = $('level').valueAsNumber;
    const style = $('style').value;
    if (density && !Number.isFinite(level)) return;
    if (density && (surface.level !== level || surface.style !== style)) {
      surface.geometry = volumeMesh(surface.pixels, surface.plan.side, level, style);
      surface.level = level;
      surface.style = style;
      $('readout').textContent = surface.geometry.length ? 'Drag to orbit · Scroll Z' : 'No crossing · Adjust level or Z';
    }
    draw($('image'), surface.pixels, surface.plan, {...camera, mode: $('palette').value,
      geometry: surface.geometry, relief: +$('relief').value, stretch: $('stretch').checked});
  });
}

async function render(recipe, config, url = '/preview') {
  const response = await fetch(url, {
    method: 'POST',
    headers: {'Content-Type': 'application/octet-stream', 'X-View': JSON.stringify(config)},
    body: recipe
  });
  if (!response.ok) {
    const error = Error(await response.text() || 'Preview unavailable');
    error.record = Number(response.headers.get('X-Grain-Node'));
    throw error;
  }
  const plan = JSON.parse(response.headers.get('X-Plan'));
  const raw = await response.arrayBuffer();
  const buffer = new DataView(raw);
  const pixels = new Float32Array(plan.side**2 * plan.depth);
  for (let i = 0; i < pixels.length; i++) pixels[i] = buffer.getFloat32(i*4, true);
  return {pixels, recipe, raw, plan};
}

// Each node is the root of its own native request. This measures the
// complete upstream graph including shared inputs, not a subtraction.
async function profileNodes(config, generation) {
  const view = {...config, side:48, depth:1};
  for (const n of graph.nodes) {
    if (generation !== probeGeneration || !profiling) return;
    const probe = probes.get(n.id);
    if (!probe) continue;
    try {
      const bytes = encode({...graph, output:n.id});
      const job = render(bytes, view, '/validate');
      running = job.catch(() => {});
      const {pixels,plan} = await job;
      if (generation !== probeGeneration) return;
      const canvas = el('canvas', '');
      draw(canvas, pixels, plan, {stretch:true, mode:'gray'});
      probe.replaceChildren(canvas, fmt(plan.fill_ns / pixels.length) + ' ns/pt');
      probe.title = '48 × 48 XY · ' + plan.backend + ' · ' + plan.fill_ns + ' ns including inputs';
    } catch (err) {
      if (generation !== probeGeneration) return;
      probe.textContent = 'Unavailable';
      probe.title = err.message;
      probe.classList.add('error');
    }
    if (n.id === selected) showProfile();
  }
}

function queue() {
  const token = ++request;
  const generation = ++probeGeneration;
  probes.clear();
  showProfile();
  if (profiling) renderNodes();
  clearTimeout(timer);
  for (const key of ['save','raw','png']) $(key).disabled = true;
  $('stage').style.opacity = '.48';
  $('range').textContent = '';
  if (!camera.mesh) $('readout').textContent = '';
  $('plan').textContent = '';
  status('Rendering…');
  timer = setTimeout(async () => {
    // One native request per tab at a time. Coalesce changes during long renders.
    await running;
    if (token !== request) return;
    const config = {tileable: graph.dim === 4 && $('tileable').checked, backend:$('backend').value};
    try {
      for (const id of viewFields) {
        if ($(id).disabled) continue;
        if ($(id).value === '') throw Error('Enter a ' + id + ' value');
        config[id] = +$(id).value;
      }
      if (density) config.side = config.depth = +$('cube').value;
      const bytes = encode(graph);
      const job = render(bytes, config);
      running = job.catch(() => {});
      const data = await job;
      if (token !== request) return;
      surface = data;
      const p = data.plan;
      const count = new DataView(bytes).getUint32(24, true);
      status('Live   /   ' + count + ' of ' + graph.nodes.length + ' nodes connected   /   ' + bytes.byteLength + ' B');
      $('range').textContent = fmt(p.min) + ' … ' + fmt(p.max);
      $('plan').textContent = ['v'+p.revision, p.dimensions+'D', p.backend+' ×'+p.lanes,
        p.evaluations+' evals', p.live_slots+' slots', p.scratch_bytes+' B scratch',
        fmt(p.fill_ns/1e6)+' ms fill'].join('   ·   ');
      $('plan').title = 'Input limit ±' + p.input_limit + ' / Output bound ±' + p.output_bound;
      for (const key of ['save','raw','png']) $(key).disabled = false;
      $('stage').style.opacity = '1';
      redraw();
    } catch (err) {
      if (token !== request) return;
      const node = err.record && connected(graph)[err.record-1];
      status(node ? short(node) + ' · ' + err.message : err.message, true);
    }
    if (profiling && config.side && generation === probeGeneration) profileNodes(config, generation);
  }, 140);
}

bind();
arrange();
refresh();
