# Despliegue

GoGaming se despliega en **una VM gratuita de Oracle Cloud** (Always Free) con Docker Compose.
Todo va en un solo dominio, con HTTPS automático:

```
Internet ──443──▶ Caddy (web) ──/api, /oauth2, /login/oauth2, /swagger-ui──▶ backend (api:8081) ──▶ MariaDB (db)
                      └── resto de rutas ──▶ frontend compilado (SPA)
```

Ficheros: `deploy/docker-compose.yml`, `deploy/Caddyfile`, `deploy/web.Dockerfile`, `deploy/.env.example` y `backend/Dockerfile`.
Frontend: `environments.prod.ts` usa `apiUrl: '/api'` (relativa, sin CORS).

> **Es una demo.** Stripe siempre en modo test: con una clave `sk_live_` el backend no arranca (`StripePaymentService.comprobarModoTest`).

## 1. Máquina virtual en Oracle Cloud

1. **Clave SSH** (en tu PC, una sola vez):
   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/oracle_gogaming -C gogaming
   ```
2. **Recomendado: `deploy/oracle-crear-vm.py`.** Crea la red (con los puertos 22, 80 y 443 abiertos) y la VM, y reintenta solo cuando hay *Out of capacity*, que es lo habitual en Madrid. Necesita `pip install oci` y una API key en `~/.oci/config` (consola → perfil → *Tokens and keys* → *Add API key*). Oracle limita las peticiones de creación: con `--intervalo 120` (una cada 2 min) evita los 429.
   ```bash
   python deploy/oracle-crear-vm.py --intervalo 120
   ```
   A mano, desde la consola de Oracle → **Compute → Instances → Create instance**:
   - Imagen: **Canonical Ubuntu 24.04** (la variante aarch64 se elige sola con la forma ARM).
   - Forma: **VM.Standard.A1.Flex** (Ampere), 2 OCPU y 12 GB como máximo (es el límite gratuito).
   - Red: la VCN por defecto, en una subred pública y con **IP pública asignada**.
   - SSH: pega el contenido de `~/.ssh/oracle_gogaming.pub`.
   - Si sale *Out of capacity*: prueba otro *availability domain* o inténtalo más tarde. Es habitual.
3. **Abrir los puertos 80 y 443** (hay dos cortafuegos):
   - Consola → la VCN → *Security Lists* → *Default* → **Add Ingress Rules**: origen `0.0.0.0/0`, TCP, puertos `80,443`.
   - Dentro de la VM (las imágenes de Oracle traen iptables cerrado):
     ```bash
     sudo iptables -I INPUT 6 -m state --state NEW -p tcp -m multiport --dports 80,443 -j ACCEPT
     sudo netfilter-persistent save
     ```
4. Conectarse: `ssh -i ~/.ssh/oracle_gogaming ubuntu@IP_PUBLICA`

## 2. Dominio gratuito (DuckDNS)

1. Entra en https://www.duckdns.org (con GitHub o Google) y crea un subdominio, por ejemplo `gogaming-demo`.
2. Pon en *current ip* la IP pública de la VM → `gogaming-demo.duckdns.org`.
3. La IP pública de Oracle no cambia mientras no borres la VM, así que no hace falta el script de actualización.

## 3. Instalar y arrancar

En la VM:

```bash
# Docker
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu && exit     # vuelve a entrar por SSH para que se aplique

# Código
git clone https://github.com/Daniel-goga-GIT/gogaming.git && cd gogaming/deploy
cp .env.example .env && nano .env          # DOMAIN y claves NUEVAS (ver sección 4)

# Keystore JWT nuevo (no reutilices el de desarrollo). Misma contraseña que JWT_KEYSTORE_PASSWORD
mkdir -p certs
docker run --rm -v "$PWD/certs:/certs" eclipse-temurin:21-jre keytool -genkeypair -alias jwt-keypair \
  -keyalg RSA -keysize 2048 -storetype JKS -keystore /certs/jwt.jks -storepass 'CONTRASEÑA' \
  -validity 3650 -dname "CN=GoGaming"
