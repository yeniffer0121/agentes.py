"""
ejecutor_sandbox.py
Agente ejecutor: ejecuta código Python en un subproceso aislado y captura
la salida estándar, errores y código de retorno.
"""

import subprocess
import sys
import tempfile
import textwrap
import time
from pathlib import Path
from typing import Dict


# ---------------------------------------------------------------------------
# Configuración de seguridad del sandbox
# ---------------------------------------------------------------------------

TIMEOUT_SEGUNDOS = 30  # tiempo máximo de ejecución
MAX_OUTPUT_BYTES = 50_000  # máximo de bytes capturados de stdout/stderr


# ---------------------------------------------------------------------------
# Interfaz principal del agente
# ---------------------------------------------------------------------------

def ejecutar_codigo(
    codigo: str,
    timeout: int = TIMEOUT_SEGUNDOS,
    variables_entorno: Dict[str, str] | None = None,
) -> Dict:
    """
    Ejecuta `codigo` Python en un subproceso aislado.

    Args:
        codigo: Cadena con el código Python a ejecutar.
        timeout: Segundos máximos de ejecución antes de terminar el proceso.
        variables_entorno: Variables de entorno adicionales para el proceso hijo.

    Returns:
        Dict con las claves:
            - ``stdout``   : salida estándar capturada (str)
            - ``stderr``   : salida de error capturada (str)
            - ``codigo_retorno``: entero (0 = éxito)
            - ``tiempo_seg``: tiempo de ejecución en segundos
            - ``exito``    : bool (True si codigo_retorno == 0 y sin timeout)
            - ``timeout``  : bool (True si el proceso fue terminado por tiempo)
    """
    # Escribir el código en un archivo temporal
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False, encoding="utf-8"
    ) as tmp:
        tmp.write(textwrap.dedent(codigo))
        ruta_script = Path(tmp.name)

    resultado = {
        "stdout": "",
        "stderr": "",
        "codigo_retorno": -1,
        "tiempo_seg": 0.0,
        "exito": False,
        "timeout": False,
    }

    inicio = time.monotonic()
    try:
        proc = subprocess.run(
            [sys.executable, str(ruta_script)],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=variables_entorno,
        )
        resultado["stdout"] = proc.stdout[:MAX_OUTPUT_BYTES]
        resultado["stderr"] = proc.stderr[:MAX_OUTPUT_BYTES]
        resultado["codigo_retorno"] = proc.returncode
        resultado["exito"] = proc.returncode == 0
    except subprocess.TimeoutExpired:
        resultado["timeout"] = True
        resultado["stderr"] = f"[TIMEOUT] El código no terminó en {timeout} segundos."
    except Exception as exc:
        resultado["stderr"] = f"[ERROR del ejecutor]: {exc}"
    finally:
        resultado["tiempo_seg"] = round(time.monotonic() - inicio, 3)
        ruta_script.unlink(missing_ok=True)

    return resultado


def ejecutar_comando(
    comando: str,
    timeout: int = TIMEOUT_SEGUNDOS,
) -> Dict:
    """
    Ejecuta un comando de shell arbitrario (no Python) y captura su salida.

    ⚠️  Usar con precaución. Validar `comando` antes de llamar esta función
    para evitar inyección de comandos.

    Args:
        comando: Comando a ejecutar (se pasa a /bin/sh -c).
        timeout: Segundos máximos de ejecución.

    Returns:
        Mismo formato que `ejecutar_codigo`.
    """
    resultado = {
        "stdout": "",
        "stderr": "",
        "codigo_retorno": -1,
        "tiempo_seg": 0.0,
        "exito": False,
        "timeout": False,
    }

    inicio = time.monotonic()
    try:
        proc = subprocess.run(
            comando,
            shell=True,  # noqa: S602
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        resultado["stdout"] = proc.stdout[:MAX_OUTPUT_BYTES]
        resultado["stderr"] = proc.stderr[:MAX_OUTPUT_BYTES]
        resultado["codigo_retorno"] = proc.returncode
        resultado["exito"] = proc.returncode == 0
    except subprocess.TimeoutExpired:
        resultado["timeout"] = True
        resultado["stderr"] = f"[TIMEOUT] El comando no terminó en {timeout} segundos."
    except Exception as exc:
        resultado["stderr"] = f"[ERROR del ejecutor]: {exc}"
    finally:
        resultado["tiempo_seg"] = round(time.monotonic() - inicio, 3)

    return resultado


def resumen_ejecucion(resultado: Dict) -> str:
    """Formatea el resultado de ejecución como texto legible."""
    estado = "✅ ÉXITO" if resultado["exito"] else ("⏱ TIMEOUT" if resultado["timeout"] else "❌ ERROR")
    lineas = [
        f"Estado : {estado}  (ret={resultado['codigo_retorno']}, {resultado['tiempo_seg']}s)",
    ]
    if resultado["stdout"]:
        lineas.append(f"STDOUT :\n{resultado['stdout'][:1000]}")
    if resultado["stderr"]:
        lineas.append(f"STDERR :\n{resultado['stderr'][:500]}")
    return "\n".join(lineas)
