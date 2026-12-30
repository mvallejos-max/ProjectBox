# ProjectBox 2.4

## Archivos .bat
- **INICIAR.bat**: abre el programa desde el código, para probar cambios.
- **CREAR_EXE.bat**: crea `salida/ProjectBox.exe`.
- **PUBLICAR.bat**: lanza una versión nueva para todo el equipo.

Necesitas Python 3.11 o superior en la PC donde compilas. Los demás solo necesitan el .exe.

## Publicar una versión (solo tú)
1. Cambia lo que quieras en el código o en el diseño (la hoja de estilo es `ESTILO`, en `projectbox.pyw`).
2. Abre `PUBLICAR.bat`. La primera vez pregunta el canal:
   - una carpeta compartida que todos vean con la **misma ruta**, por ejemplo `\\SERVIDOR\ProjectBox`, o
   - un repositorio **público** de GitHub, por ejemplo `miguel/projectbox`.
3. Escribe el número de versión y qué cambió.
4. La primera vez, reparte el .exe a mano. Desde ahí, a cada persona le aparece el botón **Actualizar**.

Quien pueda escribir en el canal puede enviar un programa a todo el equipo: deja a los demás solo con lectura.
El canal queda grabado en `canal.txt`. Cada persona puede cambiar el suyo en Ajustes.

## Adornos de temporada
Los de año nuevo aparecen del 26 de diciembre al 1 de enero y se quitan solos el 2, sin actualizar nada.
Para agregar otra temporada, edita `adornos.py` y publica una versión. Cada persona puede apagarlos en Ajustes.

## Plugin
Se instala desde la página **Plugin** del programa. Pide Premiere 25.6 o superior y Creative Cloud Desktop.
El panel debe estar visible para recibir proyectos.

Pide acceso completo a archivos porque lee las órdenes del programa e importa material de cualquier carpeta.

## Cambiar carpetas, bins o palabras clave
Todo está en `plugin/reglas.js`. Lo usan el programa y el plugin: después de cambiarlo, publica respondiendo «s» a la pregunta del plugin.

## Cómo se decide el tipo
1. Por la extensión (.mp4 es video, .mp3 es música…).
2. Luego por palabras del nombre del archivo o de su carpeta: `sfx`, `whoosh`, `efectos`, `voz`, `locución`, `broll`, `logo`, `overlay`…
3. Un audio sin ninguna pista queda como música. Se corrige en la lista antes de crear el proyecto.

LUTs, presets y MOGRT se copian a su carpeta, pero Premiere no los importa como clips.

## Carpeta de salida (2.2)
En Nuevo proyecto se elige d�nde guardarlo. En Organizar se elige d�nde guardar la copia y se muestra el espacio libre del disco; si no alcanza, no deja empezar.

## Mac y GitHub (2.4)
El programa funciona en Windows y Mac. Para crear y repartir las dos versiones, lee **GUIA_GITHUB_Y_MAC.md**.
- **CREAR_EXE.bat** crea el programa de Windows en la carpeta salida.
- **PUBLICAR.bat** sube el código a GitHub y GitHub crea los paquetes de Windows, Mac Apple Silicon y Mac Intel.
- El programa de Mac se crea en Mac (o en GitHub): no se puede crear desde Windows.

