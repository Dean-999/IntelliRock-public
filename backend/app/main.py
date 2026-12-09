"""
FastAPI application entry point.
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import asyncio

from app.settings import settings
from app.logging_config import setup_logging, get_logger
from app.core.state_store import get_state_store
from app.core.scheduler import get_scheduler
from app.services.sensor_manager import initialize_sensors, cleanup_sensors, get_sensor_manager
from app.api.routers import health, context, pm, system, experiments, material, hardware, config, feedback

# Setup logging
setup_logging()
logger = get_logger(__name__)


async def sample_tick() -> None:
    """
    Sampling tick function called by the scheduler.
    Reads from all sensors and pushes to state store.
    """
    sensor_manager = get_sensor_manager()
    state_store = get_state_store()
    
    sample = sensor_manager.read_all()
    if sample:
        state_store.push(sample)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan handler.
    Initializes sensors and starts background sampling on startup.
    Cleans up on shutdown.
    """
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    
    # Initialize sensors
    initialize_sensors()
    
    # Start background sampling
    scheduler = get_scheduler()
    await scheduler.start(sample_tick)
    
    logger.info("Application started successfully")
    
    yield
    
    # Cleanup
    logger.info("Shutting down...")
    await scheduler.stop()
    cleanup_sensors()
    
    # Clean up hardware controllers (manual control only, not part of QC loop)
    try:
        from app.hardware.servo import cleanup_servo
        from app.hardware.led import cleanup_led
        from app.hardware.camera import cleanup_camera
        
        cleanup_servo()
        cleanup_led()
        cleanup_camera()
        logger.info("Hardware controllers cleaned up")
    except Exception as e:
        logger.warning(f"Hardware cleanup warning: {e}")
    
    logger.info("Shutdown complete")


# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Experimental State Backend for IntelliRock Dashboard",
    lifespan=lifespan,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify allowed origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router, prefix="/api")
app.include_router(context.router, prefix="/api")
app.include_router(pm.router, prefix="/api")
app.include_router(system.router, prefix="/api")
app.include_router(experiments.router, prefix="/api")
app.include_router(material.router, prefix="/api")
app.include_router(hardware.router, prefix="/api")  # Manual hardware control (not part of QC loop)
app.include_router(config.router, prefix="/api/config", tags=["config"])
app.include_router(feedback.router, prefix="/api")


@app.get("/", include_in_schema=False)
async def root():
    """Root endpoint redirects to API docs."""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/api/health",
    }
