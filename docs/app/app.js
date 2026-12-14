/* Tela da versão web: formulários, chamadas ao núcleo (trabalhador.js) e o que aparece na vista. Não exporta arquivos. */
const v = new URL(import.meta.url).search;
const { Vista } = await import('./desenho.js' + v);
const $ = (id) => document.getElementById(id);
const num = (x, d = 2) => (x == null ? '–' : x.toLocaleString('pt-BR', { minimumFractionDigits: d, maximumFractionDigits: d }));
const el = (tag, props = {}, ...filhos) => { const e = Object.assign(document.createElement(tag), props); e.append(...filhos); return e; };

let ini, cena, res, ver, sel = null;                   // início, modelo, última análise, última verificação, barra
const COMP = {                                         // sigla, nome, unidade, coluna em res.esforcos
  P: ['P', 'Força normal P', 'kN', 1], V2: ['V2', 'Cortante V2', 'kN', 2], V3: ['V3', 'Cortante V3', 'kN', 3],
  T: ['T', 'Torção T', 'kN·m', 4], M2: ['M2', 'Momento M2', 'kN·m', 5], M3: ['M3', 'Momento M3', 'kN·m', 6],
};
const FAIXAS = [[0.5, '--r1', 'até 0,50'], [0.7, '--r2', '0,50 a 0,70'], [0.9, '--r3', '0,70 a 0,90'], [1, '--r4', '0,90 a 1,00'], [Infinity, '--r5', 'acima de 1,00']];
const corRazao = (r) => FAIXAS.find(([m]) => r <= m)[1];

/* ---- núcleo ---- */
const trab = new Worker('trabalhador.js' + v, { type: 'module' });
const espera = new Map();
let seq = 0;
trab.onmessage = ({ data }) => {
  if (data.passo) { $('carga-txt').textContent = data.passo; return; }
  const p = espera.get(data.id);
  espera.delete(data.id);
  if (data.ok) p.sim(data.r); else p.nao(new Error(data.erro));
};
trab.onerror = () => { $('carga-txt').textContent = 'Não foi possível carregar o Python. Confira a internet e recarregue a página.'; };
const chamar = (f, ...args) => new Promise((sim, nao) => { espera.set(++seq, { sim, nao }); trab.postMessage({ id: seq, f, args }); });

function estado(txt, erro = false) { $('estado').textContent = txt; $('estado').classList.toggle('erro', erro); }

let ocupado = false;
async function fazer(txt, acao) {
  if (ocupado) return;
  ocupado = true;
  const botoes = document.querySelectorAll('button.cheio, #trocar, #arquivo');
  botoes.forEach((b) => { b.disabled = true; });
  estado(txt);
  try { await acao(); } catch (e) { estado(e.message, true); } finally {
    ocupado = false;
    botoes.forEach((b) => { b.disabled = false; });
  }
}

/* ---- formulários ---- */
function opcoes(s, lista, valor) {
  s.replaceChildren(...lista.map(([k, t]) => el('option', { value: k, textContent: t })));
  if (valor != null) s.value = valor;
}

const modeloEscolhido = () => ini.modelos.find((x) => x.chave === $('modelo').value);

function montarParams() {
  const m = modeloEscolhido();
  $('descricao').textContent = m.descricao;
  $('params').replaceChildren(...m.params.map((p) => {
    const id = 'p-' + p.chave, rot = p.rotulo + (p.unidade ? ` (${p.unidade})` : '');
    if (p.tipo === 'bool') return el('label', { className: 'marcar largo' }, el('input', { type: 'checkbox', id, checked: p.padrao }), rot);
    if (p.tipo === 'multi') {                          // casos de sobrecarga: marca um ou vários
      return el('fieldset', { id, className: 'multi largo' }, el('legend', { textContent: rot }),
        ...p.opcoes.map((o) => el('label', { className: 'marcar' },
          el('input', { type: 'checkbox', value: o, checked: p.padrao.includes(o) }), o)));
    }
    let c;
    if (p.tipo === 'escolha') {
      c = el('select', { id });
      opcoes(c, p.opcoes.map((o) => [o, o]), p.padrao);
    } else if (p.tipo === 'perfil') {
      c = el('input', { id, value: p.padrao, autocomplete: 'off' });
      c.setAttribute('list', 'perfis');
    } else {
      c = el('input', { id, type: 'number', min: p.minimo, max: p.maximo, step: p.tipo === 'int' ? 1 : 'any', value: p.padrao, required: true });
    }
    return el('div', { className: p.tipo === 'escolha' ? 'largo' : '' }, el('label', { htmlFor: id, textContent: rot }), c);
  }));
  const norma = $('p-norma');                          // q e P manuais só valem com a opção "Manual" marcada
  const marcados = (c) => (c.tagName === 'FIELDSET' ? [...c.querySelectorAll('input:checked')].map((x) => x.value) : [c.value]);
  const manual = () => ['q', 'P'].forEach((k) => { const c = $('p-' + k); if (c) c.disabled = !!norma && !marcados(norma).includes(ini.manual); });
  if (norma) norma.onchange = manual;
  manual();
}

