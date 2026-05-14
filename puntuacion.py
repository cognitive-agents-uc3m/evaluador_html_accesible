from __future__ import annotations

from tipos import Bonificacion, Hallazgo, Puntuacion, ResultadoDinamico, ResultadoEstatico

PENALIZACIONES: dict[str, int] = {
    "critico_educativo":    15,
    "bloqueo_accesibilidad": 10,
    "grave_semantico":       5,
    "tecnico":               2,
    "friccion":              1,
}


def calcular_puntuacion(
    resultado_e: ResultadoEstatico,
    resultado_d: ResultadoDinamico,
) -> Puntuacion:
    puntuacion = Puntuacion()
    desglose: list[dict] = []

    todos_hallazgos: list[Hallazgo] = list(resultado_e.hallazgos) + list(resultado_d.hallazgos)
    todas_bonificaciones: list[Bonificacion] = (
        list(resultado_e.bonificaciones) + list(resultado_d.bonificaciones)
    )

    total = 100

    # ─── Penalizaciones ────────────────────────────────────────────────────────
    for h in todos_hallazgos:
        pts = PENALIZACIONES.get(h.categoria, 0)
        total -= pts
        desglose.append({
            "tipo": "penalizacion",
            "categoria": h.categoria,
            "puntos": -pts,
            "descripcion": h.descripcion,
        })

    # Determinar si hay bloqueos que impidan ciertas bonificaciones
    tiene_bloqueos_mayores = any(
        h.categoria in ("critico_educativo", "bloqueo_accesibilidad")
        for h in todos_hallazgos
    )

    # ─── Bonificaciones ────────────────────────────────────────────────────────
    # Regla: las bonificaciones NUNCA compensan bloqueos críticos ni de accesibilidad.
    # Solo pueden compensar errores técnicos y fricciones.
    for b in todas_bonificaciones:
        if tiene_bloqueos_mayores and b.puntos > 2:
            # Bloquear bonificaciones grandes cuando hay bloqueos críticos
            b.aplicada = False
            desglose.append({
                "tipo": "bonificacion",
                "nombre": b.nombre,
                "puntos": 0,
                "aplicada": False,
                "razon_bloqueo": "Bloqueada: existen bloqueos críticos o de accesibilidad.",
            })
        else:
            b.aplicada = True
            total += b.puntos
            desglose.append({
                "tipo": "bonificacion",
                "nombre": b.nombre,
                "puntos": b.puntos,
                "aplicada": True,
                "descripcion": b.descripcion,
            })

    puntuacion.total = max(0, min(100, total))
    puntuacion.desglose = desglose
    return puntuacion
