"""
orquestador.py
Motor de orquestación multi-agente basado en AutoGen GroupChat.
Conecta al Investigador, Watchdog y Ejecutor en una conversación grupal
guiada por un agente UserProxy que representa el usuario/tarea.
"""

import os
from typing import List

import autogen

from agentes.investigador import investigar, resumen_investigacion
from agentes.watchdog_verifier import verificar, resumen_verificacion
from agentes.ejecutor_sandbox import ejecutar_codigo, resumen_ejecucion


# ---------------------------------------------------------------------------
# Configuración del modelo LLM
# ---------------------------------------------------------------------------

def _llm_config() -> dict:
    """
    Construye la configuración del LLM desde variables de entorno.
    Soporta OpenAI y Azure OpenAI.
    """
    api_key = os.getenv("OPENAI_API_KEY", "")
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    config_list = [{"model": model, "api_key": api_key}]

    # Soporte opcional para Azure OpenAI
    azure_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "")
    if azure_endpoint:
        config_list = [
            {
                "model": model,
                "api_key": api_key,
                "base_url": azure_endpoint,
                "api_type": "azure",
                "api_version": os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01"),
            }
        ]

    return {
        "config_list": config_list,
        "cache_seed": None,  # deshabilitar caché para mayor frescura
        "temperature": 0.2,
    }


# ---------------------------------------------------------------------------
# Definición de los agentes AutoGen
# ---------------------------------------------------------------------------

def _crear_agentes(llm_config: dict):
    """Crea y devuelve los cuatro agentes del sistema."""

    # ── Agente Investigador ─────────────────────────────────────────────────
    investigador = autogen.AssistantAgent(
        name="Investigador",
        system_message=(
            "Eres el agente de investigación. Tu tarea es identificar las consultas "
            "de búsqueda necesarias para resolver el problema, llamar a la función "
            "`investigar()` con esas consultas y presentar un resumen claro de los "
            "resultados obtenidos. Sé conciso y orientado a los hechos."
        ),
        llm_config=llm_config,
    )

    # ── Agente Watchdog / Verificador ───────────────────────────────────────
    watchdog = autogen.AssistantAgent(
        name="Watchdog",
        system_message=(
            "Eres el agente de verificación. Recibes los resultados de investigación "
            "y aplicas `verificar()` para evaluar la confiabilidad de cada fuente. "
            "Detecta contradicciones, señala fuentes poco confiables y selecciona "
            "solo la información validada para el siguiente paso."
        ),
        llm_config=llm_config,
    )

    # ── Agente Ejecutor ─────────────────────────────────────────────────────
    ejecutor = autogen.AssistantAgent(
        name="Ejecutor",
        system_message=(
            "Eres el agente ejecutor de código. Cuando el problema requiera cálculos, "
            "transformaciones de datos o pruebas de código, escribe el snippet Python "
            "apropiado, llama a `ejecutar_codigo()` y reporta el resultado (stdout, "
            "stderr, código de retorno). No ejecutes código que no sea estrictamente "
            "necesario."
        ),
        llm_config=llm_config,
    )

    # ── UserProxy (representa al usuario y ejecuta funciones) ───────────────
    user_proxy = autogen.UserProxyAgent(
        name="Usuario",
        human_input_mode="NEVER",  # cambiar a "TERMINATE" para revisión manual
        max_consecutive_auto_reply=10,
        is_termination_msg=lambda msg: "TAREA_COMPLETADA" in (msg.get("content") or ""),
        code_execution_config=False,  # la ejecución la gestiona ejecutor_sandbox
    )

    return investigador, watchdog, ejecutor, user_proxy


# ---------------------------------------------------------------------------
# Registro de funciones en los agentes
# ---------------------------------------------------------------------------

def _registrar_funciones(
    investigador, watchdog, ejecutor, user_proxy, llm_config: dict
):
    """Vincula las funciones Python con los agentes AutoGen."""

    # investigar()
    autogen.register_function(
        investigar,
        caller=investigador,
        executor=user_proxy,
        name="investigar",
        description=(
            "Realiza búsquedas web en paralelo y extrae el contenido de las páginas. "
            "Recibe una lista de strings `queries` y devuelve un dict con los resultados."
        ),
    )

    # verificar()
    autogen.register_function(
        verificar,
        caller=watchdog,
        executor=user_proxy,
        name="verificar",
        description=(
            "Verifica y puntúa la confiabilidad de los resultados de investigación. "
            "Recibe el dict `resultados` de `investigar()` y devuelve un reporte de "
            "validación por fuente."
        ),
    )

    # ejecutar_codigo()
    autogen.register_function(
        ejecutar_codigo,
        caller=ejecutor,
        executor=user_proxy,
        name="ejecutar_codigo",
        description=(
            "Ejecuta un snippet de código Python en un subproceso aislado y devuelve "
            "stdout, stderr y código de retorno. Recibe `codigo` (str) y opcionalmente "
            "`timeout` (int, segundos)."
        ),
    )


# ---------------------------------------------------------------------------
# Interfaz principal del orquestador
# ---------------------------------------------------------------------------

def orquestar(situacion: str, max_rondas: int = 20) -> str:
    """
    Lanza la sesión de GroupChat para resolver `situacion`.

    Args:
        situacion: Descripción del problema o tarea a resolver.
        max_rondas: Número máximo de turnos en el GroupChat.

    Returns:
        Resumen textual de la conversación completa.
    """
    llm_config = _llm_config()
    investigador, watchdog, ejecutor, user_proxy = _crear_agentes(llm_config)
    _registrar_funciones(investigador, watchdog, ejecutor, user_proxy, llm_config)

    # Crear GroupChat con los cuatro participantes
    group_chat = autogen.GroupChat(
        agents=[user_proxy, investigador, watchdog, ejecutor],
        messages=[],
        max_round=max_rondas,
        speaker_selection_method="auto",
    )

    manager = autogen.GroupChatManager(
        groupchat=group_chat,
        llm_config=llm_config,
    )

    # Iniciar la conversación
    user_proxy.initiate_chat(
        manager,
        message=(
            f"Gran Situación a resolver:\n\n{situacion}\n\n"
            "Pasos sugeridos:\n"
            "1. Investigador: identifica las búsquedas necesarias y llama a `investigar()`.\n"
            "2. Watchdog: verifica los resultados con `verificar()` y descarta fuentes dudosas.\n"
            "3. Ejecutor: si se requiere código, ejecútalo con `ejecutar_codigo()`.\n"
            "4. Cualquier agente puede escribir TAREA_COMPLETADA al terminar.\n"
        ),
    )

    # Recopilar el historial de mensajes como resumen
    mensajes = group_chat.messages
    resumen_lineas = []
    for msg in mensajes:
        nombre = msg.get("name", msg.get("role", "desconocido"))
        contenido = (msg.get("content") or "")[:500]
        resumen_lineas.append(f"[{nombre}]: {contenido}")

    return "\n".join(resumen_lineas)
