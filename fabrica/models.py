"""Modelo de dominio: Ingrediente, Producto, Lote y estados."""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

from .patterns.observer import EventoCambioEstado, Sujeto

UNIDADES_VALIDAS = ("g", "ml", "unidad")
MAX_CANTIDAD_LOTE = 100_000


class ValidationError(ValueError):
    """Dato de entrada inválido."""


class TransicionInvalida(ValueError):
    """Cambio de estado no permitido."""


@dataclass
class Ingrediente:
    nombre: str
    cantidad: float
    unidad: str = "g"

    def validar(self) -> None:
        if not isinstance(self.nombre, str) or not self.nombre.strip():
            raise ValidationError("El ingrediente necesita un nombre.")
        if isinstance(self.cantidad, bool) or not isinstance(self.cantidad, (int, float)) or self.cantidad <= 0:
            raise ValidationError(f"Cantidad inválida para '{self.nombre}': debe ser > 0.")
        if self.unidad not in UNIDADES_VALIDAS:
            raise ValidationError(f"Unidad '{self.unidad}' no válida. Use: {UNIDADES_VALIDAS}.")


@dataclass
class Producto:
    nombre: str
    categoria: str
    rendimiento_base: int          # unidades que produce UNA receta base
    unidad_salida: str = "unidades"
    merma_pct: float = 0.0
    ingredientes: List[Ingrediente] = field(default_factory=list)
    id: Optional[int] = None

    def validar(self) -> None:
        if not isinstance(self.nombre, str) or not self.nombre.strip():
            raise ValidationError("El producto necesita un nombre.")
        if len(self.nombre.strip()) > 60:
            raise ValidationError("El nombre no puede superar 60 caracteres.")
        if not isinstance(self.categoria, str) or not self.categoria.strip():
            raise ValidationError("El producto necesita una categoría.")
        if isinstance(self.rendimiento_base, bool) or not isinstance(self.rendimiento_base, int) or self.rendimiento_base <= 0:
            raise ValidationError("El rendimiento base debe ser un entero > 0.")
        if not isinstance(self.merma_pct, (int, float)) or not 0 <= self.merma_pct <= 50:
            raise ValidationError("La merma debe estar entre 0 y 50 %.")
        if not self.ingredientes:
            raise ValidationError("El producto necesita al menos un ingrediente.")
        nombres = set()
        for ing in self.ingredientes:
            ing.validar()
            clave = ing.nombre.strip().lower()
            if clave in nombres:
                raise ValidationError(f"Ingrediente repetido: '{ing.nombre}'.")
            nombres.add(clave)

    def clone(self, **cambios) -> "Producto":
        """Clon profundo (Prototype). El original nunca se modifica."""
        copia = copy.deepcopy(self)
        copia.id = None
        for atributo, valor in cambios.items():
            if atributo == "id" or not hasattr(copia, atributo):
                raise ValidationError(f"Atributo no personalizable: '{atributo}'.")
            setattr(copia, atributo, copy.deepcopy(valor))
        copia.validar()
        return copia


class EstadoLote(str, Enum):
    PLANIFICADO = "planificado"
    EN_PRODUCCION = "en_produccion"
    EN_CONTROL_CALIDAD = "en_control_calidad"
    FINALIZADO = "finalizado"
    CANCELADO = "cancelado"


TRANSICIONES = {
    EstadoLote.PLANIFICADO: {EstadoLote.EN_PRODUCCION, EstadoLote.CANCELADO},
    EstadoLote.EN_PRODUCCION: {EstadoLote.EN_CONTROL_CALIDAD, EstadoLote.CANCELADO},
    EstadoLote.EN_CONTROL_CALIDAD: {EstadoLote.FINALIZADO, EstadoLote.EN_PRODUCCION},
    EstadoLote.FINALIZADO: set(),
    EstadoLote.CANCELADO: set(),
}


def validar_cantidad_lote(cantidad) -> int:
    if isinstance(cantidad, bool) or not isinstance(cantidad, (int, float)) or cantidad != int(cantidad):
        raise ValidationError("La cantidad del lote debe ser un número entero.")
    cantidad = int(cantidad)
    if not 1 <= cantidad <= MAX_CANTIDAD_LOTE:
        raise ValidationError(f"La cantidad debe estar entre 1 y {MAX_CANTIDAD_LOTE}.")
    return cantidad


class Lote(Sujeto):
    """Lote de producción. Es el SUJETO del patrón Observer."""

    def __init__(self, codigo: str, producto: Producto, cantidad: int, estrategia: str,
                 ingredientes_requeridos: List[Ingrediente],
                 estado: EstadoLote = EstadoLote.PLANIFICADO, id: Optional[int] = None,
                 creado_en: str = "") -> None:
        super().__init__()
        self.codigo = codigo
        self.producto = producto
        self.cantidad = cantidad
        self.estrategia = estrategia
        self.ingredientes_requeridos = ingredientes_requeridos
        self.estado = estado
        self.id = id
        self.creado_en = creado_en

    def cambiar_estado(self, nuevo: EstadoLote) -> None:
        if nuevo not in TRANSICIONES[self.estado]:
            raise TransicionInvalida(
                f"Transición no permitida: {self.estado.value} → {nuevo.value}."
            )
        anterior = self.estado
        self.estado = nuevo
        self.notificar(EventoCambioEstado(self.codigo, anterior.value, nuevo.value))
