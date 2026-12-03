'use strict';
const $ = id => document.getElementById(id);
let pending = false;
let statusPending = false;
let knownCount = false;
let hadQuery = false;
function connection(state, text) { $('status').className = 'status ' + state; $('status').textContent = text; }
function setTotal(data) {
  if (!Number.isInteger(data.total)) return;
  knownCount = true;
  $('total').textContent = data.total.toLocaleString('es-ES');
  $('count-detail').textContent = data.cached ? 'Último contador obtenido de la aplicación legada' : 'Leído de la pantalla de información';
  connection('ok', data.busy ? 'Sistema ocupado' : 'Sistema conectado');
}
function showMonitor(data) {
  if (Array.isArray(data.screen)) $('screen').textContent = data.screen.join('\n');
  if (Array.isArray(data.trace)) {
    $('trace').replaceChildren();
    for (const step of data.trace) {
      const li = document.createElement('li'), strong = document.createElement('strong');
      strong.textContent = step.action; li.append(strong, document.createTextNode(step.detail ? ' — ' + step.detail : '')); $('trace').append(li);
    }
  }
}
async function readJSON(url) {
  const res = await fetch(url, {cache:'no-store'});
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || 'Error HTTP ' + res.status);
  return data;
}
async function refresh() {
  if (pending || statusPending) return;
  statusPending = true; $('refresh').disabled = true;
  try { const data = await readJSON('/api/status'); setTotal(data); if (!hadQuery) showMonitor(data); }
  catch(e) { connection('error','Sin respuesta'); $('count-detail').textContent = (knownCount ? 'Última lectura disponible. ' : '') + e.message; }
  finally { statusPending = false; $('refresh').disabled = pending; }
}
function message(text, state='') { $('message').hidden = false; $('message').textContent = text; $('message').className = 'message ' + state; }
function render(data) {
  hadQuery = true;
  setTotal(data); showMonitor(data); $('result-body').replaceChildren();
  $('result-count').textContent = `${data.records.length} coincidencia${data.records.length===1?'':'s'} · ${data.pages} páginas leídas`;
  if (!data.records.length) { $('table-wrap').hidden = true; message('No se han encontrado programas para «' + data.query + '».'); return; }
  $('message').hidden = true; $('table-wrap').hidden = false;
  for (const [i,r] of data.records.entries()) {
    const tr = document.createElement('tr');
    for (const val of [i+1, r.name, r.type]) { const td = document.createElement('td'); td.textContent = val; tr.append(td); }
    const tape = document.createElement('td'); for (const t of r.tape.split('-')) { const tag = document.createElement('span'); tag.className = 'tape-tag'; tag.textContent = t; tape.append(tag); } tr.append(tape);
    const reg = document.createElement('td'); reg.textContent = r.record; tr.append(reg); $('result-body').append(tr);
  }
}
async function query(mode,q) {
  if(pending) return; if(statusPending) {message('El contador se está actualizando. Inténtalo en un momento.');return;}
  pending = true;
  document.querySelectorAll('button').forEach(b=>b.disabled=true);
  $('table-wrap').hidden=true; $('result-count').textContent='Consultando…';
  message('El wrapper está ordenando y recorriendo las pantallas del programa original…','loading'); connection('', 'Consultando el legado');
  try { const params=new URLSearchParams({mode,q}); render(await readJSON('/api/search?'+params)); }
  catch(e) {message(e.message,'error');$('result-count').textContent='Consulta no completada';connection('error','Consulta no completada');}
  finally {pending=false;document.querySelectorAll('button').forEach(b=>b.disabled=false);}
}
$('name-form').addEventListener('submit',e=>{e.preventDefault();query('name',$('program').value.trim());});
$('tape-form').addEventListener('submit',e=>{e.preventDefault();query('tape',$('tape').value.trim());});
$('refresh').addEventListener('click',refresh);refresh();setInterval(refresh,60000);
