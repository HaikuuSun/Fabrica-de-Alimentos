import unittest
from fabrica.models import Ingrediente, Producto, ValidationError
from fabrica.patterns.factory import CREADORES, CreadorProducto, CreadorYogurNatural, obtener_creador
from fabrica.patterns.prototype import RegistroPrototipos


class TestProductos(unittest.TestCase):
    def test_producto_valido(self):
        Producto("Pan", "panadería", 10, "panes", 1, [Ingrediente("harina", 500)]).validar()

    def test_producto_sin_nombre(self):
        with self.assertRaises(ValidationError):
            Producto("  ", "x", 10, ingredientes=[Ingrediente("a", 1)]).validar()

    def test_rendimiento_invalido(self):
        for r in (0, -5, 2.5, True):
            with self.assertRaises(ValidationError):
                Producto("P", "c", r, ingredientes=[Ingrediente("a", 1)]).validar()

    def test_sin_ingredientes_o_repetidos(self):
        with self.assertRaises(ValidationError):
            Producto("P", "c", 5).validar()
        with self.assertRaises(ValidationError):
            Producto("P", "c", 5, ingredientes=[Ingrediente("a", 1), Ingrediente("A", 2)]).validar()

    def test_ingrediente_invalido(self):
        with self.assertRaises(ValidationError):
            Ingrediente("sal", -1).validar()
        with self.assertRaises(ValidationError):
            Ingrediente("sal", 1, "libras").validar()

    def test_merma_fuera_de_rango(self):
        with self.assertRaises(ValidationError):
            Producto("P", "c", 5, merma_pct=80, ingredientes=[Ingrediente("a", 1)]).validar()


class TestPrototype(unittest.TestCase):
    def setUp(self):
        self.reg = RegistroPrototipos()
        self.reg.registrar("Galletas de avena", obtener_creador("galletas").producto_validado())

    def test_clon_es_independiente(self):
        clon = self.reg.clonar("Galletas de avena", nombre="Galletas con chips", merma_pct=1.5)
        clon.ingredientes[0].cantidad = 999
        otro = self.reg.clonar("Galletas de avena", nombre="Otra")
        self.assertEqual(clon.nombre, "Galletas con chips")
        self.assertEqual(otro.ingredientes[0].cantidad, 200)      # prototipo intacto
        self.assertIsNot(clon.ingredientes[0], otro.ingredientes[0])

    def test_personalizar_ingredientes(self):
        nuevos = [Ingrediente("avena", 300), Ingrediente("chocolate", 80)]
        clon = self.reg.clonar("Galletas de avena", nombre="Choco", ingredientes=nuevos)
        self.assertEqual(len(clon.ingredientes), 2)
        self.assertEqual(len(self.reg.clonar("Galletas de avena").ingredientes), 5)

    def test_prototipo_inexistente(self):
        with self.assertRaises(ValidationError):
            self.reg.clonar("No existe")

    def test_atributo_no_personalizable(self):
        with self.assertRaises(ValidationError):
            self.reg.clonar("Galletas de avena", color="rojo")
        with self.assertRaises(ValidationError):
            self.reg.clonar("Galletas de avena", id=7)

    def test_clon_invalido_se_rechaza(self):
        with self.assertRaises(ValidationError):
            self.reg.clonar("Galletas de avena", rendimiento_base=-1)


class TestFactoryMethod(unittest.TestCase):
    def test_cada_creador_produce_su_producto(self):
        esperados = {"galletas": "Galletas de avena", "salsa": "Salsa de tomate", "yogur": "Yogur natural"}
        for tipo, nombre in esperados.items():
            creador = obtener_creador(tipo)
            self.assertIsInstance(creador, CreadorProducto)
            self.assertEqual(creador.producto_validado().nombre, nombre)

    def test_tipo_desconocido(self):
        with self.assertRaises(ValidationError):
            obtener_creador("pizza")

    def test_creador_abstracto_no_instanciable(self):
        with self.assertRaises(TypeError):
            CreadorProducto()

    def test_cada_llamada_crea_objeto_nuevo(self):
        self.assertIsNot(CreadorYogurNatural().crear_producto(), CreadorYogurNatural().crear_producto())
        self.assertEqual(len(CREADORES), 3)


if __name__ == "__main__":
    unittest.main()
