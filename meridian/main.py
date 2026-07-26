import logging
import sys
import threading
from contextlib import asynccontextmanager
import uvicorn
from fastapi import FastAPI
from meridian.config import settings
from meridian.storage.db import init_db
from meridian.github.webhook import router as github_router
from meridian.communication.caspian import CaspianManager, default_message_handler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

logger = logging.getLogger("meridian.main")

caspian_thread = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("=== Starting Meridian AI Engineering-Awareness Agent ===")
    logger.info(f"Target Repository: {settings.target_github_repo}")
    logger.info(f"Sensitive Paths: {settings.sensitive_paths}")

    # 1. Initialize database tables
    init_db()

    # 2. Start Caspian Listener in Background Thread (if API key available or sandbox mintable)
    def run_caspian_listener():
        try:
            logger.info("Starting Caspian Communication Layer in background...")
            caspian_mgr = CaspianManager()
            caspian_mgr.init_client()
            caspian_mgr.setup_channels()
            caspian_mgr.register_handler(default_message_handler)
            caspian_mgr.start_listening()
        except Exception as e:
            logger.warning(f"Caspian listener stopped or unavailable: {e}")

    global caspian_thread
    caspian_thread = threading.Thread(target=run_caspian_listener, daemon=True)
    caspian_thread.start()

    yield
    logger.info("=== Shutting Down Meridian Server ===")


app = FastAPI(
    title="Meridian",
    description="AI Engineering-Awareness Agent watching GitHub PRs and communicating via Caspian",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(github_router)


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "app": "Meridian",
        "version": "0.1.0",
        "target_repo": settings.target_github_repo,
        "caspian_listener_active": caspian_thread.is_alive() if caspian_thread else False,
    }


def start_server():
    """Run uvicorn server for webhooks and health endpoints."""
    uvicorn.run(app, host="0.0.0.0", port=settings.port)


if __name__ == "__main__":
    start_server()
