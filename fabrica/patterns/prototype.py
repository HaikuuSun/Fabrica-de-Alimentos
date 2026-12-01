"""PATRÓN CREACIONAL 1/2 — PROTOTYPE.

Registro de prototipos: cada producto registrado se clona (deepcopy) y el clon se
personaliza sin tocar el prototipo original.
"""
from __future__ import annotations

import copy
from typing import Dict, List

from ..models import Producto, ValidationError


class RegistroPrototipos:
    def __init__(self) -> None:
        self._prototipos: Dict[str, Producto] = {}

    def registrar(self, clave: str, producto: Producto) -> None:
        producto.validar()
        self._prototipos[clave] = copy.deepcopy(producto)   # copia protegida

    def clonar(self, clave: str, **cambios) -> Producto:
        if clave not in self._prototipos:
            raise ValidationError(f"No existe el prototipo '{clave}'.")
        return self._prototipos[clave].clone(**cambios)

    def claves(self) -> List[str]:
        return sorted(self._prototipos)
