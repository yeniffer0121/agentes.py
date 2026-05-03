"""
investigador.py
Agente investigador: búsqueda paralela y web scraping.
Usa ThreadPoolExecutor para lanzar múltiples búsquedas en paralelo y
BeautifulSoup para extraer contenido de páginas web.
"""

import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict

import requests
from bs4 import BeautifulSoup


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; AgentBot/1.0; +https://github.com/yeniffer0121/agentes.py)"
    )
}
TIMEOUT = 10  # seconds per request


# ---------------------------------------------------------------------------
# Helpers de scraping
# ---------------------------------------------------------------------------

def _fetch_page(url: str) -> str:
    """Descarga el HTML de una URL y devuelve el texto visible."""
    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        # Eliminar scripts y estilos
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        return soup.get_text(separator=" ", strip=True)
    except Exception as exc:
        return f"[ERROR al obtener {url}]: {exc}"


def _search_duckduckgo(query: str, max_results: int = 5) -> List[str]:
    """
    Búsqueda ligera usando la API HTML de DuckDuckGo (sin API key).
    Devuelve una lista de URLs relevantes.
    """
    search_url = "https://html.duckduckgo.com/html/"
    try:
        resp = requests.post(
            search_url,
            data={"q": query},
            headers=HEADERS,
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        links = []
        for a in soup.select("a.result__url"):
            href = a.get("href", "")
            if href.startswith("http"):
                links.append(href)
            if len(links) >= max_results:
                break
        return links
    except Exception as exc:
        return [f"[ERROR en búsqueda DuckDuckGo]: {exc}"]


# ---------------------------------------------------------------------------
# Interfaz principal del agente
# ---------------------------------------------------------------------------

def investigar(
    queries: List[str],
    max_results_por_query: int = 3,
    max_workers: int = 4,
) -> Dict[str, List[Dict[str, str]]]:
    """
    Lanza búsquedas en paralelo para cada query y hace scraping de los
    resultados. Devuelve un dict {query: [{url, contenido}, ...]}.

    Args:
        queries: Lista de cadenas de búsqueda.
        max_results_por_query: Número máximo de URLs a scrapear por query.
        max_workers: Hilos concurrentes para scraping.

    Returns:
        Diccionario con los resultados agrupados por query.
    """
    resultados: Dict[str, List[Dict[str, str]]] = {}

    def _procesar_query(query: str) -> tuple[str, List[Dict[str, str]]]:
        urls = _search_duckduckgo(query, max_results=max_results_por_query)
        items = []
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            future_to_url = {pool.submit(_fetch_page, url): url for url in urls}
            for future in as_completed(future_to_url):
                url = future_to_url[future]
                contenido = future.result()
                items.append({"url": url, "contenido": contenido[:2000]})
        return query, items

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(_procesar_query, q): q for q in queries}
        for future in as_completed(futures):
            query, items = future.result()
            resultados[query] = items

    return resultados


# ---------------------------------------------------------------------------
# Función de resumen compacto para el orquestador
# ---------------------------------------------------------------------------

def resumen_investigacion(resultados: Dict[str, List[Dict[str, str]]]) -> str:
    """Convierte los resultados de investigar() en un texto plano resumido."""
    lineas = []
    for query, items in resultados.items():
        lineas.append(f"### Resultados para: {query!r}")
        for i, item in enumerate(items, 1):
            snippet = re.sub(r"\s+", " ", item["contenido"])[:300]
            lineas.append(f"  [{i}] {item['url']}\n      {snippet}…")
    return "\n".join(lineas)
