#!/usr/bin/env python3
"""utpl_repo.py — repositorios de lecciones narradas con la identidad UTPL.

Subcomandos:
  crear      curso.json --salida CARPETA [--foto FOTO]   crea el repositorio (índice, activos, README)
  indice     CARPETA                                      vuelve a generar el índice desde CARPETA/curso.json
  semana     CARPETA --semana N --origen LECCION [--leccion-json leccion.json] [--estado publicada|preparacion]
                                                          monta una lección construida con a2-leccion-narrada
  estado     CARPETA --semana N --estado E [--url U] [--detalle D]   cambia el estado de una semana
  foto       CARPETA FOTO                                 recorta la foto del docente a 400×400
  verificar  CARPETA                                      revisa el repositorio antes de publicar
  codigos    lista.txt --prefijo XXX --salida CARPETA     genera códigos individuales para la puerta opcional

Regla: el índice nunca se edita a mano. Todo cambio pasa por curso.json y se regenera,
así ningún dato (por ejemplo la URL del Apps Script) se pierde al regenerar.
"""
import argparse, csv, html, io, json, os, random, re, shutil, sys, unicodedata

AQUI = os.path.dirname(os.path.abspath(__file__))
NIVELES = {'tecnologia': ('Tecnología Superior', 'tec'), 'grado': ('Grado', 'grado'), 'posgrado': ('Posgrado', 'posgrado')}
ESTADOS = ('publicada', 'preparacion', 'pendiente', 'recurso', 'repaso')
ABIERTAS = ('publicada', 'preparacion', 'recurso')
ALFABETO = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'   # sin 0/O, 1/I/L
for _f in (sys.stdout, sys.stderr):
    if hasattr(_f, 'reconfigure'):
        _f.reconfigure(encoding='utf-8')


def e(t):
    return html.escape(str(t if t is not None else ''), quote=True)


def slug(t):
    t = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-')


def leer_json(ruta):
    with io.open(ruta, encoding='utf-8') as f:
        return json.load(f)


def escribir(ruta, texto):
    os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
    with io.open(ruta, 'w', encoding='utf-8', newline='\n') as f:
        f.write(texto)


def guardar_curso(carpeta, C):
    escribir(os.path.join(carpeta, 'curso.json'), json.dumps(C, ensure_ascii=False, indent=2) + '\n')


def recurso(nombre):
    ruta = os.path.join(AQUI, nombre)
    if not os.path.isfile(ruta):
        sys.exit('Falta el archivo de la skill: %s (debe estar junto a utpl_repo.py).' % nombre)
    return ruta


# ---------------------------------------------------------------- validación
def completar(C):
    C.setdefault('facultad', '')
    C.setdefault('presentacion', '')
    C.setdefault('docente', {})
    for k in ('nombre', 'titulo', 'correo', 'foto'):
        C['docente'].setdefault(k, '')
    C.setdefault('repositorio', {})
    C['repositorio'].setdefault('organizacion', '')
    if not C['repositorio'].get('nombre') and C.get('nivel') in NIVELES and C.get('asignatura'):
        C['repositorio']['nombre'] = 'utpl-%s-%s' % (NIVELES[C['nivel']][1], slug(C['asignatura']))
    C.setdefault('contador', {'activo': True})
    C.setdefault('puerta', {})
    p = C['puerta']
    p.setdefault('activa', False)
    p.setdefault('prefijo', re.sub(r'[^A-Z]', '', unicodedata.normalize('NFKD', C.get('asignatura', 'UTPL')).encode('ascii', 'ignore').decode().upper())[:3] or 'UTP')
    p.setdefault('apps_script_url', '')
    p.setdefault('primera_semana', 1)
    p.setdefault('codigo_docente', p['prefijo'] + '-PROFE')
    for s in C.get('semanas', []):
        s.setdefault('unidad', '')
        s.setdefault('temas', [])
        s.setdefault('estado', 'pendiente')
        s.setdefault('url', '')
        s.setdefault('detalle', '')
    return C


def validar(C):
    err, av = [], []
    if C.get('nivel') not in NIVELES:
        err.append('nivel debe ser uno de: ' + ', '.join(NIVELES))
    for k in ('carrera', 'asignatura', 'periodo', 'modalidad'):
        if not str(C.get(k, '')).strip():
            err.append('falta «%s»' % k)
    d = C.get('docente', {})
    if not d.get('nombre'):
        err.append('falta el nombre del docente')
    if not d.get('titulo'):
        av.append('sin título académico del docente')
    if not d.get('correo'):
        av.append('sin correo institucional del docente (por completar)')
    elif not re.match(r'^[^@\s]+@utpl\.edu\.ec$', d['correo']):
        av.append('el correo no es institucional (@utpl.edu.ec): ' + d['correo'])
    if not C.get('facultad'):
        av.append('sin facultad o escuela (campo opcional)')
    nom = C.get('repositorio', {}).get('nombre', '')
    if not re.match(r'^[A-Za-z0-9._-]+$', nom):
        err.append('nombre de repositorio no válido: ' + nom)
    elif not re.match(r'^utpl-(tec|grado|posgrado)-[a-z0-9-]+$', nom):
        av.append('el nombre del repositorio no sigue la convención utpl-nivel-asignatura (válido para repositorios que ya están publicados): ' + nom)
    if not C.get('repositorio', {}).get('organizacion'):
        av.append('organización de GitHub por definir: las direcciones públicas se completan cuando exista')
    S = C.get('semanas', [])
    if not S:
        err.append('no hay semanas')
    for i, s in enumerate(S, 1):
        if s.get('n') != i:
            err.append('las semanas deben ir numeradas 1, 2, 3… (revise la semana %s)' % s.get('n'))
        if not s.get('titulo'):
            err.append('semana %d sin título' % i)
        if s.get('estado') not in ESTADOS:
            err.append('semana %d: estado «%s» no válido (%s)' % (i, s.get('estado'), ', '.join(ESTADOS)))
        if s.get('estado') in ABIERTAS and not s.get('url'):
            err.append('semana %d está %s pero no tiene url' % (i, s.get('estado')))
    p = C.get('puerta', {})
    if p.get('activa'):
        if not re.match(r'^https://script\.google(usercontent)?\.com/', p.get('apps_script_url', '')):
            av.append('puerta activa sin URL válida del Apps Script: el índice funcionará en acceso libre')
        if not re.match(r'^[A-Z]{2,5}$', p.get('prefijo', '')):
            err.append('el prefijo de los códigos debe tener de 2 a 5 letras mayúsculas')
    return err, av


