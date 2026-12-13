/* Roda o núcleo do OpenFriM (Python) no navegador, fora da linha da tela. Mensagens: {id, f, args} → {id, ok, r|erro}. */
const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/';
const v = new URL(self.location).search;

const passo = (texto) => postMessage({ passo: texto });

const pronto = (async () => {
  passo('Baixando o Python (só na primeira vez)…');
  const { loadPyodide } = await import(PYODIDE + 'pyodide.mjs');
  const py = await loadPyodide({ indexURL: PYODIDE });
  passo('Baixando o numpy e o scipy…');
  await py.loadPackage(['numpy', 'scipy']);
  passo('Abrindo o núcleo de cálculo…');
  const r = await fetch('nucleo.zip' + v);
  if (!r.ok) throw new Error('nucleo.zip: ' + r.status);
  py.unpackArchive(await r.arrayBuffer(), 'zip');
  return py.pyimport('nucleo.web');
})();

/* última linha do traceback; ValueError é mensagem para o usuário, o resto é defeito */
function mensagem(e) {
  const t = String((e && e.message) || e).trim();
  const i = t.lastIndexOf('\nValueError: ');
  if (i >= 0) return t.slice(i + 13);
  return 'Erro do programa: ' + t.split('\n').pop();
}

onmessage = async ({ data: { id, f, args } }) => {
  try {
    const web = await pronto;
    postMessage({ id, ok: true, r: JSON.parse(web[f](...(args || []))) });
  } catch (e) {
    console.error(e);
    postMessage({ id, ok: false, erro: mensagem(e) });
  }
};
