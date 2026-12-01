"""Demostración ejecutable de los 6 patrones. Uso: python demo_patrones.py"""
from fabrica import FabricaFacade
from fabrica.models import EstadoLote, Lote
from fabrica.patterns.adapter import AdaptadorProveedorCSV, AdaptadorProveedorJSON, ProveedorCSVExterno, ProveedorJSONExterno
from fabrica.patterns.factory import CREADORES, obtener_creador
from fabrica.patterns.observer import ObservadorAlertas, ObservadorConsola
from fabrica.patterns.prototype import RegistroPrototipos
from fabrica.patterns.strategy import CalculadoraProduccion, CalculoConMerma, CalculoPorTandas, CalculoProporcional


def titulo(t):
    print(f"\n{'=' * 8} {t} {'=' * 8}")


titulo("1. FACTORY METHOD (creacional)")
for tipo in CREADORES:
    p = obtener_creador(tipo).producto_validado()
    print(f"  {tipo:9s} -> {type(obtener_creador(tipo)).__name__:22s} crea '{p.nombre}'")

titulo("2. PROTOTYPE (creacional)")
reg = RegistroPrototipos()
original = obtener_creador("galletas").producto_validado()
reg.registrar(original.nombre, original)
clon = reg.clonar(original.nombre, nombre="Galletas light", merma_pct=1.0)
clon.ingredientes[0].cantidad = 150
print(f"  clon: {clon.nombre}, avena={clon.ingredientes[0].cantidad} g, merma={clon.merma_pct}%")
print(f"  prototipo: {reg.clonar(original.nombre).nombre}, avena={reg.clonar(original.nombre).ingredientes[0].cantidad} g (intacto)")

titulo("3. STRATEGY (comportamiento)")
yogur = obtener_creador("yogur").producto_validado()
calc = CalculadoraProduccion(CalculoProporcional())
for est in (CalculoProporcional(), CalculoConMerma(), CalculoPorTandas()):
    calc.cambiar_estrategia(est)
    leche = calc.calcular(yogur, 50)[0]
    print(f"  {calc.nombre_estrategia:12s} 50 vasos -> {leche.nombre}: {leche.cantidad:g} {leche.unidad}")

titulo("4. OBSERVER (comportamiento)")
lote = Lote("L-DEMO", yogur, 20, "proporcional", [])
consola, alertas = ObservadorConsola(), ObservadorAlertas()
lote.suscribir(consola); lote.suscribir(alertas)
lote.cambiar_estado(EstadoLote.EN_PRODUCCION); lote.cambiar_estado(EstadoLote.EN_CONTROL_CALIDAD)
print("  consola:", *consola.mensajes, sep="\n    ")
print("  alertas:", *alertas.alertas, sep="\n    ")

titulo("5. ADAPTER (estructural)")
j = AdaptadorProveedorJSON(ProveedorJSONExterno('{"items":[{"product":"Harina","qty":10,"unit":"kg"}]}')).obtener_insumos()
c = AdaptadorProveedorCSV(ProveedorCSVExterno("ingrediente;cantidad_g\nAvena;5000")).obtener_insumos()
print("  JSON (kg)  ->", j[0])
print("  CSV  (g)   ->", c[0])

titulo("6. FACADE (estructural)")
f = FabricaFacade(":memory:")
r = f.ejecutar_flujo_demo("Salsa de tomate", 20, "tandas")
print(f"  una sola llamada ejecutó el flujo del lote {r['codigo']}: {len(r['historial'])} estados, "
      f"{len(r['notificaciones'])} notificaciones, {r['estadisticas']['unidades_producidas']} unidades registradas")
