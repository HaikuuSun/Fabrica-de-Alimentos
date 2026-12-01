import json
import unittest
from fabrica import FabricaFacade
from fabrica.models import TransicionInvalida, ValidationError
from fabrica.patterns.adapter import (AdaptadorProveedorCSV, AdaptadorProveedorJSON, ProveedorCSVExterno,
                                      ProveedorInsumos, ProveedorJSONExterno)

JSON_OK = json.dumps({"proveedor": "AgroSur", "items": [
    {"product": "Harina", "qty": 10, "unit": "kg", "price_per_unit": 3.2},
    {"product": "Leche", "qty": 50, "unit": "l"}]})
CSV_OK = "ingrediente;cantidad_g;precio\nAvena;5000;4.1\nAzúcar;2500;2.0\n"


class TestAdapter(unittest.TestCase):
    def test_json_se_normaliza(self):
        a = AdaptadorProveedorJSON(ProveedorJSONExterno(JSON_OK))
        self.assertIsInstance(a, ProveedorInsumos)
        h, l = a.obtener_insumos()
        self.assertEqual((h.nombre, h.cantidad, h.unidad), ("harina", 10000.0, "g"))
        self.assertEqual((l.cantidad, l.unidad), (50000.0, "ml"))

    def test_csv_se_normaliza(self):
        ins = AdaptadorProveedorCSV(ProveedorCSVExterno(CSV_OK)).obtener_insumos()
        self.assertEqual([i.nombre for i in ins], ["avena", "azúcar"])
        self.assertEqual(ins[0].cantidad, 5000.0)

    def test_formatos_distintos_mismo_resultado_interno(self):
        j = AdaptadorProveedorJSON(ProveedorJSONExterno(json.dumps(
            {"items": [{"product": "avena", "qty": 5, "unit": "kg"}]}))).obtener_insumos()[0]
        c = AdaptadorProveedorCSV(ProveedorCSVExterno("ingrediente;cantidad_g\navena;5000")).obtener_insumos()[0]
        self.assertEqual((j.nombre, j.cantidad, j.unidad), (c.nombre, c.cantidad, c.unidad))

    def test_entradas_invalidas(self):
        with self.assertRaises(ValidationError):
            AdaptadorProveedorJSON(ProveedorJSONExterno("{no es json")).obtener_insumos()
        with self.assertRaises(ValidationError):
            AdaptadorProveedorJSON(ProveedorJSONExterno('{"otro": []}')).obtener_insumos()
        with self.assertRaises(ValidationError):
            AdaptadorProveedorJSON(ProveedorJSONExterno(
                '{"items":[{"product":"x","qty":1,"unit":"toneladas"}]}')).obtener_insumos()
        with self.assertRaises(ValidationError):
            AdaptadorProveedorCSV(ProveedorCSVExterno("nombre;cant\nx;1")).obtener_insumos()


