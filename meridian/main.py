import logging
import sys
from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI
from meridian.config import settings
from meridian.storage.db import init_db
from meridian.github.webhook import router as github_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

logger = logging.getLogger("meridian.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Meridian Server Starting Up...")
    logger.info(f"Target Repository: {settings.target_github_repo}")
    logger.info(f"Sensitive Paths: {settings.sensitive_paths}")

    # Initialize SQLite tables
    init_db()

    yield
    logger.info("Meridian Server Shutting Down...")


app = FastAPI(
    title="Meridian",
    description="AI Engineering-Awareness Agent",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(github_router)


@app.get("/health")
def health_check():
    return {"status": "ok", "app": "Meridian", "target_repo": settings.target_github_repo}


def start_server():
    """Run uvicorn server."""
    uvicorn.run(app, host="0.0.0.0", port=settings.port)


if __name__ == "__main__":
    start_server()
