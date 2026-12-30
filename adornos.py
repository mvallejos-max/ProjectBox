"""Adornos de temporada. Se ponen y se quitan solos según la fecha de la PC."""
import math, random, time
from datetime import date
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient
from PySide6.QtWidgets import QSizePolicy, QWidget

ORO, ORO2, CREMA, NOCHE = "#ffd166", "#f0a63a", "#fff4d6", "#17123a"
FUEGOS = [ORO, "#c9b8ff", "#6fe0ff", "#ff8fc7"]


def temporada(hoy=None):
    """Para agregar otra (Navidad, aniversario…) devuelve aquí su nombre en sus fechas."""
    h = hoy or date.today()
    if (h.month, h.day) >= (12, 26) or (h.month, h.day) == (1, 1): return "año nuevo"
    return None


def cuenta(nombre, hoy=None):
    h = hoy or date.today()
    if h.month == 1: return str(h.year), "", f"¡Feliz {h.year}, {nombre}!", "Que sea un año de buenos proyectos y entregas a tiempo."
    faltan, nuevo = (date(h.year + 1, 1, 1) - h).days, h.year + 1
    return str(nuevo), str(faltan), f"día{'s' * (faltan > 1)} para el {nuevo}", f"Gracias por este {h.year}, {nombre}. Arranquemos el {nuevo} con todo."


# ---------- piezas ----------

def _oro(r):
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, QColor(CREMA)); g.setColorAt(.45, QColor(ORO)); g.setColorAt(1, QColor(ORO2))
    return g


def estrella(p, x, y, r, giro=0.0, alfa=1.0):
    pts = [QPointF(x + math.sin(giro + i * math.pi / 5) * (r if i % 2 == 0 else r * .46),
                   y - math.cos(giro + i * math.pi / 5) * (r if i % 2 == 0 else r * .46)) for i in range(10)]
    p.save(); p.setOpacity(p.opacity() * alfa)
    p.setPen(QPen(QColor(ORO2), max(1, r * .12), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(_oro(QRectF(x - r, y - r, 2 * r, 2 * r)))
    p.drawPolygon(QPolygonF(pts)); p.restore()


def bola(p, x, y, r):
    caja = QRectF(x - r, y - r, 2 * r, 2 * r)
    g = QRadialGradient(x - r * .35, y - r * .4, r * 1.5)
    g.setColorAt(0, QColor("#fffbe9")); g.setColorAt(.4, QColor(ORO)); g.setColorAt(1, QColor("#9a5fc4"))
    p.setPen(Qt.NoPen); p.setBrush(g); p.drawEllipse(caja)
    p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor(255, 255, 255, 95), 1))
    for k in (-.6, -.2, .2, .6):
        a = r * math.sqrt(1 - k * k)
        p.drawLine(QPointF(x - a, y + k * r), QPointF(x + a, y + k * r))
    for k in (.3, .75): p.drawEllipse(QRectF(x - r * k, y - r, 2 * r * k, 2 * r))


def serpentina(p, x, largo, color, ancho=7):
    c = QPainterPath(QPointF(x, 0))
    paso, y, lado = 13, 0, 1
    while y < largo:
        c.quadTo(x + ancho * lado * 1.7, y + paso / 2, x, y + paso)
        y, lado = y + paso, -lado
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(color), 3.6, Qt.SolidLine, Qt.RoundCap)); p.drawPath(c)


def colgantes(p, x0, x1):
    """Fila de serpentinas, estrellas y bolas que cuelga del borde superior, entre x0 y x1."""
    fila = [("s", 62, ORO), ("e", 40, 11), ("b", 56, 17), ("s", 46, "#c9b8ff"), ("e", 26, 8), ("s", 70, "#6fe0ff"), ("b", 34, 12), ("e", 58, 12)]
    i, x = 0, x1
    while x > x0:
        t, largo, d = fila[i % len(fila)]
        if t == "s": serpentina(p, x, largo, d)
        else:
            p.setPen(QPen(QColor(255, 225, 150, 130), 1.2)); p.drawLine(QPointF(x, 0), QPointF(x, largo))
            estrella(p, x, largo + d, d, .15) if t == "e" else bola(p, x, largo + d, d)
        i, x = i + 1, x - 46


