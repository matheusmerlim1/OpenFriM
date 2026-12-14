/* Teste da versão web no Chrome de verdade, com o Pyodide da internet.
   uso: node testes/tela_web.mjs [pasta para as fotos] [--url=https://…/app/]  (sem --url serve a pasta docs/) */
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const DOCS = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'docs');
const fotos = process.argv.slice(2).find((a) => !a.startsWith('--'));
let url = process.argv.find((a) => a.startsWith('--url='))?.slice(6);
const TIPOS = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.zip': 'application/zip' };
const srv = http.createServer((q, r) => {
  let p = path.join(DOCS, decodeURIComponent(new URL(q.url, 'http://x').pathname));
  if (p.endsWith(path.sep)) p += 'index.html';
  if (!p.startsWith(DOCS) || !fs.existsSync(p)) { r.writeHead(404).end(); return; }
  r.writeHead(200, { 'Content-Type': TIPOS[path.extname(p)] || 'application/octet-stream' }).end(fs.readFileSync(p));
});
await new Promise((ok) => { srv.listen(0, '127.0.0.1', ok); });
url ||= `http://127.0.0.1:${srv.address().port}/app/`;

const CHROME = ['C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe', '/usr/bin/google-chrome', 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe'].find((p) => fs.existsSync(p));
const perfil = fs.mkdtempSync(path.join(os.tmpdir(), 'openfrim-web-'));
const porta = 9400 + Math.floor(Math.random() * 400);
const chrome = spawn(CHROME, ['--headless=new', '--disable-gpu', `--remote-debugging-port=${porta}`, `--user-data-dir=${perfil}`, '--window-size=1280,900', 'about:blank'], { stdio: 'ignore' });
const dormir = (ms) => new Promise((ok) => { setTimeout(ok, ms); });
let falhas = 0;
const confere = (nome, ok, extra = '') => { if (!ok) falhas++; console.log(`${ok ? 'ok   ' : 'FALHA'} ${nome}${extra ? ': ' + extra : ''}`); };

try {
  let pag;
  for (let i = 0; i < 60 && !pag; i++) { await dormir(250); try { pag = (await (await fetch(`http://127.0.0.1:${porta}/json/list`)).json()).find((t) => t.type === 'page'); } catch { /* abrindo */ } }
  const ws = new WebSocket(pag.webSocketDebuggerUrl);
  await new Promise((ok) => { ws.onopen = ok; });
  let n = 0;
  const esp = new Map(), erros = [];
  ws.onmessage = ({ data }) => {
    const m = JSON.parse(data);
    if (m.id) { esp.get(m.id)?.(m); esp.delete(m.id); }
    if (m.method === 'Runtime.exceptionThrown') erros.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
  };
  const cdp = (method, params = {}) => new Promise((ok) => { esp.set(++n, ok); ws.send(JSON.stringify({ id: n, method, params })); });
  const js = async (e) => {
    const r = (await cdp('Runtime.evaluate', { expression: e, awaitPromise: true, returnByValue: true })).result;
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result.value;
  };
  const tela = (w, h, movel = false) => cdp('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: movel });
  const foto = async (nome) => {
    if (!fotos) return;
    fs.mkdirSync(fotos, { recursive: true });
    fs.writeFileSync(path.join(fotos, nome + '.png'), Buffer.from((await cdp('Page.captureScreenshot')).result.data, 'base64'));
  };
  /* envia um formulário (ou clica) e espera terminar */
  const rodar = async (acao, limite = 240) => {
    await js(acao);
    const t = Date.now();
    while (await js("document.querySelector('#f-norma button').disabled")) { if (Date.now() - t > limite * 1000) throw new Error('tempo esgotado: ' + acao); await dormir(100); }
    return { txt: await js("document.getElementById('estado').textContent"), erro: await js("document.getElementById('estado').classList.contains('erro')"), s: (Date.now() - t) / 1000 };
  };
  const por = (id, val) => `(()=>{const e=document.getElementById('${id}');e.value=${JSON.stringify(val)};e.dispatchEvent(new Event('change'))})();`;
  const enviar = (f) => `document.getElementById('${f}').requestSubmit();`;

  await cdp('Runtime.enable');
  await cdp('Page.enable');
  await tela(1280, 900);
  const t0 = Date.now();
  await cdp('Page.navigate', { url });
  while (!(await js("document.documentElement.dataset.pronto === '1'").catch(() => false))) {
    if (Date.now() - t0 > 180000) throw new Error('não abriu: ' + await js("document.getElementById('carga-txt').textContent"));
    await dormir(300);
  }
  confere('abre com o pórtico calculado', /pronta/.test(await js("document.getElementById('estado').textContent")), `${((Date.now() - t0) / 1000).toFixed(1)} s`);
  await foto('1-deformada');

  await js(por('mostrar', 'M3'));
  await foto('2-momento');
  confere('diagrama de momento com legenda', /Momento M3/.test(await js("document.getElementById('legenda').textContent")));

  for (const a of ['2a', 'flamb']) {
    const r = await rodar(por('analise', a) + enviar('f-analise'));
    confere('análise ' + a, !r.erro, `${r.txt} ${r.s.toFixed(1)} s`);
  }
  await foto('3-flambagem');

  for (const nm of await js("[...document.getElementById('norma').options].map(o=>o.value)")) {
    const r = await rodar(por('norma', nm) + enviar('f-norma'));
    confere('norma ' + nm, !r.erro && /Maior razão/.test(r.txt), r.txt);
  }
  await rodar(por('norma', 'AISC 360-16') + enviar('f-norma'));
  await foto('4-razao');

  /* tela como a do programa: árvore do modelo, abas do CommandManager e PropertyManager com ✓ e ✗ */
  confere('árvore do modelo', /Membros estruturais/.test(await js("document.getElementById('arvore').textContent")));
  await js(`document.querySelector('.cm-abas [data-aba="3"]').click(); document.querySelector('.grande[data-pm=norma]').click();`);
  confere('comando abre o painel com ✓ e ✗', await js(`!document.getElementById('f-norma').hidden && !document.querySelector('.cm-botoes[data-aba="3"]').hidden && document.querySelector('[data-esq=arvore]').hidden`));
  await foto('4b-painel-norma');
  await js("document.querySelector('#f-norma .fechar').click()");
  confere('✗ volta para a árvore', await js("document.getElementById('f-norma').hidden && !document.querySelector('[data-esq=arvore]').hidden"));
  await js(`document.querySelector('.cm-abas [data-aba="1"]').click();`);

  const c = await js("(()=>{const r=document.getElementById('tela').getBoundingClientRect();return [r.left,r.top,r.width,r.height]})()");
  let pegou = '';
  for (let k = 1; k < 40 && !pegou; k++) {                // varre a tela até acertar uma barra
    const x = c[0] + c[2] * (0.25 + 0.0125 * k), y = c[1] + c[3] / 2;
    for (const type of ['mousePressed', 'mouseReleased']) await cdp('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1 });
    pegou = await js("document.getElementById('barra').value");
  }
  confere('clique escolhe a barra', !!pegou, 'barra ' + pegou);
  const tr = await rodar(por('barra', '1') + "document.getElementById('perfil').value='w410x60';document.getElementById('trocar').click();");
  confere('troca de perfil', !tr.erro && /W410X60/.test(tr.txt), tr.txt);

  for (const m of await js("[...document.getElementById('modelo').options].map(o=>o.value)")) {
    const a = await rodar(por('modelo', m) + enviar('f-modelo'));
    const b = await rodar(por('analise', '1a') + enviar('f-analise'));
    const d = await rodar(enviar('f-norma'));
    const e = await rodar(por('analise', '2a') + enviar('f-analise'));
    const instavel = ['galpao', 'piperack'].includes(m);
    confere('modelo ' + m, !a.erro && !b.erro && !d.erro && e.erro === instavel && (!instavel || /crítica/.test(e.txt)), `1ª ${b.s.toFixed(1)} s, norma ${d.s.toFixed(1)} s, 2ª ${e.s.toFixed(1)} s. ${d.txt}`);
    if (m === 'galpao') await foto('5-galpao');
  }
  const inv = await rodar(por('modelo', 'portico') + "document.getElementById('p-pilar').value='XPTO';" + enviar('f-modelo'));
  confere('perfil inválido avisa', inv.erro && /catálogo/.test(inv.txt), inv.txt);

  confere('não há download de arquivo', !(await js("document.querySelectorAll('a[download]').length")));
  await js(por('modelo', 'trelica'));
  await rodar(enviar('f-modelo'));
  await tela(390, 844, true);
  await dormir(300);
  confere('celular sem rolagem lateral', await js('document.documentElement.scrollWidth <= innerWidth'));
  await foto('6-celular');
  confere('sem erro de JavaScript', !erros.length, erros.join(' | '));
} catch (e) {
  confere('execução', false, e.message);
} finally {
  chrome.kill();
  srv.close();
  await dormir(500);
  try { fs.rmSync(perfil, { recursive: true, force: true }); } catch { /* o Chrome ainda segura */ }
}
console.log(falhas ? `${falhas} falha(s)` : 'tudo certo');
process.exit(falhas ? 1 : 0);