function valores() {
  const m = modeloEscolhido(), o = {};
  const nome = new Map(ini.perfis.map((p) => [p.toUpperCase(), p]));
  for (const p of m.params) {
    const c = $('p-' + p.chave);
    if (p.tipo === 'bool') o[p.chave] = c.checked;
    else if (p.tipo === 'int') o[p.chave] = parseInt(c.value, 10);
    else if (p.tipo === 'float') o[p.chave] = parseFloat(c.value);
    else if (p.tipo === 'perfil') o[p.chave] = nome.get(c.value.trim().toUpperCase()) || c.value.trim();
    else if (p.tipo === 'multi') o[p.chave] = [...c.querySelectorAll('input:checked')].map((x) => x.value);
    else o[p.chave] = c.value;
  }
  return [m.chave, JSON.stringify(o)];
}

function formula() {
  const c = cena.combos.find((x) => x.nome === $('combo').value);
  $('formula').textContent = c ? c.formula : '';
}

function norma() {
  const n = ini.normas[$('norma').value];
  opcoes($('metodo'), n.metodos.map((m) => [m, m]));
  $('nota-norma').textContent = n.nota;
}

/* ---- modelo ---- */
function usar(c, manterVista = false) {
  cena = c;
  res = ver = null;
  const combo = $('combo').value;
  opcoes($('combo'), c.combos.map((x) => [x.nome, x.nome]));
  if (c.combos.some((x) => x.nome === combo)) $('combo').value = combo;
  formula();
  if (!manterVista || !c.barras[sel]) sel = null;
  opcoes($('barra'), [['', 'escolha…'], ...Object.keys(c.barras).map((f) => [f, `${f} (${c.barras[f].secao})`])], sel || '');
  menuMostrar('modelo');
  if (!manterVista) { vista.enquadrar(Object.values(c.juntas)); vista.orientar('iso'); }
  tudo();
}

const resumo = (c) => `${Object.keys(c.juntas).length} nós, ${Object.keys(c.barras).length} barras` + (c.avisos.length ? `. Avisos: ${c.avisos.join('; ')}` : '');

function menuMostrar(valor) {
  const l = [['modelo', 'Modelo']];
  if (res && res.modos) l.push(['modos', 'Modos de flambagem']);
  if (res && res.desloc) l.push(['deformada', 'Deformada'], ...Object.entries(COMP).map(([k, c]) => [k, c[1]]));
  if (ver) l.push(['razao', 'Razão da norma']);
  opcoes($('mostrar'), l, l.some(([k]) => k === valor) ? valor : 'modelo');
}

/* ---- vista ---- */
const soma = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
const vista = new Vista($('tela'), (f) => { sel = f; $('barra').value = f ?? ''; tudo(); });
const eixo = (f) => [cena.juntas[cena.barras[f].i], cena.juntas[cena.barras[f].j]];

