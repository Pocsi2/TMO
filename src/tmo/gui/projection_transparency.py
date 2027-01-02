"""Plain-language presentation of declared intent and measured diagnostics."""


def preflight_text(model):
    if not model:
        return ("Modelo solicitado y efectivo: PRESERVATION_MODEL\n"
                "PRESERVATION ONLY — NO FUTURE SCENE EVOLUTION DECLARED\n"
                "Se conservan los píxeles observados. Los cambios externos futuros son desconocidos.")
    model_id = model.get("model_id", "UNKNOWN")
    if model_id != "CAUSAL_SCENE_MODEL":
        return (f"Modelo solicitado y efectivo: {model_id}\n"
                "Operación de transformación declarada; su efecto depende de T y K. "
                "No determina cambios externos desconocidos.")
    rules = model.get("rules", [])
    refs = model.get("rule_refs", [])
    operations = sorted({r.get("operation", "UNKNOWN") for r in rules
                         if r.get("operation") != "PRESERVE_STATE"})
    lines = [f"Modelo solicitado: {model_id} · efectivo sujeto a validación",
             f"Reglas declaradas: {len(rules)} inline, {len(refs)} referencias",
             "Operaciones potencialmente modificadoras: " + (", ".join(operations) or "ninguna declarada inline")]
    if not operations and not refs:
        lines.append("PRESERVATION ONLY — NO FUTURE SCENE EVOLUTION DECLARED")
        if not rules:
            lines.append("Sin reglas explícitas; la conservación dependerá de la política del motor.")
    elif refs:
        lines.append("Las reglas referenciadas se resolverán según K y T.")
    else:
        lines.append("Evolución declarada; la ejecución y el cambio efectivo se verificarán después.")
    lines.append("Los cambios externos no declarados siguen siendo desconocidos.")
    return "\n".join(lines)


def diagnostic_text(diagnostic):
    if not diagnostic:
        return "DIAGNOSTIC NOT AVAILABLE — LEGACY MANIFEST"
    if not diagnostic.get("evaluated"):
        return ("Diagnóstico: " + str(diagnostic.get("evaluation_status", "NOT_EVALUATED"))
                + " · " + str(diagnostic.get("blocking_reason") or diagnostic.get("evaluation_reason") or "Sin evaluación"))
    status = diagnostic.get("evolution_status")
    explanations = {
        "PRESERVATION_ONLY": "Se conservaron los elementos; no se declaró un cambio efectivo.",
        "NO_RULES_APPLIED": "Ninguna regla se ejecutó.",
        "RULES_EXECUTED_NO_STATE_CHANGE": "Las reglas ejecutaron sin cambiar el estado.",
        "STATE_EVOLVED": "Las reglas cambiaron el estado de la escena.",
        "PARTIAL_EVOLUTION": "Hubo cambios y quedan regiones sin resolver.",
        "BLOCKED": "No se pudo evaluar la escena.",
    }
    pixels = diagnostic.get("normalized_pixel_comparison") or {}
    pixel_text = (f"{pixels.get('mismatch_count')} / {pixels.get('pixel_count')} píxeles distintos"
                  if pixels.get("status") == "COMPARED" else str(pixels.get("status", "NO COMPARADO")))
    return (f"Evolución: {status} · {explanations.get(status, 'Estado sin descripción')}"
            f"\nReglas ejecutadas: {diagnostic.get('executed_rule_count')} · cambios efectivos: {diagnostic.get('effective_change_count')}"
            f"\nConservados: {diagnostic.get('preserved_element_count')} · simulados: {diagnostic.get('simulated_element_count')}"
            f" · inferidos: {diagnostic.get('inferred_element_count')} · regiones desconocidas: {diagnostic.get('unknown_region_count')}"
            f"\nCambio semántico: {diagnostic.get('semantic_change_detected')} · Comparación de píxeles: {pixel_text}"
            "\nLos cambios externos no especificados siguen siendo desconocidos.")
