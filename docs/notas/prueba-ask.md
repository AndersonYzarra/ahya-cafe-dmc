# Prueba de la regla ask

Esta escritura pidió confirmación antes de ejecutarse.

- Herramienta: `guardar_nota` de cafe-archivos (anotada como no destructiva).
- Regla activa en `.claude/settings.local.json`:
  `"permissions": {"ask": ["mcp__cafe-archivos__guardar_nota"]}`.
- Modo de la sesión: auto mode. Sin la regla, la nota `prueba-saga` se guardó sin preguntar;
  con la regla, Claude Code pide permiso en cada llamada a `guardar_nota`.