/* cada função devolve {L: linhas, F: faixas, T: textos, leg: [[cor, texto]]} */
function desenhoDeslocado(modos, esc) {
  const L = [], T = [], leg = [], modo = modos ? res.modos[+$('modo').value || 0] : null;
  const d = modos ? modo.desloc : res.desloc, mods = d.map((u) => Math.hypot(...u)), dmax = Math.max(...mods, 1e-12);
  const k = 0.1 * vista.raio / dmax * esc;
  for (const f of Object.keys(cena.barras)) L.push({ pontos: eixo(f), cor: '--fantasma', larg: 1.2, traco: [4, 4] });
  res.elementos.forEach(([a, b], e) => {
    const f = String(res.barra[e]);
    L.push({ pontos: [soma(res.pontos[a], d[a], k), soma(res.pontos[b], d[b], k)], cor: f === sel ? '--sel' : '--pos', larg: 3, barra: cena.barras[f] ? f : null });
  });
  if (modos) leg.push(['', `λ = ${num(modo.fator)}`], ['', 'Amplitude sem valor físico']);
  else {
    const n = mods.indexOf(Math.max(...mods));
    T.push({ p: soma(res.pontos[n], d[n], k), t: num(dmax) + ' mm' });
    leg.push(['', `Deslocamento máximo ${num(dmax)} mm`], ['', `Deformada ampliada ${num(k, k < 10 ? 1 : 0)}×`]);
  }
  return { L, F: [], T, leg };
}

function desenhoEsforco(modo, esc) {
  const L = [], F = [], T = [], [, nome, un, col] = COMP[modo], [plano, lado] = cena.plano[modo];
  const todos = Object.values(res.esforcos).flat().map((s) => s[col]);
  const hi = Math.max(...todos), lo = Math.min(...todos), m0 = Math.max(Math.abs(hi), Math.abs(lo)), vmax = m0 < 1e-6 ? 0 : m0;
  const k = vmax ? 0.14 * vista.raio / vmax * esc : 0, sinal = (x) => (x > 0 ? '--pos' : '--neg');
  for (const [f, est] of Object.entries(res.esforcos)) {
    const b = cena.barras[f], o = cena.juntas[b.i], w = plano === 2 ? b.e2 : b.e3;
    const base = (x) => soma(o, b.e1, x), ponta = (x, y) => soma(base(x), w, y * k * lado);
    L.push({ pontos: eixo(f), cor: f === sel ? '--sel' : '--barra', larg: 2, barra: f });
    if (!vmax) continue;
    for (let i = 1; i < est.length; i++) {
      const x0 = est[i - 1][0], x1 = est[i][0], a = est[i - 1][col], c = est[i][col];
      if (x1 - x0 < 1e-9) continue;
      if (a * c < 0) {                                  // troca de sinal: corta no zero
        const z = x0 + (x1 - x0) * a / (a - c);
        F.push({ pontos: [base(x0), ponta(x0, a), base(z)], cor: sinal(a) }, { pontos: [base(z), ponta(x1, c), base(x1)], cor: sinal(c) });
      } else if (a || c) F.push({ pontos: [base(x0), ponta(x0, a), ponta(x1, c), base(x1)], cor: sinal(a + c) });
    }
    const m = est.reduce((p, q) => (Math.abs(q[col]) > Math.abs(p[col]) ? q : p));
    if (Math.abs(m[col]) > 0.05 * vmax) T.push({ p: ponta(m[0], m[col]), t: num(m[col], 1), v: Math.abs(m[col]) });
  }
  T.sort((a, b) => b.v - a.v);
  return { L, F, T, leg: [['', `${nome} (${un})`], ['--pos', `máx. ${num(hi)}`], ['--neg', `mín. ${num(lo)}`]] };
}

function desenhoBarras(comRazao) {
  const L = [], T = [];
  for (const f of Object.keys(cena.barras)) {
    const r = comRazao && ver.barras[f] ? ver.barras[f].razao : null;
    const cor = f === sel ? '--sel' : r != null ? corRazao(r) : comRazao ? '--fantasma' : '--barra';
    L.push({ pontos: eixo(f), cor, larg: f === sel ? 6 : 4, barra: f });
    if (r != null) { const [a, b] = eixo(f); T.push({ p: a.map((x, k) => (x + b[k]) / 2), t: num(r), v: r }); }
  }
  T.sort((a, b) => b.v - a.v);
  return { L, F: [], T, leg: comRazao ? [['', 'Razão de utilização'], ...FAIXAS.map(([, c, t]) => [c, t])] : [] };
}

