"""PATRÓN CREACIONAL 2/2 — FACTORY METHOD.

CreadorProducto define el método de fábrica `crear_producto()`; cada subclase decide
qué producto concreto construye. No hay cadenas de if/elif: se usa un registro.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, Type

from ..models import Ingrediente, Producto, ValidationError


class CreadorProducto(ABC):
    @abstractmethod
    def crear_producto(self) -> Producto:   # <- Factory Method
        ...

    def producto_validado(self) -> Producto:
        producto = self.crear_producto()
        producto.validar()
        return producto


class CreadorGalletasAvena(CreadorProducto):
    def crear_producto(self) -> Producto:
        return Producto("Galletas de avena", "panadería", 24, "galletas", 3.0, [
            Ingrediente("avena", 200, "g"), Ingrediente("harina", 150, "g"),
            Ingrediente("azúcar", 100, "g"), Ingrediente("mantequilla", 120, "g"),
            Ingrediente("huevo", 2, "unidad"),
        ])


class CreadorSalsaTomate(CreadorProducto):
    def crear_producto(self) -> Producto:
        return Producto("Salsa de tomate", "conservas", 10, "frascos de 250 ml", 5.0, [
            Ingrediente("tomate", 3000, "g"), Ingrediente("cebolla", 300, "g"),
            Ingrediente("ajo", 30, "g"), Ingrediente("aceite", 60, "ml"),
            Ingrediente("sal", 25, "g"),
        ])


class CreadorYogurNatural(CreadorProducto):
    def crear_producto(self) -> Producto:
        return Producto("Yogur natural", "lácteos", 20, "vasos de 200 ml", 2.0, [
            Ingrediente("leche", 4000, "ml"), Ingrediente("leche en polvo", 200, "g"),
            Ingrediente("cultivo láctico", 8, "g"),
        ])


CREADORES: Dict[str, Type[CreadorProducto]] = {
    "galletas": CreadorGalletasAvena,
    "salsa": CreadorSalsaTomate,
    "yogur": CreadorYogurNatural,
}


def obtener_creador(tipo: str) -> CreadorProducto:
    try:
        return CREADORES[tipo]()
    except KeyError:
        raise ValidationError(f"Tipo de producto desconocido: '{tipo}'. Opciones: {sorted(CREADORES)}")
