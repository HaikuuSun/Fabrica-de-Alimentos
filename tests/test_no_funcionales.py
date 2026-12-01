"""Pruebas que verifican los requerimientos no funcionales (RNF-01 a RNF-07)."""
import os
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path

from fabrica import FabricaFacade
from fabrica.models import ValidationError

RAIZ = Path(__file__).resolve().parent.parent / "fabrica"


class TestRendimiento(unittest.TestCase):          # RNF-01
    def test_crear_lote_en_menos_de_200_ms(self):
        with tempfile.TemporaryDirectory() as d:
            f = FabricaFacade(os.path.join(d, "t.db"))
            for _ in range(20):
                t = time.perf_counter()
                f.crear_lote("Yogur natural", 50, "merma")
                self.assertLess(time.perf_counter() - t, 0.2)
            f.repo.cerrar()

    def test_listar_1000_lotes_en_menos_de_500_ms(self):
        f = FabricaFacade(":memory:")
        for _ in range(1000):
            f.crear_lote("Yogur natural", 50, "merma")
        t = time.perf_counter()
        self.assertEqual(len(f.listar_lotes()), 1000)
        self.assertLess(time.perf_counter() - t, 0.5)


class TestIntegridad(unittest.TestCase):           # RNF-02
    def setUp(self):
        self.f = FabricaFacade(":memory:")

    def test_check_rechaza_cantidad_cero_directo_en_sql(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.f.repo.conn.execute(
                "INSERT INTO lotes (codigo, producto_id, cantidad, estrategia, estado, creado_en) "
                "VALUES ('X', 1, 0, 'merma', 'planificado', 'hoy')")

    def test_clave_foranea_rechaza_producto_inexistente(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.f.repo.conn.execute(
                "INSERT INTO lotes (codigo, producto_id, cantidad, estrategia, estado, creado_en) "
                "VALUES ('X', 999, 5, 'merma', 'planificado', 'hoy')")

    def test_cada_cambio_de_estado_queda_en_el_historial(self):
        r = self.f.ejecutar_flujo_demo("Yogur natural", 20, "tandas")
        self.assertEqual([h["estado_nuevo"] for h in r["historial"]],
                         ["planificado", "en_produccion", "en_control_calidad", "finalizado"])


class TestSeguridad(unittest.TestCase):            # RNF-03
    def test_inyeccion_sql_se_trata_como_texto(self):
        f = FabricaFacade(":memory:")
        nombre = "x'); DROP TABLE productos;--"
        f.registrar_producto(nombre, "prueba", 10, [{"nombre": "agua", "cantidad": 1, "unidad": "ml"}])
        self.assertIsNotNone(f.repo.obtener_producto(nombre))
        self.assertGreaterEqual(len(f.listar_productos()), 4)

    def test_limites_de_entrada(self):
        f = FabricaFacade(":memory:")
        ing = [{"nombre": "agua", "cantidad": 1, "unidad": "ml"}]
        with self.assertRaises(ValidationError):
            f.registrar_producto("a" * 61, "c", 10, ing)
        with self.assertRaises(ValidationError):
            f.crear_lote("Yogur natural", 100_001)
        with self.assertRaises(ValidationError):
            f.crear_lote("Yogur natural", 0)


class TestMantenibilidad(unittest.TestCase):       # RNF-05
    def test_logica_sin_dependencia_de_gradio(self):
        for ruta in RAIZ.rglob("*.py"):
            self.assertNotIn("import gradio", ruta.read_text(encoding="utf-8"), ruta.name)

    def test_modulos_de_maximo_400_lineas(self):
        for ruta in RAIZ.rglob("*.py"):
            lineas = len(ruta.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(lineas, 400, f"{ruta.name}: {lineas} lineas")


class TestDisponibilidad(unittest.TestCase):       # RNF-06
    def test_datos_sobreviven_al_reinicio(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "t.db")
            f = FabricaFacade(ruta)
            codigo = f.crear_lote("Salsa de tomate", 20, "tandas").codigo
            f.repo.cerrar()
            g = FabricaFacade(ruta)
            self.assertEqual([l["codigo"] for l in g.listar_lotes()], [codigo])
            g.repo.cerrar()


if __name__ == "__main__":
    unittest.main()