# ---------------------------------------------------------------- índice
CSS_INDICE = r"""
:root{--azul:#004270;--azul-osc:#0a3361;--amarillo:#febe10;--fondo:#f4f6f9;--sup:#fff;--tinta:#14213a;--suave:#55607a;--linea:#dce2ea;--gris:#eef1f5;--titulos:'Montserrat',system-ui,sans-serif;--texto:'Roboto',system-ui,-apple-system,'Segoe UI',sans-serif}
*{box-sizing:border-box}
body{margin:0;background:var(--fondo);color:var(--tinta);font:16px/1.55 var(--texto)}
a{color:var(--azul)}
:focus-visible{outline:3px solid var(--azul-osc);outline-offset:3px}
.portada :focus-visible,.pie :focus-visible{outline-color:var(--amarillo)}
.ancho{max-width:1080px;margin:0 auto;padding:0 20px}
.saltar{position:absolute;left:-999px;top:8px;background:var(--amarillo);color:var(--azul-osc);padding:8px 14px;border-radius:8px;font-weight:700;z-index:60}
.saltar:focus{left:12px}
.barra{background:#fff;border-bottom:1px solid var(--linea)}
.barra .ancho{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:72px}
.barra img{height:48px;width:auto;display:block}
.barra .rotulo{font-family:var(--titulos);font-size:.78rem;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--azul);text-align:right}
.portada{background:var(--azul);color:#fff;border-bottom:6px solid var(--amarillo)}
.portada .ancho{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:28px;align-items:center;padding-top:36px;padding-bottom:36px}
.antetitulo{margin:0;font-family:var(--titulos);font-size:.8rem;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--amarillo)}
h1{font-family:var(--titulos);font-weight:800;font-size:clamp(2rem,5vw,3.2rem);line-height:1.05;margin:.35rem 0 .5rem;text-wrap:balance}
.carrera{margin:0 0 14px;font-size:1.05rem;color:#e3ecf5}
.datos{display:flex;flex-wrap:wrap;gap:8px;margin:0;padding:0;list-style:none}
.datos li{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.25);border-radius:999px;padding:4px 12px;font-size:.86rem}
.datos b{font-weight:500;color:var(--amarillo)}
.presentacion{margin:16px 0 0;max-width:62ch;color:#e3ecf5}
.docente{background:#fff;color:var(--tinta);border-radius:16px;padding:18px;display:grid;grid-template-columns:88px minmax(0,1fr);gap:14px;align-items:center;box-shadow:0 10px 30px rgba(0,0,0,.18)}
.docente .foto{width:88px;height:88px;border-radius:50%;object-fit:cover;border:3px solid var(--amarillo);display:block}
.docente .iniciales{width:88px;height:88px;border-radius:50%;background:var(--azul-osc);color:#fff;border:3px solid var(--amarillo);display:flex;align-items:center;justify-content:center;font-family:var(--titulos);font-weight:800;font-size:1.7rem}
.docente .etq{margin:0;font-size:.72rem;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:var(--suave)}
.docente .nombre{margin:2px 0 0;font-family:var(--titulos);font-weight:700;font-size:1.02rem;line-height:1.25}
.docente .correo{display:inline-block;margin-top:4px;font-size:.86rem;word-break:break-all}
.visitas{grid-column:1/-1;display:flex;align-items:center;gap:10px;border-top:1px solid var(--linea);padding-top:12px;margin-top:2px}
.visitas .etq{flex:1}
.visitas .digitos{display:inline-flex;gap:3px}
.visitas .digitos span{font-variant-numeric:tabular-nums;font-weight:700;min-width:1.2em;text-align:center;padding:2px 3px;border-radius:4px;background:var(--azul);color:#fff}
main.ancho{padding-top:28px;padding-bottom:48px}
.avance{background:var(--sup);border:1px solid var(--linea);border-radius:14px;padding:16px 20px;display:grid;gap:10px;margin-bottom:22px}
.avance .cifra{margin:0;font-family:var(--titulos);font-weight:700;font-size:1.05rem}
.avance .cifra b{color:var(--azul);font-size:1.5rem}
.segmentos{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:4px}
.segmentos span{height:10px;border-radius:999px;background:var(--gris)}
.segmentos .publicada{background:var(--azul)}
.segmentos .preparacion{background:#6f97bd}
.segmentos .recurso{background:var(--amarillo)}
.segmentos .repaso{background:repeating-linear-gradient(90deg,var(--linea) 0 6px,transparent 6px 10px)}
.avance .nota{margin:0;font-size:.9rem;color:var(--suave)}
.sesion-codigo{margin:0;font-size:.85rem;color:var(--suave)}
.sesion-codigo b{color:var(--tinta)}
.sesion-codigo button{background:none;border:0;padding:0 2px;color:var(--azul);font:inherit;text-decoration:underline;cursor:pointer}
.semanas{list-style:none;margin:0;padding:0;display:grid;gap:12px}
.semana{display:grid;grid-template-columns:96px minmax(0,1fr) 230px;background:var(--sup);border:1px solid var(--linea);border-radius:14px;overflow:hidden}
.semana .num{display:flex;flex-direction:column;justify-content:center;align-items:center;gap:2px;background:var(--gris);color:var(--suave);font-family:var(--titulos)}
.semana .num small{font-size:.66rem;font-weight:700;letter-spacing:.14em}
.semana .num strong{font-size:2.3rem;font-weight:800;line-height:1}
.semana.publicada .num{background:var(--azul);color:#fff;box-shadow:inset 0 -6px 0 var(--amarillo)}
.semana.preparacion .num{background:#e3edf7;color:var(--azul)}
.semana.recurso .num{background:var(--amarillo);color:var(--azul-osc)}
.semana.repaso .num{background:#fff;border-right:2px dashed var(--linea)}
.semana.pendiente{background:#fafbfc}
.cuerpo{padding:16px 20px;display:flex;flex-direction:column;gap:6px;min-width:0}
.unidad{margin:0;font-size:.76rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--suave)}
.cuerpo h2{margin:0;font-family:var(--titulos);font-weight:700;font-size:1.15rem;line-height:1.25;text-wrap:balance}
.semana.pendiente h2{color:var(--suave)}
.temas{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 0;padding:0;list-style:none}
.temas li{font-size:.8rem;border:1px solid var(--linea);border-radius:999px;padding:2px 10px;color:var(--suave)}
.lado{display:flex;flex-direction:column;justify-content:center;gap:8px;padding:16px 18px;border-left:1px solid var(--linea)}
.estado{display:inline-flex;align-items:center;gap:6px;width:fit-content;font-size:.74rem;font-weight:700;letter-spacing:.04em;padding:3px 10px;border-radius:999px}
.estado svg{width:13px;height:13px}
.estado.publicada{background:#e3edf7;color:var(--azul)}
.estado.preparacion{background:#fff3cf;color:#6b4e00}
.estado.recurso{background:#fff3cf;color:#6b4e00}
.estado.repaso,.estado.pendiente{border:1px dashed #a8b3c4;color:var(--suave)}
.boton{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:44px;padding:10px 18px;border-radius:999px;background:var(--azul);color:#fff;font-weight:700;text-decoration:none;font-size:.92rem}
.boton:hover{background:var(--azul-osc)}
.boton.sec{background:#fff;color:var(--azul);border:2px solid var(--azul)}
.boton.sec:hover{background:#e3edf7}
.boton svg{width:16px;height:16px}
.meta,.espera{margin:0;font-size:.8rem;color:var(--suave)}
.avance-propio{margin:0;font-size:.8rem;font-weight:500;color:var(--tinta)}
.prog-mini{display:flex;flex-direction:column;gap:4px}
.prog-mini .barra-p{height:6px;border-radius:999px;background:var(--gris);overflow:hidden}
.prog-mini .lleno{height:100%;width:0;background:var(--amarillo);transition:width .5s ease}
.prog-mini .pct{font-size:.74rem;color:var(--suave)}
.pie{background:var(--azul-osc);color:#d7e3f0;font-size:.88rem}
.pie .ancho{padding-top:22px;padding-bottom:26px;display:grid;gap:8px}
.pie p{margin:0;max-width:85ch}
.pie b{color:#fff}
.pie a{color:var(--amarillo)}
.puerta{position:fixed;inset:0;z-index:50;display:flex;align-items:center;justify-content:center;padding:16px;background:rgba(10,51,97,.55);backdrop-filter:blur(3px)}
.puerta-caja{background:#fff;border-radius:16px;border-top:6px solid var(--amarillo);padding:24px;width:100%;max-width:400px;display:flex;flex-direction:column;gap:12px;box-shadow:0 12px 32px rgba(0,0,0,.25)}
.puerta-caja h2{margin:0;font-family:var(--titulos);font-size:1.3rem}
.puerta-caja p{margin:0;font-size:.9rem;color:var(--suave)}
.puerta-caja label{font-size:.75rem;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:var(--suave)}
.puerta-caja input{font:inherit;font-size:1.05rem;letter-spacing:.06em;text-transform:uppercase;padding:10px 12px;border-radius:8px;border:2px solid var(--linea);min-height:44px;width:100%}
.puerta-acciones{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.puerta-acciones .boton{border:0;cursor:pointer;font:inherit;font-weight:700}
.puerta-sin{background:none;border:0;padding:6px 2px;color:var(--azul);font:inherit;text-decoration:underline;cursor:pointer}
.puerta-error{color:#b3261e;font-size:.86rem;margin:0;min-height:1.3em}
[hidden]{display:none!important}
@media(max-width:860px){.portada .ancho{grid-template-columns:1fr}.docente{max-width:420px}}
@media(max-width:720px){.semana{grid-template-columns:70px minmax(0,1fr)}.semana .num strong{font-size:1.8rem}.lado{grid-column:1/-1;border-left:0;border-top:1px solid var(--linea);flex-direction:row;flex-wrap:wrap;align-items:center;justify-content:space-between}
  .barra .rotulo{display:none}.barra img{height:40px}}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
"""

