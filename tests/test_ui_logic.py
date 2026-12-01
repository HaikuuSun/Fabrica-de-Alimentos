import re
import threading
import unittest
from pathlib import Path
from fabrica import FabricaFacade
from fabrica.ui_logic import (EJEMPLO_CSV, EJEMPLO_JSON, PanelController, parsear_ingredientes)
from fabrica.models import ValidationError


class TestParseo(unittest.TestCase):
    def test_parseo_correcto(self):
        r = parsear_ingredientes("harina:500:g\nleche:1,5:ml\nsal:20")
        self.assertEqual(r[1], {"nombre": "leche", "cantidad": 1.5, "unidad": "ml"})
        self.assertEqual(r[2]["unidad"], "g")

    def test_parseo_vacio(self):
        self.assertEqual(parsear_ingredientes(""), [])
        self.assertEqual(parsear_ingredientes(None), [])

    def test_parseo_invalido(self):
        for t in ("harina", "a:b:g", "a:1:g:x"):
            with self.assertRaises(ValidationError):
                parsear_ingredientes(t)


class TestControlador(unittest.TestCase):
    def setUp(self):
        self.c = PanelController(FabricaFacade(":memory:"))

    def test_tablas_iniciales(self):
        self.assertEqual(len(self.c.productos_tabla()), 3)
        self.assertEqual(self.c.lotes_tabla(), [])
        self.assertIn("Lotes totales", self.c.dashboard_html())

    def test_registrar_y_clonar(self):
        m = self.c.registrar_producto("Pan", "panadería", 10, "panes", 1, "harina:500:g\nagua:300:ml")
        self.assertIn("fa-ok", m)
        m = self.c.clonar_producto("Pan", "Pan integral", None, 2, "harina integral:500:g")
        self.assertIn("fa-ok", m)
        self.assertEqual(len(self.c.productos_tabla()), 5)
        self.assertIn("harina integral", self.c.detalle_producto("Pan integral"))
        self.assertIn("agua", self.c.detalle_producto("Pan"))        # el original no cambió

    def test_errores_se_muestran_como_html(self):
        self.assertIn("fa-err", self.c.registrar_producto("", "x", 5, "u", 0, "a:1:g"))
        self.assertIn("fa-err", self.c.registrar_producto("P", "x", 2.5, "u", 0, "a:1:g"))
        self.assertIn("fa-err", self.c.clonar_producto(None, "x", None, None, ""))
        self.assertIn("fa-err", self.c.preview("Yogur natural", 0, "proporcional"))
        self.assertIn("fa-err", self.c.preview(None, 5, "proporcional"))
        msg, ings = self.c.crear_lote("Yogur natural", None, "proporcional")
        self.assertIn("fa-err", msg)
        self.assertEqual(ings, "")

    def test_escapa_html(self):
        malo = "<script>alert(1)</script>"
        self.c.registrar_producto(malo, "c", 5, "u", 0, "a:1:g")
        vista = self.c.preview(malo, 5, "proporcional")
        self.assertNotIn("<script>", vista)
        self.assertIn("&lt;script&gt;", vista)
        self.c.crear_lote(malo, 5, "proporcional")
        for acc, prod in (("Iniciar producción", None), ("Enviar a control de calidad", None), ("Finalizar", 5)):
            self.c.aplicar_accion("L-0001", acc, prod)
        self.assertNotIn("<script>", self.c.dashboard_html())
        self.assertIn("&lt;script&gt;", self.c.dashboard_html())

    def test_flujo_de_lote_por_la_ui(self):
        msg, ings = self.c.crear_lote("Galletas de avena", 48, "merma")
        self.assertIn("L-0001", msg)
        self.assertIn("Stock insuficiente", msg)
        self.assertIn("412", ings)
        self.assertIn("fa-err", self.c.aplicar_accion("L-0001", "Finalizar", 10))       # transición inválida
        for acc in ("Iniciar producción", "Enviar a control de calidad"):
            self.assertIn("fa-ok", self.c.aplicar_accion("L-0001", acc))
        self.assertIn("fa-err", self.c.aplicar_accion("L-0001", "Finalizar", None))
        self.assertIn("fa-ok", self.c.aplicar_accion("L-0001", "Finalizar", 46, "ok"))
        self.assertEqual(self.c.lotes_tabla()[0][4], "Finalizado")
        self.assertEqual(len(self.c.historial_tabla("L-0001")), 4)
        self.assertEqual(len(self.c.notificaciones_texto().splitlines()), 3)
        self.assertIn("95.8", self.c.dashboard_html())
        self.assertIn("fa-err", self.c.aplicar_accion(None, "Cancelar lote"))

    def test_importar_proveedores_desde_ui(self):
        self.assertIn("fa-ok", self.c.importar_proveedor("JSON", EJEMPLO_JSON))
        self.assertIn("fa-ok", self.c.importar_proveedor("CSV", EJEMPLO_CSV))
        self.assertEqual({r[0] for r in self.c.inventario_tabla()}, {"harina", "leche", "avena", "azúcar", "mantequilla"})
        self.assertIn("fa-err", self.c.importar_proveedor("JSON", "no es json"))
        self.assertIn("fa-err", self.c.importar_proveedor("JSON", ""))
        self.assertIn("fa-err", self.c.importar_proveedor("XML", "<a/>"))

    def test_demo_boton(self):
        self.assertIn("fa-ok", self.c.ejecutar_demo())
        self.assertEqual(len(self.c.lotes_tabla()), 1)

    def test_funciona_desde_otro_hilo(self):
        """Regresión: Gradio atiende cada evento en un hilo distinto al que creó la conexión SQLite."""
        resultados = {}

        def trabajo():
            try:
                resultados["msg"] = self.c.ejecutar_demo()
                resultados["refresco"] = self.c.refrescar()
            except Exception as e:                      # pragma: no cover
                resultados["error"] = repr(e)

        hilo = threading.Thread(target=trabajo)
        hilo.start(); hilo.join()
        self.assertNotIn("error", resultados)
        self.assertIn("fa-ok", resultados["msg"])

    def test_demo_repetida_y_con_producto_borrado(self):
        self.assertIn("fa-ok", self.c.ejecutar_demo())
        self.assertIn("fa-ok", self.c.ejecutar_demo())
        self.assertEqual(len(self.c.lotes_tabla()), 2)

    def test_stepper_y_tabla_html(self):
        self.assertIn("Seleccione", self.c.stepper_html(None))
        self.assertIn("Aún no hay lotes", self.c.lotes_html())
        self.c.crear_lote("Yogur natural", 20, "proporcional")
        self.assertIn("fa-step active", self.c.stepper_html("L-0001"))
        self.assertIn("st-planificado", self.c.lotes_html())
        self.c.aplicar_accion("L-0001", "Cancelar lote")
        self.assertIn("cancelado", self.c.stepper_html("L-0001"))
        self.assertIn("Seleccione", self.c.stepper_html("L-9999"))

    def test_galeria_con_fotos_y_respaldo(self):
        self.c.clonar_producto("Galletas de avena", "Galletas integrales", None, None, "")
        self.c.registrar_producto("Pan de molde", "panadería", 10, "panes", 1, "harina:500:g")
        g = self.c.galeria_html()
        self.assertEqual(g.count("images.unsplash.com"), 4)       # 3 originales + el clon hereda la foto
        self.assertIn("linear-gradient", g)                       # respaldo si la imagen no carga
        self.assertIn(">P<", g)                                   # el producto sin foto muestra su inicial

    def test_encabezado_y_creditos(self):
        self.assertEqual(self.c.encabezado_html().count("images.unsplash.com"), 3)
        cred = self.c.creditos_html()
        for autor in ("Jade Wulfraat", "Geo Darwin", "Hannah Busing"):
            self.assertIn(autor, cred)

    def test_clave_imagen(self):
        from fabrica.assets import clave_imagen
        self.assertEqual(clave_imagen("Galletas light"), "galletas")
        self.assertEqual(clave_imagen("Salsa de tomate"), "salsa")
        self.assertEqual(clave_imagen("Yogur natural"), "yogur")
        self.assertIsNone(clave_imagen("Pan"))


EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u25A0-\u25FF\u2300-\u23FF\uFE0F]")


class TestSinEmojis(unittest.TestCase):
    def test_codigo_y_documentos_sin_emojis(self):
        raiz = Path(__file__).resolve().parent.parent
        archivos = list(raiz.rglob("*.py")) + [raiz / "README.md", raiz / "Fabrica_Alimentos_Colab.ipynb"]
        for ruta in archivos:
            with self.subTest(archivo=ruta.name):
                self.assertIsNone(EMOJI.search(ruta.read_text(encoding="utf-8")), f"Emoji en {ruta.name}")

    def test_salida_renderizada_sin_emojis(self):
        c = PanelController(FabricaFacade(":memory:"))
        c.crear_lote("Galletas de avena", 48, "merma")
        c.ejecutar_demo()
        c.aplicar_accion("L-0001", "Cancelar lote")
        c.aplicar_accion("L-0001", "Finalizar", 1)
        textos = [c.encabezado_html(), c.dashboard_html(), c.galeria_html(), c.lotes_html(), c.stepper_html("L-0001"),
                  c.stepper_html("L-0002"), c.estrategias_html(), c.creditos_html(), c.notificaciones_texto(),
                  str(c.lotes_tabla()), str(c.historial_tabla())]
        for t in textos:
            self.assertIsNone(EMOJI.search(t))


if __name__ == "__main__":
    unittest.main()
