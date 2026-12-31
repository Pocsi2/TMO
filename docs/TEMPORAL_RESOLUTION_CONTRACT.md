# TMO NEXT — Contrato de resolución temporal

## Estado

Propuesta para revisión técnica independiente. Implementación pendiente de
autorización del Product Owner. Este documento define el contrato deseado y
señala las diferencias respecto del resolvedor actual.

## Entradas

- T: instante objetivo con zona horaria.
- K: corte de conocimiento con zona horaria. Normalizar ambos a UTC
  conservando el instante. Rechazar valores sin zona horaria.
- R: identificador y versión de la regla temporal.
- Inventario de regiones requeridas, versiones y artefactos verificables.
- Cada versión incluye identidad, hash, coordenadas, tiempo observado,
  tiempo registrado, intervalo de validez y procedencia de la validez.

La evaluación es pura respecto de estas entradas. No consulta el reloj
físico ni inicia navegación. El llamador fija K explícitamente.

## Selección

1. Validar identidad, hash, dimensiones y procedencia de cada versión.
2. Excluir versiones registradas después de K y observaciones posteriores
   a K. Evaluar la pertenencia a [desde, hasta), con fin abierto explícito.
3. Aplicar la regla R. Para CARRY_FORWARD_LAST_OBSERVATION admitir
   observaciones en o antes de T. Si el instante observado es igual a T,
   clasificar KNOWN. Si es anterior, clasificar INFERRED. Esta igualdad
   amplía el filtro estricto actual y requiere implementación.
4. Ordenar candidatos válidos por tiempo observado, inicio de validez y
   tiempo registrado, en orden descendente. Un empate con diferencias
   de píxeles, máscara, geometría o capa produce UNKNOWN. Para equivalentes
   elegir el menor identificador estable. Una versión expirada no se extiende.
5. Registrar candidatos, selección, motivos de exclusión y supuestos.
6. Si falta una región requerida, devolver resolución UNKNOWN y evitar
   publicar una imagen completa como resuelta.

Una versión futura efectiva requiere procedencia de su publicación y una
regla que acepte ese tipo de evidencia. El resolvedor actual solo acepta
regiones observadas antes de T. El soporte de versiones publicadas para
un instante futuro requiere una decisión de diseño adicional.

## Clasificación

| Clase | Condición |
|---|---|
| KNOWN | Evidencia observada en su instante físico registrado |
| INFERRED | Conservación u otra regla explícita aplicada a evidencia |
| UNKNOWN | Falta evidencia o existe un conflicto sin regla de resolución |

La regla de conservación nunca convierte el objetivo futuro en un tiempo
de observación. El contrato inicial cubre KNOWN, INFERRED y UNKNOWN.
El contrato excluye la simulación. Solo admite proyección determinista y reconciliación.

## Salida

Resultado con T, K, R, estado global, decisión por región, versión seleccionada,
clase, motivo, procedencia y dependencias pendientes. La composición utiliza
solo versiones verificadas. El manifiesto registra versión del renderer,
hashes de entrada y salida y las decisiones en orden estable. La identidad
de la ejecución se mantiene separada del contenido determinista.

## Integración

El punto de partida es pixel_temporal_resolver.resolve_versions, que ya
filtra por objetivo, conocimiento y validez. PixelRegionVersion conserva
intervalos y procedencia. pixel_projection invoca el compositor existente.
La clasificación por región y la versión explícita de regla requieren
extender el contrato actual. El planificador conserva su responsabilidad
de observación física independiente.

## Criterios de aceptación

| ID | Caso | Resultado requerido |
|---|---|---|
| A01 | Dos versiones con intervalos consecutivos | T a cada lado y en el límite selecciona la versión correspondiente |
| A02 | Segunda versión registrada después de K | Queda excluida aunque su intervalo incluya T |
| A03 | Falta una región requerida | UNKNOWN con motivo y sin imagen completa verificada |
| A04 | Versiones incompatibles empatadas | UNKNOWN con conflicto trazable |
| A05 | Una fuente conservada hacia el futuro | INFERRED con tiempo fuente y supuesto |
| A06 | Mismas entradas y reglas | Mismas decisiones, manifiesto canónico y píxeles |
| A07 | Artefacto alterado | Rechazo por integridad |
| A08 | Navegación temporal | Recupera artefactos sin captura ni nuevos eventos |
| A09 | Observación posterior | Reconciliación independiente conserva ambos originales |
| A10 | T o K sin zona horaria | Rechazo explícito |
| A11 | T igual al instante observado y registrado antes de K | KNOWN si el intervalo incluye T |
| A12 | Intervalos solapados y empate incompatible | Precedencia documentada y UNKNOWN en empate |
| A13 | Mismo instante con offsets distintos | Mismas decisiones tras normalizar a UTC |

## Revisión

Rodrigo revisa semántica, límites de validez y conocimiento. Un revisor
técnico distinto de Juan revisa integración, integridad y evidencia.
Las decisiones se registran con alcance y hallazgos. El Product Owner
autoriza la implementación después de la revisión.

## Dictamen de Rodrigo

APPROVED para el diseño actualizado tras corregir igualdad temporal,
precedencia y normalización. Revisión realizada por un agente de IA separado.
La aprobación cubre el contrato. Las pruebas de implementación quedan
pendientes y requieren autorización del Product Owner.