function desenhar() {
  const modo = $('mostrar').value, esc = +$('escala').value;
  $('c-modo').hidden = modo !== 'modos';
  $('c-escala').hidden = modo === 'modelo' || modo === 'razao';
  const d = modo === 'deformada' || modo === 'modos' ? desenhoDeslocado(modo === 'modos', esc) : COMP[modo] ? desenhoEsforco(modo, esc) : desenhoBarras(modo === 'razao');
  vista.linhas = d.L;
  vista.faixas = d.F;
  vista.textos = d.T;
  vista.nos = modo === 'modelo' ? Object.values(cena.juntas) : [];
  vista.apoios = Object.entries(cena.apoios).filter(([, r]) => r[2]).map(([j, r]) => ({ p: cena.juntas[j], engaste: r[3] && r[4] && r[5] }));
  $('legenda').hidden = !d.leg.length;
  $('legenda').replaceChildren(...d.leg.map(([c, t]) => {
    const linha = el('div');
    if (c) { const i = el('i'); i.style.background = `var(${c})`; linha.append(i); }
    linha.append(t);
    return linha;
  }));
  vista.desenhar();
}

/* ---- tabelas ---- */
function tabela(titulo, cab, linhas) {
  const d = el('div', { className: 'rolagem', tabIndex: 0 });
  d.setAttribute('role', 'region');
  d.setAttribute('aria-label', titulo);
  d.append(el('table', {}, el('caption', { textContent: titulo }),
    el('thead', {}, el('tr', {}, ...cab.map((c) => el('th', { scope: 'col', textContent: c })))),
    el('tbody', {}, ...linhas.map((l) => el('tr', {}, ...l.map((x) => el('td', { textContent: x })))))));
  return d;
}
const paragrafo = (t, classe = '') => el('p', { className: classe, textContent: t });

function infoBarra() {
  const c = $('info-barra');
  if (!sel) { $('perfil').value = ''; c.replaceChildren(paragrafo('Nenhuma barra escolhida.', 'nota')); return; }
  const b = cena.barras[sel], r = ver && ver.barras[sel];
  $('perfil').value = b.secao;
  const out = [paragrafo(`Barra ${sel}: ${b.secao}, comprimento ${num(b.L / 1000)} m, nós ${b.i} e ${b.j}.`)];
  if (r) out.push(paragrafo(`${ver.norma} ${ver.metodo}: razão ${num(r.razao, 3)} (${r.eq}), combinação ${r.combo}, a ${num(r.estacao / 1000)} m do início.`));
  if (res && res.esforcos) {
    out.push(tabela(`Esforços da barra ${sel}, ${res.combo}, ${ini.analises[res.analise]}`, ['x (m)', ...Object.values(COMP).map((k) => `${k[0]} (${k[2]})`)],
      res.esforcos[sel].map((s) => [num(s[0] / 1000), ...s.slice(1).map((x) => num(x))])));
  }
  c.replaceChildren(...out);
}

function tabelas() {
  const t = [];
  if (ver) {
    const l = Object.entries(ver.barras).sort((a, b) => b[1].razao - a[1].razao);
    for (const a of ver.avisos) t.push(paragrafo(a, 'nota'));
    t.push(tabela(`Verificação ${ver.norma}, ${ver.metodo}, ${ver.analise}`, ['Barra', 'Perfil', 'L (m)', 'Razão', 'Situação', 'Equação', 'Combinação'],
      l.map(([f, r]) => [f, r.secao, num(r.L / 1000), num(r.razao, 3), r.razao <= 1 ? 'passa' : 'não passa', r.eq, r.combo])));
    t.push(paragrafo('Combinações usadas: ' + ver.combos.map((c) => `${c.nome} = ${c.formula}`).join('; '), 'nota'));
  }
  if (res && res.modos) t.push(tabela(`Flambagem elástica, ${res.combo}`, ['Modo', 'Fator de carga λ'], res.modos.map((m, k) => [String(k + 1), num(m.fator, 3)])));
  if (res && res.reacoes) {
    const C = ['F1', 'F2', 'F3', 'M1', 'M2', 'M3'], U = ['U1', 'U2', 'U3'];
    const tot = C.slice(0, 3).map((k) => num(res.reacoes.reduce((s, r) => s + r[k], 0)));
    t.push(tabela(`Reações, ${res.combo}`, ['Nó', ...C.map((k) => `${k} (${k[0] === 'F' ? 'kN' : 'kN·m'})`)],
      [...res.reacoes.map((r) => [String(r.Joint), ...C.map((k) => num(r[k]))]), ['Soma', ...tot, '–', '–', '–']]));
    t.push(tabela(`Deslocamentos dos nós, ${res.combo}`, ['Nó', ...U.map((k) => `${k} (mm)`)], res.juntas.map((r) => [String(r.Joint), ...U.map((k) => num(r[k], 3))])));
  }
  if (!t.length) t.push(paragrafo('Rode uma análise para ver reações e deslocamentos.', 'nota'));
  $('tabelas').replaceChildren(...t);
}

