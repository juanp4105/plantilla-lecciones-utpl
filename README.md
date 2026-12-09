# Plantilla de repositorios de lecciones narradas UTPL

Herramientas para crear el repositorio de clases narradas de una asignatura de la Universidad Técnica Particular de Loja, con un diseño institucional común: azul `#004270`, amarillo `#FEBE10`, Montserrat y Roboto, y el logo institucional. Cada repositorio tiene un índice con una tarjeta por semana, desde el que el estudiante entra a la lección narrada de esa semana. Se publica en GitHub Pages.

Las usa la skill de Claude `repositorio-lecciones-utpl` (copia en `skill/SKILL.md`), junto con las skills `a2-leccion-narrada` y `a2-narracion-elevenlabs`.

## Contenido

| Archivo | Para qué |
|---|---|
| `herramientas/utpl_repo.py` | Crea el repositorio desde `curso.json`, monta cada semana, recorta la foto del docente, verifica y genera códigos para la puerta opcional |
| `herramientas/reproductor.css` | Estilos del reproductor de cada lección |
| `herramientas/utpl-logo.png` | Logo institucional (utpl.edu.ec/imagen) |
| `herramientas/AppsScript_Registro.gs` | Registro de ingresos con código individual (opcional) |
| `ejemplo/curso.json` | Modelo de ficha del curso |
| `skill/SKILL.md` | Instrucciones de la skill |

## Uso rápido

```bash
python3 herramientas/utpl_repo.py crear ejemplo/curso.json --salida utpl-tec-mi-asignatura --foto foto.jpg
python3 herramientas/utpl_repo.py semana utpl-tec-mi-asignatura --semana 1 --origen "Leccion 1" --leccion-json leccion.json
python3 herramientas/utpl_repo.py verificar utpl-tec-mi-asignatura
```

Requiere Python 3; Pillow y NumPy solo para la foto.

Este repositorio se trasladará a la organización de GitHub de la UTPL cuando esta exista.

Elaborado por Juan Pablo Arrobo Agila, Ph.D., a partir de los repositorios de Semiótica y Técnicas Sonoras Digitales (periodo octubre 2026 – febrero 2027).
