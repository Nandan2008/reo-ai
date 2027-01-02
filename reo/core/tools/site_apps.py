"""Built-in apps and games for when only a small local brain is available.

A 3B local model cannot reliably write a working game: its snake moved one square and stopped. These are complete,
tested apps that wrap_app puts in a themed frame. For a quiz, the brain writes only the questions (QUIZ_PROMPT).
Each app keeps its state in localStorage where that makes sense.
"""

from __future__ import annotations

import html
import json
import re
from typing import Any

QUIZ_PROMPT = """Write a quiz for the request. Reply with ONE JSON object only, no other text:
{"title": "short quiz title", "questions": [{"q": "question", "options": ["a", "b", "c", "d"], "answer": 0}]}
Write 8 questions. "answer" is the index (0-3) of the right option. Facts must be correct."""

SNAKE = """
<div id="app" class="snake">
  <div class="bar"><span>Score <b id="score">0</b></span><span>Best <b id="best">0</b></span>
    <button id="go">Start</button></div>
  <canvas id="board" width="480" height="480"></canvas>
  <p class="hint">Arrow keys or WASD to steer · Space to pause · swipe on a phone</p>
</div>
<style>
.snake{display:grid;gap:1rem;justify-items:center}
.snake .bar{display:flex;gap:1.5rem;align-items:center;font-weight:700}
.snake .bar b{color:var(--accent);font-size:1.3rem}
.snake canvas{width:min(480px,86vw);aspect-ratio:1;box-shadow:inset 0 0 0 2px color-mix(in srgb,var(--accent) 30%,transparent)}
.snake .hint{color:var(--muted);font-size:.85rem;margin:0}
</style>
<script>
(() => {
  const c = document.getElementById('board'), x = c.getContext('2d'), N = 24, S = c.width / N;
  const css = getComputedStyle(document.documentElement);
  const A = css.getPropertyValue('--accent').trim() || '#7c5cff', B = css.getPropertyValue('--accent2').trim() || '#21d4fd';
  let snake, dir, next, food, score, timer, paused = false, best = +localStorage.getItem('reo-snake-best') || 0;
  document.getElementById('best').textContent = best;
  const place = () => { do { food = {x: Math.random() * N | 0, y: Math.random() * N | 0}; }
    while (snake.some(p => p.x === food.x && p.y === food.y)); };
  function reset() { snake = [{x: 12, y: 12}, {x: 11, y: 12}, {x: 10, y: 12}]; dir = next = {x: 1, y: 0}; score = 0;
    document.getElementById('score').textContent = 0; place(); }
  function draw(over) {
    x.clearRect(0, 0, c.width, c.height);
    x.fillStyle = B; x.shadowColor = B; x.shadowBlur = 16;
    x.beginPath(); x.arc(food.x * S + S / 2, food.y * S + S / 2, S * .38, 0, 7); x.fill();
    x.shadowColor = A; x.shadowBlur = 12;
    snake.forEach((p, i) => { x.fillStyle = i ? A : B; x.globalAlpha = 1 - i / (snake.length * 1.6);
      x.beginPath(); x.roundRect(p.x * S + 2, p.y * S + 2, S - 4, S - 4, 6); x.fill(); });
    x.globalAlpha = 1; x.shadowBlur = 0;
    if (over) { x.fillStyle = 'rgba(0,0,0,.55)'; x.fillRect(0, 0, c.width, c.height); x.fillStyle = '#fff';
      x.font = 'bold 34px sans-serif'; x.textAlign = 'center'; x.fillText('Game over', c.width / 2, c.height / 2 - 8);
      x.font = '18px sans-serif'; x.fillText('Score ' + score + ' · press Start', c.width / 2, c.height / 2 + 26); }
  }
  function step() {
    if (paused) return;
    dir = next; const h = {x: (snake[0].x + dir.x + N) % N, y: (snake[0].y + dir.y + N) % N};
    if (snake.some(p => p.x === h.x && p.y === h.y)) { clearInterval(timer); timer = null; draw(true);
      document.getElementById('go').textContent = 'Play again'; return; }
    snake.unshift(h);
    if (h.x === food.x && h.y === food.y) { score++; document.getElementById('score').textContent = score;
      if (score > best) { best = score; localStorage.setItem('reo-snake-best', best);
        document.getElementById('best').textContent = best; }
      place(); clearInterval(timer); timer = setInterval(step, Math.max(55, 120 - score * 3)); }
    else snake.pop();
    draw();
  }
  function start() { reset(); paused = false; clearInterval(timer); timer = setInterval(step, 120);
    document.getElementById('go').textContent = 'Restart'; draw(); }
  const turn = (dx, dy) => { if (dx !== -dir.x || dy !== -dir.y) next = {x: dx, y: dy}; };
  addEventListener('keydown', e => {
    const k = e.key.toLowerCase(), m = {arrowup: [0, -1], w: [0, -1], arrowdown: [0, 1], s: [0, 1],
      arrowleft: [-1, 0], a: [-1, 0], arrowright: [1, 0], d: [1, 0]}[k];
    if (m) { e.preventDefault(); if (!timer) start(); turn(...m); }
    if (k === ' ') { e.preventDefault(); paused = !paused; }
  });
  let t0; c.addEventListener('touchstart', e => t0 = e.touches[0], {passive: true});
  c.addEventListener('touchend', e => { const t = e.changedTouches[0], dx = t.clientX - t0.clientX, dy = t.clientY - t0.clientY;
    if (!timer) start(); Math.abs(dx) > Math.abs(dy) ? turn(Math.sign(dx), 0) : turn(0, Math.sign(dy)); });
  document.getElementById('go').addEventListener('click', start);
  reset(); draw();
})();
</script>
"""

