import getpass, os, re, sys, tempfile, time
from PySide6.QtCore import (QByteArray, QDate, QDir, QEasingCurve, QLocale, QRectF, QSize, Qt, QThread, QTimer, QUrl,
                            QVariantAnimation, Signal)
from PySide6.QtGui import QColor, QDesktopServices, QFont, QFontDatabase, QIcon, QLinearGradient, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import *

import actualizar
import adornos
import nucleo as n

ACENTO, TEXTO, GRIS, VERDE, ROJO, AMBAR = "#b9a8ff", "#f5f6ff", "#c3c9e6", "#2ee6a6", "#ff8291", "#ffd166"
EMPAQUETADO = getattr(sys, "frozen", False)
# En Mac un «punto» de letra mide 3/4 de lo que mide en Windows: se compensa para que se vea igual de grande.
ESCALA_PT = 4 / 3 if sys.platform == "darwin" else 1.0


def pt(x): return round(x * ESCALA_PT, 1)

ICONOS = {
    "inicio": '<path d="M3 11 12 3l9 8"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/>',
    "nuevo": '<path d="M3 6h6l2 3h10v11H3z"/><path d="M12 12v5M9.5 14.5h5"/>',
    "ordenar": '<path d="M4 6h16M4 12h10M4 18h6"/><path d="m16 16 2.5 2.5L22 14"/>',
    "plugin": '<path d="M9 3v5M15 3v5M6 8h12v4a6 6 0 0 1-12 0z"/><path d="M12 18v3"/>',
    "ajustes": '<path d="M4 7h9M19 7h1M4 17h1M11 17h9"/><circle cx="16" cy="7" r="2.6"/><circle cx="8" cy="17" r="2.6"/>',
    "carpeta": '<path d="M3 6h6l2 3h10v11H3z"/>',
    "subir": '<path d="M12 16V4M7 9l5-5 5 5"/><path d="M4 16v4h16v-4"/>',
    "enviar": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "mas": '<path d="M12 5v14M5 12h14"/>',
    "descarga": '<path d="M12 4v12M7 11l5 5 5-5"/><path d="M4 20h16"/>',
}


def icono(nombre, color=TEXTO, lado=20):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
           f'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">{ICONOS[nombre]}</svg>')
    pm = QPixmap(lado * 3, lado * 3)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    QSvgRenderer(QByteArray(svg.encode())).render(p)
    p.end()
    pm.setDevicePixelRatio(3)
    return pm


# ---------- tareas en segundo plano ----------

class Tarea(QThread):
    """Ejecuta fn(avance, cancelado) fuera de la interfaz."""
    avance = Signal(int)
    detalle = Signal(str)
    listo = Signal(object)
    fallo = Signal(str)

    def __init__(self, fn, padre):
        super().__init__(padre)
        self.fn, self.ultimo = fn, -1

    def _avance(self, pct):
        if pct != self.ultimo:
            self.ultimo = pct
            self.avance.emit(pct)

    def run(self):
        try: self.listo.emit(self.fn(self._avance, self.isInterruptionRequested))
        except n.Cancelado: self.fallo.emit("")
        except Exception as e: self.fallo.emit(str(e) or type(e).__name__)


def buscar_nombres(carpetas, nombres, donde, cancelado):
    saltar, hallados = {"windows", "$recycle.bin", "system volume information"}, {x: [] for x in nombres}
    if sys.platform == "darwin": saltar |= {"library", ".trash"}
    for carpeta in carpetas:
        for raiz, dirs, archivos in os.walk(carpeta):
            if cancelado(): return hallados
            dirs[:] = [d for d in dirs if d.lower() not in saltar]
            donde(raiz)
            for a in archivos:
                if a.lower() in hallados: hallados[a.lower()].append(os.path.join(raiz, a))
    return hallados


# ---------- piezas de la interfaz ----------

def etiqueta(t="", clase="", envolver=False):
    l = QLabel(t)
    if clase: l.setProperty("clase", clase)
    l.setWordWrap(envolver)
    return l


def boton(t, fn, clase="", ico=None):
    b = QPushButton(t)
    if clase: b.setProperty("clase", clase)
    if ico:
        b.setIcon(QIcon(icono(ico)))
        b.setIconSize(QSize(18, 18))
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda: fn())
    return b


def tarjeta(*cosas, margen=18, espacio=10):
    f = QFrame()
    f.setProperty("clase", "tarjeta")
    v = QVBoxLayout(f)
    v.setContentsMargins(margen, margen, margen, margen)
    v.setSpacing(espacio)
    for c in cosas: v.addLayout(c) if isinstance(c, QLayout) else v.addWidget(c)
    return f


def fila(*cosas, espacio=10):
    h = QHBoxLayout()
    h.setSpacing(espacio)
    for c in cosas:
        if c is None: h.addStretch(1)
        elif isinstance(c, QLayout): h.addLayout(c)
        else: h.addWidget(c)
    return h


def vaciar(layout):
    while layout.count():
        x = layout.takeAt(0)
        if x.widget():
            x.widget().hide()
            x.widget().deleteLater()
        elif x.layout(): vaciar(x.layout())


def tabla(columnas):
    t = QTreeWidget()
    t.setHeaderLabels(columnas)
    t.setRootIsDecorated(False)
    t.setUniformRowHeights(True)
    t.setSelectionMode(QAbstractItemView.ExtendedSelection)
    t.setFocusPolicy(Qt.StrongFocus)
    t.setTextElideMode(Qt.ElideMiddle)
    h = t.header()
    h.setStretchLastSection(False)
    h.setSectionResizeMode(0, QHeaderView.Stretch)
    for i in range(1, len(columnas)): h.setSectionResizeMode(i, QHeaderView.ResizeToContents)
    return t


class Zona(QPushButton):
    """Área para soltar archivos o hacer clic."""
    soltado = Signal(list)

    def __init__(self, titulo, ayuda, alto=112):
        super().__init__()
        self.setProperty("clase", "zona")
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(alto)
        v = QVBoxLayout(self)
        v.setSpacing(3)
        ic = QLabel()
        ic.setPixmap(icono("subir", ACENTO, 24))
        self.titulo, self.ayuda = etiqueta(titulo, "zonaTitulo"), etiqueta(ayuda, "gris")
        for l in (ic, self.titulo, self.ayuda):
            l.setAlignment(Qt.AlignCenter)
            l.setAttribute(Qt.WA_TransparentForMouseEvents)
            v.addWidget(l)

    def _marcar(self, si):
        self.setProperty("encima", si)
        self.style().polish(self)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self._marcar(True)

    def dragLeaveEvent(self, e): self._marcar(False)

    def dropEvent(self, e):
        self._marcar(False)
        e.acceptProposedAction()
        self.soltado.emit([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])