function tudo() { desenhar(); infoBarra(); tabelas(); arvore(); }

/* ---- comandos ---- */
$('modelo').onchange = montarParams;
$('combo').onchange = formula;
$('norma').onchange = norma;
$('mostrar').onchange = desenhar;
$('modo').onchange = desenhar;
$('escala').oninput = desenhar;
$('barra').onchange = () => { sel = $('barra').value || null; tudo(); };
document.querySelectorAll('[data-vista]').forEach((b) => { b.onclick = () => vista.orientar(b.dataset.vista); });

$('f-modelo').onsubmit = (e) => {
  e.preventDefault();
  fazer('Criando o modelo…', async () => {
    usar(await chamar('gerar', ...valores()));
    titulo(modeloEscolhido().nome);
    estado('Modelo criado: ' + resumo(cena));
    fecharPm();
  });
};
$('arquivo').onchange = () => {
  const a = $('arquivo').files[0];
  if (!a) return;
  fazer('Lendo o arquivo…', async () => {
    try {
      usar(await chamar('abrir', a.name, new Uint8Array(await a.arrayBuffer())));
      titulo(a.name);
      estado(`${a.name}: ${resumo(cena)}`);
    } finally { $('arquivo').value = ''; }
  });
};

async function analisar() {
  const r = await chamar('analisar', $('combo').value, $('analise').value), antes = $('mostrar').value;
  res = r;
  if (r.modos) opcoes($('modo'), r.modos.map((m, k) => [k, `${k + 1} (λ = ${num(m.fator)})`]), 0);
  menuMostrar(r.modos ? 'modos' : COMP[antes] ? antes : 'deformada');
  tudo();
  let t = `${ini.analises[r.analise]}, ${r.combo}: pronta`;
  if (r.modos) t += `, λ1 = ${num(r.modos[0].fator)}` + (r.modos[0].fator <= 1 ? ' (a carga passa da crítica)' : '');
  estado(t + '.' + (r.avisos.length ? ` ${r.avisos.join('; ')}` : ''));
}
$('f-analise').onsubmit = (e) => { e.preventDefault(); fazer('Calculando…', analisar); };

$('f-norma').onsubmit = (e) => {
  e.preventDefault();
  fazer('Verificando as barras…', async () => {
    ver = await chamar('verificar', $('norma').value, $('metodo').value, $('ordem').value);
    menuMostrar('razao');
    tudo();
    const l = Object.entries(ver.barras).sort((a, b) => b[1].razao - a[1].razao), mal = l.filter(([, r]) => r.razao > 1).length;
    estado(l.length ? `Maior razão ${num(l[0][1].razao, 3)} na barra ${l[0][0]}. ` + (mal ? `${mal} barra(s) acima de 1,00.` : 'Todas as barras passam.')
      : 'Nenhuma barra com forma coberta pela norma.');
  });
};

$('trocar').onclick = () => fazer('Trocando o perfil…', async () => {
  if (!sel) throw new Error('Escolha uma barra primeiro.');
  const s = cena.barras[sel].secao;
  const fs = $('iguais').checked ? Object.keys(cena.barras).filter((f) => cena.barras[f].secao === s) : [sel];
  usar(await chamar('trocar_perfil', JSON.stringify(fs), $('perfil').value), true);
  estado(`${fs.length} barra(s) com ${cena.barras[sel].secao}. Rode a análise de novo.`);
});

