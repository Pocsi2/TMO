# TMO NEXT — Alberca de conocimiento temporal

## Conclusión

Las referencias revisadas resuelven partes del problema. No encontré evidencia
en estas fuentes de un sistema que recupere ahora el contenido factual futuro
desconocido de una web pública. Un oráculo determinista puede evaluar un modelo
con entradas disponibles y reglas explícitas. Su resultado depende del modelo
y no garantiza el estado futuro del mundo.

## Referencias y transferencia a TMO

| Proyecto y fuente | Mecanismo documentado | Uso propuesto y límite |
|---|---|---|
| [OpenUSD](https://openusd.org/release/user_guides/time_and_animated_values.html) | Muestras temporales, clips, interpolación y valores retenidos | Resolver recursos versionados por coordenada. Las muestras se proporcionan; no se descubren del futuro. |
| [Remotion](https://www.remotion.dev/docs/basics) | Render por número de cuadro | Evaluar una escena en T sin recorrer todos los cuadros. Requiere entradas y reglas disponibles. |
| [OpenTimelineIO](https://github.com/AcademySoftwareFoundation/OpenTimelineIO) | Rangos de medios y composición editorial | Representar clips, intervalos y referencias. No es por sí solo un renderizador ni una fuente de noticias. |
| [GStreamer Editing Services](https://gstreamer.freedesktop.org/documentation/gst-editing-services/gestimelineelement.html) | Coordenadas de timeline y tiempo interno de fuentes | Convertir coordenadas al componer medios disponibles. Coste de integración a evaluar. |
| [StoryTangl](https://github.com/derekmerck/storytangl) | Recorrido de posibilidades narrativas | Modelar ramas de escenarios con condiciones. Las ramas se definen en el modelo. |
| [ink](https://github.com/inkle/ink) y [Yarn Spinner](https://github.com/YarnSpinnerTool/YarnSpinner) | Elecciones y estado de narrativas | Inspirar selección de ramas y persistencia de decisiones. No sustituyen versiones visuales. |
| [eventsourcing](https://eventsourcing.readthedocs.io/en/stable/) | Eventos y proyecciones de lectura | Reconstruir lo registrado y deduplicar actualizaciones. Una proyección de lectura no anticipa hechos. |
| [XTDB](https://docs.xtdb.com/about/time-in-xtdb.html) | Tiempo válido y tiempo del sistema | Separar cuándo se considera válido un dato de cuándo se conoció. La validez futura requiere una declaración o modelo. |
| [Temporal Python SDK](https://docs.temporal.io/develop/python/best-practices/testing-suite) | Replay determinista de workflows | Verificar historial y separar efectos externos. No ejecuta de nuevo actividades completadas durante replay. |
| [NetworkX](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.dag.topological_sort.html) | Orden topológico | Ordenar dependencias reales. El orden no genera recursos faltantes. |
| [Qt Quick](https://doc.qt.io/qt-6/qml-qtquick-animation.html) y [React Flow](https://reactflow.dev/learn/concepts/terms-and-definitions) | Animación de interfaz y visualización de grafos | Mostrar navegación y relaciones. Mantener PySide6; evaluar estas referencias solo si hay una necesidad de UI. |
| [SimPy](https://simpy.readthedocs.io/en/stable/topical_guides/environments.html) | Tiempo de simulación y avance por eventos | Probar futuros de un modelo con entradas fijadas. El reloj de simulación no reemplaza el reloj físico de observación. |
| [FMI](https://github.com/modelica/fmi-standard/blob/main/docs/4___co-simulation.adoc) | Interfaz de co-simulación de modelos | Referencia para acoplar modelos y pasos temporales. Precisión y validez dependen de los modelos y entradas. |
| [Time Warp](https://technav.ieee.org/topic/time-warp-simulation/) | Rollback de simulación ante eventos fuera de orden | Investigar corrección de estados simulados si aparece esa necesidad. No deshace ni anticipa hechos externos. |

## Contrato propuesto para evaluación

Consultar una coordenada con tiempo objetivo, corte de conocimiento, rama,
versiones de recursos y política. Cada resultado identifica si procede de
evidencia observada, una versión publicada para vigencia futura, un modelo
de escenario o una hipótesis explícita de conservación. Registrar reglas,
entradas, versiones y límites. Una consulta sin evidencia ni regla autorizada
devuelve UNKNOWN. Una observación posterior añade evidencia sin reescribir
la respuesta anterior según su corte de conocimiento.

Ejemplo de prueba controlada

1. Registrar hoy tres recursos A, B y C con intervalos declarados T0, T1 y T2.
2. Consultar T2, T0 y T1 en ese orden con el mismo corte y rama.
3. Verificar C, A y B, respectivamente, y sus hashes de origen.
4. Retirar B del conjunto conocido y exigir UNKNOWN en T1, salvo que se
   solicite expresamente otra política. Probar también una versión conocida
   después del corte para impedir su uso retrospectivo.
5. Confirmar que ninguna consulta inicia una captura externa.

## Límites de adopción

Priorizar el contrato temporal y las pruebas con Python, SQLite y el compositor
actual. La incorporación de una dependencia requiere justificar una carencia
concreta, coste y compatibilidad Windows. Las referencias anteriores son
conceptuales; no se ha auditado exhaustivamente su código ni sus licencias
para incorporación. No modificar el significado de observaciones históricas.