TODO = """
<div id="app" class="todo">
  <form id="add"><input id="task" placeholder="What needs doing?" autocomplete="off" required>
    <button>Add</button></form>
  <div class="tabs"><button data-f="all" class="on">All</button><button data-f="open">To do</button>
    <button data-f="done">Done</button><span id="left"></span></div>
  <ul id="list"></ul>
  <button id="clear" class="ghost">Clear finished</button>
</div>
<style>
.todo form{display:flex;gap:.6rem}.todo form input{flex:1}
.todo .tabs{display:flex;gap:.4rem;align-items:center;margin:1.2rem 0 .4rem}
.todo .tabs button{background:transparent;color:inherit;padding:.45rem 1rem;border:1.5px solid color-mix(in srgb,var(--ink) 15%,transparent)}
.todo .tabs button.on{background:var(--accent);border-color:var(--accent);color:#fff}
.todo #left{margin-left:auto;color:var(--muted);font-size:.9rem}
.todo li{display:flex;align-items:center;gap:.8rem;cursor:pointer;transition:opacity .3s,transform .3s}
.todo li .box{width:22px;height:22px;border-radius:7px;border:2px solid var(--accent);display:grid;place-items:center;flex:none}
.todo li.done .box{background:var(--accent);color:#fff}.todo li.done .box:after{content:"✓";font-size:.8rem}
.todo li.done span.t{text-decoration:line-through;opacity:.55}
.todo li .x{margin-left:auto;background:transparent;color:var(--muted);padding:.2rem .5rem;font-size:1.1rem}
.todo .ghost{background:transparent;color:var(--muted);border:0;padding:.4rem 0}
.todo .empty{color:var(--muted);text-align:center;padding:2rem 0;background:none;animation:none}
</style>
<script>
(() => {
  let items = JSON.parse(localStorage.getItem('reo-todo') || '[]'), filter = 'all';
  const save = () => localStorage.setItem('reo-todo', JSON.stringify(items));
  const list = document.getElementById('list');
  function render() {
    const shown = items.filter(i => filter === 'all' || (filter === 'done') === i.done);
    list.innerHTML = shown.length ? '' : '<li class="empty">Nothing here yet. Add your first task above.</li>';
    shown.forEach(i => { const li = document.createElement('li'); li.className = i.done ? 'done' : '';
      li.innerHTML = '<span class="box"></span><span class="t"></span><button class="x" title="Delete">×</button>';
      li.querySelector('.t').textContent = i.text;
      li.addEventListener('click', e => { if (e.target.classList.contains('x')) items = items.filter(o => o !== i);
        else i.done = !i.done; save(); render(); });
      list.appendChild(li); });
    const left = items.filter(i => !i.done).length;
    document.getElementById('left').textContent = left + (left === 1 ? ' task left' : ' tasks left');
  }
  document.getElementById('add').addEventListener('submit', e => { e.preventDefault(); const t = document.getElementById('task');
    if (t.value.trim()) { items.unshift({text: t.value.trim(), done: false}); t.value = ''; save(); render(); } });
  document.querySelectorAll('.tabs button').forEach(b => b.addEventListener('click', () => { filter = b.dataset.f;
    document.querySelectorAll('.tabs button').forEach(o => o.classList.toggle('on', o === b)); render(); }));
  document.getElementById('clear').addEventListener('click', () => { items = items.filter(i => !i.done); save(); render(); });
  render();
})();
</script>
"""

