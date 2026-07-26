import logging
import os
import httpx
from typing import Callable, Optional
from caspian_sdk import CommClient, Message
from meridian.config import settings
from meridian.storage.repository import register_active_conversation

logger = logging.getLogger("meridian.caspian")


class CaspianManager:
    """Manager for Caspian SDK communication layer."""

    _instance: Optional["CaspianManager"] = None

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None):
        self.api_key = api_key or settings.caspian_api_key
        self.base_url = base_url or settings.caspian_base_url
        self.client: Optional[CommClient] = None
        self.slack_connection: Optional[dict] = None
        self.telegram_connection: Optional[dict] = None
        CaspianManager._instance = self

    @classmethod
    def get_instance(cls) -> Optional["CaspianManager"]:
        return cls._instance

    def ensure_api_key(self) -> str:
        """Ensure a valid Caspian API key is available, minting a sandbox key if needed."""
        if self.api_key and self.api_key.strip():
            os.environ["CASPIAN_API_KEY"] = self.api_key
            return self.api_key

        logger.info("No CASPIAN_API_KEY found in config/env. Minting instant sandbox API key...")
        try:
            resp = httpx.post(
                f"{self.base_url}/v1/projects/sandbox",
                json={"name": "meridian-agent"},
                timeout=10.0,
            )
            resp.raise_for_status()
            data = resp.json()
            api_key = data.get("api_key")
            if api_key:
                logger.info("Successfully minted sandbox Caspian API key.")
                self.api_key = api_key
                os.environ["CASPIAN_API_KEY"] = api_key
                return api_key
            else:
                raise ValueError("Response missing api_key")
        except Exception as e:
            logger.error(f"Failed to mint sandbox API key: {e}")
            raise

    def init_client(self) -> CommClient:
        """Initialize the Caspian CommClient."""
        self.ensure_api_key()
        os.environ["CASPIAN_BASE_URL"] = self.base_url
        self.client = CommClient()
        return self.client

    def setup_channels(self):
        """Connect configured channels (Slack, Telegram)."""
        if not self.client:
            self.init_client()

        # Connect Slack
        try:
            if settings.slack_client_id and settings.slack_client_secret:
                logger.info("Connecting Slack using custom app credentials...")
                self.slack_connection = self.client.connect_slack(
                    slack_client_id=settings.slack_client_id,
                    slack_client_secret=settings.slack_client_secret,
                    slack_signing_secret=settings.slack_signing_secret,
                )
            else:
                logger.info("Installing Slack using shared Caspian app...")
                self.slack_connection = self.client.install_slack(
                    display_name="Meridian Agent",
                )

            auth_url = self.slack_connection.get("authorize_url") if isinstance(self.slack_connection, dict) else None
            if auth_url:
                logger.info(f"Slack connection initialized. Authorize URL: {auth_url}")
            else:
                logger.info(f"Slack connection established: {self.slack_connection}")
        except Exception as e:
            logger.warning(f"Slack setup notice: {e}")

        # Connect Telegram (if configured)
        if settings.telegram_bot_token:
            try:
                logger.info("Connecting Telegram bot...")
                self.telegram_connection = self.client.connect_telegram(
                    bot_token=settings.telegram_bot_token
                )
                logger.info(f"Telegram connected: {self.telegram_connection}")
            except Exception as e:
                logger.warning(f"Telegram setup notice: {e}")

    def register_handler(self, handler_func: Callable[[Message], None]):
        """Register the single inbound message handler."""
        if not self.client:
            self.init_client()

        @self.client.on_message
        def wrapper(message: Message):
            # Register active conversation in DB for proactive alerts
            try:
                register_active_conversation(
                    channel=message.channel,
                    conversation_id=message.conversation_id,
                    connection_id=message.connection_id,
                )
            except Exception as e:
                logger.warning(f"Failed to record active conversation: {e}")

            try:
                handler_func(message)
            except Exception as e:
                logger.exception(f"Error handling message {message.id}: {e}")

    def start_listening(self):
        """Start listening for incoming events (blocking loop)."""
        if not self.client:
            self.init_client()
        logger.info("Starting Caspian event listener...")
        self.client.listen()


def get_caspian_manager() -> Optional[CaspianManager]:
    return CaspianManager.get_instance()


def default_message_handler(message: Message):
    """Default Phase 1 message handler."""
    text = (message.text or "").strip()
    sender_info = message.sender or {}
    sender_name = sender_info.get("name") or sender_info.get("address") or "Developer"
    channel = message.channel

    logger.info(f"Received message from {sender_name} on {channel} (conv: {message.conversation_id}): {text}")

    if text.lower() == "ping":
        message.reply("pong")
    else:
        message.reply(
            f"Hello {sender_name}! I am Meridian, your AI engineering-awareness agent.\n"
            f"Received: `{text}`\n"
            f"Channel: `{channel}` | Conv: `{message.conversation_id}`"
        )