class TestFacade(unittest.TestCase):
    def setUp(self):
        self.f = FabricaFacade(":memory:")

    def test_productos_iniciales(self):
        self.assertEqual({p.nombre for p in self.f.listar_productos()},
                         {"Galletas de avena", "Salsa de tomate", "Yogur natural"})

    def test_flujo_completo(self):
        r = self.f.ejecutar_flujo_demo("Salsa de tomate", 20, "tandas")
        self.assertEqual(len(r["historial"]), 4)
        self.assertEqual(len(r["notificaciones"]), 3)
        self.assertEqual(r["estadisticas"]["lotes_por_estado"], {"finalizado": 1})
        self.assertEqual(r["estadisticas"]["unidades_producidas"], 19)

    def test_registrar_y_clonar_producto(self):
        self.f.registrar_producto("Mermelada", "conservas", 12, [{"nombre": "fresa", "cantidad": 1500}], "frascos")
        clon = self.f.clonar_producto("Galletas de avena", "Galletas light", merma_pct=1)
        self.assertIsNotNone(clon.id)
        orig = self.f.repo.obtener_producto("Galletas de avena")
        self.assertEqual(orig.merma_pct, 3.0)
        self.assertEqual(len(self.f.listar_productos()), 5)

    def test_producto_duplicado_rechazado(self):
        with self.assertRaises(ValidationError):
            self.f.clonar_producto("Galletas de avena", "Yogur natural")

    def test_crear_lote_persiste_y_se_consulta(self):
        lote = self.f.crear_lote("Yogur natural", 40, "proporcional")
        self.assertEqual(lote.codigo, "L-0001")
        fila = self.f.listar_lotes()[0]
        self.assertEqual((fila["producto"], fila["cantidad"], fila["estado"]), ("Yogur natural", 40, "planificado"))
        self.assertEqual(self.f.obtener_lote("L-0001").ingredientes_requeridos[0].cantidad, 8000.0)

    def test_validaciones_negativas(self):
        for args in (("Inexistente", 10), ("Yogur natural", 0), ("Yogur natural", -4), ("Yogur natural", "x")):
            with self.assertRaises(ValidationError):
                self.f.crear_lote(*args)
        with self.assertRaises(ValidationError):
            self.f.crear_lote("Yogur natural", 10, "inventada")
        with self.assertRaises(ValidationError):
            self.f.obtener_lote("L-9999")
        with self.assertRaises(ValidationError):
            self.f.cambiar_estado("L-9999", "finalizado")

    def test_estados_invalidos(self):
        lote = self.f.crear_lote("Yogur natural", 20)
        with self.assertRaises(TransicionInvalida):
            self.f.finalizar_produccion(lote.codigo, 10)       # no pasó por control de calidad
        with self.assertRaises(ValidationError):
            self.f.cambiar_estado(lote.codigo, "volando")
        self.f.cancelar_lote(lote.codigo)
        with self.assertRaises(TransicionInvalida):
            self.f.iniciar_produccion(lote.codigo)

    def test_cantidad_producida_invalida(self):
        lote = self.f.crear_lote("Yogur natural", 20)
        self.f.iniciar_produccion(lote.codigo)
        self.f.enviar_a_control_calidad(lote.codigo)
        with self.assertRaises(ValidationError):
            self.f.finalizar_produccion(lote.codigo, -1)

    def test_observador_extra_recibe_eventos(self):
        from .test_patrones_comportamiento import Espia
        e = Espia()
        self.f.suscribir_observador(e)
        lote = self.f.crear_lote("Yogur natural", 20)
        self.f.iniciar_produccion(lote.codigo)
        self.assertEqual(len(e.eventos), 1)

    def test_importar_proveedores_y_stock(self):
        lote = self.f.crear_lote("Galletas de avena", 48)
        self.assertEqual(len(self.f.stock_faltante(lote.codigo)), 5)          # inventario vacío
        n = self.f.importar_insumos(AdaptadorProveedorCSV(ProveedorCSVExterno(CSV_OK)))
        self.f.importar_insumos(AdaptadorProveedorJSON(ProveedorJSONExterno(JSON_OK)))
        self.assertEqual(n, 2)
        nombres = {x["ingrediente"] for x in self.f.stock_faltante(lote.codigo)}
        self.assertNotIn("avena", nombres)
        self.assertNotIn("harina", nombres)
        self.assertIn("mantequilla", nombres)

    def test_eliminar_producto_con_lotes_falla(self):
        self.f.crear_lote("Yogur natural", 20)
        with self.assertRaises(ValidationError):
            self.f.eliminar_producto("Yogur natural")
        self.f.eliminar_producto("Salsa de tomate")
        with self.assertRaises(ValidationError):
            self.f.eliminar_producto("Salsa de tomate")

    def test_persistencia_en_archivo(self):
        import os, tempfile
        ruta = os.path.join(tempfile.mkdtemp(), "f.db")
        a = FabricaFacade(ruta)
        a.ejecutar_flujo_demo()
        a.repo.cerrar()
        b = FabricaFacade(ruta)
        self.assertEqual(len(b.listar_lotes()), 1)
        self.assertEqual(b.estadisticas()["unidades_producidas"], 46)
        self.assertEqual(len(b.listar_productos()), 3)


if __name__ == "__main__":
    unittest.main()
