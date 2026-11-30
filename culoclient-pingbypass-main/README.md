# culohack

Cliente PvP de Minecraft 1.21.4 (Fabric) con **PingBypass**, preparado para jugar en **8b8t**.

PingBypass ejecuta un segundo Minecraft sin ventana (HeadlessMC) en un VPS cerca del servidor. Tu cliente se conecta a ese VPS y el VPS al servidor. Los módulos que dependen del ping (AutoCrystal, Surround, SpeedMine, AutoAnchor…) se ejecutan en el VPS, con el ping del VPS, mientras tú juegas desde tu PC.

culohack es un skid de EUClient y del PingBypass de godmodule: más abajo están los [créditos originales](#créditos) y [todo lo que cambiamos](#mejoras-y-fixes-para-8b8t).

![CrystalPvP screenshot](images/cc.png)

## Estado

- Minecraft `1.21.4`, Fabric Loader `0.16.9+`, Fabric API `0.113.0+1.21.4`
- Probado a diario en **8b8t.me** (entrando por su cola de Velocity)
- El proyecto original se probó en `crystalpvp.cc`

## Qué necesitas

- Un VPS Linux, mejor Debian o Ubuntu: el script instala Docker él solo con `apt`. Cuanto más cerca del servidor, mejor el ping.
- Acceso root o `sudo` en el VPS.
- Una cuenta de Minecraft (Microsoft) para el cliente del VPS. Es la cuenta con la que vas a jugar.
- En tu PC: Minecraft 1.21.4 con Fabric, Fabric API y el jar de culohack.

El **mismo jar** va en tu PC y en el VPS. Si actualizas uno, actualiza el otro.

## Compilar

Hace falta Java 21.

```bash
./gradlew build
```

El jar queda en `build/libs/culohack-<versión>.jar`. No uses `-dev.jar` ni `-sources.jar`.

## Montarlo en el VPS

1. Copia `script.sh` y `culohack-<versión>.jar` a una misma carpeta del VPS. El script busca el jar en su carpeta y subcarpetas.
2. Ejecuta el menú:

   ```bash
   sudo bash script.sh
   ```

3. Elige `Setup / Install`. Te pregunta:
   - el idioma del menú (inglés, turco, alemán o ruso);
   - la **contraseña de PingBypass**, que luego pondrás en el cliente;
   - el **puerto** del VPS, por defecto `25565`;
   - **en qué dirección escucha**:
     - `127.0.0.1` (por defecto): el proxy solo se ve desde el propio VPS y entras por un túnel SSH. Es lo más seguro y no hay que abrir puertos.
     - `0.0.0.0`: el puerto queda abierto a internet, protegido solo por la contraseña. Tendrás que abrirlo también en el firewall o en el panel del proveedor.
   - la memoria de Java, por defecto `2G`;
   - el **login de Microsoft**: te da un código para meter en microsoft.com/link. El login se guarda en `pb-mc-data/` y no se vuelve a pedir.
4. Al terminar, el script descarga Minecraft, Fabric y Fabric API dentro de la imagen Docker y arranca el contenedor `pingbypass-server`. Este se reinicia solo si se cae o si reinicias el VPS.

Si se queda en el login o algo falla, mira `View Logs` en el menú.

## Conectarte desde tu PC

1. Instala en tu Minecraft 1.21.4 con Fabric: Fabric API y el **mismo** `culohack-<versión>.jar`.
2. Si elegiste `127.0.0.1`, necesitas un túnel SSH hacia la VPS. Hay dos formas:

   **Desde el propio mod (recomendado).** En la pantalla de PingBypass pulsa **SSH Tunnel** y rellena:
   - **VPS IP** y **SSH port** (22 por defecto), y **User** (`ubuntu` en AWS);
   - **Auth**: `.pem key` (ruta al archivo de clave y, si la tiene, su passphrase) o `Password`. Con **Browse...** eliges el `.pem` en el explorador de archivos, lo más seguro en Windows. Si escribes la ruta a mano con el nombre que enseña el Explorador (*Documentos*, *Escritorio*, *Descargas*), el mod busca también la carpeta real (`Documents`…), la de OneDrive y el archivo con un `.txt` oculto al final;
   - **Use tunnel: ON**.

   Al pulsar **Connect** el mod abre el túnel y, cuando está listo, conecta. El túnel se queda abierto hasta que lo apagues (**Stop tunnel** o el módulo `SshTunnel` del ClickGUI), cierres Minecraft o la VPS deje de responder. Si se corta unos segundos, reconecta solo; si la VPS no vuelve en 5 minutos, se rinde, apaga el módulo y te avisa por chat. Si la IP o las credenciales están mal, falla en el primer intento y te dice el motivo.

   - Los datos se guardan en `culohack/Client/.env`, en texto plano (en Linux y macOS solo lo puede leer tu usuario). Del `.pem` solo se guarda la ruta, nunca el contenido.
   - La contraseña solo funciona si el `sshd` de la VPS tiene `PasswordAuthentication yes`; AWS lo trae desactivado, así que allí usa el `.pem`.
   - La primera vez el mod guarda la huella de la VPS en `culohack/Client/ssh_known_hosts`. Si más tarde cambia, se niega a conectar. Si recreaste la VPS, pulsa **Forget host key**.
   - El túnel no se reabre solo al arrancar el juego: se abre al pulsar **Connect** o al activar el módulo.

   **A mano (alternativa).** Abre el túnel en una terminal y déjalo abierto mientras juegas:

   ```bash
   ssh -N -L 25565:127.0.0.1:25565 usuario@IP_DEL_VPS
   ```

   Usa el puerto que elegiste. En Windows funciona igual en PowerShell.
3. En el menú principal de culohack pulsa **PingBypass** y rellena:
   - **Proxy IP**: `127.0.0.1` si usas el túnel (con el túnel del mod se rellena y se bloquea solo), o la IP del VPS si lo dejaste abierto;
   - **Port**: el puerto elegido;
   - **Password**: la contraseña de PingBypass;
   - **Target Server**: `8b8t.me`, o el servidor que quieras.
4. Pulsa **Connect**.
   - **Recent** guarda las últimas conexiones.
   - **Resume Session** vuelve a una sesión que sigue abierta en el VPS.

El botón PingBypass está en el menú principal propio de culohack (módulo **Menu**, activado por defecto).

En el ClickGUI aparece la categoría **PingBypass**, con los módulos que corren en el VPS. Cada módulo tiene un ajuste **ProxyMode**: `Auto` lo ejecuta en el VPS cuando estás conectado por PingBypass y `Local` lo fuerza en tu PC.

Tu configuración del cliente se guarda en `.minecraft/culohack/`.

## Actualizar

### Publicar una versión

Sube `mod_version` en `gradle.properties`, haz commit y empuja un tag con esa versión:

```bash
git tag v0.0.12 && git push origin main v0.0.12
```

GitHub Actions (`.github/workflows/release.yml`) compila el mod, pasa los tests y crea la release `v0.0.12` con `culohack-0.0.12.jar` y su `.sha256`. Tarda unos minutos y se puede seguir en la pestaña Actions. Si el tag no coincide con `mod_version`, falla sin publicar nada. También se puede lanzar a mano desde Actions → Release → Run workflow (usa la versión de `gradle.properties`).

### Instalar la versión nueva

1. En tu PC, descarga el jar de la release (o usa el que compilaste) y sustituye el de `mods/`.
2. En el VPS, opción `9) Update mod JAR` del menú:
   - **1) GitHub**: descarga la última release y comprueba el `sha256`. Además baja el `script.sh` de la rama `main` y, si su versión es más nueva que la tuya, lo sustituye (guarda el anterior como `script.sh.bak`) y vuelve a abrir el menú; si el script nuevo tiene un error de sintaxis, se queda el actual. Si no hay sesión guardada, pide iniciar sesión en GitHub con un código (abre `https://github.com/login/device` en el móvil o el PC, pon el código y autoriza). Al terminar pregunta si quieres **recordar la sesión** en esta VPS:
     - **No**: la sesión se borra y la próxima vez vuelve a pedir el código.
     - **Sí**: se guarda en `.pb-gh/` junto al script (solo root puede leerla) y las siguientes actualizaciones no piden nada. Ojo: ese token puede leer y escribir **todos** tus repos de GitHub, así que cualquiera con root en la VPS podría usarlo. Para olvidarla, en la opción 9 aparece `4) Forget the saved GitHub login`. Si la sesión guardada deja de valer (por ejemplo, la revocaste), vuelve a pedir el código.

     Para revocar una sesión también en GitHub: Settings → Applications → Authorized OAuth Apps → GitHub CLI. La primera vez instala `gh`. El jar descargado se guarda junto a `script.sh`.
   - **2) Jar local**: usa un jar que hayas subido tú junto a `script.sh` (por ejemplo con `scp`). Si hay varios, el más nuevo sale primero.
   - **3) Buscar actualizaciones**: muestra la versión instalada y la última disponible del cliente y del script, sin instalar nada (usa la sesión de GitHub guardada o pide el código).

   En los dos casos muestra la versión instalada y la nueva, avisa si son la misma, pide confirmación (el reinicio te desconecta unos 40 segundos), reconstruye la imagen, mete el jar en el contenedor y lo reinicia sin recrearlo (no pide el login de Minecraft ni vuelve a descargar los assets). Al final espera a que el log diga `Build <versión>` para confirmar que arrancó la versión nueva y, solo entonces, borra los `culohack-*.jar` anteriores que haya junto al script: queda únicamente el instalado.

