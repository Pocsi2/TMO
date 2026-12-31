# Rodrigo — Revisión de resolución temporal

## Dictamen

BLOCKED para cierre de aceptación hasta aclarar el fallo de integración y
confirmar una ejecución satisfactoria. Revisión de código de un agente
separado del implementador. No constituye aprobación humana.

## Hallazgos

- `pixel_temporal_resolver.resolve_versions` normaliza T/K, limita evidencia
  a K y T, aplica intervalos [desde, hasta), ordena por observación, inicio y
  registro, y bloquea empates incompatibles. Clasifica KNOWN cuando la
  observación coincide con T e INFERRED cuando se conserva evidencia anterior.
- `pixel_projection.render_pixel_versions` registra la regla y decisiones;
  `replay_pixel_projection` mantiene el formato anterior cuando falta la
  versión de regla. El render usa las versiones seleccionadas.
- El fallo documentado en
  `test_reconciliation_preserves_factual_viewport_for_full_page_projection`
  ocurrió antes de reconciliar. El registro anterior no conservó la razón
  del estado BLOCKED. No permite identificar una causa confirmada.
- Ese caso fija el objetivo a 15 segundos con
  `AdvancingTestClock`, que avanza con el reloj monotónico real. El camino
  de `carry_forward` rechaza una fuente obtenida al llegar al objetivo.
  Un navegador lento podría producir el bloqueo. Es una hipótesis que
  requiere el código de motivo del evento para confirmarse.

## Corrección recomendada

Dar al fixture de proyección un margen de tiempo suficiente y separado
para la prueba de reconciliación; conservar controles de tiempo productivos.
Añadir al mensaje de aserción los tipos de evento y códigos de motivo.
Repetir el caso y el conjunto. Si el motivo corresponde a otra condición,
corregir esa condición con una prueba focalizada antes de cerrar.

## Verificación adicional

Cubrir explícitamente un manifiesto antiguo y uno nuevo con reproducción
y rechazo de alteración, además de límites de T/K, empate e intervalo.
No cambiar el planificador para corregir una prueba de proyección.
El resultado anterior de 11 pruebas y la repetición aislada no sustituyen
una ejecución satisfactoria del conjunto de integración.

## Revisión posterior a la corrección del fixture

El margen de 120 s y el avance explícito del reloj de prueba separan la
latencia del navegador de la espera de despacho. El reloj sigue avanzando
con tiempo monotónico; no prueba puntualidad física exacta. La semántica
productiva de ventana permanece independiente.

El implementador informó 41 pruebas OK. En revisión independiente ejecuté
13 pruebas focalizadas y obtuve un error en
`test_reconciliation_preserves_factual_viewport_for_full_page_projection`:
WinError 32 en `v5_workspace.publish_metadata`, durante `os.replace` de
un temporal y después `os.unlink`. Ocurrió en submit, antes del navegador.
El descriptor se cierra antes del replace y el temporal tiene nombre único.
No se ha identificado el proceso que mantiene el handle.

Dictamen actualizado BLOCKED para estabilidad de integración. La corrección
del margen resulta razonable, aunque sigue habiendo una condición de
compartición de archivos Windows que requiere tratamiento y validación.
Recomiendo reintento acotado para sharing violations y cleanup que preserve
la excepción original. La prueba de reproducción debe simular esa condición.
No se modificó código de producción durante esta revisión.

## Revisión del reintento de publicación

APPROVED para el cambio localizado de `publish_metadata`. El temporal se
sincroniza y cierra antes de publicar. Solo WinError 32/33 activa hasta cinco
esperas de 20, 40, 80, 160 y 320 ms. Los demás errores se propagan y el
agotamiento también. La limpieza tolera errores para preservar el fallo
original. Puede quedar un temporal si Windows impide borrarlo.

Ejecuté independientemente
`PYTHONPATH=src python -m unittest tests.unit.test_v5_workspace`:
11 pruebas, OK. Las pruebas inyectan WinError 32 transitorio y un error
de permisos sin código de compartición. No reproducen un bloqueo real
del sistema ni prueban el agotamiento o WinError 33 por separado.
La suite completa está pendiente de su resultado al emitir este dictamen.
La causa externa exacta del bloqueo anterior sigue sin identificarse.
Este dictamen cubre el cambio de publicación y la revisión del contrato,
sin certificar puntualidad física ni una revisión humana.

## Dictamen final de revisión

APPROVED para el contrato de resolución y las correcciones focalizadas
revisadas. La evidencia de integración del implementador informa 345 pruebas
OK. Este revisor inspeccionó los cambios y sus aserciones sin repetir la suite
completa. La revisión previa ejecutó las 11 pruebas del workspace antes de
añadir la prueba de agotamiento.

El fixture usa un margen de 120 s y avance explícito del reloj de prueba.
Los escenarios de bloqueo esperado conservan sus aserciones; el helper
solo ejecuta el worker. El fixture de versiones representa un recurso observado
que entra en un intervalo de validez posterior explícito. La selección
se realiza en el resolvedor productivo. El diagnóstico de fallos conserva
los eventos de bloqueo o fallo en los casos instrumentados.

La prueba adicional de agotamiento verifica seis intentos, cinco esperas,
propagación del error original y ausencia de residuos en el caso simulado.
La publicación maneja únicamente 32/33 con reintentos acotados.

Límites: el reloj de prueba no demuestra puntualidad física; los errores
de compartición son inyectados. No se identificó el proceso externo que
retenía el archivo en el incidente anterior. El dictamen cubre revisión
técnica por agente y evidencia local comunicada. No certifica una captura
externa futura ni aprobación humana del Product Owner.
