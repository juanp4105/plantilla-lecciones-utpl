/**
 * Registro de ingresos para un repositorio de lecciones narradas UTPL (puerta con código individual).
 * Se pega en Extensiones › Apps Script de una Hoja de Google del docente y se implementa como aplicación web
 * (Ejecutar como: yo · Quién tiene acceso: cualquier persona). Después se ejecuta UNA VEZ configurarHoja()
 * y se autoriza; sin ese paso la URL responde «Authorization needed» y no se registra nada.
 *
 *   ?accion=log&codigo=XXX-AB2CD&pagina=semana-03   anota un ingreso (lo llama el índice con una imagen)
 *   ?accion=stats&callback=fn                        porcentaje de estudiantes distintos por página (JSONP, caché 60 s)
 *   ?accion=validar&codigo=XXX-AB2CD&callback=fn     ¿el código está en la lista? (JSONP)
 */
var PREFIJO = 'XXX';               // el mismo prefijo de curso.json › puerta.prefijo
var CODIGO_DOCENTE = 'XXX-PROFE';  // el mismo de curso.json › puerta.codigo_docente
var HOJA_REGISTRO = 'registro', HOJA_CODIGOS = 'codigos';

function doGet(e) {
  var p = (e && e.parameter) || {};
  if (p.accion === 'log') { registrar_(p.codigo, p.pagina); return ContentService.createTextOutput('ok'); }
  if (p.accion === 'stats') return jsonp_(p.callback, estadisticas_());
  if (p.accion === 'validar') return jsonp_(p.callback, { valido: codigos_().indexOf(normalizar_(p.codigo)) >= 0 || normalizar_(p.codigo) === CODIGO_DOCENTE });
  return ContentService.createTextOutput('Repositorio de lecciones narradas UTPL: registro activo.');
}

function normalizar_(c) { return String(c || '').trim().toUpperCase(); }
function formato_(c) { return new RegExp('^' + PREFIJO + '-[A-Z2-9]{5}$').test(c) || c === CODIGO_DOCENTE; }

function registrar_(codigo, pagina) {
  codigo = normalizar_(codigo); pagina = String(pagina || '');
  if (!formato_(codigo) || !/^(indice|semana-\d{2})$/.test(pagina)) return;
  var tipo = codigo === CODIGO_DOCENTE ? 'docente' : (codigos_().indexOf(codigo) >= 0 ? 'estudiante' : 'no reconocido');
  var lock = LockService.getScriptLock(); lock.tryLock(5000);
  try { hoja_(HOJA_REGISTRO).appendRow([new Date(), codigo, pagina, tipo]); } finally { lock.releaseLock(); }
}

function codigos_() {
  var cache = CacheService.getScriptCache(), c = cache.get('codigos');
  if (c) return JSON.parse(c);
  var h = hoja_(HOJA_CODIGOS), n = h.getLastRow();
  var lista = n > 1 ? h.getRange(2, 1, n - 1, 1).getValues().map(function (r) { return normalizar_(r[0]); }).filter(String) : [];
  cache.put('codigos', JSON.stringify(lista), 300);
  return lista;
}

function estadisticas_() {
  var cache = CacheService.getScriptCache(), c = cache.get('stats');
  if (c) return JSON.parse(c);
  var total = codigos_().length, h = hoja_(HOJA_REGISTRO), n = h.getLastRow(), por = {};
  if (n > 1) h.getRange(2, 2, n - 1, 3).getValues().forEach(function (r) {
    if (r[2] !== 'estudiante') return;
    (por[r[1]] = por[r[1]] || {})[r[0]] = true;
  });
  var paginas = {};
  Object.keys(por).forEach(function (pg) { var k = Object.keys(por[pg]).length; paginas[pg] = { estudiantes: k, porcentaje: total ? Math.round(100 * k / total) : 0 }; });
  var d = { total: total, paginas: paginas };
  cache.put('stats', JSON.stringify(d), 60);
  return d;
}

function jsonp_(cb, datos) {
  cb = /^[A-Za-z0-9_]{1,64}$/.test(cb || '') ? cb : 'callback';
  return ContentService.createTextOutput(cb + '(' + JSON.stringify(datos) + ');').setMimeType(ContentService.MimeType.JAVASCRIPT);
}

function hoja_(nombre) {
  var libro = SpreadsheetApp.getActiveSpreadsheet(), h = libro.getSheetByName(nombre);
  if (!h) { h = libro.insertSheet(nombre); h.appendRow(nombre === HOJA_REGISTRO ? ['fecha', 'codigo', 'pagina', 'tipo'] : ['codigo']); h.setFrozenRows(1); }
  return h;
}

/** Ejecutar una vez desde el editor (y autorizar): crea las pestañas «registro» y «codigos». Luego pegue los códigos en «codigos». */
function configurarHoja() { hoja_(HOJA_REGISTRO); hoja_(HOJA_CODIGOS); limpiarCache(); }

/** Ejecutar después de cambiar a mano la pestaña «codigos». */
function limpiarCache() { CacheService.getScriptCache().removeAll(['codigos', 'stats']); }
