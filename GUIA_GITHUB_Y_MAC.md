# ProjectBox 2.4: GitHub y Mac

Esta versión funciona en **Windows y Mac**. Tú publicas una vez y GitHub crea los dos programas solo.

Cómo funciona:

```
Tú: PUBLICAR.bat  ->  GitHub crea el programa de Windows, de Mac Apple Silicon y de Mac Intel
                  ->  todos ven el botón «Actualizar» (cada uno recibe el de su sistema)
```

---

## Parte 1. Preparar GitHub (una sola vez, en tu PC con Windows)

### 1. Instala Git
Descárgalo en https://git-scm.com/downloads/win e instala con todo por defecto. Cierra y vuelve a abrir PowerShell.

### 2. Crea el repositorio
1. Crea una cuenta en https://github.com (si aún no tienes).
2. Pulsa **New repository**.
3. Nombre: `projectbox`. Marca **Public**. No marques ninguna otra casilla. Pulsa **Create repository**.

**Debe ser público.** Así los programas pueden consultar si hay versión nueva sin pedir contraseña. El efecto es que **el código del programa lo puede ver cualquiera**. Tu logo, tus textos y el diseño van dentro. Si eso no te sirve, dímelo y vemos otra forma.

### 3. Conecta la carpeta del programa
Abre PowerShell dentro de la carpeta `ProjectBox 2.4` y ejecuta, cambiando `TUUSUARIO` por tu usuario de GitHub y los datos por los tuyos:

```powershell
git config --global user.name "Tu Nombre"
```
```powershell
git config --global user.email "tucorreo@ejemplo.com"
```
```powershell
git init -b main
```
```powershell
git add -A
```
```powershell
git commit -m "Primera versión"
```
```powershell
git remote add origin https://github.com/TUUSUARIO/projectbox.git
```
```powershell
git push -u origin main
```

La primera vez se abre una ventana del navegador para iniciar sesión en GitHub. Acéptala.

---

## Parte 2. Publicar una versión

1. Haz doble clic en **PUBLICAR.bat**.
2. La primera vez pregunta el canal: escribe `TUUSUARIO/projectbox`.
3. Escribe la versión. Para la primera, `2.4.0`.
4. Escribe qué cambió y responde `n` a la pregunta del plugin (si no tocaste esa carpeta).
5. El script sube todo. Entra a `https://github.com/TUUSUARIO/projectbox/actions` y espera unos **10 minutos**: deben aparecer tres tareas en verde (Windows, Mac Apple Silicon, Mac Intel) y luego «Publicar la versión».
6. En `https://github.com/TUUSUARIO/projectbox/releases` verás la versión con estos archivos:

| Archivo | Para quién |
|---|---|
| `ProjectBox.exe` | Windows |
| `ProjectBox-mac-arm64.zip` | Mac con chip M1, M2, M3 o M4 |
| `ProjectBox-mac-x86_64.zip` | Mac Intel |
| `version.json` | Lo lee el programa (no lo descargues) |

**Si una tarea sale en rojo,** abre esa tarea, copia las últimas líneas del error y mándamelas. Es la parte que más puede necesitar un ajuste la primera vez, porque no pude probarla en GitHub.

Cada versión nueva repite los pasos 1 a 6 con un número mayor (`2.4.1`, `2.4.0`...). Las personas ven el aviso de **Actualizar** al abrir el programa.


---

## Parte 3. Instalar en Mac

### Qué archivo bajar
Menú Apple › **Acerca de esta Mac**. Si dice «Chip Apple M…», baja el `arm64`. Si dice «Procesador Intel», baja el `x86_64`.

### Instalar
1. Descarga el zip desde la página de releases. Haz doble clic para descomprimirlo.
2. Arrastra **ProjectBox** a la carpeta **Aplicaciones**.
3. Ábrelo. La primera vez macOS lo bloquea porque el programa no está firmado por Apple:
   - **macOS 15 (Sequoia) o más nuevo:** pulsa **Aceptar** en el aviso, abre **Ajustes del Sistema › Privacidad y seguridad**, baja hasta el mensaje del programa y pulsa **Abrir igualmente**. Escribe tu contraseña.
   - **macOS 14 o anterior:** clic derecho sobre el programa › **Abrir** › **Abrir**.
   - **Si no aparece nada:** abre Terminal y pega esto:
     ```
     xattr -dr com.apple.quarantine /Applications/ProjectBox.app
     ```
4. Solo hace falta la primera vez. Las actualizaciones posteriores no vuelven a pedirlo.

**Permisos de Mac:** la primera vez que el programa lea Escritorio, Documentos o un disco externo, macOS pregunta si lo permites. Pulsa **Permitir**. Si un disco externo no aparece, en **Ajustes del Sistema › Privacidad y seguridad › Archivos y carpetas** activa el acceso del programa.

### Plugin en Mac
Es el mismo: página **Plugin** › **Instalar plugin** › confirmar en Creative Cloud › reiniciar Premiere (25.6 o superior).

### Actualizar en Mac
El botón **Actualizar** descarga el paquete de tu Mac, reemplaza la app y la vuelve a abrir. Deja el programa en **Aplicaciones** o en una carpeta tuya, para que pueda reemplazarse.

---

## Parte 4. Probar en tu Mac antes de repartir

No pude probar el programa en una Mac, así que hazlo tú con esta lista:

- [ ] Se abre sin errores y se ve con letras de buen tamaño (ni muy chicas ni muy grandes).
- [ ] **Nuevo proyecto:** sueltas una carpeta, eliges destino y se crean las carpetas.
- [ ] **Organizar un .prproj:** abres uno, pruebas **Buscar faltantes › Toda la Mac** y eliges **Guardar la copia en**.
- [ ] **Plugin:** se instala, aparece «Conectado» y ordena los bins en Premiere.
- [ ] **Actualizar:** publica una versión más alta y comprueba que el botón la instala.

Para probar el código sin esperar a GitHub, en Terminal, dentro de la carpeta:

```
python3 -m pip install -r requisitos.txt
python3 projectbox.pyw
```

---

## Si más adelante quieres evitar los avisos de Mac
Hace falta una cuenta de **Apple Developer** (99 USD al año) para firmar y notarizar el programa. Con ella ya no aparece el bloqueo. Se puede agregar al mismo flujo de GitHub.

## Qué cambió en la 2.4
- Mac Apple Silicon y Mac Intel, con el mismo código.
- Actualización automática para los tres sistemas.
- Publicación con un clic: GitHub crea todos los programas.
- Tamaño de letra corregido para Mac.
- Búsqueda de archivos faltantes en Mac: tu carpeta personal y los discos conectados.