/* ---- tela como a do programa: CommandManager, painel da esquerda (Exibição / Árvore / PropertyManager), vista ---- */
const titulo = (nome) => { $('titulo-doc').textContent = `${nome} — OpenFriM Web`; };
const NOME_VISTA = { iso: '*Isométrica', frente: '*Frente', direita: '*Lado', cima: '*Cima' };
document.querySelectorAll('[data-vista]').forEach((b) => b.addEventListener('click', () => { $('nome-vista').textContent = NOME_VISTA[b.dataset.vista]; }));
document.querySelectorAll('[data-acao=enquadrar]').forEach((b) => {
  b.onclick = () => { if (!cena) return; vista.enquadrar(Object.values(cena.juntas)); vista.orientar('iso'); $('nome-vista').textContent = NOME_VISTA.iso; };
});

function aba(k) {                                       // abas numeradas do CommandManager
  document.querySelectorAll('.cm-botoes').forEach((d) => { d.hidden = d.dataset.aba !== k; });
  document.querySelectorAll('.cm-abas [data-aba]').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.aba === k)));
}
document.querySelectorAll('.cm-abas [data-aba]').forEach((b) => { b.onclick = () => aba(b.dataset.aba); });

let esqAtual = 'arvore';
function abaEsq(nome) {                                 // Exibição | Árvore do modelo
  esqAtual = nome;
  document.querySelectorAll('.pm').forEach((p) => { p.hidden = true; });
  document.querySelectorAll('.esq').forEach((p) => { p.hidden = p.dataset.esq !== nome; });
  document.querySelectorAll('.esq-abas [data-aba-esq]').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.abaEsq === nome)));
  document.querySelectorAll('.grande[data-pm]').forEach((b) => b.setAttribute('aria-pressed', 'false'));
}
document.querySelectorAll('[data-aba-esq]').forEach((b) => { b.onclick = () => abaEsq(b.dataset.abaEsq); });

