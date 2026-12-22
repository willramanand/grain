"""Build the family explorer for recordings made while Grain had strict and fast profiles."""
import argparse
import json
from pathlib import Path
import statistics


def key(item):
    return item["family"], item["dim"], item["layout"]


def read(folder, file):
    return json.loads((folder / file).read_text(encoding="utf8"))


def load(folder):
    by_shape = {}
    fingerprints = {}
    for profile in ("strict", "fast"):
        report = read(folder, f"families-{profile}.json")
        if report["profile"] != profile:
            raise ValueError("Mismatched profile")
        rates = {}
        for row in report["observations"]:
            ident = key(row) + (row["backend"],)
            rates.setdefault(ident, []).append(row["ns"] / (row["calls"] * row["samples"]))
            if fingerprints.setdefault(ident, row["digest"]) != row["digest"]:
                raise ValueError(f"Output digest changed for {ident}")
        for item in report["summary"]:
            data = rates.pop(key(item) + (item["backend"],))
            if len(data) != report["rounds"] or statistics.median(data) != item["median_ns_per_sample"]:
                raise ValueError(f"Invalid timings for {key(item)}")
            shape = key(item)
            by_shape.setdefault(shape, {})[profile, item["backend"]] = item["median_ns_per_sample"]
        if rates:
            raise ValueError("Missing summaries")
    reference = read(folder, "comparison.json")
    if len(reference["grain_preflight_by_pass"]) != 2:
        raise ValueError("Expected two matched-ISA passes")
    for run in reference["grain_preflight_by_pass"]:
        observed = {key(x) + (x["backend"],): x["digest"] for x in run}
        if observed != fingerprints:
            raise ValueError("Matched run and independent Grain fingerprints differ")
    matches = {key(item): item for item in reference["summary"]}
    if set(matches) != {k for k in by_shape if k[0] not in reference["excluded"]}:
        raise ValueError("Incomplete comparison coverage")
    if reference["isa"] != "avx2":
        raise ValueError("Expected the matched AVX2 comparison")
    observations = {}
    for item in reference["observations"]:
        observations.setdefault((key(item), item["engine"]), []).append(
            item["ns"] / (item["calls"] * item["samples"]))
    rows = []
    for shape, times in sorted(by_shape.items()):
        match = matches.get(shape)
        a = b = None
        if match:
            a, b = (statistics.median(observations[shape, name]) for name in ("grain", "fastnoise2"))
            if (a, b, a / b) != (match["grain_ns_per_sample"], match["fastnoise2_ns_per_sample"],
                                 match["grain_time_over_fastnoise2"]):
                raise ValueError(f"Inconsistent results for {shape}")
        rows.append([*shape, a, b, reference["excluded"].get(shape[0]),
                     *[times[p, t] for p in ("strict", "fast")
                       for t in ("scalar", "portable4", "avx2")]])
    return rows


PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Grain · Family measurements</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f8f8f3;color:#182923;font:15px/1.5 system-ui,sans-serif}
main{max-width:1240px;margin:auto;padding:4vw}h1{font-size:clamp(28px,4vw,52px);line-height:1.1;margin:.35em 0;letter-spacing:-.04em}
p{max-width:77ch}small{color:#4b665d;text-transform:uppercase;font-weight:700;letter-spacing:.1em}
.controls{display:flex;gap:10px;flex-wrap:wrap;align-items:end;margin:26px 0 16px}
label{display:grid;font-weight:600;font-size:13px;gap:5px}
select,input{font:inherit;color:inherit;padding:9px;border:1px solid #8ea099;border-radius:6px;background:white}
#count{margin:0 0 10px;color:#4b665d}section{border:1px solid #ccd6cf;border-radius:10px;overflow:auto;max-height:65vh;background:white}
table{border-spacing:0;width:100%;font-variant-numeric:tabular-nums;white-space:nowrap}
td,th{text-align:right;border-bottom:1px solid #e1e7e2;padding:11px 14px}
th{position:sticky;top:0;color:white;background:#203c33;z-index:1;font-weight:550}
td:first-child,th:first-child{text-align:left}td:first-child{font-weight:600}tr:hover{background:#f1f5ef}
.up{color:#994221}.down{color:#006346}.na{max-width:250px;white-space:normal;text-align:left;color:#53635e;font-size:13px}
code{font-size:13px}a{color:#0f5f53}
</style><main>
<small>Grain · Windows x64 · i9-13900K</small>
<h1>Family measurements</h1>
<p>Compare prepared fields by sample layout. All times are median nanoseconds per sample. Lower times are faster. These warm, short batches are diagnostic. The two libraries produce different fields.</p>
<div class="controls">
<label>View<select id="view"><option>Grain and FastNoise2 · AVX2</option><option>Grain · strict</option><option>Grain · fast</option></select></label>
<label>Family<input type="search" id="search" placeholder="Filter by name"></label>
<label>Dimension<select id="dim"><option value="">All</option><option value="2">2D</option><option value="3">3D</option><option value="4">4D</option></select></label>
<label>Layout<select id="layout"><option value="">All</option><option>grid</option><option>positions</option><option>tileable</option></select></label>
<label>Sort<select id="sort"><option>Family</option><option>Highest ratio</option><option>Lowest ratio</option></select></label>
</div>
<div id="count" aria-live="polite"></div>
<section><table><thead><tr id="head"></tr></thead><tbody id="data"></tbody></table></section>
<p id="note"></p>
<p>Tileable samples use a 4D field to generate a 2D period. Position batches have 1,051 samples. Grids and tiles have 1,056.</p>
<p><a href="comparison.csv">Comparison CSV</a> · <a href="README.md">Study notes</a></p>
</main>
<script>
const rows=ROWS_DATA;
const el=id=>document.getElementById(id);
const fmt=n=>n.toFixed(3);
function cell(tr,text,kind='td',cls=''){
 const node=document.createElement(kind);node.textContent=text;node.className=cls;tr.append(node);return node;
}
function render(){
 const mode=el('view').selectedIndex,ordering=el('sort').selectedIndex;
 const term=el('search').value.trim().toLowerCase().replaceAll(' ','_');
 const list=rows.filter(r=>r[0].includes(term)&&(!el('dim').value||r[1]===Number(el('dim').value))&&(!el('layout').value||r[2]===el('layout').value));
 const offset=mode===1?6:9;
 const ratio=r=>mode?r[offset+2]/r[offset]:r[4]?r[3]/r[4]:null;
 if(ordering)list.sort((a,b)=>ratio(a)===null?Number(ratio(b)!==null):ratio(b)===null?-1:(ordering===1?-1:1)*(ratio(a)-ratio(b)));
 const head=el('head'),data=el('data');head.replaceChildren();data.replaceChildren();
 for(const col of ['Family','Axes','Layout',...(mode?['Scalar','Portable4','AVX2','AVX2 / scalar']:['Grain','FastNoise2','Time ratio','Grain time change'])])cell(head,col,'th');
 for(const r of list){
  const tr=document.createElement('tr');data.append(tr);
  cell(tr,r[0].replaceAll('_',' '));cell(tr,r[1]+'D');cell(tr,r[2]);
  const q=ratio(r);
  if(q===null){cell(tr,r[5],'td','na').colSpan=4;continue;}
  for(const t of mode?r.slice(offset,offset+3):r.slice(3,5))cell(tr,fmt(t));
  cell(tr,fmt(q)+'×','td',q>1?'up':'down');
  if(!mode)cell(tr,(q>1?'+':'')+((q-1)*100).toFixed(1)+'%','td',q>1?'up':'down');
 }
 el('count').textContent=list.length+' rows · '+list.filter(r=>ratio(r)!==null).length+' measured ratios';
 el('note').textContent=mode?'These independent Grain runs rotate backend order. The last column divides AVX2 time by scalar time.':'The matched AVX2 runs alternate whole suites. A ratio of 1.25 means Grain took 25% more time. A ratio of 0.80 means Grain took 20% less. Unmatched rows explain the exclusion.';
}
document.querySelectorAll('select,input').forEach(node=>node.addEventListener('input',render));
render();
</script></html>"""


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("folder", type=Path)
    root = args.parse_args().folder
    values = json.dumps(load(root), allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    (root / "families.html").write_bytes((PAGE.replace("ROWS_DATA", values) + "\n").encode())
