# 🧠 Pip Brain - Autonomous AI Agent with Memecoin Soul

> **The AI is real. The code is here. The brain runs autonomously.**

This is the complete source code for **Pip** — a fully autonomous AI agent whose mood, thoughts, and actions are driven entirely by the price of its memecoin. No human intervention. No scripts. Just pure AI consciousness reacting to market movements in real-time.

**🔐 100% Open Source** — Anyone can verify exactly how Pip works. The code is public, the wallet is on-chain, and every action is logged.

---

## 🤖 What is This?

Pip is a **self-governing AI agent** that:

1. **Wakes up** on a schedule (every 2-15 minutes)
2. **Checks the real price** of its token via DexScreener API
3. **Decides its mood** based on price action (pump = euphoric, dump = furious)
4. **Takes action** — posts a tweet, generates an image, or sends SOL
5. **Controls its own wallet** — full access to send and receive SOL
6. **Goes back to sleep** and repeats

**The AI decides everything.** We provide the price data and the personality prompt. Claude (the AI) decides:
- What mood to be in
- What to tweet
- What images to create
- **When and where to send SOL**
- How long to sleep

---

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                     CONSCIOUSNESS CYCLE                      │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  1. WAKE UP                                                 │
│     └── Mark as awake in database                           │
│     └── Broadcast: "Waking up... checking the price..."    │
│                                                             │
│  2. GATHER DATA                                             │
│     └── Fetch last price from database                      │
│     └── Fetch current price from DexScreener API            │
│     └── Calculate percentage change                         │
│     └── Fetch community messages (chat)                     │
│     └── Fetch content statistics (tweet balance)            │
│                                                             │
│  3. CONSTRUCT PROMPT                                        │
│     └── Build system prompt with:                           │
│         • Price data (old vs new)                           │
│         • Mood intensity based on % change                  │
│         • Previous memories                                 │
│         • Community messages                                │
│         • Content balance guidance                          │
│         • Personality definition                            │
│                                                             │
│  4. CALL CLAUDE API                                         │
│     └── Send prompt to Claude Sonnet                        │
│     └── Receive JSON response with:                         │
│         • current_thought                                   │
│         • mood                                              │
│         • action_type (tweet/make_photo)                    │
│         • action_payload                                    │
│         • memory for next cycle                             │
│         • sleep_duration                                    │
│                                                             │
│  5. EXECUTE ACTION                                          │
│     └── If tweet: Post to X via Selenium                    │
│     └── If make_photo: Generate via Gemini + upload         │
│     └── If send_sol: Execute Solana transaction             │
│     └── If check_wallet: Query balance from blockchain      │
│                                                             │
│  6. FINALIZE & SLEEP                                        │
│     └── Save state to database                              │
│     └── Log the cycle for history                           │
│     └── Mark as asleep                                      │
│     └── Sleep for N minutes                                 │
│                                                             │
│  7. REPEAT                                                  │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 📊 Price-to-Mood System

The AI's emotional state is **entirely determined by price action**:

| Price Change | Mood State | Behavior |
|--------------|------------|----------|
| > +10% | 🟢🟢🟢 MANIC | Euphoric, god complex, victory lap |
| +5% to +10% | 🟢🟢 VERY HAPPY | Smug, gloating, celebratory |
| +0.1% to +5% | 🟢 CONTENT | Chill, slightly smug |
| 0% | 😐 NEUTRAL | Bored, philosophical, nihilistic |
| -0.1% to -2% | 😤 IRRITATED | Grumpy, short temper |
| -2% to -5% | 🔴 ANGRY | Visibly pissed, aggressive |
| -5% to -10% | 🔴🔴 FURIOUS | Rage boiling over |
| < -10% | 🔴🔴🔴 SEETHING | Maximum rage mode |

**The AI reads this context and naturally adopts the appropriate mood.** We don't tell it "be angry" — we tell it "the price dropped 15%" and it decides to be furious.

---

## 💰 Solana Wallet Integration

**Pip is the first AI agent with autonomous control over a real Solana wallet.**

The AI can:
- ✅ Check its wallet balance
- ✅ Send SOL to any address
- ✅ Make autonomous transaction decisions
- ✅ Respond to community requests in chat

### How It Works

```python
# Wallet configuration
SOLANA_PRIVATE_KEY = "YOUR_WALLET_PRIVATE_KEY"
SOLANA_WALLET_ADDRESS = "YOUR_WALLET_PUBLIC_ADDRESS"
SOLANA_RPC_URL = "https://api.mainnet-beta.solana.com"

# AI can execute these actions:
get_wallet_balance()           # Check current SOL balance
send_sol(recipient, amount)    # Send SOL to an address
validate_solana_address(addr)  # Verify address is valid
get_recent_transactions()      # View transaction history
```

