/*
 * Mahjong Edson Cruz — Sons sintetizados (Web Audio, sem arquivos externos)
 * Criador: Edson Cruz
 */
(function (global) {
  'use strict';
  var ctx = null, master = null, musicGain = null, musicTimer = null;
  var state = { sound: true, music: false };

  function ensure() {
    if (!ctx) {
      var AC = global.AudioContext || global.webkitAudioContext;
      if (!AC) return null;
      ctx = new AC();
      master = ctx.createGain(); master.gain.value = 0.8; master.connect(ctx.destination);
      musicGain = ctx.createGain(); musicGain.gain.value = 0.10; musicGain.connect(ctx.destination);
    }
    if (ctx.state === 'suspended') ctx.resume();
    return ctx;
  }

  function tone(freq, dur, type, vol, when, dest) {
    var c = ensure(); if (!c) return;
    var t = c.currentTime + (when || 0);
    var o = c.createOscillator(), g = c.createGain();
    o.type = type || 'sine'; o.frequency.setValueAtTime(freq, t);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(vol || 0.3, t + 0.01);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g); g.connect(dest || master); o.start(t); o.stop(t + dur + 0.05);
  }
  function clack(vol, pitch) {
    var c = ensure(); if (!c) return;
    var len = Math.floor(c.sampleRate * 0.05), buf = c.createBuffer(1, len, c.sampleRate), d = buf.getChannelData(0);
    for (var i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 4);
    var src = c.createBufferSource(); src.buffer = buf;
    var f = c.createBiquadFilter(); f.type = 'bandpass'; f.frequency.value = pitch || 2400; f.Q.value = 3;
    var g = c.createGain(); g.gain.value = vol || 0.9;
    src.connect(f); f.connect(g); g.connect(master); src.start();
  }

  var PENTA = [261.63, 293.66, 329.63, 392.0, 440.0, 523.25, 587.33, 659.25];

  var Sfx = {
    setSound: function (v) { state.sound = v; },
    setMusic: function (v) { state.music = v; if (v) this.startMusic(); else this.stopMusic(); },
    unlock: function () { ensure(); if (state.music && !musicTimer) this.startMusic(); },
    select: function () { if (state.sound) clack(0.7, 2600); },
    match: function (combo) {
      if (!state.sound) return;
      clack(0.9, 1800);
      var base = 1 + Math.min(combo || 0, 6) * 0.06;
      tone(523.25 * base, 0.25, 'triangle', 0.18, 0.02);
      tone(783.99 * base, 0.35, 'triangle', 0.14, 0.09);
    },
    error: function () { if (state.sound) { tone(180, 0.18, 'square', 0.06); tone(150, 0.22, 'square', 0.05, 0.08); } },
    hint: function () { if (state.sound) { tone(880, 0.2, 'sine', 0.12); tone(1174.7, 0.3, 'sine', 0.1, 0.1); } },
    shuffle: function () { if (!state.sound) return; for (var i = 0; i < 8; i++) setTimeout(function () { clack(0.5, 1500 + Math.random() * 1500); }, i * 45); },
    undo: function () { if (state.sound) tone(420, 0.15, 'triangle', 0.12); },
    win: function () {
      if (!state.sound) return;
      [523.25, 659.25, 783.99, 1046.5, 783.99, 1046.5, 1318.5].forEach(function (f, i) { tone(f, 0.45, 'triangle', 0.16, i * 0.13); });
    },
    lose: function () { if (state.sound) [392, 349.23, 311.13, 261.63].forEach(function (f, i) { tone(f, 0.4, 'sine', 0.14, i * 0.18); }); },
    click: function () { if (state.sound) tone(660, 0.08, 'sine', 0.08); },
    startMusic: function () {
      if (musicTimer || !ensure()) return;
      var step = 0;
      musicTimer = setInterval(function () {
        if (!state.music) return;
        step++;
        var n = PENTA[Math.floor(Math.random() * PENTA.length)];
        tone(n, 1.6, 'sine', 0.5, 0, musicGain);
        if (step % 4 === 0) tone(n / 2, 2.6, 'triangle', 0.35, 0, musicGain);
        if (Math.random() < 0.3) tone(PENTA[Math.floor(Math.random() * 5)] * 2, 0.9, 'sine', 0.25, 0.35, musicGain);
      }, 900);
    },
    stopMusic: function () { if (musicTimer) { clearInterval(musicTimer); musicTimer = null; } }
  };
  global.Sfx = Sfx;
})(window);