JS_INDICE = r"""
(function () {
  'use strict';
  /* Avance personal de cada clase (lo guarda el reproductor en este navegador). */
  Array.prototype.forEach.call(document.querySelectorAll('[data-clave]'), function (a) {
    var p = null; try { p = JSON.parse(localStorage.getItem(a.dataset.clave)); } catch (e) {}
    if (!p) return;
    var vistas = Object.keys(p.vistas || {}).length, total = +a.dataset.total || 0;
    var nota = document.getElementById('propio-' + a.dataset.semana);
    if (p.fin) { nota.textContent = '✓ Clase terminada'; nota.hidden = false; }
    else if (vistas) { nota.textContent = 'Su avance: ' + vistas + ' de ' + total + ' diapositivas'; nota.hidden = false;
      a.lastChild.textContent = 'Continuar la clase'; }
  });
})();
"""

JS_CONTADOR = r"""
(function () {
  /* Contador de visitas (servicio Abacus, sin cuenta). Una visita por sesión del navegador; si el servicio no responde, no se muestra. */
  var API = 'https://abacus.jasoncameron.dev/', NS = '__ESPACIO__', KEY = '__CLAVE__', S = 'utpl_visita___CLAVE__', DESFASE = __DESFASE__;
  var ya = false; try { ya = sessionStorage.getItem(S) === '1'; } catch (e) {}
  var ctl = typeof AbortController !== 'undefined' ? new AbortController() : null;
  if (ctl) setTimeout(function () { ctl.abort(); }, 6000);
  fetch(API + (ya ? 'get/' : 'hit/') + NS + '/' + KEY, ctl ? { signal: ctl.signal } : {}).then(function (r) { return r.ok ? r.json() : null; }).then(function (d) {
    if (!d || typeof d.value !== 'number') return;
    d.value += DESFASE;
    try { sessionStorage.setItem(S, '1'); } catch (e) {}
    document.getElementById('visitas-num').innerHTML = String(d.value).padStart(5, '0').split('').map(function (c) { return '<span>' + c + '</span>'; }).join('');
    document.getElementById('visitas-sr').textContent = d.value + ' visitas';
    document.getElementById('visitas').hidden = false;
  }).catch(function () {});
})();
"""

