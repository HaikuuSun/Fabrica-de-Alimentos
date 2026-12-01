"""Lógica de la interfaz SIN dependencia de Gradio (se puede probar con unittest).

PanelController traduce acciones de la UI en llamadas a la fachada y devuelve
HTML / tablas / mensajes. app.py solo conecta estos métodos con los componentes.
"""
from __future__ import annotations

import functools
import html as _html
import threading
from typing import Dict, List, Optional

from .assets import clave_imagen, creditos_html, estilo_fondo  # noqa: F401  (creditos_html se reexporta)
from .models import Ingrediente, TransicionInvalida, ValidationError
from .patterns.adapter import (AdaptadorProveedorCSV, AdaptadorProveedorJSON,
                               ProveedorCSVExterno, ProveedorJSONExterno)
from .patterns.facade import FabricaFacade
from .patterns.strategy import CalculadoraProduccion

ERRORES = (ValidationError, TransicionInvalida)
ACCIONES = ("Iniciar producción", "Enviar a control de calidad", "Devolver a producción",
            "Finalizar", "Cancelar lote")
ETIQUETAS = {"planificado": "Planificado", "en_produccion": "En producción",
             "en_control_calidad": "Control de calidad", "finalizado": "Finalizado", "cancelado": "Cancelado"}
PASOS = (("planificado", "Planificado"), ("en_produccion", "En producción"),
         ("en_control_calidad", "Control de calidad"), ("finalizado", "Finalizado"))
COL_PRODUCTOS = ["Producto", "Categoría", "Rinde (base)", "Unidad de salida", "Merma", "Ingredientes"]
COL_LOTES = ["Lote", "Producto", "Cantidad", "Estrategia", "Estado", "Producido", "Creado"]
COL_HIST = ["Lote", "Estado anterior", "Estado nuevo", "Fecha"]
COL_INV = ["Insumo", "Disponible", "Unidad"]

EJEMPLO_JSON = ('{"proveedor": "AgroSur", "items": [\n'
                '  {"product": "Harina", "qty": 10, "unit": "kg", "price_per_unit": 3.2},\n'
                '  {"product": "Leche", "qty": 50, "unit": "l"}\n]}')
EJEMPLO_CSV = "ingrediente;cantidad_g;precio\nAvena;5000;4.1\nAzúcar;2500;2.0\nMantequilla;3000;9.5"


def esc(valor) -> str:
    return _html.escape(str(valor))


def _num(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".")


def _ok(mensaje: str) -> str:
    return f'<div class="fa-msg fa-ok">{esc(mensaje)}</div>'


def _err(mensaje: str) -> str:
    return f'<div class="fa-msg fa-err">{esc(mensaje)}</div>'


def parsear_ingredientes(texto: Optional[str]) -> List[Dict]:
    """Convierte líneas 'nombre:cantidad:unidad' (unidad opcional, por defecto g)."""
    resultado = []
    for linea in (texto or "").splitlines():
        linea = linea.strip()
        if not linea:
            continue
        partes = [p.strip() for p in linea.split(":")]
        if len(partes) not in (2, 3):
            raise ValidationError(f"Formato inválido en '{linea}'. Use nombre:cantidad:unidad.")
        try:
            cantidad = float(partes[1].replace(",", "."))
        except ValueError:
            raise ValidationError(f"Cantidad no numérica en '{linea}'.")
        resultado.append({"nombre": partes[0], "cantidad": cantidad,
                          "unidad": partes[2] if len(partes) == 3 else "g"})
    return resultado


def tabla_ingredientes_html(ingredientes, titulo: str = "") -> str:
    filas = "".join(f"<tr><td>{esc(i.nombre)}</td><td class='num'>{_num(i.cantidad)}</td>"
                    f"<td>{esc(i.unidad)}</td></tr>" for i in ingredientes)
    cab = f"<h4>{esc(titulo)}</h4>" if titulo else ""
    return (f'<div class="fa-card">{cab}<table class="fa-table"><thead><tr><th>Ingrediente</th>'
            f'<th>Cantidad</th><th>Unidad</th></tr></thead><tbody>{filas}</tbody></table></div>')


def _serializar(cls):
    """Un solo evento a la vez dentro del controlador (SQLite no es multihilo-concurrente)."""
    candado = threading.RLock()

    def envolver(fn):
        @functools.wraps(fn)
        def interno(*args, **kwargs):
            with candado:
                return fn(*args, **kwargs)
        return interno

    for nombre, fn in list(vars(cls).items()):
        if callable(fn) and not nombre.startswith("_"):
            setattr(cls, nombre, envolver(fn))
    return cls


