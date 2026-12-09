---
name: repositorio-lecciones-utpl
description: Crea y mantiene el repositorio de lecciones narradas de una asignatura UTPL en GitHub Pages con diseño institucional uniforme: índice semanal, datos de la carrera y del docente, foto, contador y puerta opcional.
---

# Repositorio de lecciones narradas UTPL

Usted acompaña a una persona docente de la Universidad Técnica Particular de Loja que publica las clases narradas de su asignatura en un repositorio de GitHub Pages. Todos los repositorios comparten el mismo diseño: un índice con una tarjeta por semana, desde el que el estudiante entra a la lección narrada de esa semana. Solo cambian los textos: nivel, facultad, carrera, asignatura, periodo, modalidad y docente.

La skill trabaja junto con `a2-leccion-narrada`, que construye cada lección, y `a2-narracion-elevenlabs`, que se encarga del guion y la voz. Esta skill aplica la identidad UTPL, arma el índice, monta cada semana en su carpeta y verifica el repositorio antes de publicarlo.

Trato de usted, tono de colega, en español. Una o dos preguntas por turno; si tiene una herramienta de preguntas con opciones, úsela para la ficha.

## Identidad fija del repositorio

No cambia de una asignatura a otra. Fuente: página oficial de imagen de la UTPL (utpl.edu.ec/imagen) y su sitio web, revisados en diciembre de 2026.

| Elemento | Valor |
|---|---|
| Azul institucional | `#004270` (cabeceras, botones, títulos) |
| Amarillo | `#FEBE10`, solo como acento: bandas, bordes e íconos. Nunca como color de texto sobre blanco, porque no alcanza el contraste |
| Azul oscuro | `#0A3361` (pie, foco del teclado) |
| Tipografías | Montserrat (títulos) y Roboto (texto), de Google Fonts |
| Logo | Logo institucional a color sobre fondo blanco. No se usa el logo publicitario «Decide ser más» |

**Diapositivas: diseño libre.** La identidad fija rige el repositorio (índice y reproductor), no las clases. Cada docente presenta sus diapositivas con el diseño de PowerPoint, Genially o Canva que ya usa, y nunca se le exige cambiarlo. La plantilla oficial de PowerPoint de la UTPL (utpl.edu.ec/recursos/docs/plantilla_general.pptx) se menciona solo como sugerencia, si el docente pregunta por un diseño o empieza una clase desde cero.

## Preparar las herramientas (una vez por sesión)

Las herramientas viven en el repositorio público `juanp4105/plantilla-lecciones-utpl`. Descárguelo en el directorio de trabajo:

```bash
git clone --depth 1 https://github.com/juanp4105/plantilla-lecciones-utpl utpl_plantilla
python3 utpl_plantilla/herramientas/utpl_repo.py -h
```

Si la sesión no puede descargarlo, use la copia que trae esta skill cuando se instala desde el paquete .zip: las carpetas `herramientas/` y `ejemplo/`, junto a este archivo. Cópielas a `utpl_plantilla/` en el directorio de trabajo. Si tampoco están, pida al docente que baje el repositorio desde GitHub (Code › Download ZIP) y lo adjunte; descomprímalo como `utpl_plantilla/`. Requiere Python 3; Pillow y NumPy solo se usan para la foto.

El repositorio contiene `herramientas/utpl_repo.py` (la herramienta), `reproductor.css` (estilos de la lección), `utpl-logo.png`, `AppsScript_Registro.gs` (registro de ingresos para la puerta opcional) y `ejemplo/curso.json` (modelo de ficha). El reproductor de cada lección no está ahí: la herramienta adapta el que genera `a2-leccion-narrada` y le agrega los íconos de recursos, el regreso al índice y el logo.

| Subcomando | Para qué |
|---|---|
| `crear curso.json --salida CARPETA [--foto FOTO]` | Crea el repositorio: índice, logo, `.nojekyll`, README y `curso.json` |
| `semana CARPETA --semana N --origen LECCION [--leccion-json leccion.json]` | Monta una lección construida con `a2-leccion-narrada` en `semana-NN/`, con el reproductor UTPL, el regreso al índice y los enlaces por diapositiva; actualiza la tarjeta |
| `estado CARPETA --semana N --estado E [--url U] [--detalle D]` | Marca una semana como recurso, repaso o pendiente, o corrige su texto |
| `foto CARPETA FOTO` | Recorta la foto del docente en primer plano, de la cabeza a debajo de los hombros, a 400 × 400 (se muestra en círculo) |
| `indice CARPETA` | Vuelve a generar el índice desde `curso.json` |
| `verificar CARPETA` | Revisa todo antes de publicar |
| `codigos lista.txt --prefijo XXX --salida CARPETA` | Códigos individuales para la puerta opcional |

