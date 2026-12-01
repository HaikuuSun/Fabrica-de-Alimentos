"""PATRÓN ESTRUCTURAL 2/2 — FACADE.

FabricaFacade ofrece una interfaz sencilla (crear lote, iniciar producción, finalizar...)
y coordina internamente repositorio, factory, prototype, strategy, observer y adapter.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from ..database import Repositorio
from ..models import (EstadoLote, Ingrediente, Lote, Producto, ValidationError,
                      validar_cantidad_lote)
from .adapter import ProveedorInsumos
from .factory import CREADORES, obtener_creador
from .observer import Observador, ObservadorAlertas, ObservadorConsola, ObservadorPersistencia
from .prototype import RegistroPrototipos
from .strategy import ESTRATEGIAS, CalculadoraProduccion


class FabricaFacade:
    def __init__(self, ruta_db: str = ":memory:", cargar_productos_iniciales: bool = True) -> None:
        self.repo = Repositorio(ruta_db)
        self.prototipos = RegistroPrototipos()
        self.consola = ObservadorConsola()
        self.alertas = ObservadorAlertas()
        self._persistencia = ObservadorPersistencia(self.repo)
        self._extra: List[Observador] = []
        if cargar_productos_iniciales:
            self._sembrar_productos()
        for p in self.repo.listar_productos():
            self.prototipos.registrar(p.nombre, p)

    def _sembrar_productos(self) -> None:
        for tipo in CREADORES:                       # Factory Method
            producto = obtener_creador(tipo).producto_validado()
            if self.repo.obtener_producto(producto.nombre) is None:
                self.repo.guardar_producto(producto)

    # ---------- Productos ----------
    def listar_productos(self) -> List[Producto]:
        return self.repo.listar_productos()

    def registrar_producto(self, nombre: str, categoria: str, rendimiento_base: int, ingredientes: List[Dict],
                           unidad_salida: str = "unidades", merma_pct: float = 0.0) -> Producto:
        producto = Producto(nombre, categoria, rendimiento_base, unidad_salida, merma_pct,
                            [Ingrediente(i["nombre"], i["cantidad"], i.get("unidad", "g")) for i in ingredientes])
        self.repo.guardar_producto(producto)
        self.prototipos.registrar(producto.nombre, producto)
        return producto

    def clonar_producto(self, base: str, nuevo_nombre: str, **cambios) -> Producto:   # Prototype
        clon = self.prototipos.clonar(base, nombre=nuevo_nombre, **cambios)
        self.repo.guardar_producto(clon)
        self.prototipos.registrar(clon.nombre, clon)
        return clon

    def eliminar_producto(self, nombre: str) -> None:
        self.repo.eliminar_producto(nombre)

    # ---------- Lotes ----------
    def suscribir_observador(self, observador: Observador) -> None:
        self._extra.append(observador)

    def _preparar(self, lote: Lote) -> Lote:
        for obs in (self.consola, self.alertas, self._persistencia, *self._extra):
            lote.suscribir(obs)
        return lote

    def crear_lote(self, nombre_producto: str, cantidad, estrategia: str = "proporcional") -> Lote:
        producto = self.repo.obtener_producto(nombre_producto)
        if producto is None:
            raise ValidationError(f"No existe el producto '{nombre_producto}'.")
        cantidad = validar_cantidad_lote(cantidad)
        calculadora = CalculadoraProduccion.por_nombre(estrategia)                  # Strategy
        requeridos = calculadora.calcular(producto, cantidad)
        lote = Lote(self.repo.siguiente_codigo(), producto, cantidad, estrategia, requeridos)
        self.repo.guardar_lote(lote)
        return self._preparar(lote)

    def obtener_lote(self, codigo: str) -> Lote:
        lote = self.repo.obtener_lote(codigo)
        if lote is None:
            raise ValidationError(f"No existe el lote '{codigo}'.")
        return self._preparar(lote)

    def cambiar_estado(self, codigo: str, nuevo_estado: str) -> Lote:
        try:
            estado = EstadoLote(nuevo_estado)
        except ValueError:
            raise ValidationError(f"Estado desconocido: '{nuevo_estado}'.")
        lote = self.obtener_lote(codigo)
        lote.cambiar_estado(estado)                                                 # Observer notifica
        return lote

    def iniciar_produccion(self, codigo: str) -> Lote:
        return self.cambiar_estado(codigo, EstadoLote.EN_PRODUCCION.value)

    def enviar_a_control_calidad(self, codigo: str) -> Lote:
        return self.cambiar_estado(codigo, EstadoLote.EN_CONTROL_CALIDAD.value)

    def cancelar_lote(self, codigo: str) -> Lote:
        return self.cambiar_estado(codigo, EstadoLote.CANCELADO.value)

    def finalizar_produccion(self, codigo: str, cantidad_producida, observaciones: str = "") -> Lote:
        if isinstance(cantidad_producida, bool) or not isinstance(cantidad_producida, (int, float)) \
                or cantidad_producida < 0 or cantidad_producida != int(cantidad_producida):
            raise ValidationError("La cantidad producida debe ser un entero ≥ 0.")
        lote = self.obtener_lote(codigo)
        lote.cambiar_estado(EstadoLote.FINALIZADO)      # falla si no viene de control de calidad
        self.repo.registrar_produccion(codigo, int(cantidad_producida), observaciones)
        return lote

    # ---------- Proveedores ----------
    def importar_insumos(self, proveedor: ProveedorInsumos) -> int:                 # Adapter
        insumos = proveedor.obtener_insumos()
        for i in insumos:
            self.repo.agregar_insumo(i.nombre, i.cantidad, i.unidad)
        return len(insumos)

    def stock_faltante(self, codigo: str) -> List[Dict]:
        lote = self.obtener_lote(codigo)
        inv = self.repo.inventario()
        faltantes = []
        for ing in lote.ingredientes_requeridos:
            disp = inv.get(ing.nombre.lower(), {"cantidad": 0.0})["cantidad"]
            if disp < ing.cantidad:
                faltantes.append({"ingrediente": ing.nombre, "requerido": ing.cantidad,
                                  "disponible": disp, "faltante": round(ing.cantidad - disp, 2),
                                  "unidad": ing.unidad})
        return faltantes

    # ---------- Consultas ----------
    def listar_lotes(self) -> List[Dict]:
        return self.repo.listar_lotes()

    def historial(self, codigo: Optional[str] = None) -> List[Dict]:
        return self.repo.historial_estados(codigo)

    def estadisticas(self) -> Dict:
        return self.repo.estadisticas()

    def notificaciones(self) -> List[str]:
        return list(self.consola.mensajes)

    def estrategias_disponibles(self) -> Dict[str, str]:
        return {n: c.descripcion for n, c in ESTRATEGIAS.items()}

    def ejecutar_flujo_demo(self, producto: str = "Galletas de avena", cantidad: int = 48,
                            estrategia: str = "merma") -> Dict:
        """Flujo completo: seleccionar → configurar → calcular → iniciar → estado → notificar → guardar → consultar."""
        lote = self.crear_lote(producto, cantidad, estrategia)
        self.iniciar_produccion(lote.codigo)
        self.enviar_a_control_calidad(lote.codigo)
        self.finalizar_produccion(lote.codigo, int(cantidad * 0.96), "Demo automática")
        return {"codigo": lote.codigo,
                "ingredientes": [(i.nombre, i.cantidad, i.unidad) for i in lote.ingredientes_requeridos],
                "notificaciones": self.notificaciones(), "historial": self.historial(lote.codigo),
                "estadisticas": self.estadisticas()}
