"""Imágenes de la interfaz: fotografías de Unsplash (Licencia Unsplash: uso libre).

Se cargan por enlace directo desde el navegador. Si no hay conexión o el enlace falla,
la interfaz muestra un fondo de color neutro (nunca se rompe).
Las URL y autores se tomaron de las páginas oficiales de cada fotografía en unsplash.com.
"""
from __future__ import annotations

from typing import Optional

IMAGENES = {
    "galletas": {
        "url": "https://images.unsplash.com/photo-1464195244916-405fa0a82545",
        "autor": "Jade Wulfraat",
        "pagina": "https://unsplash.com/photos/shallow-focus-photography-of-cookies-on-bowl-with-towel-Wo_JUaWp7Dg",
    },
    "salsa": {
        "url": "https://images.unsplash.com/photo-1444952483853-7c36e902e722",
        "autor": "Geo Darwin",
        "pagina": "https://unsplash.com/photos/three-tomatoes-beside-garlic-zdunBSAi3P0",
    },
    "yogur": {
        "url": "https://images.unsplash.com/photo-1743356629113-f6696bbb4453",
        "autor": "Hannah Busing",
        "pagina": "https://unsplash.com/photos/berries-and-strawberries-are-in-a-white-bowl-guY-yGzclao",
    },
}

# Palabras del nombre de un producto -> imagen (así los clones heredan la foto del original)
PALABRAS = {"galleta": "galletas", "avena": "galletas", "salsa": "salsa", "tomate": "salsa",
            "yogur": "yogur", "yogurt": "yogur"}

FONDO_NEUTRO = "linear-gradient(135deg,#475569,#334155)"


def clave_imagen(nombre_producto: str) -> Optional[str]:
    nombre = (nombre_producto or "").lower()
    for palabra, clave in PALABRAS.items():
        if palabra in nombre:
            return clave
    return None


def url_imagen(clave: str, ancho: int = 800) -> str:
    return f"{IMAGENES[clave]['url']}?auto=format&fit=crop&w={ancho}&q=70"


def estilo_fondo(clave: Optional[str], ancho: int = 800) -> str:
    """Valor CSS `background`: foto con degradado neutro de respaldo."""
    if clave is None:
        return "background:" + FONDO_NEUTRO
    return "background-image:url('" + url_imagen(clave, ancho) + "')," + FONDO_NEUTRO


def creditos_html() -> str:
    enlaces = ", ".join(
        '<a href="' + d["pagina"] + '" target="_blank" rel="noopener">' + d["autor"] + "</a>"
        for d in IMAGENES.values())
    return ('<div class="fa-credits">Fotografías: ' + enlaces +
            ' en <a href="https://unsplash.com" target="_blank" rel="noopener">Unsplash</a> '
            "(Licencia Unsplash).</div>")
