"""PATRÓN ESTRUCTURAL 1/2 — ADAPTER.

Dos proveedores externos con formatos incompatibles (JSON en kg / CSV en gramos)
se adaptan a la interfaz interna `ProveedorInsumos`, que entrega `Insumo`.
"""
from __future__ import annotations

import csv
import io
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional

from ..models import ValidationError


@dataclass(frozen=True)
class Insumo:
    nombre: str
    cantidad: float      # ya normalizada a g o ml
    unidad: str
    precio_unitario: Optional[float] = None


class ProveedorInsumos(ABC):               # Target (interfaz interna)
    @abstractmethod
    def obtener_insumos(self) -> List[Insumo]:
        ...


class ProveedorJSONExterno:                # Adaptee 1
    def __init__(self, payload: str) -> None:
        self._payload = payload

    def leer(self) -> dict:
        try:
            return json.loads(self._payload)
        except json.JSONDecodeError as exc:
            raise ValidationError(f"JSON de proveedor inválido: {exc}")


class ProveedorCSVExterno:                 # Adaptee 2
    def __init__(self, texto: str) -> None:
        self._texto = texto

    def filas(self) -> List[dict]:
        return list(csv.DictReader(io.StringIO(self._texto), delimiter=";"))


_FACTORES = {"kg": ("g", 1000.0), "g": ("g", 1.0), "l": ("ml", 1000.0), "ml": ("ml", 1.0)}


def _normalizar(cantidad, unidad: str):
    unidad = str(unidad).strip().lower()
    if unidad not in _FACTORES:
        raise ValidationError(f"Unidad de proveedor no soportada: '{unidad}'.")
    destino, factor = _FACTORES[unidad]
    try:
        valor = float(cantidad)
    except (TypeError, ValueError):
        raise ValidationError(f"Cantidad de proveedor no numérica: '{cantidad}'.")
    if valor <= 0:
        raise ValidationError("La cantidad del proveedor debe ser > 0.")
    return valor * factor, destino


class AdaptadorProveedorJSON(ProveedorInsumos):
    def __init__(self, proveedor: ProveedorJSONExterno) -> None:
        self._proveedor = proveedor

    def obtener_insumos(self) -> List[Insumo]:
        datos = self._proveedor.leer()
        if "items" not in datos:
            raise ValidationError("El JSON del proveedor no contiene 'items'.")
        insumos = []
        for item in datos["items"]:
            try:
                cantidad, unidad = _normalizar(item["qty"], item["unit"])
                insumos.append(Insumo(str(item["product"]).strip().lower(), cantidad, unidad,
                                      item.get("price_per_unit")))
            except KeyError as exc:
                raise ValidationError(f"Falta el campo {exc} en un item del proveedor.")
        return insumos


class AdaptadorProveedorCSV(ProveedorInsumos):
    def __init__(self, proveedor: ProveedorCSVExterno) -> None:
        self._proveedor = proveedor

    def obtener_insumos(self) -> List[Insumo]:
        insumos = []
        for fila in self._proveedor.filas():
            try:
                cantidad, unidad = _normalizar(fila["cantidad_g"], "g")
                precio = float(fila["precio"]) if fila.get("precio") else None
                insumos.append(Insumo(fila["ingrediente"].strip().lower(), cantidad, unidad, precio))
            except KeyError as exc:
                raise ValidationError(f"Falta la columna {exc} en el CSV del proveedor.")
        return insumos