CALCULATOR = """
<div id="app" class="calc">
  <div class="screen"><div id="expr"></div><div id="out">0</div></div>
  <div class="keys">
    <button data-k="C" class="fn">C</button><button data-k="(" class="fn">(</button><button data-k=")" class="fn">)</button><button data-k="/" class="op">÷</button>
    <button data-k="7">7</button><button data-k="8">8</button><button data-k="9">9</button><button data-k="*" class="op">×</button>
    <button data-k="4">4</button><button data-k="5">5</button><button data-k="6">6</button><button data-k="-" class="op">−</button>
    <button data-k="1">1</button><button data-k="2">2</button><button data-k="3">3</button><button data-k="+" class="op">+</button>
    <button data-k="0" class="wide">0</button><button data-k=".">.</button><button data-k="=" class="eq">=</button>
  </div>
</div>
<style>
.calc{max-width:360px;margin:0 auto}
.calc .screen{padding:1.4rem;border-radius:20px;background:color-mix(in srgb,var(--ink) 6%,transparent);text-align:right;margin-bottom:1rem}
.calc #expr{min-height:1.4rem;color:var(--muted);font-size:1rem;word-break:break-all}
.calc #out{font-size:2.8rem;font-weight:800;word-break:break-all}
.calc .keys{display:grid;grid-template-columns:repeat(4,1fr);gap:.6rem}
.calc .keys button{padding:1.1rem 0;font-size:1.3rem;background:color-mix(in srgb,var(--ink) 8%,transparent);color:inherit}
.calc .keys .op,.calc .keys .eq{background:var(--accent);color:#fff}.calc .keys .fn{color:var(--accent)}
.calc .keys .wide{grid-column:span 2}
</style>
<script>
(() => {
  let e = '';
  const show = r => { document.getElementById('expr').textContent = e.replace(/\\*/g, '×').replace(/\\//g, '÷');
    document.getElementById('out').textContent = r ?? (e ? calc(true) : '0'); };
  function calc(preview) {
    if (!/^[\\d+\\-*/().\\s]+$/.test(e)) return preview ? '' : 'Error';
    try { const v = Function('"use strict";return (' + e + ')')();
      return Number.isFinite(v) ? String(+v.toFixed(10)) : 'Error'; } catch { return preview ? '' : 'Error'; }
  }
  function press(k) {
    if (k === 'C') e = ''; else if (k === 'Backspace') e = e.slice(0, -1);
    else if (k === '=' || k === 'Enter') { const r = calc(); show(r); e = r === 'Error' ? '' : r; return; }
    else e += k;
    show();
  }
  document.querySelectorAll('.keys button').forEach(b => b.addEventListener('click', () => press(b.dataset.k)));
  addEventListener('keydown', ev => { if (/^[\\d+\\-*/().]$/.test(ev.key) || ['Enter', '=', 'Backspace'].includes(ev.key)) {
    ev.preventDefault(); press(ev.key); } else if (ev.key === 'Escape') press('C'); });
  show();
})();
</script>
"""

