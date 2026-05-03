"""
watchdog_verifier.py
Agente verificador: validación cruzada de fuentes y detección de inconsistencias.
Compara afirmaciones entre múltiples fuentes y puntúa su confiabilidad.
"""

import re
from difflib import SequenceMatcher
from typing import List, Dict, Tuple
from urllib.parse import urlparse


# ---------------------------------------------------------------------------
# Dominios considerados de alta confianza (base extensible)
# ---------------------------------------------------------------------------

DOMINIOS_CONFIABLES = {
    "wikipedia.org",
    "britannica.com",
    "nature.com",
    "sciencedirect.com",
    "pubmed.ncbi.nlm.nih.gov",
    "arxiv.org",
    "scholar.google.com",
    "gov",     # dominios .gov
    "edu",     # dominios .edu
    "bbc.com",
    "reuters.com",
    "apnews.com",
}


def _puntaje_dominio(url: str) -> float:
    """
    Devuelve un puntaje de confianza (0.0 – 1.0) basado en el dominio.
    """
    try:
        hostname = urlparse(url).hostname or ""
    except Exception:
        return 0.0

    # TLD de gobierno o educación
    if hostname.endswith(".gov") or hostname.endswith(".edu"):
        return 1.0

    for dominio in DOMINIOS_CONFIABLES:
        if dominio in hostname:
            return 0.9

    return 0.5  # dominio desconocido = confianza media


def _similitud_textos(a: str, b: str) -> float:
    """Ratio de similitud entre dos fragmentos de texto (0.0 – 1.0)."""
    return SequenceMatcher(None, a[:500], b[:500]).ratio()


def _extraer_oraciones(texto: str) -> List[str]:
    """Divide el texto en oraciones usando puntuación básica."""
    oraciones = re.split(r"(?<=[.!?])\s+", texto.strip())
    return [o.strip() for o in oraciones if len(o.strip()) > 20]


# ---------------------------------------------------------------------------
# Interfaz principal del agente
# ---------------------------------------------------------------------------

def verificar(
    resultados: Dict[str, List[Dict[str, str]]],
    umbral_similitud: float = 0.4,
) -> Dict[str, List[Dict]]:
    """
    Realiza verificación cruzada sobre los resultados del investigador.

    Args:
        resultados: Salida de `investigador.investigar()`.
        umbral_similitud: Umbral mínimo para considerar dos fragmentos
                          como corroborantes entre sí.

    Returns:
        Dict {query: [{"url", "puntaje_dominio", "corroborado_por",
                       "oraciones_clave", "veredicto"}]}
    """
    reporte: Dict[str, List[Dict]] = {}

    for query, items in resultados.items():
        evaluados = []

        for idx, item in enumerate(items):
            url = item["url"]
            contenido = item["contenido"]
            puntaje_dominio = _puntaje_dominio(url)
            oraciones = _extraer_oraciones(contenido)[:5]

            # Comparar con el resto de fuentes
            corroborado_por: List[str] = []
            for otro_idx, otro_item in enumerate(items):
                if otro_idx == idx:
                    continue
                sim = _similitud_textos(contenido, otro_item["contenido"])
                if sim >= umbral_similitud:
                    corroborado_por.append(otro_item["url"])

            # Veredicto compuesto
            puntaje_total = puntaje_dominio * 0.6 + min(len(corroborado_por) * 0.2, 0.4)
            if puntaje_total >= 0.7:
                veredicto = "✅ CONFIABLE"
            elif puntaje_total >= 0.4:
                veredicto = "⚠️  REVISAR"
            else:
                veredicto = "❌ BAJA CONFIANZA"

            evaluados.append(
                {
                    "url": url,
                    "puntaje_dominio": round(puntaje_dominio, 2),
                    "puntaje_total": round(puntaje_total, 2),
                    "corroborado_por": corroborado_por,
                    "oraciones_clave": oraciones,
                    "veredicto": veredicto,
                }
            )

        # Ordenar de mayor a menor confianza
        evaluados.sort(key=lambda x: x["puntaje_total"], reverse=True)
        reporte[query] = evaluados

    return reporte


def resumen_verificacion(reporte: Dict[str, List[Dict]]) -> str:
    """Convierte el reporte de verificar() en texto legible para el orquestador."""
    lineas = []
    for query, items in reporte.items():
        lineas.append(f"### Verificación para: {query!r}")
        for item in items:
            lineas.append(
                f"  {item['veredicto']}  [{item['puntaje_total']:.2f}]  {item['url']}"
            )
            if item["corroborado_por"]:
                lineas.append(f"    ↳ Corroborado por: {', '.join(item['corroborado_por'][:2])}")
            if item["oraciones_clave"]:
                lineas.append(f"    ↳ Extracto: {item['oraciones_clave'][0][:150]}")
    return "\n".join(lineas)


def fuentes_confiables(reporte: Dict[str, List[Dict]]) -> List[str]:
    """Devuelve la lista de URLs con veredicto CONFIABLE de todo el reporte."""
    urls = []
    for items in reporte.values():
        for item in items:
            if "CONFIABLE" in item["veredicto"]:
                urls.append(item["url"])
    return list(dict.fromkeys(urls))  # eliminar duplicados preservando orden
