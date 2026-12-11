# Cambios

## 2026-12-10 · Entorno Cloudflare por API: no_configurado

- Agente: GitHub Actions (scripts/entorno_api.py)
- Solicitud: tarea semanal «Actualizar entorno Cloudflare» por la API (pedido de Emi, «Arma los tres», 10/12/2026; ver docs/relevo-api.md).
- Cambios: La vía API no actualizó los documentos (no_configurado: falta el secreto ANTHROPIC_API_KEY en lianfixx/cloudfare). Hace el trabajo la tarea de la suscripción.
- Archivos: `automatizaciones/entorno-api.json`, `CHANGELOG.md`
- Verificación: no ejecutado (sin cambios en los documentos)
- Pendiente: relevo de la suscripción

## 2026-12-10 · Vía API de la revisión semanal de Cloudflare

- Agente: Claude Code (subagente, claude-opus-5-5)
- Solicitud: Emi, 10/12/2026, en chat: «Arma los tres» (pasar a la API de Claude, con la suscripción solo de relevo, las tareas semanales de radar de video, X y Cloudflare). Este cambio cubre Cloudflare.
- Cambios: workflow `entorno-api.yml` (manual con `seco` y `max_usd`, y domingo 11:58 de Ciudad de México como respaldo) con dos trabajos: `cf` instala el CLI sin cuenta y prueba sus comandos de solo lectura sin permiso de escritura; `revisar` lee las mismas páginas y el changelog que la tarea, compara huellas y solo si algo cambió llama a Haiku 5.5 y Sonnet 5.5, valida las ediciones en código, respeta el tope y sube a esta rama. Estado público en `automatizaciones/entorno-api.json` (lo escribe solo el script). `docs/relevo-api.md` explica las dos vías, cómo mantenerlas sincronizadas y el párrafo para la tarea. Bitácora: hallazgo de que el push de la tarea da 403 y pendientes para Emi. La tarea programada no se cambió.
- Archivos: `.github/workflows/entorno-api.yml`, `scripts/entorno_api.py`, `scripts/test_entorno_api.py`, `docs/relevo-api.md` (nuevos); `docs/bitacora.md`, `CHANGELOG.md`.
- Verificación: `python3 -m unittest discover -s scripts -p 'test_*.py'` → aprobado (28); `python3 -m unittest discover -s ia -p 'test_*.py'` → aprobado; corrida local de `revisar` sin red → `fallo` con motivo, como se espera; corrida real en Actions → no ejecutado (la prueba Emi o la sesión principal).
- Pendiente: secreto `ANTHROPIC_API_KEY`, agregar el repositorio a la tarea y pegar el párrafo (ver «Pendientes» de `docs/bitacora.md`).

## 2026-11-25 · Control automático entre IA (registro y secretos)

- Agente: claude.ai (sesión en la nube desde Claude in Chrome, claude-opus-5-5)
- Solicitud: Emi, 25/11/2026, en chat: instalar los frenos del protocolo común donde faltan («sí»), a partir de la auditoría del Guardián de la Matriz (`lianfixx/MATRIZ`, `docs/GUARDIAN.md`).
- Cambios: control ligero del protocolo común, el mismo que usan X, TikTok, LinkedIn, Instagram y REDES. `ia/verificar.py` (`inicio` y `ci`) y el workflow `control-ia.yml`: en cada push, registro con «Agente:» y revisión de lo agregado (llaves, contraseñas, CURP, tarjetas, archivos de credenciales). No instala hooks ni cambia las reglas propias de este repositorio. Se crea `CHANGELOG.md` como registro común; el registro propio del proyecto sigue igual.
- Archivos: `ia/verificar.py`, `ia/test_verificar.py`, `.github/workflows/control-ia.yml`, `ia/PROTOCOLO.md` (copia 1.1.0), `ia/REGLAS.md`, `AGENTS.md`, `CHANGELOG.md` (nuevo).
- Verificación: `python3 -m unittest discover -s ia -p 'test_*.py'` → aprobado (5); `python3 ia/verificar.py ci` sobre este commit → aprobado.
- Pendiente: ninguno.

