"""
main.py
Punto de entrada del sistema multi-agente.
Pasa la "Gran Situación" al orquestador y muestra el resultado.

Uso:
    python main.py
    python main.py "Describe los últimos avances en fusión nuclear"
"""

import sys

from core.orquestador import orquestar


# ---------------------------------------------------------------------------
# Gran Situación por defecto (editar aquí o pasar como argumento)
# ---------------------------------------------------------------------------

SITUACION_DEFAULT = (
    "Necesito un informe breve y verificado sobre el estado actual "
    "de la inteligencia artificial generativa en 2025: "
    "principales modelos, casos de uso industriales y riesgos conocidos."
)


def main():
    # Aceptar situación desde la línea de comandos o usar la default
    if len(sys.argv) > 1:
        situacion = " ".join(sys.argv[1:])
    else:
        situacion = SITUACION_DEFAULT

    print("=" * 70)
    print("🤖  SISTEMA MULTI-AGENTE  —  Gran Situación:")
    print("=" * 70)
    print(situacion)
    print("=" * 70)
    print()

    resultado = orquestar(situacion)

    print()
    print("=" * 70)
    print("📋  RESUMEN DE LA CONVERSACIÓN")
    print("=" * 70)
    print(resultado)


if __name__ == "__main__":
    main()
