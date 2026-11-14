/*
 * Mahjong Edson Cruz — Conjunto de peças
 * Criador: Edson Cruz
 *
 * Conjunto tradicional chinês de 144 peças:
 *   - Círculos (Dots / 筒)      1–9  x4 = 36
 *   - Bambus   (Bamboo / 條)    1–9  x4 = 36
 *   - Caracteres (Wan / 萬)     1–9  x4 = 36
 *   - Ventos  東 南 西 北        x4 = 16
 *   - Dragões 中 發 白           x4 = 12
 *   - Flores  梅 蘭 菊 竹        x1 =  4  (qualquer flor combina com outra flor)
 *   - Estações 春 夏 秋 冬       x1 =  4  (qualquer estação combina com outra estação)
 * Todas as faces são desenhadas em SVG (sem imagens externas).
 */
(function (global) {
  'use strict';

  var CJK = "'Noto Serif CJK SC','Noto Serif CJK TC','Noto Sans CJK SC','Source Han Serif SC','Songti SC','SimSun','WenQuanYi Zen Hei',serif";
  var RED = '#c62828', GREEN = '#1b7f4a', BLUE = '#1f4e9c', NAVY = '#16213e', GOLD = '#c99a2e';

  var KINDS = [];
  function add(suit, rank, key, name, glyph) {
    KINDS.push({ id: KINDS.length, suit: suit, rank: rank, key: key, name: name, glyph: glyph });
  }
  var CHN = ['一', '二', '三', '四', '五', '六', '七', '八', '九'];
  var i;
  for (i = 1; i <= 9; i++) add('dot', i, 'dot' + i, i + ' de Círculos', '');
  for (i = 1; i <= 9; i++) add('bam', i, 'bam' + i, i + ' de Bambu', '');
  for (i = 1; i <= 9; i++) add('char', i, 'char' + i, i + ' de Caracteres', CHN[i - 1]);
  [['東', 'Vento Leste', 'L'], ['南', 'Vento Sul', 'S'], ['西', 'Vento Oeste', 'O'], ['北', 'Vento Norte', 'N']].forEach(function (w, k) {
    add('wind', k + 1, 'wind' + (k + 1), w[1], w[0]); KINDS[KINDS.length - 1].idx = w[2];
  });
  [['中', 'Dragão Vermelho'], ['發', 'Dragão Verde'], ['', 'Dragão Branco']].forEach(function (d, k) {
    add('dragon', k + 1, 'dragon' + (k + 1), d[1], d[0]);
  });
  [['梅', 'Flor: Ameixeira'], ['蘭', 'Flor: Orquídea'], ['菊', 'Flor: Crisântemo'], ['竹', 'Flor: Bambu']].forEach(function (f, k) {
    add('flower', k + 1, 'flower', f[1], f[0]);
  });
  [['春', 'Estação: Primavera'], ['夏', 'Estação: Verão'], ['秋', 'Estação: Outono'], ['冬', 'Estação: Inverno']].forEach(function (s, k) {
    add('season', k + 1, 'season', s[1], s[0]);
  });

  /* ---------- Pares do baralho completo (72 pares = 144 peças) ---------- */
  function fullPairs() {
    var pairs = [];
    KINDS.forEach(function (k) {
      if (k.suit !== 'flower' && k.suit !== 'season') { pairs.push([k.id, k.id]); pairs.push([k.id, k.id]); }
    });
    var fl = KINDS.filter(function (k) { return k.suit === 'flower'; }).map(function (k) { return k.id; });
    var se = KINDS.filter(function (k) { return k.suit === 'season'; }).map(function (k) { return k.id; });
    pairs.push([fl[0], fl[1]], [fl[2], fl[3]], [se[0], se[1]], [se[2], se[3]]);
    return pairs;
  }

  /* ----------------------------- SVG ----------------------------- */
  function dot(cx, cy, r, color) {
    return '<g>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + r + '" fill="' + color + '"/>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + (r * 0.72) + '" fill="#fffdf4"/>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + (r * 0.5) + '" fill="' + color + '"/>' +
      '<circle cx="' + (cx - r * 0.18) + '" cy="' + (cy - r * 0.18) + '" r="' + (r * 0.16) + '" fill="#fff" opacity=".75"/>' +
      '</g>';
  }
  function bigDot(cx, cy) {
    var s = '<circle cx="' + cx + '" cy="' + cy + '" r="21" fill="' + GREEN + '"/>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="18" fill="#fffdf4"/>';
    for (var a = 0; a < 16; a++) {
      var ang = a * Math.PI / 8;
      s += '<circle cx="' + (cx + Math.cos(ang) * 14.5).toFixed(2) + '" cy="' + (cy + Math.sin(ang) * 14.5).toFixed(2) + '" r="2.2" fill="' + (a % 2 ? BLUE : RED) + '"/>';
    }
    s += '<circle cx="' + cx + '" cy="' + cy + '" r="10" fill="' + RED + '"/>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="7" fill="#fffdf4"/>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="4.5" fill="' + BLUE + '"/>' +
      '<circle cx="' + (cx - 1.5) + '" cy="' + (cy - 1.5) + '" r="1.4" fill="#fff"/>';
    return s;
  }
  var DOTS = {
    2: [[30, 22, GREEN], [30, 58, BLUE]],
    3: [[15, 17, BLUE], [30, 40, RED], [45, 63, GREEN]],
    4: [[17, 22, BLUE], [43, 22, GREEN], [17, 58, GREEN], [43, 58, BLUE]],
    5: [[15, 17, BLUE], [45, 17, GREEN], [30, 40, RED], [15, 63, GREEN], [45, 63, BLUE]],
    6: [[18, 15, GREEN], [42, 15, GREEN], [18, 42, RED], [42, 42, RED], [18, 64, RED], [42, 64, RED]],
    7: [[13, 12, GREEN], [30, 20, GREEN], [47, 28, GREEN], [19, 48, RED], [41, 48, RED], [19, 67, RED], [41, 67, RED]],
    8: [[18, 12, BLUE], [42, 12, BLUE], [18, 31, BLUE], [42, 31, BLUE], [18, 50, BLUE], [42, 50, BLUE], [18, 69, BLUE], [42, 69, BLUE]],
    9: [[14, 16, BLUE], [30, 16, BLUE], [46, 16, BLUE], [14, 40, RED], [30, 40, RED], [46, 40, RED], [14, 64, GREEN], [30, 64, GREEN], [46, 64, GREEN]]
  };
  var DOT_R = { 2: 12, 3: 10, 4: 11, 5: 9.5, 6: 9.5, 7: 8, 8: 8.6, 9: 8 };

  function stick(cx, cy, len, color, rot) {
    var w = 6.4, h = len, x = cx - w / 2, y = cy - h / 2;
    var dark = color === RED ? '#7f1010' : (color === BLUE ? '#0d2c66' : '#0b4d2a');
    var t = rot ? ' transform="rotate(' + rot + ' ' + cx + ' ' + cy + ')"' : '';
    return '<g' + t + '>' +
      '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" rx="3" fill="' + color + '"/>' +
      '<rect x="' + (x - 0.6) + '" y="' + (cy - 1.4) + '" width="' + (w + 1.2) + '" height="2.8" rx="1.2" fill="' + dark + '"/>' +
      '<rect x="' + (x - 0.4) + '" y="' + (y + 0.6) + '" width="' + (w + 0.8) + '" height="2" rx="1" fill="' + dark + '"/>' +
      '<rect x="' + (x - 0.4) + '" y="' + (y + h - 2.6) + '" width="' + (w + 0.8) + '" height="2" rx="1" fill="' + dark + '"/>' +
      '<rect x="' + (x + 1.4) + '" y="' + (y + 3) + '" width="1.3" height="' + (h - 6) + '" rx=".6" fill="#fff" opacity=".45"/>' +
      '</g>';
  }
  var BAMS = {
    2: [[30, 22, BLUE], [30, 58, GREEN]],
    3: [[30, 22, BLUE], [18, 58, GREEN], [42, 58, GREEN]],
    4: [[18, 22, BLUE], [42, 22, GREEN], [18, 58, GREEN], [42, 58, BLUE]],
    5: [[15, 22, GREEN], [45, 22, BLUE], [30, 40, RED], [15, 58, BLUE], [45, 58, GREEN]],
    6: [[14, 22, GREEN], [30, 22, GREEN], [46, 22, GREEN], [14, 58, BLUE], [30, 58, BLUE], [46, 58, BLUE]],
    7: [[30, 14, RED], [14, 40, GREEN], [30, 40, GREEN], [46, 40, GREEN], [14, 66, BLUE], [30, 66, BLUE], [46, 66, BLUE]],
    8: [[12, 22, GREEN, 0], [24, 22, GREEN, 28], [36, 22, GREEN, -28], [48, 22, GREEN, 0], [12, 58, BLUE, 0], [24, 58, BLUE, -28], [36, 58, BLUE, 28], [48, 58, BLUE, 0]],
    9: [[14, 14, GREEN], [30, 14, RED], [46, 14, BLUE], [14, 40, GREEN], [30, 40, RED], [46, 40, BLUE], [14, 66, GREEN], [30, 66, RED], [46, 66, BLUE]]
  };
  var BAM_LEN = { 2: 28, 3: 28, 4: 28, 5: 24, 6: 28, 7: 20, 8: 28, 9: 21 };

  function bird() {
    // 1 de Bambu: o tradicional pássaro (pavão) estilizado
    return '<g>' +
      '<path d="M30 64 C14 60 8 44 14 34 C18 46 24 50 30 52 Z" fill="' + GREEN + '"/>' +
      '<path d="M30 64 C46 60 52 44 46 34 C42 46 36 50 30 52 Z" fill="' + BLUE + '"/>' +
      '<path d="M30 66 C24 72 22 76 22 76 L38 76 C38 76 36 72 30 66 Z" fill="' + RED + '"/>' +
      '<ellipse cx="30" cy="44" rx="9" ry="13" fill="' + GREEN + '"/>' +
      '<ellipse cx="30" cy="46" rx="5" ry="8" fill="#8fd18f"/>' +
      '<path d="M30 33 C28 26 30 20 34 18 C38 17 40 20 39 23 C37 22 35 23 34 26 C33 29 33 31 32 34 Z" fill="' + GREEN + '"/>' +
      '<circle cx="36" cy="20" r="2.6" fill="' + RED + '"/>' +
      '<circle cx="36.6" cy="19.5" r=".9" fill="#fff"/>' +
      '<path d="M39 21 L44 22 L39 23.5 Z" fill="' + GOLD + '"/>' +
      '<path d="M34 16 C33 11 36 8 38 7 M35 16 C37 12 41 11 43 11" stroke="' + RED + '" stroke-width="1.4" fill="none" stroke-linecap="round"/>' +
      '<circle cx="38" cy="7" r="1.6" fill="' + RED + '"/><circle cx="43" cy="11" r="1.6" fill="' + BLUE + '"/>' +
      '<path d="M22 48 C18 46 16 42 17 39 M38 48 C42 46 44 42 43 39" stroke="#fffdf4" stroke-width="1" fill="none" opacity=".7"/>' +
      '</g>';
  }

  function txt(x, y, size, color, s, weight, extra) {
    return '<text x="' + x + '" y="' + y + '" font-family="' + CJK + '" font-size="' + size + '" font-weight="' + (weight || 700) + '" fill="' + color + '" text-anchor="middle" dominant-baseline="central"' + (extra || '') + '>' + s + '</text>';
  }
  function index(s, color) {
    return '<text x="5" y="10" font-family="Arial,Helvetica,sans-serif" font-size="11" font-weight="800" fill="' + color + '" class="idx">' + s + '</text>';
  }

  function flowerArt(n, isSeason) {
    var cols = isSeason ? ['#2e9e4f', '#e53935', '#ef8f00', '#1e88e5'] : ['#e05780', '#8e44ad', '#e6a100', '#2e8b57'];
    var c = cols[n - 1];
    var s = '<g transform="translate(30 26)">';
    if (isSeason && n === 2) { // Verão: sol
      for (var a = 0; a < 12; a++) {
        s += '<path d="M0 -15 L2.2 -9 L-2.2 -9 Z" fill="' + c + '" transform="rotate(' + (a * 30) + ')"/>';
      }
      s += '<circle r="8" fill="#ffb300"/><circle r="5" fill="' + c + '"/>';
    } else if (isSeason && n === 4) { // Inverno: floco de neve
      for (var b = 0; b < 6; b++) {
        s += '<g transform="rotate(' + (b * 60) + ')"><path d="M0 0 L0 -14 M0 -9 L-4 -12 M0 -9 L4 -12 M0 -5 L-3 -7.5 M0 -5 L3 -7.5" stroke="' + c + '" stroke-width="2" stroke-linecap="round" fill="none"/></g>';
      }
      s += '<circle r="2.5" fill="' + c + '"/>';
    } else if (isSeason && n === 3) { // Outono: folha
      s += '<path d="M0 -15 C10 -10 12 2 0 14 C-12 2 -10 -10 0 -15 Z" fill="' + c + '"/>' +
        '<path d="M0 -12 L0 14 M0 -4 L6 -8 M0 2 L7 -2 M0 -4 L-6 -8 M0 2 L-7 -2" stroke="#7a3d00" stroke-width="1.2" fill="none"/>';
    } else if (!isSeason && n === 4) { // Bambu
      s += '<rect x="-3" y="-16" width="6" height="32" rx="2.5" fill="' + c + '"/>' +
        '<rect x="-3.6" y="-6" width="7.2" height="2.4" fill="#145c35"/><rect x="-3.6" y="5" width="7.2" height="2.4" fill="#145c35"/>' +
        '<path d="M3 -8 C10 -14 15 -12 17 -13 C13 -8 8 -6 3 -6 Z" fill="#3fae6a"/>' +
        '<path d="M-3 2 C-10 -4 -15 -2 -17 -3 C-13 3 -8 4 -3 4 Z" fill="#3fae6a"/>';
    } else { // flores de 5 pétalas (ameixeira, orquídea, crisântemo, primavera)
      var petals = (!isSeason && n === 3) ? 12 : 5;
      var pr = petals === 12 ? 4 : 6.2, pd = petals === 12 ? 9 : 7.5;
      for (var p = 0; p < petals; p++) {
        var ang = p * 2 * Math.PI / petals - Math.PI / 2;
        s += '<ellipse cx="' + (Math.cos(ang) * pd).toFixed(2) + '" cy="' + (Math.sin(ang) * pd).toFixed(2) + '" rx="' + pr + '" ry="' + (pr * 1.25) + '" fill="' + c + '" transform="rotate(' + (p * 360 / petals) + ' ' + (Math.cos(ang) * pd).toFixed(2) + ' ' + (Math.sin(ang) * pd).toFixed(2) + ')" opacity=".92"/>';
      }
      s += '<circle r="4.2" fill="#ffd54f"/><circle r="2" fill="#b8860b"/>';
    }
    s += '</g>';
    return s;
  }

  function faceSVG(kind, showIndex) {
    var k = KINDS[kind], body = '', n = k.rank, idx = '';
    if (k.suit === 'dot') {
      if (n === 1) body = bigDot(30, 40);
      else DOTS[n].forEach(function (d) { body += dot(d[0], d[1], DOT_R[n], d[2]); });
      idx = index(n, BLUE);
    } else if (k.suit === 'bam') {
      if (n === 1) body = bird();
      else BAMS[n].forEach(function (b) { body += stick(b[0], b[1], BAM_LEN[n], b[2], b[3]); });
      idx = index(n, GREEN);
    } else if (k.suit === 'char') {
      body = txt(30, 23, 27, NAVY, k.glyph) + txt(30, 57, 31, RED, '萬');
      idx = index(n, RED);
    } else if (k.suit === 'wind') {
      body = txt(30, 42, 40, NAVY, k.glyph);
      idx = index(k.idx, NAVY);
    } else if (k.suit === 'dragon') {
      if (n === 1) body = txt(30, 42, 44, RED, '中');
      else if (n === 2) body = txt(30, 42, 42, GREEN, '發');
      else body = '<rect x="11" y="13" width="38" height="54" rx="4" fill="none" stroke="' + BLUE + '" stroke-width="4.2"/>' +
        '<rect x="17" y="19" width="26" height="42" rx="2" fill="none" stroke="' + BLUE + '" stroke-width="1.6"/>';
      idx = index(n === 1 ? 'V' : (n === 2 ? 'G' : 'B'), n === 1 ? RED : (n === 2 ? GREEN : BLUE));
    } else {
      var isS = k.suit === 'season';
      body = flowerArt(n, isS) + txt(30, 60, 22, isS ? '#8a5a00' : '#7a1f45', k.glyph) +
        '<text x="53" y="74" font-family="Arial,sans-serif" font-size="9" font-weight="700" fill="#555" text-anchor="end">' + n + '</text>';
      idx = index(isS ? 'E' : 'F', isS ? '#8a5a00' : '#7a1f45');
    }
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 80">' + body + (showIndex ? idx : '') + '</svg>';
  }

  var cache = {};
  function faceURL(kind, showIndex) {
    var key = kind + (showIndex ? 'i' : '');
    if (!cache[key]) cache[key] = 'url("data:image/svg+xml;charset=utf-8,' + encodeURIComponent(faceSVG(kind, showIndex)) + '")';
    return cache[key];
  }

  function matchKey(kind) { return KINDS[kind].key; }
  function canMatch(a, b) { return KINDS[a].key === KINDS[b].key; }

  global.Tiles = {
    KINDS: KINDS, fullPairs: fullPairs, faceSVG: faceSVG, faceURL: faceURL,
    matchKey: matchKey, canMatch: canMatch
  };
})(typeof window !== 'undefined' ? window : globalThis);
