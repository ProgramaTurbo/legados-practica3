# Spectrum Archive · Sistemas Legados, práctica 3

Curso 2026/2027 · Universidad de Zaragoza · Juan Alejandro Lozano Sánchez.

Interfaz web para consultar la aplicación `DATABASE.BAS` de Mena Software Ltd., originalmente destinada a GW-BASIC/MS-DOS. La carpeta `legacy/` conserva **los seis archivos originales de `Database` sin modificar**, y el contenedor los mantiene en modo de solo lectura.

## Estado de validación

- Archivo RAR extraído y los seis ficheros preservados; `legacy.sha256` permite verificar su integridad.
- Reconocimiento estático del BASIC tokenizado: opciones 4 (información), 3/4 (ordenación por antigüedad) y 6 (listado paginado de 18 filas).
- 16 pruebas unitarias/de contrato HTTP superadas con pantallas de referencia explícitamente simuladas; no son pruebas de ejecución del BASIC. También se verificó la interfaz en Chromium con respuestas simuladas (contador, búsqueda, cinta, consulta vacía, monitor y ancho móvil).
- La ejecución real con PC-BASIC y Docker está **pendiente de validación en una máquina con acceso a los paquetes**. El entorno de preparación no tiene PC-BASIC/Docker y su resolución DNS falla; no se ha desplegado ni publicado todavía el servicio.
- No existe un modo de datos ficticios en la aplicación. Si la lectura del sistema legado falla, la API devuelve un error. No hay lectura directa de `DATOS.DAT` ni `INFORM.DAT` por el código web.

## Arquitectura

`Navegador → FastAPI → wrapper Python (subproceso) → PC-BASIC → DATABASE.BAS original`.

PC-BASIC es un intérprete/emulador compatible con GW-BASIC que expone una API de teclado y pantalla. Es una alternativa a DOSBox + OCR, permitida por la página 2 del enunciado al no modificar la aplicación BASIC. En lugar de reconocer imágenes, el wrapper captura los caracteres visibles de la pantalla emulada (80×25). No consulta variables internas, ni reconstruye el catálogo a partir de sus archivos. La sincronización se hace mediante un hook de PC-BASIC en límites de líneas BASIC identificados durante el análisis; el hook no sustituye instrucciones.

La aplicación usa el número de registro y la opción de antigüedad para recuperar el orden original. No hay otro índice de posición física de las cintas expuesto en el listado.

## Arranque local

Requisitos: Docker y Docker Compose v2. Desde esta carpeta:

```bash
docker compose up --build -d
docker compose ps
curl -fsS http://127.0.0.1:8083/api/status
```

Abrir http://localhost:8083. También puedes lanzar `start.command` en macOS, `start.bat` en Windows o `./start.sh` en Linux. Requieren Docker ya instalado y arrancado. El puerto puede cambiarse creando `.env` a partir de `.env.example`.

## GitHub y producción

Se recomienda un repositorio **privado**, porque los materiales docentes y el software legado pueden estar sujetos a derechos de distribución. No subir credenciales ni tokens. En el Mac, una vez extraído el ZIP:

```bash
git init -b main
git add .
git commit -m "Implementación práctica 3: wrapper de GW-BASIC"
gh auth login
gh repo create legados-practica3 --private --source=. --remote=origin --push
```

`gh` es opcional; si no está instalado, se puede crear el repositorio en github.com y configurar `git remote add origin ...` + `git push -u origin main`. GitHub Actions ejecutará pruebas de contrato y la integración real con Docker.

En la MV, usando una credencial autorizada de GitHub (p. ej. clave SSH de despliegue de solo lectura):

```bash
git clone git@github.com:TU_USUARIO/legados-practica3.git
cd legados-practica3
docker compose up --build -d
docker compose ps
docker compose logs --tail=80 web
python3 scripts/smoke.py
```

Para actualizar en el futuro: `git pull --ff-only && docker compose up --build -d`.

