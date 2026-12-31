# Revisión independiente de integración temporal — Rodrigo

## Dictamen

APPROVED para la integración local revisada. La clasificación registrada se
presenta en el navegador temporal y conserva T, K y la versión de regla.
Los artefactos anteriores sin clasificación se identifican como tales.
El dictamen cubre la implementación inspeccionada y la evidencia local indicada.

## Evidencia

- `pixel_temporal_resolver.classification_summary` resume las decisiones
  registradas. La ausencia de clasificación no se transforma en KNOWN.
- `temporal_navigator.TemporalNavigator.show_version` obtiene los bytes
  mediante `CaptureTimeline.read_version`, que verifica SHA-256 y PNG.
  Presenta el resumen y la evidencia de composición de la versión elegida.
- `pixel_projection.render_pixel_versions` consume el resolvedor productivo.
  Las pruebas del resolvedor cubren límites de validez, corte de conocimiento,
  igualdad, offsets y conflictos. El manifiesto conserva decisiones y versiones.
- `v5_observation` enlaza las versiones seleccionadas con
  `pixel_reconciliation.compare_versions`; la verificación de reconciliación
  recalcula las comparaciones y comprueba las referencias de versión.
- Ejecuté `PYTHONPATH=src python -m unittest tests.unit.test_pixel_temporal_resolver tests.unit.test_pixel_projection tests.unit.test_pixel_reconciliation tests.integration.test_temporal_projection.TemporalProjectionTests.test_reconcile_compares_real_browser_resource_versions`.
  Resultado 15 pruebas OK. El caso de integración usa Chromium y un servidor
  local, comprueba el resumen en Qt, la reconciliación, la recuperación de
  imágenes y la ausencia de capturas al navegar.

## Límites

El selector gráfico consulta estados registrados por corte de conocimiento;
no ofrece un editor general para evaluar cualquier par T/K. Las pruebas de
selección de T/K pasan por el resolvedor productivo. El caso de navegador
usa una fuente local y un reloj de prueba. No acredita puntualidad física,
captura externa futura ni aprobación humana. No repetí la suite completa.
