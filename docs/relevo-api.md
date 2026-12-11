# Relevo API · entorno de Cloudflare

Desde el 10-dic-2026 (pedido de Emi: «Arma los tres») la revisión semanal del entorno la hace primero la API de Claude,
con créditos, y la tarea programada de la suscripción «Actualizar entorno Cloudflare» queda de relevo. Es el método de
la skill `api-relevo` de lianfixx/MATRIZ: lo que no necesita criterio lo hace el código sin costo, y el modelo solo
entra cuando algo cambió.

## Las dos vías

| | Vía API (principal) | Tarea de la suscripción (relevo) |
|---|---|---|
| Dónde | `.github/workflows/entorno-api.yml` + `scripts/entorno_api.py` | Tarea «Actualizar entorno Cloudflare» en Claude Code |
| Cuándo | Domingo 11:58 de Ciudad de México (respaldo con el reloj de GitHub, que puede atrasarse horas) o a mano desde Actions | Domingo 11:58 de Ciudad de México |
| Modelo | Ninguno si nada cambió; Haiku 5.5 para decidir si algo importa; Sonnet 5.5 para editar | Sonnet 5.5 |
| Costo | 0 sin cambios; centavos con Haiku; unos 0.10 a 0.30 USD con Sonnet; tope por corrida 0.50 USD | Suscripción |
| Escribe | `docs/configurar-entorno.md`, `docs/referencia.md`, `docs/bitacora.md`, `CHANGELOG.md` y `automatizaciones/entorno-api.json` | Los mismos documentos y la bitácora |

## Qué hace la vía API, en orden

1. **Sin IA, en un trabajo aparte sin permiso de escritura:** `npm view cf version time.modified`, instala `cf` sin
   cuenta ni sesión y prueba `cf auth --help`, `cf auth login --help`, `cf deploy --help`, `cf cli search "list workers"`
   y que `cf auth whoami` responda `"authenticated": false`.
2. **Sin IA:** lee como Markdown las mismas páginas que la tarea (`cf/llms.txt`, `cf/get-started/`, `cf/agents/`,
   `agent-setup/claude-code/`, `agent-setup/codex/`, `workers/platform/limits/`, `workers-ai/platform/pricing/`) y las
   entradas de los últimos 8 días del changelog que mencionan cf, Workers, D1, KV, R2, Workers AI, Turnstile o precios.
   Calcula una huella de cada fuente y la compara con la de la última revisión que dejó los documentos al día, y la
   versión de `cf` con la anotada en `docs/referencia.md`.
3. **Si nada cambió:** estado `sin_cambios`, costo 0, sin llamar al modelo. Anota la línea semanal en la bitácora.
4. **Si algo cambió y no hay llave:** estado `no_configurado`; no toca los documentos y la tarea de la suscripción hace
   el trabajo completo.
5. **Si algo cambió y hay llave:** si no cambió la versión ni falló un comando, Haiku 5.5 decide si lo nuevo importa
   (si no importa: estado `ok` y línea en la bitácora). Si importa, Sonnet 5.5 propone ediciones exactas de las dos guías,
   la línea de la bitácora y los pendientes. El código las valida antes de escribir: solo esas dos guías, cada texto a
   reemplazar aparece una sola vez, mismos encabezados, tablas completas, la versión nueva anotada, nada de llaves,
   correos ni IDs de cuenta; la bitácora solo crece al final del Historial. Si algo no pasa: estado `fallo`.
6. **Tope:** antes de cada llamada calcula lo más que puede costar; si con eso pasaría `max_usd`, no llama
   (estado `tope`). Precios de `skills/api-relevo/references/modelos-y-costos.md` de la Matriz.
7. El workflow comprueba que solo cambiaron archivos permitidos, corre `python3 ia/verificar.py ci`, hace commit y push
   a `claude/adoring-gauss-sd3kbr`. Los estados que no dejan los documentos al día solo se guardan cuando cambian, para
   no llenar el historial.

## Estado de cada corrida

`automatizaciones/entorno-api.json` lo escribe solo el script (público: sin textos de las páginas ni datos de cuenta):

| Campo | Qué es |
|---|---|
| `fecha` | Día de la corrida (Ciudad de México) |
| `estado` | `sin_cambios`, `ok`, `no_configurado`, `fallo` o `tope`. Solo `sin_cambios` y `ok` dejan la documentación al día |
| `motivo` | Por qué no quedó al día (vacío si quedó) |
| `version` / `version_docs` | Versión de `cf` en npm y la anotada en `docs/referencia.md` al empezar |
| `fuentes`, `changelog`, `cf` | Huellas de cada página, entradas y novedades del changelog, fallas de los comandos de `cf` |
| `motivos` | Qué detectó el código como cambio |
| `usos`, `costo_usd`, `max_usd` | Tokens y costo por llamada, total y tope |
| `run_id` | Corrida de GitHub Actions |
| `commit` | Commit del repositorio que se revisó. El commit de la corrida es el que cambia este archivo: `git log -1 -- automatizaciones/entorno-api.json` |
| `base` | Lo que reflejan los documentos (versión, huellas, entradas vistas). Solo avanza con `sin_cambios` u `ok` |

