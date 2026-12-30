"""Lógica de ProjectBox: leer proyectos, clasificar, copiar y hablar con el plugin. Sin interfaz."""
import gzip, html, json, os, re, shutil, sys, time, unicodedata, uuid
from pathlib import Path
from xml.sax.saxutils import escape


def recurso(*partes):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *partes)


def texto(*partes):
    with open(recurso(*partes), encoding="utf-8") as f:
        return f.read().strip()


VERSION = texto("version.txt")
REGLAS = json.loads(texto("plugin", "reglas.js").split("=", 1)[1])   # el plugin usa el mismo archivo
TIPOS = REGLAS["tipos"]
NO_IMPORTABLES = set(REGLAS["noImportables"].split())
CATS = {
    "02_VIDEO": ("Video", "#a695ff"),
    "03_AUDIO": ("Audio", "#4fdca0"),
    "04_IMAGENES": ("Imágenes", "#ffc35c"),
    "05_GRAFICOS": ("Gráficos", "#ff8fc7"),
    "06_FX_LUTS": ("FX y LUTs", "#63cdf8"),
    "07_OTROS": ("Otros", "#c0c4d4"),
}
CARPETAS = ["01_PROYECTO"] + [t["carpeta"] for t in TIPOS.values()]
IGNORAR = (".cfa", ".pek", ".ims", ".mcdb", ".prmdc")
BASURA = {"thumbs.db", "desktop.ini", ".ds_store"}
ETIQUETAS = re.compile(r"<(ActualMediaFilePath|FilePath|RelativePath)>(.*?)</\1>", re.S)
_EXT = {e: t for t, lista in REGLAS["extensiones"].items() for e in lista.split()}
_PALABRAS = [(t, base, set(p.split())) for t, (base, p) in REGLAS["palabras"].items()]


# ---------- clasificar ----------

def extension(p): return os.path.splitext(p)[1].lower().lstrip(".")


