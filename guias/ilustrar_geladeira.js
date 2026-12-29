// Desenha as geladeiras antigas do guia (não temos foto livre delas): node guias/ilustrar_geladeira.js → guias/fotos/*.png
const { chromium } = require('playwright'), path = require('path');
const puxador = (x, y, h) => `<rect x="${x + 5}" y="${y + 6}" width="22" height="${h}" rx="11" fill="#5b4f36" opacity=".28"/><rect x="${x}" y="${y}" width="22" height="${h}" rx="11" fill="url(#cromo)"/><rect x="${x - 3}" y="${y}" width="28" height="20" rx="6" fill="#8b8778"/><rect x="${x - 3}" y="${y + h - 20}" width="28" height="20" rx="6" fill="#8b8778"/>`;
const porta = (y, h) => `<rect x="150" y="${y}" width="500" height="${h}" rx="34" fill="url(#esmalte)"/><rect x="150" y="${y}" width="500" height="${h}" rx="34" fill="url(#lado)"/><rect x="164" y="${y + 12}" width="472" height="${h - 24}" rx="26" fill="none" stroke="#fff" stroke-opacity=".5" stroke-width="4"/>`;
const ferrugem = (x, y, s) => `<g transform="translate(${x} ${y}) scale(${s})" filter="url(#mancha)"><path d="M0 0q30-26 66-14t58 2q18 20-8 30t-60 10T0 0z" fill="#9a4f1e" opacity=".75"/><path d="M22 6q24-14 52-4t-10 18-42-14z" fill="#6d3210" opacity=".7"/></g>`;
const ima = (x, y, c, g) => `<g transform="translate(${x} ${y}) rotate(${g})"><rect x="3" y="5" width="58" height="58" rx="8" fill="#000" opacity=".18"/><rect width="58" height="58" rx="8" fill="${c}"/></g>`;
const papel = (x, y) => `<g transform="translate(${x} ${y}) rotate(-5)"><rect x="4" y="7" width="130" height="160" fill="#000" opacity=".15"/><rect width="130" height="160" fill="#fffdf4"/>${[0, 1, 2, 3, 4].map(i => `<rect x="16" y="${38 + i * 22}" width="${[96, 80, 98, 62, 88][i]}" height="5" rx="2" fill="#a9a493"/>`).join('')}<circle cx="65" cy="12" r="13" fill="#d7261e"/></g>`;
const svg = duas => `<svg xmlns="http://www.w3.org/2000/svg" width="800" height="1200" viewBox="0 0 800 1200"><defs>
<linearGradient id="esmalte" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f1e6c4"/><stop offset="1" stop-color="#dccb9c"/></linearGradient>
<linearGradient id="lado"><stop offset="0" stop-color="#6b5a30" stop-opacity=".38"/><stop offset=".1" stop-color="#fff" stop-opacity=".32"/><stop offset=".3" stop-color="#fff" stop-opacity="0"/><stop offset=".82" stop-color="#6b5a30" stop-opacity="0"/><stop offset="1" stop-color="#6b5a30" stop-opacity=".45"/></linearGradient>
<linearGradient id="cromo"><stop offset="0" stop-color="#8d897c"/><stop offset=".35" stop-color="#fbfaf5"/><stop offset=".6" stop-color="#bdb9ab"/><stop offset="1" stop-color="#77736a"/></linearGradient>
<radialGradient id="chao"><stop offset="0" stop-color="#000" stop-opacity=".3"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
<filter id="mancha" x="-20%" y="-60%" width="140%" height="220%"><feTurbulence type="fractalNoise" baseFrequency=".05" numOctaves="3" seed="4"/><feDisplacementMap in="SourceGraphic" scale="26"/></filter></defs>
<ellipse cx="400" cy="1150" rx="330" ry="26" fill="url(#chao)"/><rect x="190" y="1110" width="54" height="36" rx="6" fill="#3d3a33"/><rect x="556" y="1110" width="54" height="36" rx="6" fill="#3d3a33"/>
<rect x="142" y="${duas ? 60 : 180}" width="516" height="${duas ? 1066 : 946}" rx="40" fill="#8f8058"/>
${duas ? `${porta(66, 330)}${porta(406, 700)}${puxador(196, 190, 170)}${puxador(196, 450, 230)}<rect x="470" y="112" width="130" height="30" rx="6" fill="url(#cromo)"/>${papel(400, 520)}${ima(330, 230, '#1f6f8b', 8)}${ima(430, 270, '#e0a11b', -10)}${ferrugem(480, 1062, 1.1)}${ferrugem(176, 1076, .8)}${ferrugem(560, 372, .6)}`
    : `${porta(186, 920)}${puxador(196, 420, 260)}<rect x="450" y="236" width="150" height="34" rx="6" fill="url(#cromo)"/>${ima(420, 430, '#2f7d4f', -7)}${ima(510, 480, '#d7261e', 9)}${ferrugem(500, 1066, .9)}`}
</svg>`;
(async () => {
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 800, height: 1200 } });
  for (const [n, d] of [['duplex-velha', true], ['1-porta-velha', false]]) {
    await p.setContent(`<style>body{margin:0}</style>${svg(d)}`);
    await p.screenshot({ path: path.join(__dirname, 'fotos', n + '.png'), omitBackground: true });
  }
  await b.close();
})();
