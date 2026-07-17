from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, organizations, projects, users
from app.config import settings

app = FastAPI(
    title=settings.APP_NAME,
    description="Multi-tenant SaaS backend with JWT auth, RBAC, and shared-table tenant isolation.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(organizations.router)
app.include_router(users.router)
app.include_router(projects.router)


@app.get("/health", tags=["health"])
async def health_check():
    """Used by Docker healthcheck + AWS load balancer target group."""
    return {"status": "ok", "service": settings.APP_NAME}


@app.get("/", tags=["health"])
async def root():
    return {"message": f"{settings.APP_NAME} is running", "docs": "/docs"}
