# Memoria compartida entre agentes (`.agents/`)

Este repositorio usa un sistema de memoria persistente para agentes. Su objetivo es que
distintos agentes (distintos modelos, distintas sesiones, distintos roles) mantengan la
coherencia del proyecto sin compartir contexto en memoria.

**Si eres un agente y estás leyendo esto: sigue el protocolo de lectura antes de tocar
nada, y el protocolo de escritura antes de terminar.**

> **Dónde vive `.agents/`:** en este repositorio público la carpeta no se versiona. El
> estado y el log viven en un repositorio privado de memoria de agentes y se enlazan
> localmente con un symlink; `.agents` está en `.gitignore`. En un repositorio privado
> sí se puede versionar directamente. Ver la sección 9 para enlazarla a mano.

---

## 1. Principios

1. **La historia es inmutable.** Una entrada nunca se edita ni se borra. Si una decisión
   cambia, se escribe una entrada nueva que la reemplaza (`supersedes`).
2. **Estado y historia están separados.** `STATE.md` dice *dónde estamos ahora* y se
   reescribe. El log dice *cómo llegamos aquí* y no se toca.
3. **Se registra el qué y el porqué, en prosa.** Cada entrada describe qué cambió y por qué,
   con palabras. Nunca se pegan diffs, parches ni bloques de código: `git` ya guarda eso, y
   lo que se pierde con el tiempo es la intención.
4. **Una decisión, un archivo.** Nunca un archivo gigante que acumula todo.
5. **Leer es obligatorio, escribir es obligatorio.** Un log que no se lee no sirve.

---

## 2. Estructura

```
.agents/
├── STATE.md                      # estado actual (mutable, corto)
├── INDEX.md                      # índice cronológico global (una línea por entrada)
├── TEMPLATE-decision.md          # plantilla de entrada
├── EXAMPLE-decision.md           # ejemplo de tono y longitud
└── <agent-id>/
    ├── agent.md                  # ficha de identidad del agente
    └── log/
        └── YYYY-MM-DD-HHMM-slug.md
```

### Qué es `<agent-id>`

Un slug estable que identifica **un rol y su configuración**, no un modelo ni una
conversación. Ejemplos: `arquitecto`, `implementador`, `revisor`.

Tres ejes distintos, tres campos:

| Eje | Campo | Ejemplo |
|---|---|---|
| Quién (rol + instrucciones) | `agent` | `arquitecto` |
| Con qué motor | `model` | `opencode/deepseek-v4.1-flash-free` |
| En qué instancia | `session` | `ses_abc123` |

**Regla: `agent-id` = configuración estable, no instancia.**

- Mismo modelo, mismo rol, otra sesión → **misma carpeta**. Es el mismo agente en otra
  instancia.
- Mismo modelo, rol distinto → **carpetas distintas**. Distinto prompt, distintas decisiones
  esperadas; un `revisor` debe poder contradecir al `arquitecto` y que quede registrado.
- Modelo distinto, mismo rol → **misma carpeta**. La continuidad del rol importa más que el
  motor; el cambio se registra en `model:` de cada entrada y en una entrada `type: change`.
- Mismo rol, instrucciones distintas → **carpeta distinta con sufijo**: `arquitecto-estricto`.

El sufijo se agrega solo cuando cambia la configuración, nunca por cambiar de modelo. El
modelo actual se declara en `agent.md`; el histórico queda en el frontmatter de cada entrada.

### Nombres de archivo

`YYYY-MM-DD-HHMM-<slug>.md`, con slug en kebab-case ASCII, sin acentos ni espacios.

```
2026-11-30-1412-changelog-en-vez-de-manifest.md
```

La hora evita colisiones del mismo día y ordena correctamente al listar.

---

## 3. Protocolo de lectura (inicio de sesión)

En este orden, antes de modificar código o proponer diseño:

1. Leer `.agents/STATE.md`.
2. Leer las últimas ~20 líneas de `.agents/INDEX.md`.
3. Leer el `agent.md` propio (si existe) y el de los agentes mencionados en las entradas
   recientes.
4. Leer una entrada completa **solo** si afecta tu tarea: filtra por tag, por ruta o por id.
   No leas el log entero; es caro y no hace falta.
5. Si vas a tocar un área con decisiones vigentes, léelas antes.

### Regla de no re-litigación

Una decisión con `status: accepted` **no se revierte en silencio**. Si no estás de acuerdo:

- escribe una entrada nueva con `type: reversal` y `status: proposed`;
- explica qué evidencia nueva tienes;
- deja que el humano (o el agente responsable) la acepte.

Nunca deshagas el trabajo de otro agente sin dejar rastro.

---

## 4. Protocolo de escritura

### Cuándo escribir una entrada