JS_PUERTA = r"""
(function () {
  'use strict';
  /* Puerta con código individual + registro de ingresos + progreso colectivo anónimo (Apps Script del docente).
     La configuración viene de curso.json: no edite estos valores aquí, regenere el índice. */
  var CFG = __CFG__;
  if (!/^https:\/\/script\.google(usercontent)?\.com\//.test(CFG.url)) return;
  var $ = function (id) { return document.getElementById(id); };
  var RE = new RegExp('^' + CFG.prefijo + '-[A-Z2-9]{5}$');
  var puerta = $('puerta'), form = $('puerta-form'), input = $('puerta-input'), error = $('puerta-error'), destino = null, foco = null;
  function valido(c) { return RE.test(c) || c === CFG.docente; }
  function leer() { try { var c = localStorage.getItem(CFG.clave); return c && valido(c) ? c : null; } catch (e) { return null; } }
  function guardar(c) { try { localStorage.setItem(CFG.clave, c); } catch (e) {} }
  function borrar() { try { localStorage.removeItem(CFG.clave); } catch (e) {} }
  function baliza(codigo, pagina, listo) {
    var hecho = false, fin = function () { if (!hecho) { hecho = true; if (listo) listo(); } };
    var img = new Image(); img.onload = img.onerror = fin; setTimeout(fin, 900);
    img.src = CFG.url + '?accion=log&codigo=' + encodeURIComponent(codigo) + '&pagina=' + encodeURIComponent(pagina) + '&t=' + Date.now();
  }
  function jsonp(params, ok, mal) {
    var cb = 'utplCb' + Date.now() + Math.floor(Math.random() * 1000), s = document.createElement('script'), vencido = false;
    var t = setTimeout(function () { vencido = true; limpiar(); mal(); }, 6000);
    function limpiar() { try { delete window[cb]; } catch (e) { window[cb] = undefined; } if (s.parentNode) s.parentNode.removeChild(s); }
    window[cb] = function (d) { if (vencido) return; clearTimeout(t); limpiar(); ok(d); };
    s.onerror = function () { if (vencido) return; clearTimeout(t); limpiar(); mal(); };
    s.src = CFG.url + '?' + params + '&callback=' + cb; document.body.appendChild(s);
  }
  function estadisticas() {
    jsonp('accion=stats', function (d) {
      if (!d || !d.paginas) return;
      Array.prototype.forEach.call(document.querySelectorAll('a[data-semana]'), function (a) {
        if (+a.dataset.n < CFG.primera) return;
        var caja = $('prog-' + a.dataset.semana); if (!caja) return;
        var pct = (d.paginas[a.dataset.semana] || {}).porcentaje || 0;
        caja.querySelector('.lleno').style.width = Math.min(100, pct) + '%';
        caja.querySelector('.pct').textContent = pct + '% de la clase ya la revisó';
        caja.hidden = false;
      });
    }, function () {});
  }
  function sesion() { var c = leer(); $('sesion-codigo').hidden = !c; if (c) $('sesion-codigo-txt').textContent = c; }
  function abrir(a) {
    destino = a || null; foco = document.activeElement;
    $('puerta-titulo').textContent = destino ? 'Esta clase pide su código' : 'Ingrese con su código';
    $('puerta-sin').hidden = !destino && !leer();
    error.textContent = ''; input.value = ''; puerta.hidden = false;
    setTimeout(function () { input.focus(); }, 30);
  }
  function cerrar() { puerta.hidden = true; destino = null; if (foco && foco.focus) foco.focus(); }
  function aceptar(c) {
    guardar(c); var ir = destino; cerrar(); sesion();
    try { sessionStorage.setItem(CFG.clave + '_indice', '1'); } catch (e) {}
    baliza(c, 'indice'); estadisticas();
    if (ir) baliza(c, ir.dataset.semana, function () { location.href = ir.href; });
  }
  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    var v = input.value.trim().toUpperCase().replace(/\s+/g, '');
    if (new RegExp('^' + CFG.prefijo + '[A-Z2-9]{5}$').test(v)) v = CFG.prefijo + '-' + v.slice(CFG.prefijo.length);
    if (!valido(v)) { error.textContent = 'Revise el código: tiene la forma ' + CFG.prefijo + '-XXXXX.'; return; }
    if (v === CFG.docente) { aceptar(v); return; }
    var b = $('puerta-boton'); b.disabled = true; error.textContent = 'Comprobando…';
    jsonp('accion=validar&codigo=' + encodeURIComponent(v), function (d) {
      b.disabled = false;
      if (d && d.valido === false) { error.textContent = 'Ese código no está en la lista de la clase. Revíselo o consulte a su docente.'; return; }
      aceptar(v);
    }, function () { b.disabled = false; aceptar(v); });
  });
  $('puerta-sin').addEventListener('click', cerrar);
  puerta.addEventListener('keydown', function (ev) { if (ev.key === 'Escape' && !$('puerta-sin').hidden) cerrar(); });
  $('sesion-cambiar').addEventListener('click', function () { borrar(); sesion(); abrir(); });
  document.addEventListener('click', function (ev) {
    var a = ev.target.closest && ev.target.closest('a[data-semana]');
    if (!a || ev.defaultPrevented || ev.button !== 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
    var c = leer();
    if (!c && +a.dataset.n < CFG.primera) return;
    ev.preventDefault();
    if (!c) { abrir(a); return; }
    baliza(c, a.dataset.semana, function () { location.href = a.href; });
  });
  var c = leer(); sesion();
  if (c) { var visto = false; try { visto = sessionStorage.getItem(CFG.clave + '_indice') === '1'; sessionStorage.setItem(CFG.clave + '_indice', '1'); } catch (e) {}
    if (!visto) baliza(c, 'indice'); estadisticas(); }
  else abrir();
})();
"""

ICONO = {
    'play': '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 5v14l12-7z"/></svg>',
    'candado': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>',
    'libro': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M8 7h7"/></svg>',
}
ETIQUETA = {'publicada': 'Disponible', 'preparacion': 'Narración en preparación', 'pendiente': 'Pendiente', 'recurso': 'Recurso', 'repaso': 'Repaso'}


def iniciales(nombre):
    p = [x for x in re.split(r'\s+', nombre.strip()) if x]
    if not p:
        return '?'
    seg = p[2] if len(p) >= 4 else (p[1] if len(p) >= 2 else '')
    return (p[0][0] + (seg[0] if seg else '')).upper()


def tarjeta(s, C):
    num = '%02d' % s['n']
    est = s['estado']
    temas = ''.join('<li>%s</li>' % e(t) for t in s.get('temas', []))
    temas = '<ul class="temas" aria-label="Temas">%s</ul>' % temas if temas else ''
    unidad = '<p class="unidad">%s</p>' % e(s['unidad']) if s.get('unidad') else ''
    cab = '<div class="num" aria-hidden="true"><small>SEMANA</small><strong>%s</strong></div>' % num
    cuerpo = '<div class="cuerpo">%s<h2><span class="sr">Semana %d: </span>%s</h2>%s</div>' % (unidad, s['n'], e(s['titulo']), temas)
    badge = '<span class="estado %s">%s%s</span>' % (est, ICONO['candado'] if est == 'pendiente' else '', ETIQUETA[est])
    meta = '<p class="meta">%s</p>' % e(s['detalle']) if s.get('detalle') else ''
    if est in ('publicada', 'preparacion'):
        clave = s.get('clave', '')
        attrs = ' data-semana="semana-%s" data-n="%d"' % (num, s['n'])
        if clave:
            attrs += ' data-clave="%s" data-total="%s"' % (e(clave), e(s.get('diapositivas', '')))
        texto = 'Abrir la clase' if est == 'publicada' else 'Ver la clase'
        boton = '<a class="boton%s" href="%s"%s>%s<span>%s</span></a>' % ('' if est == 'publicada' else ' sec', e(s['url']), attrs, ICONO['play'], texto)
        propio = '<p class="avance-propio" id="propio-semana-%s" hidden></p>' % num
        prog = ''
        if C['puerta'].get('activa'):
            prog = '<div class="prog-mini" id="prog-semana-%s" hidden><div class="barra-p"><div class="lleno"></div></div><span class="pct"></span></div>' % num
        lado = badge + boton + meta + propio + prog
    elif est == 'recurso':
        externo = s['url'].startswith('http')
        boton = '<a class="boton sec" href="%s"%s data-semana="semana-%s" data-n="%d">%s<span>Ver el recurso</span></a>' % (
            e(s['url']), ' target="_blank" rel="noopener"' if externo else '', num, s['n'], ICONO['libro'])
        lado = badge + boton + meta
    elif est == 'repaso':
        lado = badge + '<p class="espera">%s</p>' % e(s.get('detalle') or 'Semana de repaso general, sin clase narrada.')
    else:
        lado = badge + '<p class="espera">Se publica cuando esté lista la clase de la semana %d.</p>' % s['n']
    return '<li class="semana %s">%s%s<div class="lado">%s</div></li>' % (est, cab, cuerpo, lado)


