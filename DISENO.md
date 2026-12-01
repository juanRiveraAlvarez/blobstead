# Servidor de archivos casero — Documento de diseño

> Estado: borrador de alcance con las decisiones de versiones y borrado cerradas
> (2026-11-30). Objetivo: fijar fases, modelo de datos y protocolo antes de escribir
> código.

## 1. Objetivo

Servidor de archivos auto-hospedado en LAN, con un servidor FastAPI y clientes CLI,
para almacenar y replicar archivos **inmutables** (fotos, música, libros, documentos
de archivo).

El proyecto tiene dos motivaciones:

1. **Utilidad**: conservar y respaldar archivos personales en hardware propio.
2. **Aprendizaje y portafolio**: practicar servidores, redes, bases de datos,
   contenedores y diseño de protocolos. El repo se publicará para que otros puedan
   auto-hospedarlo.

Consecuencia de lo anterior: las decisiones deben ser **explicables y documentadas**,
no solo funcionales. Un `docs/protocol.md` claro vale tanto como el código.

## 2. Contexto de hardware

| Componente | Situación |
|---|---|
| CPU | Xeon de 2009 |
| RAM | 16 GB DDR3 |
| Almacenamiento | 500 GB (disco de servidor de empresa, con muchos años de uso) |
| SO | Debian 13 (trixie) |
| Red | Solo LAN. Sin exposición a internet |

Notas:

- El CPU y la RAM sobran para FastAPI. El cuello de botella es el disco y la red.
- **500 GB es el límite real del proyecto.** Fotos + FLAC + libros lo llenan rápido
  y no deja espacio para respaldos. Un disco moderno de 4 TB es la mejor inversión.
- El disco es viejo: asumir que fallará. **RAID no es respaldo.**
- Consumo: un servidor de esa época puede estar en 120–200 W en idle
  (~1.300 kWh/año). Medir con wattímetro antes de decidir que corra 24/7.
- El servidor está offline salvo para instalar paquetes. Las dependencias deben
  resolverse desde otra máquina (`uv lock`, ruedas descargadas, `podman save`).

## 3. Alcance

### Dentro del alcance

- Almacenamiento content-addressed de archivos inmutables.
- **Versiones por archivo**: la más reciente por defecto y el historial accesible.
- Subida reanudable, descarga con `Range`, listado y **ocultación** (sin borrado de
  contenido).
- Sincronización entre varios clientes vía changelog con cursor.
- Detección de duplicados por hash (dedup).
- Verificación de integridad (`fsck`).
- Cliente CLI.
- **Purga manual de admin** (`blobstead purge`) como única vía de borrado real.
- Postgres sobre Podman (objetivo de aprendizaje).

### Fuera del alcance

- Borrado automático de contenido: no hay GC. La purga es siempre manual y explícita.
- Resolución automática de conflictos de contenido: cada edición crea una versión y
  el servidor no hace merge.
- Sincronización bidireccional con merge (tipo Dropbox).
- UI web, apps móviles.
- Acceso desde internet.
- Transcodificación de audio/video, thumbnails (posible fase futura).
- Multiusuario con permisos finos y cuotas (posible fase futura).

## 4. Modelo conceptual

### 4.1 Hash = identidad del contenido

Un hash (SHA-256) es una huella digital de los bytes de un archivo:

- Determinista: el mismo contenido produce siempre el mismo hash.
- Sensible: cambiar un solo byte produce un hash completamente distinto.
- Unidireccional: no se puede reconstruir el contenido a partir del hash.
- Resistente a colisiones: en la práctica, dos contenidos distintos no comparten hash.

Por eso el hash es la **identidad** de un archivo, no su nombre.

### 4.2 Blob, Entry y Versión

| Concepto | Qué es | Identidad | ¿Mutable? |
|---|---|---|---|
| **Blob** | Contenido puro, sin nombre | `sha256` | Nunca |
| **Entry** | Archivo lógico: un path con historia | `id` interno | Sí (renombrar, ocultar) |
| **Versión** | Contenido de una entry en un momento | `(entry_id, number)` | Nunca |