def cielo(p, w, h):
    """Estrellas y fuegos quietos para el espacio vacío bajo la lista."""
    r = random.Random(12)
    for _ in range(16): estrella(p, r.uniform(20, w - 20), r.uniform(24, h - 14), r.uniform(4, 11), r.uniform(0, 1), r.uniform(.3, .8))
    fuego(p, w * .24, h * .6, min(34, h * .25), .45, "#c9b8ff"); fuego(p, w * .7, h * .42, min(28, h * .22), .5, ORO)


def fuego(p, x, y, r, t, color):
    """Fuego artificial; t va de 0 (nace) a 1 (se apaga)."""
    p.save(); p.setOpacity(p.opacity() * min(1, (1 - t) * 1.8))
    fuera, dentro = r * (1 - (1 - t) ** 3), r * max(0, t - .15) * .75
    for i in range(14):
        a = i * math.tau / 14
        d = QPointF(math.cos(a), math.sin(a))
        p.setPen(QPen(QColor(color if i % 2 else CREMA), 2, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x, y) + d * dentro, QPointF(x, y) + d * fuera)
        p.setPen(Qt.NoPen); p.setBrush(QColor(color)); p.drawEllipse(QPointF(x, y) + d * (fuera + 3), 1.7, 1.7)
    p.restore()


