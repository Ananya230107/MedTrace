from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum

from .data import COMPANIES
from .graph import CorporateGraph


app = FastAPI(
    title="MedTrace API",
    description="Indian pharmaceutical intelligence and corporate lineage platform",
    version="0.2.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

corporate_graph = CorporateGraph(COMPANIES)

from .api.health import router as health_router
app.include_router(health_router)

from .api.medicines import router as medicines_router
app.include_router(medicines_router)

from .api.batches import router as batches_router
app.include_router(batches_router)

from .api.companies import router as companies_router
app.include_router(companies_router)

from .api.alerts import router as alerts_router
app.include_router(alerts_router)

from .api.complaints import router as complaints_router
app.include_router(complaints_router)

from .api.petitions import router as petitions_router
app.include_router(petitions_router)

from .api.evidence import router as evidence_router
app.include_router(evidence_router)

from .api.regulatory import router as regulatory_router
app.include_router(regulatory_router)

from .api.testing import router as testing_router
app.include_router(testing_router)

from .api.inventory import router as inventory_router
app.include_router(inventory_router)

from .api.pharmacies import router as pharmacies_router
app.include_router(pharmacies_router)

from .api.cabinet import router as cabinet_router
app.include_router(cabinet_router)

from .api.evaluation import router as evaluation_router
app.include_router(evaluation_router)

from .api.notifications import router as notifications_router
app.include_router(notifications_router)

from .local_auth import router as local_auth_router
app.include_router(local_auth_router)

from .local_auth import admin_router
app.include_router(admin_router)

handler = Mangum(app, api_gateway_base_path="/default")