Un blob es "la cosa"; una entry es "la ficha del catálogo"; una versión es "una foto
de esa ficha en una fecha". La entry tiene un `id` estable: renombrarla no rompe el
historial. La versión actual es la que se ve por defecto; las anteriores quedan
accesibles por número. Varias versiones pueden apuntar al mismo blob (dedup).

### 4.3 Dedup

Si dos archivos tienen el mismo contenido, comparten el mismo blob. Subir un archivo
que el servidor ya tiene cuesta **cero bytes de transferencia**: el cliente pregunta
por el hash y el servidor responde "ya lo tengo".

### 4.4 Layout en disco

```
data/
  blobs/ab/cd/abcd1234...        # contenido, direccionado por hash (fanout)
  library/fotos/2026/playa.jpg   # hardlink de solo lectura al blob
```

El fanout (`ab/cd/`) evita directorios con cientos de miles de entradas.

`library/` es un árbol legible hecho con **hardlinks**: mismos inodos, cero bytes
extra. Permite recuperar archivos con `ls` aunque la aplicación no exista.
Es de **solo lectura**: editar un archivo in-place modificaría el blob compartido.
Muestra únicamente la **versión actual** de cada entry; el historial se consulta por
API. Al ser una proyección, se puede borrar y reconstruir sin pérdida.

### 4.5 Inmutabilidad y append-only

El contenido de un blob nunca cambia. "Editar" un archivo significa crear una
**versión nueva** que apunta a un blob nuevo (o al mismo blob, si el contenido no
cambió). La versión anterior no se modifica. Esto elimina los conflictos de contenido:
solo queda el conflicto de **nombres** (dos clientes declaran la misma ruta), que se
resuelve con `409` y una decisión explícita (`--force`, `--keep-both` o saltar).

Ocultar una entry tampoco borra nada: solo la saca del catálogo. El contenido y las
versiones siguen en el servidor. Por eso el sistema es **append-only**: se añade
contenido y versiones, no se reescribe lo anterior. La única excepción es la purga
manual de admin, que se hace con una herramienta aparte y deja rastro.

## 5. Arquitectura

```
┌──────────────┐        HTTP/JSON (LAN)        ┌──────────────────────┐
│  Cliente CLI │ ────────────────────────────► │  FastAPI (uvicorn)   │
│  (Python)    │ ◄──────────────────────────── │  systemd             │
└──────────────┘                               └──────────┬───────────┘
                                                          │
                                     ┌────────────────────┼────────────────────┐
                                     │                    │                    │
                              ┌──────▼──────┐     ┌───────▼───────┐   ┌────────▼────────┐
                              │  Postgres   │     │ data/blobs/   │   │ data/library/   │
                              │  (Podman)   │     │ (contenido)   │   │ (hardlinks)     │
                              └─────────────┘     └───────────────┘   └─────────────────┘
```

- **Un solo proceso uvicorn.** El cuello de botella es el disco.
- Sin Docker Compose, sin Celery, sin Redis, sin microservicios.
- Postgres corre en Podman vía **Quadlet** (systemd), rootless, publicado solo en
  loopback.

## 6. Modelo de datos

```sql
clients(id uuid pk, name text unique, token_hash text not null,
        created_at, last_seen_at, last_seq bigint, revoked_at)

blobs(sha256 text pk check (sha256 ~ '^[0-9a-f]{64}$'),
      size bigint not null check (size >= 0),
      mime text,
      first_seen_at timestamptz not null default now(),
      created_by uuid references clients)

entries(id bigint generated always as identity pk,
        path text not null,
        hidden_at timestamptz,
        hidden_by uuid references clients,
        created_at timestamptz not null default now())

versions(id bigint generated always as identity pk,
         entry_id bigint not null references entries(id),
         number int not null check (number >= 1),
         blob_sha text not null references blobs(sha256),
         size bigint not null,
         mime text,
         mtime timestamptz,
         note text,
         is_current boolean not null default false,
         created_at timestamptz not null default now(),
         created_by uuid references clients,
         unique (entry_id, number))

events(seq bigint generated always as identity pk,
       at timestamptz not null default now(),
       client_id uuid references clients,
       op text not null check (op in ('entry_created', 'version_added',
                                      'entry_renamed', 'entry_hidden',
                                      'entry_unhidden')),
       entry_id bigint,
       version_id bigint,
       path text,
       old_path text,
       blob_sha text,
       number int)

uploads(upload_id uuid pk, client_id uuid references clients,
        sha256 text, size bigint, received bigint,
        expires_at timestamptz)                -- subidas reanudables
```

