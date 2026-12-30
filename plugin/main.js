const ppro = require("premierepro");
const fs = require("fs");
const os = require("os");
const REGLAS = require("./reglas.js");

const VERSION = "2.2.0";
const RECIENTE = 30 * 60 * 1000;      // una orden más vieja que esto pide clic antes de abrir otro proyecto
const CASA = os.homedir().replace(/\\/g, "/").replace(/\/$/, "") + "/.organizador_premiere/";

let ocupado = false;
let hechas = [];
let mensaje = "Listo.";
let pintadas = "";

// ---------- archivos del puente ----------

const url = nombre => "file:" + (CASA.startsWith("/") ? "" : "/") + CASA + nombre;

async function leerJson(nombre, defecto) {
  try {
    return JSON.parse(await fs.readFile(url(nombre), { encoding: "utf-8" }));
  } catch (e) { return defecto; }
}

async function publicarEstado(proyecto) {
  await fs.writeFile(url("estado.json"), JSON.stringify({
    latido: Date.now(), version: VERSION, proyecto: proyecto ? proyecto.path : "", ocupado, mensaje, hechas
  }), { encoding: "utf-8" });
}

// ---------- clasificar (mismas reglas que el programa) ----------

const norm = r => (r || "").replace(/^\\\\\?\\/, "").replace(/\\/g, "/").toLowerCase();
const palabras = s => s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "")
  .replace(/b[-_]roll/g, "broll").split(/[^a-z]+/);

function binDe(ruta) {
  const r = norm(ruta);
  const tipos = Object.keys(REGLAS.tipos);
  const porCarpeta = tipos.find(t => r.includes("/" + REGLAS.tipos[t].carpeta.toLowerCase() + "/"));
  if (porCarpeta) return REGLAS.tipos[porCarpeta].bin;
  const partes = r.split("/");
  const archivo = partes[partes.length - 1];
  const punto = archivo.lastIndexOf(".");
  const ext = punto < 0 ? "" : archivo.slice(punto + 1);
  const base = Object.keys(REGLAS.extensiones).find(t => REGLAS.extensiones[t].split(" ").includes(ext)) || "otro";
  for (const trozo of [punto < 0 ? archivo : archivo.slice(0, punto), partes[partes.length - 2] || ""]) {
    const claves = palabras(trozo);
    for (const tipo of Object.keys(REGLAS.palabras)) {
      const [de, lista] = REGLAS.palabras[tipo];
      if (de === base && lista.split(" ").some(p => claves.includes(p))) return REGLAS.tipos[tipo].bin;
    }
  }
  return REGLAS.tipos[base].bin;
}

// ---------- panel Proyecto ----------

function esBin(item) {
  const T = ppro.ProjectItem;
  if (T && T.TYPE_BIN !== undefined && item.type !== undefined) return item.type === T.TYPE_BIN;
  return !clip(item);
}

function clip(item) {
  try { return ppro.ClipProjectItem.cast(item) || null; } catch (e) { return null; }
}

async function rutaDe(item) {
  try { return await clip(item).getMediaFilePath(); } catch (e) { return ""; }
}

function transaccion(project, crear, nombre) {
  let bien = false;
  project.lockedAccess(() => {
    bien = project.executeTransaction(c => crear().forEach(a => c.addAction(a)), nombre);
  });
  if (bien === false) throw new Error("Premiere no aceptó el cambio: " + nombre);
}

// Devuelve la carpeta (ProjectItem) de "04_EFECTOS/SONIDO", creando lo que falte.
async function asegurarBin(project, ruta) {
  let padre = await project.getRootItem();
  let item = null;
  for (const nombre of ruta.split("/")) {
    const buscar = async () => (await padre.getItems()).find(i => i.name === nombre && esBin(i));
    item = await buscar();
    if (!item) {
      const p = padre;
      transaccion(project, () => [p.createBinAction(nombre, false)], "Crear bin " + nombre);
      item = await buscar();
      if (!item) throw new Error("No se pudo crear el bin " + nombre);
    }
    padre = ppro.FolderItem.cast(item);
  }
  return item;
}

async function mediosDelProyecto(project) {
  const rutas = new Set();
  const recorrer = async carpeta => {
    for (const i of await carpeta.getItems()) {
      if (esBin(i)) await recorrer(ppro.FolderItem.cast(i));
      else rutas.add(norm(await rutaDe(i)));
    }
  };
  await recorrer(await project.getRootItem());
  return rutas;
}

async function importar(project, archivos, avisar) {
  const ya = await mediosDelProyecto(project);
  const nuevos = archivos.filter(a => !ya.has(norm(a.ruta)));
  const porBin = {};
  nuevos.forEach(a => (porBin[a.bin] = porBin[a.bin] || []).push(a.ruta));
  for (const bin of Object.keys(porBin).sort()) {
    avisar("Importando " + bin + " (" + porBin[bin].length + ")...");
    const destino = await asegurarBin(project, bin);
    try { await project.importFiles(porBin[bin], true, destino, false); } catch (e) {}
  }
  // Un archivo dañado puede tumbar todo su grupo: lo que falte se intenta de uno en uno.
  let hay = await mediosDelProyecto(project);
  const faltan = nuevos.filter(a => !hay.has(norm(a.ruta)));
  for (const a of faltan) {
    try { await project.importFiles([a.ruta], true, await asegurarBin(project, a.bin), false); } catch (e) {}
  }
  if (faltan.length) hay = await mediosDelProyecto(project);
  return {
    importados: nuevos.filter(a => hay.has(norm(a.ruta))).length,
    yaEstaban: archivos.length - nuevos.length,
    fallidos: nuevos.filter(a => !hay.has(norm(a.ruta))).map(a => a.ruta)
  };
}

