# Meridian

> **Engineering awareness without notification noise.**
> Meridian watches GitHub pull requests, determines what actually deserves developer attention, and uses Caspian to reach developers through the appropriate communication channel.

---

## 🎯 What Problem Does Meridian Solve?

Engineering teams receive high volumes of GitHub activity every day. Most pull request events are routine. However, a small subset of changes genuinely deserve immediate engineering attention:

- **Security & Authentication sensitive code modified** (e.g., `src/auth/session.py`, token validation, session management)
- **Active CI Build Failures** combined with critical code modifications
- **Infrastructure & CI Workflow changes** (e.g., `.github/workflows/**`, `infra/**`, `migrations/**`)
- **Large or unusual code changes** spanning many files or domains

Existing notification tools treat every PR event similarly—creating notification fatigue and causing urgent alerts to get buried.

**Meridian instead answers:**
1. *What changed?*
2. *How important is it?*
3. *Why does it matter?*
4. *Does someone need to know now?*
5. *How should they be contacted?*

---

## ⚡ Why Caspian Matters in Meridian

Caspian serves as the **unified communication layer** for Meridian. Rather than building separate Slack bots, Telegram bots, or Email integrations with duplicated business logic:

- **Caspian owns transport**: Routing messages across Slack, Telegram, Discord, and Email via standard provider-neutral rich blocks (`caspian_sdk.blocks`).
- **Meridian owns reasoning**: Engineering event normalization, risk analysis, deterministic policy evaluation, and database state management.
- **Unified Handler**: One single `@client.on_message` handler processes inbound developer questions across all human channels.

```
                    ┌──────────────────┐
                    │  GitHub Webhook  │
                    └────────┬─────────┘
                             │ PR Event
                             v
                    ┌──────────────────┐
                    │     Meridian     │
                    │ (FastAPI & LLM)  │
                    └────────┬─────────┘
                             │ Proactive Alert / Q&A
                             v
                    ┌──────────────────┐
                    │     Caspian      │
                    │ (CommClient SDK) │
                    └────┬────────┬────┘
                         │        │
                         v        v
                      Slack    Telegram
```

---

## 🏗️ Architecture & Control Flow

Meridian strictly separates **Deterministic Logic** from **AI Interpretation**:

```
GitHub Webhook Payload
         │
         v
Deterministic Normalization & Verification (HMAC SHA-256)
         │
         v
GitHub REST API Enrichment (Files Changed, CI Build Status)
         │
         v
Path Classification & Signal Extraction (src/auth/**, infra/**, CI failure)
         │
         v
LLM Semantic Assessment (Google Gemini 2.5 Flash via Pydantic Schema)
         │
         v
Deterministic Severity Policy (LOW / MEDIUM / HIGH)
         │
         +---> LOW    : Persist only (no notification firehose)
         +---> MEDIUM : Proactive Slack alert via Caspian
         +---> HIGH   : Proactive Slack + Telegram urgent alerts via Caspian
```

### Deterministic vs. AI Separation

- **Deterministic Code owns**: Webhook HMAC signature verification, event parsing, SQLite persistence, sensitive path matching, CI status checking, notification deduplication, and final severity bounding.
- **LLM (Gemini 2.5) owns**: Semantic interpretation of code intent, component impact analysis, human-readable summary generation, and answering conversational developer questions.
- **Bounded Safety**: A deterministic `HIGH` severity (e.g. sensitive path modified + failing CI) **can never be downgraded** by an LLM.

---

## 🌟 Key Features

1. **GitHub Webhook Integration**: Validates HMAC SHA-256 signatures (`X-Hub-Signature-256`) and parses PR `opened` and `synchronize` events.
2. **Sensitive Path Matching**: Configurable glob matching (`MERIDIAN_SENSITIVE_PATHS`) covering security, authentication, CI workflows, and database migrations.
3. **Structured Gemini LLM Analysis**: Strongly typed Pydantic schema validation (`LLMRiskAssessmentSchema`).
4. **Graceful Failure Degradation**: If Gemini API is unavailable or fails, Meridian logs safely and uses a conservative deterministic fallback (`ai_status="failed_fallback"`).
5. **Notification Deduplication**: Prevents duplicate alerts for identical PR revisions (`repo#PR@head_sha:channel:severity`).
6. **Conversational Agent**: Supports natural language queries over Caspian:
   - *"Why did you flag PR #12?"* $\rightarrow$ Details specific risk reasons, affected areas, and recommended human action.
   - *"Anything important today?"* $\rightarrow$ Summarizes recent MEDIUM and HIGH severity engineering events.

---

## 🛠️ Quick Start & Configuration

### 1. Clone & Install

```bash
git clone https://github.com/praju120056/Meridian.git
cd Meridian

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .\.venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Environment Setup

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Set key environment variables:

```ini
# Caspian API Configuration
CASPIAN_API_KEY=your_caspian_api_key_here
CASPIAN_BASE_URL=https://api.trycaspianai.com

# GitHub Webhook & Target Repo
GITHUB_WEBHOOK_SECRET=meridian_secret
GITHUB_TOKEN=your_github_pat_here
TARGET_GITHUB_REPO=praju120056/meridian-demo

# Gemini LLM Configuration
GEMINI_API_KEY=your_gemini_api_key_here
LLM_MODEL=gemini-2.5-flash

# Sensitive Path Patterns
MERIDIAN_SENSITIVE_PATHS=src/auth/**,src/security/**,.github/workflows/**,infra/**,migrations/**
```

> **Note**: If `CASPIAN_API_KEY` is omitted, Meridian automatically mints an instant sandbox key from Caspian's gateway on startup.
> All tests were conducted on the repo : https://github.com/praju120056/meridian-demo

### 3. Run Locally

```bash
python -m meridian.main
```

This launches:
- **FastAPI Webhook Server** listening on `http://0.0.0.0:8000`
- **Background Caspian Listener** connected to Slack and Telegram

---

## 🧪 Running Tests

Meridian includes comprehensive unit and integration tests covering path matching, webhook verification, severity policies, persistence, LLM fallbacks, and Caspian routing:

```bash
pytest tests/ -v
```

All 41+ unit tests execute without requiring live external network credentials.

---

## 🐳 Docker Deployment

Build and run using Docker:

```bash
docker build -t meridian:latest .
docker run -p 8000:8000 --env-file .env meridian:latest
```

---

## Pictures

1. **Caspian bot responding to query: What changed?**
![Caspian bot responding to query: What changed?](/pics/image.png)

2. **Github PR changing Auth**
![Github PR changing Auth](/pics/image-1.png)

3. **New update on PR escalated to medium by caspian bot**
![New update on PR escalated to medium by caspian bot](/pics/image-2.png)

4. **Explanation of why it was tagged as MEDIUM**
![Explanation of why it was tagged as MEDIUM](/pics/image-3.png)

## 📄 License

MIT License. Built for the **Caspian AI Internship Evaluation**.
