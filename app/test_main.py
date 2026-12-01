from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["version"] == "1.0.0"


def test_lifecycle_incident():
    # 1. Crear incidencia (RF-01)
    payload = {
        "titulo": "Quiebre de stock en pallet zona norte",
        "descripcion": "Faltan 12 cajas en despacho matutino de Pudahuel",
        "area": "Bodega",
        "severidad": "Alta",
        "responsable": "Kira Peralta",
    }
    create_res = client.post("/api/v1/incidents", json=payload)
    assert create_res.status_code == 201
    created = create_res.json()
    incident_id = created["id"]
    assert created["estado"] == "Abierta"

    # 2. Listar y filtrar incidencias (RF-02)
    list_res = client.get("/api/v1/incidents?severidad=Alta")
    assert list_res.status_code == 200
    assert any(item["id"] == incident_id for item in list_res.json())

    # 3. Actualizar estado (RF-03)
    patch_res = client.patch(
        f"/api/v1/incidents/{incident_id}",
        json={
            "estado": "Resuelta",
            "comentario_auditoria": "Stock repuesto desde bodega central",
        },
    )
    assert patch_res.status_code == 200
    updated = patch_res.json()
    assert updated["estado"] == "Resuelta"
    assert len(updated["bitacora"]) == 2
    
