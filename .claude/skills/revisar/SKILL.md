---
name: revisar
description: Ejecuta todas las comprobaciones de GoGaming (backend con ./mvnw verify, frontend con build, tests e i18n, y tests del servidor MCP) y resume los fallos. Usar antes de un commit o cuando el usuario pida revisar o comprobar el proyecto.
---

# /revisar: comprobación completa de GoGaming

Ejecuta las comprobaciones del proyecto y entrega un resumen corto **en español**. No corrijas nada salvo que el usuario lo pida: este comando solo informa.

## 1. Preparación

- Raíz del repositorio: el directorio del proyecto (`backend/`, `frontend/`, `mcp-server/`).
- Comprueba si Docker está disponible con `docker info --format '{{.ServerVersion}}'`.
  - Si responde: en el backend se usa `./mvnw verify` (unitarios + integración con Testcontainers).
  - Si falla: usa `./mvnw test` (solo unitarios) y en el resumen indica que **faltan los tests de integración** porque Docker Desktop está cerrado.
- Si falta `node_modules` en `frontend/` o en `mcp-server/`, ejecuta antes `npm ci` en esa carpeta.

## 2. Comprobaciones

Lanza en segundo plano las comprobaciones que no dependen entre sí y espera a que terminen todas. Guarda la salida de cada una en un fichero del scratchpad para leer solo lo necesario.

| Comprobación | Carpeta | Comando |
|---|---|---|
| Backend | `backend/` | `./mvnw -q -B verify` (o `./mvnw -q -B test` sin Docker) |
| Build frontend | `frontend/` | `npm run build` |
| Tests frontend | `frontend/` | `npm run test:ci` |
| Traducciones | `frontend/` | `npm run i18n:check` |
| Servidor MCP | `mcp-server/` | `npm test` |

Notas:
- `npm run build` y `npm run test:ci` compilan el mismo código: pueden ir en paralelo, pero si el PC va lento ejecútalos uno detrás de otro.
- El build del frontend da hoy un **aviso conocido**: el bundle inicial supera el presupuesto de 500 kB. Si solo sale ese aviso, cuenta como correcto y menciónalo en una línea.
- No toques `backend/.env` (un hook lo bloquea). Si un test falla por una variable de entorno, dilo y que el usuario la añada.

## 3. Resumen

Primero, una tabla con una línea por comprobación: ✅ correcto, ⚠️ correcto con avisos o ❌ fallo, más el dato clave (por ejemplo, «34 tests, 0 fallos» o «2 claves sin traducir»).

Debajo, solo para lo que haya fallado:
- El test o fichero exacto (`ruta:línea` si se conoce) y el mensaje de error resumido en 1-2 líneas.
- La causa probable, si se ve clara.
- No pegues logs enteros: como mucho 10 líneas por fallo.

Termina con una frase: «Todo correcto, se puede hacer commit» o «Hay N fallos que arreglar antes del commit».