- Elegiste entre dos o más opciones viables.
- **Descartaste un enfoque** (el conocimiento negativo es el más valioso).
- Cambiaste el comportamiento de algo, aunque el diff sea de tres líneas.
- Descubriste una restricción del entorno (versión, hardware, comportamiento raro).
- Cambiaste de dirección respecto a una entrada anterior.
- Terminaste una fase o entregaste el trabajo a otro agente.
- Encontraste un bug cuya causa no era obvia.

### Cuándo NO escribir

- Ediciones rutinarias: formato, renombres, typos.
- Conversación de exploración sin decisión.
- Repetir lo que ya dice una entrada anterior.

Si dudas, pregúntate: *¿un agente futuro tomaría una mala decisión si no supiera esto?*
Si la respuesta es no, no escribas.

### Al terminar la sesión

1. Crear la entrada (o entradas) con la plantilla.
2. Agregar una línea a `INDEX.md`.
3. Actualizar `STATE.md` si cambió el estado del proyecto.

---

## 5. Plantilla de entrada

```markdown
---
id: D-0007
date: 2026-11-30T14:12:00-05:00
agent: arquitecto
session: ses_abc123
model: opencode/deepseek-v4.1-flash-free
type: decision          # decision | change | discovery | bug | reversal | handoff
status: accepted        # accepted | proposed | superseded | reverted
tags: [sync, protocolo]
supersedes: null
superseded_by: null
commit: null
---

# Título corto y concreto

## Contexto
Qué situación obligó a decidir. Hechos, no opiniones.

## Decisión
Una o dos frases, en imperativo. "Usar X en lugar de Y."

## Cambios
Qué cambió, en prosa y en pasado. Módulos, archivos o comportamientos afectados, sin pegar
código. Ejemplo: "El cliente ahora calcula el hash antes de subir y omite el envío si el
servidor ya lo tiene. El endpoint de subida devuelve `exists` en ese caso."

## Alternativas
Qué más se consideró y por qué se descartó. **Esta sección es la más importante.**

## Consecuencias
Qué se vuelve fácil, qué se vuelve difícil, qué queda prohibido a partir de ahora.

## Revisar si
Condiciones concretas que reabrirían esta decisión.
```

Máximo ~30 líneas de cuerpo. Si no cabe, son dos decisiones. Ver
`.agents/EXAMPLE-decision.md` para un ejemplo completo.

### Formato de `INDEX.md`

```
| Fecha | ID | Tipo | Título | Agente |
|---|---|---|---|---|
| 2026-11-30 | D-0007 | decision | Changelog en vez de manifest | arquitecto |
```

Se agrega al final, una línea por entrada. Si hay conflicto de merge, se re-agrega la línea.

### Formato de `agent.md`

```markdown
# <agent-id>

- **Modelo actual:** provider/model#variant
- **Rol:** arquitecto | implementador | revisor
- **Alta:** 2026-11-30
- **Fortalezas:**
- **Limitaciones conocidas:**
- **Convenciones que sigue:**
- **Responsable de:** D-0001, D-0004
```

### Formato de `STATE.md`

```markdown
# Estado actual

- **Actualizado:** 2026-11-30 por arquitecto
- **Fase:** 1 — primitivas de transferencia
- **Hecho:**
- **En curso:**
- **Siguiente:**
- **Bloqueos:**
- **Decisiones vigentes:** D-0001, D-0004
```

Máximo una pantalla. Si crece, mueve el detalle a una entrada del log.

---

## 6. Reglas duras

1. **Nunca editar ni borrar** una entrada de otro agente. Se reemplaza con `supersedes`.
2. **Nunca** registrar secretos, tokens, claves, contraseñas ni datos personales.
3. **Nunca** pegar código, diffs ni parches. Se describen en prosa; se pueden nombrar
   archivos, funciones y endpoints.
4. **Siempre** ISO 8601 con zona horaria en `date`.
5. **Siempre** enlazar el commit cuando la decisión ya está implementada.
6. **Nunca** dejar dos entradas `accepted` que se contradigan: la nueva debe marcar la
   anterior como `superseded`.
7. **Un idioma por repositorio.** No mezclar español e inglés en las entradas.
8. `.agents/` **no se versiona en repositorios públicos**: vive en el repo privado de
   memoria y se enlaza con un symlink. En repositorios privados puede versionarse
   directamente. Es documentación, no caché.

---

## 7. Anti-patrones

| Anti-patrón | Síntoma | Corrección |
|---|---|---|
| **El diario** | Una entrada por mensaje o por archivo tocado | Solo cambios con criterio y decisiones |
| **El volcado** | Entradas con diffs o bloques de código pegados | Describir en prosa qué cambió y por qué |
| **El log fantasma** | Se escribe pero nunca se lee | Protocolo de lectura obligatorio |
| **La novela** | Entradas de 200 líneas | Una decisión por archivo |
| **La reversión silenciosa** | Alguien cambia algo sin dejar entrada | `type: reversal` obligatorio |
| **El estado podrido** | `STATE.md` dice fase 2 y el código está en fase 3 | Actualizar al cerrar sesión |
| **La carpeta por sesión** | 40 carpetas del mismo agente | Carpeta = agente, sesión = metadato |

