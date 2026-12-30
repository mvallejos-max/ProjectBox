module.exports = {
  "bins": ["01_SECUENCIAS", "02_VIDEOS", "03_MUSICA", "04_EFECTOS", "05_VOCES", "06_IMAGENES", "07_GRAFICOS", "08_OTROS"],
  "tipos": {
    "video":   {"nombre": "Video",             "carpeta": "02_VIDEO/TOMAS",      "bin": "02_VIDEOS"},
    "broll":   {"nombre": "Video de apoyo",    "carpeta": "02_VIDEO/APOYO",      "bin": "02_VIDEOS/APOYO"},
    "fxvideo": {"nombre": "Efecto de video",   "carpeta": "02_VIDEO/EFECTOS",    "bin": "04_EFECTOS/VISUALES"},
    "musica":  {"nombre": "Música",            "carpeta": "03_AUDIO/MUSICA",     "bin": "03_MUSICA"},
    "sfx":     {"nombre": "Efecto de sonido",  "carpeta": "03_AUDIO/EFECTOS",    "bin": "04_EFECTOS/SONIDO"},
    "voz":     {"nombre": "Voz",               "carpeta": "03_AUDIO/VOCES",      "bin": "05_VOCES"},
    "imagen":  {"nombre": "Imagen",            "carpeta": "04_IMAGENES/FOTOS",   "bin": "06_IMAGENES"},
    "logo":    {"nombre": "Logo",              "carpeta": "04_IMAGENES/LOGOS",   "bin": "06_IMAGENES/LOGOS"},
    "grafico": {"nombre": "Gráfico",           "carpeta": "05_GRAFICOS",         "bin": "07_GRAFICOS"},
    "lut":     {"nombre": "LUT o preset",      "carpeta": "06_FX_LUTS",          "bin": "08_OTROS"},
    "otro":    {"nombre": "Otro",              "carpeta": "07_OTROS",            "bin": "08_OTROS"}
  },
  "extensiones": {
    "video": "mp4 mov mxf avi mkv m4v mts m2ts r3d braw webm wmv mpg",
    "musica": "mp3 wav aac m4a aif aiff flac ogg wma",
    "imagen": "png jpg jpeg psd tif tiff gif bmp webp ai svg tga exr dng",
    "grafico": "mogrt aegraphic aep prtl prproj srt",
    "lut": "cube look 3dl prfpset ffx"
  },
  "palabras": {
    "broll": ["video", "broll roll apoyo stock recurso recursos insert inserts"],
    "fxvideo": ["video", "fx vfx efecto efectos overlay overlays transicion transiciones transition transitions lightleak glitch chroma croma greenscreen humo particulas"],
    "sfx": ["musica", "sfx fx efecto efectos effect effects whoosh swoosh riser hit impact impacto boom glitch ding transicion transition foley"],
    "voz": ["musica", "voz voces vo voice voiceover locucion locutor narracion narrador dialogo entrevista podcast"],
    "logo": ["imagen", "logo logos logotipo isotipo marca branding"]
  },
  "noImportables": "mogrt aegraphic aep prtl prproj cube look 3dl prfpset ffx"
}