class Cajon(QAbstractButton):
    def __init__(self, nombre, color):
        super().__init__()
        self.nombre, self.color = nombre, QColor(color)
        self.n, self.faltan, self.t = 0, 0, 0.0
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(150, 104)
        self.setAttribute(Qt.WA_Hover)
        self.anim = QVariantAnimation(self, duration=260)
        self.anim.setEasingCurve(QEasingCurve.OutBack)
        self.anim.valueChanged.connect(self.mover)
        self.toggled.connect(self.deslizar)

    def mover(self, v):
        self.t = v
        self.update()

    def deslizar(self, abrir):
        self.anim.stop()
        self.anim.setStartValue(float(self.t))
        self.anim.setEndValue(1.0 if abrir else 0.0)
        self.anim.start()

    def llenar(self, n, faltan):
        self.n, self.faltan = n, faltan
        self.setAccessibleName(f"{self.nombre}: {n} archivos, {faltan} faltantes")
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h, t = self.width(), self.height(), float(self.t)
        def tinta(c, a):
            q = QColor(c)
            q.setAlpha(a)
            return q
        def vidrio(r, c1, c2, borde=None, radio=12):
            g = QLinearGradient(r.topLeft(), r.bottomRight())
            g.setColorAt(0, c1)
            g.setColorAt(1, c2)
            p.setBrush(g)
            p.setPen(QPen(borde, 1.2) if borde else Qt.NoPen)
            p.drawRoundedRect(r, radio, radio)
        base = QRectF(5, 5, w - 10, h - 10)
        for i in range(4, 0, -1):
            vidrio(base.adjusted(-i, -i, i, i), tinta(self.color, int(14 + 16 * t)), tinta(self.color, 5), radio=16)
        vidrio(base, QColor("#2a3150"), QColor("#080a14"), tinta("#ffffff", 50), 14)
        luz = QRadialGradient(w / 2, h * 0.3, w * 0.6)
        luz.setColorAt(0, tinta(self.color, int(90 + 110 * t)))
        luz.setColorAt(1, tinta(self.color, 0))
        p.setBrush(luz)
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(base, 14, 14)
        frente = h * 0.36 + 12 * t
        for i in range(min(self.n, 5)):
            an = (w - 40) * 0.36
            x = 18 + i * (w - 40 - an) / 4
            y = frente - 16 - 18 * t - (i % 2) * 7
            c = self.color.lighter(95 + i * 10)
            vidrio(QRectF(x, y, an * 0.55, 16), c.lighter(125), c, radio=5)
            vidrio(QRectF(x, y + 9, an, 40), c, c.darker(170), tinta("#ffffff", 90), 5)
        r = QRectF(10 - 3 * t, frente, w - 20 + 6 * t, h - frente - 10)
        vidrio(r.translated(0, 4), tinta("#000000", 120), tinta("#000000", 60))
        vidrio(r, tinta("#7d8bb8", 205), tinta("#1b2140", 235), tinta("#ffffff", 210 if self.hasFocus() else 150 if self.underMouse() else 90))
        vidrio(QRectF(r.x() + 6, r.y() + 3, r.width() - 12, r.height() * 0.36), tinta("#ffffff", 75), tinta("#ffffff", 8), radio=9)
        vidrio(QRectF(r.x() + 14, r.bottom() - 4, r.width() - 28, 3), self.color.lighter(150), self.color, radio=2)
        cy = r.center().y()
        p.setPen(QColor("white"))
        p.setFont(fuente(10, QFont.Bold))
        p.drawText(QRectF(0, cy - 19, w, 20), Qt.AlignCenter, f"{self.nombre}  {self.n}")
        vidrio(QRectF(w / 2 - 32, cy + 8, 64, 9), QColor("#ffffff"), QColor("#646c86"), radio=4)
        if self.faltan:
            vidrio(QRectF(w - 40, frente + 7, 26, 21), QColor("#ff6b7a"), QColor("#b3123a"), tinta("#ffffff", 130), 10)
            p.setPen(QColor("white"))
            p.drawText(QRectF(w - 40, frente + 7, 26, 21), Qt.AlignCenter, str(self.faltan))

def fuente(tam, peso=QFont.Normal, titular=False):
    f = QFont("Inter Display" if titular else "Inter")
    f.setPointSizeF(pt(tam))
    f.setWeight(peso)
    return f


# ---------- páginas ----------

class Pagina(QWidget):
    def __init__(self, v, titulo, ayuda):
        super().__init__()
        self.v = v
        self.caja = QVBoxLayout(self)
        self.caja.setContentsMargins(0, 0, 0, 0)
        self.caja.setSpacing(14)
        self.titulo, self.ayuda = etiqueta(titulo, "titulo"), etiqueta(ayuda, "gris", True)
        cab = QVBoxLayout()
        cab.setSpacing(4)
        cab.addWidget(self.titulo)
        cab.addWidget(self.ayuda)
        self.caja.addLayout(cab)

    def al_entrar(self): pass


