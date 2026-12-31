# ImplementaciÃ³n del contrato temporal

## Alcance

El Product Owner autorizÃ³ la implementaciÃ³n. Se extendiÃ³ el resolvedor existente
con clasificaciÃ³n KNOWN, INFERRED y UNKNOWN, versiÃ³n de regla y motivos de
selecciÃ³n o exclusiÃ³n. El manifiesto registra las decisiones en orden estable.
La reproducciÃ³n de manifiestos anteriores conserva su formato de decisiones.
No se modificÃ³ el planificador ni se incorporaron simulaciones.

## Evidencia

Comando: `PYTHONPATH=src python -m unittest tests.unit.test_pixel_temporal_resolver tests.unit.test_pixel_projection`
Resultado 11 pruebas, OK.

Comando: `PYTHONPATH=src python -m unittest tests.integration.test_temporal_projection tests.unit.test_pixel_reconciliation tests.unit.test_pixel_decomposition`
Resultado 30 pruebas, un fallo en
`test_reconciliation_preserves_factual_viewport_for_full_page_projection`.
La repeticiÃ³n aislada de ese caso pasÃ³. La causa del fallo intermitente no
quedÃ³ establecida. No se considera una regresiÃ³n completa aprobada.

## RevisiÃ³n

El dictamen previo de Rodrigo cubriÃ³ el contrato. La revisiÃ³n independiente
de la implementaciÃ³n permanece pendiente. No se declara PASS global.


## Corrección y regresión final

Se amplió el margen del fixture de navegador a 120 s y se avanzó su reloj
de prueba al objetivo para despachar sin esperas reales. La causa del primer
bloqueo no se confirmó retrospectivamente. Se corrigió una aserción auxiliar
que impedía probar bloqueos esperados y se explicitó el instante futuro en
la prueba de capas.

Rodrigo detectó WinError 32 al publicar metadata en Windows. Se añadieron
reintentos acotados para errores 32/33 en la publicación atómica. Se preserva
el error original si falla la limpieza del temporal. No se confirmó qué
proceso mantenía el archivo abierto.

- `PYTHONPATH=src python -m unittest tests.unit.test_v5_workspace`: 12 OK.
- `PYTHONPATH=src python -m unittest discover -s tests`: 345 OK, 321.547 s.
- Log local: `%TEMP%/tmo-regression-final.log`.
- Revisión de Rodrigo registrada en
  `docs/audits/RODRIGO_TEMPORAL_RESOLUTION_REVIEW.md`.