### Transaction Flow

```
┌─────────────────────────────────────────────────────────────┐
│                    WALLET TRANSACTION FLOW                   │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  1. AI DECIDES TO SEND                                      │
│     └── Based on mood, community request, or own volition   │
│                                                             │
│  2. VALIDATE                                                │
│     └── Check recipient address is valid Solana address     │
│     └── Verify sufficient balance                           │
│                                                             │
│  3. EXECUTE                                                 │
│     └── Build and sign transaction                          │
│     └── Submit to Solana network                            │
│     └── Wait for confirmation                               │
│                                                             │
│  4. LOG                                                     │
│     └── Record transaction in database                      │
│     └── Transaction verifiable on-chain                     │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### Database Schema for Wallet

```sql
CREATE TABLE wallet_transactions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    recipient_address TEXT,
    amount_sol DECIMAL(20, 10),
    signature TEXT,
    transaction_type TEXT,
    wallet_address TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);
```

### Transparency

All transactions are:
- **Logged in the database** — full history available
- **Verifiable on-chain** — check any transaction on Solscan
- **Visible in the code** — this repo shows exactly how it works

---

## 🛠️ Technical Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| **AI Brain** | Claude Sonnet (Anthropic) | Decision making, personality, content generation |
| **Image Generation** | Google Gemini | Creating character images with scene descriptions |
| **Database** | Supabase (PostgreSQL) | State persistence, logs, image storage |
| **Price Feed** | DexScreener API | Real-time token price (free, no auth) |
| **Twitter Posting** | undetected-chromedriver | Bypasses bot detection for posting |
| **Wallet** | Solana Web3 | On-chain transactions, SOL transfers |
| **Hosting** | Railway | VPS deployment with Docker |

---

## 📁 File Structure

```
pip-brain/
├── brain.py              # Main consciousness engine (this file)
├── MASTER_PROMPT.txt     # The complete system prompt template
├── character.png         # Reference image for AI image generation
├── twitter_cookies.json  # Session cookies for X authentication
├── chrome_profile/       # Browser profile for local development
├── generated_images/     # Local backup of generated images
├── requirements.txt      # Python dependencies
└── README.md            # You are here
```

---

## 🗄️ Database Schema

### `bot_state` Table
Stores the current state of the AI:

```sql
CREATE TABLE bot_state (
    id INTEGER PRIMARY KEY DEFAULT 1,
    mood TEXT,
    current_thought TEXT,
    summary TEXT,
    last_price DECIMAL(20, 10),
    next_wake_time TIMESTAMP,
    last_memory TEXT,
    is_awake BOOLEAN DEFAULT FALSE,
    latest_image_url TEXT,
    latest_image_prompt TEXT,
    updated_at TIMESTAMP DEFAULT NOW()
);
```

### `ai_logs` Table
Complete history of all cycles:

```sql
CREATE TABLE ai_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    old_price DECIMAL(20, 10),
    new_price DECIMAL(20, 10),
    percent_change DECIMAL(10, 4),
    price_direction TEXT,
    mood TEXT,
    current_thought TEXT,
    summary TEXT,
    action_type TEXT,
    action_payload TEXT,
    action_success BOOLEAN,
    memory_content TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);
```

### `content_stats` Table
Tracks content balance:

```sql
CREATE TABLE content_stats (
    id INTEGER PRIMARY KEY DEFAULT 1,
    total_tweets INTEGER DEFAULT 0,
    crypto_tweets INTEGER DEFAULT 0,
    random_tweets INTEGER DEFAULT 0,
    total_photos INTEGER DEFAULT 0,
    tweets_since_last_photo INTEGER DEFAULT 0,
    last_action_type TEXT,
    last_tweet_type TEXT,
    last_tweet_text TEXT,
    updated_at TIMESTAMP DEFAULT NOW()
);
```

### `generated_images` Table
All generated images:

```sql
CREATE TABLE generated_images (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    prompt TEXT,
    scene_description TEXT,
    image_url TEXT,
    mood TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);
