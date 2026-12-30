"""Empaqueta el plugin (.ccx) y el programa: .exe en Windows, .app en Mac. Se ejecuta en el sistema para el que se crea."""
import json, os, shutil, subprocess, sys, tempfile, zipfile

import actualizar

AQUI = os.path.dirname(os.path.abspath(__file__))
MAC = sys.platform == "darwin"


def hacer_ccx(salida):
    """Un .ccx es un zip con manifest.json en la raíz."""
    plugin = os.path.join(AQUI, "plugin")
    with open(os.path.join(plugin, "manifest.json"), encoding="utf-8") as f: ident = json.load(f)["id"]
    ruta = os.path.join(salida, f"{ident}_premierepro.ccx")
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        for raiz, _, nombres in os.walk(plugin):
            for x in sorted(nombres):
                p = os.path.join(raiz, x)
                z.write(p, os.path.relpath(p, plugin).replace("\\", "/"))
    return ruta


def hacer_icns():
    """El ícono de Mac sale del mismo logo.png, con las herramientas que trae macOS."""
    iconos = os.path.join(tempfile.mkdtemp(), "icono.iconset")
    os.makedirs(iconos)
    for lado in (16, 32, 128, 256, 512):
        for esc in (1, 2):
            px, sufijo = lado * esc, "@2x" if esc == 2 else ""
            subprocess.run(["sips", "-z", str(px), str(px), os.path.join(AQUI, "logo.png"), "--out",
                            os.path.join(iconos, f"icon_{lado}x{lado}{sufijo}.png")], check=True, stdout=subprocess.DEVNULL)
    salida = os.path.join(AQUI, "icono.icns")
    subprocess.run(["iconutil", "-c", "icns", iconos, "-o", salida], check=True)
    return salida


def hacer_exe():
    """Crea el programa de este sistema y devuelve su ruta dentro de dist/."""
    os.replace(hacer_ccx(AQUI), os.path.join(AQUI, "plugin.ccx"))
    try:
        datos = ["logo.png", "marca.svg", "version.txt", "canal.txt", "plugin.ccx"]
        args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", "ProjectBox"]
        if MAC: args += ["--onedir", "--icon", hacer_icns(), "--osx-bundle-identifier", "com.projectbox.app"]
        else: args += ["--onefile", "--icon", "icono.ico"]
        for d in datos: args += ["--add-data", f"{d}{os.pathsep}."]
        args += ["--add-data", f"fuentes{os.pathsep}fuentes"]
        for d in ("manifest.json", "reglas.js"): args += ["--add-data", f"plugin/{d}{os.pathsep}plugin"]
        subprocess.run([*args, "projectbox.pyw"], cwd=AQUI, check=True)
    finally:
        try: os.remove(os.path.join(AQUI, "plugin.ccx"))
        except OSError: pass
    return os.path.join(AQUI, "dist", actualizar.APP if MAC else actualizar.EXE)


def hacer_paquete():
    """Deja en salida/ el archivo listo para publicar, con el nombre que espera el actualizador."""
    programa = hacer_exe()
    salida = os.path.join(AQUI, "salida")
    shutil.rmtree(salida, ignore_errors=True)
    os.makedirs(salida)
    destino = os.path.join(salida, actualizar.ARCHIVOS[actualizar.plataforma()])
    if MAC: subprocess.run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", programa, destino], check=True)
    else: shutil.copyfile(programa, destino)
    return destino


if __name__ == "__main__":
    print("Listo:", hacer_paquete())