class Inicio(Pagina):
    def __init__(self, v):
        super().__init__(v, "", "")
        self.novedad = QVBoxLayout()
        self.cielo = adornos.Hueco(adornos.cielo, 90)      # se rehace con la lista
        self.caja.addLayout(self.novedad)
        self.banner = adornos.Banner(v.usuario)
        self.caja.addWidget(self.banner)
        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(16)
        izq = QVBoxLayout()
        izq.setSpacing(14)
        izq.addLayout(fila(
            self.accion("nuevo", "Nuevo proyecto", "Crea las carpetas y reparte el material antes de abrir Premiere.", 1, True),
            self.accion("ordenar", "Organizar un .prproj", "Copia un proyecto que ya existe con todo su material ordenado.", 2, False), espacio=14))
        izq.addWidget(etiqueta("PROYECTOS RECIENTES", "seccion"))
        self.lista = QVBoxLayout()
        self.lista.setSpacing(8)
        dentro = QWidget()
        dentro.setLayout(self.lista)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(dentro)
        self.lista.setContentsMargins(0, 0, 6, 0)
        izq.addWidget(area, 1)
        cuerpo.addLayout(izq, 1)
        der = QVBoxLayout()
        der.setSpacing(10)
        der.addWidget(etiqueta("PREMIERE", "seccion"))
        self.conexion, self.conexion_txt = etiqueta("", "fuerte"), etiqueta("", "gris", True)
        c = tarjeta(self.conexion, self.conexion_txt, boton("Ver el plugin", lambda: v.ir(3), "enlace"), margen=16, espacio=6)
        der.addWidget(c)
        der.addWidget(etiqueta("ASÍ QUEDA ORDENADO", "seccion"))
        orden = QGridLayout()
        orden.setVerticalSpacing(7)
        for i, b in enumerate(n.REGLAS["bins"]): orden.addWidget(etiqueta(b, "mono"), i % 4, i // 4)
        der.addWidget(tarjeta(etiqueta("Bins dentro de Premiere", "fuerte"), orden, margen=16))
        self.brindis = adornos.Hueco(lambda p, w, h: adornos.brindis(p, w, h, adornos.cuenta("")[0]), 110)
        der.addWidget(self.brindis, 1)
        lado = QWidget()
        lado.setLayout(der)
        der.setContentsMargins(0, 0, 0, 0)
        lado.setFixedWidth(262)
        cuerpo.addWidget(lado)
        self.caja.addLayout(cuerpo, 1)

    def accion(self, ico, titulo, texto, pagina, principal):
        b = QPushButton()
        b.setProperty("clase", "accionPrincipal" if principal else "accion")
        b.setCursor(Qt.PointingHandCursor)
        b.setMinimumHeight(132)
        b.setAccessibleName(titulo)
        b.clicked.connect(lambda: self.v.nuevo.limpiar_todo() or self.v.ir(1) if pagina == 1 else self.v.ir(pagina))
        v = QVBoxLayout(b)
        v.setContentsMargins(20, 18, 20, 18)
        v.setSpacing(6)
        ic = QLabel()
        ic.setPixmap(icono(ico, TEXTO if principal else ACENTO, 26))
        t, d = etiqueta(titulo, "accionTitulo"), etiqueta(texto, "accionTexto", True)
        for l in (ic, t, d):
            l.setAttribute(Qt.WA_TransparentForMouseEvents)
            v.addWidget(l)
        return b

    def al_entrar(self):
        hora = time.localtime().tm_hour
        saludo = "Buenos días" if 5 <= hora < 12 else "Buenas tardes" if 12 <= hora < 19 else "Buenas noches"
        self.titulo.setText(f"{saludo}, <span style='color:{ACENTO}'>{self.v.usuario}</span>.")
        self.ayuda.setText(QLocale(QLocale.Spanish).toString(QDate.currentDate(), "dddd d 'de' MMMM").capitalize())
        vaciar(self.lista)
        for r in self.v.config["recientes"]: self.lista.addWidget(self.reciente(r))
        if not self.v.config["recientes"]:
            self.lista.addWidget(tarjeta(etiqueta("Todavía no hay proyectos", "fuerte"),
                                         etiqueta("Los que crees u organices aparecerán aquí para abrirlos o agregarles material.", "gris", True)))
        self.cielo = adornos.Hueco(adornos.cielo, 90)
        self.cielo.activo = bool(self.v.temporada)
        self.lista.addWidget(self.cielo, 1)

    def reciente(self, r):
        hay = os.path.isdir(r["carpeta"])
        nombre, ruta = etiqueta(r["nombre"], "fuerte"), etiqueta(r["carpeta"] if hay else "No se encuentra la carpeta", "gris")
        ruta.setToolTip(r["carpeta"])
        for l in (nombre, ruta): l.setMinimumWidth(60)
        textos = QVBoxLayout()
        textos.setSpacing(2)
        textos.addWidget(nombre)
        textos.addWidget(ruta)
        botones = [boton("Agregar material", lambda: self.v.nuevo.agregar_a(r["carpeta"]), "chico"),
                   boton("Carpeta", lambda: abrir(r["carpeta"]), "chico"),
                   boton("Abrir en Premiere", lambda: self.v.mandar(r["carpeta"]), "chicoAcento")]
        for b in botones: b.setEnabled(hay)
        h = fila(espacio=8)
        h.addLayout(textos, 1)
        for b in botones: h.addWidget(b)
        return tarjeta(h, margen=14)

    def pintar_conexion(self, e):
        self.conexion.setText(f"<span style='color:{VERDE if e['conectado'] else GRIS}'>●</span>&nbsp; "
                              + ("Conectado" if e["conectado"] else "Sin conexión"))
        abierto = os.path.basename(e.get("proyecto", "").replace("\\", "/"))
        self.conexion_txt.setText((f"Abierto: {abierto}" if abierto else "Plugin listo.") if e["conectado"]
                                  else "Abre Premiere y deja visible el panel ProjectBox.")

    def pintar_novedad(self, info):
        vaciar(self.novedad)
        if not info: return
        t = QVBoxLayout()
        t.setSpacing(3)
        t.addWidget(etiqueta("NUEVA VERSIÓN", "seccionAcento"))
        t.addWidget(etiqueta(f"Ya puedes instalar la {info['version']}", "novedad"))
        if info["notas"]:
            notas = etiqueta("", "gris", True)
            notas.setTextFormat(Qt.PlainText)
            notas.setText(info["notas"])
            t.addWidget(notas)
        h = fila()
        h.addLayout(t, 1)
        h.addWidget(boton("Actualizar", self.v.actualizar_ya, "principal", "descarga"))
        f = tarjeta(h)
        f.setProperty("clase", "novedadCaja")
        self.novedad.addWidget(f)


class Nuevo(Pagina):
    def __init__(self, v):
        super().__init__(v, "Nuevo proyecto", "")
        self.archivos, self.existente = [], None        # archivos: [[ruta, tipo, tamaño]]
        self.nombre, self.ubicacion = QLineEdit(), QLineEdit(v.config["ubicacion"])
        self.nombre.setPlaceholderText("Ej. Campaña Verano 2027")
        self.ubicacion.setPlaceholderText("Carpeta donde se guardan tus proyectos")
        self.nombre.setMaxLength(80)
        self.nombre.textChanged.connect(self.pintar)
        self.ubicacion.textChanged.connect(self.pintar)
        self.elegir_btn = boton("Elegir", self.elegir_ubicacion, "chico")
        campos = QGridLayout()
        campos.setHorizontalSpacing(14)
        campos.setVerticalSpacing(6)
        campos.addWidget(etiqueta("Nombre del proyecto", "campo"), 0, 0)
        campos.addWidget(etiqueta("Dónde guardarlo", "campo"), 0, 1)
        campos.addWidget(self.nombre, 1, 0)
        campos.addLayout(fila(self.ubicacion, self.elegir_btn, espacio=8), 1, 1)
        campos.setColumnStretch(0, 2)
        campos.setColumnStretch(1, 3)
        self.campos = tarjeta(campos, margen=16)
        self.caja.addWidget(self.campos)

        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(16)
        izq = QVBoxLayout()
        izq.setSpacing(10)
        self.zona = Zona("Suelta aquí el material del proyecto", "Archivos o carpetas completas. También puedes hacer clic para elegir.")
        self.zona.soltado.connect(self.agregar)
        self.zona.clicked.connect(self.elegir_archivos)
        izq.addWidget(self.zona)
        self.tipo = QComboBox()
        for k, t in n.TIPOS.items(): self.tipo.addItem(t["nombre"], k)
        self.tipo.setPlaceholderText("Cambiar tipo a…")
        self.tipo.setCurrentIndex(-1)
        self.tipo.activated.connect(self.cambiar_tipo)
        self.quitar_btn = boton("Quitar", self.quitar, "chico")
        self.sel = etiqueta("", "gris")
        izq.addLayout(fila(self.sel, None, self.tipo, self.quitar_btn))
        self.tabla = tabla(["Archivo", "Tipo", "Peso"])
        self.tabla.itemSelectionChanged.connect(self.pintar_seleccion)
        izq.addWidget(self.tabla, 1)
        cuerpo.addLayout(izq, 1)
        self.arbol = QTreeWidget()
        self.arbol.setHeaderHidden(True)
        self.arbol.setSelectionMode(QAbstractItemView.NoSelection)
        self.arbol.setFocusPolicy(Qt.NoFocus)
        self.arbol.setIndentation(16)
        self.arbol.setColumnCount(2)
        self.arbol.header().setStretchLastSection(False)
        self.arbol.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.arbol.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        der = QVBoxLayout()
        der.setContentsMargins(0, 0, 0, 0)
        der.setSpacing(10)
        der.addWidget(etiqueta("ASÍ QUEDARÁ LA CARPETA", "seccion"))
        der.addWidget(self.arbol, 1)
        lado = QWidget()
        lado.setLayout(der)
        lado.setFixedWidth(262)
        cuerpo.addWidget(lado)
        self.caja.addLayout(cuerpo, 1)

        self.abrir_ck = QCheckBox("Abrir en Premiere e importar en bins al terminar")
        self.abrir_ck.setChecked(v.config["abrir"])
        self.ok = boton("Crear proyecto", self.crear, "principal")
        self.total = etiqueta("", "gris")
        self.caja.addLayout(fila(self.abrir_ck, None, self.total, self.ok, espacio=16))
        self.pintar()

    def limpiar_todo(self):
        if self.v.ocupado(): return
        self.archivos, self.existente = [], None
        self.nombre.clear()
        self.pintar()

    def agregar_a(self, carpeta):
        if self.v.ocupado(): return self.v.avisar("Espera a que termine la copia actual.")
        self.archivos, self.existente = [], carpeta
        self.pintar()
        self.v.ir(1)

    def elegir_ubicacion(self):
        d = QFileDialog.getExistingDirectory(self, "¿Dónde se guardan los proyectos?", self.ubicacion.text())
        if d: self.ubicacion.setText(os.path.normpath(d))

    def elegir_archivos(self):
        r, _ = QFileDialog.getOpenFileNames(self, "Material del proyecto")
        if r: self.agregar(r)

    def agregar(self, rutas):
        if self.v.ocupado(): return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            ya = {n.clave(a[0]) for a in self.archivos}
            for r in n.expandir(rutas):
                if n.clave(r) not in ya: self.archivos.append([r, n.tipo_de(r), os.path.getsize(r)])
        finally:
            QApplication.restoreOverrideCursor()
        self.pintar()

    def elegidos(self): return [i.data(0, Qt.UserRole) for i in self.tabla.selectedItems()]

    def cambiar_tipo(self, i):
        filas = self.elegidos()
        for f in filas: self.archivos[f][1] = self.tipo.itemData(i)
        self.tipo.setCurrentIndex(-1)
        self.pintar()
        for f in filas: self.tabla.topLevelItem(f).setSelected(True)

    def quitar(self):
        fuera = set(self.elegidos())
        self.archivos = [a for i, a in enumerate(self.archivos) if i not in fuera]
        self.pintar()

    def pintar_seleccion(self):
        s = len(self.tabla.selectedItems())
        self.sel.setText(f"{s} seleccionado" + ("s" if s != 1 else "") if s else
                         "Selecciona filas para corregirlas" if self.archivos else "Aún no hay material")
        self.tipo.setEnabled(s > 0)
        self.quitar_btn.setEnabled(s > 0)

    def pintar(self, *_):
        ext = self.existente
        self.titulo.setText("Agregar material" if ext else "Nuevo proyecto")
        self.ayuda.setText(ext or "Suelta el material y se copia ordenado en sus carpetas.")
        self.campos.setVisible(not ext)
        nombre = os.path.basename(ext) if ext else n.nombre_valido(self.nombre.text())
        if self.sender() not in (self.nombre, self.ubicacion):
            self.tabla.clear()
            filas = []
            for i, (r, t, peso) in enumerate(self.archivos):
                f = QTreeWidgetItem([os.path.basename(r), n.TIPOS[t]["nombre"], n.tamano(peso)])
                f.setToolTip(0, r)
                f.setData(0, Qt.UserRole, i)
                f.setForeground(1, QColor(n.CATS[n.TIPOS[t]["carpeta"].split("/")[0]][1]))
                f.setTextAlignment(2, Qt.AlignRight | Qt.AlignVCenter)
                filas.append(f)
            self.tabla.addTopLevelItems(filas)
            self.pintar_seleccion()
        cuenta = {}
        for _, t, _ in self.archivos: cuenta[n.TIPOS[t]["carpeta"]] = cuenta.get(n.TIPOS[t]["carpeta"], 0) + 1
        self.arbol.clear()
        raiz = QTreeWidgetItem([nombre or "Tu proyecto", ""])
        raiz.setFont(0, fuente(10, QFont.Bold))
        self.arbol.addTopLevelItem(raiz)
        nudos = {}
        for c in n.CARPETAS:
            padre, partes = raiz, c.split("/")
            for k in range(len(partes)):
                ruta = "/".join(partes[:k + 1])
                if ruta not in nudos:
                    nudos[ruta] = QTreeWidgetItem([partes[k], ""])
                    nudos[ruta].setForeground(0, QColor(n.CATS.get(partes[0], ("", TEXTO))[1] if k == 0 else GRIS))
                    padre.addChild(nudos[ruta])
                padre = nudos[ruta]
            if c in cuenta:
                padre.setText(1, str(cuenta[c]))
                padre.setForeground(0, QColor(TEXTO))
        self.arbol.expandAll()
        peso = sum(a[2] for a in self.archivos)
        hay = n.libre(ext or self.ubicacion.text())
        cabe = hay is None or peso <= hay
        texto = f"{len(self.archivos)} archivo{'s' * (len(self.archivos) != 1)} · {n.tamano(peso)}" if self.archivos else ""
        if texto and hay is not None:
            texto += f" · libres en el destino: {n.tamano(hay)}" if cabe else f" · <span style='color:{ROJO}'>solo hay {n.tamano(hay)} libres: elige otro disco</span>"
        self.total.setText(texto)
        self.ok.setText("Agregar al proyecto" if ext else "Crear proyecto")
        self.ok.setEnabled(cabe and (bool(self.archivos) if ext else bool(nombre and os.path.isdir(self.ubicacion.text()))))

    def crear(self):
        if self.v.ocupado(): return
        lista = [(r, t) for r, t, _ in self.archivos if os.path.isfile(r)]
        perdidos = len(self.archivos) - len(lista)
        if perdidos and not self.v.preguntar(f"{perdidos} archivos ya no están en su sitio. ¿Seguir con el resto?"): return
        carpeta = self.existente
        if not carpeta:
            try: carpeta = n.crear_estructura(os.path.normpath(self.ubicacion.text()), n.nombre_valido(self.nombre.text()))
            except OSError as e: return self.v.error("No se pudo crear el proyecto", str(e))
            self.v.config["ubicacion"] = os.path.normpath(self.ubicacion.text())
        self.v.config["abrir"] = self.abrir_ck.isChecked()
        self.v.config.recordar(os.path.basename(carpeta), carpeta)
        # Si la copia se cancela, «Agregar material» sobre la misma carpeta continúa donde iba.
        self.existente = carpeta
        self.v.trabajar("Copiando material", lambda av, ca: n.copiar_todo(lista, carpeta, av, ca), lambda _: self.fin(carpeta),
                        cancelado="Copia cancelada. Lo ya copiado se conserva; vuelve a pulsar para continuar.")
        self.pintar()

    def fin(self, carpeta):
        self.archivos, self.existente = [], None
        self.nombre.clear()
        self.pintar()
        self.v.ir(0)
        if self.abrir_ck.isChecked(): self.v.mandar(carpeta)
        else:
            self.v.avisar("Listo: material repartido en carpetas.")
            abrir(carpeta)


class Organizar(Pagina):
    def __init__(self, v):
        super().__init__(v, "Organizar un .prproj", "Copia ordenada con las rutas al día. El original no se toca.")
        self.proyecto, self.xml, self.archivos, self.filtro = None, "", {}, None
        self.zona = Zona("Suelta aquí tu proyecto .prproj", "También puedes hacer clic para elegirlo. No hace falta abrir Premiere.", 98)
        self.zona.soltado.connect(lambda r: self.cargar(r[0]) if r else None)
        self.zona.clicked.connect(self.elegir)
        self.caja.addWidget(self.zona)
        self.datos = [etiqueta() for _ in range(4)]
        for l, color in zip(self.datos, ("#8b7bff", "#2ee6a6", "#ff5d73", "#38c8ff")):
            l.setStyleSheet("background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 rgba(255,255,255,46),stop:1 rgba(255,255,255,10));"
                            f"border:1px solid rgba(255,255,255,60);border-bottom:3px solid {color};border-radius:14px;padding:8px 16px")
        self.caja.addLayout(fila(*self.datos))
        self.cajones = {}
        for k, (nombre, color) in n.CATS.items():
            c = self.cajones[k] = Cajon(nombre, color)
            c.clicked.connect(lambda si, k=k: self.filtrar(k, si))
        mueble = QGridLayout()
        mueble.setSpacing(6)
        for i, c in enumerate(self.cajones.values()): mueble.addWidget(c, i // 2, i % 2)
        self.tabla = tabla(["Archivo", "Carpeta destino", "Estado"])
        centro = QHBoxLayout()
        centro.setSpacing(14)
        centro.addLayout(mueble, 2)
        centro.addWidget(self.tabla, 3)
        self.caja.addLayout(centro, 1)
        self.salida = QLineEdit(v.config["salida"])
        self.salida.setPlaceholderText("Junto al proyecto original")
        self.salida.textChanged.connect(self.pintar)
        self.espacio = etiqueta("", "gris")
        self.caja.addWidget(tarjeta(etiqueta("Guardar la copia en", "campo"),
                                    fila(self.salida, boton("Elegir", self.elegir_salida, "chico"), espacio=8),
                                    self.espacio, margen=14, espacio=6))
        self.buscar_btn = boton("Buscar faltantes", self.buscar)
        self.ok = boton("Organizar", self.organizar, "principal")
        self.abrir_ck = QCheckBox("Abrir en Premiere y ordenar los bins al terminar")
        self.abrir_ck.setChecked(True)
        self.caja.addLayout(fila(self.abrir_ck, None, self.buscar_btn, self.ok, espacio=12))
        self.pintar()

    def filtrar(self, k, si):
        self.filtro = k if si else None
        for otro, c in self.cajones.items(): c.setChecked(otro == self.filtro)
        self.pintar()

    def elegir(self):
        p, _ = QFileDialog.getOpenFileName(self, "Proyecto", "", "Premiere (*.prproj)")
        if p: self.cargar(p)

    def elegir_salida(self):
        d = QFileDialog.getExistingDirectory(self, "¿Dónde guardo la copia?", self.salida.text() or (os.path.dirname(self.proyecto) if self.proyecto else ""))
        if d: self.salida.setText(os.path.normpath(d))

    def carpeta_salida(self):
        """Carpeta elegida por la persona; vacía significa junto al proyecto original."""
        return os.path.normpath(self.salida.text().strip()) if self.salida.text().strip() else None

    def cargar(self, p):
        if self.v.ocupado(): return
        if not p.lower().endswith(".prproj"): return self.v.error("Archivo no válido", "Suelta un archivo .prproj")
        p = os.path.normpath(p)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try: self.xml, self.archivos = n.leer(p)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            return self.v.error("No se pudo leer el proyecto", str(e))
        QApplication.restoreOverrideCursor()
        self.proyecto = p
        self.zona.titulo.setText(os.path.basename(p))
        self.zona.ayuda.setText("Suelta otro .prproj para cambiarlo")
        self.filtrar(None, False)

    def pintar(self, *_):
        self.tabla.clear()
        cuenta, perdidos, peso = dict.fromkeys(n.CATS, 0), dict.fromkeys(n.CATS, 0), 0
        for a in self.archivos.values():
            destino = n.TIPOS[n.tipo_de(a["ruta"])]["carpeta"]
            cat = destino.split("/")[0]
            cuenta[cat] += 1
            perdidos[cat] += not a["real"]
            if a["real"] and os.path.isfile(a["real"]): peso += os.path.getsize(a["real"])
            if self.filtro and cat != self.filtro: continue
            f = QTreeWidgetItem([os.path.basename(a["ruta"].replace("\\", "/")), destino, "Encontrado" if a["real"] else "Falta"])
            f.setToolTip(0, a["real"] or a["ruta"])
            f.setForeground(1, QColor(GRIS))
            f.setForeground(2, QColor(VERDE if a["real"] else ROJO))
            self.tabla.addTopLevelItem(f)
        faltan, total = sum(perdidos.values()), len(self.archivos)
        for l, (valor, t, color) in zip(self.datos, ((total, "Archivos del proyecto", TEXTO), (total - faltan, "Encontrados", TEXTO),
                                                     (faltan, "Faltantes", ROJO if faltan else TEXTO), (n.tamano(peso), "Peso total", TEXTO))):
            l.setText(f"<span style='color:#d5daf2'>{t}</span><br><span style='font-size:{pt(19)}pt;font-weight:600;color:{color}'>{valor}</span>")
        for k, c in self.cajones.items(): c.llenar(cuenta[k], perdidos[k])
        salida = self.carpeta_salida()
        donde = salida or (os.path.dirname(self.proyecto) if self.proyecto else "")
        hay = n.libre(donde) if donde else None
        cabe = hay is None or peso <= hay
        existe = not salida or os.path.isdir(salida)
        if not existe: self.espacio.setText(f"<span style='color:{ROJO}'>Esa carpeta no existe.</span>")
        elif hay is None: self.espacio.setText("")
        else:
            self.espacio.setText(f"Se necesitan {n.tamano(peso)} · Libres en ese disco: "
                                 + (f"{n.tamano(hay)}" if cabe else f"<span style='color:{ROJO}'>{n.tamano(hay)}. No alcanza: elige otro disco.</span>"))
        self.ok.setEnabled(total > faltan and cabe and existe)
        self.buscar_btn.setEnabled(faltan > 0)

    def buscar(self):
        if self.v.ocupado(): return
        caja = QMessageBox(self)
        caja.setWindowTitle("Buscar faltantes")
        caja.setText("¿Dónde busco?")
        toda = caja.addButton("Toda la PC", QMessageBox.AcceptRole)
        una = caja.addButton("Elegir carpeta", QMessageBox.ActionRole)
        caja.addButton("Cancelar", QMessageBox.RejectRole)
        caja.exec()
        if caja.clickedButton() == toda: carpetas = n.raices_busqueda() or [d.absoluteFilePath() for d in QDir.drives()]
        elif caja.clickedButton() == una:
            d = QFileDialog.getExistingDirectory(self, "¿Dónde busco?")
            if not d: return
            carpetas = [d]
        else: return
        base = lambda a: os.path.basename(a["ruta"].replace("\\", "/")).lower()
        nombres = {base(a) for a in self.archivos.values() if not a["real"]}

        def fin(hallados):
            for a in self.archivos.values():
                if a["real"]: continue
                op = hallados.get(base(a), [])
                if len(op) == 1: a["real"] = op[0]
                elif op:
                    textos = [f"{r}  ({n.tamano(os.path.getsize(r))})" for r in op]
                    cual, si = QInputDialog.getItem(self, "Nombre repetido", f"Ruta original:\n{a['ruta']}\n\n¿Cuál es el correcto?", textos, 0, False)
                    if si: a["real"] = op[textos.index(cual)]
            self.pintar()
            quedan = sum(not a["real"] for a in self.archivos.values())
            self.v.avisar(f"Búsqueda terminada. Quedan {quedan} faltantes." if quedan else "Búsqueda terminada. No falta nada.")
        self.v.trabajar("Buscando", None, fin, tarea=lambda t: lambda av, ca: buscar_nombres(carpetas, nombres, t.detalle.emit, ca), indefinido=True)

    def organizar(self):
        if self.v.ocupado(): return
        faltan = sum(not a["real"] for a in self.archivos.values())
        if faltan and not self.v.preguntar(f"Faltan {faltan} archivos. ¿Organizar el resto?"): return
        p, x, a, salida = self.proyecto, self.xml, self.archivos, self.carpeta_salida()
        self.v.config["salida"] = salida or ""
        self.v.config.guardar()

        def fin(r):
            carpeta, _ = r
            self.v.config.recordar(os.path.basename(carpeta), carpeta)
            if self.abrir_ck.isChecked(): self.v.mandar(carpeta, ordenar=True)
            else:
                self.v.avisar("Listo: proyecto organizado.")
                abrir(carpeta)
        self.v.trabajar("Organizando", lambda av, ca: n.organizar_existente(p, x, a, av, ca, salida), fin,
                        cancelado="Organización cancelada. La carpeta _Organizado quedó incompleta; puedes borrarla.")


class Plugin(Pagina):
    def __init__(self, v):
        super().__init__(v, "Plugin de Premiere", "Importa el material y lo reparte en bins.")
        self.estado, self.detalle = etiqueta("", "novedad"), etiqueta("", "gris", True)
        self.instalar_btn = boton("Instalar plugin", self.instalar, "principal", "descarga")
        t = QVBoxLayout()
        t.addWidget(self.estado)
        t.addWidget(self.detalle)
        h = fila()
        h.addLayout(t, 1)
        h.addWidget(self.instalar_btn)
        self.caja.addWidget(tarjeta(h))
        self.caja.addWidget(etiqueta("CÓMO CONECTARLO", "seccion"))
        pasos = QVBoxLayout()
        pasos.setSpacing(12)
        for i, p in enumerate(("Pulsa <b>Instalar plugin</b>. Creative Cloud te pedirá confirmar la instalación.",
                               "Reinicia Premiere (25.6 o superior) y abre cualquier proyecto.",
                               "Ve a <b>Ventana › UXP Plugins › ProjectBox</b> y acopla el panel donde quieras.",
                               "Deja el panel visible: se conecta solo mientras está abierto."), 1):
            num = etiqueta(str(i), "numero")
            num.setAlignment(Qt.AlignCenter)
            num.setFixedSize(28, 28)
            f = fila(num, espacio=12)
            f.addWidget(etiqueta(p, "", True), 1)
            pasos.addLayout(f)
        self.caja.addWidget(tarjeta(pasos))
        self.caja.addWidget(etiqueta("ÚLTIMOS TRABAJOS", "seccion"))
        self.tabla = tabla(["Proyecto", "Resultado"])
        self.tabla.setSelectionMode(QAbstractItemView.NoSelection)
        self.caja.addWidget(self.tabla, 1)
        self.firma = None

    def pintar(self, e, pendientes):
        vieja = e["conectado"] and e.get("version") != n.VERSION_PLUGIN
        self.estado.setText(f"<span style='color:{VERDE if e['conectado'] else GRIS}'>●</span>&nbsp; "
                            + ("Hay una versión nueva del plugin" if vieja else "Conectado" if e["conectado"] else "Sin conexión"))
        self.detalle.setText(f"Tienes la {e.get('version')} y este programa trae la {n.VERSION_PLUGIN}." if vieja
                             else e.get("mensaje", "") if e["conectado"] else "Premiere está cerrado o el panel no está visible.")
        self.instalar_btn.setText("Actualizar plugin" if vieja else "Instalar plugin")
        filas = [(o["nombre"], "Pendiente: esperando a Premiere", AMBAR, []) for o in reversed(pendientes)]
        filas += [(h["nombre"], h["mensaje"], TEXTO if h["ok"] and not h["fallidos"] else ROJO, h["fallidos"]) for h in reversed(e.get("hechas", []))]
        if repr(filas) == self.firma: return
        self.firma = repr(filas)
        self.tabla.clear()
        for nombre, res, color, fallidos in filas:
            f = QTreeWidgetItem([nombre, res])
            f.setForeground(1, QColor(color))
            if fallidos: f.setToolTip(1, "No se importaron:\n" + "\n".join(fallidos[:30]))
            self.tabla.addTopLevelItem(f)

    def instalar(self):
        ccx = n.recurso("plugin.ccx")
        if not os.path.exists(ccx):                    # ejecutando desde el código fuente
            import construir
            ccx = construir.hacer_ccx(tempfile.mkdtemp())
        else:                                          # el .exe borra su carpeta temporal al cerrarse
            with open(ccx, "rb") as f: datos = f.read()
            ccx = os.path.join(tempfile.gettempdir(), "com.projectbox.bins_premierepro.ccx")
            with open(ccx, "wb") as f: f.write(datos)
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(ccx)):
            return self.v.error("No se pudo abrir el instalador", "Instala Creative Cloud Desktop y vuelve a intentarlo.")
        self.v.avisar("Confirma la instalación en Creative Cloud y reinicia Premiere.")


class Ajustes(Pagina):
    def __init__(self, v):
        super().__init__(v, "Ajustes", "Plantilla de Premiere, apariencia y actualizaciones.")
        self.plantilla = QLineEdit(v.config["plantilla"])
        self.plantilla.setPlaceholderText("Opcional: un .prproj vacío con tu configuración")
        self.plantilla.editingFinished.connect(self.guardar)
        self.caja.addWidget(etiqueta("PROYECTO PLANTILLA", "seccion"))
        self.caja.addWidget(tarjeta(
            etiqueta("Con una plantilla, cada proyecto nuevo ya trae su .prproj y Premiere lo abre directo, aunque esté cerrado. "
                     "Sin ella, el plugin crea el .prproj y Premiere tiene que estar abierto.", "gris", True),
            fila(self.plantilla, boton("Elegir", self.elegir, "chico"))))
        self.adornos_ck = QCheckBox("Mostrar adornos de temporada (se ponen y se quitan solos según la fecha)")
        self.adornos_ck.setChecked(v.config["adornos"])
        self.adornos_ck.toggled.connect(self.guardar)
        self.caja.addWidget(etiqueta("APARIENCIA", "seccion"))
        self.caja.addWidget(tarjeta(self.adornos_ck))
        self.caja.addWidget(etiqueta("ACTUALIZACIONES", "seccion"))
        self.canal = QLineEdit(v.config["canal"])
        self.canal.setPlaceholderText(n.texto("canal.txt") or "Carpeta compartida o repositorio de GitHub (usuario/repositorio)")
        self.canal.editingFinished.connect(self.guardar)
        self.version = etiqueta("", "fuerte")
        self.resultado = etiqueta("", "gris", True)
        self.act_btn = boton("Buscar actualización", lambda: v.buscar_version(True), "chico")
        self.caja.addWidget(tarjeta(fila(self.version, None, self.act_btn), self.resultado,
                                    etiqueta("Canal (déjalo vacío para usar el que trae el programa)", "campo"), self.canal))
        self.caja.addStretch(1)

    def al_entrar(self): self.version.setText(f"Versión instalada: {n.VERSION}")

    def elegir(self):
        p, _ = QFileDialog.getOpenFileName(self, "Proyecto plantilla", "", "Premiere (*.prproj)")
        if p:
            self.plantilla.setText(os.path.normpath(p))
            self.guardar()

    def guardar(self):
        self.v.config.update(plantilla=self.plantilla.text().strip(), canal=self.canal.text().strip(), adornos=self.adornos_ck.isChecked())
        self.v.config.guardar()
        self.v.vestir()


# ---------- ventana ----------

def abrir(ruta): QDesktopServices.openUrl(QUrl.fromLocalFile(ruta))


class Ventana(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ProjectBox")
        self.resize(1240, 800)
        self.setMinimumSize(1060, 680)
        self.config, self.puente, self.tarea, self.red, self.info = n.Config(), n.Puente(), None, None, None
        self.esperando, self.bajando = {}, False
        self.temporada, self.vestido, self.fondo, self.fondo_de = None, None, None, None
        self.usuario = (getpass.getuser().split(".")[0].split(" ")[0] or "equipo").capitalize()
        raiz = QHBoxLayout(self)
        raiz.setContentsMargins(14, 14, 24, 16)
        raiz.setSpacing(24)
        raiz.addWidget(self.lateral())
        centro = QVBoxLayout()
        centro.setContentsMargins(0, 12, 0, 0)
        centro.setSpacing(12)
        self.pila = QStackedWidget()
        self.inicio, self.nuevo, self.organizar, self.plugin, self.ajustes = Inicio(self), Nuevo(self), Organizar(self), Plugin(self), Ajustes(self)
        for p in (self.inicio, self.nuevo, self.organizar, self.plugin, self.ajustes): self.pila.addWidget(p)
        centro.addWidget(self.pila, 1)
        self.barra, self.barra_txt = QProgressBar(), etiqueta("", "gris")
        self.barra.setTextVisible(False)
        self.barra.setFixedHeight(8)
        self.barra_txt.setMinimumWidth(80)
        self.barra_txt.setMaximumWidth(520)
        self.cancelar_btn = boton("Cancelar", self.cancelar, "chico")
        h = fila(self.barra_txt, espacio=14)
        h.addWidget(self.barra, 1)
        h.addWidget(self.cancelar_btn)
        self.progreso = tarjeta(h, margen=12)
        self.progreso.hide()
        centro.addWidget(self.progreso)
        self.aviso = etiqueta("", "aviso", True)
        self.aviso.hide()
        centro.addWidget(self.aviso)
        self.reloj_aviso = QTimer(self, singleShot=True, timeout=self.aviso.hide)
        raiz.addLayout(centro, 1)
        self.vestir()
        self.ir(0)
        self.mirar_plugin()
        QTimer(self, interval=30000, timeout=lambda: (self.vestir(), self.reloj.update())).start()
        QTimer(self, interval=2000, timeout=self.mirar_plugin).start()
        QTimer.singleShot(1500, self.buscar_version)
        QTimer(self, interval=3 * 3600 * 1000, timeout=self.buscar_version).start()

    def lateral(self):
        f = QFrame()
        f.setProperty("clase", "lateral")
        f.setFixedWidth(228)
        v = QVBoxLayout(f)
        v.setContentsMargins(14, 24, 14, 16)
        v.setSpacing(6)
        logo = QLabel()
        pm = QPixmap(n.recurso("logo.png")).scaled(168, 168, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        pm.setDevicePixelRatio(3)
        logo.setPixmap(pm)
        marca = etiqueta(f"Project<span style='color:#38c8ff'>Box</span><br><span style='color:#c3c9e6;font-size:{pt(9)}pt;font-weight:500'>Material en orden</span>", "marca")
        cab = fila(logo, marca, None, espacio=12)
        cab.setContentsMargins(6, 0, 0, 22)
        v.addLayout(cab)
        self.nav = []
        for i, (ico, t) in enumerate((("inicio", "Inicio"), ("nuevo", "Nuevo proyecto"), ("ordenar", "Organizar .prproj"),
                                      ("plugin", "Plugin"), ("ajustes", "Ajustes"))):
            if i in (0, 3):
                s = etiqueta("OPERACIÓN" if i == 0 else "CONFIGURACIÓN", "seccion")
                s.setContentsMargins(10, 14 if i else 0, 0, 4)
                v.addWidget(s)
            b = QPushButton("   " + t)
            b.setProperty("clase", "nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            ic = QIcon(icono(ico, "#d5daf2"))
            ic.addPixmap(icono(ico, "#ffffff"), QIcon.Normal, QIcon.On)
            b.setIcon(ic)
            b.setIconSize(QSize(20, 20))
            b.clicked.connect(lambda _, i=i: (self.nuevo.limpiar_todo() if i == 1 and self.nuevo.existente else None, self.ir(i)))
            v.addWidget(b)
            self.nav.append(b)
        self.reloj = adornos.Hueco(lambda p, w, h: adornos.reloj(p, w / 2, h / 2, min(h * .33, 50)), 130)
        v.addWidget(self.reloj, 1)
        self.act_lado = boton("", self.actualizar_ya, "principal", "descarga")
        self.act_lado.hide()
        v.addWidget(self.act_lado)
        self.punto = etiqueta("", "gris")
        self.punto.setContentsMargins(8, 10, 0, 0)
        v.addWidget(self.punto)
        ver = etiqueta(f"v{n.VERSION}", "gris")
        ver.setContentsMargins(8, 0, 0, 0)
        v.addWidget(ver)
        return f

    def paintEvent(self, e):
        # El fondo se dibuja una vez por tamaño: el banner animado repinta encima sin recalcularlo.
        clave = (self.size(), self.devicePixelRatio(), self.temporada)
        if clave != self.fondo_de:
            self.fondo_de, self.fondo = clave, self.dibujar_fondo()
        QPainter(self).drawPixmap(0, 0, self.fondo)

    def dibujar_fondo(self):
        w, h, dpr = self.width(), self.height(), self.devicePixelRatio()
        pm = QPixmap(round(w * dpr), round(h * dpr))
        pm.setDevicePixelRatio(dpr)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#0a0d1a"))
        for x, y, c in ((0.1, 0.05, "#5b3df5"), (0.95, 0.25, "#00a8d8"), (0.45, 1.05, "#c22f8f")):
            g = QRadialGradient(w * x, h * y, w * 0.55)
            centro, borde = QColor(c), QColor(c)
            centro.setAlpha(120)
            borde.setAlpha(0)
            g.setColorAt(0, centro)
            g.setColorAt(1, borde)
            p.fillRect(self.rect(), g)
        if self.temporada:
            adornos.colgantes(p, w * 0.7, w - 34)
        p.end()
        return pm

    def vestir(self):
        """Pone o quita los adornos. Se revisa solo, así desaparecen aunque el programa siga abierto."""
        t = adornos.temporada() if self.config["adornos"] else None
        dia = QDate.currentDate()
        if (t, dia) == self.vestido: return
        self.vestido, self.temporada = (t, dia), t
        self.inicio.banner.setVisible(bool(t))
        for x in (self.reloj, self.inicio.brindis, self.inicio.cielo):
            x.activo = bool(t)
            x.update()
        self.update()

    def ir(self, i):
        self.pila.setCurrentIndex(i)
        for k, b in enumerate(self.nav): b.setChecked(k == i)
        self.pila.currentWidget().al_entrar()

    def closeEvent(self, e):
        if self.ocupado() or self.bajando:
            self.avisar("Hay un trabajo en curso. Cancélalo o espera a que termine para cerrar.")
            return e.ignore()
        if self.red and self.red.isRunning(): self.red.wait(3000)

    # --- avisos y tareas ---
    def avisar(self, t, malo=False):
        self.aviso.setText(t)
        self.aviso.setProperty("malo", malo)
        self.aviso.style().polish(self.aviso)
        self.aviso.show()
        self.reloj_aviso.start(14000)

    def error(self, titulo, t): QMessageBox.critical(self, titulo, t)

    def preguntar(self, t):
        c = QMessageBox(QMessageBox.Question, "ProjectBox", t, parent=self)
        si = c.addButton("Sí, continuar", QMessageBox.AcceptRole)
        c.addButton("No", QMessageBox.RejectRole)
        c.exec()
        return c.clickedButton() == si

    def ocupado(self): return self.tarea is not None

    def trabajar(self, titulo, fn, fin, tarea=None, indefinido=False, cancelado=""):
        t = self.tarea = Tarea(fn, self)
        if tarea: t.fn = tarea(t)
        self.barra.setRange(0, 0 if indefinido else 100)
        self.barra.setValue(0)
        self.barra_txt.setText(titulo + "…")
        self.cancelar_btn.setEnabled(True)
        self.progreso.show()
        self.aviso.hide()
        for p in (self.nuevo, self.organizar): p.setEnabled(False)
        t.avance.connect(lambda x: (self.barra.setValue(x), self.barra_txt.setText(f"{titulo}… {x} %")))
        t.detalle.connect(lambda d: self.barra_txt.setText(f"{titulo} en {d[-60:]}"))

        def cerrar(accion):
            self.tarea = None
            self.progreso.hide()
            for p in (self.nuevo, self.organizar): p.setEnabled(True)
            accion()
        t.listo.connect(lambda r: cerrar(lambda: fin(r)))
        t.fallo.connect(lambda m: cerrar(lambda: self.error("No se pudo terminar", m) if m else self.avisar(cancelado)))
        t.finished.connect(t.deleteLater)
        t.start()

    def cancelar(self):
        if self.tarea:
            self.cancelar_btn.setEnabled(False)
            self.tarea.requestInterruption()

    # --- Premiere ---
    def mandar(self, carpeta, ordenar=False):
        """Deja la orden para el plugin y abre el proyecto en Premiere."""
        destino = n.prproj_de(carpeta)
        plantilla = self.config["plantilla"]
        try:
            if not os.path.exists(destino) and plantilla and os.path.isfile(plantilla):
                os.makedirs(os.path.dirname(destino), exist_ok=True)
                n.shutil.copyfile(plantilla, destino)
            orden = self.puente.pedir(destino, [] if ordenar else n.material(carpeta), ordenar)
        except OSError as e:
            return self.error("No se pudo preparar el proyecto", str(e))
        self.esperando[orden] = carpeta
        if self.puente.estado()["conectado"]:
            self.avisar("Enviado a Premiere. El plugin está importando y ordenando.")
        elif os.path.exists(destino):
            abrir(destino)
            self.avisar("Abriendo Premiere. El material se ordenará cuando el panel ProjectBox esté visible.")
        else:
            self.avisar("Carpetas listas. Abre Premiere con cualquier proyecto y deja visible el panel ProjectBox: "
                        "creará el proyecto y ordenará el material.")

    def mirar_plugin(self):
        e = self.puente.estado()
        pendientes = self.puente.pendientes()
        self.inicio.pintar_conexion(e)
        self.plugin.pintar(e, pendientes)
        self.punto.setText(f"<span style='color:{VERDE if e['conectado'] else '#98a0c4'}'>●</span>&nbsp; "
                           + ("Premiere conectado" if e["conectado"] else "Premiere sin conexión"))
        for h in e.get("hechas", []):
            if self.esperando.pop(h["id"], None): self.avisar(f"{h['nombre']}: {h['mensaje']}", not h["ok"])

    # --- actualizaciones ---
    def canal(self): return self.config["canal"] or n.texto("canal.txt")

    def buscar_version(self, a_mano=False):
        if self.red and self.red.isRunning(): return
        canal = self.canal()
        r = self.ajustes.resultado
        if not canal: return r.setText("Todavía no hay un canal de actualizaciones configurado.")
        if a_mano: r.setText("Buscando…")
        self.red = Tarea(lambda av, ca: actualizar.consultar(canal), self)

        def bien(info):
            nueva = actualizar.numeros(info["version"]) > actualizar.numeros(n.VERSION)
            self.info = info if nueva else None
            r.setText(f"Hay una versión nueva: {info['version']}" if nueva else "Tienes la última versión.")
            self.inicio.pintar_novedad(self.info)
            self.act_lado.setText(f"Actualizar a {info['version']}")
            self.act_lado.setVisible(nueva)
        self.red.listo.connect(bien)
        self.red.fallo.connect(lambda m: r.setText(f"No se pudo consultar el canal: {m}"))
        self.red.start()

    def actualizar_ya(self):
        if not self.info or self.bajando: return
        if self.ocupado(): return self.avisar("Espera a que termine el trabajo actual para actualizar.")
        if not EMPAQUETADO:
            return self.avisar("Estás ejecutando el código fuente: la actualización automática funciona en el programa instalado.")
        canal, info = self.canal(), self.info
        self.bajando = True

        def instalar(tmp):
            self.bajando = False
            try: actualizar.reemplazar(tmp)
            except OSError as e:
                return self.error("No se pudo actualizar", f"{e}\n\nMueve el programa a una carpeta donde puedas escribir, como Documentos (o Aplicaciones en Mac).")
            actualizar.reiniciar()
            QApplication.quit()
        self.trabajar(f"Descargando la versión {info['version']}", lambda av, ca: actualizar.descargar(canal, info, av), instalar)
        self.cancelar_btn.setEnabled(False)
        self.tarea.fallo.connect(lambda _: setattr(self, "bajando", False))


ESTILO = """
QWidget{color:#f5f6ff;font-family:'Inter';font-size:10pt}
QDialog,QMessageBox{background:#1a1840}
QToolTip{background:#26235a;color:#f5f6ff;border:1px solid #6f68b8;padding:6px}
QLabel{background:transparent}
QScrollArea,QScrollArea>QWidget>QWidget{background:transparent;border:0}
QFrame[clase="lateral"]{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 rgba(255,255,255,46),stop:1 rgba(255,255,255,14));border:1px solid rgba(255,255,255,75);border-top-color:rgba(255,255,255,130);border-radius:20px}
QFrame[clase="tarjeta"]{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 rgba(255,255,255,36),stop:1 rgba(255,255,255,9));border:1px solid rgba(255,255,255,52);border-top-color:rgba(255,255,255,105);border-radius:16px}
QFrame[clase="novedadCaja"]{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 rgba(139,123,255,120),stop:1 rgba(32,196,244,60));border:1px solid rgba(200,190,255,170);border-radius:16px}
QLabel[clase="titulo"]{font-family:'Inter Display';font-size:23pt;font-weight:800}
QLabel[clase="novedad"]{font-family:'Inter Display';font-size:15pt;font-weight:700}
QLabel[clase="marca"]{font-family:'Inter Display';font-size:13pt;font-weight:700}
QLabel[clase="gris"]{color:#c3c9e6}
QLabel[clase="fuerte"],QLabel[clase="zonaTitulo"]{font-weight:600}
QLabel[clase="zonaTitulo"]{font-size:12pt}
QLabel[clase="campo"]{color:#d5daf2;font-size:9pt;font-weight:500}
QLabel[clase="seccion"]{color:#c3c9e6;font-size:8pt;font-weight:600;letter-spacing:1px}
QLabel[clase="seccionAcento"]{color:#d9cfff;font-size:8pt;font-weight:700;letter-spacing:1px}
QLabel[clase="mono"]{color:#e3e6f8;font-size:9pt}
QLabel[clase="numero"]{background:rgba(139,123,255,110);border:1px solid rgba(255,255,255,90);border-radius:14px;font-weight:700}
QLabel[clase="accionTitulo"]{font-family:'Inter Display';font-size:14pt;font-weight:700}
QLabel[clase="accionTexto"]{color:#e6e9fb;font-size:9.5pt}
QLabel[clase="aviso"]{background:rgba(20,120,90,130);border:1px solid rgba(46,230,166,150);border-radius:14px;padding:12px 16px}
QLabel[clase="aviso"][malo="true"]{background:rgba(150,30,60,150);border-color:rgba(255,130,145,170)}
QPushButton{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 rgba(255,255,255,52),stop:1 rgba(255,255,255,20));border:1px solid rgba(255,255,255,85);border-radius:12px;padding:10px 20px;font-weight:600}
QPushButton:hover{background:rgba(255,255,255,62)}
QPushButton:focus{border-color:#c9bcff}
QPushButton:disabled{color:#98a0c4;background:rgba(255,255,255,12);border-color:rgba(255,255,255,35)}
QPushButton[clase="principal"]{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #7450ff,stop:1 #0f86bd);color:#ffffff;border:1px solid rgba(255,255,255,120);font-weight:700}
QPushButton[clase="principal"]:hover{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #8566ff,stop:1 #1596d2)}
QPushButton[clase="principal"]:focus{border-color:#ffffff}
QPushButton[clase="principal"]:disabled{background:rgba(116,80,255,60);color:#b4bada;border-color:rgba(255,255,255,40)}
QPushButton[clase="chico"],QPushButton[clase="chicoAcento"]{padding:7px 13px;border-radius:10px;font-size:9pt}
QPushButton[clase="chicoAcento"]{background:rgba(123,92,255,120);border-color:rgba(200,190,255,160)}
QPushButton[clase="chicoAcento"]:hover{background:rgba(139,110,255,175)}
QPushButton[clase="chicoAcento"]:disabled{color:#98a0c4;background:rgba(255,255,255,12);border-color:rgba(255,255,255,35)}
QPushButton[clase="enlace"]{background:transparent;border:0;color:#c9bcff;text-align:left;padding:4px 0}
QPushButton[clase="enlace"]:hover,QPushButton[clase="enlace"]:focus{color:#ffffff}
QPushButton[clase="nav"]{background:transparent;border:1px solid transparent;text-align:left;padding:11px 14px;border-radius:12px;color:#e3e6f8}
QPushButton[clase="nav"]:hover{background:rgba(255,255,255,30)}
QPushButton[clase="nav"]:focus{border-color:#c9bcff}
QPushButton[clase="nav"]:checked{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #7450ff,stop:1 #0f86bd);border-color:rgba(255,255,255,130);color:#ffffff}
QPushButton[clase="accion"],QPushButton[clase="accionPrincipal"]{border-radius:18px;padding:0;text-align:left}
QPushButton[clase="accion"]{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 rgba(255,255,255,46),stop:1 rgba(255,255,255,14));border:1px solid rgba(255,255,255,80)}
QPushButton[clase="accion"]:hover{background:rgba(255,255,255,48);border-color:#c9bcff}
QPushButton[clase="accionPrincipal"]{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 rgba(132,100,255,235),stop:1 rgba(15,134,189,225));border:1px solid rgba(255,255,255,140)}
QPushButton[clase="accionPrincipal"]:hover{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #8566ff,stop:1 #1596d2)}
QPushButton[clase="accion"]:focus,QPushButton[clase="accionPrincipal"]:focus{border-color:#ffffff}
QPushButton[clase="zona"]{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 rgba(255,255,255,45),stop:1 rgba(139,123,255,30));border:1px solid rgba(190,180,255,160);border-radius:18px}
QPushButton[clase="zona"]:hover,QPushButton[clase="zona"]:focus,QPushButton[clase="zona"][encima="true"]{border:2px solid #b9a8ff}
QLineEdit,QComboBox{background:rgba(8,8,34,120);border:1px solid rgba(255,255,255,80);border-radius:11px;padding:9px 12px;selection-background-color:#7450ff;selection-color:#ffffff;placeholder-text-color:#b4bada}
QLineEdit:focus,QComboBox:focus{border-color:#c9bcff}
QComboBox{min-width:140px;padding:7px 12px}
QComboBox:disabled{color:#98a0c4;border-color:rgba(255,255,255,40)}
QComboBox::drop-down{border:0;width:24px}
QComboBox QAbstractItemView{background:#26235a;border:1px solid #6f68b8;selection-background-color:#7450ff;selection-color:#ffffff;padding:4px;outline:0}
QTreeWidget{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 rgba(255,255,255,30),stop:1 rgba(10,8,40,90));border:1px solid rgba(255,255,255,60);border-radius:16px;padding:8px;outline:0}
QTreeWidget::item{padding:5px 6px}
QTreeWidget::item:hover{background:rgba(255,255,255,22)}
QTreeWidget::item:selected{background:rgba(123,92,255,130);color:#ffffff}
QHeaderView{background:transparent;border:0}
QHeaderView::section{background:transparent;border:0;padding:5px 8px;color:#c3c9e6;font-size:9pt}
QCheckBox{spacing:10px;color:#e6e9fb}
QCheckBox::indicator{width:18px;height:18px;border-radius:6px;border:1px solid rgba(255,255,255,130);background:rgba(8,8,34,120)}
QCheckBox::indicator:checked{background:#7450ff;border-color:#c9bcff;image:url(@MARCA@)}
QCheckBox:focus{color:#ffffff}
QProgressBar{background:rgba(0,0,0,100);border:0;border-radius:4px}
QProgressBar::chunk{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #7b5cff,stop:1 #2ee6a6);border-radius:4px}
QScrollBar:vertical{background:transparent;width:10px;margin:2px}
QScrollBar::handle:vertical{background:rgba(255,255,255,90);border-radius:3px;min-height:30px}
QScrollBar::add-line,QScrollBar::sub-line,QScrollBar::add-page,QScrollBar::sub-page{background:transparent;height:0}
"""


def preparar(app):
    for f in os.listdir(n.recurso("fuentes")):
        if f.endswith(".otf"): QFontDatabase.addApplicationFont(n.recurso("fuentes", f))
    app.setWindowIcon(QIcon(n.recurso("logo.png")))
    app.setStyle("Fusion")
    css = re.sub(r"(\d+(?:\.\d+)?)pt", lambda m: f"{pt(float(m[1])):g}pt", ESTILO)
    app.setStyleSheet(css.replace("@MARCA@", n.recurso("marca.svg").replace("\\", "/")))


if __name__ == "__main__":
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("projectbox.app")
    app = QApplication(sys.argv)
    preparar(app)
    actualizar.limpiar_anterior()
    n.CASA.mkdir(parents=True, exist_ok=True)
    w = Ventana()
    w.show()
    w.setFocus()
    sys.exit(app.exec())
