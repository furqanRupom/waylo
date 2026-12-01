import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware

from app.api.address import router as address_router
from app.api.audit import router as audit_router
from app.api.auth import router as auth_router
from app.api.cart_checkout import router as cart_checkout_router
from app.api.category import router as category_router
from app.api.engagement import router as engagement_router
from app.api.notification import router as notification_router
from app.api.order import router as order_router
from app.api.product import router as product_router
from app.api.seller import router as seller_router
from app.api.user import router as user_router
from app.core.config import settings
from app.core.middleware import AuthContextMiddleware

logger = logging.getLogger(__name__)

API_V1_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Waylo API...")

    yield

    logger.info("Shutting down Waylo API...")


app = FastAPI(
    title="Waylo API",
    description="Backend API for the Waylo retail marketplace.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_HOST],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(AuthContextMiddleware)

# API Routers
app.include_router(auth_router, prefix=API_V1_PREFIX)
app.include_router(user_router, prefix=API_V1_PREFIX)
app.include_router(category_router, prefix=API_V1_PREFIX)
app.include_router(product_router, prefix=API_V1_PREFIX)
app.include_router(address_router, prefix=API_V1_PREFIX)
app.include_router(seller_router, prefix=API_V1_PREFIX)
app.include_router(cart_checkout_router, prefix=API_V1_PREFIX)
app.include_router(order_router, prefix=API_V1_PREFIX)
app.include_router(audit_router, prefix=API_V1_PREFIX)
app.include_router(notification_router, prefix=API_V1_PREFIX)
app.include_router(engagement_router, prefix=API_V1_PREFIX)


# Health Check
@app.get(
    "/",
    tags=["Health"],
    summary="Health Check",
    description="Check whether the Waylo API is running.",
    status_code=status.HTTP_200_OK,
)
async def health_check():
    return {
        "success": True,
        "statusCode": status.HTTP_200_OK,
        "message": "Waylo API is running successfully.",
        "version": app.version,
        "documentation": {
            "swagger": app.docs_url,
            "redoc": app.redoc_url,
            "openapi": app.openapi_url,
        },
    }
