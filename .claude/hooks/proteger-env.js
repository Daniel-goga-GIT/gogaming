#!/usr/bin/env node
// Hook PreToolUse: impide que Claude edite los ficheros de secretos del backend
// (backend/.env, backend/.env.produc...). La plantilla .env.example sí se puede editar.
let entrada = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', (trozo) => (entrada += trozo));
process.stdin.on('end', () => {
  let ruta = '';
  try {
    const datos = JSON.parse(entrada);
    const params = datos.tool_input || {};
    ruta = params.file_path || params.notebook_path || '';
  } catch {
    process.exit(0); // entrada inesperada: no bloquear
  }

  const normalizada = ruta.replace(/\\/g, '/').toLowerCase();
  const nombre = normalizada.split('/').pop();
  const esSecreto =
    /(^|\/)backend\/\.env(\.[^/]+)?$/.test(normalizada) && nombre !== '.env.example';

  if (esSecreto) {
    process.stdout.write(
      JSON.stringify({
        hookSpecificOutput: {
          hookEventName: 'PreToolUse',
          permissionDecision: 'deny',
          permissionDecisionReason:
            `Bloqueado por .claude/hooks/proteger-env.js: ${nombre} contiene secretos y solo lo edita el usuario. ` +
            'Si hace falta una variable nueva, añádela a backend/.env.example y pide al usuario que la copie.',
        },
      }),
    );
  }
  process.exit(0);
});