def _palabras(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return set(re.split(r"[^a-z]+", s.replace("b-roll", "broll").replace("b_roll", "broll")))


def tipo_de(ruta):
    """Tipo según la extensión y, dentro de ella, según palabras del nombre y de su carpeta."""
    base = _EXT.get(extension(ruta), "otro")
    partes = re.split(r"[\\/]+", ruta)
    # El nombre del archivo manda sobre el de la carpeta.
    for trozo in (os.path.splitext(partes[-1])[0], partes[-2] if len(partes) > 1 else ""):
        claves = _palabras(trozo)
        for tipo, de, palabras in _PALABRAS:
            if de == base and claves & palabras:
                return tipo
    return base


def categoria(ruta): return TIPOS[tipo_de(ruta)]["carpeta"].split("/")[0]


def expandir(rutas):
    """Archivos y carpetas soltados -> lista de archivos, sin basura ni repetidos."""
    vistos, salida = set(), []
    def poner(p):
        k = clave(p)
        if k not in vistos and os.path.basename(p).lower() not in BASURA and not p.lower().endswith(IGNORAR):
            vistos.add(k)
            salida.append(p)
    for r in rutas:
        if os.path.isdir(r):
            for raiz, dirs, nombres in os.walk(r):
                dirs.sort()
                for n in sorted(nombres): poner(os.path.normpath(os.path.join(raiz, n)))
        elif os.path.isfile(r):
            poner(os.path.normpath(r))
    return salida


def nombre_valido(n):
    n = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", n).strip().rstrip(". ")
    if re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", n): n = "_" + n
    return n[:80]


def tamano(b):
    if b >= 1e9: return f"{b / 1e9:.2f} GB"
    return f"{b / 1e6:.1f} MB" if b >= 1e6 else f"{b / 1e3:.0f} KB"


# ---------- leer .prproj ----------

def limpiar(p):
    p = html.unescape(p).strip()
    if p.startswith("\\\\?\\UNC\\"): return "\\\\" + p[8:]
    return p[4:] if p.startswith("\\\\?\\") else p


def clave(p): return os.path.normcase(os.path.normpath(p))


def leer(proyecto):
    with open(proyecto, "rb") as f: data = f.read()
    if data[:2] == b"\x1f\x8b": data = gzip.decompress(data)
    xml = data.decode("utf-8")
    archivos = {}
    for tag, val in ETIQUETAS.findall(xml):
        p = limpiar(val)
        absoluta = re.match(r"^([A-Za-z]:\\|\\\\)", p) or (os.name != "nt" and p.startswith("/"))
        if tag != "RelativePath" and absoluta and not p.lower().endswith(IGNORAR) and clave(p) != clave(proyecto):
            archivos.setdefault(clave(p), {"ruta": p, "real": p if os.path.isfile(p) else None})
    return xml, archivos


# ---------- copiar ----------

class Cancelado(Exception): pass


def copiar_archivo(origen, destino, avance, cancelado):
    """Copia por bloques a un .parcial y lo renombra al final: nunca queda un archivo a medias con nombre bueno."""
    parcial = destino + ".parcial"
    try:
        with open(origen, "rb") as a, open(parcial, "wb") as b:
            while trozo := a.read(8 << 20):
                if cancelado(): raise Cancelado()
                b.write(trozo)
                avance(len(trozo))
        shutil.copystat(origen, parcial)
        os.replace(parcial, destino)
    except BaseException:
        if os.path.exists(parcial): os.remove(parcial)
        raise


def copiar_todo(archivos, destino, avance=lambda pct: None, cancelado=lambda: False):
    """archivos: [(ruta, tipo)]. Devuelve {clave(ruta): ruta nueva}. Los originales no se tocan."""
    total = sum(os.path.getsize(r) for r, _ in archivos)
    if total > shutil.disk_usage(destino).free:
        raise OSError(f"No hay espacio suficiente en el disco: hacen falta {tamano(total)}.")
    for c in CARPETAS: os.makedirs(os.path.join(destino, *c.split("/")), exist_ok=True)
    nuevas, usados, hecho = {}, set(), 0
    def sumar(n):
        nonlocal hecho
        hecho += n
        avance(int(hecho * 100 / total) if total else 100)
    for ruta, tipo in archivos:
        if cancelado(): raise Cancelado()
        carpeta = os.path.join(destino, *TIPOS[tipo]["carpeta"].split("/"))
        nombre, ext = os.path.splitext(os.path.basename(ruta))
        final, n = os.path.join(carpeta, nombre + ext), 2
        while True:
            if final.lower() not in usados:
                if not os.path.exists(final): break
                if _iguales(ruta, final): break
            final, n = os.path.join(carpeta, f"{nombre}_{n}{ext}"), n + 1
        usados.add(final.lower())
        nuevas[clave(ruta)] = final
        if os.path.exists(final): sumar(os.path.getsize(ruta))      # ya estaba copiado
        else: copiar_archivo(ruta, final, sumar, cancelado)
    avance(100)
    return nuevas


def _iguales(a, b):
    a, b = os.stat(a), os.stat(b)
    return a.st_size == b.st_size and abs(a.st_mtime - b.st_mtime) < 2.1


def crear_estructura(ubicacion, nombre):
    """Carpeta del proyecto nuevo con todas las subcarpetas. No reutiliza una carpeta existente."""
    destino = os.path.join(ubicacion, nombre)
    if os.path.exists(destino): raise OSError(f"Ya existe una carpeta llamada «{nombre}» en esa ubicación.")
    for c in CARPETAS: os.makedirs(os.path.join(destino, *c.split("/")))
    return destino


def raices_busqueda():
    """Dónde buscar archivos faltantes en «toda la PC». En Mac: tu carpeta y los discos conectados (no el sistema)."""
    if sys.platform != "darwin": return None
    raices = [str(Path.home())]
    try:
        for v in sorted(os.listdir("/Volumes")):
            p = os.path.join("/Volumes", v)
            if os.path.ismount(p) and not os.path.islink(p): raices.append(p)
    except OSError: pass
    return raices


def libre(ruta):
    """Bytes libres en el disco donde caería `ruta` (aunque la carpeta aún no exista). None si no se puede saber."""
    ruta = os.path.abspath(ruta or ".")
    while ruta and not os.path.exists(ruta):
        padre = os.path.dirname(ruta)
        if padre == ruta: return None
        ruta = padre
    try: return shutil.disk_usage(ruta).free
    except OSError: return None


def organizar_existente(proyecto, xml, archivos, avance, cancelado, salida=None):
    """Copia ordenada de un .prproj con las rutas actualizadas. Devuelve (carpeta, prproj nuevo).
    `salida` es la carpeta donde se crea el resultado; sin ella, queda junto al proyecto original."""
    if salida and not os.path.isdir(salida): raise OSError("La carpeta de destino no existe.")
    base = os.path.join(salida, os.path.splitext(os.path.basename(proyecto))[0] + "_Organizado") if salida \
        else os.path.splitext(proyecto)[0] + "_Organizado"
    destino, n = base, 2
    while os.path.exists(destino): destino, n = f"{base}_{n}", n + 1
    os.makedirs(destino)
    lista = [(k, a["real"]) for k, a in archivos.items() if a["real"]]
    copiadas = copiar_todo(list({clave(r): (r, tipo_de(r)) for _, r in lista}.values()), destino, avance, cancelado)
    nuevas = {k: copiadas[clave(r)] for k, r in lista}
    carpeta_proy, origen = os.path.join(destino, "01_PROYECTO"), os.path.dirname(proyecto)
    por_nombre = {}
    for k, v in nuevas.items(): por_nombre.setdefault(os.path.basename(k), []).append(v)

    def cambiar(m):
        tag, val = m.group(1), limpiar(m.group(2))
        if tag == "RelativePath":
            nueva = nuevas.get(clave(os.path.join(origen, val)))
            if not nueva:
                iguales = por_nombre.get(os.path.normcase(re.split(r"[\\/]", val)[-1]), [])
                nueva = iguales[0] if len(iguales) == 1 else None
            if nueva: nueva = os.path.relpath(nueva, carpeta_proy)
        else:
            nueva = nuevas.get(clave(val))
        return f"<{tag}>{escape(nueva)}</{tag}>" if nueva else m.group(0)

    salida = os.path.join(carpeta_proy, os.path.basename(proyecto))
    with gzip.open(salida, "wb") as f: f.write(ETIQUETAS.sub(cambiar, xml).encode("utf-8"))
    return destino, salida


# ---------- material de una carpeta organizada ----------

def prproj_de(carpeta):
    """El .prproj de 01_PROYECTO (el más reciente) o la ruta donde debería crearse."""
    dentro = Path(carpeta, "01_PROYECTO")
    hay = sorted(dentro.glob("*.prproj"), key=lambda p: p.stat().st_mtime, reverse=True)
    return str(hay[0] if hay else dentro / (os.path.basename(os.path.normpath(carpeta)) + ".prproj"))


def tipo_por_carpeta(relativa):
    r = relativa.replace("\\", "/").upper()
    return next((t for t, d in TIPOS.items() if r.startswith(d["carpeta"].upper() + "/")), None)


def material(carpeta):
    """Lo que el plugin debe importar: todo menos 01_PROYECTO y lo que Premiere no importa como clip."""
    salida = []
    for raiz in CATS:
        for r in expandir([os.path.join(carpeta, raiz)]):
            ext = extension(r)
            if ext in _EXT and ext not in NO_IMPORTABLES:
                tipo = tipo_por_carpeta(os.path.relpath(r, carpeta)) or tipo_de(r)
                salida.append({"ruta": r, "bin": TIPOS[tipo]["bin"]})
    return salida


# ---------- configuración y puente con el plugin ----------

CASA = Path(os.environ.get("ORGANIZADOR_CASA") or Path.home() / ".organizador_premiere")


def leer_json(ruta, defecto):
    try:
        with open(ruta, encoding="utf-8") as f: d = json.load(f)
        return d if isinstance(d, type(defecto)) else defecto
    except (OSError, ValueError):
        return defecto


def escribir_json(ruta, datos):
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    for intento in range(10):
        try: return os.replace(tmp, ruta)
        except PermissionError:                 # Windows: el plugin lo está leyendo justo ahora
            if intento == 9: raise
            time.sleep(0.05)


class Config(dict):
    ARCHIVO = CASA / "config.json"
    def __init__(self):
        super().__init__({"ubicacion": "", "salida": "", "canal": "", "plantilla": "", "abrir": True, "adornos": True, "recientes": []})
        self.update(leer_json(self.ARCHIVO, {}))
    def guardar(self): escribir_json(self.ARCHIVO, dict(self))
    def recordar(self, nombre, carpeta):
        otros = [r for r in self["recientes"] if clave(r["carpeta"]) != clave(carpeta)]
        self["recientes"] = [{"nombre": nombre, "carpeta": carpeta, "fecha": time.time()}, *otros][:12]
        self.guardar()


class Puente:
    """Dos archivos, cada uno con un solo autor: ordenes.json (programa) y estado.json (plugin)."""
    ORDENES, ESTADO = CASA / "ordenes.json", CASA / "estado.json"

    def pedir(self, proyecto, archivos, ordenar=False):
        ordenes = [o for o in self.pendientes() if clave(o["proyecto"]) != clave(proyecto)]
        orden = {"id": uuid.uuid4().hex, "fecha": int(time.time() * 1000), "proyecto": proyecto,
                 "nombre": Path(proyecto).stem, "archivos": archivos, "ordenar": ordenar}
        escribir_json(self.ORDENES, [*ordenes, orden])
        return orden["id"]

    def estado(self):
        e = leer_json(self.ESTADO, {})
        e["conectado"] = abs(time.time() * 1000 - e.get("latido", 0)) < 12000
        return e

    def pendientes(self):
        hechas = {h["id"] for h in leer_json(self.ESTADO, {}).get("hechas", [])}
        return [o for o in leer_json(self.ORDENES, []) if o["id"] not in hechas]


VERSION_PLUGIN = json.loads(texto("plugin", "manifest.json"))["version"] if os.path.exists(recurso("plugin", "manifest.json")) else "0"
