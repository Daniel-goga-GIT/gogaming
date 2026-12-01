import { Routes } from '@angular/router'
import { Home } from './features/home/home'
import { CATEGORIAS } from './core/catalogo';

import { authGuard } from './core/guards/auth-guard';
import { authGuardLogin } from './core/guards/auth-login';

// Solo la portada va en el bundle inicial; el resto de páginas se descargan al visitarlas (lazy loading).
export const routes: Routes = [
  { path: '', component: Home },
  { path: 'dashboard', loadComponent: () => import('./features/dashboard/dashboard').then(m => m.Dashboard), canActivate: [authGuard] },
  { path: 'twofactor', loadComponent: () => import('./features/twofactor/twofactor').then(m => m.Twofactor) },
  { path: 'about', loadComponent: () => import('./features/about/about').then(m => m.About) },
  { path: 'aviso-legal', loadComponent: () => import('./features/legal/legal').then(m => m.Legal) },
  { path: 'buscar', loadComponent: () => import('./features/buscar/buscar').then(m => m.Buscar) },
  { path: 'login', loadComponent: () => import('./features/login/login').then(m => m.Login) },
  { path: 'register', loadComponent: () => import('./features/register/register').then(m => m.Register) },
  // Vuelta del login con Google. No puede ser /oauth2/callback: esa ruta es del backend y en producción comparten dominio.
  { path: 'login/google', loadComponent: () => import('./features/oauth-callback/oauth-callback').then(m => m.OAuthCallback) },

  // Catálogo: un listado por categoría (/ratones, /teclados, ...) y una ficha común.
  ...CATEGORIAS.map(c => ({
    path: c.ruta.slice(1),
    loadComponent: () => import('./features/productos/listado/listado-productos').then(m => m.ListadoProductos),
    data: { categoria: c.slug },
  })),
  { path: 'productos/:categoria/:id', loadComponent: () => import('./features/productos/detalle/detalle-producto').then(m => m.DetalleProducto) },

  // Carrito y pagos
  { path: 'cesta', loadComponent: () => import('./features/cart/cart').then(m => m.Cart) },
  { path: 'pago-completado', loadComponent: () => import('./features/pago-completado/pago-completado').then(m => m.PagoCompletado), canActivate: [authGuardLogin] },

  // Perfil
  { path: 'me', loadComponent: () => import('./features/me/me').then(m => m.Me), canActivate: [authGuardLogin] },

  // Errores
  { path: 'forbidden', loadComponent: () => import('./features/forbidden/forbidden').then(m => m.Forbidden) },
  { path: '**', loadComponent: () => import('./features/error404/error404').then(m => m.Error404) }
]
