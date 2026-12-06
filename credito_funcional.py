"""
Módulo refactorizado de evaluación de microcréditos.
Aplica la separación estricta de responsabilidades en tres fronteras:
  1. CAPA DE DATOS INMUTABLES (Datos)
  2. NÚCLEO DE CÁLCULOS PUROS (Cálculos)
  3. CAPA CONTENEDORA DE ACCIONES / ORQUESTADOR (Acciones)
"""

from dataclasses import dataclass
import datetime
import random
from typing import Dict, List


# =============================================================================
# FRONTERA 1: CAPA DE DATOS INMUTABLES (Datos)
# Estructuras sin comportamiento ni efectos secundarios. frozen=True impide
# cualquier mutación tras su creación.
# =============================================================================

@dataclass(frozen=True)
class SolicitudEvaluacion:
    """Representa los datos de entrada inmutables para evaluar un microcrédito."""
    cedula: str
    nombre: str
    ingresos: float
    deudas: float
    es_socio_vip: bool
    monto_solicitado: float
    plazo_meses: int
    score_buro: int
    fecha: str  # Fecha ISO inyectada desde la frontera de acciones


@dataclass(frozen=True)
class DictamenCredito:
    """Representa el resultado inmutable de la evaluación crediticia."""
    cedula: str
    aprobado: bool
    cuota_mensual: float
    tasa_aplicada: float
    fecha: str


# =============================================================================
# FRONTERA 2: NÚCLEO DE CÁLCULOS PUROS (Cálculos)
# Funciones 100% puras y deterministas (transparencia referencial):
# - No importan ni invocan datetime, random, print ni I/O.
# - No leen ni modifican variables globales ni diccionarios externos.
# - Misma entrada produce siempre exactamente la misma salida.
# =============================================================================

def calcular_capacidad_pago(ingresos: float, deudas: float) -> float:
    """Calcula la capacidad máxima de pago mensual (40% del ingreso neto)."""
    return (ingresos - deudas) * 0.40


def calcular_cuota_estimada(monto_solicitado: float, plazo_meses: int) -> float:
    """Calcula la cuota base estimada con interés plano de evaluación (12%)."""
    if plazo_meses <= 0:
        raise ValueError("El plazo en meses debe ser mayor a cero")
    return (monto_solicitado / plazo_meses) * 1.12


def determinar_aprobacion(
    score_buro: int,
    cuota_estimada: float,
    capacidad_pago: float,
) -> bool:
    """Evalúa si cumple con el score mínimo (650) y la capacidad de pago."""
    return (score_buro >= 650) and (cuota_estimada <= capacidad_pago)


def asignar_tasa_final(aprobado: bool, es_socio_vip: bool) -> float:
    """Asigna tasa preferencial del 9% a socios VIP aprobados; 12% en otro caso."""
    return 0.09 if (aprobado and es_socio_vip) else 0.12


def calcular_cuota_mensual(
    monto_solicitado: float,
    plazo_meses: int,
    tasa_final: float,
) -> float:
    """Calcula la cuota mensual final redondeada a 2 decimales."""
    if plazo_meses <= 0:
        raise ValueError("El plazo en meses debe ser mayor a cero")
    return round((monto_solicitado / plazo_meses) * (1.0 + tasa_final), 2)


def evaluar_credito(solicitud: SolicitudEvaluacion) -> DictamenCredito:
    """
    Orquesta los cálculos puros de negocio a partir de una SolicitudEvaluacion
    inmutable y retorna un DictamenCredito inmutable.
    """
    capacidad_pago = calcular_capacidad_pago(solicitud.ingresos, solicitud.deudas)
    cuota_estimada = calcular_cuota_estimada(
        solicitud.monto_solicitado,
        solicitud.plazo_meses,
    )
    aprobado = determinar_aprobacion(
        solicitud.score_buro,
        cuota_estimada,
        capacidad_pago,
    )
    tasa_final = asignar_tasa_final(aprobado, solicitud.es_socio_vip)
    cuota_mensual = calcular_cuota_mensual(
        solicitud.monto_solicitado,
        solicitud.plazo_meses,
        tasa_final,
    )

    return DictamenCredito(
        cedula=solicitud.cedula,
        aprobado=aprobado,
        cuota_mensual=cuota_mensual,
        tasa_aplicada=tasa_final,
        fecha=solicitud.fecha,
    )


# =============================================================================
# FRONTERA 3: CAPA CONTENEDORA DE ACCIONES / ORQUESTADOR (Acciones)
# Empuja los efectos volátiles (BD, red, reloj del sistema, logs) a los límites
# siguiendo estrictamente el flujo:
#   Leer Estado -> Calcular Decisión -> Escribir Estado
# =============================================================================

DB_CLIENTES: Dict[str, dict] = {
    "0912345678": {
        "nombre": "Ana Torres",
        "ingresos": 1200.0,
        "deudas": 300.0,
        "es_socio_vip": True,
    },
    "0987654321": {
        "nombre": "Carlos Ruiz",
        "ingresos": 650.0,
        "deudas": 400.0,
        "es_socio_vip": False,
    },
}

HISTORIAL_AUDITORIA: List[DictamenCredito] = []


def consultar_api_buro(cedula: str) -> int:
    """Acción volátil: simula latencia y respuesta variable de un servicio externo."""
    return random.choice([580, 720, 810])


def ejecutar_flujo_credito(
    cedula: str,
    monto_solicitado: float,
    plazo_meses: int,
) -> DictamenCredito:
    """
    Función frontera que orquesta:
      1. Leer Estado (BD, API externa, reloj del sistema)
      2. Calcular Decisión (núcleo 100% puro)
      3. Escribir Estado (persistencia inmutable en BD, auditoría y log)
    """
    # --- 1. LEER ESTADO (Efectos de entrada aislados) ---
    cliente = DB_CLIENTES.get(cedula)
    if not cliente:
        raise ValueError("Cliente no encontrado")

    score_buro = consultar_api_buro(cedula)
    hoy_iso = datetime.date.today().isoformat()

    solicitud = SolicitudEvaluacion(
        cedula=cedula,
        nombre=cliente["nombre"],
        ingresos=cliente["ingresos"],
        deudas=cliente["deudas"],
        es_socio_vip=cliente["es_socio_vip"],
        monto_solicitado=monto_solicitado,
        plazo_meses=plazo_meses,
        score_buro=score_buro,
        fecha=hoy_iso,
    )

    # --- 2. CALCULAR DECISIÓN (Núcleo puro y determinista) ---
    dictamen = evaluar_credito(solicitud)

    # --- 3. ESCRIBIR ESTADO (Efectos de salida aislados, sin mutar cliente leído) ---
    DB_CLIENTES[cedula] = {**cliente, "ultima_evaluacion": dictamen.fecha}
    HISTORIAL_AUDITORIA.append(dictamen)
    print(f"[LOG {dictamen.fecha}] Solicitud procesada para {cliente['nombre']}: {dictamen.aprobado}")

    return dictamen


if __name__ == "__main__":
    resultado = ejecutar_flujo_credito("0912345678", 2400.0, 12)
    print("Dictamen:", resultado)
