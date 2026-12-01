# Fábrica de alimentos — Sistema inteligente de gestión y producción

Aplicación en Python que administra y simula la producción de una pequeña fábrica de alimentos:
productos, lotes, cálculo de ingredientes, estados de producción, notificaciones, proveedores,
historial y estadísticas. Interfaz Gradio + CSS, persistencia SQLite y seis patrones de diseño GoF.

Proyecto final de Ingeniería de Software. Productos iniciales: Galletas de avena, Salsa de tomate y Yogur natural.

## Estructura del repositorio

    fabrica_alimentos/
    ├── app.py                         Interfaz Gradio + CSS (solo conecta componentes)
    ├── demo_patrones.py               Demostración ejecutable de los 6 patrones
    ├── Fabrica_Alimentos_Colab.ipynb  Notebook de Google Colab (celdas 1 a 7)
    ├── requirements.txt               gradio, pytest
    ├── pytest.ini
    ├── fabrica/
    │   ├── models.py                  Dominio: Producto, Ingrediente, Lote, estados, validaciones
    │   ├── database.py                Repositorio SQLite (7 tablas, CRUD)
    │   ├── ui_logic.py                PanelController y CSS (sin dependencia de Gradio)
    │   ├── assets.py                  Imágenes de la interfaz (Unsplash)
    │   └── patterns/
    │       ├── prototype.py           Creacional  - Prototype
    │       ├── factory.py             Creacional  - Factory Method
    │       ├── strategy.py            Comportamiento - Strategy
    │       ├── observer.py            Comportamiento - Observer
    │       ├── adapter.py             Estructural - Adapter
    │       └── facade.py              Estructural - Facade
    ├── tests/                         68 pruebas (unittest, compatibles con pytest)
    └── docs/
        ├── uml/                       12 diagramas UML (.mmd fuente Mermaid + .png)
        ├── Presentacion_Fabrica_Alimentos.pptx
        └── GUION_Y_PREGUNTAS.md       Guion por diapositiva y preguntas del docente

## Instalación y ejecución

    pip install -r requirements.txt
    python -m pytest -v                          # o: python -m unittest discover -s tests -t .
    python demo_patrones.py                      # demostración de los 6 patrones
    python app.py                                # abre la interfaz Gradio

La base `fabrica.db` se crea sola al iniciar la aplicación (mecanismo de inicialización en
`Repositorio.__init__`, que ejecuta el esquema y siembra los 3 productos iniciales).
No se versiona el archivo de base de datos.

### Google Colab

Abra `Fabrica_Alimentos_Colab.ipynb` y ejecute las celdas en orden (1 a 7). La celda 2 acepta el .zip
del proyecto o la clonación del repositorio.

## Patrones de diseño

| Categoría | Patrón | Módulo | Rol en el sistema |
|---|---|---|---|
| Creacional | Prototype | `patterns/prototype.py` | Clonar y personalizar productos sin alterar el original (deepcopy) |
| Creacional | Factory Method | `patterns/factory.py` | Crear los productos iniciales mediante creadores concretos |
| Comportamiento | Strategy | `patterns/strategy.py` | Tres algoritmos de cálculo: proporcional, merma y tandas |
| Comportamiento | Observer | `patterns/observer.py` | Notificar cada cambio de estado del lote (consola, alertas, persistencia) |
| Estructural | Adapter | `patterns/adapter.py` | Normalizar proveedores JSON (kg, l) y CSV (g) a g/ml |
| Estructural | Facade | `patterns/facade.py` | `FabricaFacade`: interfaz única para la interfaz gráfica |

## Pruebas

68 pruebas en `tests/`: productos, Prototype, Factory Method, Strategy, Observer, Adapter, Facade,
persistencia, controlador de la interfaz y requisitos no funcionales (rendimiento, integridad,
inyección SQL, mantenibilidad). Incluyen casos positivos y negativos.

## Publicar en GitHub

    git init
    git add .
    git commit -m "Proyecto final: fábrica de alimentos"
    git branch -M main
    # Cree un repositorio vacío en github.com (botón New) y copie la URL que GitHub le muestre:
    git remote add origin <URL-DE-SU-REPOSITORIO>
    git push -u origin main

Después reemplace `TU_USUARIO/TU_REPO` en la celda 2 del notebook (opción B) por la ruta real.

## Créditos

Fotografías de la interfaz: Unsplash (Licencia Unsplash); autores en `fabrica/assets.py`.