`python3 skills/api-relevo/scripts/costos.py <carpeta>` de la Matriz suma los costos de este archivo.

## Lo que Emi tiene que hacer (una vez)

1. Guardar el secreto **`ANTHROPIC_API_KEY`** en lianfixx/cloudfare: Settings → Secrets and variables → Actions →
   New repository secret. Mientras no exista, la vía API termina en `no_configurado` y la suscripción hace todo.
   Nadie pega la llave en el chat.
2. Agregar **lianfixx/cloudfare a los repositorios de la tarea** «Actualizar entorno Cloudflare». La corrida del
   29-nov-2026 hizo el trabajo pero su push dio 403 porque el repositorio no está entre sus fuentes; ninguna corrida
   semanal ha llegado al repositorio. Sin eso el relevo no puede guardar nada.
3. Pegar al inicio del prompt de la tarea el párrafo de abajo.
4. Recomendado: mover la tarea a una hora después del workflow (por ejemplo domingo 13:58) o hacer que el lanzador de
   la Matriz dispare este workflow antes de las 11:58. Si las dos corren a las 11:58, la tarea lee el estado antes de
   que termine la API y hace el trabajo completo de todos modos.

## Párrafo para la tarea (pegar al inicio del prompt)

> PASO 0 · ¿HACE FALTA ENTRAR? Desde el 10-dic-2026 este trabajo lo hace primero la API (workflow «Entorno Cloudflare (API)», `scripts/entorno_api.py`); tú eres el relevo. Después de clonar, lee `automatizaciones/entorno-api.json`. Si su «fecha» es de hoy o de los 6 días anteriores (hora de Ciudad de México) y su «estado» es «sin_cambios» u «ok», solo verifica: que `npm view cf version` coincida con su «version», que la última línea del «Historial» de `docs/bitacora.md` sea de esa fecha y que `git log -1 -- automatizaciones/entorno-api.json` muestre su commit. Si todo cuadra, no edites nada y termina con una línea: «La API revisó Cloudflare el <fecha> (<estado>, cf <versión>, USD <costo_usd>). Nada que hacer de tu parte.» Si el archivo no existe, es más viejo, su estado es «no_configurado», «fallo» o «tope», o algo no cuadra, haz el trabajo completo como siempre (pasos 1 a 7) y en tu respuesta di el estado y el «motivo» que dejó la API. Si fue «no_configurado», recuérdale a Emi guardar el secreto ANTHROPIC_API_KEY en lianfixx/cloudfare. Si el motivo apunta a un error del script, anótalo en «Pendientes» de la bitácora con el motivo exacto. Nunca edites `automatizaciones/entorno-api.json`: solo lo escribe el script.

## Cómo se mantienen sincronizadas

Las dos vías leen las mismas fuentes, prueban los mismos comandos, editan los mismos archivos y escriben la bitácora con
el mismo formato (`fecha | quién | revisión | versión de cf y qué cambió | pendientes`). Cuando cambie una, cambia la
otra en el mismo trabajo y anótalo en `CHANGELOG.md`:

| Si cambias en la tarea… | …cambia en `scripts/entorno_api.py` |
|---|---|
| Las páginas que lee (paso 2) | `FUENTES` y, para el changelog, `RELEVANTE` y `DIAS_CHANGELOG` |
| Los comandos de `cf` que prueba (paso 3) | `COMANDOS_CF` |
| Qué archivos puede editar o qué deja en «Pendientes» (pasos 4 a 6) | `DOCS`, `S_DOCS` y la lista `permitidos` del workflow |
| El formato de la línea de la bitácora (paso 6) | `linea_bitacora` |

Antes de cerrar un cambio, compara el prompt de la tarea con el script y con este documento: mismas fuentes, mismos
archivos, mismos estados. Cambiar la tarea programada lo hace Emi o una sesión con Emi presente.

## Probar sin gastar

- `python3 -m unittest discover -s scripts -p 'test_*.py'`: decisión, validación y tope, sin red ni API.
- En Actions, «Entorno Cloudflare (API)» → Run workflow con **seco** marcado: lee las fuentes y dice qué haría y
  cuánto costaría como máximo, sin llamar a la API ni guardar nada.
