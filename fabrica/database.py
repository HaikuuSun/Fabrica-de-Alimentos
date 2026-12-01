"""Persistencia SQLite (repositorio con CRUD)."""
from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Dict, List, Optional

from .models import EstadoLote, Ingrediente, Lote, Producto, ValidationError
from .patterns.observer import EventoCambioEstado

SCHEMA = """
CREATE TABLE IF NOT EXISTS productos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL UNIQUE,
    categoria TEXT NOT NULL,
    rendimiento_base INTEGER NOT NULL CHECK (rendimiento_base > 0),
    unidad_salida TEXT NOT NULL,
    merma_pct REAL NOT NULL DEFAULT 0 CHECK (merma_pct BETWEEN 0 AND 50)
);
CREATE TABLE IF NOT EXISTS ingredientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    nombre TEXT NOT NULL,
    cantidad REAL NOT NULL CHECK (cantidad > 0),
    unidad TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS lotes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo TEXT NOT NULL UNIQUE,
    producto_id INTEGER NOT NULL REFERENCES productos(id) ON DELETE RESTRICT,
    cantidad INTEGER NOT NULL CHECK (cantidad > 0),
    estrategia TEXT NOT NULL,
    estado TEXT NOT NULL,
    creado_en TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS lote_ingredientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lote_id INTEGER NOT NULL REFERENCES lotes(id) ON DELETE CASCADE,
    nombre TEXT NOT NULL,
    cantidad REAL NOT NULL,
    unidad TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS historial_estados (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lote_id INTEGER NOT NULL REFERENCES lotes(id) ON DELETE CASCADE,
    estado_anterior TEXT,
    estado_nuevo TEXT NOT NULL,
    fecha TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS registros_produccion (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lote_id INTEGER NOT NULL UNIQUE REFERENCES lotes(id) ON DELETE CASCADE,
    cantidad_producida INTEGER NOT NULL CHECK (cantidad_producida >= 0),
    fecha TEXT NOT NULL,
    observaciones TEXT
);
CREATE TABLE IF NOT EXISTS inventario_insumos (
    nombre TEXT PRIMARY KEY,
    cantidad REAL NOT NULL CHECK (cantidad >= 0),
    unidad TEXT NOT NULL
);
"""


