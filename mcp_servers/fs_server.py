"""Servidor MCP de ARCHIVOS: el agente puede listar y leer archivos del proyecto, y guardar notas.

Seguridad (privilegio mínimo):
  - Solo dentro de la carpeta raíz del proyecto (bloquea ../ y rutas absolutas).
  - Nunca entrega secretos ni carpetas internas (.env, .git, .venv, data/).
  - Lectura con tamaño máximo. La única escritura es guardar_nota: solo crea archivos nuevos
    en docs/notas/, con nombre validado y texto de 5 000 caracteres como máximo.
IMPORTANTE: en un servidor stdio NO uses print(): stdout es el canal del protocolo.
"""
import logging
import os
import re
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

RAIZ = Path(os.environ.get("FS_RAIZ", Path(__file__).resolve().parent.parent)).resolve()
BLOQUEADOS = {".env", ".git", ".venv", "data", ".chroma", "logs", "__pycache__"}
MAX_BYTES = 100_000
SUFIJOS_BUSQUEDA = {".py", ".md"}
MAX_RESULTADOS = 30  # tope para no inundar el contexto del agente
NOTAS = "docs/notas"
NOMBRE_NOTA = re.compile(r"[a-z0-9-]{1,40}")  # sin puntos ni barras: imposible salir de NOTAS
MAX_NOTA = 5_000
SOLO_LECTURA = ToolAnnotations(read_only_hint=True)

logging.basicConfig(level=logging.INFO)  # los logs van a stderr, no a stdout
log = logging.getLogger("fs_server")

mcp = MCPServer("cafe-archivos", instructions=(
    "Lee archivos del proyecto CaféDMC. La única escritura es guardar_nota, solo en docs/notas/."
))


def _ruta_segura(relativa: str) -> Path:
    """Convierte una ruta relativa en absoluta y verifica que siga dentro de RAIZ."""
    destino = (RAIZ / relativa).resolve()
    if not destino.is_relative_to(RAIZ):
        raise ToolError(f"Acceso denegado: '{relativa}' está fuera del proyecto")
    if BLOQUEADOS & set(destino.relative_to(RAIZ).parts):
        raise ToolError(f"Acceso denegado: '{relativa}' es una carpeta o archivo protegido")
    return destino


@mcp.tool(annotations=SOLO_LECTURA)
def listar_archivos(carpeta: str = ".") -> list[str]:
    """Lista archivos y carpetas dentro de una carpeta del proyecto (ruta relativa)."""
    base = _ruta_segura(carpeta)
    if not base.is_dir():
        raise ToolError(f"'{carpeta}' no es una carpeta")
    log.info("listar_archivos %s", carpeta)
    return sorted(
        p.name + ("/" if p.is_dir() else "")
        for p in base.iterdir()
        if p.name not in BLOQUEADOS
    )


def _texto_seguro(ruta: str) -> str:
    """Lee un archivo del proyecto aplicando _ruta_segura y el límite MAX_BYTES."""
    archivo = _ruta_segura(ruta)
    if not archivo.is_file():
        raise ToolError(f"'{ruta}' no existe o no es un archivo")
    if archivo.stat().st_size > MAX_BYTES:
        raise ToolError(f"'{ruta}' supera {MAX_BYTES} bytes; pide una parte más pequeña")
    return archivo.read_text(encoding="utf-8", errors="replace")


@mcp.tool(annotations=SOLO_LECTURA)
def leer_archivo(ruta: str) -> str:
    """Devuelve el contenido de un archivo de texto del proyecto (ruta relativa)."""
    texto = _texto_seguro(ruta)
    log.info("leer_archivo %s", ruta)
    return texto


@mcp.tool(annotations=SOLO_LECTURA)
def contar_lineas(ruta: str) -> int:
    """Devuelve cuántas líneas tiene un archivo de texto del proyecto (ruta relativa)."""
    lineas = len(_texto_seguro(ruta).splitlines())
    log.info("contar_lineas %s -> %d", ruta, lineas)
    return lineas