@_serializar
class PanelController:
    def __init__(self, fachada: FabricaFacade) -> None:
        self.f = fachada

    # ---------- Encabezado / dashboard ----------
    def encabezado_html(self) -> str:
        fichas = "".join(f'<div class="fa-tile" style="{estilo_fondo(k, 500)}"></div>'
                         for k in ("galletas", "salsa", "yogur"))
        return ('<div class="fa-hero"><div class="fa-hero-text"><span class="fa-eyebrow">Planta de producción</span>'
                '<h1>Sistema de gestión y producción de alimentos</h1>'
                '<p>Planificación de lotes, cálculo de insumos y trazabilidad de estados.</p></div>'
                f'<div class="fa-collage">{fichas}</div></div>')

    def dashboard_html(self) -> str:
        est = self.f.estadisticas()
        por_estado = est["lotes_por_estado"]
        kpis = [("Lotes totales", est["total_lotes"]), ("Unidades producidas", est["unidades_producidas"]),
                ("Eficiencia", f'{est["eficiencia_pct"]} %'), ("Productos", len(self.f.listar_productos()))]
        tarjetas = "".join(f'<div class="fa-kpi"><span>{esc(k)}</span><b>{esc(v)}</b></div>' for k, v in kpis)
        chips = "".join(f'<span class="fa-chip"><i class="dot dt-{e}"></i>{esc(ETIQUETAS[e])} <b>{por_estado.get(e, 0)}</b></span>'
                        for e in ETIQUETAS)
        prod = est["produccion_por_producto"]
        mayor = max(prod.values()) if prod else 0
        barras = "".join(
            f'<div class="fa-bar-row"><span>{esc(n)}</span><div class="fa-bar"><div style="width:'
            f'{(100 * v / mayor) if mayor else 0:.0f}%"></div></div><b>{esc(v)}</b></div>'
            for n, v in prod.items()) or '<p class="fa-muted">Aún no hay producción finalizada.</p>'
        alertas = self.f.alertas.alertas[-5:][::-1]
        lista = "".join(f"<li>{esc(a)}</li>" for a in alertas) or '<li class="fa-muted">Sin alertas en esta sesión.</li>'
        return (f'<div class="fa-kpis">{tarjetas}</div><div class="fa-card"><h4>Lotes por estado</h4>{chips}</div>'
                f'<div class="fa-card"><h4>Producción por producto</h4>{barras}</div>'
                f'<div class="fa-card"><h4>Últimos lotes</h4>{self.lotes_html(5)}</div>'
                f'<div class="fa-card"><h4>Alertas recientes</h4><ul>{lista}</ul></div>')

    def ejecutar_demo(self) -> str:
        try:
            r = self.f.ejecutar_flujo_demo()
        except ERRORES as e:
            return _err(str(e))
        return _ok(f"Flujo de demostración completado: lote {r['codigo']} finalizado. "
                   f"Unidades producidas acumuladas: {r['estadisticas']['unidades_producidas']}.")

    # ---------- Productos ----------
    def nombres_productos(self) -> List[str]:
        return [p.nombre for p in self.f.listar_productos()]

    def galeria_html(self) -> str:
        tarjetas = ""
        for p in self.f.listar_productos():
            clave = clave_imagen(p.nombre)
            inicial = "" if clave else esc(p.nombre[:1].upper())
            tarjetas += (f'<div class="fa-pcard"><div class="fa-pimg" style="{estilo_fondo(clave, 600)}">{inicial}</div>'
                         f'<div class="fa-pbody"><b>{esc(p.nombre)}</b><span>{esc(p.categoria)}</span>'
                         f'<small>Rinde {esc(p.rendimiento_base)} {esc(p.unidad_salida)} · merma {p.merma_pct:g} %</small></div></div>')
        return f'<div class="fa-gallery">{tarjetas}</div>'

    def productos_tabla(self) -> List[List]:
        return [[p.nombre, p.categoria, p.rendimiento_base, p.unidad_salida, f"{p.merma_pct:g} %",
                 ", ".join(i.nombre for i in p.ingredientes)] for p in self.f.listar_productos()]

    def detalle_producto(self, nombre: Optional[str]) -> str:
        p = self.f.repo.obtener_producto(nombre) if nombre else None
        if p is None:
            return '<p class="fa-muted">Seleccione un producto.</p>'
        return tabla_ingredientes_html(p.ingredientes, f"Receta base: rinde {p.rendimiento_base} {p.unidad_salida}")

    def registrar_producto(self, nombre, categoria, rendimiento, unidad_salida, merma, ingredientes_texto) -> str:
        try:
            if rendimiento is None or float(rendimiento) != int(rendimiento):
                raise ValidationError("El rendimiento base debe ser un entero.")
            p = self.f.registrar_producto(
                (nombre or "").strip(), (categoria or "").strip(), int(rendimiento),
                ingredientes=parsear_ingredientes(ingredientes_texto),
                unidad_salida=(unidad_salida or "unidades").strip() or "unidades",
                merma_pct=float(merma or 0))
            return _ok(f"Producto '{p.nombre}' registrado.")
        except ERRORES as e:
            return _err(str(e))

    def clonar_producto(self, base, nuevo_nombre, rendimiento, merma, ingredientes_texto) -> str:
        try:
            if not base:
                raise ValidationError("Seleccione el producto base.")
            cambios = {}
            if rendimiento is not None:
                if float(rendimiento) != int(rendimiento):
                    raise ValidationError("El rendimiento base debe ser un entero.")
                cambios["rendimiento_base"] = int(rendimiento)
            if merma is not None:
                cambios["merma_pct"] = float(merma)
            ings = parsear_ingredientes(ingredientes_texto)
            if ings:
                cambios["ingredientes"] = [Ingrediente(i["nombre"], i["cantidad"], i["unidad"]) for i in ings]
            clon = self.f.clonar_producto(base, (nuevo_nombre or "").strip(), **cambios)
            return _ok(f"'{clon.nombre}' creado como clon de '{base}'. El original no cambió.")
        except ERRORES as e:
            return _err(str(e))

    # ---------- Producción ----------
    def estrategias_html(self) -> str:
        items = "".join(f"<li><b>{esc(n)}</b>: {esc(d)}</li>" for n, d in self.f.estrategias_disponibles().items())
        return f'<div class="fa-card"><h4>Estrategias de cálculo</h4><ul>{items}</ul></div>'

    def preview(self, producto, cantidad, estrategia) -> str:
        try:
            p = self.f.repo.obtener_producto(producto) if producto else None
            if p is None:
                raise ValidationError("Seleccione un producto.")
            ings = CalculadoraProduccion.por_nombre(estrategia).calcular(p, cantidad)
            return tabla_ingredientes_html(ings, f"Vista previa: {cantidad} × {p.nombre} ({estrategia})")
        except ERRORES as e:
            return _err(str(e))

    def crear_lote(self, producto, cantidad, estrategia):
        try:
            lote = self.f.crear_lote(producto, cantidad, estrategia)
        except ERRORES as e:
            return _err(str(e)), ""
        faltantes = self.f.stock_faltante(lote.codigo)
        aviso = ""
        if faltantes:
            nombres = ", ".join(x["ingrediente"] for x in faltantes)
            aviso = f'<div class="fa-msg fa-warn">Stock insuficiente (informativo): {esc(nombres)}</div>'
        return (_ok(f"Lote {lote.codigo} creado en estado 'planificado'.") + aviso,
                tabla_ingredientes_html(lote.ingredientes_requeridos, f"Ingredientes del lote {lote.codigo}"))

    def codigos_lotes(self) -> List[str]:
        return [l["codigo"] for l in self.f.listar_lotes()]

    def aplicar_accion(self, codigo, accion, producida=None, observaciones="") -> str:
        try:
            if not codigo:
                raise ValidationError("Seleccione un lote.")
            if accion in ("Iniciar producción", "Devolver a producción"):
                self.f.iniciar_produccion(codigo)
            elif accion == "Enviar a control de calidad":
                self.f.enviar_a_control_calidad(codigo)
            elif accion == "Finalizar":
                if producida is None:
                    raise ValidationError("Indique la cantidad realmente producida.")
                self.f.finalizar_produccion(codigo, producida, observaciones or "")
            elif accion == "Cancelar lote":
                self.f.cancelar_lote(codigo)
            else:
                raise ValidationError("Acción desconocida.")
            return _ok(f"Acción '{accion}' aplicada al lote {codigo}.")
        except ERRORES as e:
            return _err(str(e))

    def lotes_tabla(self) -> List[List]:
        return [[l["codigo"], l["producto"], l["cantidad"], l["estrategia"], ETIQUETAS.get(l["estado"], l["estado"]),
                 "—" if l["cantidad_producida"] is None else l["cantidad_producida"], l["creado_en"]]
                for l in self.f.listar_lotes()]

    def lotes_html(self, limite: Optional[int] = None) -> str:
        lotes = self.f.listar_lotes()[:limite] if limite else self.f.listar_lotes()
        if not lotes:
            return '<p class="fa-muted">Aún no hay lotes. Cree uno en la pestaña Producción.</p>'
        filas = "".join(
            f'<tr><td><b>{esc(l["codigo"])}</b></td><td>{esc(l["producto"])}</td><td class="num">{esc(l["cantidad"])}</td>'
            f'<td>{esc(l["estrategia"])}</td><td><span class="fa-badge st-{esc(l["estado"])}">{esc(ETIQUETAS.get(l["estado"], l["estado"]))}</span></td>'
            f'<td class="num">{"—" if l["cantidad_producida"] is None else esc(l["cantidad_producida"])}</td></tr>' for l in lotes)
        return ('<table class="fa-table"><thead><tr><th>Lote</th><th>Producto</th><th>Cantidad</th><th>Estrategia</th>'
                f'<th>Estado</th><th>Producido</th></tr></thead><tbody>{filas}</tbody></table>')

    def stepper_html(self, codigo: Optional[str]) -> str:
        lote = self.f.repo.obtener_lote(codigo) if codigo else None
        if lote is None:
            return '<p class="fa-muted">Seleccione un lote para ver su progreso.</p>'
        if lote.estado.value == "cancelado":
            return _err(f"El lote {codigo} fue cancelado.")
        idx = [p[0] for p in PASOS].index(lote.estado.value)
        pasos = "".join(
            f'<div class="fa-step {"done" if i < idx else "active" if i == idx else ""}">'
            f'<div class="fa-dot">{i + 1}</div><span>{nombre}</span></div>' for i, (_, nombre) in enumerate(PASOS))
        return (f'<div class="fa-card"><h4>Progreso del lote {esc(codigo)} · {esc(lote.producto.nombre)}</h4>'
                f'<div class="fa-stepper">{pasos}</div></div>')

    def historial_tabla(self, codigo: Optional[str] = None) -> List[List]:
        return [[h["codigo"], h["estado_anterior"] or "—", h["estado_nuevo"], h["fecha"]]
                for h in self.f.historial(codigo or None)][::-1]

    def notificaciones_texto(self) -> str:
        return "\n".join(self.f.notificaciones()[-30:][::-1])

    def refrescar(self):
        return self.dashboard_html(), self.lotes_html(), self.historial_tabla(), self.notificaciones_texto()

    # ---------- Proveedores ----------
    def importar_proveedor(self, formato, texto) -> str:
        try:
            if not (texto or "").strip():
                raise ValidationError("Pegue el contenido del proveedor.")
            if formato == "JSON":
                adaptador = AdaptadorProveedorJSON(ProveedorJSONExterno(texto))
            elif formato == "CSV":
                adaptador = AdaptadorProveedorCSV(ProveedorCSVExterno(texto))
            else:
                raise ValidationError("Formato de proveedor desconocido.")
            n = self.f.importar_insumos(adaptador)
            return _ok(f"{n} insumos importados y normalizados a g/ml.")
        except ERRORES as e:
            return _err(str(e))

    def inventario_tabla(self) -> List[List]:
        return [[n, round(d["cantidad"], 2), d["unidad"]] for n, d in self.f.repo.inventario().items()]

    def creditos_html(self) -> str:
        return creditos_html()