Restricciones e índices:

- `unique(path) where hidden_at is null`: una sola entry viva por path.
- `unique(entry_id) where is_current`: exactamente una versión actual por entry.
- `versions` es append-only: no se modifica ni se borra una fila.
- `events` no tiene FK a `blobs` ni a `versions`: la historia sobrevive a una purga.
- Índices: `versions(entry_id, number desc)`, `versions(blob_sha)`,
  `entries(path text_pattern_ops)` y `uploads(expires_at)`.

Notas:

- No hay `client_blobs` en v1: era una afirmación del cliente sin endpoint que la
  escribiera. El `fsck` usa un manifest bajo demanda.
- No hay GC. Los blobs no se borran desde la aplicación; la única vía es
  `blobstead purge`, manual y explícita.
- `hidden_at` sustituye a `deleted_at`: ocultar no borra.
- `events` cumple dos funciones: changelog de sincronización (`since=seq`) y
  auditoría. Como no se poda, un cliente puede reproducir desde el principio.
- El `path` se guarda en forma canónica: UTF-8, NFC, separador `/`, sin `..` ni
  segmentos vacíos, sin barra inicial ni final. El servidor rechaza lo no canónico.
- `size` y `mime` en `versions` son una copia de comodidad para listar el historial;
  el tamaño autoritativo sigue siendo el del blob.

## 7. Protocolo

### 7.1 Endpoints

```
POST   /v1/clients                  registro con token de bootstrap
POST   /v1/blobs/exists             {sha256:[...]} -> {present, missing}
POST   /v1/uploads                  {sha256,size} -> {upload_id, offset}
PATCH  /v1/uploads/{id}             Upload-Offset (reanudable)
POST   /v1/uploads/{id}/commit      verifica sha256, promueve a blob (rename atómico)
DELETE /v1/uploads/{id}             cancela una subida abandonada
POST   /v1/entries                  {path, sha256, mtime?} -> entry + versión 1
GET    /v1/entries/{id}             entry + versión actual
PATCH  /v1/entries/{id}             {path, expected_version?}  (renombrar)
DELETE /v1/entries/{id}             {expected_version?}        (ocultar, no borrar)
POST   /v1/entries/{id}/unhide      vuelve a mostrar
POST   /v1/entries/{id}/versions    {sha256, mtime?, note?, expected_version?}
GET    /v1/entries/{id}/versions    ?cursor=&limit=
GET    /v1/entries/{id}/versions/{n}
POST   /v1/entries/{id}/revert      {number, expected_version?}
GET    /v1/entries?prefix=&include_hidden=&cursor=&limit=
GET    /v1/changes?since=&limit=
GET    /v1/blobs/{sha256}           descarga con soporte Range y ETag
HEAD   /v1/blobs/{sha256}           tamaño y ETag sin cuerpo
GET    /health                      DB y espacio libre
GET    /v1/stats                    uso de disco, blobs, versiones
DELETE /v1/clients/{id}             revocar token
```

No existe un endpoint `/sync`: el cliente compone la sincronización con primitivas
simples. Eso hace el protocolo testeable pieza por pieza.

La purga no es un endpoint HTTP: es un comando de admin en el servidor
(`blobstead purge`), porque no debe formar parte del flujo normal de un cliente.

### 7.2 Flujo de sincronización

```
cliente                                    servidor
  |-- GET /v1/changes?since=42 ------------>|
  |<-- [entry_created, version_added,       |
  |     entry_renamed, entry_hidden, ...]   |
  |   aplica: crea/actualiza/renombra/oculta|
  |   descarga los blobs que le faltan      |
  |
  |-- POST /v1/blobs/exists {sha256:[...]}->|
  |<-- {present, missing}                   |
  |-- sube solo lo missing                  |
  |-- POST /v1/entries o .../versions ----->|
  |   guarda since=51 (después de aplicar)  |
```

