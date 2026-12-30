"""Publica una versión nueva.

- Con un repositorio de GitHub (recomendado): sube el código y GitHub crea el programa de Windows y de Mac solo.
- Con una carpeta compartida: crea el .exe de Windows aquí y lo deja en esa carpeta (solo Windows).
"""
import json, os, re, shutil, subprocess, sys

import actualizar, armar_version, construir

AQUI = construir.AQUI
leer = lambda f: open(os.path.join(AQUI, f), encoding="utf-8").read()


def escribir(f, t):
    with open(os.path.join(AQUI, f), "w", encoding="utf-8", newline="\n") as s: s.write(t)


def siguiente(v):
    a, b, c = actualizar.numeros(v)
    return f"{a}.{b}.{c + 1}"


def subir_version_plugin(antes):
    v = json.loads(antes["plugin/manifest.json"])["version"]
    escribir("plugin/manifest.json", antes["plugin/manifest.json"].replace(f'"version": "{v}"', f'"version": "{siguiente(v)}"'))
    escribir("plugin/main.js", antes["plugin/main.js"].replace(f'const VERSION = "{v}"', f'const VERSION = "{siguiente(v)}"'))


def publicar_carpeta(canal, version, notas):
    salida = os.path.join(AQUI, "publicar")
    shutil.rmtree(salida, ignore_errors=True)
    os.makedirs(salida)
    shutil.copyfile(construir.hacer_exe(), os.path.join(salida, actualizar.EXE))
    armar_version.armar(salida, version, notas)
    base = actualizar.base_de(canal)
    # version.json va al final: nadie ve la versión nueva hasta que el programa está completo.
    for f in (actualizar.EXE, "version.json"):
        tmp = os.path.join(base, f + ".subiendo")
        shutil.copyfile(os.path.join(salida, f), tmp)
        os.replace(tmp, os.path.join(base, f))
    print(f"\nPublicada la {version} en {base} (solo Windows: para Mac usa GitHub).")


def publicar_github(repo, version, notas):
    if not shutil.which("git"): sys.exit("Falta instalar Git: https://git-scm.com/downloads")
    if not os.path.isdir(os.path.join(AQUI, ".git")):
        sys.exit("Esta carpeta todavía no está conectada a GitHub. Sigue el paso 2 de GUIA_GITHUB_Y_MAC.md.")
    git = lambda *a: subprocess.run(["git", *a], cwd=AQUI, check=True)
    etiqueta = f"v{version}"
    if subprocess.run(["git", "tag", "-l", etiqueta], cwd=AQUI, capture_output=True, text=True).stdout.strip():
        sys.exit(f"La versión {version} ya fue publicada. Usa un número mayor.")
    escribir("notas.txt", notas or f"Versión {version}")
    git("add", "-A")
    if subprocess.run(["git", "status", "--porcelain"], cwd=AQUI, capture_output=True, text=True).stdout.strip():
        git("commit", "-m", f"Versión {version}")
    git("tag", etiqueta)
    try: git("push", "--atomic", "origin", "HEAD", etiqueta)       # o sube todo, o no sube nada
    except BaseException:
        subprocess.run(["git", "tag", "-d", etiqueta], cwd=AQUI)    # no deja una versión a medias en tu PC
        subprocess.run(["git", "reset", "-q", "HEAD~1"], cwd=AQUI)
        raise
    print(f"\nListo. GitHub está creando la {version} para Windows y Mac (tarda unos 10 minutos).\n"
          f"Míralo en: https://github.com/{repo}/actions\nCuando termine, aparece en: https://github.com/{repo}/releases")


def main():
    canal = leer("canal.txt").strip()
    if not canal:
        print("¿Dónde buscarán los demás las actualizaciones?\n"
              "  - Un repositorio público de GitHub, por ejemplo  usuario/projectbox   (Windows y Mac)\n"
              "  - Una carpeta compartida, por ejemplo  \\\\SERVIDOR\\ProjectBox         (solo Windows)")
        canal = input("Canal: ").strip()
        base = actualizar.base_de(canal)
        if not canal or not (base.startswith("https://") or os.path.isdir(base)): sys.exit("Ese canal no existe o no es válido.")
        escribir("canal.txt", canal)
    base = actualizar.base_de(canal)
    repo = re.match(r"https://github\.com/([^/]+/[^/]+)/", base)
    vieja = leer("version.txt").strip()
    version = input(f"Versión actual {vieja}. Versión a publicar [{siguiente(vieja)}]: ").strip() or siguiente(vieja)
    if not re.fullmatch(r"\d+\.\d+\.\d+", version): sys.exit("La versión debe tener la forma 2.3.0")
    notas = input("¿Qué cambió? (lo verán los demás): ").strip()
    plugin = input("¿Cambiaste algo en la carpeta plugin? (s/N): ").strip().lower().startswith("s")
    archivos = ("version.txt", "plugin/manifest.json", "plugin/main.js", "canal.txt", "notas.txt")
    antes = {f: leer(f) for f in archivos if os.path.exists(os.path.join(AQUI, f))}
    try:
        escribir("version.txt", version)
        if plugin: subir_version_plugin(antes)
        if repo: publicar_github(repo[1], version, notas)
        elif base.startswith("https://"): sys.exit("Para publicar, el canal debe ser un repositorio de GitHub o una carpeta.")
        else: publicar_carpeta(canal, version, notas)
    except BaseException:
        for f, t in antes.items(): escribir(f, t)       # si algo falla, la versión no avanza
        if "notas.txt" not in antes and os.path.exists(os.path.join(AQUI, "notas.txt")): os.remove(os.path.join(AQUI, "notas.txt"))
        raise


if __name__ == "__main__": main()