### Dominio: legados.alejandrolozano.es

El puerto de la aplicación se publica por defecto **solo en 127.0.0.1:8083**. No se toca ningún servicio existente. Comprueba que 8083 está libre. Si hay un proxy inverso en la misma MV, configura un virtual host para ese subdominio apuntando a `http://127.0.0.1:8083`. Hay ejemplos para Nginx y Caddy en `deploy/`. El ejemplo Nginx solo define HTTP: debe integrarse con el mecanismo HTTPS existente. Si el proxy está en otra máquina, usa una red privada o túnel existente y limita el acceso a su origen; `127.0.0.1` no será alcanzable desde fuera de la MV.

El registro DNS A/AAAA debe resolver al proxy público, o un CNAME al destino del túnel existente, según la infraestructura real. No se necesita publicar puertos de DOS ni crear una base de datos. Para validar:

```bash
curl -fsS https://legados.alejandrolozano.es/api/status
python3 scripts/smoke.py --base https://legados.alejandrolozano.es
```

Si la red universitaria no admite conexiones entrantes, emplea el proxy/túnel que ya tengas autorizado. Antes de abrirlo al público, revisa los derechos de distribución/visualización del material docente y las normas de la universidad. Se recomienda control de acceso o rate limiting en el proxy, según quién vaya a probarlo.

## API

- `GET /api/health`: estado del servicio HTTP; `legacy_verified` indica si alguna consulta ya obtuvo un contador.
- `GET /api/status`: contador leído por la opción 4; se reutiliza el último contador durante hasta 60 s.
- `GET /api/search?mode=name&q=MUGSY`: búsqueda por nombre o subcadena, sin distinguir mayúsculas.
- `GET /api/search?mode=tape&q=A`: cinta exacta; se dividen las referencias múltiples por `-`. `4` no equivale a `45`.

Cada búsqueda ejecuta una sesión aislada, selecciona el orden por antigüedad y pagina hasta obtener exactamente el número de registros anunciado. Si hay una página perdida, duplicada, incompleta o no ordenada, se aborta; no se devuelven resultados parciales como válidos. La UI presenta la captura textual real y la traza de acciones de la última operación.

La aplicación admite una consulta activa por proceso de servidor, utiliza un único worker, no pasa cadenas del usuario al intérprete, no usa un shell y corta la ejecución si excede el tiempo máximo. Las operaciones de escritura del programa original no se invocan. El servicio se ejecuta como usuario sin privilegios, con filesystem de solo lectura y sin capabilities.

## Pruebas

```bash
# Pruebas de contrato: requieren FastAPI y httpx, no PC-BASIC
python -m unittest discover -s tests -v
# Prueba directa de integración real, dentro del contenedor
# Ejecutar solo tras construir la imagen:
docker compose exec -T web python -m app.legacy_worker count
# Prueba completa a través de HTTP (lee el DAT solo como oráculo externo):
python3 scripts/smoke.py
# Integridad del material original:
sha256sum -c legacy.sha256
```

`tests/` contiene un simulador exclusivamente de pruebas de las pantallas con el formato deducido del BASIC. `scripts/smoke.py` contrasta los resultados de la ejecución real con el archivo suministrado, pero no interviene en la aplicación ni es copiado al contenedor. GitHub Actions ejecuta ambos tipos de prueba; si falla la integración, revisar los logs antes de afirmar que el wrapper funciona.

## Referencias

- Enunciado oficial de la práctica 3, páginas 1–2.
- PC-BASIC 2.0.7, documentación y API: https://robhagemans.github.io/pcbasic/doc/2.0/
- Implementación de la API de sesión: https://github.com/robhagemans/pcbasic/blob/v2.0.7/pcbasic/basic/api.py

Los archivos de la carpeta `legacy/` son los suministrados por la asignatura; su presencia en este proyecto no implica una licencia de redistribución pública.
