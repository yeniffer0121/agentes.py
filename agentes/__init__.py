"""
agentes/__init__.py
Exporta las funciones principales de cada agente para importación cómoda.
"""

from agentes.investigador import investigar, resumen_investigacion
from agentes.watchdog_verifier import verificar, resumen_verificacion, fuentes_confiables
from agentes.ejecutor_sandbox import ejecutar_codigo, ejecutar_comando, resumen_ejecucion

__all__ = [
    "investigar",
    "resumen_investigacion",
    "verificar",
    "resumen_verificacion",
    "fuentes_confiables",
    "ejecutar_codigo",
    "ejecutar_comando",
    "resumen_ejecucion",
]