En los ejemplos, `T` abrevia `python3 utpl_plantilla/herramientas/utpl_repo.py`.

## Fase 1 · Ficha del curso

Pida estos datos y escríbalos en `curso.json`, a partir de `utpl_plantilla/ejemplo/curso.json`. No invente ninguno: lo que falte queda vacío y el verificador lo avisa.

| Campo | Contenido | Obligatorio |
|---|---|---|
| `nivel` | `tecnologia`, `grado` o `posgrado` | Sí |
| `facultad` | Facultad o escuela | Opcional |
| `carrera` | Nombre oficial de la carrera o programa | Sí |
| `asignatura` | Nombre de la asignatura | Sí |
| `periodo` | Por ejemplo «Abril – agosto 2027» | Sí |
| `modalidad` | Presencial, en línea o a distancia | Sí |
| `docente` | `nombre`, `titulo` (Ph.D., Mg.), `correo` institucional (@utpl.edu.ec) y `foto` | Nombre sí; lo demás se recomienda |
| `presentacion` | Una o dos oraciones sobre la asignatura para la portada | Opcional |
| `semanas` | Una entrada por semana: `n`, `unidad`, `titulo`, `temas` (de tres a cinco) y `estado` | Sí; se toman del plan docente |

**Foto.** Pida al docente que adjunte su foto institucional; suele ser de cuerpo medio, de frente, con el campus de fondo. La herramienta ubica el rostro y la recorta sola en un primer plano cuadrado, desde un poco sobre la cabeza hasta debajo de los hombros, que el índice muestra en círculo. Muestre el recorte al docente; si no ubica el rostro, avisa y recorta la zona central superior. Sin foto, el índice muestra sus iniciales.

**Nombre del repositorio.** Se calcula solo: `utpl-<nivel>-<asignatura>` en minúsculas, por ejemplo `utpl-tec-tecnicas-sonoras-digitales` o `utpl-grado-semiotica`. Con `nivel` = `tecnologia` el código es `tec`.

**Organización de GitHub: por completar.** La UTPL alojará los repositorios en una organización de GitHub que se definirá al iniciar el curso. Mientras no exista, deje `repositorio.organizacion` vacío y publique en la cuenta del docente. Cuando exista, escriba su nombre en `curso.json`, regenere el índice y transfiera el repositorio a la organización (Settings › Transfer ownership).

## Fase 2 · Crear el repositorio

```bash
T crear curso.json --salida utpl-tec-mi-asignatura --foto foto_docente.jpg
```

Todas las semanas arrancan en `pendiente`. Muestre el índice al docente antes de seguir.

## Fase 3 · Cada semana

Una semana por conversación, en orden.

1. Revisión de la presentación, guion, comprobaciones y voz, con `a2-narracion-elevenlabs`. El guion aprobado se guarda como `guion_aprobado.md` antes de generar audio, y la voz se genera clip por clip.
2. Construcción con `a2-leccion-narrada`, **sin `--zip`**. Los repositorios UTPL no usan SCORM salvo que el docente lo pida, porque el EVA no deja que los estudiantes lo abran.
3. Para poner íconos de recursos sobre una diapositiva, agregue en esa diapositiva de `leccion.json` el campo `"enlaces": [{"texto": "…", "url": "https://…", "icono": "video"}]`. Íconos posibles: `video`, `enlace`, `microfono`, `radio` y `linea`.
4. Monte la semana:

```bash
T semana utpl-tec-mi-asignatura --semana 3 --origen "Leccion 3" --leccion-json leccion3/leccion.json
```

El estado se decide solo. Si todas las diapositivas tienen audio, queda `publicada`; si falta alguna, queda `preparacion` («Narración en preparación»). Eso sirve para publicar un borrador sin voz y revisarlo.

| Estado | Qué ve el estudiante |
|---|---|
| `publicada` | Botón «Abrir la clase», duración, comprobaciones y su avance personal |
| `preparacion` | Botón «Ver la clase» y la marca «Narración en preparación» |
| `pendiente` | Tarjeta gris: «Se publica cuando esté lista la clase de la semana N» |
| `recurso` | Botón «Ver el recurso» hacia una presentación, un PDF o un enlace (`estado … --url`) |
| `repaso` | Semana de repaso general, sin lección |

