# Caspian SDK Integration Notes & Technical Findings (Phase 0)

**Date**: July 26, 2026  
**SDK Package**: `caspian-sdk` (v0.5.0)  
**Hosted Gateway**: `https://api.trycaspianai.com`  

---

## 1. SDK Version & Integration Overview

* **SDK Version**: `caspian-sdk 0.5.0` (Python 3.11+)
* **Architecture**: Caspian acts as a unified messaging gateway between multi-platform human channels (Slack, Telegram, Discord, Email, X, SMS) and an AI Agent.
* **Core Abstraction**: `caspian_sdk.CommClient` provides a single inbound `@client.on_message` handler and standardized `message.reply()` / `client.send_message()` methods across all connected channels.

---

## 2. Installation & Setup Process

### Installation
```bash
pip install caspian-sdk
# or via uv:
uv add caspian-sdk
```

### Environment Configuration
The SDK automatically reads `CASPIAN_API_KEY` and `CASPIAN_BASE_URL` from the environment or `.env`.

### Instant Key Generation (Free Channels)
Free channels (Slack, Telegram, Discord, Email) require **no registration or credit card**. An API key can be minted via HTTP:
```bash
curl -s -X POST https://api.trycaspianai.com/v1/projects/sandbox \
  -H 'Content-Type: application/json' -d '{"name":"meridian-agent"}'
```
Returns: `{"project_id": "...", "api_key": "comm_sandbox_..."}`.

---

## 3. Slack Connection

Caspian supports two Slack connection modes:

1. **Quick / Shared App (`install_slack`)** *(Recommended for fast dev/demo)*:
   ```python
   slack_conn = client.install_slack(display_name="Meridian", icon_url="https://...")
   # Returns dict with 'authorize_url' ("Add to Slack")
   ```
2. **Branded / Custom App (`connect_slack`)**:
   ```python
   slack_conn = client.connect_slack(
       slack_client_id="...",
       slack_client_secret="...",
       slack_signing_secret="..."
   )
   ```
   Requires OAuth redirect URL `https://api.trycaspianai.com/v1/oauth/slack/callback` and Bot Token Scopes (`chat:write`, `channels:history`, `im:history`, `app_mentions:read`).

---

## 4. Telegram Connection

Telegram requires a bot token created via `@BotFather`:
```python
telegram_conn = client.connect_telegram(bot_token="7123456789:AAE...")
```
Caspian automatically registers the gateway webhook with Telegram.

---

## 5. Inbound Message Handler API

A single decorator receives messages from all connected channels:

```python
from caspian_sdk import CommClient, Message

client = CommClient()

@client.on_message
def handle_message(message: Message):
    print(f"Received message on {message.channel}: {message.text}")
    message.reply("Pong!")

# Starts event polling loop (blocking)
client.listen()
```

Listener parameters:
* `ack="Processing request..."`: Sends instant auto-reply while handler processes.
* `concurrency="queue" | "debounce" | "drop" | "parallel"`: Controls message concurrency per conversation thread.

---

## 6. Key Message Fields (`Message` Dataclass)

| Attribute | Type | Description |
| :--- | :--- | :--- |
| `message.id` | `str` | Unique message ID |
| `message.conversation_id` | `str` | Stable thread/chat ID across messages on this channel |
| `message.connection_id` | `str` | ID of the channel connection |
| `message.channel` | `str` | Channel identifier (`"slack"`, `"telegram"`, `"email"`, etc.) |
| `message.sender` | `dict \| None` | Sender info (`{"address": "...", "name": "..."}`) |
| `message.subject` | `dict \| None` | Subject line (email/supported channels) |
| `message.text` | `str \| None` | Plain text content |
| `message.html` | `str \| None` | HTML content (if applicable) |
| `message.media` | `list[dict]` | File attachments (`name`, `mime_type`, `url`/`data`, `size`) |

---

## 7. Reply & Proactive Messaging APIs

### Reactive Reply (`message.reply`)
```python
message.reply(
    text="PR #12 is HIGH severity",
    blocks=[...],  # Provider-neutral blocks
    media=[...]
)
```

### Proactive Sending (`client.send_message` & `client.initiate`)
1. **Send to existing conversation**:
   ```python
   client.send_message(
       conversation_id="conv_123",
       text="Urgent PR alert!",
       blocks=[...]
   )
   ```
2. **Cold-start conversation (`client.initiate`)**:
   ```python
   client.initiate(
       connection_id="conn_123",
       recipient="user@example.com",
       text="Initial alert"
   )
   ```
3. **List Active Conversations**:
   ```python
   conversations = client.list_conversations(connection_id="conn_123")
   ```

---

## 8. Rich Provider-Neutral Blocks (`caspian_sdk.blocks`)

Caspian provides standard block helpers that translate natively to Slack Block Kit, Discord embeds, HTML email, or formatted text:

```python
from caspian_sdk import blocks

pr_blocks = [
    blocks.heading("PR #12 — HIGH Severity"),
    blocks.text("Refactor session token validation"),
    blocks.fields([
        {"title": "Why", "value": "Auth code modified + CI failing"},
        {"title": "Path", "value": "src/auth/session.py"}
    ]),
    blocks.divider(),
    blocks.buttons([
        {"label": "View PR", "url": "https://github.com/org/repo/pull/12"}
    ])
]

message.reply(blocks=pr_blocks)
```

---

## 9. Platform Etiquette / Behavior Prompt

To instruct LLMs on platform formatting constraints (SMS lengths, Slack markdown, etc.):
```python
guide = client.behavior_prompt()
# Or per-channel guide:
slack_guide = client.channel_guide("slack")
```

---

## 10. Testing & Verification Facilities

* `client.test_email(text="...", subject="...")`: Sends a test email to trigger listener during dev verification.
* Mocking: `httpx` responses or `CommClient._http` calls can be mocked in `pytest` for unit testing without live network calls.

---

## 11. Core System & Identity Assumptions Verification

1. **Cross-Channel Identity**: Confirmed that Caspian treats `conversation_id` as channel/thread-specific. Meridian must store channel connections & active conversation IDs in its SQLite database to manage notification routing.
2. **Deterministic vs. AI Responsibility**: Caspian handles multi-channel transport; Meridian owns engineering event normalization, risk assessment, and tool dispatching.
3. **Proactive Alerts**: To broadcast proactive GitHub alerts (e.g. PR opened), Meridian will fetch/store active Slack/Telegram `conversation_id`s or `connection_id`s recorded during developer interactions or initialization.

---

## 12. Recommended Phase 1 Implementation

1. Create minimal application directory structure (`meridian/app/...`).
2. Implement sandbox API key provisioning helper if `CASPIAN_API_KEY` is not present.
3. Connect Slack via `client.install_slack()` / `client.connect_slack()`.
4. Connect Telegram via `client.connect_telegram()` (when bot token configured).
5. Register `@client.on_message` with a basic `"ping"` -> `"pong"` response and log incoming `conversation_id` / `channel`.
6. Verify end-to-end connection via live message test.
