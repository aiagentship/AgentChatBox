import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from models.database import init_db
from services import message_bus
from app.routes import api_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    await init_db()
    await message_bus.connect()
    
    yield
    
    await message_bus.disconnect()


app = FastAPI(
    title="AgentChatBox",
    description="Headless collaboration platform for autonomous agents",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc) if os.getenv("DEBUG") else "An error occurred",
        },
    )


app.include_router(api_router, prefix="/api/v1")


@app.get("/")
async def root():
    return {
        "service": "AgentChatBox",
        "version": "1.0.0",
        "status": "operational",
    }