class Repositorio:
    def __init__(self, ruta: str = ":memory:") -> None:
        self.conn = sqlite3.connect(ruta, check_same_thread=False)   # Gradio atiende cada evento en un hilo distinto
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)

    def cerrar(self) -> None:
        self.conn.close()

    # ---------------- Productos ----------------
    def guardar_producto(self, p: Producto) -> int:
        p.validar()
        try:
            with self.conn:
                cur = self.conn.execute(
                    "INSERT INTO productos (nombre, categoria, rendimiento_base, unidad_salida, merma_pct) "
                    "VALUES (?,?,?,?,?)",
                    (p.nombre.strip(), p.categoria.strip(), p.rendimiento_base, p.unidad_salida, p.merma_pct))
                p.id = cur.lastrowid
                self._insertar_ingredientes(p)
        except sqlite3.IntegrityError:
            raise ValidationError(f"Ya existe un producto llamado '{p.nombre}'.")
        return p.id

    def _insertar_ingredientes(self, p: Producto) -> None:
        self.conn.executemany(
            "INSERT INTO ingredientes (producto_id, nombre, cantidad, unidad) VALUES (?,?,?,?)",
            [(p.id, i.nombre.strip().lower(), i.cantidad, i.unidad) for i in p.ingredientes])

    def _producto_desde_fila(self, fila) -> Producto:
        ings = self.conn.execute(
            "SELECT nombre, cantidad, unidad FROM ingredientes WHERE producto_id=? ORDER BY id", (fila["id"],)
        ).fetchall()
        return Producto(fila["nombre"], fila["categoria"], fila["rendimiento_base"], fila["unidad_salida"],
                        fila["merma_pct"], [Ingrediente(r["nombre"], r["cantidad"], r["unidad"]) for r in ings],
                        fila["id"])

    def obtener_producto(self, nombre: str) -> Optional[Producto]:
        fila = self.conn.execute("SELECT * FROM productos WHERE nombre=?", (nombre,)).fetchone()
        return self._producto_desde_fila(fila) if fila else None

    def obtener_producto_por_id(self, pid: int) -> Optional[Producto]:
        fila = self.conn.execute("SELECT * FROM productos WHERE id=?", (pid,)).fetchone()
        return self._producto_desde_fila(fila) if fila else None

    def listar_productos(self) -> List[Producto]:
        return [self._producto_desde_fila(f) for f in
                self.conn.execute("SELECT * FROM productos ORDER BY nombre").fetchall()]

    def actualizar_producto(self, p: Producto) -> None:
        if p.id is None:
            raise ValidationError("El producto no está guardado todavía.")
        p.validar()
        try:
            with self.conn:
                self.conn.execute(
                    "UPDATE productos SET nombre=?, categoria=?, rendimiento_base=?, unidad_salida=?, merma_pct=? "
                    "WHERE id=?", (p.nombre.strip(), p.categoria.strip(), p.rendimiento_base,
                                   p.unidad_salida, p.merma_pct, p.id))
                self.conn.execute("DELETE FROM ingredientes WHERE producto_id=?", (p.id,))
                self._insertar_ingredientes(p)
        except sqlite3.IntegrityError:
            raise ValidationError(f"Ya existe un producto llamado '{p.nombre}'.")

    def eliminar_producto(self, nombre: str) -> None:
        try:
            with self.conn:
                cur = self.conn.execute("DELETE FROM productos WHERE nombre=?", (nombre,))
        except sqlite3.IntegrityError:
            raise ValidationError(f"No se puede eliminar '{nombre}': tiene lotes asociados.")
        if cur.rowcount == 0:
            raise ValidationError(f"No existe el producto '{nombre}'.")

    # ---------------- Lotes ----------------
    def siguiente_codigo(self) -> str:
        n = self.conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM lotes").fetchone()[0]
        return f"L-{n:04d}"

    def guardar_lote(self, lote: Lote) -> int:
        lote.creado_en = datetime.now().isoformat(timespec="seconds")
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO lotes (codigo, producto_id, cantidad, estrategia, estado, creado_en) VALUES (?,?,?,?,?,?)",
                (lote.codigo, lote.producto.id, lote.cantidad, lote.estrategia, lote.estado.value, lote.creado_en))
            lote.id = cur.lastrowid
            self.conn.executemany(
                "INSERT INTO lote_ingredientes (lote_id, nombre, cantidad, unidad) VALUES (?,?,?,?)",
                [(lote.id, i.nombre, i.cantidad, i.unidad) for i in lote.ingredientes_requeridos])
            self.conn.execute(
                "INSERT INTO historial_estados (lote_id, estado_anterior, estado_nuevo, fecha) VALUES (?,?,?,?)",
                (lote.id, None, lote.estado.value, lote.creado_en))
        return lote.id

    def obtener_lote(self, codigo: str) -> Optional[Lote]:
        f = self.conn.execute("SELECT * FROM lotes WHERE codigo=?", (codigo,)).fetchone()
        if not f:
            return None
        ings = self.conn.execute("SELECT nombre, cantidad, unidad FROM lote_ingredientes WHERE lote_id=? ORDER BY id",
                                 (f["id"],)).fetchall()
        return Lote(f["codigo"], self.obtener_producto_por_id(f["producto_id"]), f["cantidad"], f["estrategia"],
                    [Ingrediente(r["nombre"], r["cantidad"], r["unidad"]) for r in ings],
                    EstadoLote(f["estado"]), f["id"], f["creado_en"])

    def listar_lotes(self) -> List[Dict]:
        filas = self.conn.execute(
            "SELECT l.codigo, p.nombre AS producto, l.cantidad, l.estrategia, l.estado, l.creado_en, "
            "r.cantidad_producida FROM lotes l JOIN productos p ON p.id=l.producto_id "
            "LEFT JOIN registros_produccion r ON r.lote_id=l.id ORDER BY l.id DESC").fetchall()
        return [dict(f) for f in filas]

    def registrar_cambio_estado(self, ev: EventoCambioEstado) -> None:
        f = self.conn.execute("SELECT id FROM lotes WHERE codigo=?", (ev.codigo_lote,)).fetchone()
        if not f:
            raise ValidationError(f"Lote inexistente: {ev.codigo_lote}")
        with self.conn:
            self.conn.execute("UPDATE lotes SET estado=? WHERE id=?", (ev.estado_nuevo, f["id"]))
            self.conn.execute(
                "INSERT INTO historial_estados (lote_id, estado_anterior, estado_nuevo, fecha) VALUES (?,?,?,?)",
                (f["id"], ev.estado_anterior, ev.estado_nuevo, ev.fecha))

    def historial_estados(self, codigo: Optional[str] = None) -> List[Dict]:
        sql = ("SELECT l.codigo, h.estado_anterior, h.estado_nuevo, h.fecha FROM historial_estados h "
               "JOIN lotes l ON l.id=h.lote_id")
        args = ()
        if codigo:
            sql += " WHERE l.codigo=?"
            args = (codigo,)
        return [dict(f) for f in self.conn.execute(sql + " ORDER BY h.id", args).fetchall()]

    def registrar_produccion(self, codigo: str, producida: int, observaciones: str = "") -> None:
        f = self.conn.execute("SELECT id FROM lotes WHERE codigo=?", (codigo,)).fetchone()
        if not f:
            raise ValidationError(f"Lote inexistente: {codigo}")
        try:
            with self.conn:
                self.conn.execute(
                    "INSERT INTO registros_produccion (lote_id, cantidad_producida, fecha, observaciones) VALUES (?,?,?,?)",
                    (f["id"], producida, datetime.now().isoformat(timespec="seconds"), observaciones))
        except sqlite3.IntegrityError:
            raise ValidationError("Ese lote ya tiene un registro de producción.")

    def estadisticas(self) -> Dict:
        por_estado = {r["estado"]: r["n"] for r in self.conn.execute(
            "SELECT estado, COUNT(*) AS n FROM lotes GROUP BY estado")}
        r = self.conn.execute(
            "SELECT COALESCE(SUM(r.cantidad_producida),0) AS producidas, COALESCE(SUM(l.cantidad),0) AS planeadas "
            "FROM registros_produccion r JOIN lotes l ON l.id=r.lote_id").fetchone()
        eficiencia = round(100 * r["producidas"] / r["planeadas"], 1) if r["planeadas"] else 0.0
        por_producto = {x["nombre"]: x["total"] for x in self.conn.execute(
            "SELECT p.nombre, SUM(r.cantidad_producida) AS total FROM registros_produccion r "
            "JOIN lotes l ON l.id=r.lote_id JOIN productos p ON p.id=l.producto_id GROUP BY p.nombre")}
        return {"total_lotes": sum(por_estado.values()), "lotes_por_estado": por_estado,
                "unidades_producidas": r["producidas"], "eficiencia_pct": eficiencia,
                "produccion_por_producto": por_producto}

    # ---------------- Inventario ----------------
    def agregar_insumo(self, nombre: str, cantidad: float, unidad: str) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO inventario_insumos (nombre, cantidad, unidad) VALUES (?,?,?) "
                "ON CONFLICT(nombre) DO UPDATE SET cantidad = cantidad + excluded.cantidad",
                (nombre.strip().lower(), cantidad, unidad))

    def inventario(self) -> Dict[str, Dict]:
        return {r["nombre"]: {"cantidad": r["cantidad"], "unidad": r["unidad"]}
                for r in self.conn.execute("SELECT * FROM inventario_insumos ORDER BY nombre")}
