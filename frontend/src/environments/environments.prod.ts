// Producción: el frontend y el backend se sirven desde el mismo dominio (Caddy reenvía /api al backend),
// así que la URL es relativa y no hace falta CORS. Ver deploy/Caddyfile.
export const environment = {
  production: true,
  apiUrl: '/api'
};