@mcp.resource("adr://lista", mime_type="text/plain")
def lista_adr() -> str:
    """Nombres de las ADR (registros de decisiones de arquitectura) en docs/adr, uno por línea."""
    carpeta = _ruta_segura("docs/adr")
    nombres = sorted(p.name for p in carpeta.glob("*.md") if p.is_file())
    log.info("adr://lista -> %d", len(nombres))
    return "\n".join(nombres)


@mcp.tool(annotations=SOLO_LECTURA)
def buscar_texto(patron: str) -> list[str]:
    """Busca un texto (sin distinguir mayúsculas) en los .py y .md del proyecto.

    Devuelve hasta 30 coincidencias como "ruta:línea: texto". Si llegan 30, puede haber
    más: usa un patrón más específico.
    """
    if not patron.strip():
        raise ToolError("El patrón no puede estar vacío")
    buscado = patron.casefold()
    resultados: list[str] = []
    for archivo in RAIZ.rglob("*"):
        if archivo.suffix not in SUFIJOS_BUSQUEDA or not archivo.is_file():
            continue
        relativa = archivo.relative_to(RAIZ)
        if BLOQUEADOS & set(relativa.parts):
            continue
        # un enlace simbólico podría apuntar fuera del proyecto
        if not archivo.resolve().is_relative_to(RAIZ) or archivo.stat().st_size > MAX_BYTES:
            continue
        texto = archivo.read_text(encoding="utf-8", errors="replace")
        for numero, linea in enumerate(texto.splitlines(), start=1):
            if buscado in linea.casefold():
                resultados.append(f"{relativa.as_posix()}:{numero}: {linea.strip()[:200]}")
                if len(resultados) >= MAX_RESULTADOS:
                    log.info("buscar_texto %r -> %d (cortado)", patron, len(resultados))
                    return resultados
    log.info("buscar_texto %r -> %d", patron, len(resultados))
    return resultados


@mcp.tool(annotations=ToolAnnotations(
    read_only_hint=False,   # escribe en disco
    destructive_hint=False,  # solo crea archivos nuevos: nunca sobrescribe ni borra
    idempotent_hint=False,   # repetir la misma llamada falla porque la nota ya existe
    open_world_hint=False,   # no sale del proyecto
))
def guardar_nota(nombre: str, texto: str) -> str:
    """Guarda una nota nueva en docs/notas/<nombre>.md. No sobrescribe notas existentes.

    nombre: 1 a 40 caracteres en minúsculas, dígitos o guiones (sin extensión ni rutas).
    texto: de 1 a 5 000 caracteres.
    """
    if not NOMBRE_NOTA.fullmatch(nombre):
        raise ToolError(
            f"Nombre inválido: {nombre!r}. Usa de 1 a 40 caracteres a-z, 0-9 o '-', sin rutas")
    if not texto.strip():
        raise ToolError("El texto de la nota no puede estar vacío")
    if len(texto) > MAX_NOTA:
        raise ToolError(f"La nota tiene {len(texto)} caracteres; el máximo es {MAX_NOTA}")
    destino = _ruta_segura(f"{NOTAS}/{nombre}.md")  # segunda barrera, además del regex
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        with destino.open("x", encoding="utf-8") as f:  # "x": falla si ya existe
            f.write(texto)
    except FileExistsError:
        raise ToolError(f"La nota '{nombre}' ya existe; usa otro nombre") from None
    log.info("guardar_nota %s (%d caracteres)", nombre, len(texto))
    return f"Nota guardada en {NOTAS}/{nombre}.md ({len(texto)} caracteres)"


if __name__ == "__main__":
    import sys

    if "--http" in sys.argv:  # modo remoto: http://127.0.0.1:8765/mcp
        mcp.run(transport="streamable-http", host="127.0.0.1", port=8765)
    else:
        mcp.run()  # modo local: stdio