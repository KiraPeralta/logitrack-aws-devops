import logging
import os
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional
from uuid import uuid4

import boto3
import watchtower
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field

# Configuración básica
APP_VERSION = "1.0.0"
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
SSM_PARAM_NAME = os.getenv("SSM_PARAM_NAME", "/logitrack/prod/api_key")
LOG_GROUP_NAME = os.getenv("LOG_GROUP_NAME", "/aws/ec2/logitrack-api")

# Configuración de Logging hacia CloudWatch (con respaldo local si no hay AWS)
logger = logging.getLogger("logitrack-api")
logger.setLevel(logging.INFO)
formatter = logging.Formatter(
    '{"timestamp": "%(asctime)s", "level": "%(levelname)s", "message": "%(message)s"}'
)

console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

if os.getenv("ENABLE_CLOUDWATCH", "false").lower() == "true":
    try:
        cw_handler = watchtower.CloudWatchLogHandler(
            log_group_name=LOG_GROUP_NAME,
            stream_name="fastapi-app-stream",
            boto3_client=boto3.client("logs", region_name=AWS_REGION),
        )
        cw_handler.setFormatter(formatter)
        logger.addHandler(cw_handler)
    except (BotoCoreError, ClientError, NoCredentialsError) as exc:
        logger.warning(f"No se pudo conectar a CloudWatch Logs: {exc}")


def get_ssm_config_status() -> str:
    """Verifica la lectura del parámetro cifrado en AWS SSM Parameter Store."""
    if os.getenv("ENABLE_SSM", "false").lower() != "true":
        return "local-mock-ok"
    try:
        ssm = boto3.client("ssm", region_name=AWS_REGION)
        response = ssm.get_parameter(Name=SSM_PARAM_NAME, WithDecryption=True)
        if response.get("Parameter", {}).get("Value"):
            return "connected-encrypted-ok"
        return "empty-parameter"
    except (BotoCoreError, ClientError, NoCredentialsError) as exc:
        logger.error(f"Error leyendo SSM Parameter Store: {exc}")
        return "ssm-unavailable"


# Modelos de datos (Pydantic)
class AreaOperacional(str, Enum):
    RUTA = "Ruta"
    BODEGA = "Bodega"
    SOPORTE = "Soporte"


class SeveridadIncidencia(str, Enum):
    BAJA = "Baja"
    MEDIA = "Media"
    ALTA = "Alta"
    CRITICA = "Crítica"


class EstadoIncidencia(str, Enum):
    ABIERTA = "Abierta"
    EN_PROCESO = "En Proceso"
    RESUELTA = "Resuelta"


class IncidentCreate(BaseModel):
    titulo: str = Field(..., min_length=5, max_length=120, examples=["Falla alternador móvil 14"])
    descripcion: str = Field(..., min_length=10, max_length=500)
    area: AreaOperacional
    severidad: SeveridadIncidencia
    responsable: str = Field(..., min_length=3, max_length=80, examples=["Carlos Pérez"])


class IncidentStatusUpdate(BaseModel):
    estado: EstadoIncidencia
    comentario_auditoria: str = Field(..., min_length=5, max_length=250)


class IncidentResponse(BaseModel):
    id: str
    titulo: str
    descripcion: str
    area: AreaOperacional
    severidad: SeveridadIncidencia
    responsable: str
    estado: EstadoIncidencia
    fecha_creacion: str
    bitacora: List[str]


app = FastAPI(
    title="LogiTrack Chile SpA — Incident API",
    description="Plataforma Cloud de Trazabilidad y Gestión de Incidencias Operacionales",
    version=APP_VERSION,
)

# Almacenamiento en memoria con dato inicial de ejemplo
incidents_db: Dict[str, IncidentResponse] = {}


@app.get("/health", tags=["Monitoreo"])
def health_check():
    """RF-04: Verificación de salud del servicio y conexión con AWS SSM."""
    ssm_status = get_ssm_config_status()
    logger.info(f"Health check ejecutado. Estado SSM: {ssm_status}")
    return {
        "status": "healthy",
        "service": "LogiTrack Incident API",
        "version": APP_VERSION,
        "ssm_config_status": ssm_status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post(
    "/api/v1/incidents",
    response_model=IncidentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Incidencias"],
)
def create_incident(payload: IncidentCreate):
    """RF-01: Registro de una nueva incidencia operacional."""
    incident_id = str(uuid4())
    now_iso = datetime.now(timezone.utc).isoformat()
    new_incident = IncidentResponse(
        id=incident_id,
        titulo=payload.titulo,
        descripcion=payload.descripcion,
        area=payload.area,
        severidad=payload.severidad,
        responsable=payload.responsable,
        estado=EstadoIncidencia.ABIERTA,
        fecha_creacion=now_iso,
        bitacora=[f"[{now_iso}] Incidencia creada en estado Abierta por {payload.responsable}"],
    )
    incidents_db[incident_id] = new_incident
    logger.info(f"Incidencia creada ID={incident_id} Severidad={payload.severidad.value}")
    return new_incident


@app.get("/api/v1/incidents", response_model=List[IncidentResponse], tags=["Incidencias"])
def list_incidents(
    severidad: Optional[SeveridadIncidencia] = Query(None),
    estado: Optional[EstadoIncidencia] = Query(None),
):
    """RF-02: Consulta y filtrado de incidencias almacenadas."""
    results = list(incidents_db.values())
    if severidad:
        results = [item for item in results if item.severidad == severidad]
    if estado:
        results = [item for item in results if item.estado == estado]
    logger.info(f"Consulta de incidencias ejecutada. Total devuelto={len(results)}")
    return results


@app.patch("/api/v1/incidents/{incident_id}", response_model=IncidentResponse, tags=["Incidencias"])
def update_incident_status(incident_id: str, payload: IncidentStatusUpdate):
    """RF-03: Actualización controlada de estado con registro inmutable en bitácora."""
    if incident_id not in incidents_db:
        raise HTTPException(status_code=404, detail="Incidencia no encontrada")

    incident = incidents_db[incident_id]
    now_iso = datetime.now(timezone.utc).isoformat()
    estado_anterior = incident.estado.value
    incident.estado = payload.estado
    incident.bitacora.append(
        f"[{now_iso}] Cambio {estado_anterior} -> "
        "{payload.estado.value}: {payload.comentario_auditoria}"
    )
    logger.info(f"Incidencia {incident_id} actualizada a {payload.estado.value}")
    return incident
    
