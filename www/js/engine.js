/*
 * Mahjong Edson Cruz — Motor do jogo
 * Criador: Edson Cruz
 *
 * Regras (Mahjong Solitaire / Shanghai):
 *  - Uma peça está LIVRE quando não há nenhuma peça sobre ela e
 *    ao menos um dos lados (esquerdo ou direito) está desimpedido.
 *  - Remova pares de peças livres idênticas (flores combinam com flores,
 *    estações com estações).
 *  - Vence quem limpar o tabuleiro.
 *
 * O embaralhamento é feito "de trás para frente": simulamos a remoção de
 * pares de posições livres e atribuímos faces a cada par removido, o que
 * GARANTE que toda partida gerada tenha pelo menos uma solução.
 */
(function (global) {
  'use strict';
  var Tiles = global.Tiles;

  /* -------- RNG determinístico (mulberry32) para o Desafio Diário -------- */
  function RNG(seed) {
    var a = (seed >>> 0) || 1;
    this.next = function () {
      a = (a + 0x6D2B79F5) | 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    this.int = function (n) { return Math.floor(this.next() * n); };
  }
  function shuffle(arr, rng) {
    for (var i = arr.length - 1; i > 0; i--) { var j = rng.int(i + 1), t = arr[i]; arr[i] = arr[j]; arr[j] = t; }
    return arr;
  }

  /* ----------------------- Geometria do tabuleiro ----------------------- */
  function Board(positions) {
    var n = positions.length, i, j;
    this.tiles = positions.map(function (p, k) { return { id: k, x: p[0], y: p[1], z: p[2], face: -1, removed: false }; });
    for (i = 0; i < n; i++) { var t = this.tiles[i]; t.above = []; t.left = []; t.right = []; t.below = []; }
    for (i = 0; i < n; i++) {
      var a = this.tiles[i];
      for (j = 0; j < n; j++) {
        if (i === j) continue;
        var b = this.tiles[j], dx = b.x - a.x, dy = b.y - a.y;
        if (Math.abs(dy) >= 2) continue;
        if (b.z === a.z + 1 && Math.abs(dx) < 2) { a.above.push(j); b.below.push(i); }
        else if (b.z === a.z && dx === -2) a.left.push(j);
        else if (b.z === a.z && dx === 2) a.right.push(j);
      }
    }
    var w = 0, h = 0, d = 0;
    this.tiles.forEach(function (t) { w = Math.max(w, t.x + 2); h = Math.max(h, t.y + 2); d = Math.max(d, t.z + 1); });
    this.width = w; this.height = h; this.depth = d;
  }
  Board.prototype.isFreeWith = function (t, gone) {
    var tl = this.tiles, k;
    for (k = 0; k < t.above.length; k++) if (!gone[t.above[k]]) return false;
    var lf = true, rf = true;
    for (k = 0; k < t.left.length; k++) if (!gone[t.left[k]]) { lf = false; break; }
    if (lf) return true;
    for (k = 0; k < t.right.length; k++) if (!gone[t.right[k]]) { rf = false; break; }
    return rf;
  };
  Board.prototype.goneMap = function () {
    var g = {}; this.tiles.forEach(function (t) { if (t.removed) g[t.id] = true; }); return g;
  };
  Board.prototype.isFree = function (t) { return !t.removed && this.isFreeWith(t, this.goneMap()); };
  Board.prototype.freeTiles = function () {
    var g = this.goneMap(), self = this;
    return this.tiles.filter(function (t) { return !t.removed && self.isFreeWith(t, g); });
  };
  Board.prototype.remaining = function () { return this.tiles.filter(function (t) { return !t.removed; }); };

  /* Todos os pares jogáveis no momento */
  Board.prototype.availablePairs = function () {
    var free = this.freeTiles(), groups = {}, pairs = [];
    free.forEach(function (t) { var k = Tiles.matchKey(t.face); (groups[k] = groups[k] || []).push(t); });
    Object.keys(groups).forEach(function (k) {
      var g = groups[k];
      for (var i = 0; i < g.length; i++) for (var j = i + 1; j < g.length; j++) pairs.push([g[i], g[j]]);
    });
    return pairs;
  };

  /*
   * Distribui faces de modo solucionável.
   * ids: ids das posições a preencher; pairs: lista de pares de faces.
   */
  Board.prototype.dealSolvable = function (ids, pairs, rng) {
    var self = this, attempts = 0;
    while (attempts++ < 400) {
      var gone = {}, k;
      // peças já removidas (no caso de reembaralhar) contam como ausentes
      this.tiles.forEach(function (t) { if (ids.indexOf(t.id) < 0) gone[t.id] = true; });
      var left = ids.slice(), order = [], ok = true;
      while (left.length) {
        var free = left.filter(function (id) { return self.isFreeWith(self.tiles[id], gone); });
        if (free.length < 2) { ok = false; break; }
        // Preferir peças mais altas evita que pilhas fiquem por último (becos sem saída)
        var weighted = [];
        free.forEach(function (id) { var t = self.tiles[id]; for (var w = 0; w < 1 + t.z * 2; w++) weighted.push(id); });
        var a = weighted[rng.int(weighted.length)], b = a, guard = 0;
        while (b === a && guard++ < 50) b = weighted[rng.int(weighted.length)];
        if (b === a) b = free[free[0] === a ? 1 : 0];
        gone[a] = true; gone[b] = true;
        left.splice(left.indexOf(a), 1); left.splice(left.indexOf(b), 1);
        order.push([a, b]);
      }
      if (!ok) continue;
      var pp = shuffle(pairs.slice(), rng);
      for (k = 0; k < order.length; k++) {
        var f = pp[k];
        if (rng.next() < 0.5) f = [f[1], f[0]];
        this.tiles[order[k][0]].face = f[0];
        this.tiles[order[k][1]].face = f[1];
      }
      this.solution = order;
      return true;
    }
    return false;
  };

  /* Cria um novo jogo a partir de um layout */
  function newGame(layout, seed) {
    var rng = new RNG(seed);
    var board = new Board(layout.pos);
    var n = board.tiles.length;
    var all = Tiles.fullPairs();
    // Usa o maior número possível de "quartetos" completos para maior fidelidade.
    var byKind = {}, order = [];
    all.forEach(function (p) { var k = Tiles.matchKey(p[0]); if (!byKind[k]) { byKind[k] = []; order.push(k); } byKind[k].push(p); });
    shuffle(order, rng);
    var pairs = [];
    order.forEach(function (k) { byKind[k].forEach(function (p) { if (pairs.length < n / 2) pairs.push(p); }); });
    var ids = board.tiles.map(function (t) { return t.id; });
    if (!board.dealSolvable(ids, pairs, rng)) throw new Error('Falha ao gerar o tabuleiro');
    return board;
  }

  /* Reembaralha as peças restantes garantindo solução */
  function reshuffle(board, rng) {
    var rem = board.remaining();
    var groups = {};
    rem.forEach(function (t) { var k = Tiles.matchKey(t.face); (groups[k] = groups[k] || []).push(t.face); });
    var pairs = [];
    Object.keys(groups).forEach(function (k) { var g = groups[k]; for (var i = 0; i + 1 < g.length; i += 2) pairs.push([g[i], g[i + 1]]); });
    var ids = rem.map(function (t) { return t.id; });
    return board.dealSolvable(ids, pairs, rng);
  }

  /* Escolhe a melhor dica: prefere pares que liberam mais peças */
  function bestHint(board) {
    var pairs = board.availablePairs();
    if (!pairs.length) return null;
    var g = board.goneMap();
    var counts = {};
    board.remaining().forEach(function (t) { var k = Tiles.matchKey(t.face); counts[k] = (counts[k] || 0) + 1; });
    var best = null, bestScore = -1;
    pairs.forEach(function (p) {
      var g2 = Object.assign({}, g); g2[p[0].id] = g2[p[1].id] = true;
      var opened = 0;
      [p[0], p[1]].forEach(function (t) {
        t.below.concat(t.left, t.right).forEach(function (id) {
          var u = board.tiles[id];
          if (!u.removed && !g2[id] && !board.isFreeWith(u, g) && board.isFreeWith(u, g2)) opened++;
        });
      });
      var score = opened * 3 + p[0].z + p[1].z;
      var k = Tiles.matchKey(p[0].face);
      if (counts[k] === 2) score += 4; // par único: jogada segura
      if (score > bestScore) { bestScore = score; best = p; }
    });
    return best;
  }

  global.Engine = { RNG: RNG, Board: Board, newGame: newGame, reshuffle: reshuffle, bestHint: bestHint, shuffle: shuffle };
})(typeof window !== 'undefined' ? window : globalThis);
