/*
 * Mahjong Edson Cruz — Layouts (tabuleiros)
 * Criador: Edson Cruz
 *
 * Coordenadas em "meias-peças": cada peça ocupa 2x2 unidades.
 * Cada camada é um mapa ASCII ('#' = peça, '.' = vazio), com deslocamento
 * opcional (ox, oy) em meias-peças para permitir peças intercaladas.
 */
(function (global) {
  'use strict';

  function L(map, ox, oy) { return { map: map, ox: ox || 0, oy: oy || 0 }; }
  function build(layers, extra) {
    var pos = [];
    layers.forEach(function (layer, z) {
      if (!layer) return;
      var zz = layer.z !== undefined ? layer.z : z;
      layer.map.forEach(function (row, r) {
        for (var c = 0; c < row.length; c++) if (row[c] === '#') pos.push([2 * c + layer.ox, 2 * r + layer.oy, zz]);
      });
    });
    (extra || []).forEach(function (p) { pos.push(p); });
    var mx = Infinity, my = Infinity;
    pos.forEach(function (p) { mx = Math.min(mx, p[0]); my = Math.min(my, p[1]); });
    return pos.map(function (p) { return [p[0] - mx, p[1] - my, p[2]]; });
  }
  function rect(w, h) { var r = [], s = new Array(w + 1).join('#'); for (var i = 0; i < h; i++) r.push(s); return r; }

  var LAYOUTS = [
    /* =========================== FÁCIL =========================== */
    {
      id: 'piramide', name: 'Pirâmide', level: 'facil', desc: 'Uma pirâmide suave para aquecer.',
      pos: build([L(rect(8, 5)), L(rect(6, 3), 2, 2), L(rect(4, 1), 4, 4)])
    },
    {
      id: 'ponte', name: 'Ponte', level: 'facil', desc: 'Duas margens ligadas por uma ponte.',
      pos: build([
        L(['###....###', '####..####', '##########', '####..####', '###....###']),
        L(['..........', '.###..###.', '.########.', '.###..###.', '..........']),
        L(['..........', '..........', '...####...', '..........', '..........'])
      ])
    },
    {
      id: 'flor', name: 'Flor de Lótus', level: 'facil', desc: 'Pétalas que se abrem a cada par.',
      pos: build([
        L(['..####..', '.######.', '########', '########', '.######.', '..####..']),
        L(['........', '..####..', '.######.', '.######.', '..####..', '........']),
        L(['........', '........', '..####..', '..####..', '........', '........']),
        L(['##'], 6, 5)
      ])
    },
    {
      id: 'coracao', name: 'Coração', level: 'facil', desc: 'Feito com carinho por Edson Cruz.',
      pos: build([
        L(['.##..##.', '########', '########', '.######.', '..####..', '...##...']),
        L(['........', '.##..##.', '.######.', '..####..', '...##...', '........']),
        L(['........', '........', '..####..', '...##...', '........', '........'])
      ])
    },

    /* ======================== INTERMEDIÁRIO ======================== */
    {
      id: 'tartaruga', name: 'Tartaruga', level: 'intermediario', desc: 'O clássico layout de 144 peças.',
      pos: build([
        L(['.############...', '...########.....', '..##########....', '.############...',
           '.############...', '..##########....', '...########.....', '.############...']),
        L(rect(6, 6), 8, 2),
        L(rect(4, 4), 10, 4),
        L(rect(2, 2), 12, 6),
        L(['#'], 13, 7)
      ], [[0, 7, 0], [26, 7, 0], [28, 7, 0]])
    },
    {
      id: 'borboleta', name: 'Borboleta', level: 'intermediario', desc: 'Asas simétricas e um corpo alto.',
      pos: build([
        L(['###......###', '####....####', '#####..#####', '############', '############', '#####..#####', '####....####', '###......###']),
        L(['............', '.##......##.', '.###....###.', '.##########.', '.##########.', '.###....###.', '.##......##.', '............']),
        L(['............', '............', '..##....##..', '..########..', '..########..', '..##....##..', '............', '............']),
        L(['............', '............', '............', '.....##.....', '.....##.....', '............', '............', '............'])
      ])
    },
    {
      id: 'castelo', name: 'Castelo', level: 'intermediario', desc: 'Quatro torres guardam as muralhas.',
      pos: build([
        L(['####....####', '####....####', '############', '############', '############', '############', '####....####', '####....####']),
        L(['##........##', '##........##', '............', '..########..', '..########..', '............', '##........##', '##........##']),
        L(['##........##', '##........##', '............', '...######...', '...######...', '............', '##........##', '##........##']),
        L(['#.........#.'], 1, 1), L(['#.........#.'], 1, 13)
      ].map(function (l, i) { if (i >= 3) l.z = 3; return l; }))
    },
    {
      id: 'templo', name: 'Templo', level: 'intermediario', desc: 'Um pagode de vários andares.',
      pos: build([
        L(['..##########..', '.############.', '##############', '##############', '.############.', '..##########..']),
        L(['..............', '...########...', '..##########..', '..##########..', '...########...', '..............']),
        L(['..............', '..............', '....######....', '....######....', '..............', '..............']),
        L(['####'], 10, 5),
        L(['##'], 12, 5)
      ])
    },

    /* ========================== AVANÇADO ========================== */
    {
      id: 'dragao', name: 'Dragão', level: 'avancado', desc: 'Anéis do dragão com olhos elevados.',
      pos: build([
        L(['....######....', '..##########..', '##############', '####......####', '####......####', '##############', '..##########..', '....######....']),
        L(['..............', '...########...', '.###......###.', '.###......###.', '.###......###.', '.###......###.', '...########...', '..............']),
        L(['..............', '..............', '..##......##..', '..##......##..', '..##......##..', '..##......##..', '..............', '..............']),
        L(['..............', '..............', '..............', '..##......##..', '..##......##..', '..............', '..............', '..............']),
        L(['#.......#'], 5, 7)
      ], [[12, 7, 0], [14, 7, 0]])
    },
    {
      id: 'fortaleza', name: 'Fortaleza', level: 'avancado', desc: 'Muralhas densas, poucas saídas.',
      pos: build([L(rect(12, 8)), L(rect(10, 4), 2, 4), L(rect(4, 2), 9, 6)])
    },
    {
      id: 'torres', name: 'Torres', level: 'avancado', desc: 'Quatro torres altas de cinco andares.',
      pos: build([
        L(['.############.', '##############', '##############', '##############', '##############', '.############.']),
        L(['..............', '..............', '.##.##..##.##.', '.##.##..##.##.', '..............', '..............']),
        L(['..............', '..............', '.##.##..##.##.', '.##.##..##.##.', '..............', '..............']),
        L(['..............', '..............', '.##.##..##.##.', '.##.##..##.##.', '..............', '..............']),
        L(['..............', '..............', '.##.##..##.##.', '.##.##..##.##.', '..............', '..............'])
      ])
    },
    {
      id: 'estrela', name: 'Estrela', level: 'avancado', desc: 'Um diamante profundo de seis camadas.',
      pos: build([
        L(['......##......', '....######....', '..##########..', '##############', '##############', '..##########..', '....######....', '......##......']),
        L(['..............', '......##......', '....######....', '..##########..', '..##########..', '....######....', '......##......', '..............']),
        L(['..............', '..............', '......##......', '....######....', '....######....', '......##......', '..............', '..............']),
        L(['..............', '..............', '..............', '.....####.....', '.....####.....', '..............', '..............', '..............']),
        L(['..............', '..............', '..............', '......##......', '......##......', '..............', '..............', '..............']),
        L(['##'], 12, 7)
      ], [[-2, 7, 0], [28, 7, 0]])
    }
  ];

  var LEVELS = [
    { id: 'facil', name: 'Fácil', color: '#2e9e6a', hints: Infinity, undos: Infinity, shuffles: Infinity, highlight: true, mult: 1, par: 240,
      desc: 'Tabuleiros menores, peças livres destacadas e ajudas ilimitadas.' },
    { id: 'intermediario', name: 'Intermediário', color: '#d98a1c', hints: 5, undos: 10, shuffles: 3, highlight: false, mult: 1.5, par: 480,
      desc: 'Tabuleiros clássicos com o baralho completo e ajudas limitadas.' },
    { id: 'avancado', name: 'Avançado', color: '#c0392b', hints: 2, undos: 3, shuffles: 1, highlight: false, mult: 2, par: 600,
      desc: 'Pilhas altas e densas, quase sem ajudas. Para mestres.' }
  ];

  global.Layouts = {
    LAYOUTS: LAYOUTS, LEVELS: LEVELS,
    byId: function (id) { for (var i = 0; i < LAYOUTS.length; i++) if (LAYOUTS[i].id === id) return LAYOUTS[i]; return null; },
    level: function (id) { for (var i = 0; i < LEVELS.length; i++) if (LEVELS[i].id === id) return LEVELS[i]; return null; },
    ofLevel: function (id) { return LAYOUTS.filter(function (l) { return l.level === id; }); }
  };
})(typeof window !== 'undefined' ? window : globalThis);
