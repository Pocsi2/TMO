# Revisión independiente — Esteban

**Dictamen APPROVED para la evidencia local de Qt nativo y una captura con reloj físico.**
Revisión por agente de IA distinto del implementador. No constituye aprobación humana,
aceptación del ejecutable empaquetado ni certificación de puntualidad exacta.

## Evidencia inspeccionada

- `tests/integration/pixel_workspace_probe.py`: usa el plugin Windows, verifica
  la imagen de la proyección contra los píxeles del visor y comprueba que la
  navegación no agrega eventos ni invoca la captura. Su reconciliación usa
  reloj de pruebas avanzado, por lo que no mide puntualidad física.
- `tests/integration/physical_timing_probe.py`: usa SystemPhysicalClock, espera
  con reloj monotónico, consulta el planificador y despacha Playwright en un
  servidor loopback aislado. Verifica hash, dimensiones y ventana antes de
  eliminar el entorno temporal.
- `docs/audits/NATIVE_TIMING_VALIDATION.md` y
  `%TEMP%/tmo-physical-timing.json`: coinciden en objetivo
  03:29:45.821286 UTC, captura 03:29:48.402379 UTC del 31-12-2026,
  desviación +2.581093 s dentro de la ventana 03:29:35.821286 a
  03:30:15.821286 UTC. Una muestra; no se reprodujo el archivo físico eliminado.
  El JSON registra los eventos de solicitud, programación, vencimiento,
  reclamación, inicio, verificación y finalización.
- En el archivo local de `probe.json`, captura
  `179959e1-32d7-4587-b968-8d44248eb206`, se recalcularon los hashes de PNG
  y se decodificaron las imágenes a 1280 x 800. Proyección
  `b257d7b553341a03ec5502988fa08d46cc51ba49170b1b7ff5115253a97018c0`,
  fuente `4f7507e57586ccd3b639f4e8aed4dac4ad48e6dedcd11468c29a889008b1bafb`,
  observación `e07c584f2eb105469ec5052f12761506a66d5c609947e5d0d17454ccd55eb652`.
  El manifiesto registra dos regiones INFERRED, regla carry-forward/1 y
  tiempos de fuente, objetivo y conocimiento distintos. Se inspeccionó
  temporal-projection.png, que muestra el visor y su procedencia.
- El SHA-256 del ejecutable temporal coincide con BUILD_MANIFEST.json
  (`08bfd2967e9eaecef2964f19ef2cb511dbc73590d1460b6846f0285b9357b23f`).
  El manifiesto indica commit c3bced8710eee40f94e3f92b6421ea063f0abffa y
  árbol sucio antes y después. El hash del ejecutable no identifica por sí
  solo el contenido completo del árbol ni verifica todos los archivos del bundle.

## Reproducción

`PYTHONPATH=src python -m unittest tests.integration.test_pixel_workspace_native`
ejecutado por este revisor, 1 prueba OK en 13.522 s. Es una prueba local
aislada. Se inspeccionó la evidencia física conservada como JSON, sin repetir
la medición. La prueba de regresión completa de 346 casos consta en el informe
anterior del implementador y no se repitió en esta revisión.

## Límites y siguiente acción

La aceptación visual del ejecutable empaquetado queda NOT_RUN. También quedan
fuera de alcance la accesibilidad humana, los sitios externos y la distribución
de latencia bajo carga. Para ampliar el dictamen, abrir el bundle identificado
en un entorno aislado, comprobar su visor y navegador incluidos, y medir varias
capturas físicas conservando sus artefactos. La progresión requiere decisión
del Product Owner.
