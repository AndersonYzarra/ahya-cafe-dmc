"""Pruebas del servidor MCP de archivos: rutas bloqueadas y la herramienta buscar_texto."""
import asyncio
import importlib.util
import os
from pathlib import Path

import pytest
from mcp.server.mcpserver.exceptions import ToolError

_RUTA = Path(__file__).resolve().parent.parent / "mcp_servers" / "fs_server.py"
_spec = importlib.util.spec_from_file_location("fs_server", _RUTA)
fs_server = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fs_server)

RUTA_ABSOLUTA = "C:/Windows/win.ini" if os.name == "nt" else "/etc/passwd"
FUERA = "está fuera del proyecto"
PROTEGIDO = "es una carpeta o archivo protegido"


# --- Seguridad: rutas bloqueadas (usan la RAIZ real del proyecto) ---

@pytest.mark.parametrize(
    ("ruta", "motivo"),
    [
        ("../x", FUERA),
        ("docs/../../x", FUERA),
        (RUTA_ABSOLUTA, FUERA),
        (".env", PROTEGIDO),
        (".git/config", PROTEGIDO),
        ("data/cafe.db", PROTEGIDO),
    ],
)
def test_leer_archivo_bloquea_rutas_peligrosas(ruta, motivo):
    # match exige el "Acceso denegado" de _ruta_segura: un "no existe" no cuenta como bloqueo
    with pytest.raises(ToolError, match=f"Acceso denegado: .* {motivo}"):
        fs_server.leer_archivo(ruta)


def test_leer_archivo_permite_agents_md():
    assert "CaféDMC" in fs_server.leer_archivo("AGENTS.md")


# --- anotaciones y guardar_nota ---

def _herramientas():
    return {h.name: h for h in asyncio.run(fs_server.mcp.list_tools())}


@pytest.mark.parametrize(
    "nombre", ["listar_archivos", "leer_archivo", "contar_lineas", "buscar_texto"])
def test_herramientas_de_lectura_son_read_only(nombre):
    assert _herramientas()[nombre].annotations.read_only_hint is True


def test_guardar_nota_es_escritura_no_destructiva():
    anotaciones = _herramientas()["guardar_nota"].annotations
    assert anotaciones.read_only_hint is False
    assert anotaciones.destructive_hint is False


def test_guardar_nota_escribe_en_docs_notas(raiz):
    respuesta = fs_server.guardar_nota("idea-1", "Probar el resource adr://lista")

    assert respuesta == "Nota guardada en docs/notas/idea-1.md (30 caracteres)"
    assert (raiz / "docs/notas/idea-1.md").read_text(encoding="utf-8") == (
        "Probar el resource adr://lista")


@pytest.mark.parametrize(
    "nombre",
    ["../x", "a/b", "a\\b", "nota.md", "Nota", "con espacio", "", "x" * 41, "nota\n", ".env"],
)
def test_guardar_nota_rechaza_nombres_con_rutas_o_invalidos(raiz, nombre):
    with pytest.raises(ToolError, match="Nombre inválido"):
        fs_server.guardar_nota(nombre, "texto")
    assert not any(raiz.rglob("*"))  # no se creó nada


def test_guardar_nota_limite_de_5000_caracteres(raiz):
    assert fs_server.guardar_nota("justo", "a" * 5_000).endswith("(5000 caracteres)")
    with pytest.raises(ToolError, match="máximo es 5000"):
        fs_server.guardar_nota("larga", "a" * 5_001)
    assert not (raiz / "docs/notas/larga.md").exists()


def test_guardar_nota_rechaza_texto_vacio(raiz):
    with pytest.raises(ToolError, match="vacío"):
        fs_server.guardar_nota("vacia", "  \n")


def test_guardar_nota_no_sobrescribe(raiz):
    fs_server.guardar_nota("unica", "original")
    with pytest.raises(ToolError, match="ya existe"):
        fs_server.guardar_nota("unica", "otra cosa")
    assert (raiz / "docs/notas/unica.md").read_text(encoding="utf-8") == "original"


# --- resource adr://lista ---

def test_lista_adr_devuelve_los_nombres_reales():
    nombres = fs_server.lista_adr().splitlines()
    assert "0001-stack.md" in nombres
    assert nombres == sorted(nombres)


def test_lista_adr_solo_md_de_docs_adr(raiz):
    _escribir(raiz, "docs/adr/0002-b.md", "# B")
    _escribir(raiz, "docs/adr/0001-a.md", "# A")
    _escribir(raiz, "docs/adr/borrador.txt", "no es ADR")
    _escribir(raiz, "docs/otra.md", "fuera de adr")

    assert fs_server.lista_adr() == "0001-a.md\n0002-b.md"


def test_lista_adr_esta_registrado_como_resource():
    recursos = asyncio.run(fs_server.mcp.list_resources())
    adr = next(r for r in recursos if str(r.uri) == "adr://lista")
    assert adr.mime_type == "text/plain"


# --- buscar_texto (usa un proyecto falso en una carpeta temporal) ---

@pytest.fixture
def raiz(tmp_path, monkeypatch):
    """Proyecto falso en una carpeta temporal."""
    monkeypatch.setattr(fs_server, "RAIZ", tmp_path.resolve())
    return tmp_path


def _escribir(raiz: Path, relativa: str, texto: str) -> None:
    archivo = raiz / relativa
    archivo.parent.mkdir(parents=True, exist_ok=True)
    archivo.write_text(texto, encoding="utf-8")


def test_buscar_texto_devuelve_ruta_linea_y_texto(raiz):
    _escribir(raiz, "app/pedidos.py", "import x\n    def crear_pedido():\n")
    _escribir(raiz, "docs/notas.md", "# Notas\nEl PEDIDO se crea aquí\n")

    resultados = fs_server.buscar_texto("pedido")

    assert sorted(resultados) == [
        "app/pedidos.py:2: def crear_pedido():",
        "docs/notas.md:2: El PEDIDO se crea aquí",
    ]


def test_buscar_texto_ignora_otros_sufijos_y_carpetas_bloqueadas(raiz):
    _escribir(raiz, "visible.py", "secreto = 1\n")
    _escribir(raiz, "notas.txt", "secreto\n")
    _escribir(raiz, ".env", "secreto=1\n")
    _escribir(raiz, "data/datos.md", "secreto\n")
    _escribir(raiz, ".venv/lib/mod.py", "secreto\n")
    _escribir(raiz, ".git/info.md", "secreto\n")
    _escribir(raiz, "app/__pycache__/mod.py", "secreto\n")

    assert fs_server.buscar_texto("secreto") == ["visible.py:1: secreto = 1"]


def test_buscar_texto_corta_en_30_resultados(raiz):
    _escribir(raiz, "muchos.md", "cafe\n" * 50)

    resultados = fs_server.buscar_texto("cafe")

    assert len(resultados) == fs_server.MAX_RESULTADOS == 30
    assert resultados[-1] == "muchos.md:30: cafe"


def test_buscar_texto_rechaza_patron_vacio(raiz):
    with pytest.raises(ToolError):
        fs_server.buscar_texto("   ")
