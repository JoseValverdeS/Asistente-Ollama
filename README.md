# Jarvis — Asistente de IA local con Ollama (Windows)

Asistente por voz que corre **100% en tu PC**. Te escucha por el micrófono o por una tecla push-to-talk, entiende lo que dices con Whisper, lo interpreta con un modelo LLM en Ollama, **razona paso a paso** y ejecuta acciones en tu computador: abrir apps, lanzar juegos de Steam, reproducir música en YouTube, controlar volumen y medios, tomar capturas, escribir texto, ejecutar atajos y comandos.

Toda la IA corre **localmente**, sin enviar tu audio ni tus datos a servicios externos (excepto Edge TTS para la voz de respuesta, que es opcional).

---

## Tabla de contenidos

1. [Arquitectura](#arquitectura)
2. [Requisitos](#requisitos)
3. [Instalación paso a paso](#instalacion-paso-a-paso)
4. [Los tres modos de uso](#los-tres-modos-de-uso)
5. [Ejemplos de comandos](#ejemplos-de-comandos)
6. [Todas las acciones disponibles](#todas-las-acciones-disponibles)
7. [Configuración completa (`config.py`)](#configuracion-completa)
8. [Cómo añadir nuevas apps](#como-anadir-nuevas-apps)
9. [Cómo añadir nuevas acciones](#como-anadir-nuevas-acciones)
10. [Juegos de Steam](#juegos-de-steam)
11. [Modelos de Ollama recomendados](#modelos-de-ollama-recomendados)
12. [Estructura del proyecto](#estructura-del-proyecto)
13. [Solución de problemas](#solucion-de-problemas)
14. [Seguridad](#seguridad)

---

## Arquitectura

```
 micrófono ─┬─► Whisper (wake word "Jarvis") ─┐
            │                                  │ filtro anti-alucinación
            │                                  ▼
 PTT (F9) ──┴─► Whisper (transcribe comando) ──► texto limpio
                                                  │
                                                  ▼
                            Agente ReAct (Ollama LLM)
                                  │
                          plan_step() → JSON con acción
                                  │
                                  ▼
                  Ejecutor de acciones (pyautogui, subprocess,
                       webbrowser, yt-dlp, steam_registry, ...)
                                  │
                                  ▼
                         observación → bucle hasta done=true
                                  │
                                  ▼
                            Edge TTS (voz de respuesta)
```

El **Agente ReAct** (Reason + Act) razona paso a paso: en cada turno decide UNA acción, observa el resultado, y decide el siguiente paso. Tres heurísticas anti-bucle protegen contra divagaciones del modelo:

- `dup`: misma acción ya exitosa → finaliza.
- `drift`: `search_*` después de una acción primaria → finaliza.
- `excess`: 2+ acciones primarias exitosas → finaliza.

---

## Requisitos

| Componente | Versión mínima | Notas |
|---|---|---|
| **Windows 10/11** | — | Linux/macOS posibles pero no probados |
| **Python** | 3.10+ | https://www.python.org/downloads/ (marca *Add to PATH*) |
| **Ollama** | 0.3+ | https://ollama.com/download/windows |
| **Micrófono** | — | Cualquiera que reconozca Windows |
| **Altavoces** | — | Solo si quieres TTS de respuesta |
| **GPU NVIDIA** | opcional | Acelera Whisper si tienes CUDA |
| **RAM** | 8 GB+ | 16 GB recomendado para llama3.1:8b |
| **Disco** | ~2 GB | Whisper + modelo LLM + venv |

---

## Instalación paso a paso

### 1. Instalar Python

1. Descarga de https://www.python.org/downloads/release/python-3128/ (versión 3.12 es la más estable).
2. **En el instalador marca la casilla "Add python.exe to PATH"** (¡importante!).
3. Verifica en cmd: `py -3 --version` debe mostrar `Python 3.12.x`.

### 2. Instalar Ollama

1. Descarga https://ollama.com/download/windows y ejecuta el instalador.
2. Abre cmd y baja el modelo recomendado:

   ```cmd
   ollama pull llama3.2:3b
   ```

   (~2 GB, rápido en CPU.)

### 3. Clonar/copiar el proyecto

Asegúrate de tener todos los archivos en `C:\GITHUB\Ollama-jose\` (o tu carpeta de preferencia).

### 4. Instalar dependencias de Python

Doble clic en `install.bat`. El script:

- Detecta tu Python correcto (`py -3` o `python`).
- Crea un entorno virtual en `venv\`.
- Instala todo lo que está en `requirements.txt`.

La primera vez tarda 3-5 minutos (descarga ~500 MB).

### 5. Probar

```cmd
.\start-text.bat
```

Y escribe:
```
> abre la calculadora
```

Si abre `calc.exe`, ¡todo funciona!

---

## Los tres modos de uso

| Script | Comando | Cuándo usarlo |
|---|---|---|
| `start.bat` | `python jarvis.py` | **Voz + wake word** ("Jarvis, …"). Manos libres |
| `start-ptt.bat` | `python jarvis.py --ptt` | **Push-to-talk** (mantén F9). Más fiable con ruido |
| `start-text.bat` | `python jarvis.py --text` | **Texto** en consola. Para debug y pruebas |

Flags adicionales:

| Flag | Efecto |
|---|---|
| `--simple` | Desactiva el agente. Usa modo legacy (1 acción por comando, más rápido) |
| `--ptt` | Modo push-to-talk |
| `--text` | Modo texto |

Ejemplos:
```cmd
python jarvis.py --ptt
python jarvis.py --text --simple
```

### Cómo funciona cada modo

**Voz + wake word:** El asistente escucha siempre. Cada 2.5s graba un trozo, lo transcribe con Whisper, y si oye "Jarvis" se activa. Si dices "Jarvis, abre Chrome" en una sola frase, ejecuta directamente. Si solo dices "Jarvis" + pausa, oirás un beep y empezará a grabar tu comando.

**Push-to-talk:** Mantén F9 → beep agudo (grabando). Habla. Suelta F9 → beep grave + procesa. Sin alucinaciones, sin ruido falso.

**Texto:** Te muestra un prompt `>`. Escribes tu comando como texto y se ejecuta. Útil para depurar sin micro.

---

## Ejemplos de comandos

### Apps y sistema

```
abre Chrome
abre el bloc de notas
abre la calculadora
abre el explorador de archivos
abre la configuración de Windows
abre el administrador de tareas
```

### Steam y juegos

```
abre Terraria en Steam
abre Counter-Strike
lanza Skyrim
abre el primer juego de mi biblioteca   (si tienes uno solo)
```

> El sistema escanea tu biblioteca local de Steam y encuentra el APP ID automáticamente. **No necesitas configurar nada** — funciona con todos los juegos que tengas instalados.

### YouTube y música

```
reproduce PRIDE de Kendrick Lamar
pon música lofi
escucha Bad Bunny
busca videos de gatos en YouTube
```

> `reproduce/pon/escucha` → autoreproduce el primer video. `busca` → solo abre la página de resultados.

### Web y búsquedas

```
busca recetas de pasta en Google
abre YouTube
abre Gmail
abre Wikipedia
```

### Control del sistema

```
sube el volumen
baja el volumen
silencia
toma una captura de pantalla
bloquea el computador
apaga en 30 segundos
reinicia
suspende el computador
```

### Multimedia

```
pausa la música
siguiente canción
canción anterior
```

### Texto y archivos

```
escribe Hola Emanuel
copia al portapapeles la frase Hola Mundo
abre la carpeta de descargas
lista los archivos de mi escritorio
```

### Atajos de teclado

```
copia (Ctrl+C)
pega (Ctrl+V)
deshace (Ctrl+Z)
selecciona todo (Ctrl+A)
guarda (Ctrl+S)
```

### Tareas multi-paso (agente)

```
toma una captura y abre la carpeta donde se guardó
abre el bloc de notas, espera 2 segundos y escribe Hola Emanuel
copia "test 123" al portapapeles y abre Notepad
```

---

## Todas las acciones disponibles

| Acción | Parámetros | Qué hace |
|---|---|---|
| `open_app` | `{"name": "..."}` | Abre una app de Windows |
| `open_url` | `{"url": "https://... o steam://..."}` | Abre URL en navegador / handler nativo |
| `open_steam_game` | `{"name": "<juego>"}` | Lanza un juego de tu biblioteca de Steam |
| `search_web` | `{"query": "..."}` | Busca en Google |
| `search_youtube` | `{"query": "..."}` | Abre resultados de YouTube |
| `play_youtube` | `{"query": "..."}` | Autoreproduce el primer video |
| `open_folder` | `{"path": "desktop\|documents\|downloads\|..."}` | Abre una carpeta |
| `volume` | `{"action": "up\|down\|mute"}` | Controla volumen del sistema |
| `media` | `{"action": "play_pause\|next\|previous\|stop"}` | Controla reproductor activo |
| `screenshot` | `{}` | Guarda PNG en `~\Pictures\Jarvis\` |
| `lock` | `{}` | Bloquea sesión de Windows |
| `shutdown` | `{"action": "shutdown\|restart\|sleep\|logout", "delay": 30}` | Apagar / reiniciar / suspender |
| `type_text` | `{"text": "..."}` | Escribe texto en la ventana activa |
| `hotkey` | `{"keys": ["ctrl", "c"]}` | Atajo de teclado |
| `shell` | `{"command": "..."}` | Ejecuta comando cmd (requiere confirmación) |
| `wait` | `{"seconds": 2}` | Pausa entre acciones |
| `read_clipboard` | `{}` | Lee el portapapeles |
| `write_clipboard` | `{"text": "..."}` | Escribe al portapapeles |
| `list_files` | `{"path": "..."}` | Lista archivos de una carpeta |
| `read_file` | `{"path": "..."}` | Lee texto de un archivo |
| `write_file` | `{"path": "...", "text": "..."}` | Escribe texto a un archivo |
| `ask_user` | `{"question": "..."}` | Pide aclaración al usuario |
| `finish` | `{}` | Termina el plan |

---

## Configuración completa

Todo se controla desde `config.py`. Estas son **todas** las variables explicadas:

### Wake word

```python
WAKE_WORDS = ["jarvis", "yarvis", "harvis"]
```
Lista de palabras que activan al asistente. Las variantes "yarvis"/"harvis" cubren las veces que Whisper escucha mal el nombre.

### Whisper (speech-to-text)

```python
WAKE_MODEL = "base"        # tiny | base | small | medium
COMMAND_MODEL = "small"
LANGUAGE = "es"            # None para autodetectar
WHISPER_DEVICE = "cpu"     # "cpu" o "cuda" si tienes GPU NVIDIA
WHISPER_COMPUTE_TYPE = "int8"  # int8 (CPU) | float16 (GPU) | float32
WHISPER_INITIAL_PROMPT = "Jarvis, abre, cierra, busca, ..."
```

| Modelo | Tamaño | Velocidad CPU | Precisión español |
|---|---|---|---|
| `tiny` | 39 MB | rapidísimo | mediocre (aluciona) |
| `base` | 74 MB | rápido | aceptable (recomendado para wake) |
| `small` | 244 MB | medio | buena (recomendado para comandos) |
| `medium` | 769 MB | lento | excelente |

El `WHISPER_INITIAL_PROMPT` le pasa a Whisper vocabulario "esperado" — mejora drásticamente la precisión para palabras como "Jarvis", nombres de apps, etc. Si quieres que entienda mejor algo específico, añádelo aquí.

### Ollama (LLM)

```python
OLLAMA_MODEL = "llama3.2:3b"
OLLAMA_HOST = "http://localhost:11434"
OLLAMA_KEEP_ALIVE = "30m"    # mantén el modelo cargado 30 min
OLLAMA_NUM_PREDICT = 96      # tokens max por respuesta (modo simple)
```

### Edge TTS (voz de respuesta)

```python
TTS_VOICE = "es-MX-JorgeNeural"
```
Voces recomendadas en español:
- `es-MX-DaliaNeural` — femenina mexicana, muy natural
- `es-MX-JorgeNeural` — masculina mexicana
- `es-ES-AlvaroNeural` — masculina España
- `es-ES-ElviraNeural` — femenina España
- `es-CO-GonzaloNeural` — masculina Colombia
- `es-CO-SalomeNeural` — femenina Colombia

Lista completa: `edge-tts --list-voices | findstr es-`

### ACK (aviso al detectar wake word)

```python
ACK_MODE = "beep"  # "beep" | "voice" | "none"
```
- `beep` (recomendado): pitido instantáneo de 120ms.
- `voice`: dice "Sí, dime" — 1.5s extra.
- `none`: sin aviso.

### Push-to-talk

```python
PTT_KEY = "f9"
```
Tecla que mantienes presionada en modo PTT. Valores válidos:
- Funciones: `f1`–`f12`
- Modificadores: `ctrl_r`, `ctrl_l`, `alt_r`, `alt_l`, `shift_r`, `shift_l`
- Otros: `caps_lock`, `pause`, `scroll_lock`, `space`, `tab`
- Letras sueltas: `"a"`, `"x"`, etc.

### Audio

```python
SAMPLE_RATE = 16000              # 16 kHz es óptimo para Whisper
WAKE_CHUNK_SECONDS = 2.5         # duración de cada trozo de escucha
SILENCE_THRESHOLD = 0.012        # RMS por debajo de esto = silencio
SILENCE_DURATION = 1.0           # segundos de silencio para cerrar grabación
MAX_RECORD_SECONDS = 10          # tope a la grabación de un comando
MIN_ENERGY_FOR_TRANSCRIBE = 0.012  # ignora trozos muy silenciosos
PRE_SPEECH_GRACE_SECONDS = 4.0   # cuánto esperar a que empieces a hablar
```

Si **el VAD corta antes de tiempo** o no detecta cuando empiezas a hablar, baja `SILENCE_THRESHOLD` a 0.008.
Si **detecta voz cuando hay solo ruido**, súbelo a 0.020.

### Agente (razonamiento)

```python
AGENT_MODE = True       # False = modo legacy (1 acción por comando)
AGENT_MAX_STEPS = 6     # tope de pasos por petición
```

### Seguridad

```python
REQUIRE_CONFIRMATION = True
DANGEROUS_ACTIONS = {"shell", "shutdown"}
```
Si True, pedirá confirmación verbal/texto antes de ejecutar `shell` o `shutdown`. Quítalo bajo tu propio riesgo.

---

## Cómo añadir nuevas apps

Edita `apps.py` y agrega una entrada al diccionario `APP_REGISTRY`:

```python
APP_REGISTRY = {
    # ... existing ...
    "mi app": 'start "" "C:\\ruta\\a\\mi_app.exe"',
    "obs studio": "start obs",
    "premiere": 'start "" "C:\\Program Files\\Adobe\\Adobe Premiere Pro 2024\\Adobe Premiere Pro.exe"',
}
```

Reglas:
- La clave es el nombre que dirás (en minúsculas, sin acentos).
- El valor es el comando que ejecuta Windows.
- `start ""` evita que la consola se quede esperando.
- Para apps con protocolo (Discord, Spotify, Telegram, etc.) usa `start "<protocolo>:"`.

---

## Cómo añadir nuevas acciones

1. **Documenta la acción en `llm.py`** (en el `AGENT_SYSTEM_PROMPT`):
   ```
   - mi_accion {"param1":"...","param2":...}  -> descripción
   ```

2. **Implementa la lógica en `actions.py`** dentro de `execute()`:
   ```python
   if action == "mi_accion":
       p1 = params.get("param1", "")
       # haz algo
       return True, "mensaje de resultado"
   ```

3. (Opcional) Si es una acción "primaria" (que cumple la petición por sí sola), añádela al set `PRIMARY_ACTIONS` en `agent.py`.

---

## Juegos de Steam

El módulo `steam_registry.py` detecta automáticamente todos los juegos que tienes instalados:

1. Busca la raíz de Steam vía registro de Windows (`HKLM\SOFTWARE\Valve\Steam` u otras rutas comunes).
2. Lee `steamapps\libraryfolders.vdf` para descubrir todas tus bibliotecas (incluyendo otros discos).
3. Por cada biblioteca, parsea los `appmanifest_*.acf` (uno por juego instalado).
4. Construye un diccionario `nombre → APP ID`.

**No necesitas hardcodear nada.** Cuando dices "abre Terraria en Steam", busca por nombre exacto, substring y overlap de palabras.

Para ver tu biblioteca detectada:

```cmd
.\venv\Scripts\activate.bat
python -c "import steam_registry, json; print(json.dumps(steam_registry.list_installed_games(), indent=2, ensure_ascii=False))"
```

---

## Modelos de Ollama recomendados

| Modelo | Tamaño | Latencia CPU | Calidad | Uso ideal |
|---|---|---|---|---|
| `llama3.2:3b` | ~2 GB | ~1-2s | ✅ Buena | Recomendado por defecto |
| `qwen2.5:3b-instruct` | ~2 GB | ~1-2s | ✅ Excelente con JSON | Alternativa muy buena |
| `llama3.1:8b` | ~4.7 GB | ~3-5s | ✅✅ Muy buena | Si tienes RAM suficiente |
| `phi3:mini` | ~2 GB | ~1-2s | ⚠️ Aceptable | Más ligero |
| `mistral:7b-instruct` | ~4 GB | ~2-3s | ✅ Buena | Alternativa a Llama |

Para cambiar:
```cmd
ollama pull qwen2.5:3b-instruct
```
y en `config.py`:
```python
OLLAMA_MODEL = "qwen2.5:3b-instruct"
```

---

## Estructura del proyecto

```
Ollama-jose/
├── jarvis.py           ← entry point (3 modos: voz, ptt, texto)
├── config.py           ← TODA la configuración
├── audio_io.py         ← captura de audio + VAD + normalización
├── stt.py              ← speech-to-text (faster-whisper) + anti-alucinación
├── tts.py              ← text-to-speech (Edge TTS) + beep
├── llm.py              ← cliente Ollama: SYSTEM_PROMPT + AGENT_SYSTEM_PROMPT
├── agent.py            ← agente ReAct con razonamiento multi-paso
├── actions.py          ← ejecutor de todas las acciones
├── apps.py             ← registro de apps de Windows
├── steam_registry.py   ← detección automática de juegos Steam
├── requirements.txt
├── install.bat         ← instalación con un click
├── start.bat           ← arranca en modo voz (wake word)
├── start-ptt.bat       ← arranca en modo push-to-talk
└── start-text.bat      ← arranca en modo texto (debug)
```

---

## Solución de problemas

### `install.bat` falla con "No se esperaba . en este momento"

Bug viejo de paréntesis en `if` blocks de cmd. El install.bat actual ya usa `goto` y no tiene ese problema.

### `[ERROR] No encontre un Python valido con el modulo venv`

Tu Python "primero en PATH" es el embebido de pgAdmin / Krita / Blender (no incluye `venv`). Instala Python oficial de python.org y marca *Add to PATH*.

### `[ERROR] No encuentro el entorno virtual`

Ejecuta `install.bat` primero.

### Whisper alucina o detecta palabras incongruentes

Asegúrate de que `WAKE_MODEL = "base"` (no `tiny`). Si persiste, sube a `small`. Los filtros anti-alucinación en `stt.py` ya descartan las frases típicas ("Muchas gracias", "Suscríbete...").

### El agente repite la misma acción

Las heurísticas (`dup`, `drift`, `excess`) cortan después de 1-2 repeticiones. Si quieres ser más estricto, baja `MAX_PRIMARY_OK` en `agent.py`.

### El TTS no suena

Edge TTS necesita internet la primera vez. Si quieres modo 100% offline, instala `pyttsx3` y cambia `tts.py`.

### `ollama: command not found`

Ollama no está instalado o no está en PATH. Reinstala desde https://ollama.com/download/windows.

### "No pude conectarme al modelo"

Verifica:
1. `ollama serve` está corriendo (lo lanza automáticamente `start.bat`).
2. El modelo está descargado: `ollama list`.
3. El nombre en `config.py` coincide exactamente.

### Mucha latencia

- Cambia a `llama3.2:3b` (3x más rápido que 8b).
- Sube `OLLAMA_KEEP_ALIVE` a `"-1"` (permanente).
- Si tienes GPU NVIDIA, en `config.py`: `WHISPER_DEVICE = "cuda"`, `WHISPER_COMPUTE_TYPE = "float16"`.
- Activa `--simple` para tareas de 1 paso (más rápido que el agente).

### Push-to-talk no responde a la tecla

- Verifica que `pynput` esté instalado: `pip show pynput`.
- Algunos antivirus bloquean los hooks de teclado globales. Crea una excepción.
- Prueba con otra tecla en `config.py` (`PTT_KEY = "pause"` por ejemplo).

### Steam abre pero no lanza el juego

- Verifica que el juego esté **instalado** (no solo en tu biblioteca).
- Comprueba la detección: ver sección "Juegos de Steam" arriba.
- Si tu juego no aparece, abre `C:\Program Files (x86)\Steam\steamapps\` y verifica que hay un `appmanifest_<APPID>.acf` con el nombre correcto.

### Comandos de voz: la transcripción tarda mucho

- Reduce `COMMAND_MODEL` a `base`.
- O usa GPU (ver arriba).
- En modo PTT solo se transcribe lo que grabaste — es mucho más rápido que el modo wake word.

---

## Seguridad

Jarvis tiene **control total** sobre tu computador, incluyendo ejecutar comandos de shell. Por defecto pide **confirmación verbal/texto** para las acciones marcadas como peligrosas (`shell`, `shutdown`). Esto está controlado por:

```python
REQUIRE_CONFIRMATION = True
DANGEROUS_ACTIONS = {"shell", "shutdown"}
```

**Recomendaciones:**

- **Nunca** ejecutes Jarvis con permisos de administrador a menos que entiendas el riesgo.
- Si pruebas algo nuevo, hazlo primero en `--text` para ver lo que el modelo planea **antes** de ejecutarlo.
- El LLM corre 100% local — tus comandos y audio nunca salen de tu PC (excepto Edge TTS para la voz de respuesta, opcional).
- yt-dlp consulta YouTube directamente (sin API keys, sin tracking).

**Logs:** todos los pasos quedan impresos en la consola con timestamp. No hay log persistente por defecto.

---

## Licencia y créditos

Proyecto personal, sin licencia formal. Uso libre.

Dependencias principales:
- **Ollama** — runtime de LLMs locales
- **faster-whisper** — STT optimizado (CTranslate2)
- **edge-tts** — TTS gratuito de Microsoft
- **pyautogui** — control de teclado/mouse
- **pynput** — global hotkeys
- **yt-dlp** — extracción de info de YouTube
- **sounddevice** — captura de audio
- **pygame** — playback de audio