function abrirPm(nome) {                                // comando: o PropertyManager ocupa o painel, com ✓ e ✗
  document.querySelectorAll('.esq').forEach((p) => { p.hidden = true; });
  document.querySelectorAll('.pm').forEach((p) => { p.hidden = p.dataset.pm !== nome; });
  document.querySelectorAll('.esq-abas [data-aba-esq]').forEach((b) => b.setAttribute('aria-selected', 'false'));
  document.querySelectorAll('.grande[data-pm]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.pm === nome)));
  const p = document.querySelector(`.pm[data-pm="${nome}"]`);
  p.querySelector('select, input:not([type=checkbox])')?.focus({ preventScroll: true });
}
function fecharPm() { abaEsq(esqAtual); }
document.querySelectorAll('[data-pm]:not(.pm)').forEach((b) => { b.onclick = () => abrirPm(b.dataset.pm); });
document.querySelectorAll('.pm .fechar').forEach((b) => { b.onclick = fecharPm; });
addEventListener('keydown', (e) => { if (e.key === 'Escape' && document.querySelector('.pm:not([hidden])')) fecharPm(); });

document.querySelectorAll('[data-mostrar]').forEach((b) => {
  b.onclick = () => {
    const quer = b.dataset.mostrar, s = $('mostrar');
    if (![...s.options].some((o) => o.value === quer)) {
      estado(quer === 'modos' ? 'Rode a análise de flambagem para ver os modos.' : quer === 'razao' ? 'Verifique as barras pela norma primeiro.' : 'Rode a análise primeiro.', true);
      return;
    }
    s.value = quer;
    desenhar();
  };
});
document.querySelectorAll('[data-painel=tabelas]').forEach((b) => { b.onclick = () => $('resultados').scrollIntoView({ behavior: 'smooth' }); });

/* árvore do modelo (FeatureManager): planos, origem, membros por perfil, fixações, combinações e resultados */
const abertos = new Set(['membros']);
function no(icone, texto, conta = '', clique = null, selecionado = false) {
  const d = el('span', { className: 'no' + (clique ? ' clica' : '') + (selecionado ? ' sel' : '') });
  if (icone) d.append(el('img', { src: `icones/${icone}.png`, alt: '' }));
  d.append(texto);
  if (conta) d.append(el('span', { className: 'conta', textContent: ' — ' + conta }));
  if (clique) { d.onclick = clique; d.tabIndex = 0; d.onkeydown = (e) => { if (e.key === 'Enter') clique(); }; }
  return d;
}
function ramo(chave, cabeca, filhos) {
  const det = el('details', { open: abertos.has(chave) });
  det.ontoggle = () => { if (det.open) abertos.add(chave); else abertos.delete(chave); };
  det.append(el('summary', {}, cabeca), el('ul', { role: 'group' }, ...filhos.map((f) => el('li', { role: 'treeitem' }, f))));
  return det;
}
function escolherBarra(f) { sel = f; $('barra').value = f; tudo(); }
function arvore() {
  if (!cena) return;
  const itens = [no('plano', 'Plano XY (Z = 0)'), no('plano', 'Plano XZ (Y = 0)'), no('plano', 'Plano YZ (X = 0)'), no('', 'Origem')];
  const porPerfil = {};
  for (const [f, b] of Object.entries(cena.barras)) (porPerfil[b.secao] ||= []).push(f);
  const nb = Object.keys(cena.barras).length;
  itens.push(ramo('membros', no('membro', 'Membros estruturais', `${nb} barra(s)`), Object.entries(porPerfil).map(([s, fs]) =>
    ramo('perfil:' + s, no('secao', s, `${fs.length} barra(s)`), fs.map((f) =>
      no('', `Barra ${f}`, `L = ${num(cena.barras[f].L / 1000)} m` + (ver && ver.barras[f] ? ` · razão ${num(ver.barras[f].razao)}` : ''),
        () => escolherBarra(f), f === sel))))));
  const apoios = Object.entries(cena.apoios).filter(([, r]) => r.some(Boolean));
  itens.push(ramo('fix', no('fixacao', 'Fixações', `${apoios.length}`), apoios.map(([j, r]) =>
    no('', `Nó ${j}`, r.every(Boolean) ? 'engaste' : r.slice(0, 3).every(Boolean) ? 'rótula' : 'apoio'))));
  itens.push(ramo('combos', no('combinacao', 'Combinações', `${cena.combos.length}`), cena.combos.map((c) =>
    no('', c.nome, c.formula, () => { $('combo').value = c.nome; formula(); abrirPm('analise'); }))));
  const r = [];
  if (res) r.push(no('rodar', ini.analises[res.analise], res.combo, () => { abrirPm('analise'); }));
  if (ver) {
    const l = Object.values(ver.barras).map((b) => b.razao);
    r.push(no('razao', `${ver.norma} ${ver.metodo}`, l.length ? `máx. ${num(Math.max(...l), 3)}` : '', () => { $('mostrar').value = 'razao'; desenhar(); }));
  }
  if (r.length) itens.push(ramo('res', no('tabela', 'Resultados'), r));
  $('arvore').replaceChildren(...itens.map((x) => el('li', { role: 'treeitem' }, x)));
}

/* ---- início: um pórtico já calculado, para a tela não abrir vazia ---- */
fazer('', async () => {
  try {
    ini = await chamar('inicio');
    opcoes($('modelo'), ini.modelos.map((m) => [m.chave, m.nome]), 'portico');
    opcoes($('analise'), Object.entries(ini.analises));
    opcoes($('norma'), Object.entries(ini.normas).map(([k, n]) => [k, n.titulo]));
    $('perfis').replaceChildren(...ini.perfis.map((p) => el('option', { value: p })));
    norma();
    montarParams();
    usar(await chamar('gerar', ...valores()));
    titulo(modeloEscolhido().nome);
    await analisar();
    $('carga').hidden = true;
    document.documentElement.dataset.pronto = '1';
  } catch (e) {
    $('carga-txt').textContent = 'Não foi possível abrir: ' + e.message;
    throw e;
  }
});
