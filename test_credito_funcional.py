"""
Suite de pruebas unitarias deterministas sobre el núcleo de Cálculos Puros.
Se ejecuta SIN mocks, stubs ni parches de base de datos, red o reloj del sistema.
"""

from dataclasses import FrozenInstanceError
import pytest

from credito_funcional import (
    DictamenCredito,
    SolicitudEvaluacion,
    asignar_tasa_final,
    calcular_capacidad_pago,
    calcular_cuota_estimada,
    calcular_cuota_mensual,
    determinar_aprobacion,
    evaluar_credito,
)


def _crear_solicitud(
    *,
    cedula: str = "0912345678",
    nombre: str = "Ana Torres",
    ingresos: float = 1200.0,
    deudas: float = 300.0,
    es_socio_vip: bool = True,
    monto_solicitado: float = 2400.0,
    plazo_meses: int = 12,
    score_buro: int = 720,
    fecha: str = "2026-12-06",
) -> SolicitudEvaluacion:
    """Constructor auxiliar de datos inmutables para las pruebas."""
    return SolicitudEvaluacion(
        cedula=cedula,
        nombre=nombre,
        ingresos=ingresos,
        deudas=deudas,
        es_socio_vip=es_socio_vip,
        monto_solicitado=monto_solicitado,
        plazo_meses=plazo_meses,
        score_buro=score_buro,
        fecha=fecha,
    )


# =============================================================================
# CASOS PRINCIPALES REQUERIDOS (4 escenarios de negocio)
# =============================================================================

def test_solicitud_aprobada_con_tasa_vip():
    """Socio VIP con score >= 650 y capacidad suficiente obtiene tasa 0.09."""
    # Capacidad: (1200 - 300) * 0.40 = 360.0
    # Cuota estimada: (2400 / 12) * 1.12 = 224.0 <= 360.0
    solicitud = _crear_solicitud(es_socio_vip=True, score_buro=720)
    dictamen = evaluar_credito(solicitud)

    assert dictamen == DictamenCredito(
        cedula="0912345678",
        aprobado=True,
        cuota_mensual=218.0,  # (2400 / 12) * 1.09
        tasa_aplicada=0.09,
        fecha="2026-12-06",
    )


def test_solicitud_aprobada_estandar():
    """Cliente no VIP con score >= 650 y capacidad suficiente obtiene tasa 0.12."""
    solicitud = _crear_solicitud(
        cedula="0987654321",
        nombre="Carlos Ruiz",
        ingresos=1000.0,
        deudas=200.0,
        es_socio_vip=False,
        monto_solicitado=2400.0,
        plazo_meses=12,
        score_buro=720,
    )
    dictamen = evaluar_credito(solicitud)

    assert dictamen == DictamenCredito(
        cedula="0987654321",
        aprobado=True,
        cuota_mensual=224.0,  # (2400 / 12) * 1.12
        tasa_aplicada=0.12,
        fecha="2026-12-06",
    )


def test_rechazada_por_score_insuficiente():
    """Cliente con capacidad suficiente pero score < 650 es rechazado con tasa 0.12."""
    solicitud = _crear_solicitud(es_socio_vip=True, score_buro=580)
    dictamen = evaluar_credito(solicitud)

    assert dictamen.aprobado is False
    assert dictamen.tasa_aplicada == 0.12
    assert dictamen.cuota_mensual == 224.0


def test_rechazada_por_capacidad_pago_excedida():
    """Cliente con buen score pero cuota estimada > capacidad de pago es rechazado."""
    # Capacidad: (650 - 400) * 0.40 = 100.0
    # Cuota estimada: (2400 / 12) * 1.12 = 224.0 > 100.0
    solicitud = _crear_solicitud(
        ingresos=650.0,
        deudas=400.0,
        es_socio_vip=True,
        monto_solicitado=2400.0,
        plazo_meses=12,
        score_buro=810,
    )
    dictamen = evaluar_credito(solicitud)

    assert dictamen.aprobado is False
    assert dictamen.tasa_aplicada == 0.12


# =============================================================================
# ESCENARIOS LÍMITE, INMUTABILIDAD Y TRANSPARENCIA REFERENCIAL
# =============================================================================

def test_limite_score_exacto_650_y_649():
    """Verifica el valor frontera del score mínimo (650 aprueba, 649 rechaza)."""
    aprobada = evaluar_credito(_crear_solicitud(score_buro=650))
    rechazada = evaluar_credito(_crear_solicitud(score_buro=649))

    assert aprobada.aprobado is True
    assert rechazada.aprobado is False


def test_limite_capacidad_pago_exacta():
    """Verifica el valor frontera donde cuota_estimada == capacidad_pago."""
    # Capacidad: (1000 - 300) * 0.40 = 280.0
    # Cuota estimada: (2500 / 10) * 1.12 = 280.0 (exactamente igual -> aprueba)
    solicitud_exacta = _crear_solicitud(
        ingresos=1000.0,
        deudas=300.0,
        monto_solicitado=2500.0,
        plazo_meses=10,
        score_buro=650,
    )
    assert evaluar_credito(solicitud_exacta).aprobado is True

    # Con 1 dólar más de deuda, la capacidad baja a 279.6 < 280.0 -> rechaza
    solicitud_excedida = _crear_solicitud(
        ingresos=1000.0,
        deudas=301.0,
        monto_solicitado=2500.0,
        plazo_meses=10,
        score_buro=650,
    )
    assert evaluar_credito(solicitud_excedida).aprobado is False


def test_transparencia_referencial_determinismo():
    """El mismo input produce siempre exactamente el mismo output sin estado oculto."""
    solicitud = _crear_solicitud(es_socio_vip=True, score_buro=750)
    resultados = [evaluar_credito(solicitud) for _ in range(5)]

    assert all(r == resultados[0] for r in resultados)


def test_inmutabilidad_estructuras_datos():
    """Las estructuras de entrada y salida no permiten mutación de atributos."""
    solicitud = _crear_solicitud()
    dictamen = evaluar_credito(solicitud)

    with pytest.raises(FrozenInstanceError):
        solicitud.score_buro = 850  # type: ignore[misc]

    with pytest.raises(FrozenInstanceError):
        dictamen.aprobado = False  # type: ignore[misc]


def test_funciones_puras_individuales():
    """Valida cada función pura de cálculo de forma aislada."""
    assert calcular_capacidad_pago(1200.0, 300.0) == pytest.approx(360.0)
    assert calcular_cuota_estimada(2400.0, 12) == pytest.approx(224.0)
    assert determinar_aprobacion(650, 360.0, 360.0) is True
    assert asignar_tasa_final(True, True) == 0.09
    assert asignar_tasa_final(True, False) == 0.12
    assert asignar_tasa_final(False, True) == 0.12
    assert calcular_cuota_mensual(2400.0, 12, 0.09) == 218.0