// Solo lo suelto en la raíz: las carpetas que ya tenga el editor no se tocan.
async function ordenarSueltos(project) {
  const root = await project.getRootItem();
  const grupos = {};
  let total = 0;
  for (const item of await root.getItems()) {
    if (esBin(item)) continue;
    const c = clip(item);
    let bin = "08_OTROS";
    if (c && await c.isSequence()) bin = "01_SECUENCIAS";
    else {
      const ruta = await rutaDe(item);
      if (ruta) bin = binDe(ruta);
    }
    (grupos[bin] = grupos[bin] || []).push(item);
    total++;
  }
  for (const bin of Object.keys(grupos).sort()) {
    const destino = ppro.FolderItem.cast(await asegurarBin(project, bin));
    transaccion(project, () => grupos[bin].map(i => root.createMoveItemAction(i, destino)), "Ordenar en " + bin);
  }
  return total;
}

// ---------- órdenes del programa ----------

async function abrirDestino(orden) {
  const activo = await ppro.Project.getActiveProject();
  if (activo && norm(activo.path) === norm(orden.proyecto)) return activo;
  let existe = true;
  try { await fs.lstat("file:" + (orden.proyecto.startsWith("/") ? "" : "/") + orden.proyecto.replace(/\\/g, "/")); }
  catch (e) { existe = false; }
  const p = existe ? await ppro.Project.open(orden.proyecto) : await ppro.Project.createProject(orden.proyecto);
  if (!p) throw new Error("No se pudo abrir " + orden.nombre);
  return p;
}

async function ejecutar(orden) {
  const resultado = { id: orden.id, nombre: orden.nombre, ok: false, fallidos: [] };
  try {
    decir("Abriendo " + orden.nombre + "...");
    const project = await abrirDestino(orden);
    if (!orden.ordenar) for (const b of REGLAS.bins) await asegurarBin(project, b);
    const r = await importar(project, orden.archivos, decir);
    const ordenados = orden.ordenar ? await ordenarSueltos(project) : 0;
    await project.save();
    resultado.ok = true;
    resultado.fallidos = r.fallidos;
    resultado.mensaje = orden.ordenar
      ? ordenados + " elementos ordenados en bins."
      : r.importados + " archivos importados" + (r.yaEstaban ? ", " + r.yaEstaban + " ya estaban" : "")
        + (r.fallidos.length ? ", " + r.fallidos.length + " no se pudieron importar" : "") + ".";
  } catch (e) {
    resultado.mensaje = "Error: " + (e && e.message || e);
  }
  hechas = [...hechas, resultado].slice(-40);
  decir(orden.nombre + ": " + resultado.mensaje);
}

// Ejecuta algo sin que se cruce con otra tarea del panel.
async function conTurno(fn) {
  if (ocupado) return;
  ocupado = true;
  document.getElementById("ordenar").className = "boton quieto";
  const pulso = setInterval(() => publicarEstado(null).catch(() => {}), 3000);
  try { await fn(); } catch (e) { decir("Error: " + (e && e.message || e)); }
  clearInterval(pulso);
  ocupado = false;
  document.getElementById("ordenar").className = "boton";
}

function decir(t) {
  mensaje = t;
  document.getElementById("estado").textContent = t;
}

function pintarPendientes(ordenes) {
  const caja = document.getElementById("pendientes");
  const firma = ordenes.map(o => o.id).join();
  if (pintadas === firma) return;
  pintadas = firma;
  caja.innerHTML = "";
  for (const o of ordenes) {
    const d = document.createElement("div");
    d.className = "pendiente";
    const t = document.createElement("div");
    t.textContent = "Pendiente: " + o.nombre;
    const b = document.createElement("div");
    b.className = "boton";
    b.textContent = "Abrir y ordenar";
    b.addEventListener("click", () => conTurno(() => ejecutar(o)));
    d.appendChild(t);
    d.appendChild(b);
    caja.appendChild(d);
  }
}

async function ciclo() {
  try {
    if (!ocupado) {
      const activo = await ppro.Project.getActiveProject().catch(() => null);
      document.getElementById("proyecto").textContent = activo ? activo.name : "Ninguno";
      const listas = hechas.map(h => h.id);
      const ordenes = (await leerJson("ordenes.json", [])).filter(o => !listas.includes(o.id));
      const ahora = ordenes.find(o => Date.now() - o.fecha < RECIENTE
        || (activo && norm(activo.path) === norm(o.proyecto)));
      if (ahora) await conTurno(() => ejecutar(ahora));
      pintarPendientes(ordenes.filter(o => o !== ahora));
      await publicarEstado(ahora ? await ppro.Project.getActiveProject().catch(() => null) : activo);
      document.getElementById("punto").className = "si";
    }
  } catch (e) {
    document.getElementById("punto").className = "";
    if (!ocupado) decir("Abre el programa ProjectBox una vez para conectar. (" + (e && e.message || e) + ")");
  }
  setTimeout(ciclo, 2500);
}

document.addEventListener("DOMContentLoaded", async () => {
  document.getElementById("ordenar").addEventListener("click", () => conTurno(async () => {
    const project = await ppro.Project.getActiveProject();
    if (!project) throw new Error("No hay un proyecto abierto.");
    decir("Ordenando...");
    decir((await ordenarSueltos(project)) + " elementos ordenados en bins.");
  }));
  hechas = (await leerJson("estado.json", {})).hechas || [];
  ciclo();
});
