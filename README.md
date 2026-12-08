# La derrota del dictador General P. Tardo

Simulador 2D de defensa estratégica de corredores desarrollado en **Python** con **Pygame**, para el curso de **Estructuras de Datos** (Universidad de Caldas).

---

## Requisitos

- **Python 3.10 o superior** (probado en Python 3.11)
- **Pygame 2.x**
- **Tkinter** (incluido por defecto en Python en Windows y macOS; en Ubuntu/Debian instalar con `sudo apt install python3-tk`)

---

## Instalación

```bash
# 1. Clonar el repositorio
git clone https://github.com/Jacobo-G-M/General-P.Tardo.git
cd General-P.Tardo

# 2. (Opcional) Crear y activar un entorno virtual
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate

# 3. Instalar Pygame
pip install pygame
```

---

## Ejecución

```bash
python main.py
```

Al abrir la aplicación, haz clic en **Cargar Escenario JSON** y selecciona uno de los archivos de escenario desde el explorador de archivos.

También puedes pasar argumentos opcionales por consola si lo prefieres:

```bash
python main.py --scenario scenarios/corridor_alpha_basic.json
```

---

## Escenarios incluidos

En la carpeta `scenarios/` se incluyen dos archivos JSON de prueba con distinta complejidad:

- `scenarios/corridor_alpha_basic.json` — escenario básico.
- `scenarios/operation_warshall_advanced.json` — escenario avanzado.

---

## Controles rápidos

- **Rueda del ratón:** acercar / alejar el mapa.
- **Clic derecho (arrastrando):** mover la cámara.
- **Clic izquierdo:** seleccionar torres, puentes o corredores para inspeccionarlos.
- **`Espacio`:** confirmar planificación / pausar o reanudar la simulación.
- **`R`:** centrar nuevamente el mapa.

---

## Integrantes

- **@juanchit300y-art**
- **@Jacobo-G-M**
- **Juan Esteban Ortiz Rodríguez (@Juanes395)**