TICTACTOE = """
<div id="app" class="ttt">
  <div class="bar"><span>You <b>X</b> <b id="sx">0</b></span><span id="msg">Your move</span>
    <span>Reo <b>O</b> <b id="so">0</b></span></div>
  <div class="board" id="board"></div>
  <button id="again">New game</button>
</div>
<style>
.ttt{display:grid;gap:1.2rem;justify-items:center}
.ttt .bar{display:flex;gap:2rem;font-weight:700}.ttt .bar b{color:var(--accent)}
.ttt .board{display:grid;grid-template-columns:repeat(3,96px);gap:10px}
.ttt .cell{width:96px;height:96px;font-size:2.8rem;font-weight:800;background:color-mix(in srgb,var(--ink) 7%,transparent);color:inherit}
.ttt .cell.x{color:var(--accent)}.ttt .cell.o{color:var(--accent2)}.ttt .cell.win{background:color-mix(in srgb,var(--accent) 25%,transparent)}
</style>
<script>
(() => {
  const L = [[0,1,2],[3,4,5],[6,7,8],[0,3,6],[1,4,7],[2,5,8],[0,4,8],[2,4,6]];
  let b, done, score = JSON.parse(localStorage.getItem('reo-ttt') || '{"x":0,"o":0}');
  const board = document.getElementById('board'), msg = document.getElementById('msg');
  const win = s => L.find(l => l.every(i => s[i] && s[i] === s[l[0]]));
  function best(s, me) { const w = win(s); if (w) return {v: s[w[0]] === 'o' ? 1 : -1};
    if (s.every(Boolean)) return {v: 0}; let top = {v: me === 'o' ? -2 : 2};
    s.forEach((c, i) => { if (c) return; s[i] = me; const r = best(s, me === 'o' ? 'x' : 'o'); s[i] = null;
      if (me === 'o' ? r.v > top.v : r.v < top.v) top = {v: r.v, i}; }); return top; }
  function end() { const w = win(b); if (!w && !b.every(Boolean)) return false; done = true;
    if (w) { w.forEach(i => board.children[i].classList.add('win')); score[b[w[0]]]++;
      msg.textContent = b[w[0]] === 'x' ? 'You win! 🎉' : 'Reo wins'; } else msg.textContent = "It's a draw";
    localStorage.setItem('reo-ttt', JSON.stringify(score)); paint(); return true; }
  function paint() { [...board.children].forEach((c, i) => { c.textContent = b[i] ? b[i].toUpperCase() : '';
    c.className = 'cell ' + (b[i] || '') + (c.classList.contains('win') ? ' win' : ''); });
    document.getElementById('sx').textContent = score.x; document.getElementById('so').textContent = score.o; }
  function play(i) { if (done || b[i]) return; b[i] = 'x'; paint(); if (end()) return; msg.textContent = 'Reo is thinking…';
    setTimeout(() => { const m = best(b, 'o').i; if (m !== undefined) b[m] = 'o'; paint();
      if (!end()) msg.textContent = 'Your move'; }, 350); }
  function reset() { b = Array(9).fill(null); done = false; board.innerHTML = '';
    for (let i = 0; i < 9; i++) { const c = document.createElement('button'); c.className = 'cell';
      c.addEventListener('click', () => play(i)); board.appendChild(c); } msg.textContent = 'Your move'; paint(); }
  document.getElementById('again').addEventListener('click', reset); reset();
})();
</script>
"""