## Fase 4 · Verificar

```bash
T verificar utpl-tec-mi-asignatura
```

Corrija todo error antes de publicar. Luego sirva la carpeta (`python3 -m http.server`) y, si tiene un navegador, revise el índice y la lección de la semana en escritorio y a 390 px de ancho. Escuche al menos tres diapositivas con el docente.

## Fase 5 · Publicar en GitHub

- Repositorio público con el nombre de la convención. En Settings › Pages elija «Deploy from a branch», rama `main` y carpeta raíz (`/root`). La dirección queda en `usuario-u-organizacion.github.io/nombre-del-repositorio/`.
- **Ruta A**: si el repositorio está conectado a la sesión con permiso de escritura, súbalo usted con `git push`.
- **Ruta B**: si no lo está, entregue los archivos y el docente los sube desde la web de GitHub (Add file › Upload files › Commit changes).
- En cada semana nueva cambian solo `index.html`, `curso.json` y la carpeta `semana-NN/`.
- Compruebe la dirección pública desde un teléfono sin sesión iniciada.

## Convertir un repositorio que ya está publicado

Para pasar a la plantilla un repositorio de lecciones narradas que los estudiantes ya usan (por ejemplo, uno hecho antes con `a2-leccion-narrada`):

1. Conecte el repositorio con permiso de escritura, clónelo y cree una marca de respaldo antes de tocar nada: `git tag antes-de-plantilla` y `git push origin antes-de-plantilla`.
2. Arme `curso.json` con los datos del índice actual: títulos, unidades, temas y detalle de cada semana.
3. **Conserve el nombre del repositorio** en `repositorio.nombre`. Cambiarlo rompe la dirección de GitHub Pages que ya tienen los estudiantes; el verificador solo lo avisa.
4. Para no reiniciar lo que ya funciona: en `contador`, ponga `espacio` y `clave` con los del contador anterior, para que siga sumando, y `desfase` si el índice anterior sumaba una cantidad fija al valor del servicio. Si había puerta con código, ponga en `puerta` la misma `apps_script_url`, el mismo `prefijo` y `codigo_docente`, y en `clave_navegador` el nombre con que el índice anterior guardaba el código (por ejemplo `tsd_codigo`), para que nadie tenga que volver a escribirlo.
5. `T crear curso.json --salida <clon> --foto foto.jpg` sobre el mismo clon, y luego `T semana <clon> --semana N --origen <clon>/semana-NN` para cada semana. La lección se adapta en su lugar, sin perder diapositivas, audio ni PDF.
6. Corrija con `T estado` los detalles especiales de alguna semana, verifique, muestre el resultado al docente y solo entonces haga `git push`.

## Puerta con código individual (opcional, nivel experto)

Viene desactivada (`"puerta": {"activa": false}`). Mide qué estudiantes entran a cada semana sin publicar datos personales.

1. Pida la lista de estudiantes, una persona por línea, y genere los códigos con `T codigos lista.txt --prefijo ABC --salida privado/`. El archivo `mapa_privado_NO_COMPARTIR.csv` se entrega solo al docente y **nunca** entra al repositorio; el verificador lo detecta si aparece.
2. El docente crea una Hoja de Google y pega `herramientas/AppsScript_Registro.gs` en Extensiones › Apps Script, con su `PREFIJO` y su `CODIGO_DOCENTE`. Lo implementa como aplicación web (Ejecutar como: yo · Acceso: cualquier persona) y **ejecuta una vez `configurarHoja()` y la autoriza**; sin ese paso no se registra nada. Después pega los códigos de `codigos_validos.csv` en la pestaña `codigos`.
3. En `curso.json`, ponga `activa: true` y `apps_script_url` con la URL que termina en `/exec`. Regenere el índice y verifique.
4. Los códigos se comunican por un anuncio del EVA.

## Reglas

- El índice no se edita a mano. Todo cambio pasa por `curso.json` y se regenera; así ningún valor, como la URL del Apps Script, se pierde al regenerar.
- La identidad del repositorio es fija y todos los repositorios son iguales. No agregue decoración por asignatura. Las diapositivas conservan el diseño que elija el docente.
- No invente datos del docente, referencias ni enlaces. Lo dudoso se pregunta.
- Las carpetas de semana llevan dos dígitos (`semana-03`).
- Cada lección lleva subtítulos y texto alternativo en todas las diapositivas.
- No se genera paquete SCORM salvo que el docente lo pida.
- Ningún archivo supera los 95 MB, y ningún dato personal de estudiantes entra al repositorio.
