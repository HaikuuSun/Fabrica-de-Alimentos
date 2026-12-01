"""PATRÓN DE COMPORTAMIENTO 2/2 — OBSERVER.

Sujeto: Lote (hereda de Sujeto). Observadores: consola, alertas y persistencia.
Cuando un lote cambia de estado notifica automáticamente a todos los suscritos.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional


def _ahora() -> str:
    return datetime.now().isoformat(timespec="seconds")


@dataclass(frozen=True)
class EventoCambioEstado:
    codigo_lote: str
    estado_anterior: Optional[str]
    estado_nuevo: str
    fecha: str = field(default_factory=_ahora)


class Observador(ABC):
    @abstractmethod
    def actualizar(self, evento: EventoCambioEstado) -> None:
        ...


class Sujeto:
    def __init__(self) -> None:
        self._observadores: List[Observador] = []

    def suscribir(self, observador: Observador) -> None:
        if observador not in self._observadores:
            self._observadores.append(observador)

    def desuscribir(self, observador: Observador) -> None:
        if observador in self._observadores:
            self._observadores.remove(observador)

    def notificar(self, evento: EventoCambioEstado) -> None:
        for observador in list(self._observadores):
            observador.actualizar(evento)


class ObservadorConsola(Observador):
    """Guarda un mensaje legible por cada cambio (lo muestra la interfaz)."""

    def __init__(self) -> None:
        self.mensajes: List[str] = []

    def actualizar(self, evento: EventoCambioEstado) -> None:
        ant = evento.estado_anterior or "—"
        self.mensajes.append(
            f"[{evento.fecha}] Lote {evento.codigo_lote}: {ant} → {evento.estado_nuevo}"
        )


class ObservadorAlertas(Observador):
    """Genera alertas solo para estados críticos."""

    ESTADOS_ALERTA = ("en_control_calidad", "cancelado", "finalizado")

    def __init__(self) -> None:
        self.alertas: List[str] = []

    def actualizar(self, evento: EventoCambioEstado) -> None:
        if evento.estado_nuevo in self.ESTADOS_ALERTA:
            self.alertas.append(
                f"ALERTA: el lote {evento.codigo_lote} pasó a '{evento.estado_nuevo}'"
            )


class ObservadorPersistencia(Observador):
    """Escribe el cambio de estado y su historial en SQLite."""

    def __init__(self, repositorio) -> None:
        self._repo = repositorio

    def actualizar(self, evento: EventoCambioEstado) -> None:
        self._repo.registrar_cambio_estado(evento)