---

## 8. Cómo instalar esto en otro repositorio

1. Copiar este archivo como `AGENTS.md` en la raíz del repo.
2. Elegir dónde vive `.agents/`: versionada en el repo (si es privado) o en el repo
   privado de memoria, enlazada con symlink (si el repo es o será público). En el
   segundo caso, seguir la sección 9.
3. Crear `.agents/STATE.md` y `.agents/INDEX.md` con las plantillas de la sección 5.
4. Crear `.agents/TEMPLATE-decision.md` y `.agents/EXAMPLE-decision.md`.
5. Crear `.agents/<agent-id>/agent.md` para el agente actual.
6. Hacer commit. A partir de ahí, todo agente que entre debe seguir el protocolo. En un
   repo público, `.agents` no entra en ese commit: se versiona en el repo privado.
7. Si la herramienta usa otro archivo de instrucciones (`CLAUDE.md`, `.cursor/rules`,
   `copilot-instructions.md`), que ese archivo apunte a `AGENTS.md` en lugar de duplicar
   contenido.

### Opcional: índice generado

Cuando `INDEX.md` tenga más de ~100 líneas, conviene generarlo desde el frontmatter con un
script (`scripts/agents_index.py`) en lugar de mantenerlo a mano. Mientras tanto, el
append manual es suficiente.

---

## 9. Enlazar `.agents` a mano

Esta sección se ejecuta una vez por máquina y por proyecto, y **no** se automatiza: el
enlace es local y cada persona decide dónde está su memoria privada. El orden importa,
porque un `ln -s` sobre una carpeta que ya existe crea el enlace *dentro* de ella.

Si el paso 2 imprime `FALTA`, detente: crea primero la carpeta del proyecto en el repo
privado (`$MEMORY_ROOT/<proyecto>/.agents`) con la estructura de la sección 2. Los pasos
3 a 5 se pueden repetir sin daño; solo crean lo que falte.

```bash
# 1. Variables. Ajusta estas dos rutas (memoria privada y proyecto).
MEMORY_ROOT="$HOME/Projects/agent-memory"
PROJECT_DIR="$HOME/Projects/blobstead"
PROJECT_NAME="$(basename "$PROJECT_DIR")"
MEMORY_DIR="$MEMORY_ROOT/$PROJECT_NAME/.agents"

# 2. Comprobar que la memoria existe. Si imprime FALTA, detente aquí.
if [ -d "$MEMORY_DIR" ]; then echo "ok: $MEMORY_DIR"; else echo "FALTA: $MEMORY_DIR" >&2; fi

# 3. Sacar .agents del repo, si estuviera versionado.
cd "$PROJECT_DIR"
git ls-files --error-unmatch .agents >/dev/null 2>&1 && git rm -r --cached .agents

# 4. Ignorarlo y crear el symlink (solo si falta y la memoria existe).
grep -qxF '.agents' .gitignore 2>/dev/null || printf '.agents\n' >> .gitignore
if [ -e .agents ] && [ ! -L .agents ]; then
  echo "AVISO: .agents es una carpeta real. Muévela al repo privado y repite." >&2
fi
if [ -d "$MEMORY_DIR" ] && [ ! -e .agents ] && [ ! -L .agents ]; then
  ln -s "$MEMORY_DIR" .agents
fi

# 5. Verificar: symlink, ignorado y con la memoria dentro.
ls -ld .agents
git check-ignore -v .agents 2>/dev/null || echo "AVISO: .agents no está ignorado o no es un repo git" >&2
ls .agents/STATE.md
```

Qué debe verse al final:

- `ls -ld .agents` muestra `algo -> .../agent-memory/blobstead/.agents`.
- `git check-ignore -v .agents` responde con `.gitignore` y la línea `.agents`; si
  imprime el `AVISO`, la carpeta entraría en el próximo commit y hay que revisar el
  `.gitignore`.
- `ls .agents/STATE.md` funciona: el symlink resuelve al `STATE.md` real.

Si el enlace ya existe y hay que rehacerlo, `unlink .agents` primero. Nunca `rm -r`
sobre el symlink con barra final (`rm -r .agents/`): borraría el contenido del repo
privado, no el enlace.

Para otro proyecto, repite lo mismo cambiando `PROJECT_DIR` y creando su carpeta dentro
de la memoria privada (`$MEMORY_ROOT/<proyecto>/.agents`) con la estructura de la
sección 2.
