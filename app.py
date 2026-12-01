"""Interfaz Gradio. Ejecutar:  python app.py   (o desde el notebook de Colab)."""
import gradio as gr

from fabrica import FabricaFacade
from fabrica.ui_logic import (ACCIONES, COL_HIST, COL_INV, COL_PRODUCTOS, CSS, EJEMPLO_CSV, EJEMPLO_JSON,
                              PanelController)


def _dd(opciones, valor=None):
    return gr.update(choices=opciones, value=valor)


def build_app(fachada=None, ruta_db="fabrica.db"):
    c = PanelController(fachada or FabricaFacade(ruta_db))
    productos = c.nombres_productos()
    estrategias = list(c.f.estrategias_disponibles())
    primero = productos[0] if productos else None
    tema = gr.themes.Soft(primary_hue="orange", secondary_hue="slate", neutral_hue="slate",
                          font=[gr.themes.GoogleFont("Inter"), "ui-sans-serif", "system-ui", "sans-serif"])

    with gr.Blocks(css=CSS, theme=tema, title="Gestión de producción de alimentos") as demo:
        gr.HTML(c.encabezado_html())
        with gr.Tabs():
            # ---------------- Panel de control ----------------
            with gr.Tab("Panel de control"):
                dash = gr.HTML(c.dashboard_html())
                with gr.Row():
                    btn_demo = gr.Button("Ejecutar flujo de demostración", variant="primary")
                    btn_ref = gr.Button("Actualizar datos")
                msg_demo = gr.HTML()

            # ---------------- Productos ----------------
            with gr.Tab("Productos"):
                galeria = gr.HTML(c.galeria_html())
                tabla_prod = gr.Dataframe(value=c.productos_tabla(), headers=COL_PRODUCTOS, interactive=False, wrap=True)
                dd_detalle = gr.Dropdown(choices=productos, value=primero, label="Ver receta de")
                html_detalle = gr.HTML(c.detalle_producto(primero))
                with gr.Accordion("Registrar nuevo producto", open=False):
                    r_nombre = gr.Textbox(label="Nombre")
                    with gr.Row():
                        r_cat = gr.Textbox(label="Categoría")
                        r_rend = gr.Number(label="Rendimiento base (unidades por receta)", precision=0)
                        r_unidad = gr.Textbox(label="Unidad de salida", value="unidades")
                        r_merma = gr.Number(label="Merma (%)", value=0)
                    r_ings = gr.Textbox(label="Ingredientes (uno por línea: nombre:cantidad:unidad)", lines=5,
                                        placeholder="harina:500:g\nleche:200:ml\nhuevo:2:unidad")
                    btn_reg = gr.Button("Guardar producto", variant="primary")
                    msg_reg = gr.HTML()
                with gr.Accordion("Clonar y personalizar producto (Prototype)", open=False):
                    with gr.Row():
                        c_base = gr.Dropdown(choices=productos, label="Producto base")
                        c_nuevo = gr.Textbox(label="Nombre del clon")
                    with gr.Row():
                        c_rend = gr.Number(label="Nuevo rendimiento (opcional)", value=None, precision=0)
                        c_merma = gr.Number(label="Nueva merma % (opcional)", value=None)
                    c_ings = gr.Textbox(label="Reemplazar ingredientes (opcional, nombre:cantidad:unidad)", lines=4)
                    btn_clon = gr.Button("Clonar producto", variant="primary")
                    msg_clon = gr.HTML()

            # ---------------- Producción ----------------
            with gr.Tab("Producción"):
                gr.HTML(c.estrategias_html())
                with gr.Row():
                    p_prod = gr.Dropdown(choices=productos, value=primero, label="Producto")
                    p_cant = gr.Number(label="Cantidad a fabricar", value=48, precision=0)
                    p_estr = gr.Radio(choices=estrategias, value=estrategias[0], label="Estrategia de cálculo")
                with gr.Row():
                    btn_prev = gr.Button("Calcular vista previa")
                    btn_lote = gr.Button("Crear lote", variant="primary")
                msg_lote = gr.HTML()
                html_ings = gr.HTML()
                gr.HTML('<div class="fa-section">Gestión del estado de un lote</div>')
                with gr.Row():
                    g_lote = gr.Dropdown(choices=c.codigos_lotes(), label="Lote")
                    g_acc = gr.Radio(choices=list(ACCIONES), value=ACCIONES[0], label="Acción")
                with gr.Row():
                    g_prod = gr.Number(label="Cantidad producida (solo al finalizar)", value=None, precision=0)
                    g_obs = gr.Textbox(label="Observaciones")
                btn_acc = gr.Button("Aplicar acción", variant="primary")
                msg_acc = gr.HTML()
                stepper = gr.HTML(c.stepper_html(None))
                notif = gr.Textbox(label="Notificaciones del sistema (Observer)", lines=6, interactive=False,
                                   value=c.notificaciones_texto())
                gr.HTML('<div class="fa-section">Lotes registrados</div>')
                tabla_lotes = gr.HTML(c.lotes_html())

            # ---------------- Proveedores ----------------
            with gr.Tab("Proveedores"):
                gr.Markdown("Cada proveedor envía un formato distinto; el **Adapter** los convierte al formato interno (g / ml).")
                v_fmt = gr.Radio(choices=["JSON", "CSV"], value="JSON", label="Formato del proveedor")
                v_txt = gr.Textbox(label="Contenido recibido", lines=8, value=EJEMPLO_JSON)
                btn_imp = gr.Button("Importar insumos", variant="primary")
                msg_imp = gr.HTML()
                tabla_inv = gr.Dataframe(value=c.inventario_tabla(), headers=COL_INV, interactive=False)

            # ---------------- Historial ----------------
            with gr.Tab("Historial"):
                h_lote = gr.Dropdown(choices=c.codigos_lotes(), label="Filtrar por lote (vacío = todos)")
                btn_hist = gr.Button("Consultar")
                tabla_hist = gr.Dataframe(value=c.historial_tabla(), headers=COL_HIST, interactive=False, wrap=True)

        gr.HTML(c.creditos_html())

        # ---------------- Conexiones ----------------
        refrescos = [dash, tabla_lotes, tabla_hist, notif]

        def listas_lotes():
            codigos = c.codigos_lotes()          # el más nuevo primero
            return _dd(codigos, codigos[0] if codigos else None), _dd(codigos)

        def listas_prod():
            nombres = c.nombres_productos()
            return _dd(nombres), _dd(nombres), _dd(nombres)

        btn_ref.click(c.refrescar, outputs=refrescos)
        btn_demo.click(c.ejecutar_demo, outputs=msg_demo).then(c.refrescar, outputs=refrescos) \
            .then(listas_lotes, outputs=[g_lote, h_lote])

        btn_reg.click(c.registrar_producto, inputs=[r_nombre, r_cat, r_rend, r_unidad, r_merma, r_ings], outputs=msg_reg) \
            .then(c.productos_tabla, outputs=tabla_prod).then(c.galeria_html, outputs=galeria) \
            .then(listas_prod, outputs=[dd_detalle, c_base, p_prod])
        btn_clon.click(c.clonar_producto, inputs=[c_base, c_nuevo, c_rend, c_merma, c_ings], outputs=msg_clon) \
            .then(c.productos_tabla, outputs=tabla_prod).then(c.galeria_html, outputs=galeria) \
            .then(listas_prod, outputs=[dd_detalle, c_base, p_prod])
        dd_detalle.change(c.detalle_producto, inputs=dd_detalle, outputs=html_detalle)

        btn_prev.click(c.preview, inputs=[p_prod, p_cant, p_estr], outputs=html_ings)
        btn_lote.click(c.crear_lote, inputs=[p_prod, p_cant, p_estr], outputs=[msg_lote, html_ings]) \
            .then(c.refrescar, outputs=refrescos).then(listas_lotes, outputs=[g_lote, h_lote])
        btn_acc.click(c.aplicar_accion, inputs=[g_lote, g_acc, g_prod, g_obs], outputs=msg_acc) \
            .then(c.refrescar, outputs=refrescos).then(c.stepper_html, inputs=g_lote, outputs=stepper)
        g_lote.change(c.stepper_html, inputs=g_lote, outputs=stepper)

        btn_imp.click(c.importar_proveedor, inputs=[v_fmt, v_txt], outputs=msg_imp) \
            .then(c.inventario_tabla, outputs=tabla_inv)
        v_fmt.change(lambda f: EJEMPLO_JSON if f == "JSON" else EJEMPLO_CSV, inputs=v_fmt, outputs=v_txt)

        btn_hist.click(c.historial_tabla, inputs=h_lote, outputs=tabla_hist)
    return demo


if __name__ == "__main__":
    build_app().launch()