Propiedades:

- **Idempotente**: correr `blobstead sync` muchas veces no daña nada.
- **El servidor asigna `seq` y timestamps**: el reloj de los clientes no importa.
- **El cliente nunca afirma la verdad**: el servidor verifica hashes.

### 7.3 Manifest completo

El manifest (lista de todo lo que el cliente tiene) **no** se usa en el flujo normal:
es O(n) en tamaño y el cliente puede mentir. Se reserva para `blobstead fsck --full`,
reconciliación completa y reparación.

### 7.4 Subida segura

1. Escribir a `data/tmp/<upload_id>`.
2. `fsync` del archivo.
3. Verificar SHA-256.
4. `fsync` del directorio y `rename()` atómico a `data/blobs/ab/cd/...`.
5. Insertar la fila en `blobs` **después** del rename.

Nunca dejar un archivo parcial en el blob store. Matar el proceso a mitad de subida
no debe dejar basura ni archivos corruptos. El offset de reanudación se reconcilia
con el tamaño real del tmp, no solo con la DB. Los uploads expirados y los tmp
abandonados se limpian automáticamente: no son contenido del archivo.

## 8. Operación

### 8.1 Postgres en Podman (Debian 13)

- Usar **Quadlet** (`/etc/containers/systemd/postgres.container`), no
  `podman generate systemd` (deprecado).
- Rootless con `loginctl enable-linger`.
- `PublishPort=127.0.0.1:5432:5432` — nunca exponer Postgres en la LAN.
- Fijar el digest de la imagen y guardarla con `podman save`/`podman load`.
- Respaldo con `pg_dump` programado, no copiando el volumen.
- La app debe fallar con un error claro si la DB no está disponible.

### 8.2 Instalación offline

- `uv lock` y ruedas descargadas desde otra máquina.
- `uv pip install --offline` o `pip download -d wheels/`.
- `apt-cacher-ng` en otra máquina si se reinstala seguido.

### 8.3 Respaldos

- `pg_dump` primero, snapshot de `data/blobs` después. Así el dump nunca referencia
  un blob que aún no existía en el snapshot.
- `restic` a un disco USB externo. No se respalda `library/`: es una proyección y se
  reconstruye.
- Copia offsite de las fotos (son irreemplazables).
- Prueba de restauración periódica: un backup no probado no es un backup.
- El servidor no es el respaldo: es la copia principal. El respaldo vive fuera.
- Sin GC y con versiones, el disco solo crece. La purga manual y una alerta al 80 %
  son la válvula de escape.

## 9. Fases

### Fase 0 — Base

Repo único (`server/`, `client/`, `docs/`, `tests/`), Debian 13 + systemd,
Postgres en Quadlet, migraciones con Alembic, auth por token, `/health`.

**Hecho cuando:** se reinicia el servidor y todo vuelve a levantarse solo.

### Fase 1 — Primitivas de transferencia y versiones

Blobs, subidas reanudables, entries, versiones, ocultar/restaurar, purga manual,
descarga con `Range`, CLI `blobstead put/get/ls/rm/versions/restore/purge`. El
esqueleto de `docs/protocol.md` empieza aquí.

**Hecho cuando:** subo 20 GB, corto la red, retomo sin empezar de cero; el hash
coincide; matar el proceso no deja basura; edito un archivo y la versión anterior
sigue accesible; ocultar no borra el contenido.

### Fase 2 — Protocolo de sincronización

`changes?since=`, `blobs/exists`, CAS con `expected_version`, paginación del
changelog, `blobstead sync` idempotente, manejo de `409`.

**Hecho cuando:** dos clientes convergen al mismo estado corriendo `blobstead sync` en
cualquier orden; un cliente offline una semana se pone al día con un comando; dos
ediciones concurrentes no pierden ninguna versión.

### Fase 3 — Robustez