def generar_indice(carpeta, C):
    nivel = NIVELES[C['nivel']][0]
    d = C['docente']
    S = C['semanas']
    lecciones = [s for s in S if s['estado'] not in ('repaso', 'recurso')]
    abiertas = [s for s in lecciones if s['estado'] in ('publicada', 'preparacion')]
    ultima = abiertas[-1] if abiertas else None
    nombre_doc = (d['nombre'] + (', ' + d['titulo'] if d.get('titulo') else ''))
    if d.get('foto') and os.path.isfile(os.path.join(carpeta, d['foto'])):
        foto = '<img class="foto" src="%s" alt="Fotografía de %s" width="88" height="88">' % (e(d['foto']), e(d['nombre']))
    else:
        foto = '<div class="iniciales" aria-hidden="true">%s</div>' % e(iniciales(d['nombre']))
    correo = '<a class="correo" href="mailto:%s">%s</a>' % (e(d['correo']), e(d['correo'])) if d.get('correo') else ''
    contador = C.get('contador', {}).get('activo', True)
    visitas = ('<div class="visitas" id="visitas" hidden aria-live="polite"><span class="etq">Visitas al repositorio</span>'
               '<span class="digitos" id="visitas-num" aria-hidden="true"></span><span class="sr" id="visitas-sr"></span></div>') if contador else ''
    antetitulo = ' · '.join(x for x in (nivel, C.get('facultad', '')) if x)
    datos = '<li><b>Periodo</b> %s</li><li><b>Modalidad</b> %s</li><li><b>%d</b> semanas</li>' % (e(C['periodo']), e(C['modalidad']), len(S))
    nota = ('Última clase publicada: semana %d, «%s».' % (ultima['n'], ultima['titulo'])) if ultima else 'Las clases aparecerán aquí a medida que se publiquen.'
    p = C['puerta']
    puerta_activa = bool(p.get('activa'))
    puerta_html = ''
    if puerta_activa:
        puerta_html = (
            '<div class="puerta" id="puerta" role="dialog" aria-modal="true" aria-labelledby="puerta-titulo" hidden>'
            '<form class="puerta-caja" id="puerta-form" autocomplete="off" novalidate><h2 id="puerta-titulo">Ingrese con su código</h2>'
            '<p>Escriba el código individual que le entregó su docente. Se guarda en este navegador y no se le volverá a pedir.</p>'
            '<label for="puerta-input">Código</label><input id="puerta-input" type="text" spellcheck="false" placeholder="%s-XXXXX" maxlength="%d" aria-describedby="puerta-error">'
            '<p class="puerta-error" id="puerta-error" aria-live="polite"></p><div class="puerta-acciones"><button class="boton" id="puerta-boton" type="submit">Ingresar</button>'
            '<button class="puerta-sin" id="puerta-sin" type="button" hidden>Cancelar</button></div>'
            '<p>Si no tiene su código, consúltelo en el anuncio del EVA.</p></form></div>') % (e(p['prefijo']), len(p['prefijo']) + 6)
    sesion = ('<p class="sesion-codigo" id="sesion-codigo" hidden>Ingresó con el código <b id="sesion-codigo-txt"></b> · '
              '<button type="button" id="sesion-cambiar">¿No es su código? Cambiar</button></p>') if puerta_activa else ''
    org = C['repositorio'].get('organizacion')
    repo = C['repositorio']['nombre']
    scripts = '<script>%s</script>' % JS_INDICE
    if contador:
        cont = C.get('contador', {})
        scripts += '<script>%s</script>' % JS_CONTADOR.replace('__ESPACIO__', cont.get('espacio') or 'utpl-lecciones').replace('__CLAVE__', cont.get('clave') or repo).replace('__DESFASE__', str(int(cont.get('desfase') or 0)))
    if puerta_activa:
        cfg = {'url': p.get('apps_script_url', ''), 'prefijo': p['prefijo'], 'primera': int(p.get('primera_semana', 1)),
               'docente': p.get('codigo_docente', ''), 'clave': p.get('clave_navegador') or ('utpl_codigo_' + repo)}
        scripts += '<script>%s</script>' % JS_PUERTA.replace('__CFG__', json.dumps(cfg, ensure_ascii=False))
    presentacion = '<p class="presentacion">%s</p>' % e(C['presentacion']) if C.get('presentacion') else ''
    pie_org = ('Repositorio <b>%s/%s</b>' % (e(org), e(repo))) if org else ('Repositorio <b>%s</b>' % e(repo))
    doc = (
        '<!doctype html>\n<html lang="es">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        '<title>%(asig)s · Repositorio de clases · UTPL</title>\n<meta name="description" content="Clases narradas de %(asig)s, %(carrera)s, UTPL.">\n'
        '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Montserrat:wght@600;700;800&family=Roboto:wght@400;500;700&display=swap">\n'
        '<style>%(css)s .sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}</style>\n</head>\n<body>\n'
        '<a class="saltar" href="#clases">Ir a las clases</a>\n%(puerta)s'
        '<header class="barra"><div class="ancho"><img src="activos/utpl-logo.png" alt="Universidad Técnica Particular de Loja" width="354" height="142">'
        '<span class="rotulo">Repositorio de clases narradas</span></div></header>\n'
        '<section class="portada"><div class="ancho"><div><p class="antetitulo">%(ante)s</p><h1>%(asig)s</h1><p class="carrera">%(carrera)s</p>'
        '<ul class="datos">%(datos)s</ul>%(pres)s</div>'
        '<aside class="docente" aria-label="Docente">%(foto)s<div><p class="etq">Docente</p><p class="nombre">%(ndoc)s</p>%(correo)s</div>%(visitas)s</aside></div></section>\n'
        '<main class="ancho" id="clases"><section class="avance" aria-label="Avance del curso"><p class="cifra"><b>%(nab)d</b> de %(nlec)d clases publicadas</p>'
        '<div class="segmentos" style="--n:%(nsem)d" aria-hidden="true">%(seg)s</div><p class="nota">%(nota)s</p>%(sesion)s</section>\n'
        '<ol class="semanas" aria-label="Clases por semana">%(tarjetas)s</ol></main>\n'
        '<footer class="pie"><div class="ancho"><p><b>Universidad Técnica Particular de Loja</b> · %(carrera)s · %(asig)s · %(periodo)s</p>'
        '<p>Docente: %(ndoc)s%(pcorreo)s</p>'
        '<p>Cada clase presenta las diapositivas del docente con una narración en voz sintética generada con inteligencia artificial a partir de un guion que el docente revisó y aprobó, con subtítulos y transcripción.</p>'
        '<p>%(pieorg)s · Plantilla de repositorios de lecciones narradas UTPL.</p></div></footer>\n%(scripts)s\n</body>\n</html>\n'
    ) % {
        'asig': e(C['asignatura']), 'carrera': e(C['carrera']), 'css': CSS_INDICE, 'puerta': puerta_html, 'ante': e(antetitulo),
        'datos': datos, 'pres': presentacion, 'foto': foto, 'ndoc': e(nombre_doc), 'correo': correo, 'visitas': visitas,
        'nab': len(abiertas), 'nlec': len(lecciones), 'nsem': len(S),
        'seg': ''.join('<span class="%s" title="Semana %d"></span>' % (s['estado'], s['n']) for s in S),
        'nota': e(nota), 'sesion': sesion, 'tarjetas': ''.join(tarjeta(s, C) for s in S), 'periodo': e(C['periodo']),
        'pcorreo': (' · <a href="mailto:%s">%s</a>' % (e(d['correo']), e(d['correo']))) if d.get('correo') else '',
        'pieorg': pie_org, 'scripts': scripts,
    }
    escribir(os.path.join(carpeta, 'index.html'), doc)
    url = ('https://%s.github.io/%s/' % (org.lower(), repo)) if org else '(se completa cuando exista la organización de GitHub)'
    readme = ('# %s · Repositorio de clases\n\nUniversidad Técnica Particular de Loja · %s · %s\n\nDocente: %s\n\n'
              'Periodo: %s · Modalidad: %s · %d semanas\n\nDirección pública: %s\n\n'
              'Este repositorio se genera con la skill `repositorio-lecciones-utpl`. No edite `index.html` a mano: '
              'cambie `curso.json` y vuelva a generar el índice.\n') % (
        C['asignatura'], NIVELES[C['nivel']][0], C['carrera'], nombre_doc, C['periodo'], C['modalidad'], len(S), url)
    escribir(os.path.join(carpeta, 'README.md'), readme)