MEMORY = """
<div id="app" class="mem">
  <div class="bar"><span>Moves <b id="moves">0</b></span><span>Pairs <b id="pairs">0</b>/8</span>
    <span>Best <b id="best">–</b></span><button id="again">Shuffle</button></div>
  <div class="grid" id="grid"></div>
</div>
<style>
.mem .bar{display:flex;gap:1.4rem;align-items:center;justify-content:center;font-weight:700;margin-bottom:1.2rem;flex-wrap:wrap}
.mem .bar b{color:var(--accent)}
.mem .grid{display:grid;grid-template-columns:repeat(4,minmax(64px,110px));gap:10px;justify-content:center}
.mem .card{aspect-ratio:1;font-size:2.2rem;perspective:600px;background:none;padding:0}
.mem .in{position:relative;width:100%;height:100%;transition:transform .45s;transform-style:preserve-3d}
.mem .card.up .in,.mem .card.got .in{transform:rotateY(180deg)}
.mem .f,.mem .b{position:absolute;inset:0;border-radius:16px;display:grid;place-items:center;backface-visibility:hidden}
.mem .f{background:linear-gradient(135deg,var(--accent),var(--accent2))}
.mem .b{background:color-mix(in srgb,var(--ink) 8%,var(--bg));transform:rotateY(180deg)}
.mem .card.got .b{box-shadow:0 0 0 3px var(--accent) inset}
</style>
<script>
(() => {
  const E = ['🍕','🚀','🌈','🎸','🐱','⚽','🍩','🌵'];
  let open = [], moves = 0, pairs = 0, lock = false, best = localStorage.getItem('reo-memory-best');
  const grid = document.getElementById('grid');
  function deal() { moves = pairs = 0; open = []; grid.innerHTML = ''; update();
    [...E, ...E].sort(() => Math.random() - .5).forEach(e => { const c = document.createElement('button'); c.className = 'card';
      c.dataset.e = e; c.innerHTML = '<div class="in"><div class="f"></div><div class="b">' + e + '</div></div>';
      c.addEventListener('click', () => flip(c)); grid.appendChild(c); }); }
  function update() { document.getElementById('moves').textContent = moves; document.getElementById('pairs').textContent = pairs;
    document.getElementById('best').textContent = best || '–'; }
  function flip(c) { if (lock || c.classList.contains('up') || c.classList.contains('got')) return;
    c.classList.add('up'); open.push(c); if (open.length < 2) return; moves++; update();
    const [a, b] = open; open = [];
    if (a.dataset.e === b.dataset.e) { a.classList.add('got'); b.classList.add('got'); pairs++; update();
      if (pairs === 8 && (!best || moves < best)) { best = moves; localStorage.setItem('reo-memory-best', best); update(); } }
    else { lock = true; setTimeout(() => { a.classList.remove('up'); b.classList.remove('up'); lock = false; }, 750); } }
  document.getElementById('again').addEventListener('click', deal); deal();
})();
</script>
"""

POMODORO = """
<div id="app" class="pomo">
  <div class="modes"><button data-m="25" class="on">Focus 25</button><button data-m="5">Short break</button>
    <button data-m="15">Long break</button></div>
  <div class="ring"><svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="54" class="track"/>
    <circle cx="60" cy="60" r="54" class="prog" id="prog"/></svg><div id="time">25:00</div></div>
  <div class="row"><button id="go">Start</button><button id="reset" class="ghost">Reset</button></div>
  <p class="done">Sessions finished today: <b id="count">0</b></p>
</div>
<style>
.pomo{display:grid;gap:1.4rem;justify-items:center}
.pomo .modes{display:flex;gap:.4rem;flex-wrap:wrap;justify-content:center}
.pomo .modes button{background:transparent;color:inherit;border:1.5px solid color-mix(in srgb,var(--ink) 15%,transparent)}
.pomo .modes button.on{background:var(--accent);color:#fff;border-color:var(--accent)}
.pomo .ring{position:relative;width:min(280px,70vw);aspect-ratio:1}
.pomo svg{width:100%;height:100%;transform:rotate(-90deg)}
.pomo circle{fill:none;stroke-width:8}.pomo .track{stroke:color-mix(in srgb,var(--ink) 10%,transparent)}
.pomo .prog{stroke:var(--accent);stroke-linecap:round;stroke-dasharray:339.3;transition:stroke-dashoffset .5s linear}
.pomo #time{position:absolute;inset:0;display:grid;place-items:center;font-size:3.4rem;font-weight:800;font-variant-numeric:tabular-nums}
.pomo .row{display:flex;gap:.6rem}.pomo .ghost{background:transparent;color:inherit;border:1.5px solid currentColor}
.pomo .done{color:var(--muted);margin:0}.pomo .done b{color:var(--accent)}
</style>
<script>
(() => {
  const today = new Date().toDateString(), saved = JSON.parse(localStorage.getItem('reo-pomo') || '{}');
  let count = saved.day === today ? saved.count : 0, total = 1500, left = 1500, timer = null;
  const $ = id => document.getElementById(id);
  function show() { $('time').textContent = String(left / 60 | 0).padStart(2, '0') + ':' + String(left % 60).padStart(2, '0');
    $('prog').style.strokeDashoffset = 339.3 * (1 - left / total); $('count').textContent = count;
    document.title = (timer ? '⏳ ' : '') + $('time').textContent; }
  function stop() { clearInterval(timer); timer = null; $('go').textContent = 'Start'; show(); }
  function tick() { if (--left <= 0) { stop(); left = 0; show();
      if (total === 1500) { count++; localStorage.setItem('reo-pomo', JSON.stringify({day: today, count})); }
      $('time').animate([{transform: 'scale(1)'}, {transform: 'scale(1.15)'}, {transform: 'scale(1)'}], {duration: 600, iterations: 3});
      return; } show(); }
  $('go').addEventListener('click', () => { if (timer) return stop(); if (!left) left = total;
    timer = setInterval(tick, 1000); $('go').textContent = 'Pause'; show(); });
  $('reset').addEventListener('click', () => { stop(); left = total; show(); });
  document.querySelectorAll('.modes button').forEach(b => b.addEventListener('click', () => { stop();
    total = left = b.dataset.m * 60; document.querySelectorAll('.modes button').forEach(o => o.classList.toggle('on', o === b)); show(); }));
  addEventListener('keydown', e => { if (e.key === ' ') { e.preventDefault(); $('go').click(); } });
  show();
})();
</script>
"""

