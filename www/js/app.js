/*
 * Mahjong Edson Cruz — Aplicação (telas, interação, pontuação, progresso)
 * Criador: Edson Cruz
 */
(function () {
  'use strict';
  var VERSION = '1.0.0';
  var $ = function (s) { return document.querySelector(s); };
  var LV = Layouts.LEVELS;
  var TILE_BG = 'linear-gradient(150deg,#fffef9 0%,#f8f1dc 45%,#eadcb5 100%)';
  var TILE_BG_SEL = 'linear-gradient(150deg,#fff9d9 0%,#ffeeaa 50%,#f1d27a 100%)';

  /* ============================ Armazenamento ============================ */
  var Store = {
    get: function (k, d) { try { var v = localStorage.getItem('mj_' + k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
    set: function (k, v) { try { localStorage.setItem('mj_' + k, JSON.stringify(v)); } catch (e) { /* sem armazenamento */ } },
    del: function (k) { try { localStorage.removeItem('mj_' + k); } catch (e) { /* ok */ } }
  };
  var settings = Object.assign({ sound: true, music: false, vibrate: true, index: true, highlight: false, theme: 'jade' }, Store.get('settings', {}));
  var stats = Store.get('stats', {});
  var progress = Store.get('progress', {});
  function saveSettings() { Store.set('settings', settings); }
  function levelStats(id) { return stats[id] || (stats[id] = { played: 0, won: 0, bestTime: 0, bestScore: 0, streak: 0, bestStreak: 0 }); }

  /* ============================ Utilidades ============================ */
  function fmtTime(s) { s = Math.floor(s); var m = Math.floor(s / 60), r = s % 60; return m + ':' + (r < 10 ? '0' : '') + r; }
  function vibrate(ms) {
    if (!settings.vibrate) return;
    try { if (window.AndroidBridge && AndroidBridge.vibrate) AndroidBridge.vibrate(ms); else if (navigator.vibrate) navigator.vibrate(ms); } catch (e) { /* ok */ }
  }
  function starsHTML(n) { var s = ''; for (var i = 0; i < 3; i++) s += i < n ? '★' : '<span class="off">★</span>'; return s; }
  var toastTimer;
  function toast(msg, ms) {
    var t = $('#toast'); t.textContent = msg; t.classList.remove('hidden');
    clearTimeout(toastTimer); toastTimer = setTimeout(function () { t.classList.add('hidden'); }, ms || 1800);
  }
  function applyTheme() {
    document.body.className = 'theme-' + settings.theme;
    Sfx.setSound(settings.sound); Sfx.setMusic(settings.music);
  }
  function infLabel(n) { return n === Infinity ? '∞' : String(n); }
  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html !== undefined) e.innerHTML = html; return e; }

  /* ============================ Navegação ============================ */
  var current = 'home';
  function show(name) {
    document.querySelectorAll('.screen').forEach(function (s) { s.classList.remove('active'); });
    $('#screen-' + name).classList.add('active');
    current = name;
    if (name === 'home') refreshHome();
    if (name === 'game') requestAnimationFrame(layoutBoard);
  }

  /* ============================ Modal ============================ */
  var modalOpts = null;
  function openModal(html, opts) {
    modalOpts = opts || {};
    $('#modal').innerHTML = html;
    $('#modal-bg').classList.remove('hidden');
    $('#modal').scrollTop = 0;
  }
  function closeModal() { $('#modal-bg').classList.add('hidden'); var cb = modalOpts && modalOpts.onClose; modalOpts = null; if (cb) cb(); }
  function modalOpen() { return !$('#modal-bg').classList.contains('hidden'); }
  $('#modal-bg').addEventListener('click', function (e) {
    if (e.target.id === 'modal-bg' && modalOpts && modalOpts.dismissable !== false) closeModal();
  });
  $('#modal').addEventListener('click', function (e) {
    var b = e.target.closest('[data-act]'); if (!b) return;
    Sfx.click();
    var act = b.getAttribute('data-act');
    if (modalOpts && modalOpts.actions && modalOpts.actions[act]) modalOpts.actions[act](b);
  });

  /* ============================ Tela inicial ============================ */
  function paintLogo() {
    var t = document.querySelectorAll('.logo-tile');
    [9, 31, 0].forEach(function (k, i) { t[i].style.backgroundImage = Tiles.faceURL(k, false) + ',' + TILE_BG; });
  }
  function refreshHome() {
    var s = Store.get('save', null);
    $('#btn-continue').classList.toggle('hidden', !(s && Layouts.byId(s.layoutId)));
    var d = todayKey();
    $('#btn-daily').innerHTML = '<span class="ico">📅</span> Desafio diário' + (Store.get('dailyDone', '') === d ? ' ✔' : '');
  }
  $('#btn-play').onclick = function () { Sfx.unlock(); Sfx.click(); show('levels'); renderLevels(); };
  $('#btn-continue').onclick = function () { Sfx.unlock(); Sfx.click(); resumeGame(); };
  $('#btn-daily').onclick = function () { Sfx.unlock(); Sfx.click(); startDaily(); };
  $('#btn-howto').onclick = function () { Sfx.click(); showHowTo(); };
  $('#btn-stats').onclick = function () { Sfx.click(); showStats(); };
  $('#btn-settings').onclick = function () { Sfx.click(); showSettings(); };
  $('#btn-about').onclick = function () { Sfx.click(); showAbout(); };
  document.querySelectorAll('[data-back]').forEach(function (b) { b.onclick = function () { Sfx.click(); handleBack(); }; });

  /* ============================ Seleção de nível ============================ */
  var selLevel = Store.get('lastLevel', 'facil');
  function renderLevels() {
    var tabs = $('#level-tabs'); tabs.innerHTML = '';
    LV.forEach(function (l) {
      var b = el('button', 'tab' + (l.id === selLevel ? ' active' : ''), l.name);
      b.style.setProperty('--lvl', l.color);
      b.onclick = function () { Sfx.click(); selLevel = l.id; Store.set('lastLevel', l.id); renderLevels(); };
      tabs.appendChild(b);
    });
    var lvl = Layouts.level(selLevel);
    $('#level-desc').textContent = lvl.desc + ' Dicas: ' + infLabel(lvl.hints) + ' · Desfazer: ' + infLabel(lvl.undos) + ' · Embaralhar: ' + infLabel(lvl.shuffles);
    var cards = $('#layout-cards'); cards.innerHTML = '';
    Layouts.ofLevel(selLevel).forEach(function (lay) {
      var pr = progress[lay.id] || {};
      var c = el('button', 'card');
      var cv = document.createElement('canvas');
      c.appendChild(cv);
      c.appendChild(el('div', 'cname', lay.name));
      c.appendChild(el('div', 'cinfo', '<span>' + lay.pos.length + ' peças</span><span class="stars">' + starsHTML(pr.stars || 0) + '</span>'));
      c.appendChild(el('div', 'cinfo', '<span>' + lay.desc + '</span>'));
      if (pr.bestTime) c.appendChild(el('div', 'cinfo', '<span>Recorde: ' + fmtTime(pr.bestTime) + '</span><span>' + (pr.bestScore || 0) + ' pts</span>'));
      c.onclick = function () { Sfx.click(); startGame(lay.id, { seed: (Math.random() * 1e9) | 0 }); };
      cards.appendChild(c);
      requestAnimationFrame(function () { drawPreview(cv, lay, lvl.color); });
    });
  }
  function drawPreview(cv, lay, color) {
    var w = cv.clientWidth || 160, h = cv.clientHeight || 100, dpr = window.devicePixelRatio || 1;
    cv.width = w * dpr; cv.height = h * dpr;
    var g = cv.getContext('2d'); g.scale(dpr, dpr);
    var b = new Engine.Board(lay.pos);
    var pad = 8, sx = (w - pad * 2) / (b.width + 1.2), sy = (h - pad * 2) / (b.height * 1.3 + 1.2), s = Math.min(sx, sy);
    var ox = (w - b.width * s) / 2, oy = (h - b.height * s * 1.3) / 2;
    var tl = b.tiles.slice().sort(function (a, c) { return a.z - c.z || (a.x + a.y) - (c.x + c.y); });
    tl.forEach(function (t) {
      var x = ox + t.x * s - t.z * s * 0.25, y = oy + t.y * s * 1.3 - t.z * s * 0.25;
      g.fillStyle = color; g.fillRect(x + s * 0.25, y + s * 0.25, s * 2 - 1, s * 2.6 - 1);
      var shade = 238 - t.z * 6;
      g.fillStyle = 'rgb(' + shade + ',' + (shade - 8) + ',' + (shade - 30) + ')';
      g.fillRect(x, y, s * 2 - 1, s * 2.6 - 1);
    });
  }

  /* ============================ Estado do jogo ============================ */
  var G = null; // partida atual
  var boardEl = $('#board'), wrapEl = $('#board-wrap');
  var tileEls = [];
  var timerId = null;

  function todayKey() { var d = new Date(); return d.getFullYear() * 10000 + (d.getMonth() + 1) * 100 + d.getDate(); }
  function startDaily() {
    var key = todayKey(), rng = new Engine.RNG(key * 31 + 7);
    var pool = Layouts.LAYOUTS.filter(function (l) { return l.level !== 'facil'; });
    var lay = pool[rng.int(pool.length)];
    startGame(lay.id, { seed: key, daily: key });
  }

  function startGame(layoutId, opts) {
    var lay = Layouts.byId(layoutId), lvl = Layouts.level(lay.level);
    var tr = opts.transposed !== undefined ? opts.transposed : shouldTranspose(lay);
    var board = Engine.newGame({ pos: positionsFor(lay, tr) }, opts.seed);
    G = {
      layout: lay, level: lvl, board: board, seed: opts.seed, daily: opts.daily || 0, transposed: tr,
      time: 0, score: 0, combo: 0, lastMatch: -99, history: [], selected: null,
      hints: lvl.hints, undos: lvl.undos, shuffles: lvl.shuffles,
      hintsUsed: 0, shufflesUsed: 0, undosUsed: 0, paused: false, over: false, rng: new Engine.RNG(opts.seed ^ 0x5bd1e995)
    };
    var st = levelStats(lvl.id); st.played++; Store.set('stats', stats);
    buildBoard(); show('game'); updateHud(); saveGame(); startTimer();
    toast(lay.name + ' · ' + lvl.name + (G.daily ? ' · Desafio diário' : ''), 1600);
  }

  /* Em retrato, tabuleiros largos são girados (posições transpostas) para peças maiores */
  function positionsFor(lay, tr) { return tr ? lay.pos.map(function (p) { return [p[1], p[0], p[2]]; }) : lay.pos; }
  function fitSize(bw, bh, W, H) { return Math.min(W / (bw / 2 + 0.6), H / ((bh / 2) * 1.32 + 0.6)); }
  function shouldTranspose(lay) {
    var W = window.innerWidth, H = window.innerHeight;
    if (W >= H) return false;
    var aw = W - 16, ah = H - 190, b = new Engine.Board(lay.pos);
    return fitSize(b.height, b.width, aw, ah) > fitSize(b.width, b.height, aw, ah) * 1.12;
  }

  function saveGame() {
    if (!G || G.over) return;
    Store.set('save', {
      layoutId: G.layout.id, seed: G.seed, daily: G.daily, time: G.time, score: G.score, transposed: G.transposed,
      faces: G.board.tiles.map(function (t) { return t.face; }), removed: G.board.tiles.map(function (t) { return t.removed ? 1 : 0; }),
      history: G.history, hints: G.hints === Infinity ? -1 : G.hints, undos: G.undos === Infinity ? -1 : G.undos,
      shuffles: G.shuffles === Infinity ? -1 : G.shuffles, hintsUsed: G.hintsUsed, shufflesUsed: G.shufflesUsed, undosUsed: G.undosUsed
    });
  }
  function resumeGame() {
    var s = Store.get('save', null); if (!s) return;
    var lay = Layouts.byId(s.layoutId), lvl = Layouts.level(lay.level);
    var board = new Engine.Board(positionsFor(lay, !!s.transposed));
    board.tiles.forEach(function (t, i) { t.face = s.faces[i]; t.removed = !!s.removed[i]; });
    var inf = function (v) { return v < 0 ? Infinity : v; };
    G = {
      layout: lay, level: lvl, board: board, seed: s.seed, daily: s.daily, transposed: !!s.transposed, time: s.time, score: s.score, combo: 0, lastMatch: -99,
      history: s.history || [], selected: null, hints: inf(s.hints), undos: inf(s.undos), shuffles: inf(s.shuffles),
      hintsUsed: s.hintsUsed || 0, shufflesUsed: s.shufflesUsed || 0, undosUsed: s.undosUsed || 0, paused: false, over: false,
      rng: new Engine.RNG((s.seed ^ 0x5bd1e995) + (s.history || []).length)
    };
    buildBoard(); show('game'); updateHud(); startTimer();
    setTimeout(checkStuck, 400);
  }

  function startTimer() {
    stopTimer();
    timerId = setInterval(function () {
      if (!G || G.paused || G.over || current !== 'game' || modalOpen() || document.hidden) return;
      G.time++; $('#hud-time').textContent = fmtTime(G.time);
      if (G.time % 5 === 0) saveGame();
    }, 1000);
  }
  function stopTimer() { if (timerId) clearInterval(timerId); timerId = null; }

  /* ============================ Renderização ============================ */
  var geo = { tw: 40, th: 52, dz: 4, side: 4, ox: 0, oy: 0 };
  function buildBoard() {
    boardEl.innerHTML = ''; tileEls = [];
    boardEl.classList.toggle('hl', !!(G.level.highlight || settings.highlight));
    G.board.tiles.forEach(function (t) {
      var d = el('div', 'tile');
      d.dataset.id = t.id;
      if (t.removed) d.classList.add('hidden-t');
      boardEl.appendChild(d); tileEls[t.id] = d;
    });
    paintFaces(); layoutBoard(); refreshFree();
  }
  function paintFaces() {
    G.board.tiles.forEach(function (t) {
      var d = tileEls[t.id];
      d.style.backgroundImage = Tiles.faceURL(t.face, settings.index) + ',' + (G.selected === t.id ? TILE_BG_SEL : TILE_BG);
      d.setAttribute('aria-label', Tiles.KINDS[t.face].name);
    });
  }
  function layoutBoard() {
    if (!G || current !== 'game') return;
    var b = G.board, W = wrapEl.clientWidth, H = wrapEl.clientHeight;
    if (!W || !H) return;
    var ratio = 1.32, pad = Math.max(8, Math.min(W, H) * 0.03);
    // tw = largura da peça; profundidade/lado proporcionais
    var unitsX = b.width / 2 + 0.12 + b.depth * 0.1 + 0.15;
    var unitsY = (b.height / 2) * ratio + 0.12 + b.depth * 0.1 + 0.15;
    var tw = Math.floor(Math.min((W - pad * 2) / unitsX, (H - pad * 2) / unitsY));
    tw = Math.max(16, Math.min(tw, 96));
    var th = Math.round(tw * ratio), dz = Math.max(2, Math.round(tw * 0.1)), side = Math.max(3, Math.round(tw * 0.12));
    var totalW = b.width / 2 * tw + side + (b.depth - 1) * dz, totalH = b.height / 2 * th + side + (b.depth - 1) * dz;
    var ox = Math.round((W - totalW) / 2 + (b.depth - 1) * dz), oy = Math.round((H - totalH) / 2 + (b.depth - 1) * dz);
    geo = { tw: tw, th: th, dz: dz, side: side, ox: ox, oy: oy };
    var gap = Math.max(1, Math.round(tw * 0.03));
    var sh = [];
    var s1 = Math.max(1, Math.round(side * 0.4));
    for (var i = 1; i <= side; i++) {
      var col = i <= s1 ? 'var(--tile-side1)' : (i < side ? 'var(--tile-side2)' : 'var(--tile-side3)');
      sh.push(i + 'px ' + i + 'px 0 ' + col);
    }
    sh.push((side + 1) + 'px ' + (side + 2) + 'px ' + Math.round(side * 1.6) + 'px rgba(0,0,0,.42)');
    sh.push('inset 0 0 0 1px rgba(120,95,40,.25)', 'inset 2px 2px 1px rgba(255,255,255,.9)');
    var shadow = sh.join(',');
    var radius = Math.max(3, Math.round(tw * 0.12)) + 'px';
    b.tiles.forEach(function (t) {
      var d = tileEls[t.id];
      d.style.width = (tw - gap) + 'px'; d.style.height = (th - gap) + 'px';
      d.style.left = (ox + t.x / 2 * tw - t.z * dz) + 'px';
      d.style.top = (oy + t.y / 2 * th - t.z * dz) + 'px';
      d.style.zIndex = t.z * 1000 + t.x + t.y + 1;
      d.style.boxShadow = shadow;
      d.style.setProperty('--tr', radius);
    });
  }
  function refreshFree() {
    var g = G.board.goneMap();
    G.board.tiles.forEach(function (t) {
      if (t.removed) return;
      tileEls[t.id].classList.toggle('blocked', !G.board.isFreeWith(t, g));
    });
  }
  function clearHint() { document.querySelectorAll('.tile.hint').forEach(function (e) { e.classList.remove('hint'); }); }
  function setSelected(id) {
    var prev = G.selected; G.selected = id;
    [prev, id].forEach(function (k) {
      if (k === null || k === undefined) return;
      var t = G.board.tiles[k], d = tileEls[k];
      d.classList.toggle('sel', G.selected === k);
      d.style.backgroundImage = Tiles.faceURL(t.face, settings.index) + ',' + (G.selected === k ? TILE_BG_SEL : TILE_BG);
    });
  }
  function updateHud() {
    $('#hud-name').textContent = G.layout.name + (G.daily ? ' · Diário' : '');
    var lv = $('#hud-level'); lv.textContent = G.level.name; lv.style.setProperty('--lvl', G.level.color);
    $('#hud-time').textContent = fmtTime(G.time);
    $('#hud-score').textContent = G.score;
    var rem = G.board.remaining().length;
    $('#hud-left').textContent = rem;
    $('#hud-moves').textContent = rem ? G.board.availablePairs().length : 0;
    $('#cnt-undo').textContent = infLabel(G.undos);
    $('#cnt-hint').textContent = infLabel(G.hints);
    $('#cnt-shuffle').textContent = infLabel(G.shuffles);
    $('#tool-undo').disabled = !G.history.length || G.undos <= 0;
    $('#tool-hint').disabled = G.hints <= 0;
    $('#tool-shuffle').disabled = G.shuffles <= 0;
  }

  /* ============================ Interação ============================ */
  var blockedTips = 0;
  boardEl.addEventListener('pointerdown', function (e) {
    var d = e.target.closest('.tile'); if (!d || !G || G.over || G.paused) return;
    e.preventDefault();
    Sfx.unlock();
    var t = G.board.tiles[+d.dataset.id];
    if (t.removed) return;
    if (!G.board.isFree(t)) {
      d.classList.remove('shake'); void d.offsetWidth; d.classList.add('shake');
      Sfx.error(); vibrate(25);
      if (blockedTips < 3) { blockedTips++; toast('Peça bloqueada: precisa estar livre em cima e de um dos lados.'); }
      return;
    }
    clearHint();
    if (G.selected === null) { setSelected(t.id); Sfx.select(); vibrate(8); return; }
    if (G.selected === t.id) { setSelected(null); Sfx.select(); return; }
    var other = G.board.tiles[G.selected];
    if (Tiles.canMatch(other.face, t.face)) { removePair(other, t); }
    else { setSelected(t.id); Sfx.select(); vibrate(8); }
  });

  function removePair(a, b) {
    setSelected(null);
    a.removed = b.removed = true;
    G.combo = (G.time - G.lastMatch <= 4) ? Math.min(G.combo + 1, 5) : 0;
    G.lastMatch = G.time;
    var mult = G.combo + 1;
    var pts = Math.round(10 * G.level.mult * mult);
    G.score += pts;
    G.history.push({ t: 'm', a: a.id, b: b.id, p: pts });
    [a, b].forEach(function (t) {
      var d = tileEls[t.id]; d.classList.add('gone');
      var r = d.getBoundingClientRect(); sparks(r.left + r.width / 2, r.top + r.height / 2);
      setTimeout(function () { if (t.removed) d.classList.add('hidden-t'); d.classList.remove('gone'); }, 260);
    });
    var r2 = tileEls[b.id].getBoundingClientRect();
    floatText(r2.left + r2.width / 2, r2.top, '+' + pts + (mult > 1 ? ' ×' + mult : ''));
    Sfx.match(G.combo); vibrate(20);
    refreshFree(); updateHud(); saveGame();
    if (!G.board.remaining().length) { setTimeout(win, 450); return; }
    setTimeout(checkStuck, 320);
  }

  function undo() {
    if (!G || G.over || !G.history.length || G.undos <= 0) return;
    var h = G.history.pop();
    if (h.t === 'm') {
      [h.a, h.b].forEach(function (id) {
        var t = G.board.tiles[id]; t.removed = false;
        var d = tileEls[id]; d.classList.remove('hidden-t', 'gone'); d.classList.remove('appear'); void d.offsetWidth; d.classList.add('appear');
      });
      G.score = Math.max(0, G.score - h.p - 5);
    } else if (h.t === 's') {
      G.board.tiles.forEach(function (t, i) { if (h.f[i] !== null) t.face = h.f[i]; });
      paintFaces();
    }
    G.undos--; G.undosUsed++; G.combo = 0;
    setSelected(null); clearHint(); Sfx.undo(); vibrate(10);
    refreshFree(); updateHud(); saveGame();
  }

  function hint() {
    if (!G || G.over || G.hints <= 0) return;
    clearHint();
    var p = Engine.bestHint(G.board);
    if (!p) { checkStuck(true); return; }
    G.hints--; G.hintsUsed++;
    G.score = Math.max(0, G.score - 15);
    setSelected(null);
    tileEls[p[0].id].classList.add('hint'); tileEls[p[1].id].classList.add('hint');
    Sfx.hint(); vibrate(15); updateHud(); saveGame();
  }

  function doShuffle(free) {
    if (!G || G.over) return false;
    if (!free && G.shuffles <= 0) return false;
    var before = G.board.tiles.map(function (t) { return t.removed ? null : t.face; });
    if (!Engine.reshuffle(G.board, G.rng)) { toast('Não foi possível embaralhar.'); return false; }
    G.history.push({ t: 's', f: before });
    if (!free) { G.shuffles--; G.shufflesUsed++; G.score = Math.max(0, G.score - 30); }
    setSelected(null); clearHint();
    boardEl.classList.remove('shuffling'); void boardEl.offsetWidth; boardEl.classList.add('shuffling');
    setTimeout(function () { paintFaces(); }, 220);
    setTimeout(function () { boardEl.classList.remove('shuffling'); }, 520);
    Sfx.shuffle(); vibrate(30);
    refreshFree(); updateHud(); saveGame();
    return true;
  }

  function checkStuck(force) {
    if (!G || G.over) return;
    if (!G.board.remaining().length) return;
    if (G.board.availablePairs().length) return;
    if (G.shuffles === Infinity) { toast('Sem jogadas — embaralhando automaticamente 🔀', 2000); doShuffle(true); G.shufflesUsed++; return; }
    var canShuffle = G.shuffles > 0, canUndo = G.undos > 0 && G.history.length > 0;
    Sfx.lose();
    openModal(
      '<h3>Sem jogadas!</h3><p style="text-align:center">Não há mais pares livres disponíveis.' +
      (canShuffle || canUndo ? ' Use uma ajuda para continuar.' : ' Fim de jogo.') + '</p>' +
      '<div class="m-actions">' +
      (canShuffle ? '<button class="btn btn-primary" data-act="shuffle">🔀 Embaralhar (' + infLabel(G.shuffles) + ')</button>' : '') +
      (canUndo ? '<button class="btn" data-act="undo">↶ Desfazer (' + infLabel(G.undos) + ')</button>' : '') +
      '<div class="m-row"><button class="btn" data-act="restart">Reiniciar</button><button class="btn" data-act="menu">Menu</button></div></div>',
      {
        dismissable: false, actions: {
          shuffle: function () { closeModal(); doShuffle(false); setTimeout(checkStuck, 600); },
          undo: function () { closeModal(); undo(); },
          restart: function () { closeModal(); restart(); },
          menu: function () { closeModal(); gameOver(false); show('home'); }
        }
      });
    if (!canShuffle && !canUndo) gameOver(false, true);
    void force;
  }

  function gameOver(won, keepModal) {
    if (!G) return;
    G.over = true; Store.del('save');
    if (!won) { var st = levelStats(G.level.id); st.streak = 0; Store.set('stats', stats); }
    void keepModal;
  }
  function restart() {
    if (!G) return;
    var id = G.layout.id, seed = G.seed, daily = G.daily, tr = G.transposed;
    gameOver(false); startGame(id, { seed: seed, daily: daily, transposed: tr });
  }

  function win() {
    if (!G || G.over) return;
    G.over = true; Store.del('save');
    var lvl = G.level, par = Math.round(lvl.par * G.layout.pos.length / 144);
    var timeBonus = Math.max(0, par - G.time) * 2 * lvl.mult | 0;
    var clearBonus = 500 * lvl.mult | 0;
    var total = G.score + timeBonus + clearBonus;
    var stars = (G.time <= par && G.hintsUsed + G.shufflesUsed === 0) ? 3 : (G.time <= par * 1.6 ? 2 : 1);
    var st = levelStats(lvl.id);
    st.won++; st.streak++; st.bestStreak = Math.max(st.bestStreak, st.streak);
    var newTime = !st.bestTime || G.time < st.bestTime, newScore = total > st.bestScore;
    if (newTime) st.bestTime = G.time; if (newScore) st.bestScore = total;
    Store.set('stats', stats);
    var pr = progress[G.layout.id] || {};
    var rec = !pr.bestScore || total > pr.bestScore;
    pr.stars = Math.max(pr.stars || 0, stars);
    if (!pr.bestTime || G.time < pr.bestTime) pr.bestTime = G.time;
    if (rec) pr.bestScore = total;
    progress[G.layout.id] = pr; Store.set('progress', progress);
    if (G.daily) Store.set('dailyDone', G.daily);
    Sfx.win(); vibrate(60); confetti();
    var lays = Layouts.ofLevel(lvl.id), idx = lays.indexOf(G.layout), next = lays[(idx + 1) % lays.length];
    setTimeout(function () {
      openModal(
        '<h3>Vitória! 🎉</h3><div class="big-stars">' + starsHTML(stars) + '</div>' +
        '<p style="text-align:center">Você limpou <b>' + G.layout.name + '</b> no nível <b>' + lvl.name + '</b>.</p>' +
        (rec ? '<div class="new-record">🏆 Novo recorde!</div>' : '') +
        '<div class="summary">' +
        '<div><b>' + fmtTime(G.time) + '</b><span>Tempo</span></div>' +
        '<div><b>' + total + '</b><span>Pontuação</span></div>' +
        '<div><b>+' + timeBonus + '</b><span>Bônus de tempo</span></div>' +
        '<div><b>+' + clearBonus + '</b><span>Bônus de vitória</span></div>' +
        '</div>' +
        '<div class="m-actions">' +
        (G.daily ? '' : '<button class="btn btn-primary" data-act="next">Próximo: ' + next.name + ' ›</button>') +
        '<div class="m-row"><button class="btn" data-act="again">Jogar de novo</button><button class="btn" data-act="menu">Menu</button></div></div>',
        {
          dismissable: false, actions: {
            next: function () { closeModal(); startGame(next.id, { seed: (Math.random() * 1e9) | 0 }); },
            again: function () { closeModal(); startGame(G.layout.id, { seed: (Math.random() * 1e9) | 0 }); },
            menu: function () { closeModal(); show('home'); }
          }
        });
    }, 900);
  }

  /* ============================ Efeitos ============================ */
  var fx = $('#fx');
  function sparks(x, y) {
    for (var i = 0; i < 10; i++) {
      var s = el('div', 'spark'); s.style.left = x + 'px'; s.style.top = y + 'px'; fx.appendChild(s);
      var a = Math.random() * Math.PI * 2, dist = 30 + Math.random() * 40;
      s.animate([{ transform: 'translate(-50%,-50%) scale(1)', opacity: 1 },
        { transform: 'translate(' + (Math.cos(a) * dist - 4) + 'px,' + (Math.sin(a) * dist - 4) + 'px) scale(.2)', opacity: 0 }],
        { duration: 500 + Math.random() * 300, easing: 'cubic-bezier(.2,.7,.3,1)' }).onfinish = (function (n) { return function () { n.remove(); }; })(s);
    }
  }
  function floatText(x, y, text) {
    var f = el('div', 'float-score', text); f.style.left = x + 'px'; f.style.top = y + 'px'; fx.appendChild(f);
    setTimeout(function () { f.remove(); }, 1000);
  }
  function confetti() {
    var cols = ['#e8c26a', '#e05a4f', '#2fd39a', '#4aa3ff', '#ffffff', '#c86bff'];
    for (var i = 0; i < 90; i++) {
      var c = el('div', 'confetti'); c.style.left = (Math.random() * 100) + 'vw'; c.style.background = cols[i % cols.length]; fx.appendChild(c);
      var dur = 1800 + Math.random() * 1800;
      c.animate([{ transform: 'translate(0,0) rotate(0)' }, { transform: 'translate(' + (Math.random() * 200 - 100) + 'px,' + (window.innerHeight + 40) + 'px) rotate(' + (Math.random() * 900) + 'deg)' }],
        { duration: dur, delay: Math.random() * 500, easing: 'cubic-bezier(.3,.4,.6,1)' }).onfinish = (function (n) { return function () { n.remove(); }; })(c);
    }
  }

  /* ============================ Ferramentas ============================ */
  $('#tool-undo').onclick = function () { undo(); };
  $('#tool-hint').onclick = function () { hint(); };
  $('#tool-shuffle').onclick = function () {
    if (!G || G.shuffles <= 0) return;
    if (doShuffle(false)) setTimeout(checkStuck, 600);
  };
  $('#tool-pause').onclick = function () { setPaused(true); };
  $('#pause-cover').onclick = function () { setPaused(false); };
  function setPaused(p) {
    if (!G) return; G.paused = p; $('#pause-cover').classList.toggle('hidden', !p);
    if (p) saveGame();
  }
  $('#btn-menu').onclick = function () { Sfx.click(); gameMenu(); };
  function gameMenu() {
    if (!G) return;
    G.paused = true;
    openModal('<h3>Pausa</h3><p style="text-align:center">' + G.layout.name + ' · ' + G.level.name + ' · ' + fmtTime(G.time) + '</p>' +
      '<div class="m-actions"><button class="btn btn-primary" data-act="resume">▶ Continuar</button>' +
      '<button class="btn" data-act="restart">↻ Reiniciar este tabuleiro</button>' +
      '<button class="btn" data-act="newgame">🀄 Novo tabuleiro</button>' +
      '<div class="m-row"><button class="btn" data-act="howto">Como jogar</button><button class="btn" data-act="settings">Ajustes</button></div>' +
      '<button class="btn" data-act="home">⌂ Menu principal</button></div>', {
      onClose: function () { if (G) G.paused = false; },
      actions: {
        resume: function () { closeModal(); },
        restart: function () { closeModal(); restart(); },
        newgame: function () { closeModal(); gameOver(false); show('levels'); selLevel = G.level.id; renderLevels(); },
        howto: function () { showHowTo(); },
        settings: function () { showSettings(); },
        home: function () { saveGame(); closeModal(); show('home'); }
      }
    });
  }

  /* ============================ Telas informativas ============================ */
  function tileRow(ids) { return '<div class="tile-row">' + ids.map(function (k) { return '<span class="mini-tile" style="background-image:' + Tiles.faceURL(k, settings.index).replace(/"/g, '&quot;') + ',' + TILE_BG + '"></span>'; }).join('') + '</div>'; }
  function range(a, b) { var r = []; for (var i = a; i <= b; i++) r.push(i); return r; }
  function showHowTo() {
    openModal('<h3>Como jogar</h3>' +
      '<p>O objetivo é <b>remover todas as peças</b> do tabuleiro formando pares de peças iguais.</p>' +
      '<h4>Peça livre</h4><ul><li>Não tem nenhuma peça <b>por cima</b> (nem parcialmente);</li>' +
      '<li>Tem o lado <b>esquerdo ou o direito</b> desimpedido.</li></ul>' +
      '<p>Toque em duas peças livres e iguais para removê-las. No nível Fácil as peças bloqueadas ficam escurecidas.</p>' +
      '<h4>As 144 peças</h4>' +
      '<p><b>Círculos</b> (筒) 1–9</p>' + tileRow(range(0, 8)) +
      '<p><b>Bambus</b> (條) 1–9</p>' + tileRow(range(9, 17)) +
      '<p><b>Caracteres</b> (萬) 1–9</p>' + tileRow(range(18, 26)) +
      '<p><b>Ventos</b> Leste, Sul, Oeste, Norte e <b>Dragões</b> Vermelho, Verde, Branco</p>' + tileRow(range(27, 33)) +
      '<p><b>Flores</b> — qualquer flor combina com outra flor</p>' + tileRow(range(34, 37)) +
      '<p><b>Estações</b> — qualquer estação combina com outra estação</p>' + tileRow(range(38, 41)) +
      '<h4>Pontuação</h4><ul><li>Cada par vale 10 pontos × multiplicador do nível (Fácil ×1, Intermediário ×1,5, Avançado ×2).</li>' +
      '<li><b>Combo:</b> pares feitos em até 4 segundos multiplicam os pontos (até ×6).</li>' +
      '<li>Dica −15, Embaralhar −30, Desfazer devolve os pontos do par −5.</li>' +
      '<li>Ao vencer: bônus de vitória + bônus de tempo. Até 3 estrelas por tabuleiro.</li></ul>' +
      '<h4>Dicas de mestre</h4><ul><li>Priorize peças que liberam outras (topos de pilhas e extremidades longas).</li>' +
      '<li>Quando as 4 peças iguais estão livres, remova as duas de uma vez em pares.</li>' +
      '<li>Cuidado ao usar a última peça de um tipo: ela pode prender a sua par.</li>' +
      '<li>Todo tabuleiro gerado tem solução garantida.</li></ul>' +
      '<div class="m-actions"><button class="btn btn-primary" data-act="ok">Entendi</button></div>',
      { actions: { ok: closeModal }, onClose: modalOpts && modalOpts.onClose });
  }
  function showStats() {
    var rows = LV.map(function (l) {
      var s = levelStats(l.id), pct = s.played ? Math.round(s.won * 100 / s.played) : 0;
      return '<tr><td style="color:' + l.color + '">' + l.name + '</td><td>' + s.played + '</td><td>' + s.won + ' (' + pct + '%)</td><td>' +
        (s.bestTime ? fmtTime(s.bestTime) : '—') + '</td><td>' + (s.bestScore || '—') + '</td><td>' + s.bestStreak + '</td></tr>';
    }).join('');
    var totalStars = 0; Layouts.LAYOUTS.forEach(function (l) { totalStars += (progress[l.id] && progress[l.id].stars) || 0; });
    openModal('<h3>Estatísticas</h3><table class="stat-table"><tr><th>Nível</th><th>Jogos</th><th>Vitórias</th><th>Melhor tempo</th><th>Recorde</th><th>Sequência</th></tr>' + rows + '</table>' +
      '<p style="text-align:center;margin-top:14px">Estrelas conquistadas: <b>' + totalStars + ' / ' + (Layouts.LAYOUTS.length * 3) + '</b> ★</p>' +
      '<div class="m-actions"><button class="btn btn-primary" data-act="ok">Fechar</button><button class="btn" data-act="reset">Zerar estatísticas</button></div>',
      {
        actions: {
          ok: closeModal,
          reset: function (b) {
            if (b.dataset.confirm) { stats = {}; progress = {}; Store.set('stats', stats); Store.set('progress', progress); closeModal(); toast('Estatísticas zeradas.'); }
            else { b.dataset.confirm = 1; b.textContent = 'Toque de novo para confirmar'; }
          }
        }
      });
  }
  function showSettings() {
    var prevClose = modalOpts && modalOpts.onClose;
    function render() {
      var sw = function (key, label, sub) { return '<div class="setting"><div>' + label + (sub ? '<small>' + sub + '</small>' : '') + '</div><button class="switch' + (settings[key] ? ' on' : '') + '" data-act="t_' + key + '"></button></div>'; };
      var themes = [['jade', 'Jade'], ['classico', 'Vermelho'], ['noite', 'Noite'], ['madeira', 'Madeira']];
      $('#modal').innerHTML = '<h3>Configurações</h3>' +
        sw('sound', 'Efeitos sonoros') + sw('music', 'Música ambiente', 'Melodia pentatônica relaxante') +
        sw('vibrate', 'Vibração') + sw('index', 'Números nas peças', 'Mostra o valor no canto da peça') +
        sw('highlight', 'Escurecer peças bloqueadas', 'Sempre ativo no nível Fácil') +
        '<div class="setting"><div>Tema da mesa</div><div class="seg">' + themes.map(function (t) {
          return '<button class="' + (settings.theme === t[0] ? 'on' : '') + '" data-act="th_' + t[0] + '">' + t[1] + '</button>';
        }).join('') + '</div></div>' +
        '<div class="m-actions"><button class="btn btn-primary" data-act="ok">Pronto</button></div>';
    }
    var actions = { ok: closeModal };
    ['sound', 'music', 'vibrate', 'index', 'highlight'].forEach(function (k) {
      actions['t_' + k] = function () {
        settings[k] = !settings[k]; saveSettings(); applyTheme();
        if (G && current === 'game') { if (k === 'index') paintFaces(); if (k === 'highlight') boardEl.classList.toggle('hl', !!(G.level.highlight || settings.highlight)); }
        render();
      };
    });
    ['jade', 'classico', 'noite', 'madeira'].forEach(function (t) { actions['th_' + t] = function () { settings.theme = t; saveSettings(); applyTheme(); render(); }; });
    openModal('', { actions: actions, onClose: prevClose });
    render();
  }
  function showAbout() {
    openModal('<div class="about-logo">🀄</div><h3>Mahjong</h3>' +
      '<p style="text-align:center"><b>Versão ' + VERSION + '</b><br>Criado por <b>Edson Cruz</b></p>' +
      '<p>Mahjong Solitaire clássico, fiel ao conjunto tradicional chinês de <b>144 peças</b>: círculos, bambus, caracteres, ventos, dragões, flores e estações — todas desenhadas à mão em vetor.</p>' +
      '<ul><li><b>12 tabuleiros</b> em 3 níveis: Fácil, Intermediário e Avançado</li>' +
      '<li>Todas as partidas têm <b>solução garantida</b></li>' +
      '<li>Dicas inteligentes, desfazer e embaralhar</li>' +
      '<li>Desafio diário, estatísticas, recordes e estrelas</li>' +
      '<li>Partida salva automaticamente</li>' +
      '<li>Funciona 100% offline</li></ul>' +
      '<p style="text-align:center;font-size:13px;color:#6b5a3a">© ' + new Date().getFullYear() + ' Edson Cruz. Todos os direitos reservados.</p>' +
      '<div class="m-actions"><button class="btn btn-primary" data-act="ok">Fechar</button></div>', { actions: { ok: closeModal } });
  }

  /* ============================ Voltar (Android) ============================ */
  function handleBack() {
    if (modalOpen()) {
      if (modalOpts && modalOpts.dismissable === false) return true;
      closeModal(); return true;
    }
    if (current === 'game') { gameMenu(); return true; }
    if (current === 'levels') { show('home'); return true; }
    return false;
  }
  window.handleBack = function () { return handleBack(); };

  /* ============================ Ciclo de vida ============================ */
  window.addEventListener('resize', function () { clearTimeout(window.__rz); window.__rz = setTimeout(layoutBoard, 60); });
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) { saveGame(); Sfx.stopMusic(); } else if (settings.music) Sfx.startMusic();
  });
  window.addEventListener('pagehide', saveGame);
  window.__mjSave = saveGame;
  window.addEventListener('keydown', function (e) {
    if (current !== 'game') return;
    if (e.key === 'z' && (e.ctrlKey || e.metaKey)) undo();
    else if (e.key === 'h') hint();
    else if (e.key === 's') $('#tool-shuffle').click();
    else if (e.key === 'Escape') handleBack();
  });

  document.querySelectorAll('.app-version').forEach(function (e) { e.textContent = VERSION; });
  applyTheme(); paintLogo(); refreshHome();
  // Para testes automatizados
  window.__mj = { get G() { return G; }, startGame: startGame, removePair: removePair, show: show };
})();
