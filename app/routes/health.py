import os
from datetime import datetime
from fastapi import APIRouter

from models.database import check_db_health
from services import message_bus

router = APIRouter()


@router.get("/")
async def health_check():
    db_healthy = await check_db_health()
    redis_healthy = False
    
    try:
        await message_bus.connect()
        redis_healthy = True
    except:
        pass

    return {
        "status": "healthy" if (db_healthy and redis_healthy) else "degraded",
        "database": db_healthy,
        "redis": redis_healthy,
        "version": os.getenv("APP_VERSION", "1.0.0"),
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("/ready")
async def readiness_check():
    db_healthy = await check_db_health()
    
    return {
        "ready": db_healthy,
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("/live")
async def liveness_check():
    return {
        "alive": True,
        "timestamp": datetime.utcnow().isoformat(),
    }