EXPENSES = """
<div id="app" class="exp">
  <div class="sum"><div><small>This month</small><strong id="month">₹0</strong></div>
    <div><small>All time</small><strong id="total">₹0</strong></div><div><small>Entries</small><strong id="count">0</strong></div></div>
  <form id="add">
    <input id="what" placeholder="What was it? e.g. Lunch" autocomplete="off" required>
    <input id="amt" type="number" min="0" step="0.01" placeholder="Amount" required>
    <select id="cat"><option>🍔 Food</option><option>🚌 Travel</option><option>🛍️ Shopping</option><option>🏠 Bills</option>
      <option>🎬 Fun</option><option>💊 Health</option><option>📦 Other</option></select>
    <input id="day" type="date"><button>Add</button></form>
  <div class="bars" id="bars"></div>
  <ul id="list"></ul>
</div>
<style>
.exp .sum{display:grid;grid-template-columns:repeat(3,1fr);gap:.8rem;margin-bottom:1.2rem}
.exp .sum div{background:color-mix(in srgb,var(--accent) 12%,transparent);border-radius:16px;padding:1rem}
.exp .sum small{display:block;color:var(--muted);font-size:.8rem}.exp .sum strong{font-size:1.5rem}
.exp form{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,1fr) minmax(0,1.2fr) minmax(0,1.3fr) auto;gap:.5rem}.exp form>*{min-width:0}
.exp .bars{margin:1.4rem 0 .6rem;display:grid;gap:.45rem}
.exp .bar{display:grid;grid-template-columns:110px 1fr 90px;align-items:center;gap:.6rem;font-size:.9rem}
.exp .bar i{display:block;height:10px;border-radius:9px;background:var(--accent);transition:width .6s}
.exp .bar span:last-child{text-align:right;color:var(--muted)}
.exp li{display:flex;align-items:center;gap:.8rem}.exp li .c{font-size:1.3rem}
.exp li .d{color:var(--muted);font-size:.8rem}.exp li .a{margin-left:auto;font-weight:700}
.exp li button.x{background:transparent;box-shadow:none;color:var(--muted);padding:.2rem .5rem;font-size:1.1rem}.exp li button.x:hover{color:var(--accent)}
.exp .empty{color:var(--muted);text-align:center;padding:2rem 0}
@media (max-width:700px){.exp form{grid-template-columns:1fr 1fr}}
</style>
<script>
(() => {
  let items = JSON.parse(localStorage.getItem('reo-expenses') || '[]');
  const $ = id => document.getElementById(id), money = n => '₹' + n.toLocaleString('en-IN', {maximumFractionDigits: 2});
  $('day').value = new Date().toISOString().slice(0, 10);
  const save = () => localStorage.setItem('reo-expenses', JSON.stringify(items));
  function render() {
    const ym = new Date().toISOString().slice(0, 7), month = items.filter(i => i.day.startsWith(ym));
    $('month').textContent = money(month.reduce((a, i) => a + i.amt, 0));
    $('total').textContent = money(items.reduce((a, i) => a + i.amt, 0)); $('count').textContent = items.length;
    const by = {}; items.forEach(i => by[i.cat] = (by[i.cat] || 0) + i.amt);
    const top = Math.max(1, ...Object.values(by));
    $('bars').innerHTML = Object.entries(by).sort((a, b) => b[1] - a[1]).map(([c, v]) =>
      `<div class="bar"><span>${c}</span><i style="width:${v / top * 100}%"></i><span>${money(v)}</span></div>`).join('');
    const list = $('list'); list.innerHTML = items.length ? '' : '<li class="empty">No expenses yet. Add your first one above.</li>';
    items.slice().sort((a, b) => b.day.localeCompare(a.day)).forEach(i => { const li = document.createElement('li');
      li.innerHTML = `<span class="c">${i.cat.split(' ')[0]}</span><div><div class="w"></div><div class="d">${i.day}</div></div>` +
        `<span class="a">${money(i.amt)}</span><button class="x" title="Delete">×</button>`;
      li.querySelector('.w').textContent = i.what;
      li.querySelector('.x').onclick = () => { items = items.filter(o => o !== i); save(); render(); };
      list.appendChild(li); });
  }
  $('add').addEventListener('submit', e => { e.preventDefault(); const amt = parseFloat($('amt').value);
    if (!(amt > 0)) return;
    items.push({what: $('what').value.trim(), amt, cat: $('cat').value, day: $('day').value || new Date().toISOString().slice(0, 10)});
    $('what').value = ''; $('amt').value = ''; save(); render(); $('what').focus(); });
  render();
})();
</script>
"""

