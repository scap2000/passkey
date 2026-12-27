# Pico W como segundo factor FIDO2: diagnóstico y prueba local

## Estado actual (27/12/2026)

La Pico funciona como autenticador FIDO2 USB en Ubuntu: se verificaron registro y autenticación en Firefox y Brave. El usuario confirmó que en Gmail el primer uso tras conectar pide PIN y BOOTSEL, el siguiente uso dentro de la ventana de diez minutos pide solo BOOTSEL y reconectar vuelve a exigir PIN. Tras instalar la revisión USB, Windows ya mostró el diálogo del PIN de la Pico; aún falta confirmar un registro y una autenticación completos allí. Android no se probó. La aplicación local presentó un bloqueo intermitente posterior a otras pruebas correctas y queda pendiente de diagnóstico. Chromium/Chrome en Ubuntu no se probó.

El parpadeo verde constante al conectar es el patrón normal de espera de esta compilación: 500 ms encendido y 500 ms apagado (`MODE_MOUNTED`). El LED integrado de la Pico W es monocromático; los colores de estado previstos requieren un LED RGB externo. El parpadeo por sí solo no significa que haya una solicitud FIDO en curso ni que la sesión del PIN esté abierta.

Estado al 25/12/2026: **Pico flasheada y detectada como FIDO HID; registro y autenticación WebAuthn verificados en Firefox**. El registro previo mostró `CAFE:4000 Raspberry Pi Pico HID Keyboard`; luego se identificó la misma placa en BOOTSEL como `2e8a:0003 Raspberry Pi RP2 Boot`. El `picotool` preinstalado v2.1.1 no tenía comandos USB; se descargó v2.3.1 de [pico-sdk-tools](https://github.com/raspberrypi/pico-sdk-tools/releases/tag/v2.3.1-0). El usuario ejecutó `save -a -v` con `sudo`: se guardaron 2.097.152 bytes, verificación de flash `OK`, SHA-256 `1b67de39864e8728553c9e928bf8ce993bf35072810c881b3c514fca891aafb4`, permisos `0600`. El usuario confirmó que la copia cifrada se descifra con el mismo hash; se comprobó su existencia en `~/Pico-Backups/pico-teclado-flash.bin.gpg` y se restringieron permisos a `0600`. Con autorización del usuario se copió el UF2 a `RPI-RP2`. Después `lsusb` muestra `2e8a:10fe Pol Henarejos Pico Key`, y `python-fido2` detecta `/dev/hidraw5` como único FIDO HID. CTAP2 responde como usuario `santiago`, con versiones FIDO 2.0 a 2.3 y protocolos PIN 1/2. Más tarde `clientPin: true` confirmó PIN configurado. La app registró una credencial y la autenticación real elevó su contador de firmas; el servidor registró HTTP 200 en `/register/finish` y `/authenticate/finish`. El usuario confirmó que las pruebas se hicieron en Firefox. Brave está instalado como snap; no se detectaron Chromium/Chrome ni `fido2-token`. La placa usada se identificó por su número de serie BOOTSEL.

## 1. Diagnóstico en tu Ubuntu, con solo la Pico elegida

Ejecutá en una terminal local:

```bash
lsusb
sudo dmesg -w
lsblk -o NAME,LABEL,TRAN,MOUNTPOINTS
command -v fido2-token || true
command -v chromium || command -v google-chrome || true
command -v firefox || true
command -v brave-browser || true
```

Conectá **solo una** Pico y compará antes/después. En esta Pico se observó `2e8a:0003` y `RPI-RP2`; con Pico FIDO el README oficial documenta `2e8a:10fe`. Otros IDs no prueban por sí solos qué firmware está instalado. No uses `sudo` para abrir el navegador. Si estos comandos muestran una placa distinta o datos importantes, detené el procedimiento de flasheo.

## 2. Firmware y respaldo antes de modificar

El proyecto oficial [pico-fido](https://github.com/polhenarejos/pico-fido) admite RP2040 y documenta PIN y presencia física. Su [release estable v8.0](https://github.com/polhenarejos/pico-fido/releases/tag/v8.0) es el más reciente marcado como `Latest` durante esta revisión. La API oficial enumera `pico_fido_pico-8.0.uf2` y `pico_fido_pico2-8.0.uf2`, pero **ningún UF2 etiquetado específicamente para Pico W**. El fabricante [anunció soporte para Pico W desde v5.8](https://www.picokeys.com/2023/11/21/pico-fido-5-8/). Se compiló el tag oficial v8.0 (`6ffcb81191c7f4e44337e0eaecc788ba6db03b75`) con SDK 2.2.0 y `PICO_BOARD=pico_w`. Se desactivaron OATH y OTP; FIDO HID quedó habilitado, VID/PID `2e8a:10fe`. También se activó `FORCE_BUTTON_WAIT=ON`: el código v8.0 desactiva por defecto la espera de botón hasta su configuración, y este build debe exigir BOOTSEL en cada operación FIDO que pida presencia. La fuente v8.0 requirió una corrección mínima en el submódulo: eliminar el `#ifdef CYW43_WL_GPIO_LED_PIN` alrededor de `#define PHY_LED_DRIVER_CYW43 0x4` en `src/fs/phy.h`, porque `led.c` usa ese identificador en Pico W y el build original fallaba. El UF2 generado está en [`firmware/pico_fido_pico_w_v8.0.uf2`](firmware/pico_fido_pico_w_v8.0.uf2), 1.396.736 bytes, SHA-256 `a29985f51f214973318cd5d013fd0d2f307bf60129b4b6cf03c470076ad369a5`. `picotool info` confirma familia `rp2040` y nombre `pico_fido`. `CYW43_LWIP=0` en los flags de compilación: no se habilitó red Wi-Fi; el chip se usa para el LED. **Aún no está probado en hardware.**

**Respaldo:** BOOTSEL permite leer la flash completa mediante `picotool`, pero no es una exportación segura ni selectiva de credenciales. Puede incluir claves privadas, PIN derivado y otros secretos: guardá el volcado fuera del repositorio, con cifrado y acceso limitado. Si ya hay cuentas asociadas, mantené sus métodos de recuperación activos. Nunca compartas el volcado. Con la Pico actual en BOOTSEL, el siguiente comando **solo lee** flash, pero pide tu contraseña local de `sudo`:

```bash
sudo /tmp/passkey-backup/picotool/picotool save -a -v /tmp/passkey-backup/pico-teclado-flash.bin -t bin
sudo chown "$USER:$USER" /tmp/passkey-backup/pico-teclado-flash.bin
chmod 600 /tmp/passkey-backup/pico-teclado-flash.bin
sha256sum /tmp/passkey-backup/pico-teclado-flash.bin
```

El comando se completó y verificó. No compartas el archivo. `/tmp` puede borrarse al reiniciar; trasladá el respaldo a almacenamiento cifrado antes de flashear. Una forma local es `gpg --symmetric --cipher-algo AES256 --output "$HOME/Pico-Backups/pico-teclado-flash.bin.gpg" /tmp/passkey-backup/pico-teclado-flash.bin` después de crear `~/Pico-Backups` con `mkdir -m 700`; verificá con `gpg --decrypt "$HOME/Pico-Backups/pico-teclado-flash.bin.gpg" | sha256sum` y compará con el hash anterior. Ingresá la frase de cifrado solo en el diálogo local y conservála fuera de la Pico. `RPI-RP2` es el cargador, **no** una copia del firmware actual. Copiar un nuevo UF2 puede sobrescribir código y afectar datos; `picotool erase` o un firmware *nuke* los destruye. Ninguna de estas acciones está autorizada todavía.

El flasheo autorizado se completó con `udisksctl mount -b /dev/sdc1`, `cp firmware/pico_fido_pico_w_v8.0.uf2 /run/media/santiago/RPI-RP2/` y `sync`. La Pico se reinició y apareció como `2e8a:10fe`. Para repetirlo en esta misma placa: mantené BOOTSEL al conectar USB, verificá `RPI-RP2`, copiá el UF2 verificado a esa unidad y esperá a que se reinicie. Verificá el número de serie BOOTSEL antes de copiar el UF2.

### Compilación reproducible del UF2 preparado

```bash
git clone --branch v8.0 --depth 1 --recurse-submodules https://github.com/polhenarejos/pico-fido.git /tmp/pico-fido-v8
git clone --branch 2.2.0 --depth 1 --recurse-submodules https://github.com/raspberrypi/pico-sdk.git /tmp/pico-sdk
git -C /tmp/pico-fido-v8/pico-keys-sdk apply /home/santiago/Projects/passkey/firmware/pico-w-led.patch
cmake -S /tmp/pico-fido-v8 -B /tmp/build-pico-w \
  -DPICO_SDK_PATH=/tmp/pico-sdk -DPICO_BOARD=pico_w -DCMAKE_BUILD_TYPE=Release \
  -DENABLE_OATH_APP=OFF -DENABLE_OTP_APP=OFF -DFORCE_BUTTON_WAIT=ON
cmake --build /tmp/build-pico-w -j 4
sha256sum /tmp/build-pico-w/pico_fido.uf2
```

La compilación local usó exactamente esas opciones, aunque las rutas de trabajo fueron `/tmp/passkey-backup/pico-fido-v8`, `/tmp/passkey-backup/pico-sdk` y `/tmp/passkey-backup/build-pico-w`. Los submódulos de dependencias se obtienen durante CMake; el hash del UF2 puede cambiar si esas referencias remotas cambian. El artefacto usado en esta prueba tiene el hash anotado arriba.

## 3. Permisos, PIN y botón

En Ubuntu instalá herramientas con `sudo apt install fido2-tools libfido2-1` si faltan. Primero revisá `ls -l /dev/hidraw*` y `udevadm info -q property -n /dev/hidrawN`; probá `fido2-token -L` como usuario normal. Si falla por permisos, revisá las reglas de `libfido2`/`udev` instaladas antes de agregar una regla para el VID/PID exacto observado. Una regla local mínima para un dispositivo confirmado puede usar `SUBSYSTEM=="hidraw", ATTRS{idVendor}=="2e8a", ATTRS{idProduct}=="10fe", TAG+="uaccess"`; instalala en `/etc/udev/rules.d/70-pico-fido.rules`, ejecutá `sudo udevadm control --reload-rules`, reconectá y repetí la prueba. Evitá `MODE="0666"`.

El acceso de usuario funciona: `/dev/hidraw5` tiene ACL `user:santiago:rw-`, y `python-fido2` obtuvo `get_info()` sin root. No hizo falta instalar regla udev. El navegador llevó al dispositivo a `clientPin: true`; no se registró ni se mostró el PIN. El script `python3 set_pin.py` queda disponible solo si se repite la prueba con una Pico sin PIN; no cambia un PIN existente. Alternativamente, `fido2-token` de `fido2-tools` permite inspección si se instala. La prueba de este repo pide `userVerification=required` y el servidor comprueba UV. El PIN **no sustituye** la presencia física.

El código v8.0 para RP2040 (`pico-keys-sdk/src/button.c`) lee **BOOTSEL** como botón de presencia durante operación normal. No hace falta pulsador externo para el build preparado. **No desactives el requisito de presencia para pasar las pruebas.** La respuesta del botón sigue pendiente de verificación física tras flashear.

## 4. Aplicación local de prueba

La app usa Flask y la biblioteca mantenida `webauthn`. Guarda la contraseña con hash de Werkzeug; valida desafío, origen, RP ID, firma, contador y UV. La cuenta solo llega a `/private` tras contraseña **y** Pico. Usa credencial no residente para no guardar una cuenta de prueba en la Pico. Se verificó con Flask 3.1.3 y `webauthn` 2.8.0: creación de usuario, primer factor, opciones de registro con UV `required` y `/private` en 403 antes y después de contraseña. Se inició en `127.0.0.1:5000`; `curl` confirmó HTTP 200 en `/` y 403 en `/private`. Falta la prueba con autenticador real. Si el servidor ya no está ejecutándose, iniciá desde Ubuntu local:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Abrí `http://localhost:5000` (usá exactamente `localhost`, no `127.0.0.1`). Creá cuenta de prueba con contraseña nueva, ingresá la contraseña, registrá la Pico, cerrá sesión, ingresá otra vez y autenticá con Pico. Abrí `/private`: debe responder 200 solo tras el segundo factor. Repetí sin la Pico: debe permanecer en 403. Repetí en cada navegador instalado, con PIN y el botón físico cuando los solicite. No uses cuentas reales. La base de prueba queda en `instance/demo.db` y está excluida de Git.

## 5. Resultados reales

| Navegador | Detección USB | Registro FIDO2 | Autenticación | PIN/UV | Presencia física | Error/solución |
|---|---|---|---|---|---|---|
| Firefox | Sí: Linux `2e8a:10fe` y FIDO HID | Sí: `/register/finish` 200 | Sí: `/authenticate/finish` 200, `/private` 200 y contador de firma incrementado; sin Pico no terminó | Sí: `clientPin: true` y UV exigido/verificado | Sí, inferido por build `FORCE_BUTTON_WAIT=1` y ceremonias completadas | La interfaz anterior no guiaba el orden; se reemplazó por asistente de cuatro pasos |
| Chromium/Chrome | No instalado aquí | Pendiente | Pendiente | Pendiente | Pendiente | Instalar o comprobar en Ubuntu local |
| Brave | Sí: Linux `2e8a:10fe` y FIDO HID | Sí: segunda cuenta de prueba, `/register/finish` 200 y segunda credencial en la base | Sí: ingreso nuevo, `/authenticate/finish` 200, `/private` 200; contador de esa credencial llegó a 10 | Sí: UV requerido y verificado; PIN ya activo | Sí, por build `FORCE_BUTTON_WAIT=1` y BOOTSEL pulsado en ambas ceremonias | Sin errores en registro ni ingreso |

Se observó registro y autenticación reales en Firefox. Luego, con el asistente actualizado, el servidor registró un ingreso con contraseña, `/authenticate/finish` HTTP 200 y `/private` HTTP 200; tras cerrar sesión y volver a ingresar, registró otra autenticación HTTP 200. El contador de firma de la primera credencial llegó a 8. En la prueba negativa, el usuario cerró sesión, desconectó la Pico y volvió a ingresar la contraseña: `lsusb` y `python-fido2` mostraron cero llaves FIDO, el servidor recibió `/authenticate/begin` pero ninguna respuesta `/authenticate/finish`, y Firefox siguió pidiendo la Pico. Se había comprobado además que `/private` devuelve 403 tras contraseña sin segundo factor. Después el usuario reconectó la misma Pico y probó Brave: primero ingresó con la cuenta ya registrada; después creó una segunda cuenta de prueba, la registró desde Brave y completó ingreso nuevo. El servidor registró `/register/finish`, `/authenticate/finish` y `/private` con HTTP 200. La base contiene dos credenciales, ambas usadas; el contador de la segunda llegó a 10. El usuario confirmó «Acceso completo» en Brave.

## Windows y Android

Windows: la compilación anterior mostró “dispositivo USB no reconocido o tuvo un mal funcionamiento” en varios cables. En el Administrador de dispositivos, el usuario leyó “Device cannot start. A device which does not exist was specified”; el código numérico no quedó confirmado. Ubuntu registró “unable to get BOS descriptor or descriptor too short”; esa compilación HID anunciaba `bcdUSB=0x0210` sin descriptor BOS. La revisión instalada anuncia USB 2.0 (`bcdUSB=0x0200`) para HID solo. Después del cambio, el usuario informó que Windows le pidió el PIN de la Pico. Esto confirma comunicación suficiente para mostrar ese diálogo, pero aún no verifica registro ni autenticación completos en Windows. En un sitio de prueba local, `localhost` debe servirlo el propio Windows o requerir HTTPS válido si la app corre en otra máquina.

Android: comprobá que el teléfono soporte USB OTG/host y usá un adaptador de datos adecuado. Probá Chrome con un sitio WebAuthn de prueba bajo HTTPS o una app local ejecutada en el propio Android; `localhost` de Ubuntu no es el teléfono. La compatibilidad exacta de CTAP por USB depende de Android, navegador y teléfono, y queda pendiente de prueba real.

## Seguridad y recuperación

El RP2040 no tiene la protección física de claves de un autenticador comercial: un atacante con acceso a la flash podría extraer secretos, según el propio [README del proyecto](https://github.com/polhenarejos/pico-fido#security-considerations). No habilites Wi-Fi para esta prueba. No retires Microsoft Authenticator ni otros factores. Antes de registrar una cuenta real, conservá un segundo método y códigos de recuperación fuera de la Pico. Si perdés la llave, ingresá con ese método, revocá la credencial perdida y registrá otra. El respaldo bruto de flash no equivale a un método de recuperación probado.

## Variante experimental: indicador de sesión de PIN

Se compiló una variante para `pico_w` desde el mismo tag v8.0. La revisión actual está en [`firmware/pico_fido_pico_w_session_v8.0.uf2`](firmware/pico_fido_pico_w_session_v8.0.uf2), SHA-256 `bbb2967e16581c65df589c11cf59cb3ff221c26a4b1e38e284228353be9032b6`. `picotool info` confirma familia `rp2040` y nombre interno `pico_fido`; CMake compiló al 100 %. La revisión anterior se flasheó con autorización en la Pico BOOTSEL serie `E0C9125B0D9B`. Ubuntu la detectó como `2e8a:10fe Pol Henarejos Unbroken Passkey`. En Firefox, una autenticación nueva terminó en “Acceso completo”, pero la segunda volvió a pedir PIN dentro de diez minutos. Se preparó una revisión que anuncia `uv` durante la ventana abierta y admite solicitudes CTAP con `options.uv=true` solo entonces. Su primera compilación se flasheó, pero `python-fido2` rechazó GetInfo por CBOR no canónico: la opción `uv` estaba en el orden incorrecto. La revisión siguiente corrigió ese orden y se flasheó en la misma Pico, verificada por serial `E0C9125B0D9B`. Ubuntu la detectó como `2e8a:10fe Pol Henarejos Unbroken Passkey`; `python-fido2` leyó GetInfo correctamente. Firefox completó el primer ingreso, pero volvió a pedir PIN en el segundo. Se identificó que `CTAPHID_INIT` llama `init_fido()` en cada conexión y esa función borraba el estado de sesión. La revisión actual conserva el estado hasta el vencimiento de diez minutos y se flasheó en la Pico serie `E0C9125B0D9B`. Ubuntu la detectó como `2e8a:10fe Pol Henarejos Unbroken Passkey`; CTAP GetInfo respondió con `uv: false` antes del PIN. Firefox completó el primer ingreso y una conexión CTAP nueva leyó `uv: true`, confirmando que la ventana quedó abierta. El segundo ingreso en Firefox falló antes de que el usuario pudiera presionar BOOTSEL; la app no recibió una respuesta de autenticación. La especificación CTAP2.1 permite que el navegador solicite un token mediante `getPinUvAuthTokenUsingUvWithPermissions` (subcomando `0x06`); esa operación faltaba en el firmware y la revisión actual la implementa solo durante la ventana abierta por un PIN válido. La ventana no se extiende al emitir un token y BOOTSEL sigue siendo obligatorio para autenticar. La revisión con el comando UV se flasheó y se verificó en Firefox: un primer ingreso pidió PIN y BOOTSEL; el segundo, dentro de diez minutos, terminó en “Acceso completo” solo con BOOTSEL. El servidor elevó el contador de firma de la credencial de prueba a 27 y exige UV. Luego, otra ceremonia de la app local quedó esperando “Touch your security key”; una consulta HID adicional también quedó esperando. El usuario informó que Gmail sí completa autenticaciones: PIN al conectar, solo BOOTSEL en un segundo uso y PIN otra vez tras reconectar. La app local tiene un bloqueo intermitente pendiente de diagnóstico. El acceso USB requirió ejecutar los comandos de diagnóstico y copia fuera del sandbox.

La variante indica verde intermitente al estar cerrada, azul fijo durante diez minutos desde la última verificación correcta del PIN, magenta rápido mientras procesa y amarillo al esperar BOOTSEL. El estado de sesión vuelve a cerrado al vencer los diez minutos y se pierde al desconectar. La presencia física con BOOTSEL sigue requerida. El LED integrado de la Pico W es de un solo color: los colores solo se verán con un LED RGB externo; sin él se verán los distintos patrones de encendido.

**Límite importante:** el indicador azul significa que la Pico verificó un PIN recientemente. Esta revisión ofrece verificación de usuario almacenada durante diez minutos mediante `uv` de CTAP, pero el navegador decide si usa esa opción. No se garantiza que Firefox, Brave o un servicio dejen de pedir el PIN. El token de PIN conserva su límite inicial de uso de 30 segundos, tal como requiere CTAP. La presencia BOOTSEL sigue requerida. La reutilización real debe probarse en cada navegador antes de considerarla funcional.

Para un LED RGB de **cátodo común**, conectá el cátodo a un pin GND de la Pico. Conectá cada color mediante su **propia resistencia de 470 Ω**: rojo a GP16, verde a GP17 y azul a GP18. Usá únicamente 3,3 V de los GPIO; no conectes el LED a 5 V ni unas dos GPIO directamente. Confirmá el patillaje del LED con su ficha técnica, porque el orden de las patas varía. Si se usa un módulo WS2812 o un LED de ánodo común, este cableado y firmware no corresponden. No se conectó ningún LED en esta sesión.

Para reproducir esta compilación, cloná `pico-fido` v8.0 con submódulos y `pico-sdk` 2.2.0 como arriba, y aplicá los parches nuevos en lugar del parche LED anterior:

```bash
git -C /tmp/pico-fido-v8 apply "$PWD/firmware/pico-w-session-fido.patch"
git -C /tmp/pico-fido-v8/pico-keys-sdk apply "$PWD/firmware/pico-w-session-sdk.patch"
cmake -S /tmp/pico-fido-v8 -B /tmp/build-pico-w-session \
  -DPICO_SDK_PATH=/tmp/pico-sdk -DPICO_BOARD=pico_w -DCMAKE_BUILD_TYPE=Release \
  -DENABLE_OATH_APP=OFF -DENABLE_OTP_APP=OFF -DFORCE_BUTTON_WAIT=ON \
  -DPASSKEY_RGB_GPIO=ON
cmake --build /tmp/build-pico-w-session -j 4
picotool info /tmp/build-pico-w-session/pico_fido.uf2
```

**Antes de repetir el flasheo:** si registraste cuentas reales, hacé un respaldo cifrado nuevo de los 2 MiB de flash. El respaldo viejo corresponde al firmware de teclado y no contiene las credenciales FIDO actuales. La autorización previa cubría datos de prueba de la Pico serie `E0C9125B0D9B`. Tras el uso en Gmail, tratá las credenciales como datos reales: hacé un respaldo cifrado nuevo y confirmá su verificación antes de cualquier flash adicional.

Con la Pico en BOOTSEL en Ubuntu, ejecutá `./scripts/backup-current-pico.sh`. El usuario confirmó “Respaldo cifrado verificado” el 26/12/2026; se comprobó que `~/Pico-Backups/unbroken-passkey-20261226-163345.bin.gpg` existe con permisos `0600` y tamaño 880.541 bytes, sin leer su contenido. El script comprueba el número de serie, lee y verifica 2 MiB, pide una frase de cifrado mediante GPG y comprueba que el archivo cifrado se descifre exactamente igual. Guarda el resultado en `~/Pico-Backups/` con permisos privados. Ingresá la frase de cifrado solo en tu equipo y no compartas el archivo; el script borra la copia temporal sin cifrar al salir. Si `picotool` ya no está en `/tmp/passkey-backup/picotool/picotool`, reinstalá la versión v2.3.1 usada antes antes de ejecutar este paso.

La revisión USB se instaló tras la autorización y el respaldo cifrado verificado. `./scripts/install-windows-fix.sh` comprobó número de serie, hash UF2 y presencia del respaldo; el commit `703cd0c` se creó antes de copiar el UF2. Windows mostró el diálogo del PIN después de esta instalación. El registro y la autenticación completos en Windows siguen pendientes.
