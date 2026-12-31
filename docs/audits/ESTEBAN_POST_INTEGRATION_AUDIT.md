# Revisión independiente de Esteban — incidente de proyección

## Dictamen

PARTIAL_INTEGRATION. Revisión por agente IA independiente, de solo lectura.
El runtime ejecutó resolución temporal determinista de conservación y composición
raster. No consta un descubrimiento o ejecución de un modelo de foresight distinto
de la regla carry-forward. La igualdad de píxeles es legítima en esta regla y
no demuestra por sí sola copia directa. No se ha acreditado un fallback.

## Evidencia y alcance

Captura 9fd14cee-b622-46f7-867c-bf0dc8613f53 en
C:/Users/HP/AppData/Local/TMO-projection-exports/d3a2ccdc-5d3c-44d6-81f7-afcf2d218935.
SQLite abierto en modo lectura y manifiesto e imágenes leídos sin navegar.
La solicitud fue creada 2026-12-31T03:39:13.062495Z con objetivo
2027-01-01T20:00:00Z. La hora local de Windows tenía UTC-06:00.
El campo local_target no se proporcionó en la llamada directa.

La secuencia de eventos V5 registra solicitud, reconstrucción solicitada,
V5CaptureScheduled (secuencia 3), resolución, fuente iniciada y completada,
entradas resueltas, artefacto escrito y verificado, reconstrucción completada
(secuencia 12) y V5ObservationCancelled (secuencia 13). El script del
implementador llamó submit con autorización true y estrategia explícita, ejecutó
ReconstructionWorker.run y finalmente canceló la observación. No hubo envío
desde GUI ni fallo de registro del planificador. No hay observación futura
completada. La cancelación deliberada explica la ausencia de programación activa
al final. La salida publicada afirmó correctamente que no quedó programada.

## Camino de ejecución

- Entrada real del incidente: llamada directa a CapturePipeline.submit en el
  script del implementador. src/tmo/application/v5_pipeline.py:32 valida URL,
  objetivo y autorización, persiste petición y registra observación (:122).
  La GUI tiene ruta distinta, v5_workspace.py:220 y create_request, que elige
  carry-forward para PROJECT_AND_SCHEDULE. No se ejecutó esa ruta aquí.
- v5_worker.py ReconstructionWorker.run llama SnapshotReconstruction.perform
  (v5_reconstruction.py:35), que dirige la estrategia a carry_forward (:89).
  El servicio abre Chromium autorizado y verifica fuente. El evento
  SourceCompleted y source.png vinculan la captura 03:39:20.798456Z.
- v5_reconstruction.py:179 llama create_pixel_projection. En
  pixel_projection.py:72 extrae dos regiones rectangulares de la imagen y
  registra versiones con intervalos abiertos. render_pixel_versions (:38)
  llama resolve_versions (pixel_temporal_resolver.py:82), usando T y K.
  Las dos versiones resultan INFERRED con regla carry-forward/1. No existe
  selección de un modelo de escenarios en este camino.
- temporal_compositor.py:44 ejecuta compose desde pixel_projection.py:52.
  El raster registra REUSED y orden de pintura de ambas regiones. El servicio
  persiste y verifica los PNG y el manifiesto. El evento InputsResolved enlaza
  composición; ArtifactVerified precede ReconstructionCompleted.
- cancel_observation (v5_pipeline.py:177) registró la cancelación después
  de finalizar la proyección. No se lanzó un nuevo trabajo de observación.

## Verificación material

composition_manifest.json registra source_observed_at_utc
2026-12-31T03:39:20.798456+00:00, known_at_utc 03:39:21.345220Z y
projection_created_at_utc 03:39:24.075272Z. Dos regiones INFERRED, ambas
REUSED, dimensiones 1280 x 4000. source.png SHA-256
c7ce9e674b1f5db43eddd6c7f77f2660aa072cb604a052bf28beaa4ed1ebc999;
projection.png SHA-256
26acc36d3d7f3248a353549d456657f339c537287ee79063ec0686d23e2ac786.
Ambos archivos coinciden con sus hashes declarados. El manifiesto declara
pixel_comparison.equal=true y el mismo hash RGBA normalizado. Estos hechos
prueban conservación y composición, sin proporcionar información factual
del sitio en el objetivo futuro. No se repitió la composición ni se abrió red.

## Matriz de mecanismos

| Capacidad | Estado en el incidente |
|---|---|
| Coordenadas e intervalos | INVOKED_AT_RUNTIME; T, K y [desde,hasta) |
| Conocimiento bitemporal | INVOKED_AT_RUNTIME; corte de registro y observación |
| Simulación temporal | NOT_IMPLEMENTED en esta ruta; excluida del contrato aprobado |
| Transiciones temporales | INVOKED_AT_RUNTIME para eventos de ciclo; no transición de escena inferida |
| Regiones versionadas | INVOKED_AT_RUNTIME; dos recortes de la fuente |
| Resolución de escena | INVOKED_AT_RUNTIME para selección por regla; no modelo de foresight autónomo |
| Composición determinista | INVOKED_AT_RUNTIME; dos regiones pintadas |
| Dependencias causales | IMPLEMENTED en compositor; no dependencias adicionales acreditadas para estas regiones |
| Manifiesto reproducible | INVOKED_AT_RUNTIME; versiones, decisiones, hashes y reglas |

Las pruebas previas de resolvedor y composición existen, pero no se ejecutaron
en esta revisión. El estado VERIFIED_BY_TEST no se infiere de documentación.
No se observó carga del Knowledge Pool como código ejecutable. Sus conceptos
se materializan parcialmente en módulos existentes. El alcance aprobado
excluye simulación.

## Recomendación mínima

Conservar resolvedor T/K, compositor, procedencia, eventos y planificador.
Separar en la respuesta de aplicación proyección materializada, regla ejecutada,
clasificación por región, estado de observación y reconciliación. Si se propone
una nueva regla determinista, requerir identificación y versión, entradas
verificables y decisiones reproducibles. No introducir un modelo de predicción
ni reactivar una observación cancelada. Definir con el Product Owner si se
requiere otra capacidad determinista antes de que Juan implemente.

Pruebas futuras propuestas con fixtures locales: selección explícita y ausencia
de regla, igualdad de píxeles legítima con carry-forward, cambio de versión
según T/K, cancelación tras proyección y preservación de estados separados.
No se ejecutaron pruebas ni capturas externas durante esta revisión.

## Límite de gobierno

El dictamen cubre evidencia del incidente y código disponible, sin establecer
aprobación humana ni autorizar modificaciones. La revisión de Rodrigo y la
decisión del Product Owner son independientes.