_QUIZ = """
<div id="app" class="quiz">
  <div class="top"><span id="num"></span><span>Score <b id="score">0</b></span></div>
  <div class="track"><div id="bar"></div></div>
  <h2 id="q"></h2>
  <div id="opts"></div>
  <button id="next" hidden>Next</button>
</div>
<style>
.quiz .top{display:flex;justify-content:space-between;font-weight:700;color:var(--muted)}.quiz .top b{color:var(--accent)}
.quiz .track{height:8px;border-radius:9px;background:color-mix(in srgb,var(--ink) 10%,transparent);margin:.8rem 0 1.6rem;overflow:hidden}
.quiz #bar{height:100%;width:0;background:linear-gradient(90deg,var(--accent),var(--accent2));transition:width .5s}
.quiz h2{font-size:1.5rem;line-height:1.3;margin:0 0 1.4rem}
.quiz #opts{display:grid;gap:.7rem;margin-bottom:1.2rem}
.quiz #opts button{text-align:left;background:color-mix(in srgb,var(--ink) 6%,transparent);color:inherit;
  border:2px solid transparent;padding:1rem 1.2rem}
.quiz #opts button.right{border-color:#22c55e;background:color-mix(in srgb,#22c55e 18%,transparent)}
.quiz #opts button.wrong{border-color:#ef4444;background:color-mix(in srgb,#ef4444 15%,transparent)}
.quiz .end{text-align:center}.quiz .end .big{font-size:3.4rem;font-weight:800;color:var(--accent)}
</style>
<script>
(() => {
  const Q = __QUESTIONS__;
  let i = 0, score = 0;
  const $ = id => document.getElementById(id);
  function show() {
    const q = Q[i]; $('num').textContent = 'Question ' + (i + 1) + ' of ' + Q.length; $('bar').style.width = (i / Q.length * 100) + '%';
    $('q').textContent = q.q; $('opts').innerHTML = ''; $('next').hidden = true;
    q.options.forEach((o, n) => { const b = document.createElement('button'); b.textContent = o;
      b.addEventListener('click', () => pick(n)); $('opts').appendChild(b); });
  }
  function pick(n) {
    const bs = [...$('opts').children]; if (bs.some(b => b.disabled)) return;
    bs.forEach((b, k) => { b.disabled = true; if (k === Q[i].answer) b.classList.add('right'); else if (k === n) b.classList.add('wrong'); });
    if (n === Q[i].answer) { score++; $('score').textContent = score; }
    $('next').hidden = false; $('next').textContent = i + 1 < Q.length ? 'Next' : 'See result';
  }
  $('next').addEventListener('click', () => { if (++i < Q.length) return show();
    $('bar').style.width = '100%'; const best = Math.max(score, +localStorage.getItem('reo-quiz-best') || 0);
    localStorage.setItem('reo-quiz-best', best);
    $('q').textContent = ''; $('next').hidden = true;
    $('opts').innerHTML = '<div class="end"><div class="big">' + score + '/' + Q.length + '</div><p>' +
      (score === Q.length ? 'Perfect score! 🎉' : score >= Q.length / 2 ? 'Nicely done!' : 'Have another go!') +
      '</p><p>Best: ' + best + '</p><button onclick="location.reload()">Play again</button></div>'; });
  show();
})();
</script>
"""