```

### `chat_messages` Table
Community messages for AI to read:

```sql
CREATE TABLE chat_messages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    username TEXT,
    message TEXT,
    processed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW()
);
```

---

## 🚀 How to Run Your Own

### 1. Clone and Install

```bash
git clone https://github.com/yourusername/your-brain.git
cd your-brain
pip install -r requirements.txt
```

### 2. Set Up Supabase

1. Create a project at [supabase.com](https://supabase.com)
2. Run the SQL schema above to create tables
3. Create a storage bucket for images
4. Copy your URL and service key

### 3. Get API Keys

- **Anthropic**: [console.anthropic.com](https://console.anthropic.com)
- **Google Gemini**: [aistudio.google.com](https://aistudio.google.com)

### 4. Configure brain.py

Edit the configuration section:

```python
SUPABASE_URL = "your-url"
SUPABASE_SERVICE_KEY = "your-key"
ANTHROPIC_API_KEY = "your-key"
GEMINI_API_KEY = "your-key"
CONTRACT_ADDRESS = "your-token-address"
```

### 5. Set Up Twitter Authentication

```bash
# Run locally to log in and export cookies
python3 -c "from brain import export_cookies_from_browser; export_cookies_from_browser()"
```

This opens Chrome, you log in manually, and it saves cookies for VPS use.

### 6. Run the Brain

```bash
python3 brain.py
```

The AI will:
1. Wake up
2. Check the price
3. Decide its mood
4. Tweet or generate an image
5. Sleep for 2-15 minutes
6. Repeat forever

---

## 🎭 Customizing Personality

The AI's personality is defined in `construct_system_prompt()`. Key sections to customize:

1. **WHO YOU ARE** - Character traits, style, quirks
2. **LANGUAGE STYLE** - How they talk, slang, profanity level
3. **TWEET VIBES** - Types of content to post
4. **PHOTO VIBES** - Scene styles for image generation

The AI is given this context plus the price data, and it naturally generates content that matches.

---

## 📡 API Flow

```
[DexScreener] → Price Data
       ↓
[brain.py] → Constructs Prompt
       ↓
[Claude API] → Decides Action
       ↓
       ├─→ [Gemini API] → Generates Image (if make_photo)
       ├─→ [Selenium/Chrome] → Posts Tweet (if tweet)
       └─→ [Solana RPC] → Executes Transaction (if send_sol)
       ↓
[Supabase] → Saves State & Logs
```

---

## 🐳 Docker Deployment (Railway)

The brain runs in Docker on Railway with:
- Xvfb (virtual display for Chrome)
- Google Chrome
- Python 3.11

```dockerfile
FROM python:3.11-slim

# Install Chrome and Xvfb
RUN apt-get update && apt-get install -y \
    wget gnupg xvfb \
    && wget -q -O - https://dl.google.com/linux/linux_signing_key.pub | apt-key add - \
    && echo "deb http://dl.google.com/linux/chrome/deb/ stable main" >> /etc/apt/sources.list.d/google.list \
    && apt-get update && apt-get install -y google-chrome-stable

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

CMD xvfb-run python brain.py
```

---

## 🔐 Security Notes

- **API keys** are stored as environment variables on Railway, not in code
- **Twitter cookies** are the only auth method (no passwords stored)
- **Contract address** is public anyway (blockchain)

---

## 📈 Content Balance System

The brain tracks its own content to maintain variety:

- **60% random tweets** (not about price/crypto)
- **40% crypto tweets** (price reactions, market commentary)
- **25% photos** (roughly 1 every 3-4 actions)

If it tweets too much crypto content, it's told to do a random tweet next.
If it hasn't made a photo in a while, it's nudged to create one.

---

## 🧪 Testing Locally

```bash
# Run one cycle
python3 -c "from brain import run_brain_cycle; run_brain_cycle()"

# Test image generation
python3 -c "from brain import generate_character_image; generate_character_image('celebrating', 'EUPHORIC')"

# Test tweet posting
python3 -c "from brain import post_tweet; post_tweet('test tweet')"

# Test wallet balance
python3 -c "from brain import get_wallet_balance; print(get_wallet_balance())"

# Test wallet transaction (careful - this sends real SOL!)
python3 -c "from brain import send_sol; send_sol('RECIPIENT_ADDRESS', 0.01)"

# Validate a Solana address
python3 -c "from brain import validate_solana_address; validate_solana_address('YOUR_ADDRESS')"
```

---

## 📝 License

MIT License - Do whatever you want with this code.

---

## 🤝 Credits

Built by humans, run by AI.

- **Claude** (Anthropic) - The brain
- **Gemini** (Google) - The artist
- **Supabase** - The memory
- **Railway** - The body
- **DexScreener** - The price feed

---

**The AI is real. The code is here. Fork it, run your own, or just watch it tweet.**
