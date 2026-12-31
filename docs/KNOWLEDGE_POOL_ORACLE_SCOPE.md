# TMO NEXT — Alcance del Knowledge Pool del oráculo

## Decisión propuesta

El núcleo resuelve un estado visual para un instante objetivo con evidencia
disponible hasta un corte de conocimiento y reglas explícitas. Conserva
la procedencia de cada región de píxeles. Un instante futuro puede tener
una representación inferida si existe una regla de conservación. El contenido
real de ese instante permanece desconocido hasta observarlo.

## Base que se conserva

| Fuente | Mecanismo pertinente | Aplicación mínima |
|---|---|---|
| [XTDB](https://docs.xtdb.com/about/time-in-xtdb.html) | Tiempo de validez y tiempo de registro | Resolver versiones por objetivo y corte de conocimiento en SQLite |
| [Retroactive Data Structures](https://erikdemaine.org/papers/Retroactive_SODA2004/) | Consultar una historia con revisiones | Registrar nuevas interpretaciones y conservar la historia original |
| [OpenUSD](https://openusd.org/release/user_guides/time_and_animated_values.html) | Resolución de valores según muestras temporales | Estudiar selección explícita de versiones y conservación |
| [eventsourcing](https://github.com/pyeventsourcing/eventsourcing) | Historial y proyecciones reproducibles | Reutilizar el Event Store existente |
| [NetworkX DAG](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.dag.topological_sort.html) | Orden de dependencias | Orden estable y detección de ciclos con Python |

## Decisiones sobre la investigación adicional

| Fuente | Decisión |
|---|---|
| Timely y Differential Dataflow | Diferir hasta medir un problema de recomputación incremental |
| Límites de retroactividad | Conservar como referencia de costes |
| Dynamic 3D Gaussians, 4D Gaussian Splatting, D-NeRF y campos neuronales | Diferir. Requieren imágenes de escenas y recursos de cómputo fuera del alcance de píxeles del MVP |
| GraphCast, Earth2Studio y gemelos digitales | Conservar como referencia de evaluación de modelos. Su aplicación requiere dinámica e información del dominio |
| Grafos de alcance temporal | Estudiar solo si las dependencias tienen duración y ventanas de tránsito |
| SimPy | Excluido del alcance del oráculo. Su reloj de simulación carece de evidencia sobre el futuro |

## Perspectiva de Rodrigo

La base teórica es la resolución de versiones bajo un corte de conocimiento.
El objetivo T debe participar en la selección. El resultado declara KNOWN,
INFERRED o UNKNOWN por región. La validez abierta por sí sola
no prueba el estado futuro.

## Perspectiva de Esteban

La verificación técnica debe mostrar selección de versiones disponibles,
rechazo de información posterior al corte y composición de píxeles con
procedencia. La navegación recupera artefactos sin capturar. La observación
factual conserva su propio timestamp y se reconcilia por separado.

## Criterio de salida

Con dos versiones verificadas, cambiar T debe seleccionar la versión válida.
Cambiar el corte debe excluir versiones aún desconocidas. Sin versión válida,
el resultado es UNKNOWN. Con una sola fuente conservada, el resultado es
INFERRED. Repetir entradas y reglas debe reproducir el manifiesto y los píxeles.

## Próximo cambio propuesto

Revisar las clasificaciones y la base de validez en el manifiesto existente
de pixel_projection.py y el resolvedor pixel_temporal_resolver.py. Mantener
temporal_compositor.py y el planificador independientes. Medir coste antes
de añadir infraestructura.

## Estado

Documento de síntesis de las perspectivas de ambos roles. Las decisiones son
propuestas de alcance. Revisión formal de Rodrigo y Esteban PENDING.
La investigación extensa permanece disponible en KNOWLEDGE_POOL_RESEARCH_RODRIGO.md.