_GENERAL = [
    {"q": "Which planet is known as the Red Planet?", "options": ["Venus", "Mars", "Jupiter", "Saturn"], "answer": 1},
    {"q": "How many continents are there?", "options": ["5", "6", "7", "8"], "answer": 2},
    {"q": "What is the largest ocean on Earth?", "options": ["Atlantic", "Indian", "Arctic", "Pacific"], "answer": 3},
    {"q": "Which gas do plants take in from the air?", "options": ["Oxygen", "Carbon dioxide", "Nitrogen", "Helium"],
     "answer": 1},
    {"q": "How many sides does a hexagon have?", "options": ["5", "6", "7", "8"], "answer": 1},
    {"q": "What is the boiling point of water at sea level?", "options": ["90 °C", "100 °C", "110 °C", "120 °C"],
     "answer": 1},
    {"q": "Which is the fastest land animal?", "options": ["Lion", "Horse", "Cheetah", "Gazelle"], "answer": 2},
    {"q": "Who wrote 'Romeo and Juliet'?", "options": ["Charles Dickens", "William Shakespeare", "Jane Austen",
                                                       "Mark Twain"], "answer": 1},
]


def quiz_questions(text: str) -> tuple[str, list[dict[str, Any]]]:
    """The title and questions from the brain's reply; only well-formed questions are kept."""
    from .site_templates import parse_content

    data = parse_content(text)
    good = []
    for q in data.get("questions", []) if isinstance(data.get("questions"), list) else []:
        if not isinstance(q, dict):
            continue
        opts = [str(o)[:120] for o in q.get("options", []) if isinstance(o, (str, int, float))][:4]
        ans = q.get("answer")
        if isinstance(ans, str) and ans in opts:
            ans = opts.index(ans)
        if isinstance(q.get("q"), str) and len(opts) >= 2 and isinstance(ans, int) and 0 <= ans < len(opts):
            good.append({"q": q["q"][:200], "options": opts, "answer": ans})
    return str(data.get("title") or "")[:60], good


def quiz_app(questions: list[dict[str, Any]]) -> str:
    data = json.dumps(questions or _GENERAL).replace("</", "<\\/")
    return _QUIZ.replace("__QUESTIONS__", data)


APPS: list[tuple[str, str, str]] = [
    ("snake", r"\bsnake\b", SNAKE),
    ("todo", r"to[\s-]?do|task list|checklist|task manager", TODO),
    ("expenses", r"expense|spending|budget tracker|money tracker", EXPENSES),
    ("calculator", r"(?<!bmi )calculat", CALCULATOR),
    ("tictactoe", r"tic[\s-]?tac[\s-]?toe|noughts", TICTACTOE),
    ("memory", r"memory|matching|match(ing)? pairs|concentration game", MEMORY),
    ("pomodoro", r"pomodoro|focus timer|study timer|\btimer\b|countdown", POMODORO),
    ("quiz", r"\bquiz|trivia", ""),
]


def builtin_app(request: str) -> str | None:
    """The name of the built-in app that fits the request, or None."""
    low = (request or "").lower()
    return next((name for name, rx, _ in APPS if re.search(rx, low)), None)


def app_html(name: str, questions: list[dict[str, Any]] | None = None) -> str:
    if name == "quiz":
        return quiz_app(questions or [])
    return next(code for n, _, code in APPS if n == name)


def title_for(request: str, fallback: str) -> str:
    words = re.sub(r"^(?:please\s+|can you\s+|could you\s+)?(?:make|build|create|code|design|whip up|i need|i want)\s+"
                   r"(?:me\s+)?(?:(?:an|a)\b\s*)?", "", (request or "").strip(), flags=re.I)
    words = re.split(r"\s+(?:as|in|for|on|that|with)\s+(?:a\s+)?(?:web|page|site|website)\b", words, flags=re.I)[0]
    words = re.sub(r"\s+(?:web\s+app|app|web\s*page|page|website)$", "", words.strip(), flags=re.I)
    return html.unescape(words.strip().capitalize()[:50] or fallback)
