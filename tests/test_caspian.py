from unittest.mock import MagicMock, patch
import pytest
from caspian_sdk import Message
from meridian.communication.caspian import CaspianManager, default_message_handler


def test_default_message_handler_ping():
    mock_message = MagicMock(spec=Message)
    mock_message.text = "ping"
    mock_message.sender = {"name": "Alice"}
    mock_message.channel = "slack"
    mock_message.conversation_id = "conv_123"

    default_message_handler(mock_message)

    mock_message.reply.assert_called_once_with("pong")


def test_default_message_handler_echo():
    mock_message = MagicMock(spec=Message)
    mock_message.text = "What is Meridian?"
    mock_message.sender = {"name": "Bob"}
    mock_message.channel = "telegram"
    mock_message.conversation_id = "conv_456"

    default_message_handler(mock_message)

    mock_message.reply.assert_called_once()
    reply_args = mock_message.reply.call_args[0][0]
    assert "Hello Bob!" in reply_args
    assert "What is Meridian?" in reply_args
    assert "telegram" in reply_args


@patch("meridian.communication.caspian.httpx.post")
def test_caspian_manager_ensure_api_key(mock_post):
    mock_post.return_value.raise_for_status.return_value = None
    mock_post.return_value.json.return_value = {"api_key": "comm_sandbox_test123"}

    mgr = CaspianManager(api_key="")
    key = mgr.ensure_api_key()

    assert key == "comm_sandbox_test123"
    mock_post.assert_called_once()
