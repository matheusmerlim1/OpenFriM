/* Partes da tela iguais às do programa: árvore do modelo (FeatureManager), painel direito (Modelo com as tabelas
   Nós/Barras/Seções/Materiais/Cargas/Combinações, Barra selecionada, Resultados), painel Mensagens, menus e
   barra de cima (vistas 3D / Planta XY / Elevação XZ / Elevação YZ, Maximizar vista, Painel direito). */
export const el = (tag, props = {}, ...filhos) => { const e = Object.assign(document.createElement(tag), props); e.append(...filhos); return e; };
export const num = (x, d = 2) => (x == null ? '–' : x.toLocaleString('pt-BR', { minimumFractionDigits: d, maximumFractionDigits: d }));
const $ = (id) => document.getElementById(id);

export function tabela(titulo, cab, linhas) {
  const d = el('div', { className: 'rolagem', tabIndex: 0 });
  d.setAttribute('role', 'region');
  d.setAttribute('aria-label', titulo);
  d.append(el('table', {}, el('caption', { textContent: titulo }),
    el('thead', {}, el('tr', {}, ...cab.map((c) => el('th', { scope: 'col', textContent: c })))),
    el('tbody', {}, ...linhas.map((l) => el('tr', {}, ...l.map((x) => el('td', { textContent: x })))))));
  return d;
}
export const paragrafo = (t, classe = '') => el('p', { className: classe, textContent: t });

/* ---- árvore do modelo: mesmos ramos e textos da árvore do programa ---- */
const abertos = new Set(['membros', 'mat', 'fix', 'cargas', 'combos', 'res']);
function no(icone, texto, conta = '', clique = null, selecionado = false) {
  const d = el('span', { className: 'no' + (clique ? ' clica' : '') + (selecionado ? ' sel' : '') });
  if (icone && icone.startsWith('#')) { const q = el('i', { className: 'quadro' }); q.style.background = icone; d.append(q); } else if (icone) d.append(el('img', { src: `icones/${icone}.png`, alt: '' }));
  else d.append(el('i', { className: 'quadro vazio' }));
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

/* s = {cena, res, ver, sel, ini, escolherBarra(f), escolherCombo(nome), mostrar(valor), abrirPm(nome)} */
export function arvore(s) {
  const { cena, res, ver, sel } = s;
  if (!cena) return;
  const itens = [no('plano', 'Plano XY (Z = 0)'), no('plano', 'Plano XZ (Y = 0)'), no('plano', 'Plano YZ (X = 0)'), no('normal', 'Origem')];
  itens.push(ramo('membros', no('membro', `Membros estruturais — ${Object.keys(cena.barras).length} barra(s)`), cena.membros.map((m) =>
    ramo('membro:' + m.texto, no('membro', m.texto), m.barras.map((f) =>
      no(cena.barras[f].cor, `Barra ${f}`, `L = ${num(cena.barras[f].L / 1000)} m` + (ver && ver.barras[f] ? ` · razão ${num(ver.barras[f].razao)}` : ''),
        () => s.escolherBarra(f), f === sel))))));
  itens.push(ramo('mat', no('pasta', `Materiais — ${cena.materiais.length}`), cena.materiais.map((m) => no('material', m, '', () => s.abrirTabela('Materiais')))));
  itens.push(ramo('fix', no('pasta', `Acessórios de fixação — ${cena.fixacoes.length}`), cena.fixacoes.map(([j, t]) => no('fixacao', `${t} — nó ${j}`))));
  itens.push(ramo('cargas', no('pasta', `Cargas externas — ${cena.padroes.length} padrão(ões)`), cena.padroes.map((p) => no(p.cor, p.texto, '', () => s.abrirTabela('Cargas')))));
  itens.push(ramo('combos', no('pasta', `Combinações — ${cena.combos.length}`), cena.combos.map((c) =>
    no('combinacao', `${c.nome} = ${c.formula}`, '', () => s.escolherCombo(c.nome)))));
  const r = [];
  if (res) r.push(no('rodar', s.ini.analises[res.analise], res.combo, () => s.abrirPm('analise')));
  if (ver) {
    const l = Object.values(ver.barras).map((b) => b.razao);
    r.push(no('razao', `${ver.norma} ${ver.metodo}`, l.length ? `máx. ${num(Math.max(...l), 3)}` : '', () => s.mostrar('razao')));
  }
  if (r.length) itens.push(ramo('res', no('pasta', 'Resultados'), r));
  $('arvore').replaceChildren(...itens.map((x) => el('li', { role: 'treeitem' }, x)));
}

/* ---- painel direito, aba Modelo: uma sub-aba por tabela, como no programa ---- */
let sub = 'Nós';
export function tabelasModelo(s) {
  const { cena } = s;
  if (!cena) return;
  const apoio = Object.fromEntries(cena.fixacoes.map(([j, t]) => [String(j), t]));
  const T = {
    'Nós': () => tabela('Nós', ['Nó', 'X (mm)', 'Y (mm)', 'Z (mm)', 'Apoio'],
      Object.entries(cena.juntas).map(([j, p]) => [j, ...p.map((x) => String(+x.toFixed(1)).replace('.', ',')), apoio[j] || 'Livre'])),
    Barras: () => tabela('Barras', ['Barra', 'Nó I', 'Nó J', 'Seção', 'L (m)'],
      Object.entries(cena.barras).map(([f, b]) => [f, String(b.i), String(b.j), b.secao, num(b.L / 1000)])),
    'Seções': () => tabela('Seções', ['Seção', 'Material', 'Área (cm²)', 'Barras'],
      cena.secoes.map((x) => [x.nome, x.material, num(x.area / 100), String(x.barras)])),
    Materiais: () => tabela('Materiais', ['Material', 'E (MPa)', 'fy (MPa)', 'fu (MPa)'],
      cena.materiais_dados.map((x) => [x.nome, num(x.E, 0), num(x.fy, 0), num(x.fu, 0)])),
    Cargas: () => tabela('Padrões de carga', ['Padrão', 'Tipo', 'Peso próprio', 'Nodais', 'Distribuídas', 'Pontuais', 'Resultante'],
      cena.padroes.map((p) => [p.nome, p.tipo, num(p.peso_proprio, 0), String(p.nos), String(p.barras), String(p.pontos), p.resultante])),
    'Combinações': () => tabela('Combinações', ['Combinação', 'Fórmula'], cena.combos.map((c) => [c.nome, c.formula])),
  };
  if (!T[sub]) sub = 'Nós';
  $('dir-sub').replaceChildren(...Object.keys(T).map((k) => {
    const b = el('button', { type: 'button', textContent: k });
    b.setAttribute('role', 'tab');
    b.setAttribute('aria-selected', String(k === sub));
    b.onclick = () => { sub = k; tabelasModelo(s); };
    return b;
  }));
  $('dir-tabela').replaceChildren(T[sub]());
}

/* aba do painel direito: Modelo (com a sub-aba), Barra selecionada ou Resultados */
export function abaDireita(nome, subAba, s) {
  if (subAba) sub = subAba;
  document.body.classList.remove('sem-direito');
  $('b-direito')?.setAttribute('aria-pressed', 'true');
  document.querySelectorAll('.dir-abas [data-dir]').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.dir === nome)));
  document.querySelectorAll('.direito [data-pag]').forEach((p) => { p.hidden = p.dataset.pag !== nome; });
  if (s) tabelasModelo(s);
}

