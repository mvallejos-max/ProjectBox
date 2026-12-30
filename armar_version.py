"""Arma version.json a partir de los paquetes de una carpeta (uno por sistema).

Uso:  python armar_version.py CARPETA VERSION [ARCHIVO_DE_NOTAS]
"""
import hashlib, json, os, sys

import actualizar


def armar(carpeta, version, notas=""):
    paquetes = {}
    for plat, archivo in actualizar.ARCHIVOS.items():
        ruta = os.path.join(carpeta, archivo)
        if os.path.isfile(ruta):
            with open(ruta, "rb") as f: huella = hashlib.file_digest(f, "sha256").hexdigest()
            paquetes[plat] = {"archivo": archivo, "sha256": huella, "peso": os.path.getsize(ruta)}
    if "windows" not in paquetes: raise SystemExit("Falta el programa de Windows en " + carpeta)
    # sha256 y peso de Windows también arriba: así los programas 2.1 y 2.2 siguen actualizándose.
    info = {"version": version, "notas": notas, "plataformas": paquetes,
            "sha256": paquetes["windows"]["sha256"], "peso": paquetes["windows"]["peso"]}
    with open(os.path.join(carpeta, "version.json"), "w", encoding="utf-8") as f: json.dump(info, f, ensure_ascii=False, indent=1)
    return info


if __name__ == "__main__":
    if len(sys.argv) < 3: sys.exit(__doc__)
    notas = open(sys.argv[3], encoding="utf-8").read().strip() if len(sys.argv) > 3 and os.path.isfile(sys.argv[3]) else ""
    r = armar(sys.argv[1], sys.argv[2], notas)
    print("version.json con:", ", ".join(r["plataformas"]))