sudo chown 10001 certs/jwt.jks && chmod 400 certs/jwt.jks   # lo lee el usuario del contenedor

# Arrancar (la primera vez compila backend y frontend: unos minutos)
docker compose up -d --build
docker compose logs -f api                  # esperar a "Started GogamingApplication"
```

Caddy pide el certificado HTTPS automáticamente en cuanto `DOMAIN` apunta a la VM y el puerto 80 está abierto.

**Actualizar** tras un `git push`: `cd ~/gogaming && git pull && cd deploy && docker compose up -d --build`.

**Copia de la BD:** `docker compose exec db sh -c 'mariadb-dump -u root -p"$MARIADB_ROOT_PASSWORD" gogaming' > copia.sql`

## 4. Claves nuevas para producción

Los repositorios originales eran públicos y algunas claves pasaron por el chat (ver CLAUDE.md). En `deploy/.env` usa claves **nuevas**:

- [ ] `DB_PASSWORD` y `DB_ROOT_PASSWORD`: aleatorias (`openssl rand -base64 24`).
- [ ] `JWT_KEYSTORE_PASSWORD`: la del keystore nuevo.
- [ ] Gmail: contraseña de aplicación nueva (`PASSWORD_EMAIL_SMTP`).
- [ ] Google OAuth: secreto nuevo del cliente.
- [ ] Stripe: claves de **test** (`sk_test_`, `pk_test_`) y el secreto del webhook de producción.
- [ ] OpenRouter: API key nueva.

## 5. Servicios externos

- [ ] **Google Cloud Console** → proyecto `gogaming-oauth2` → Credenciales → «Cliente web 1» → URI de redirección autorizada: `https://DOMAIN/oauth2/callback`.
  En *OAuth consent screen*, si la app está en modo **Testing**, solo pueden entrar los usuarios de prueba: publícala (*Publish app*). Con los permisos básicos (email y perfil) no hace falta la verificación de Google.
- [ ] **Stripe Dashboard** (Sandbox) → Webhooks → endpoint `https://DOMAIN/api/v1/payments/webhook` con los eventos `checkout.session.completed` y `checkout.session.async_payment_succeeded`. Copia su secreto en `STRIPE_WEBHOOK_SECRET` y ejecuta `docker compose up -d`.
- [ ] **Administrador:** regístrate en la web y después:
  ```bash
  docker compose exec db sh -c 'mariadb -u root -p"$MARIADB_ROOT_PASSWORD" gogaming -e "INSERT INTO user_roles (user_id, role_id) SELECT idusuario, 1 FROM usuarios WHERE correo_electronico = \"TU_EMAIL\";"'
  ```

## 6. Comprobación final

- [ ] `https://DOMAIN` carga con candado; se ven la franja de demo, el catálogo, el buscador y las fichas, y la consola del navegador no muestra errores.
- [ ] Registro y login con 2FA (llega el email). Login con Google (vuelve a `/login/google` y entra).
- [ ] Pago con `4242 4242 4242 4242`: se crea el pedido, baja el stock y llega el email. En Stripe, el webhook responde 200.
- [ ] Dashboard de admin: funciona con el admin y un usuario normal no puede entrar.
- [ ] Una ruta interna recargada con F5 (por ejemplo `/ratones`) carga, no da 404.
- [ ] `https://DOMAIN/swagger-ui-custom.html` responde. Si no se quiere público, desactívalo con `springdoc.api-docs.enabled=false`.

## Notas

- Oracle puede recuperar las instancias Always Free que considera inactivas: si llega un aviso por email, revisa la consola.
- Pendiente de valorar: `spring.jpa.hibernate.ddl-auto=update` es cómodo, pero en producción lo profesional es usar migraciones (Flyway).
