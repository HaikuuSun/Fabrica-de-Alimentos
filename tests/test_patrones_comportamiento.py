import unittest
from fabrica.models import EstadoLote, TransicionInvalida, ValidationError, Lote
from fabrica.patterns.factory import obtener_creador
from fabrica.patterns.observer import Observador, ObservadorAlertas, ObservadorConsola
from fabrica.patterns.strategy import (CalculadoraProduccion, CalculoConMerma, CalculoPorTandas,
                                       CalculoProporcional)


class TestStrategy(unittest.TestCase):
    def setUp(self):
        self.galletas = obtener_creador("galletas").producto_validado()   # base 24, merma 3 %

    def cant(self, lista, nombre):
        return next(i.cantidad for i in lista if i.nombre == nombre)

    def test_proporcional(self):
        r = CalculoProporcional().calcular(self.galletas, 48)
        self.assertEqual(self.cant(r, "avena"), 400.0)

    def test_merma(self):
        r = CalculoConMerma().calcular(self.galletas, 48)
        self.assertEqual(self.cant(r, "avena"), 412.0)

    def test_tandas_redondea_arriba(self):
        r = CalculoPorTandas().calcular(self.galletas, 30)    # 2 tandas
        self.assertEqual(self.cant(r, "avena"), 400.0)

    def test_cambiar_estrategia_en_contexto(self):
        calc = CalculadoraProduccion(CalculoProporcional())
        a = self.cant(calc.calcular(self.galletas, 48), "harina")
        calc.cambiar_estrategia(CalculoConMerma())
        b = self.cant(calc.calcular(self.galletas, 48), "harina")
        self.assertNotEqual(a, b)
        self.assertEqual(calc.nombre_estrategia, "merma")

    def test_estrategia_desconocida_y_cantidad_invalida(self):
        with self.assertRaises(ValidationError):
            CalculadoraProduccion.por_nombre("magica")
        for c in (0, -3, 2.5, "10", 10**7):
            with self.assertRaises(ValidationError):
                CalculoProporcional().calcular(self.galletas, c)


class Espia(Observador):
    def __init__(self):
        self.eventos = []

    def actualizar(self, evento):
        self.eventos.append(evento)


class TestObserver(unittest.TestCase):
    def setUp(self):
        p = obtener_creador("yogur").producto_validado()
        self.lote = Lote("L-X", p, 20, "proporcional", [])

    def test_notifica_a_varios_observadores(self):
        a, b, c = Espia(), ObservadorConsola(), ObservadorAlertas()
        for o in (a, b, c):
            self.lote.suscribir(o)
        self.lote.cambiar_estado(EstadoLote.EN_PRODUCCION)
        self.lote.cambiar_estado(EstadoLote.EN_CONTROL_CALIDAD)
        self.assertEqual(len(a.eventos), 2)
        self.assertEqual(a.eventos[0].estado_anterior, "planificado")
        self.assertEqual(len(b.mensajes), 2)
        self.assertEqual(len(c.alertas), 1)          # solo el estado crítico

    def test_desuscribir(self):
        e = Espia()
        self.lote.suscribir(e)
        self.lote.desuscribir(e)
        self.lote.cambiar_estado(EstadoLote.EN_PRODUCCION)
        self.assertEqual(e.eventos, [])

    def test_transicion_invalida_no_notifica(self):
        e = Espia()
        self.lote.suscribir(e)
        with self.assertRaises(TransicionInvalida):
            self.lote.cambiar_estado(EstadoLote.FINALIZADO)
        self.assertEqual(e.eventos, [])
        self.assertEqual(self.lote.estado, EstadoLote.PLANIFICADO)

    def test_no_duplica_suscripcion(self):
        e = Espia()
        self.lote.suscribir(e)
        self.lote.suscribir(e)
        self.lote.cambiar_estado(EstadoLote.CANCELADO)
        self.assertEqual(len(e.eventos), 1)


if __name__ == "__main__":
    unittest.main()