`blobstead fsck` (manifest completo), verificación periódica de integridad, `--dry-run`,
reparación desde otro cliente, logs estructurados, `stats`.

**Hecho cuando:** borro un blob a mano y `blobstead fsck` lo detecta y lo repara desde
otro cliente; `stats` avisa del espacio usado.

### Fase 4 — Portafolio

`docs/protocol.md` pulido, tests que simulan particiones y clientes desincronizados,
README con instalación, licencia.

**Hecho cuando:** alguien más puede levantar el proyecto siguiendo el README.

## 10. Riesgos

| Riesgo | Mitigación |
|---|---|
| Disco de 500 GB lleno | Alerta al 80 %, rechazo con `507`, purga manual, disco de 4 TB |
| Versiones + no GC hacen crecer el disco | Medir uso por entry, `stats`, purga explícita |
| "Ocultar" no es borrar | Documentarlo; purga manual o cifrado si se necesita garantía |
| Purga manual mal hecha | `blobstead purge` en orden correcto, `fsck` después |
| Disco viejo falla | Respaldos restic + offsite + prueba de restauración |
| El servidor se apaga solo | Medir consumo/temperatura, limpieza, pasta térmica |
| Scope creep hacia "mi propio Drive" | Este documento es la defensa |
| Postgres no levanta tras reboot | Quadlet + healthcheck + test de reinicio |

## 11. Decisiones cerradas y abiertas

### Cerradas el 2026-11-30

1. **Versiones**: cada edición crea una versión nueva; la actual se ve por defecto y
   el historial queda accesible.
2. **Borrado**: la aplicación nunca borra contenido. "Eliminar" = ocultar. La purga
   es manual (`blobstead purge`). Los tmp y uploads expirados se limpian solos.
3. **Autoridad**: DB para metadatos, filesystem para contenido, `library/` como
   proyección reconstruible.
4. **Cliente**: guarda solo la versión actual por defecto; `--keep-history` opcional.
5. **Ocultar**: por entry completa, no por versión.
6. **Path recreado**: entry nueva; restaurar la vieja es explícito.
7. **Revertir**: crea versión nueva, no mueve el puntero.
8. **CAS**: `expected_version` opcional.
9. **Purga**: herramienta manual de admin.
10. **`library/`**: solo la versión actual.
11. **Metadatos**: se guarda `mtime`.

### Abiertas

1. **Autenticación**: bearer token primero; firmas ed25519 en una fase futura.
2. **Ingesta**: `put` explícito; `sync` unidireccional y `mirror` como comando
   separado.
3. **TLS**: HTTP en claro en LAN por ahora; evaluar TLS autofirmado más adelante.
4. **Ocultar por versión**: no en v1; evaluar si aparece la necesidad.
5. **Cifrado en reposo**: fuera de alcance por ahora.

## 12. Glosario

| Término | Significado |
|---|---|
| **Blob** | Contenido de un archivo, identificado por su hash |
| **Entry** | Archivo lógico con historia; tiene un `id` estable |
| **Versión** | Contenido de una entry en un momento; la actual se marca con `is_current` |
| **Actual** | La versión que se ve por defecto (`is_current`) |
| **Oculto** | Entry que no aparece en el catálogo pero cuyo contenido sigue |
| **Purga** | Borrado manual de admin; la única vía de eliminar contenido |
| **Hash** | Huella digital del contenido (SHA-256) |
| **Dedup** | Almacenar una sola copia de contenidos idénticos |
| **Content-addressed** | Almacenamiento donde la dirección se deriva del contenido |
| **Changelog** | Registro ordenado de cambios con un `seq` monotónico |
| **Cursor** | Último `seq` que un cliente ya procesó |
| **Manifest** | Lista completa de lo que un cliente tiene (solo para `fsck`) |
| **Hardlink** | Dos rutas que apuntan al mismo inodo (mismos bytes en disco) |
| **Proyección** | Árbol derivado y reconstruible (`library/`) |
| **Append-only** | Solo se añade; no se reescribe lo anterior |
| **fsck** | Verificación y reparación de integridad |
