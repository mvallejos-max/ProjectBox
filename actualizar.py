"""Actualizaciones: mira version.json en el canal, descarga, comprueba y reemplaza el programa (Windows y Mac)."""
import hashlib, json, os, platform, re, shutil, subprocess, sys, tempfile, urllib.request, zipfile

EXE = "ProjectBox.exe"
APP = "ProjectBox.app"
# Un paquete por sistema. En Mac, Apple Silicon e Intel son distintos.
ARCHIVOS = {"windows": EXE, "mac-arm64": "ProjectBox-mac-arm64.zip", "mac-x86_64": "ProjectBox-mac-x86_64.zip"}


def plataforma():
    if sys.platform == "win32": return "windows"
    if sys.platform == "darwin": return "mac-" + ("arm64" if platform.machine() == "arm64" else "x86_64")
    return sys.platform


def ruta_programa():
    """Lo que se reemplaza al actualizar: el .exe en Windows; la carpeta .app completa en Mac."""
    if sys.platform != "darwin": return sys.executable
    p = os.path.realpath(sys.executable)
    while p != "/" and not p.endswith(".app"): p = os.path.dirname(p)
    return p if p.endswith(".app") else os.path.realpath(sys.executable)


def base_de(canal):
    """Acepta una carpeta (red o Drive), una dirección https o un repositorio de GitHub."""
    canal = os.path.expandvars(canal.strip().strip('"')).rstrip("/\\")
    m = re.fullmatch(r"(?:https://github\.com/)?([\w.-]+/[\w.-]+?)(?:\.git)?(?:/releases(?:/latest)?)?", canal)
    if m and not os.path.isdir(canal): return f"https://github.com/{m[1]}/releases/latest/download"
    if canal.lower().startswith("http://"): raise ValueError("El canal debe empezar por https://")
    return canal


def _abrir(base, nombre):
    if base.lower().startswith("https://"):
        r = urllib.request.urlopen(urllib.request.Request(f"{base}/{nombre}", headers={"User-Agent": "ProjectBox"}), timeout=20)
        if not r.geturl().lower().startswith("https://"): raise OSError("Redirección no segura.")
        return r
    return open(os.path.join(base, nombre), "rb")


def numeros(v): return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def consultar(canal, plat=None):
    """Lee version.json y devuelve los datos del paquete que corresponde a este sistema."""
    plat = plat or plataforma()
    with _abrir(base_de(canal), "version.json") as f: d = json.loads(f.read(1 << 20).decode("utf-8"))
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(d["version"])): raise ValueError("version.json no es válido.")
    if "plataformas" in d: paq = d["plataformas"].get(plat)
    else: paq = {"archivo": EXE, "sha256": d["sha256"], "peso": d.get("peso", 0)} if plat == "windows" else None   # formato antiguo
    if not paq: raise ValueError("Esta versión todavía no está publicada para tu sistema.")
    if not (re.fullmatch(r"[0-9a-f]{64}", str(paq["sha256"])) and re.fullmatch(r"[\w.-]+", str(paq["archivo"]))):
        raise ValueError("version.json no es válido.")
    return {"version": d["version"], "sha256": paq["sha256"], "notas": str(d.get("notas", "")),
            "peso": int(paq.get("peso", 0)), "archivo": paq["archivo"]}


def descargar(canal, info, avance=lambda pct: None, carpeta=None):
    """Baja el paquete junto al programa actual (mismo disco) y comprueba la huella antes de aceptarlo."""
    carpeta = carpeta or os.path.dirname(ruta_programa())
    try: fd, tmp = tempfile.mkstemp(prefix="actualizacion_", suffix=".tmp", dir=carpeta)
    except OSError:
        raise OSError("No hay permiso para escribir en la carpeta donde está el programa. "
                      "Muévelo a Documentos (o a Aplicaciones en Mac) y vuelve a intentarlo.")
    huella, n = hashlib.sha256(), 0
    try:
        with os.fdopen(fd, "wb") as salida, _abrir(base_de(canal), info.get("archivo", EXE)) as f:
            while trozo := f.read(1 << 20):
                salida.write(trozo)
                huella.update(trozo)
                n += len(trozo)
                if info["peso"]: avance(min(99, n * 100 // info["peso"]))
        if huella.hexdigest() != info["sha256"]:
            raise OSError("La descarga no coincide con la versión publicada. Vuelve a intentarlo en unos minutos.")
        return tmp
    except BaseException:
        os.remove(tmp)
        raise


def _extraer(paquete, destino):
    """ditto conserva permisos y firma de la app; sin él (pruebas en otros sistemas) se usa zipfile."""
    if shutil.which("ditto"): subprocess.run(["ditto", "-x", "-k", paquete, destino], check=True)
    else:
        with zipfile.ZipFile(paquete) as z: z.extractall(destino)


def _reemplazar_app(paquete, app):
    carpeta = os.path.dirname(app)
    tmp = tempfile.mkdtemp(prefix="actualizacion_", dir=carpeta)
    try:
        _extraer(paquete, tmp)
        nuevas = [x for x in os.listdir(tmp) if x.endswith(".app")]
        if len(nuevas) != 1: raise OSError("El paquete descargado no es válido.")
        viejo = app + ".anterior"
        shutil.rmtree(viejo, ignore_errors=True)
        os.replace(app, viejo)
        try: os.replace(os.path.join(tmp, nuevas[0]), app)
        except OSError:
            os.replace(viejo, app)
            raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        try: os.remove(paquete)
        except OSError: pass


def reemplazar(nuevo, programa=None):
    """Windows no deja sobrescribir un .exe abierto, pero sí renombrarlo; en Mac se cambia la carpeta .app entera."""
    programa = programa or ruta_programa()
    if programa.endswith(".app"): return _reemplazar_app(nuevo, programa)
    viejo = programa + ".anterior"
    if os.path.exists(viejo): os.remove(viejo)
    os.replace(programa, viejo)
    try: os.replace(nuevo, programa)
    except OSError:
        os.replace(viejo, programa)
        raise
    if os.name != "nt": os.chmod(programa, 0o755)


def reiniciar():
    programa = ruta_programa()
    if programa.endswith(".app"): return subprocess.Popen(["open", "-n", programa])
    subprocess.Popen([sys.executable], env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}, close_fds=True)


def limpiar_anterior():
    if not getattr(sys, "frozen", False): return
    viejo = ruta_programa() + ".anterior"
    if os.path.isdir(viejo): shutil.rmtree(viejo, ignore_errors=True)
    else:
        try: os.remove(viejo)
        except OSError: pass