def foquitos(p, w, t):
    tramo = w / max(1, round(w / 104))
    c = QPainterPath(QPointF(0, 2))
    n = round(w / tramo)
    for i in range(n): c.quadTo((i + .5) * tramo, 19, (i + 1) * tramo, 2)
    p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor(255, 225, 150, 150), 1.4)); p.drawPath(c)
    for i in range(n * 3):
        k = (i % 3 + .5) / 3
        x, y = (i // 3 + k) * tramo, 2 + 34 * k * (1 - k)
        color = QColor(FUEGOS[i % 4])
        luz = .55 + .45 * math.sin(t * 2 + i * 1.9)
        halo = QColor(color); halo.setAlpha(int(70 * luz))
        p.setPen(Qt.NoPen); p.setBrush(halo); p.drawEllipse(QPointF(x, y + 8), 9, 10)
        color.setAlpha(int(120 + 135 * luz)); p.setBrush(color); p.drawEllipse(QPointF(x, y + 8), 3.8, 5.4)


def reloj(p, x, y, r):
    """Despertador dorado que marca la hora real."""
    p.setPen(QPen(QColor(ORO2), r * .13, Qt.SolidLine, Qt.RoundCap))
    for s in (-1, 1):
        p.drawLine(QPointF(x + s * r * .55, y + r * .8), QPointF(x + s * r * .8, y + r * 1.18))
        p.drawLine(QPointF(x + s * r * .55, y - r * .85), QPointF(x + s * r * .72, y - r * 1.08))
    p.setPen(Qt.NoPen); p.setBrush(QColor(ORO))
    for s in (-1, 1): p.drawEllipse(QPointF(x + s * r * .78, y - r * 1.14), r * .2, r * .2)
    p.setBrush(_oro(QRectF(x - r, y - r, 2 * r, 2 * r))); p.drawEllipse(QPointF(x, y), r, r)
    p.setBrush(QColor("#fffaf0")); p.drawEllipse(QPointF(x, y), r * .84, r * .84)
    for i in range(12):
        a = i * math.tau / 12
        d = QPointF(math.sin(a), -math.cos(a))
        p.setPen(QPen(QColor(NOCHE), r * (.06 if i % 3 == 0 else .03), Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x, y) + d * r * .64, QPointF(x, y) + d * r * .74)
    h = time.localtime()
    for a, largo, g in (((h.tm_hour % 12 + h.tm_min / 60) / 12, .4, .1), (h.tm_min / 60, .58, .065)):
        p.setPen(QPen(QColor(NOCHE), r * g, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x, y), QPointF(x + math.sin(a * math.tau) * r * largo, y - math.cos(a * math.tau) * r * largo))
    p.setPen(Qt.NoPen); p.setBrush(QColor("#7b5cff")); p.drawEllipse(QPointF(x, y), r * .09, r * .09)


def copa(p, x, y, e, giro):
    p.save(); p.translate(x, y); p.rotate(giro); p.scale(e, e)
    vaso = QPainterPath(QPointF(-13, -52)); vaso.lineTo(13, -52); vaso.cubicTo(13, -22, 8, -6, 0, -4); vaso.cubicTo(-8, -6, -13, -22, -13, -52)
    p.setPen(Qt.NoPen); p.save(); p.setClipPath(vaso)
    g = QLinearGradient(0, -42, 0, -4); g.setColorAt(0, QColor(CREMA)); g.setColorAt(.2, QColor(ORO)); g.setColorAt(1, QColor(ORO2))
    p.fillRect(QRectF(-15, -41, 30, 40), g)
    p.setBrush(QColor(255, 255, 255, 210))
    for bx, by, br in ((-5, -18, 1.6), (3, -26, 2), (-2, -33, 1.4), (6, -36, 1.6), (1, -13, 1.3)): p.drawEllipse(QPointF(bx, by), br, br)
    p.restore()
    p.setBrush(QColor(255, 255, 255, 34)); p.setPen(QPen(QColor(255, 255, 255, 200), 1.6)); p.drawPath(vaso)
    p.drawLine(QPointF(0, -4), QPointF(0, 26)); p.drawLine(QPointF(-10, 27), QPointF(10, 27))
    p.restore()


def brindis(p, w, h, anio):
    """Botella y dos copas; se ajusta al hueco."""
    e = min(h / 150, w / 210, 1.25)
    p.save(); p.translate(w / 2, h - 6 * e); p.scale(e, e)
    p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, 70)); p.drawEllipse(QPointF(0, 0), 92, 7)
    p.save(); p.translate(8, -6); p.rotate(13)
    b = QPainterPath(QPointF(-17, 0)); b.lineTo(-17, -62); b.cubicTo(-17, -82, -7, -84, -7, -102); b.lineTo(-7, -122); b.lineTo(7, -122)
    b.lineTo(7, -102); b.cubicTo(7, -84, 17, -82, 17, -62); b.lineTo(17, 0); b.closeSubpath()
    g = QLinearGradient(-17, 0, 17, 0); g.setColorAt(0, QColor("#6d5bd0")); g.setColorAt(.35, QColor("#3a2b86")); g.setColorAt(1, QColor(NOCHE))
    p.setBrush(g); p.setPen(QPen(QColor(255, 255, 255, 90), 1)); p.drawPath(b)
    p.setPen(Qt.NoPen); p.setBrush(_oro(QRectF(-8, -128, 16, 28))); p.drawRoundedRect(QRectF(-8, -126, 16, 25), 4, 4)
    p.setBrush(QColor(CREMA)); p.drawRect(QRectF(-17, -52, 34, 26))
    f = QFont("Inter Display"); f.setPixelSize(12); f.setBold(True)
    p.setFont(f); p.setPen(QColor(NOCHE)); p.drawText(QRectF(-17, -52, 34, 26), Qt.AlignCenter, anio)
    p.restore()
    copa(p, -40, -27, 1, 9); copa(p, 62, -27, 1, -7)
    fuego(p, -66, -104, 20, .55, ORO); fuego(p, 72, -112, 15, .5, "#6fe0ff"); fuego(p, -22, -132, 11, .5, "#ff8fc7")
    p.restore()


