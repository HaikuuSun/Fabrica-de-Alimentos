"""PATRÓN DE COMPORTAMIENTO 1/2 — STRATEGY.

Tres algoritmos intercambiables para calcular los ingredientes de un lote.
"""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from typing import Dict, List, Type

from ..models import Ingrediente, Producto, ValidationError, validar_cantidad_lote


class EstrategiaCalculo(ABC):
    nombre = ""
    descripcion = ""

    @abstractmethod
    def factor(self, producto: Producto, cantidad: int) -> float:
        ...

    def calcular(self, producto: Producto, cantidad: int) -> List[Ingrediente]:
        cantidad = validar_cantidad_lote(cantidad)
        f = self.factor(producto, cantidad)
        return [Ingrediente(i.nombre, round(i.cantidad * f, 2), i.unidad) for i in producto.ingredientes]


class CalculoProporcional(EstrategiaCalculo):
    nombre = "proporcional"
    descripcion = "Cantidad exacta: receta × (cantidad / rendimiento base)."

    def factor(self, producto, cantidad):
        return cantidad / producto.rendimiento_base


class CalculoConMerma(EstrategiaCalculo):
    nombre = "merma"
    descripcion = "Proporcional + porcentaje de merma propio del producto."

    def factor(self, producto, cantidad):
        return (cantidad / producto.rendimiento_base) * (1 + producto.merma_pct / 100)


class CalculoPorTandas(EstrategiaCalculo):
    nombre = "tandas"
    descripcion = "Redondea hacia arriba a recetas completas (tandas enteras)."

    def factor(self, producto, cantidad):
        return math.ceil(cantidad / producto.rendimiento_base)


ESTRATEGIAS: Dict[str, Type[EstrategiaCalculo]] = {
    c.nombre: c for c in (CalculoProporcional, CalculoConMerma, CalculoPorTandas)
}


class CalculadoraProduccion:
    """Contexto: usa la estrategia que se le inyecte, sin conocer su algoritmo."""

    def __init__(self, estrategia: EstrategiaCalculo) -> None:
        self._estrategia = estrategia

    @classmethod
    def por_nombre(cls, nombre: str) -> "CalculadoraProduccion":
        if nombre not in ESTRATEGIAS:
            raise ValidationError(f"Estrategia desconocida: '{nombre}'. Opciones: {sorted(ESTRATEGIAS)}")
        return cls(ESTRATEGIAS[nombre]())

    def cambiar_estrategia(self, estrategia: EstrategiaCalculo) -> None:
        self._estrategia = estrategia

    @property
    def nombre_estrategia(self) -> str:
        return self._estrategia.nombre

    def calcular(self, producto: Producto, cantidad: int) -> List[Ingrediente]:
        return self._estrategia.calcular(producto, cantidad)
