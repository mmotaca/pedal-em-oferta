// Monta o carrossel e a imagem de compartilhar de um guia. Uso: node guias/carrossel.js guias/<guia>.json <pasta de saída>
// Saída: tiktok/foto-N.jpg (1080x1920), instagram/foto-N.jpg (1080x1350) e a imagem do guia em vale_static/ (1200x630).
// As fotos vêm de guias/fotos/ (workflow "Fotos do guia"). No TikTok, nada importante abaixo de y=1560.
const { chromium } = require('playwright'), fs = require('fs'), path = require('path');
const R = path.resolve(__dirname, '..'), g = JSON.parse(fs.readFileSync(process.argv[2])), out = path.resolve(process.argv[3]), c = g.carrossel;
const b64 = (f, m) => `data:${m};base64,${fs.readFileSync(path.join(R, f)).toString('base64')}`;
const foto = i => `<img src="${b64(`guias/fotos/${i}.webp`, 'image/webp')}">`;
const marca = `<div class="marca"><img src="${b64('fontes/logo-mark.png', 'image/png')}">Vale o Cupom</div>`;
const h = l => `<h1>${l.join('<br>')}</h1>`;
const css = `@font-face{font-family:A;src:url(${b64('fontes/Archivo.ttf', 'font/ttf')});font-weight:100 900;font-stretch:62% 125%}
*{box-sizing:border-box;margin:0}body{font-family:A;background:#ffd21f;color:#111;width:1080px;overflow:hidden}
.s{width:1080px;height:var(--h);padding:var(--t) 60px var(--b);display:flex;flex-direction:column;align-items:flex-start;gap:36px}
.marca{display:flex;align-items:center;gap:14px;background:#111;color:#fff;border-radius:18px;padding:12px 28px 12px 16px;font-size:38px;font-weight:700;font-stretch:90%}.marca img{width:52px}
h1{font-size:var(--f);line-height:1.02;font-weight:700;font-stretch:80%;letter-spacing:-.01em;white-space:nowrap}
.et{background:#111;color:#fff;border-radius:18px;padding:14px 28px;font-size:56px;font-weight:700;font-stretch:85%}
p{font-size:44px;line-height:1.3;font-weight:500}.fs{display:flex;gap:28px;width:100%;flex:1;min-height:0}
.f{flex:1;background:#fff;border-radius:28px;display:flex;align-items:center;justify-content:center;padding:36px;min-width:0;min-height:0;width:100%}.f img{max-width:100%;max-height:100%;width:100%;height:100%;object-fit:contain}
.vl{font-size:176px;line-height:1;font-weight:700;font-stretch:72%;white-space:nowrap}.vl small{font-size:60px;font-stretch:85%;margin-left:20px}
.so{font-size:64px;font-weight:700;font-stretch:85%}
.bs{width:100%;background:#fffdf6;border-radius:28px;padding:44px;display:flex;flex-direction:column;gap:44px}.bs .n{display:flex;justify-content:space-between;font-size:46px;font-weight:600;font-stretch:88%;margin-bottom:14px}
.b{height:72px;border-radius:12px;background:rgba(17,17,17,.07);position:relative;overflow:hidden}.b i{position:absolute;left:0;top:0;bottom:0}.b .m{background:repeating-linear-gradient(135deg,#ec8f8a 0 10px,#fbe3e1 10px 22px)}.b .g{background:#d7261e}.b .k{background:#111}
.lg{font-size:36px;font-weight:500;display:flex;gap:36px}.lg span{display:flex;align-items:center;gap:12px}.lg i{width:40px;height:26px;border-radius:6px}.lg .m{background:repeating-linear-gradient(135deg,#ec8f8a 0 8px,#fbe3e1 8px 16px)}.lg .g{background:#d7261e}
.cp{width:100%;flex:1;min-height:0;background:#fffdf6;border-radius:28px;padding:36px;display:grid;grid-template-columns:340px 1fr;gap:36px;align-items:center}.cp .f{padding:0;height:100%}.cp b{display:block;font-size:76px;line-height:1.05;font-stretch:80%;margin:6px 0 14px}.cp p{font-size:38px}
.og{width:1200px;height:630px;display:grid;grid-template-columns:660px 1fr;gap:36px;padding:48px;align-items:stretch}.og .x{min-width:0;display:flex;flex-direction:column;align-items:flex-start;justify-content:space-between}.og h1{font-size:76px}.og .fs{flex-direction:column;gap:20px;height:534px}.og .f{padding:18px}`;
function slide(s) {
  const T = {
    capa: () => `${marca}<div class="fs">${(c.capa || c.fotos).map(i => `<div class="f">${foto(i)}</div>`).join('')}</div>${h(s.linhas)}<div class="et">${s.etiqueta}</div><p>${s.gancho}</p>`,
    valor: () => `${marca}<div class="f" style="flex:1">${foto(s.foto)}</div><div class="so">${s.sobre}</div><div class="vl">${s.valor}<small>${s.unidade}</small></div><p>${s.sub}</p>`,
    barras: () => {
      const m = Math.max(...s.itens.flatMap(i => [i[1], i[2]]));
      return `${marca}${h(s.linhas)}<div class="bs">${s.itens.map(([n, v, x, cor], k) => `<div><div class="n"><span>${n}</span><span>${s.un ? '' : 'R$ '}${String(v).replace('.', ',')}${x ? ` a ${x}` : ''}${s.un ? ' ' + s.un : ''}</span></div><div class="b"><i class="m" style="width:${x / m * 100}%"></i><i class="${cor || (x ? 'g' : 'k')}" style="width:${v / m * 100}%"></i></div></div>`).join('')}${s.legenda ? `<div class="lg"><span><i class="g"></i>${s.legenda[0]}</span><span><i class="m"></i>${s.legenda[1]}</span></div>` : ''}</div><p>${s.sub}</p>`;
    },
    compra: () => `${marca}${h(s.linhas)}${s.itens.map(i => `<div class="cp"><div class="f">${foto(i.foto)}</div><div><p>${i.t}</p><b>${i.r}</b><p>${i.s}</p></div></div>`).join('')}`,
    final: () => `${marca}<div style="flex:.6"></div>${h(s.linhas)}<p>${s.sub}</p><div class="et">${s.etiqueta}</div><div style="flex:1"></div><div class="so">${s.pergunta}</div>`,
  };
  return `<div class="s">${T[s.tipo]()}</div>`;
}
(async () => {
  const b = await chromium.launch(), p = await b.newPage();
  const foto_ = async (html, w, alt, arq, vars) => {
    await p.setViewportSize({ width: w, height: alt });
    await p.setContent(`<style>${css}body{${vars};width:${w}px}</style>${html}`);
    await p.evaluate(() => document.fonts.ready);
    await p.evaluate(() => document.querySelectorAll('h1').forEach(t => { const m = t.closest('.x')?.clientWidth || 960; let f = parseFloat(getComputedStyle(t).fontSize); while (t.scrollWidth > m && f > 40) t.style.fontSize = (f -= 2) + 'px'; }));
    const sobra = await p.evaluate(() => { const s = document.querySelector('.s'); return s ? Math.max(s.scrollHeight - s.clientHeight, s.scrollWidth - s.clientWidth) : 0; });
    if (sobra > 0) console.log('NÃO CABE', arq, sobra);
    fs.mkdirSync(path.dirname(arq), { recursive: true });
    await p.screenshot({ path: arq, type: 'jpeg', quality: 92 });
  };
  for (const [n, s] of c.slides.entries()) {
    await foto_(slide(s), 1080, 1920, `${out}/tiktok/foto-${n + 1}.jpg`, '--h:1920px;--t:150px;--b:360px;--f:150px');
    await foto_(slide(s), 1080, 1350, `${out}/instagram/foto-${n + 1}.jpg`, '--h:1350px;--t:56px;--b:64px;--f:116px');
  }
  await foto_(`<div class="og"><div class="x">${marca}${h(c.og.linhas)}<div class="et">${c.og.etiqueta}</div></div><div class="fs">${(c.capa || c.fotos).map(i => `<div class="f">${foto(i)}</div>`).join('')}</div></div>`, 1200, 630, path.join(R, 'vale_static', g.imagem), '--h:630px');
  fs.writeFileSync(`${out}/legenda.txt`, c.legenda + '\n'); fs.writeFileSync(`${out}/facebook.txt`, g.facebook + '\n');
  await b.close();
})();