# ---------- widgets ----------

class Hueco(QWidget):
    """Ocupa el espacio libre y dibuja ahí un adorno si cabe. No recibe clics."""
    def __init__(self, dibujar, minimo):
        super().__init__()
        self.dibujar, self.minimo, self.activo = dibujar, minimo, False
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)

    def paintEvent(self, e):
        if not self.activo or self.height() < self.minimo: return
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        self.dibujar(p, self.width(), self.height())


class Banner(QWidget):
    """Cuenta regresiva con foquitos, confeti y fuegos artificiales."""
    def __init__(self, nombre):
        super().__init__()
        self.nombre, self.t0 = nombre, time.monotonic()
        self.setFixedHeight(142)
        self.reloj = QTimer(self, interval=40, timeout=self.update)
        r = random.Random(3)
        self.confeti = [(r.random(), r.random(), r.uniform(.05, .13), r.choice(FUEGOS), r.uniform(0, 6)) for _ in range(34)]

    def showEvent(self, e): self.reloj.start()
    def hideEvent(self, e): self.reloj.stop()

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        w, h, t = self.width(), self.height(), time.monotonic() - self.t0
        caja = QPainterPath(); caja.addRoundedRect(QRectF(.75, .75, w - 1.5, h - 1.5), 18, 18)
        g = QLinearGradient(0, 0, w, h)
        for k, c in ((0, QColor(255, 255, 255, 52)), (.35, QColor(123, 92, 255, 70)), (.7, QColor(23, 14, 66, 150)), (1, QColor(32, 196, 244, 70))): g.setColorAt(k, c)
        p.setPen(Qt.NoPen); p.setBrush(g); p.drawPath(caja)
        p.save(); p.setClipPath(caja)
        for i, (fx, fy, r) in enumerate(((.64, .44, 32), (.95, .4, 28), (.72, .7, 22), (.6, .76, 17), (.97, .76, 20))):
            fase = (t * .38 + i * .23) % 1.25
            if fase < 1: fuego(p, w * fx, h * fy, r, fase, FUEGOS[i % 4])
        p.setPen(Qt.NoPen)
        for x, y, v, c, a in self.confeti:
            p.save(); p.translate(w * (.58 + .42 * x) + math.sin(t + a) * 6, ((y + t * v) % 1.1) * h); p.rotate(t * 70 + a * 60)
            p.setBrush(QColor(c)); p.drawRect(QRectF(-3, -1.6, 6, 3.2)); p.restore()
        foquitos(p, w, t)
        p.restore()
        p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor(255, 255, 255, 105), 1.2)); p.drawPath(caja)
        anio, dias, titulo, texto = cuenta(self.nombre)
        self.setAccessibleName(f"{dias} {titulo}")
        def letra(px, peso):
            f = QFont("Inter Display"); f.setPixelSize(px); f.setWeight(peso); p.setFont(f)
            return p.fontMetrics()
        x = 24
        if dias:
            m = letra(60, QFont.ExtraBold); p.setPen(QPen(_oro(QRectF(x, 44, 50, 50)), 1))
            p.drawText(QPointF(x, 94), dias); x += m.horizontalAdvance(dias) + 14
        letra(25, QFont.Bold); p.setPen(QColor("#ffffff")); p.drawText(QPointF(x, 92), titulo)
        m = letra(14, QFont.Medium); p.setPen(QColor("#dfe3ff"))
        p.drawText(QPointF(24, 120), m.elidedText(texto, Qt.ElideRight, int(w * .53)))
        m = letra(56, QFont.ExtraBold); ancho = m.horizontalAdvance(anio); px = w * .82 - ancho / 2
        p.setPen(QColor(10, 6, 40, 160)); p.drawText(QPointF(px + 2, 99), anio)
        p.setPen(QPen(_oro(QRectF(px, 52, ancho, 46)), 1)); p.drawText(QPointF(px, 96), anio)