El PC y el VPS tienen que llevar **el mismo jar**: el log de arranque de los dos dice `Build <versión> (commit …)`, y el menú muestra el md5 para compararlo.

`Setup / Install` también sirve para actualizar, pero recrea el contenedor desde cero.

## Menú del script

- `Setup / Install`: reconstruye la imagen, actualiza la configuración, hace login si hace falta y arranca el contenedor.
- `Start`, `Stop` y `Restart`: controlan el contenedor.
- `View Logs`: sigue los logs. Sal con Ctrl+C.
- `Connection Info`: muestra IP, puerto, dirección de escucha y estado.
- `AntiBot / NotBot Help`: comandos para abrir un navegador a través del VPS, por si un servidor pide verificación web desde la IP del VPS. El captcha lo resuelves tú.
- `Change Language`: cambia el idioma del menú.
- `Update mod JAR`: cambia el jar del proxy por uno nuevo y lo reinicia (ver [Actualizar](#actualizar)).

## Mejoras y fixes para 8b8t

Todo lo que se cambió respecto al PingBypass de godmodule.

### Proxy (PingBypass)

- **Cola de 8b8t:** cuando el servidor reconfigura la conexión (al pasar de la cola de Velocity al servidor principal), el proxy hace lo mismo con tu cliente. Así los dos tienen los mismos registros y no te expulsa al entrar.
- **Teleports del servidor:** los confirma tu cliente y no el del VPS. Esto quitaba los setbacks y el rubberbanding.
- **Ping:** el proxy responde a los pings, así que el indicador de PingBypass funciona.
- **Amigos:** tu lista se envía al proxy, para que sus módulos no ataquen a tus amigos.
- **Estado de los módulos:** el estado y la información de los módulos que corren en el VPS se ven en tu HUD.
- **Animaciones:** ves el swing de tu brazo cuando el KillAura pega desde el VPS.
- **Skin:** se ve tu propia skin al jugar por el proxy.
- **Agacharte:** el proxy sabe cuándo te agachas (desde 1.21.2 eso va en otro paquete). Lo usan módulos como AutoAnchor.
- **Rotaciones:** se fuerzan cuando hace falta, por ejemplo para orientar los pistones, en vez de descartarlas por el límite de rotaciones del proxy.
- **Elytra:** AutoArmor decide el SmartElytra en tu cliente al ir por el proxy. Esto quitaba el rubberbanding al desplegar.
- **Conexiones recientes:** la pantalla de PingBypass guarda las últimas.
- **PacketLimiter:** mantiene tus paquetes por debajo del límite del servidor para que no te kickee.
- **PingSpoof:** corre en el proxy y entrega las respuestas pendientes al desactivarse.
- **Ping en el HUD:** `ProxyPing` (en Information) muestra el ping de tu PC al VPS y del VPS al servidor.

### Cristales y daño

- **Cálculo de daño:** revisado contra el código de 1.21.4 y de la 26.2 que usa 8b8t. 1.21 ya no redondea el daño. Además detecta la Resistencia de los rivales por el color de sus partículas, y trata el andamio como aire, igual que el servidor.
- **HitTracker:** registra el medio segundo de invulnerabilidad de cada jugador tras un golpe, para saber cuánto daño hace realmente cada cristal.
- **AutoCrystal:**
  - **Invulnerability:** cuenta cada cristal solo por el daño que añade y lanza el mejor justo cuando acaba ese medio segundo.
  - **PopKill:** justo después de que el rival popee un totem, coloca el golpe que lo mata antes de que le llegue el siguiente.
  - **Preplace:** pone el cristal detrás del bloque que SpeedMine está rompiendo y lo explota en cuanto el bloque cae.
  - **SuicideHealth:** la vida mínima con la que AntiSuicide siempre te deja.
  - **Mejor sitio letal:** si el objetivo está bajo de vida, elige el sitio letal que más daño hace, no el primero que encuentra cerca de ti.
  - **IDs:** no ataca IDs que podrían ser ítems u orbes de experiencia, porque eso te kickea.
  - Estadísticas en el log: cristales puestos y confirmados, golpes reales, pops.
- **AutoAnchor:** pone, carga y explota anclas de reaparición fuera del Nether. Tiene AntiSuicide con SuicideHealth, tiene en cuenta el ancla que aún va de camino y opcionalmente respeta la invulnerabilidad.
- **PistonCrystal:** empuja un cristal con un pistón hacia el objetivo, activado con antorcha o bloque de redstone, y lo explota ahí.
- **AutoCEV:** pone obsidiana sobre la cabeza de un rival en un hole, coloca un cristal encima, la mina y lo explota en bucle. Cada paso espera a que el servidor confirme el anterior: SpeedMine deja la obsidiana casi rota pero no la termina hasta que el cristal está puesto, y el cristal solo se golpea cuando el servidor confirma que el bloque ya no está. Los retrasos entre pasos se ajustan con `CrystalDelay`, `BreakDelay` y `AttackDelay`. Mientras tanto AutoCrystal no toca ese cristal y AutoTrap no rellena esa celda. Corre en el proxy.
- **AutoCrystal:** `WhileEating` viene en `None` por defecto (solo en configs nuevas).
- **AutoAnvil:** deja caer yunques sobre rivales en holes, con un pilar de soporte.

### Holes, phase y movimiento

- **Surround:** modo de bloques (Obsidian, Resistant o Any).
- **Phase:**
  - centra al jugador en el bloque;
  - apunta a la esquina con más bloques y no cuenta los que alguien está minando;
  - comprueba que haya suelo debajo para no caerte;
  - reintenta si falla.
- **AutoPhase:** activa Phase cuando rompen o empiezan a minar tu surround, o los bloques en los que estás phaseado.
- **AntiPhase:** pone andamio en los pies de un rival en un hole para que no pueda phasear.
- **PhaseView:** deja ver con normalidad mientras estás dentro de bloques.
- **AutoArmor:** opción AutoGlide.

### Minado

- **SpeedMine:**
  - modos Burrow, Face y Top, ProtectSelf y Fast;
  - en el proxy usa solo slots de la hotbar;
  - recupera el pico tras usar algo al instante o pegar;
  - vuelve al slot anterior cuando se confirma la rotura;
  - descarta el minado secundario que se queda colgado;
  - no cambia de slot mientras comes de la mano principal y espera a que termines para seguir;
  - mantiene el rebreak instantáneo mientras haya alguien (jugador, mob o cristal) en la celda;
  - se pausa con un contenedor abierto y reanuda los digs al cerrarlo.
- **Nuker:** rompe los bloques de su lista a tu alrededor (por defecto telarañas y andamios, para que el AntiPhase o las telarañas de otros no te dejen quieto). Usa las tijeras de la hotbar en Silent. Corre en el proxy.
- **AutoTool:** selecciona la mejor herramienta de la hotbar para el bloque que rompes, y `SwapBack` te devuelve a tu slot. No actúa con SpeedMine activo.

### Construcción

- **Scaffold:** port del Scaffold de open-zio. Modos Single y Multi, Offset, Telly, Tower, SafeWalk, AirPlace y Swap None, Normal o Silent (por defecto). Corre en el proxy.

### Inventario

- **Regear:** botones Save Kit, Regear, Steal y Dump en los inventarios. El kit guarda también la armadura.
- **EChestReplenish:** con `/echest`, repone tu kit de Regear sin abrir ninguna pantalla, incluidos armadura y totems, y se pone la armadura que falte. Se pausa 20 s cuando cierras un contenedor a mano y mientras otro módulo mueve cosas en el inventario.
- **Replenish:** ya no devuelve a la hotbar lo que mueves tú al inventario.
- **InventoryTweaks:** mover arrastrando con shift, ordenar, sacar y vaciar contenedores.
- **Tooltips** (antes ShulkerInfo): contenido de shulkers, contenedores y tu ender chest al pasar el ratón.
- **ThrowXP:** opción LookDown, y arreglada la comprobación del ítem con Switch=None.

### Visuales y HUD

- **Shaders:** port del Shader de open-zio, con sus mismos shaders (Solid, Rainbow, Gradient, Bloom y Custom) y sus ajustes: Range, Fade, LineWidth, FastLines, Image, Glow (Quality, Weight, Inner), Decorator (Dots o Grid), colores y objetivos, incluidas las manos con pase propio y los NameTags (dibuja en la máscara las etiquetas del módulo NameTags, que tiene que estar activo: cajas, barras y textos, sin los iconos de los objetos). Con NoCluster de NoRender activado, cada entidad se vuelve más transparente en el shader cuanto más cerca está de ti, igual que en el mundo. Custom lee `culohack/shaders/custom.frag` (la primera vez se crea con el ejemplo de zio), así que sirve cualquier `custom.frag` escrito para zio; Image dibuja `culohack/textures/overlay.png`. Desactivar y activar el módulo vuelve a leer los dos archivos. Las configs anteriores se convierten solas (Mode, Opacity, Width, Color y ColorMode pasan a Fill, Outline, LineWidth y Shader); Softness, Pulse, Ambient, Invisibles y los colores por amigo, jugador o cristal no tienen equivalente y se pierden.
- **ESP:** sustituido por el ESP de open-zio.
  - Entidades en modo Box (cajas con LineWidth) o 2D (marco en pantalla con nombre, ítem en la mano, distancia, efectos leídos de las partículas y barra de vida). Cada tipo tiene su color; con Social, los amigos (`.friend`) y los enemigos (`.enemy`) usan los suyos, `FriendColor` y `EnemyColor` del módulo Color.
  - Ítems con etiquetas de texto, agrupables y filtrables con una lista.
  - Bloques de almacenamiento (cofres, barriles, echests, shulkers, camas, carteles, dispensadores, tolvas, hornos y vasijas) con el shader de outline de zio, a través de las paredes. Looted da otro color a los que ya abriste. `.blockcolor set <bloque> <hex>` (`#RGB`, `#RRGGBB` o `#AARRGGBB`; `clear` y `list` también) da a cada tipo de bloque su propio color, que se guarda en `General.json`, y el ajuste Scheme del módulo Color (Normal, Protanopia, Deuteranopia, Tritanopia) corrige los colores de los contornos para el daltonismo.
  - En Others: dueño de mascotas y perlas (MobOwner; los dueños que no están conectados se buscan en los servidores de Mojang), sitios donde pueden aparecer mobs (Light) y teleports de chorus.
  - La config anterior se convierte sola: Mode, FillColor y OutlineColor pasan a Fill, Outline y el color de cada tipo; Items pasa a DrawItems y Exp, y Others a Pearls. Ambient e Invisibles no tienen equivalente.
- **Chams:** sustituido por el Chams de open-zio.
  - Cada objetivo (Players, Self, Hostiles, Animals y Crystals) tiene un estilo: Both, Fill, Line, Plain u Off. Se dibujan a través de las paredes con LineWidth, Fade por distancia y un rango por tipo; con Friends, los amigos usan su color.
  - XQZ dibuja el modelo real a través de las paredes, con Opacity. Model apagado deja solo los chams, y Culling oculta los modelos fuera de rango. ExtraLayer quita las capas exteriores de la skin. Blend los dibuja aditivos.
  - Pop deja un fantasma que se desvanece donde alguien hace pop de un totem (y al morir, con Death). Tiene Wireframe, Ease, Animate, Boost, Time y Motion.
  - La config anterior se convierte sola: cada objetivo y su modo pasan a su estilo, los modos Skin pasan a XQZ y los colores de entidad a Fill y Outline. Pulse, Shine, DamageModify, los colores propios de los cristales y los colores de amigo personalizados no tienen equivalente.
  - Bloom (Radius, Factor, Overlap) hace brillar los chams con el `bloom_mask` de zio: una copia desenfocada se dibuja encima. Shine (Speed, Strength, Progress, Spread y el color ShineColor) vuelve a dibujar el modelo real de cada objetivo con un brillo de encantamiento que se desplaza por encima, con la textura `shine.png` de zio y también a través de paredes. PopChams sigue siendo un módulo aparte.
- **Blur:** sustituye al blur Kawase por el blur gaussiano de open-zio (`multi/blur_mask.frag`). El módulo Blur (Radius 1 a 16, activado por defecto) desenfoca el fondo de las pantallas abiertas dentro de un mundo con un fundido de 75 ms. El ClickGui lo elige con BlurStyle (Vanilla o Gaussian) y BlurStrength, ahora un radio en píxeles; las configs con `Kawase` se convierten solas (cada paso de fuerza pasa a 1,2 px) y BlurScreens desaparece, porque eso lo hace el módulo.
- **Ambience:** port del Ambience de open-zio, sin su Brightness (FullBright sigue siendo aparte). WorldTime pone la hora del mundo (fija en horas, 0 a 24, o la del reloj del PC con Sync) y WorldWeather el clima: Vanilla (el de cada bioma), Clear, Snow o Rain, con Always para que caiga también bajo techo y Opacity. FieldDepth desenfoca lo lejano según la profundidad (campo de visión, con Strength de 1 a 20), justo después de dibujar el mundo y antes de la mano y el HUD.
- **Skybox:** sustituye al módulo Atmosphere con el Skybox de open-zio. Type (Vanilla, Overworld, Flat o End) fuerza el tipo de cielo; SplitFog da al cielo su propia niebla (el color Background); Shader dibuja un cielo animado con Parallax y Color; FancyStars pinta las estrellas con bloom; Clouds cambia altura y color de las nubes; SkyColor cambia los colores de Fog, Sky y Background, con Dense para que el horizonte tome el color de la niebla; y Dimensions elige en cuáles se aplica. La config de Atmosphere se reparte sola: ModifyTime y Time pasan a Ambience (en horas) y ModifyFog y FogColor a SkyColor con Fog y Sky; FogStart y FogEnd se pierden.
- **Trails:** sustituido por el Trails de open-zio: estela de ti, jugadores, perlas, flechas y botellas de experiencia, con Delay, LineWidth, Fade (FadeDelay y FadeDuration), Color con arcoíris (Threshold) y Bloom. La config anterior se convierte sola (Others a Players, Length a Fade y FadeDuration); Range, Height, Gradient y Elytra se pierden.
- **Skeleton:** módulo nuevo de open-zio: dibuja el esqueleto de los jugadores a través de las paredes (Self, LineWidth, Color y Bloom).
- **NoRender:** ampliado con lo del NoRender de open-zio, sin tocar los ajustes que ya tenía. Nuevos, en cuatro grupos: Self (Potions, NewSneaking, Hands), UI (UnsecureServer, TutorialToast, TextShadow, ScoreBoard, ActionBar, TabIcons, HeldTooltips, Tint), World (WorldBorder, CelestialBodies, Stars, Maps, Chunks, FireBlock, Vines, NoBlockBreaking) y Entities (Hurt, Shadow, Glow, NameTags, Interpolation, ArmorTrim, Elytra, Fire, Wardens, Items y NoCluster, que desvanece a quien se te pega). Todos nuevos vienen apagados para no cambiar lo que veías. No se portaron los ajustes que eligen tipos de partícula, bloque o entidad de un registro.
- **Logout spots** (Waypoints → LogoutSpots): ahora sí deja la cham del jugador donde se desconectó. El servidor quita la entidad antes de avisar de la desconexión, así que se usa la última posición vista.
- **HUD:** opción BindsOnly para listar solo los módulos con bind.
- **FreeLook** y **Zoom**.
- **FakePlayer:** el dummy recibe daño de cristales y anclas como un jugador real. Tiene armadura, invulnerabilidad de medio segundo, totems y su retraso, pop con partículas, sonido y efectos, y avisos en el chat.
- **KillSay** ignora al dummy.

### Macros

Sistema de macros de open-zio con el comando `.macro`. Cada macro tiene un nombre, una tecla o botón del ratón y una lista de comandos; cada comando puede llevar varios separados por `;`. Los que empiezan por `/` van al servidor, los que llevan el prefijo del cliente se ejecutan como comandos del cliente y el resto se manda al chat.

- Tipos: `simple` (ejecuta todos), `queue` (uno por pulsación, en orden y vuelta a empezar), `double_tap` (todos, con doble pulsación en 300 ms) y `hold` (el primero al pulsar y el segundo al soltar).
- `.macro new <nombre> <tipo> [tecla] [comando]`: sin tecla, espera a que pulses una (Esc cancela).
- `.macro commands <nombre> [add <comando> | remove <n> | edit <n> <comando> | clear]`: sin más, lista los comandos con botones para editarlos o quitarlos.
- `.macro bind <nombre> <tecla>`, `.macro toggle <nombre> [true|false]`, `.macro delete <nombre>`, `.macro list` y `.macro clear`.
- `.macro export <nombre>` copia el macro al portapapeles y `.macro import` lo lee. Usa el formato de zio, así que también sirven los macros exportados desde zio.
- `.macro add <tecla> <mensaje>` sigue funcionando como antes. Los macros guardados con la versión anterior se convierten solos en macros `simple`.

### Rendimiento y estabilidad

- **Fuente:** se acabaron los tirones de FPS por el texto. Antes cada letra se buscaba con un bloqueo y una búsqueda lineal, en cada frame y para todo el chat.
- **Profiler:** muestra qué módulos consumen más tiempo y qué paquetes se envían más.
- **Fallos de concurrencia:** corregidos varios, con estado leído desde el hilo de red.
- **Limpieza:** quitadas unas 1.400 líneas de código muerto, varios mixins que no hacían nada, el módulo MouseFix (vacío) y settings sin efecto.

### Instalador (`script.sh`)

- **Licencia:** quitado el sistema de licencia del original. Pedía una clave y mandaba un hash del machine-id y el hostname a una API que no existe, así que el script nunca llegaba a abrir el menú.
- **Dirección de escucha:** se puede elegir entre `127.0.0.1` (solo por túnel SSH, por defecto) y `0.0.0.0` (abierto a internet).
- **Contraseña:** ya no aparece en la línea de comandos de Java; solo va en el archivo de configuración.
- **Jars:** ya no ofrece el jar `-dev` ni su propia copia `astera.jar`.
- **Versión:** usa `MC_VERSION` al lanzar el juego.
- **Copias:** se quitaron las copias duplicadas de jars en la imagen.
- **Sobrantes:** quitado `launcher.sh`.
- **Actualizar el jar:** opción `Update mod JAR` en el menú, y los jars se ordenan por versión con el más nuevo primero.

## Créditos

[open-zio](https://git.spectrum.best/SpectrumDevs/open-zio) (MIT): Scaffold, adaptado para poder ejecutarse en el proxy; Shaders, ESP y Chams, con sus archivos GLSL tal cual y el render adaptado a 1.21.4; y el sistema de macros.

Créditos del proyecto original ([godmoduleu/pingbypass](https://github.com/godmoduleu/pingbypass)):

Client developers:

- HumanBean
- suposoe
- [Tinkoprof](https://github.com/tinkoprofplus)

Client base:

- [Sydney Legacy](https://github.com/sydney-client/Sydney-Legacy)

Server-side manager and PingBypass packaging:

- godmodule

Autores de EUClient que figuran en `fabric.mod.json`: godmodule, Tinkoprof, EU, p4nda y TheNano.

El juego del VPS corre con [HeadlessMC](https://github.com/3arthqu4ke/headlessmc), de 3arthqu4ke.

**culohack:** las mejoras para 8b8t descritas arriba.

## Licencia

MIT, como el proyecto original. Ver [`LICENSE`](LICENSE).