# ---------------------------------------------------------------- reproductor
# La lección construida por a2-leccion-narrada trae su reproductor.js. Aquí se le agregan, sin tocar lo demás,
# los íconos de recursos por diapositiva, el regreso al índice, el logo y el aviso de narración en preparación.
# Cada ajuste se aplica solo si falta, así montar dos veces la misma semana no duplica nada.
ICONOS_JS = """  var ICONOS = {
    linea: '<path d="M3 12h18"/><circle cx="6" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="18" cy="12" r="2"/><path d="M6 6v4M12 14v4M18 6v4"/>',
    microfono: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3M8 21h8"/>',
    radio: '<rect x="3" y="8" width="18" height="12" rx="2"/><circle cx="8" cy="14" r="3"/><path d="M14 12h4M14 16h4M7 8l10-5"/>',
    video: '<rect x="3" y="6" width="13" height="12" rx="2"/><path d="M16 10l5-3v10l-5-3z"/>',
    enlace: '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>'
  };
  function icono(k) { return '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' + (ICONOS[k] || ICONOS.enlace) + '</svg>'; }
"""
MARCA_JS = "(D.marca ? '<img class=\"ln-marca\" src=\"' + esc(D.marca.src) + '\" alt=\"' + esc(D.marca.alt || '') + '\">' : '') + "
VOLVER_JS = "(D.volver ? '<a class=\"ln-volver\" href=\"' + esc(D.volver.url) + '\">' + esc(D.volver.texto) + '</a>' : '') + "
ENLACES_JS = """    $('ln-enlaces').innerHTML = (x.enlaces || []).map(function (e) {
      return '<a class="ln-recurso" href="' + esc(e.url) + '" target="_blank" rel="noopener noreferrer" aria-label="' + esc(e.texto + ' ' + t('nueva')) + '" title="' + esc(e.texto) + '">' + icono(e.icono) + '<span>' + esc(e.texto) + '</span></a>'; }).join('');
    $('ln-sinaudio').hidden = !!x.audio;
    document.querySelector('.ln-controles').hidden = !x.audio;
"""


def adaptar_reproductor(s):
    s = s.replace("'Vista previa: el avance no se registra en la plataforma.'", "'Su avance se guarda en este navegador.'")
    s = s.replace("'Preview: progress is not recorded on the platform.'", "'Your progress is saved in this browser.'")
    if 'preparacion:' not in s:
        s = s.replace("vista: 'Su avance se guarda en este navegador.' }", "vista: 'Su avance se guarda en este navegador.', preparacion: 'Narración en preparación. Mientras tanto, lea la descripción de la diapositiva en la transcripción.', nueva: '(se abre en una pestaña nueva)' }", 1)
        s = s.replace("vista: 'Your progress is saved in this browser.' }", "vista: 'Your progress is saved in this browser.', preparacion: 'Narration in preparation. Meanwhile, read the slide description in the transcript.', nueva: '(opens in a new tab)' }", 1)
    if 'var ICONOS' not in s:
        s = s.replace('  function guardar()', ICONOS_JS + '  function guardar()', 1)
    if 'ln-marca' not in s:
        if "'<header class=\"ln-top\">' + (D.volver" in s:
            s = s.replace("'<header class=\"ln-top\">' + (D.volver", "'<header class=\"ln-top\">' + " + MARCA_JS + "(D.volver", 1)
        else:
            s = s.replace("'<header class=\"ln-top\"><b>'", "'<header class=\"ln-top\">' + " + MARCA_JS + VOLVER_JS + "'<b>'", 1)
    if 'id=\"ln-enlaces\"' not in s:
        s = s.replace("</figcaption></figure>' +", "</figcaption><div id=\"ln-enlaces\" class=\"ln-enlaces\"></div></figure>' +\n      '<p id=\"ln-sinaudio\" class=\"ln-sinaudio\" hidden>' + t('preparacion') + '</p>' +", 1)
    if "$('ln-enlaces').innerHTML" not in s:
        s = s.replace("    $('ln-sub').textContent = ''; $('ln-sub').hidden = !S.sub;\n", "    $('ln-sub').textContent = ''; $('ln-sub').hidden = !S.sub;\n" + ENLACES_JS, 1)
    if "x.enlaces ? '<p>'" not in s:
        s = s.replace("(x.comprobacion ? '<p><b>'", "(x.enlaces ? '<p>' + x.enlaces.map(function (e) { return esc(e.texto) + ': ' + esc(e.url); }).join('<br>') + '</p>' : '') +\n        (x.comprobacion ? '<p><b>'", 1)
    faltan = [m for m in ('preparacion:', 'var ICONOS', 'ln-marca', 'ln-volver', 'id=\"ln-enlaces\"', "$('ln-enlaces').innerHTML", "x.enlaces ? '<p>'", 'ln-sinaudio') if m not in s]
    if faltan:
        sys.exit('El reproductor de la lección no tiene la forma esperada de a2-leccion-narrada (faltan: %s). Reconstruya la lección con esa skill.' % ', '.join(faltan))
    return s


# ---------------------------------------------------------------- lecciones
INDICE_LECCION = ('<!doctype html>\n<html lang="es">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
                  '<title>%s</title>\n<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
                  '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Montserrat:wght@600;700;800&family=Roboto:wght@400;500;700&display=swap">\n'
                  '<link rel="stylesheet" href="reproductor.css">\n</head>\n<body>\n<div id="app"></div>\n<noscript>Esta lección necesita JavaScript.</noscript>\n'
                  '<script src="leccion-datos.js"></script>\n<script src="reproductor.js"></script>\n</body>\n</html>\n')


def leer_leccion(ruta):
    t = io.open(ruta, encoding='utf-8').read()
    m = re.search(r'window\.LECCION\s*=\s*(\{.*\})\s*;?\s*$', t, re.S)
    if not m:
        sys.exit('No se reconoce el formato de %s' % ruta)
    return json.loads(m.group(1))


def resumen(L):
    D = L['diapositivas']
    n = len(D)
    con_audio = sum(1 for x in D if x.get('audio'))
    minutos = sum((x.get('frases') or [{'t1': 0}])[-1].get('t1', 0) for x in D if x.get('audio')) / 60
    k = sum(1 for x in D if x.get('comprobacion'))
    comp = '' if not k else (' · 1 comprobación' if k == 1 else ' · %d comprobaciones' % k)
    if con_audio == n and n:
        return 'publicada', '%d diapositivas · ≈ %d min de narración con subtítulos%s' % (n, max(1, round(minutos)), comp), n
    return 'preparacion', '%d diapositivas · narración en preparación%s' % (n, comp), n


