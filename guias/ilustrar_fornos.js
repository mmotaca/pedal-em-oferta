// Desenha o forno elétrico e o fogão a gás do guia da air fryer (ilustrações, sem marca): node guias/ilustrar_fornos.js → guias/fotos/*.webp e vale_static/
const { chromium } = require('playwright'), path = require('path'), { execFileSync } = require('child_process');
const defs = `<defs>
<linearGradient id="inox" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f3f4f4"/><stop offset=".5" stop-color="#cfd2d3"/><stop offset="1" stop-color="#a9adaf"/></linearGradient>
<linearGradient id="preto" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3a3b3d"/><stop offset="1" stop-color="#1b1c1e"/></linearGradient>
<linearGradient id="branco" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#d9dadb"/><stop offset=".12" stop-color="#fbfbfb"/><stop offset=".88" stop-color="#f4f4f4"/><stop offset="1" stop-color="#cdcfd0"/></linearGradient>
<radialGradient id="luz" cx=".5" cy=".35" r=".8"><stop offset="0" stop-color="#ffb648"/><stop offset=".55" stop-color="#a5480f"/><stop offset="1" stop-color="#2c1206"/></radialGradient>
<radialGradient id="ave" cx=".42" cy=".3" r=".8"><stop offset="0" stop-color="#f6bd62"/><stop offset=".6" stop-color="#cf7a22"/><stop offset="1" stop-color="#8a430f"/></radialGradient>
<linearGradient id="cabo" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff"/><stop offset=".5" stop-color="#b9bcbe"/><stop offset="1" stop-color="#7d8183"/></linearGradient>
<linearGradient id="vidro" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".34"/><stop offset=".4" stop-color="#fff" stop-opacity="0"/></linearGradient>
<radialGradient id="chao"><stop offset="0" stop-color="#000" stop-opacity=".32"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient></defs>`;
const botao = (x, y, r, a) => `<g transform="translate(${x} ${y})"><circle cy="4" r="${r + 2}" fill="#000" opacity=".3"/><circle r="${r}" fill="url(#cabo)"/><circle r="${r * .74}" fill="#26272a"/><rect x="-3" y="${-r * .7}" width="6" height="${r * .7}" rx="3" fill="#fff" transform="rotate(${a})"/></g>`;
const frango = (x, y, s) => `<g transform="translate(${x} ${y}) scale(${s})"><rect x="-175" y="54" width="350" height="26" rx="13" fill="#6f7375"/><ellipse cx="0" cy="0" rx="132" ry="66" fill="url(#ave)"/><path d="M78-8q46-44 82-16t-10 54q-40 24-84 12z" fill="url(#ave)"/><path d="M150-24l34-20a12 12 0 1 1 10 20l-30 18z" fill="#f3e3c6"/><path d="M-60-6q34 46 92 26" fill="none" stroke="#8a430f" stroke-opacity=".55" stroke-width="8" stroke-linecap="round"/><ellipse cx="-44" cy="-32" rx="44" ry="15" fill="#fff" opacity=".28"/></g>`;
const grade = (x, y, w) => `<rect x="${x}" y="${y}" width="${w}" height="6" fill="#d9b58b" opacity=".8"/>${Array.from({ length: 15 }, (_, i) => `<rect x="${x + 14 + i * (w - 32) / 14}" y="${y}" width="5" height="16" fill="#d9b58b" opacity=".55"/>`).join('')}`;
const eletrico = `<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="760" viewBox="0 0 1000 760">${defs}
<ellipse cx="500" cy="706" rx="450" ry="26" fill="url(#chao)"/><rect x="120" y="672" width="76" height="32" rx="8" fill="#222"/><rect x="804" y="672" width="76" height="32" rx="8" fill="#222"/>
<rect x="60" y="70" width="880" height="612" rx="34" fill="url(#inox)"/><rect x="60" y="70" width="880" height="612" rx="34" fill="none" stroke="#83888a" stroke-width="3"/>
<rect x="92" y="104" width="636" height="544" rx="22" fill="url(#preto)"/><rect x="132" y="196" width="556" height="404" rx="16" fill="url(#luz)"/>
<rect x="156" y="226" width="508" height="9" rx="4" fill="#ffe2a0"/><rect x="156" y="562" width="508" height="9" rx="4" fill="#ffcf78"/>${grade(144, 482, 532)}${frango(402, 404, 1.16)}
<rect x="132" y="196" width="556" height="404" rx="16" fill="url(#vidro)"/><rect x="150" y="138" width="520" height="26" rx="13" fill="url(#cabo)"/>
<rect x="752" y="104" width="160" height="544" rx="18" fill="url(#preto)"/>${botao(832, 200, 48, -40)}${botao(832, 366, 48, 35)}${botao(832, 532, 48, 120)}<circle cx="832" cy="616" r="8" fill="#ff5a36"/></svg>`;
const boca = x => `<rect x="${x - 62}" y="196" width="124" height="12" rx="5" fill="#1d1e20"/><rect x="${x - 46}" y="206" width="10" height="22" fill="#1d1e20"/><rect x="${x + 36}" y="206" width="10" height="22" fill="#1d1e20"/><rect x="${x - 26}" y="212" width="52" height="16" rx="5" fill="#55585a"/>`;
const gas = `<svg xmlns="http://www.w3.org/2000/svg" width="800" height="1000" viewBox="0 0 800 1000">${defs}
<ellipse cx="400" cy="956" rx="340" ry="24" fill="url(#chao)"/><rect x="130" y="916" width="50" height="38" rx="6" fill="#333"/><rect x="620" y="916" width="50" height="38" rx="6" fill="#333"/>
<rect x="90" y="226" width="620" height="700" rx="22" fill="url(#branco)" stroke="#b6b9bb" stroke-width="3"/><rect x="78" y="222" width="644" height="34" rx="10" fill="url(#inox)"/>${boca(230)}${boca(570)}
<rect x="90" y="256" width="620" height="112" fill="url(#preto)"/>${[170, 285, 400, 515, 630].map((x, i) => botao(x, 312, 32, [0, 0, 0, 0, 60][i])).join('')}
<rect x="118" y="392" width="564" height="440" rx="20" fill="url(#preto)"/><rect x="164" y="476" width="472" height="306" rx="14" fill="url(#luz)"/>${grade(176, 690, 448)}${frango(396, 620, 1)}
${Array.from({ length: 13 }, (_, i) => `<path d="M${200 + i * 33} 776q-12-20 0-38q12 18 0 38z" fill="#4aa8ff"/>`).join('')}<rect x="164" y="476" width="472" height="306" rx="14" fill="url(#vidro)"/>
<rect x="160" y="424" width="480" height="24" rx="12" fill="url(#cabo)"/><rect x="118" y="848" width="564" height="58" rx="12" fill="#e9eaea" stroke="#c3c6c8" stroke-width="2"/></svg>`;
(async () => {
  const b = await chromium.launch(), p = await b.newPage();
  for (const [n, svg, w, h] of [['forno-eletrico', eletrico, 1000, 760], ['forno-gas', gas, 800, 1000]]) {
    await p.setViewportSize({ width: w, height: h });
    await p.setContent(`<style>body{margin:0}svg{display:block}</style>${svg}`);
    const png = path.join(__dirname, 'fotos', n + '.png');
    await p.screenshot({ path: png, omitBackground: true });
    execFileSync('python3', ['-c', `import os
from PIL import Image
i=Image.open(${JSON.stringify(png)});i.save(${JSON.stringify(png.replace('.png', '.webp'))},quality=88)
i.thumbnail((240,240));i.save(${JSON.stringify(path.join(__dirname, '..', 'vale_static', `guia-${n}-v1.webp`))},quality=86)
os.remove(${JSON.stringify(png)})`]);
  }
  await b.close();
})();
