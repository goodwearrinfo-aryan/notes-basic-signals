#!/usr/bin/env python3
"""Combine everything into one self-contained file: signals/studio.html.

One artifact, four views — live signals, the 19-pattern rulebook, the translated
notebook, and the Pine source to paste into TradingView. Everything is inlined,
so it opens straight from disk with no server and no fetch.

  python3 signals/build.py --fixture                    # deterministic demo
  python3 signals/build.py --symbols-file watchlist.txt # live NSE scan
  python3 signals/build.py                              # reuse signals.json

Tests run first and the build aborts if any pattern check fails.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import engine  # noqa: E402

TRANSLATION = os.path.join(os.path.dirname(HERE), "Notes-Basic-English-Translation.md")


def run_tests() -> int:
    r = subprocess.run([sys.executable, os.path.join(HERE, "tests.py")],
                       capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip())
    return r.returncode


def build_payload(args) -> dict:
    if args.symbols or args.symbols_file or args.fixture:
        cmd = [sys.executable, os.path.join(HERE, "scanner.py"),
               "--out", os.path.join(HERE, "signals.json"),
               "--period", args.period, "--interval", args.interval,
               "--lookback", str(args.lookback)]
        if args.symbols:
            cmd += ["--symbols"] + args.symbols
        if args.symbols_file:
            cmd += ["--symbols-file", args.symbols_file]
        if args.fixture:
            cmd += ["--fixture"]
        subprocess.run(cmd, check=True, capture_output=True, text=True)

    with open(os.path.join(HERE, "signals.json")) as f:
        scan = json.load(f)

    pine_path = os.path.join(HERE, "notes_signals.pine")
    pine = open(pine_path).read() if os.path.exists(pine_path) else ""
    notebook = ""
    if not args.no_notebook and os.path.exists(TRANSLATION):
        notebook = open(TRANSLATION).read()

    return {
        "generated": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "source": "fixture" if args.fixture else "live" if scan.get("signals") else "reused",
        "scan": scan,
        "patterns": engine.patterns_json(),
        "thresholds": engine.THRESHOLDS,
        "pine": pine,
        "notebook": notebook,
    }


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Notes Basic — Studio</title>
<style>
  :root{--bg:#0e1116;--panel:#161b22;--line:#232a33;--txt:#d7dde4;--dim:#8b949e;
    --up:#2ebd8b;--down:#f2555a;--warn:#d9a03c;--acc:#4c8dff}
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--txt);
    font:14px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
  header{padding:16px 22px 0;background:var(--panel);border-bottom:1px solid var(--line)}
  h1{margin:0 0 2px;font-size:17px}
  .sub{color:var(--dim);font-size:12px;padding-bottom:12px}
  nav{display:flex;gap:2px}
  nav button{background:none;border:0;border-bottom:2px solid transparent;color:var(--dim);
    padding:9px 14px;font-size:13px;cursor:pointer;font-family:inherit}
  nav button.on{color:var(--txt);border-bottom-color:var(--acc)}
  .bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;padding:11px 22px;
    border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg);z-index:3}
  input,select{background:#0d1117;color:var(--txt);border:1px solid var(--line);
    border-radius:6px;padding:6px 9px;font-size:13px;font-family:inherit}
  input[type=number]{width:96px}
  label.chk{display:flex;gap:6px;align-items:center;color:var(--dim);font-size:13px}
  .grow{flex:1}
  main{padding:6px 22px 50px}
  table{width:100%;border-collapse:collapse}
  th{position:sticky;top:52px;background:var(--bg);text-align:left;color:var(--dim);
    font-weight:600;font-size:11px;text-transform:uppercase;letter-spacing:.6px;
    padding:10px 8px;border-bottom:1px solid var(--line);cursor:pointer;white-space:nowrap}
  td{padding:9px 8px;border-bottom:1px solid var(--line);vertical-align:middle}
  tbody tr:hover{background:#12171e}
  .num{font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap}
  .note{color:var(--dim);font-size:12px}
  .pg{color:var(--dim);font-size:11px;border:1px solid var(--line);border-radius:4px;padding:1px 5px;margin-left:6px}
  .dir{font-size:11px;font-weight:700;letter-spacing:.5px;padding:3px 8px;border-radius:5px;text-transform:uppercase}
  .dir.long{background:rgba(46,189,139,.15);color:var(--up)}
  .dir.short{background:rgba(242,85,90,.15);color:var(--down)}
  .dir.zone{background:rgba(217,160,60,.15);color:var(--warn)}
  .rr.good{color:var(--up)}.rr.bad{color:var(--warn)}
  .dots{display:inline-flex;gap:3px}
  .dot{width:7px;height:7px;border-radius:50%;background:#2b323b}
  .dot.on{background:var(--acc)}
  .card{border:1px solid var(--line);border-radius:10px;background:var(--panel);
    padding:14px 16px;margin:0 0 12px}
  .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:12px}
  .card h3{margin:0 0 6px;font-size:14px}
  .kv{display:grid;grid-template-columns:78px 1fr;gap:3px 10px;font-size:12.5px;margin-top:8px}
  .kv b{color:var(--dim);font-weight:600}
  code{background:#0d1117;padding:1px 5px;border-radius:4px;font-size:12px}
  .empty{padding:60px 20px;text-align:center;color:var(--dim)}
  pre{background:#0d1117;border:1px solid var(--line);border-radius:8px;padding:14px;
    overflow:auto;font-size:12px;line-height:1.5;max-height:78vh}
  article{max-width:820px}
  article h1{font-size:20px;margin:26px 0 8px}
  article h2{font-size:16px;margin:26px 0 6px;border-bottom:1px solid var(--line);padding-bottom:5px}
  article h3{font-size:14px;margin:18px 0 4px;color:var(--txt)}
  article p,article li{color:#c3ccd5;font-size:13.5px}
  article hr{border:0;border-top:1px solid var(--line);margin:22px 0}
  article blockquote{border-left:2px solid var(--acc);margin:8px 0;padding:2px 12px;color:var(--dim)}
  .hide{display:none}
  .btn{background:#0d1117;border:1px solid var(--line);color:var(--txt);border-radius:6px;
    padding:6px 11px;font-size:12px;cursor:pointer}
</style></head><body>
<header>
  <h1>Notes Basic — Studio</h1>
  <div class="sub" id="meta"></div>
  <nav id="nav">
    <button data-t="signals" class="on">Signals</button>
    <button data-t="rulebook">Rulebook · 19</button>
    <button data-t="notebook">Notebook</button>
    <button data-t="pine">Pine v6</button>
  </nav>
</header>

<div class="bar" id="barSignals">
  <input id="q" placeholder="symbol…" size="12">
  <select id="dir"><option value="">long + short</option><option>long</option><option>short</option></select>
  <select id="pat"><option value="">all 19 patterns</option></select>
  <label class="chk">min conf <input id="conf" type="range" min="0" max="5" value="0" style="width:80px"><span id="confv">0</span></label>
  <label class="chk"><input id="rr2" type="checkbox"> 1:2 only (p25)</label>
  <label class="chk">capital <input id="cap" type="number" value="200000" step="10000"></label>
  <label class="chk">risk % <input id="risk" type="number" value="1" step="0.25" style="width:64px"></label>
  <div class="grow"></div>
  <span class="note" id="count"></span>
</div>
<div class="bar hide" id="barRulebook">
  <select id="rdir"><option value="">all directions</option><option value="long">long</option><option value="short">short</option><option value="zone">zone-dependent</option></select>
  <span class="note">Thresholds the notebook only describes qualitatively are marked DERIVED — they are mine, not the writer's.</span>
</div>
<div class="bar hide" id="barPine">
  <button class="btn" id="copy">copy to clipboard</button>
  <span class="note">Paste into the TradingView Pine Editor. Not compiled here — expect to fix syntax on first load.</span>
</div>
<div class="bar hide" id="barNotebook"><span class="note">Full English translation of all 36 scanned pages.</span></div>

<main>
  <section id="tSignals">
    <table><thead><tr>
      <th data-k="symbol">Symbol</th><th data-k="bar_time">Bar</th><th data-k="name">Pattern</th>
      <th>Bars</th><th data-k="direction">Dir</th><th data-k="entry" class="num">Entry</th>
      <th data-k="stop" class="num">Stop</th><th data-k="target" class="num">Target</th>
      <th data-k="rr" class="num">R:R</th><th data-k="qty" class="num">Qty</th>
      <th data-k="riskamt" class="num">Risk</th><th data-k="score">Conf</th>
    </tr></thead><tbody id="rows"></tbody></table>
    <div class="empty" id="empty" hidden>nothing matches those filters</div>
    <div class="note" style="margin-top:16px" id="foot"></div>
  </section>
  <section id="tRulebook" class="hide"><div class="grid" id="cards"></div></section>
  <section id="tNotebook" class="hide"><article id="nb"></article></section>
  <section id="tPine" class="hide"><pre id="pine"></pre></section>
</main>

<script id="data" type="application/json">__PAYLOAD__</script>
<script>
const D = JSON.parse(document.getElementById('data').textContent);
const SIGS = D.scan.signals || [];
const CHECKS = ['trend_ema','zone','volume_confirms','timeframe_ok','rsi_not_overbought','rsi_not_oversold'];
let sortKey='score', sortDir=-1;
const fmt=(n,d=2)=>n==null?'—':Number(n).toLocaleString('en-IN',{minimumFractionDigits:d,maximumFractionDigits:d});
const fmt0=n=>n==null?'—':Math.round(n).toLocaleString('en-IN');
const esc=s=>String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));

function candles(bars,w=74,h=34){
  if(!bars||!bars.length) return '';
  const hi=Math.max(...bars.map(b=>b.h)), lo=Math.min(...bars.map(b=>b.l));
  const span=Math.max(hi-lo,1e-9), pad=3, bw=(w-pad*2)/bars.length;
  let s=`<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">`;
  bars.forEach((b,i)=>{
    const y=v=>pad+(hi-v)/span*(h-pad*2), up=b.c>=b.o, col=up?'#2ebd8b':'#f2555a';
    const cx=pad+bw*i+bw/2;
    s+=`<line x1="${cx}" y1="${y(b.h)}" x2="${cx}" y2="${y(b.l)}" stroke="${col}" stroke-width="1"/>`;
    const top=y(Math.max(b.o,b.c)), bot=y(Math.min(b.o,b.c));
    s+=`<rect x="${cx-bw*0.32}" y="${top}" width="${bw*0.64}" height="${Math.max(bot-top,1)}" fill="${col}"/>`;
  });
  return s+'</svg>';
}
const qtyOf=(s,cap,risk)=>{const r=s.plan.risk;return (!r||r<=0||!cap||!risk)?0:Math.floor(cap*risk/r);};

function render(){
  const q=document.getElementById('q').value.trim().toUpperCase();
  const dir=document.getElementById('dir').value, pat=document.getElementById('pat').value;
  const mc=+document.getElementById('conf').value;
  const onlyRR=document.getElementById('rr2').checked;
  const cap=+document.getElementById('cap').value||0, risk=(+document.getElementById('risk').value||0)/100;
  document.getElementById('confv').textContent=mc;
  let rows=SIGS.filter(s=>(!q||s.symbol.toUpperCase().includes(q))&&(!dir||s.plan.direction===dir)
    &&(!pat||s.key===pat)&&s.confluence.score>=mc&&(!onlyRR||s.plan.meets_min_rr));
  rows.sort((a,b)=>{
    const g=s=>sortKey==='direction'?s.plan.direction
      :sortKey==='qty'?qtyOf(s,cap,risk)
      :sortKey==='riskamt'?qtyOf(s,cap,risk)*s.plan.risk
      :sortKey==='score'?s.confluence.score
      :s[sortKey]??s.plan[sortKey];
    const x=g(a),y=g(b);
    return (typeof x==='string'?String(x).localeCompare(String(y)):x-y)*sortDir;
  });
  document.getElementById('rows').innerHTML=rows.map(s=>{
    const p=s.plan, q2=qtyOf(s,cap,risk);
    const dots=CHECKS.filter(c=>c in s.confluence.checks)
      .map(c=>`<span class="dot ${s.confluence.checks[c]?'on':''}" title="${c}"></span>`).join('');
    return `<tr><td class="sym" style="font-weight:600">${esc(s.symbol)}</td>
      <td class="note">${esc(s.bar_time)}</td>
      <td><b>${esc(s.name)}</b><span class="pg">${esc(s.page)}</span><div class="note">${esc(s.note)}</div></td>
      <td>${candles(s.bars)}</td><td><span class="dir ${p.direction}">${p.direction}</span></td>
      <td class="num">${fmt(p.entry)}</td><td class="num">${fmt(p.stop)}</td><td class="num">${fmt(p.target)}</td>
      <td class="num rr ${p.meets_min_rr?'good':'bad'}">${fmt(p.rr)}</td>
      <td class="num">${q2?fmt0(q2):'—'}</td><td class="num">${q2?'₹'+fmt0(q2*p.risk):'—'}</td>
      <td><span class="dots">${dots}</span> <span class="note">${s.confluence.score}/${s.confluence.of}</span></td></tr>`;
  }).join('');
  document.getElementById('empty').hidden=rows.length>0;
  document.getElementById('count').textContent=`${rows.length} of ${SIGS.length} signals`;
}

function renderRulebook(){
  const f=document.getElementById('rdir').value;
  document.getElementById('cards').innerHTML=D.patterns.filter(p=>!f||p.dir===f).map(p=>`
    <div class="card"><h3>${p.n}. ${esc(p.name)} <span class="pg">${esc(p.page)}</span></h3>
      <span class="dir ${p.dir}">${p.dir}</span> <span class="note">${p.bars} bar${p.bars>1?'s':''} · ${esc(p.timeframe)}</span>
      <div class="note" style="margin-top:8px">${esc(p.shape)}</div>
      <div class="kv"><b>Trigger</b><span>${esc(p.precondition)}</span>
        <b>Entry</b><span><code>${esc(p.entry)}</code></span>
        <b>Stop</b><span><code>${esc(p.stop)}</code></span>
        <b>Target</b><span><code>${esc(p.target)}</code></span>
        <b>Confirm</b><span>${p.confirm?'next bar required':'at the bar'}</span></div></div>`).join('')
    + `<div class="card" style="grid-column:1/-1"><h3>Filters on every signal (p15)</h3>
      <div class="kv"><b>trend_ema</b><span>p23 — long only above 50 EMA and 200 EMA; short only below both</span>
      <b>zone</b><span>p1/p6 — a clustered swing level within ${D.thresholds.near_zone_atr} ATR, ${D.thresholds.zone_cluster_atr} ATR clustering, min 2 touches (p5)</span>
      <b>volume</b><span>p16 — signal bar volume ≥ 1.25× its 20-bar average</span>
      <b>timeframe</b><span>p14 — two-candle patterns only on Daily or Hourly</span>
      <b>rsi</b><span>p22 — long not overbought, short not oversold</span>
      <b>R:R</b><span>p25 — plan must offer at least 1:2 or it is flagged, not tradeable</span></div></div>`;
}

function md(src){
  const out=[]; let list=null, inQuote=false;
  const close=()=>{if(list){out.push(`</${list}>`);list=null}};
  const inline=t=>esc(t)
    .replace(/\*\*(.+?)\*\*/g,'<b>$1</b>').replace(/`(.+?)`/g,'<code>$1</code>')
    .replace(/\*(.+?)\*/g,'<i>$1</i>');
  src.split('\n').forEach(ln=>{
    if(/^---+\s*$/.test(ln)){close();out.push('<hr>');return}
    let m;
    if(m=ln.match(/^(#{1,3})\s+(.*)/)){close();out.push(`<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`);return}
    if(m=ln.match(/^\s*[-*]\s+(.*)/)){if(list!=='ul'){close();out.push('<ul>');list='ul'}out.push(`<li>${inline(m[1])}</li>`);return}
    if(m=ln.match(/^\s*\d+\.\s+(.*)/)){if(list!=='ol'){close();out.push('<ol>');list='ol'}out.push(`<li>${inline(m[1])}</li>`);return}
    if(m=ln.match(/^>\s?(.*)/)){out.push(`<blockquote>${inline(m[1])}</blockquote>`);return}
    close();
    if(ln.trim()) out.push(`<p>${inline(ln)}</p>`);
  });
  close(); return out.join('\n');
}

document.querySelectorAll('th[data-k]').forEach(th=>th.onclick=()=>{
  const k=th.dataset.k; if(sortKey===k)sortDir*=-1; else{sortKey=k;sortDir=-1} render();});
['q','dir','conf','rr2','cap','risk'].forEach(id=>document.getElementById(id).addEventListener('input',render));
document.getElementById('pat').innerHTML='<option value="">all 19 patterns</option>'+
  D.patterns.map(p=>`<option value="${p.key}">${esc(p.name)}${SIGS.some(s=>s.key===p.key)?'':' (0)'}</option>`).join('');
document.getElementById('pat').addEventListener('input',render);
document.getElementById('rdir').addEventListener('input',renderRulebook);
document.getElementById('pine').textContent=D.pine;
document.getElementById('nb').innerHTML=md(D.notebook||'');
if(!D.notebook) document.querySelector('nav button[data-t="notebook"]').classList.add('hide');
document.getElementById('copy').onclick=e=>{navigator.clipboard.writeText(D.pine);
  e.target.textContent='copied';setTimeout(()=>e.target.textContent='copy to clipboard',1500)};
document.getElementById('nav').onclick=e=>{
  const t=e.target.dataset.t; if(!t)return;  document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('on',b.dataset.t===t));
  ['signals','rulebook','notebook','pine'].forEach(k=>{
    document.getElementById('t'+k[0].toUpperCase()+k.slice(1)).classList.toggle('hide',k!==t);
    document.getElementById('bar'+k[0].toUpperCase()+k.slice(1)).classList.toggle('hide',k!==t);});
};
const rej=D.scan.universe?.rejected||[];
document.getElementById('meta').textContent=
  `${SIGS.length} signals · ${(D.scan.universe?.accepted||[]).length} symbols passed the p29/p30 screen`+
  ` · ${D.scan.interval||''} ${D.scan.period||''} · ${D.source} · built ${D.generated}`;
document.getElementById('foot').innerHTML=
  ((D.scan.manual_steps||[]).length?'<b>Not computable from price data — do by hand:</b> '+esc((D.scan.manual_steps||[]).join(' · ')):'')+
  (rej.length?`<br><br><b>Screened out:</b> ${rej.map(r=>esc(r.symbol+' ('+r.rejects.join(', ')+')')).join(' · ')}`:'')+
  '<br><br>Pattern detections from the notebook rules — not advice, and nothing here knows about fills, slippage or your broker.';
render(); renderRulebook();
</script></body></html>
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--symbols", nargs="*")
    ap.add_argument("--symbols-file")
    ap.add_argument("--interval", default="1d")
    ap.add_argument("--period", default="2y")
    ap.add_argument("--lookback", type=int, default=6)
    ap.add_argument("--fixture", action="store_true")
    ap.add_argument("--no-notebook", action="store_true",
                    help="omit the translation tab (for publishing)")
    ap.add_argument("--out", default=os.path.join(HERE, "studio.html"))
    ap.add_argument("--skip-tests", action="store_true")
    a = ap.parse_args()

    if not a.skip_tests and run_tests() != 0:
        print("tests failed — not building", file=sys.stderr)
        return 1

    subprocess.run([sys.executable, os.path.join(HERE, "engine.py"),
                    "--rulebook", os.path.join(HERE, "rulebook.md")],
                   check=True, capture_output=True)

    data = build_payload(a)
    n = len(data["scan"]["signals"])
    payload = json.dumps(data, ensure_ascii=False)
    payload = payload.replace("</", "<\\/")  # keep the inline <script> intact
    html = TEMPLATE.replace("__PAYLOAD__", payload)
    with open(a.out, "w") as f:
        f.write(html)
    kb = len(html.encode()) // 1024
    print(f"wrote {a.out} — {kb} KB, {n} signals, {len(data['patterns'])} patterns, "
          f"{len(data['notebook'])} chars of translation, {len(data['pine'])} chars of Pine")
    return 0


if __name__ == "__main__":
    sys.exit(main())
