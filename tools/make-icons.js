// Gera os ícones do app (Mahjong — Edson Cruz) a partir de SVG usando Playwright.
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const RES = path.join(__dirname, '..', 'android', 'res');

function tile(cx, cy, w) {
  const h = w * 1.3, x = cx - w / 2, y = cy - h / 2, d = w * 0.09, r = w * 0.13;
  let s = '';
  for (let i = 4; i >= 1; i--) s += `<rect x="${x + d * i / 2}" y="${y + d * i / 2}" width="${w}" height="${h}" rx="${r}" fill="${i > 2 ? '#1d6b4f' : '#e9dcb7'}"/>`;
  s += `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="url(#ivory)" stroke="#c9b98d" stroke-width="${w * 0.012}"/>`;
  s += `<text x="${cx}" y="${cy + w * 0.03}" font-family="WenQuanYi Zen Hei, Noto Sans CJK SC, sans-serif" font-weight="700" font-size="${w * 0.78}" fill="#c62828" stroke="#c62828" stroke-width="${w * 0.03}" stroke-linejoin="round" text-anchor="middle" dominant-baseline="central">中</text>`;
  return s;
}
const defs = `<defs><linearGradient id="ivory" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fffef8"/><stop offset=".5" stop-color="#f8f0d8"/><stop offset="1" stop-color="#e6d6aa"/></linearGradient>
<radialGradient id="felt" cx=".5" cy=".4" r=".75"><stop offset="0" stop-color="#23806a"/><stop offset=".7" stop-color="#0e4a3a"/><stop offset="1" stop-color="#082d23"/></radialGradient>
<filter id="sh" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="6" dy="10" stdDeviation="10" flood-opacity=".45"/></filter></defs>`;
const legacy = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">${defs}<rect width="512" height="512" rx="110" fill="url(#felt)"/>
<rect x="18" y="18" width="476" height="476" rx="96" fill="none" stroke="#e8c26a" stroke-width="8" opacity=".75"/><g filter="url(#sh)" transform="rotate(-6 256 256)">${tile(250, 248, 250)}</g></svg>`;
const fg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 432 432">${defs}<g filter="url(#sh)" transform="rotate(-6 216 216)">${tile(212, 212, 168)}</g></svg>`;
const bgfull = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">${defs}<rect width="512" height="512" fill="url(#felt)"/><g filter="url(#sh)" transform="rotate(-6 256 256)">${tile(250, 248, 250)}</g></svg>`;

(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  async function render(svg, size, file) {
    await p.setViewportSize({ width: size, height: size });
    await p.setContent(`<html><body style="margin:0;background:transparent">${svg.replace('<svg ', `<svg width="${size}" height="${size}" `)}</body></html>`);
    fs.mkdirSync(path.dirname(file), { recursive: true });
    await p.screenshot({ path: file, omitBackground: true });
  }
  const dens = { mdpi: 1, hdpi: 1.5, xhdpi: 2, xxhdpi: 3, xxxhdpi: 4 };
  for (const [k, m] of Object.entries(dens)) {
    await render(legacy, 48 * m, path.join(RES, `mipmap-${k}`, 'ic_launcher.png'));
    await render(fg, 108 * m, path.join(RES, `mipmap-${k}`, 'ic_launcher_foreground.png'));
  }
  await render(legacy, 512, path.join(__dirname, '..', 'www', 'icon-512.png'));
  await render(legacy, 192, path.join(__dirname, '..', 'www', 'icon-192.png'));
  await b.close();
  console.log('ícones gerados');
})();