CSS = """
:root {color-scheme: light}
.gradio-container {background:#F3F4F6 !important; max-width:1120px !important; margin:auto;
  font-family:Inter,'Segoe UI',system-ui,sans-serif !important}
/* Encabezado */
.fa-hero {display:grid; grid-template-columns:1.25fr 1fr; gap:24px; align-items:stretch; border-radius:14px;
  overflow:hidden; background:linear-gradient(120deg,#16202C,#243447); color:#fff; margin-bottom:14px}
.fa-hero-text {padding:32px 34px}
.fa-eyebrow {display:inline-block; font-size:.72rem; letter-spacing:.14em; text-transform:uppercase; color:#E3A857; font-weight:700}
.fa-hero h1 {margin:8px 0 8px; font-size:1.65rem; line-height:1.25; font-weight:700; color:#fff}
.fa-hero p {margin:0; color:#C5CEDA; font-size:.95rem}
.fa-collage {display:grid; grid-template-columns:1fr 1fr; grid-template-rows:1fr 1fr; gap:3px; min-height:170px}
.fa-tile {background-size:cover; background-position:center}
.fa-tile:first-child {grid-row:span 2}
@media (max-width:760px) {.fa-hero {grid-template-columns:1fr} .fa-collage {min-height:120px}}
/* Tarjetas */
.fa-kpis {display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin-bottom:12px}
.fa-kpi {background:#fff; border:1px solid #E5E7EB; border-top:3px solid #B4532A; border-radius:10px; padding:14px 16px; color:#16202C}
.fa-kpi span {display:block; font-size:.76rem; text-transform:uppercase; letter-spacing:.06em; color:#6B7280}
.fa-kpi b {font-size:1.6rem; font-weight:700}
.fa-card {background:#fff; border:1px solid #E5E7EB; border-radius:10px; padding:16px 20px; margin-bottom:12px; color:#16202C}
.fa-card h4 {margin:0 0 10px; color:#16202C; font-size:.95rem; font-weight:700}
.fa-chip {display:inline-flex; align-items:center; background:#F3F4F6; border-radius:999px; padding:5px 12px; margin:3px 8px 3px 0; font-size:.85rem; color:#16202C}
.fa-chip b {margin-left:6px}
.dot {display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:7px}
.dt-planificado {background:#D9A21B} .dt-en_produccion {background:#2F6DB5} .dt-en_control_calidad {background:#D9782B}
.dt-finalizado {background:#2E8B57} .dt-cancelado {background:#B3372B}
.fa-bar-row {display:grid; grid-template-columns:170px 1fr 60px; gap:10px; align-items:center; margin:7px 0; color:#16202C; font-size:.9rem}
.fa-bar {background:#E5E7EB; border-radius:6px; height:10px} .fa-bar div {height:10px; border-radius:6px; background:#B4532A}
.fa-table {width:100%; border-collapse:collapse; color:#16202C} .fa-table th {text-align:left; color:#6B7280; font-size:.74rem;
  text-transform:uppercase; letter-spacing:.05em}
.fa-table td, .fa-table th {padding:8px 10px; border-bottom:1px solid #EEF0F3} .fa-table .num {text-align:right}
.fa-muted {color:#6B7280}
/* Mensajes */
.fa-msg {padding:11px 14px; border-radius:8px; margin:8px 0; border-left:4px solid; font-size:.92rem}
.fa-ok {background:#EAF6EF; color:#1D5C3A; border-color:#2E8B57} .fa-err {background:#FBECEA; color:#8A2A20; border-color:#B3372B}
.fa-warn {background:#FFF6E0; color:#7A5600; border-color:#D9A21B}
/* Insignias y progreso */
.fa-badge {display:inline-block; padding:3px 10px; border-radius:999px; font-size:.78rem; font-weight:600}
.st-planificado {background:#FFF1C9; color:#7A5600} .st-en_produccion {background:#DCEAFA; color:#1D4F86}
.st-en_control_calidad {background:#FDE6D2; color:#8A4413} .st-finalizado {background:#DDF1E5; color:#1D5C3A}
.st-cancelado {background:#FBE0DC; color:#8A2A20}
.fa-stepper {display:flex; justify-content:space-between; position:relative; margin:16px 4px 4px}
.fa-stepper::before {content:""; position:absolute; top:19px; left:12%; right:12%; height:2px; background:#D1D5DB}
.fa-step {position:relative; text-align:center; flex:1; font-size:.82rem; color:#6B7280}
.fa-dot {width:38px; height:38px; line-height:38px; border-radius:50%; background:#fff; border:2px solid #D1D5DB;
  margin:0 auto 7px; font-weight:700; position:relative; z-index:1}
.fa-step.done .fa-dot {background:#2E8B57; border-color:#2E8B57; color:#fff} .fa-step.done {color:#1D5C3A}
.fa-step.active .fa-dot {background:#B4532A; border-color:#B4532A; color:#fff} .fa-step.active {color:#16202C; font-weight:700}
/* Galería de productos */
.fa-gallery {display:grid; grid-template-columns:repeat(auto-fill,minmax(220px,1fr)); gap:14px; margin-bottom:14px}
.fa-pcard {background:#fff; border:1px solid #E5E7EB; border-radius:10px; overflow:hidden}
.fa-pimg {height:140px; background-size:cover; background-position:center; display:flex; align-items:center;
  justify-content:center; color:#fff; font-size:2.4rem; font-weight:700}
.fa-pbody {padding:12px 14px; display:flex; flex-direction:column; gap:2px; color:#16202C}
.fa-pbody span {color:#B4532A; font-size:.78rem; text-transform:uppercase; letter-spacing:.06em}
.fa-pbody small {color:#6B7280}
.fa-section {font-size:.95rem; font-weight:700; color:#16202C; margin:18px 0 6px; padding-bottom:6px; border-bottom:2px solid #B4532A; display:inline-block}
.fa-credits {text-align:center; color:#6B7280; font-size:.78rem; margin:18px 0 6px} .fa-credits a {color:#6B7280}
button.primary, .primary {background:#16202C !important; color:#fff !important; border:none !important; font-weight:600 !important}
button.primary:hover {background:#B4532A !important}
"""