def montar_semana(carpeta, n, origen, leccion_json=None, estado=None):
    C = completar(leer_json(os.path.join(carpeta, 'curso.json')))
    sem = next((s for s in C['semanas'] if s['n'] == n), None)
    if not sem:
        sys.exit('La semana %d no está en curso.json' % n)
    dest = os.path.join(carpeta, 'semana-%02d' % n)
    origen = os.path.abspath(origen)
    if not os.path.isfile(os.path.join(origen, 'leccion-datos.js')):
        sys.exit('La carpeta de origen no tiene leccion-datos.js: constrúyala primero con a2-leccion-narrada (sin --zip).')
    rep_origen = os.path.join(origen, 'reproductor.js')
    if not os.path.isfile(rep_origen):
        sys.exit('La carpeta de origen no tiene reproductor.js: constrúyala con a2-leccion-narrada.')
    with io.open(rep_origen, encoding='utf-8') as f:
        reproductor = adaptar_reproductor(f.read())
    if origen != os.path.abspath(dest):
        if os.path.isdir(dest):
            shutil.rmtree(dest)
        shutil.copytree(origen, dest, ignore=shutil.ignore_patterns('index.html', 'reproductor.js', 'reproductor.css', 'scorm-api.js', 'imsmanifest.xml', '*.zip'))
    for f in ('scorm-api.js', 'imsmanifest.xml'):
        if os.path.exists(os.path.join(dest, f)):
            os.remove(os.path.join(dest, f))
    L = leer_leccion(os.path.join(dest, 'leccion-datos.js'))
    L['volver'] = {'texto': 'Repositorio de clases', 'url': '../index.html'}
    L['marca'] = {'src': '../activos/utpl-logo.png', 'alt': 'UTPL'}
    if not L.get('pie'):
        L['pie'] = '%s · UTPL · Docente: %s · Periodo %s.' % (C['asignatura'], C['docente']['nombre'], C['periodo'])
    if leccion_json:
        J = leer_json(leccion_json)
        for i, x in enumerate(J.get('diapositivas', [])):
            if x.get('enlaces') and i < len(L['diapositivas']):
                L['diapositivas'][i]['enlaces'] = x['enlaces']
    escribir(os.path.join(dest, 'leccion-datos.js'), '/* %s · versión %s · repositorio UTPL */\nwindow.LECCION = %s;\n' % (L.get('titulo', ''), L.get('version', '1'), json.dumps(L, ensure_ascii=False)))
    escribir(os.path.join(dest, 'reproductor.js'), reproductor)
    shutil.copy(recurso('reproductor.css'), dest)
    escribir(os.path.join(dest, 'index.html'), INDICE_LECCION % e(L.get('titulo', C['asignatura'])))
    est_auto, detalle, ndiap = resumen(L)
    sem['estado'] = estado or est_auto
    sem['url'] = 'semana-%02d/index.html' % n
    sem['detalle'] = detalle
    sem['diapositivas'] = ndiap
    sem['clave'] = 'a2_leccion_%s_v%s' % (L.get('id', ''), L.get('version', '1'))
    guardar_curso(carpeta, C)
    generar_indice(carpeta, C)
    print('Semana %d montada (%s): %s' % (n, sem['estado'], sem['detalle']))