/* ---- painel Mensagens: o que passa pela barra de estado fica registrado, como no programa ---- */
export function mensagem(txt, erro = false) {
  if (!txt) return;
  const m = $('mensagens');
  m.append(el('p', { className: erro ? 'erro' : '', textContent: txt }));
  while (m.children.length > 80) m.firstChild.remove();
  m.scrollTop = m.scrollHeight;
}

/* ---- menus (Arquivo, Imagens, Ajuda, Estudo, Editar, Vista) e barra de cima ---- */
export function ligarMenus() {
  const menus = [...document.querySelectorAll('.menus details')];
  const fechar = (exceto) => menus.forEach((d) => { if (d !== exceto) d.open = false; });
  menus.forEach((d) => {
    d.addEventListener('toggle', () => { if (d.open) fechar(d); });
    d.addEventListener('mouseenter', () => { if (menus.some((x) => x.open) && !d.open) d.open = true; });
    d.querySelectorAll('[role=menuitem]').forEach((b) => b.addEventListener('click', () => { d.open = false; }));
  });
  addEventListener('click', (e) => { if (!e.target.closest('.menus')) fechar(null); });
  addEventListener('keydown', (e) => { if (e.key === 'Escape') fechar(null); });
  const max = $('b-max');
  max.onclick = () => max.setAttribute('aria-pressed', String(document.body.classList.toggle('vista-max')));
  const dir = $('b-direito');
  dir.onclick = () => dir.setAttribute('aria-pressed', String(!document.body.classList.toggle('sem-direito')));
}

/* Imagens › Salvar a vista (PNG): o desenho da vista como está na tela */
export function salvarImagem(tela, nome) {
  const a = el('a', { href: tela.toDataURL('image/png'), download: (nome || 'vista') + '.png' });
  document.body.append(a);
  a.click();
  a.remove();
}