# ---------------------------------------------------------------- foto y activos
def caja_rostro(im):
    """Ubica el rostro por tono de piel en la franja central (fotos institucionales: persona centrada).
    Devuelve (x0, y0, x1, y1) en píxeles de la imagen, o None si no lo encuentra con seguridad."""
    import numpy as np
    W, H = im.size
    esc = 200 / max(W, H)
    w, h = max(1, round(W * esc)), max(1, round(H * esc))
    a = np.asarray(im.resize((w, h)).convert('YCbCr')).astype(int)
    piel = (a[..., 2] >= 138) & (a[..., 2] <= 175) & (a[..., 1] >= 85) & (a[..., 1] <= 128)
    filas = piel[:, int(w * 0.4):int(w * 0.6)].mean(1) > 0.5
    mejor, ini, huecos = (0, 0, -1), None, 0          # tramo vertical más largo, tolera huecos de 2 filas
    for y in range(h + 1):
        if y < h and filas[y]:
            ini, huecos = (y if ini is None else ini), 0
        elif ini is not None:
            huecos += 1
            if huecos > 2 or y == h:
                fin = y - huecos
                if fin - ini > mejor[2] - mejor[1]:
                    mejor = (0, ini, fin)
                ini, huecos = None, 0
    y0, y1 = mejor[1], mejor[2]
    if not (0.08 * h <= y1 - y0 <= 0.45 * h and y0 < 0.6 * h):
        return None
    cols = piel[y0:y1 + 1].mean(0) > 0.5
    c = w // 2
    if not cols[c]:
        cerca = [x for x in range(int(w * 0.35), int(w * 0.65)) if cols[x]]
        if not cerca:
            return None
        c = min(cerca, key=lambda x: abs(x - w // 2))
    x0 = x1 = c
    while x0 > 0 and cols[x0 - 1]:
        x0 -= 1
    while x1 < w - 1 and cols[x1 + 1]:
        x1 += 1
    return (x0 / esc, y0 / esc, x1 / esc, y1 / esc)


def procesar_foto(carpeta, ruta):
    """Primer plano cuadrado de 400 × 400: desde un poco sobre la cabeza hasta debajo de los hombros."""
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(ruta)).convert('RGB')
    W, H = im.size
    c = caja_rostro(im)
    if c:
        x0, y0, x1, y1 = c
        fh = y1 - y0
        lado, cx, top = min(2.3 * fh, W, H), (x0 + x1) / 2, y0 - 0.42 * fh
    else:   # sin rostro detectado: persona centrada, cabeza en el tercio superior
        lado = min(W, H) * (0.55 if H <= W * 1.1 else 0.62)
        cx, top = W / 2, H * 0.08
        print('AVISO   no se ubicó el rostro en la foto: se recortó la zona central superior; revise el resultado.')
    left = min(max(0, cx - lado / 2), W - lado)
    top = min(max(0, top), H - lado)
    im = im.crop((round(left), round(top), round(left + lado), round(top + lado))).resize((400, 400), Image.LANCZOS)
    os.makedirs(os.path.join(carpeta, 'activos'), exist_ok=True)
    im.save(os.path.join(carpeta, 'activos', 'docente.jpg'), quality=88, optimize=True)
    return 'activos/docente.jpg'


def poner_activos(carpeta):
    os.makedirs(os.path.join(carpeta, 'activos'), exist_ok=True)
    shutil.copy(recurso('utpl-logo.png'), os.path.join(carpeta, 'activos', 'utpl-logo.png'))
    escribir(os.path.join(carpeta, '.nojekyll'), '')


def crear(curso, salida, foto=None):
    C = completar(leer_json(curso))
    err, av = validar(C)
    for x in av:
        print('AVISO   ' + x)
    if err:
        for x in err:
            print('ERROR   ' + x)
        sys.exit('No se creó el repositorio: corrija curso.json.')
    os.makedirs(salida, exist_ok=True)
    poner_activos(salida)
    if foto:
        C['docente']['foto'] = procesar_foto(salida, foto)
    guardar_curso(salida, C)
    generar_indice(salida, C)
    print('Repositorio %s creado en %s (%d semanas).' % (C['repositorio']['nombre'], os.path.abspath(salida), len(C['semanas'])))


# ---------------------------------------------------------------- verificación
def verificar(carpeta):
    C = completar(leer_json(os.path.join(carpeta, 'curso.json')))
    err, av = validar(C)
    if not os.path.isfile(os.path.join(carpeta, 'activos', 'utpl-logo.png')):
        err.append('falta activos/utpl-logo.png')
    if not os.path.isfile(os.path.join(carpeta, '.nojekyll')):
        av.append('falta .nojekyll')
    if C['docente'].get('foto') and not os.path.isfile(os.path.join(carpeta, C['docente']['foto'])):
        err.append('curso.json apunta a una foto que no existe: ' + C['docente']['foto'])
    if not C['docente'].get('foto'):
        av.append('sin foto del docente: el índice muestra sus iniciales')
    for s in C['semanas']:
        if s['estado'] not in ('publicada', 'preparacion'):
            continue
        d = os.path.join(carpeta, os.path.dirname(s['url']))
        for f in ('index.html', 'leccion-datos.js', 'reproductor.js', 'reproductor.css'):
            if not os.path.isfile(os.path.join(d, f)):
                err.append('semana %d: falta %s' % (s['n'], f))
        if not os.path.isfile(os.path.join(d, 'leccion-datos.js')):
            continue
        L = leer_leccion(os.path.join(d, 'leccion-datos.js'))
        for i, x in enumerate(L['diapositivas'], 1):
            for k in ('imagen', 'audio'):
                if x.get(k) and not os.path.isfile(os.path.join(d, x[k])):
                    err.append('semana %d, diapositiva %d: falta %s' % (s['n'], i, x[k]))
            if not x.get('alt'):
                av.append('semana %d, diapositiva %d sin texto alternativo' % (s['n'], i))
            if x.get('audio') and not x.get('frases'):
                err.append('semana %d, diapositiva %d con audio y sin subtítulos' % (s['n'], i))
        if L.get('volver', {}).get('url') != '../index.html':
            err.append('semana %d: la lección no vuelve al índice (vuelva a montarla)' % s['n'])
    p = C['puerta']
    idx = io.open(os.path.join(carpeta, 'index.html'), encoding='utf-8').read() if os.path.isfile(os.path.join(carpeta, 'index.html')) else ''
    if p.get('activa') and p.get('apps_script_url') and p['apps_script_url'] not in idx:
        err.append('el índice no contiene la URL del Apps Script de curso.json: regenere el índice')
    for raiz, _, archivos in os.walk(carpeta):
        if '.git' in raiz:
            continue
        for f in archivos:
            r = os.path.join(raiz, f)
            if os.path.getsize(r) > 95 * 1024 * 1024:
                err.append('archivo de más de 95 MB (GitHub lo rechaza): ' + os.path.relpath(r, carpeta))
            if re.search(r'mapa_privado|NO_COMPARTIR', f, re.I):
                err.append('archivo privado dentro del repositorio, retírelo: ' + os.path.relpath(r, carpeta))
    for x in av:
        print('AVISO   ' + x)
    for x in err:
        print('ERROR   ' + x)
    print('Verificación: %d errores, %d avisos.' % (len(err), len(av)))
    return 1 if err else 0


# ---------------------------------------------------------------- códigos de la puerta
def codigos(lista, prefijo, salida, semilla=None):
    nombres = [l.strip() for l in io.open(lista, encoding='utf-8') if l.strip()]
    nombres = sorted(set(nombres), key=lambda x: unicodedata.normalize('NFKD', x).lower())
    rnd = random.Random(semilla or ('UTPL-' + prefijo))
    usados, filas = set(), []
    for nom in nombres:
        while True:
            c = prefijo + '-' + ''.join(rnd.choice(ALFABETO) for _ in range(5))
            if c not in usados:
                usados.add(c)
                break
        filas.append((nom, c))
    os.makedirs(salida, exist_ok=True)
    with io.open(os.path.join(salida, 'mapa_privado_NO_COMPARTIR.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['estudiante', 'codigo'])
        w.writerows(filas)
    with io.open(os.path.join(salida, 'codigos_validos.csv'), 'w', encoding='utf-8', newline='') as f:
        f.write('codigo\n' + '\n'.join(c for _, c in filas) + '\n')
    print('%d códigos generados en %s. El mapa nombre–código es privado: nunca va al repositorio.' % (len(filas), salida))


def main():
    ap = argparse.ArgumentParser(description='Repositorios de lecciones narradas con la identidad UTPL.')
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('crear'); a.add_argument('curso'); a.add_argument('--salida', required=True); a.add_argument('--foto')
    a = sub.add_parser('indice'); a.add_argument('carpeta')
    a = sub.add_parser('semana'); a.add_argument('carpeta'); a.add_argument('--semana', type=int, required=True); a.add_argument('--origen', required=True)
    a.add_argument('--leccion-json'); a.add_argument('--estado', choices=('publicada', 'preparacion'))
    a = sub.add_parser('estado'); a.add_argument('carpeta'); a.add_argument('--semana', type=int, required=True)
    a.add_argument('--estado', choices=ESTADOS, required=True); a.add_argument('--url'); a.add_argument('--detalle')
    a = sub.add_parser('foto'); a.add_argument('carpeta'); a.add_argument('foto')
    a = sub.add_parser('verificar'); a.add_argument('carpeta')
    a = sub.add_parser('codigos'); a.add_argument('lista'); a.add_argument('--prefijo', required=True); a.add_argument('--salida', required=True); a.add_argument('--semilla')
    x = ap.parse_args()
    if x.cmd == 'crear':
        crear(x.curso, x.salida, x.foto)
    elif x.cmd == 'indice':
        C = completar(leer_json(os.path.join(x.carpeta, 'curso.json')))
        err, av = validar(C)
        for m in av:
            print('AVISO   ' + m)
        if err:
            sys.exit('\n'.join('ERROR   ' + m for m in err))
        generar_indice(x.carpeta, C)
        print('Índice regenerado.')
    elif x.cmd == 'semana':
        montar_semana(x.carpeta, x.semana, x.origen, x.leccion_json, x.estado)
    elif x.cmd == 'estado':
        C = completar(leer_json(os.path.join(x.carpeta, 'curso.json')))
        s = next((s for s in C['semanas'] if s['n'] == x.semana), None)
        if not s:
            sys.exit('No existe la semana %d' % x.semana)
        s['estado'] = x.estado
        if x.url is not None:
            s['url'] = x.url
        if x.detalle is not None:
            s['detalle'] = x.detalle
        err, _ = validar(C)
        if err:
            sys.exit('\n'.join('ERROR   ' + m for m in err))
        guardar_curso(x.carpeta, C)
        generar_indice(x.carpeta, C)
        print('Semana %d: %s.' % (x.semana, x.estado))
    elif x.cmd == 'foto':
        C = completar(leer_json(os.path.join(x.carpeta, 'curso.json')))
        C['docente']['foto'] = procesar_foto(x.carpeta, x.foto)
        guardar_curso(x.carpeta, C)
        generar_indice(x.carpeta, C)
        print('Foto del docente actualizada (400 × 400).')
    elif x.cmd == 'verificar':
        sys.exit(verificar(x.carpeta))
    elif x.cmd == 'codigos':
        codigos(x.lista, x.prefijo, x.salida, x.semilla)


if __name__ == '__main__':
    main()
