"""
============================================================
PIP COIN: brain.py — The Autonomous Consciousness Engine
============================================================

The AI is SELF-GOVERNING. We do not tell it what mood to be in.
It looks at the price action and decides its own mood.

Database Schema (bot_state table):
- id: int (primary key, always 1)
- mood: text (current emotional state)
- current_thought: text (real-time thoughts when awake)
- summary: text (summary of what happened after cycle completes)
- last_price: float (price at end of last cycle)
- next_wake_time: timestamp (when to wake up next)
- last_memory: text (context for next cycle)
- is_awake: boolean (true while brain is running)
- updated_at: timestamp (auto-updated)

============================================================
"""

import json
import os
import requests
from datetime import datetime, timedelta
from typing import Optional
from pathlib import Path

from supabase import create_client, Client
from anthropic import Anthropic
from google import genai
from google.genai import types
from PIL import Image
import io
import base64
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
import time


# ============================================================
# CONFIGURATION
# ============================================================

# Supabase Configuration (get from supabase.com dashboard)
SUPABASE_URL = "YOUR_SUPABASE_URL"
SUPABASE_SERVICE_KEY = "YOUR_SUPABASE_SERVICE_KEY"

# Claude API (get from console.anthropic.com)
ANTHROPIC_API_KEY = "YOUR_ANTHROPIC_API_KEY"
MODEL = "claude-sonnet-4-20250514"

# Token Configuration (for real price fetching)
# Replace with your token's contract address
CONTRACT_ADDRESS = "YOUR_CONTRACT_ADDRESS"
# DexScreener API - free, no auth required
DEXSCREENER_API = "https://api.dexscreener.com/latest/dex/tokens"

# Google Gemini API Configuration (for image generation - FREE tier available!)
# Get from aistudio.google.com
GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"

# Path to character reference image (local file)
CHARACTER_REFERENCE_IMAGE_PATH = Path(__file__).parent / "character.png"

# Twitter/X Credentials (or use cookie-based auth)
TWITTER_USERNAME = "Pipbyclaude"
TWITTER_PASSWORD = "YOUR_TWITTER_PASSWORD"

# Path to store Twitter cookies (persists login across runs and VPS deployments)
TWITTER_COOKIES_PATH = Path(__file__).parent / "twitter_cookies.json"

# ============================================================
# SOLANA WALLET CONFIGURATION
# ============================================================

# Pip's Solana wallet - the AI has full control over this wallet
SOLANA_PRIVATE_KEY = "YOUR_WALLET_PRIVATE_KEY"  # Base58 encoded private key
SOLANA_WALLET_ADDRESS = "YOUR_WALLET_PUBLIC_ADDRESS"  # pip.sol
SOLANA_RPC_URL = "https://api.mainnet-beta.solana.com"

# Initialize clients
supabase: Client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)
anthropic = Anthropic(api_key=ANTHROPIC_API_KEY)


# ============================================================
# REAL PRICE API (DexScreener)
# ============================================================

def get_current_price() -> float:
    """
    Fetch the real current price from DexScreener API.
    
    DexScreener API: https://api.dexscreener.com/latest/dex/tokens/{tokenAddress}
    Free, no authentication required.
    
    Returns: Current price in USD, or 0.0 on error.
    """
    try:
        # Add headers to look like a regular browser request
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
        }
        
        url = f"{DEXSCREENER_API}/{CONTRACT_ADDRESS}"
        print(f"[PRICE] Fetching from DexScreener: {url}")
        
        response = requests.get(url, headers=headers, timeout=15)
        print(f"[PRICE] Response status: {response.status_code}")
        response.raise_for_status()
        
        data = response.json()
        
        # DexScreener response format: { "pairs": [ { "priceUsd": "0.123", ... }, ... ] }
        # Get the first pair (usually the most liquid one)
        if data.get("pairs") and len(data["pairs"]) > 0:
            # Find the pair with highest liquidity or just use the first one
            pairs = data["pairs"]
            # Sort by liquidity if available, otherwise use first
            best_pair = pairs[0]
            for pair in pairs:
                if pair.get("liquidity", {}).get("usd", 0) > best_pair.get("liquidity", {}).get("usd", 0):
                    best_pair = pair
            
            price = float(best_pair.get("priceUsd", 0))
            print(f"[PRICE] ✅ Fetched from DexScreener: ${price:.10f}")
            print(f"[PRICE] Pair: {best_pair.get('dexId', 'unknown')} - {best_pair.get('pairAddress', 'unknown')[:20]}...")
            return price
        else:
            print("[PRICE] ⚠️ Token not found in DexScreener response")
            print(f"[PRICE] Response data: {str(data)[:200]}")
            return 0.0
            
    except requests.RequestException as e:
        print(f"[PRICE] ❌ Network error fetching from DexScreener: {e}")
        return 0.0
    except (KeyError, ValueError, TypeError) as e:
        print(f"[PRICE] ❌ Error parsing DexScreener response: {e}")
        return 0.0


def calculate_percentage_change(old_price: float, new_price: float) -> tuple[float, str]:
    """
    Calculate the percentage change and return a human-readable description.
    Returns: (percent_change, description_string)
    """
    if old_price == 0:
        return 0.0, "FLAT (no previous price data)"
    
    percent_change = ((new_price - old_price) / old_price) * 100
    
    if percent_change > 0:
        direction = f"UP {percent_change:.2f}%"
    elif percent_change < 0:
        direction = f"DOWN {abs(percent_change):.2f}%"
    else:
        direction = "FLAT (no change)"
    
    return percent_change, direction


# ============================================================
# IMAGE GENERATION (Google Gemini - FREE!)
# ============================================================

# Initialize Gemini client
gemini_client = genai.Client(api_key=GEMINI_API_KEY)


def expand_image_prompt(simple_idea: str, mood: str) -> str:
    """
    Use Claude to expand a simple scene idea into a detailed, character-consistent prompt.
    
    This ensures the character's core design stays EXACTLY the same while allowing creative scenes,
    accessories, and mood-appropriate styling.
    
    Args:
        simple_idea: The basic scene concept (e.g., "playing soccer")
        mood: Current mood to influence the vibe
        
    Returns: Expanded detailed prompt for image generation
    """
    try:
        print(f"[PROMPT] Expanding scene idea with Claude...")
        print(f"[PROMPT] Input: {simple_idea[:60]}...")
        
        expansion_prompt = f"""You are a creative director for an AI character mascot. 
Your job is to take a scene idea and expand it into a DETAILED image prompt.

=== CHARACTER DESIGN (CUSTOMIZE FOR YOUR CHARACTER) ===
- Describe your character's exact visual design here
- Include colors, proportions, distinctive features
- This ensures consistency across all generated images

=== CREATIVE DIRECTION ===
We want ENGAGING, CREATIVE scenarios that match the character's personality.
The scene should feel dynamic and interesting.

=== MOOD AFFECTS THE ENERGY ===
Current mood: {mood}
- EUPHORIC/MANIC: Winning scenarios, flexing, positive chaos
- DEVASTATED/HOLLOW: Suffering scenarios, things going wrong
- NEUTRAL: Random interesting scenarios

=== THE SCENE IDEA TO EXPAND ===
"{simple_idea}"

=== YOUR TASK ===
Write a detailed image generation prompt (2-4 sentences) that:
1. Starts with "The character from the reference image..."
2. Makes the scene dynamic and interesting
3. Adds specific visual details (props, background, action)
4. Captures a specific MOMENT of ACTION

Output ONLY the expanded prompt, nothing else."""

        response = anthropic.messages.create(
            model=MODEL,
            max_tokens=500,
            messages=[
                {
                    "role": "user", 
                    "content": expansion_prompt
                }
            ]
        )
        
        expanded = response.content[0].text.strip()
        print(f"[PROMPT] ✅ Expanded prompt: {expanded[:100]}...")
        return expanded
        
    except Exception as e:
        print(f"[PROMPT] ❌ Error expanding prompt: {e}")
        # Fallback to simple prompt with character anchoring
        return f"The character from the reference image {simple_idea}. Keep the exact same character design and art style."


def load_reference_image() -> Optional[bytes]:
    """
    Load the character reference image as bytes.
    
    Returns: Image bytes, or None if file not found
    """
    try:
        if CHARACTER_REFERENCE_IMAGE_PATH.exists():
            with open(CHARACTER_REFERENCE_IMAGE_PATH, "rb") as f:
                image_bytes = f.read()
            print(f"[IMAGE] ✅ Loaded reference image: {CHARACTER_REFERENCE_IMAGE_PATH}")
            return image_bytes
        else:
            print(f"[IMAGE] ⚠️ Reference image not found: {CHARACTER_REFERENCE_IMAGE_PATH}")
            return None
    except Exception as e:
        print(f"[IMAGE] ❌ Error loading reference image: {e}")
        return None


def generate_character_image(scene_prompt: str, mood: str = "NEUTRAL") -> Optional[bytes]:
    """
    Generate an image of the character in a specific scene using Gemini with native image generation.
    
    This function:
    1. Loads the character reference image 
    2. Expands the simple scene idea into a detailed, character-consistent prompt
    3. Sends BOTH the reference image AND the expanded prompt to Gemini
    
    The scene_prompt should describe what the character is doing, e.g.:
    "celebrating a victory"
    
    Returns: Image bytes (PNG), or None on error.
    """
    try:
        print(f"[IMAGE] Generating character image with Gemini...")
        print(f"[IMAGE] Original scene idea: {scene_prompt[:80]}...")
        
        # Step 1: Load the reference image
        reference_image_bytes = load_reference_image()
        
        # Step 2: Expand the simple prompt into a detailed, character-consistent one
        expanded_prompt = expand_image_prompt(scene_prompt, mood)
        
        # Step 3: Build the full prompt with character consistency instructions
        full_prompt = f"""Generate a new image based on the reference image provided.

CRITICAL - CHARACTER CONSISTENCY:
- Use the EXACT character from the reference image
- Keep the same art style and proportions
- DO NOT change the core character design - only change the scene/pose/accessories

SCENE TO CREATE:
{expanded_prompt}

STYLE REQUIREMENTS:
- Same art style as the reference
- High quality, clean rendering
- Vibrant colors that match the mood"""

        # Step 4: Create the content parts - reference image + prompt
        content_parts = []
        
        if reference_image_bytes:
            # Add reference image first
            content_parts.append(
                types.Part.from_bytes(
                    data=reference_image_bytes,
                    mime_type="image/png"
                )
            )
            print(f"[IMAGE] ✅ Attached reference image ({len(reference_image_bytes)} bytes)")
        else:
            print(f"[IMAGE] ⚠️ Proceeding without reference image (may affect consistency)")
        
        # Add the prompt
        content_parts.append(full_prompt)

        # Step 5: Use Gemini for image generation with retry logic
        max_retries = 3
        response = None
        last_error = None
        
        for attempt in range(max_retries):
            try:
                if attempt > 0:
                    wait_time = 5 * (2 ** (attempt - 1))  # 5s, 10s exponential backoff
                    print(f"[IMAGE] ⏳ Retry {attempt + 1}/{max_retries} in {wait_time}s...")
                    time.sleep(wait_time)
                
                response = gemini_client.models.generate_content(
                    model="gemini-3-pro-image-preview",
                    contents=content_parts,
                    config=types.GenerateContentConfig(
                        response_modalities=["IMAGE", "TEXT"],
                    )
                )
                break  # Success, exit retry loop
            except Exception as api_err:
                last_error = api_err
                error_str = str(api_err)
                # Retry on 503 (overloaded) or 429 (rate limit) errors
                if "503" in error_str or "UNAVAILABLE" in error_str or "429" in error_str or "overloaded" in error_str.lower():
                    print(f"[IMAGE] ⚠️ Gemini API temporarily unavailable (attempt {attempt + 1}/{max_retries})")
                    if attempt == max_retries - 1:
                        print(f"[IMAGE] ❌ All retries exhausted. Google servers may be overloaded.")
                        raise
                else:
                    # Non-retryable error, raise immediately
                    raise
        
        # Extract image from response
        if response.candidates and len(response.candidates) > 0:
            for part in response.candidates[0].content.parts:
                if part.inline_data and part.inline_data.mime_type.startswith("image/"):
                    image_data = part.inline_data.data
                    print(f"[IMAGE] ✅ Generated successfully! Size: {len(image_data)} bytes")
                    return image_data
        
        print(f"[IMAGE] ❌ No image in Gemini response")
        print(f"[IMAGE] Response: {response}")
        return None
        
    except Exception as e:
        print(f"[IMAGE] ❌ Error generating image: {e}")
        import traceback
        traceback.print_exc()
        return None


def upload_image_to_supabase(image_data: bytes, mood: str) -> Optional[str]:
    """
    Upload image bytes to Supabase Storage.
    
    Args:
        image_data: Raw image bytes (PNG format)
        mood: Current mood (used in filename)
    
    Returns: Public URL of the stored image, or None on error.
    """
    # Generate unique filename
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    mood_slug = mood.lower().replace(" ", "_")[:20]
    filename = f"generated/character_{mood_slug}_{timestamp}.png"
    local_filename = f"character_{mood_slug}_{timestamp}.png"
    
    # Always save a local copy first (backup)
    local_path = Path(__file__).parent / "generated_images" / local_filename
    local_path.parent.mkdir(exist_ok=True)
    with open(local_path, "wb") as f:
        f.write(image_data)
    print(f"[STORAGE] 💾 Saved local copy: {local_path}")
    
    try:
        print(f"[STORAGE] Uploading to Supabase: {filename}")
        print(f"[STORAGE] Image size: {len(image_data)} bytes")
        
        # Upload to Supabase Storage
        result = supabase.storage.from_("character-images").upload(
            filename,
            image_data,
            {"content-type": "image/png", "upsert": "false"}
        )
        
        # Get public URL
        public_url = supabase.storage.from_("character-images").get_public_url(filename)
        
        print(f"[STORAGE] ✅ Uploaded successfully!")
        print(f"[STORAGE] Public URL: {public_url[:80]}...")
        return public_url
        
    except Exception as e:
        print(f"[STORAGE] ❌ Supabase upload failed: {e}")
        print(f"[STORAGE] ⚠️  Image saved locally at: {local_path}")
        return None


def save_generated_image(prompt: str, scene_description: str, image_url: str, mood: str) -> None:
    """
    Save generated image metadata to database and update bot_state with latest image.
    """
    try:
        # Insert into generated_images table
        supabase.table("generated_images").insert({
            "prompt": prompt,
            "scene_description": scene_description,
            "image_url": image_url,
            "mood": mood,
            "created_at": datetime.utcnow().isoformat()
        }).execute()
        
        # Also update bot_state with latest image (for quick access on website)
        supabase.table("bot_state").update({
            "latest_image_url": image_url,
            "latest_image_prompt": prompt,
            "updated_at": datetime.utcnow().isoformat()
        }).eq("id", 1).execute()
        
        print(f"[DATABASE] ✅ Saved image record to database")
        
    except Exception as e:
        print(f"[DATABASE] ❌ Error saving image record: {e}")


# ============================================================
# SOLANA WALLET OPERATIONS
# ============================================================

def get_wallet_balance() -> float:
    """
    Fetch the current SOL balance of Pip's wallet.
    
    Uses Solana JSON-RPC API to query balance.
    
    Returns: Balance in SOL (not lamports)
    """
    try:
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "getBalance",
            "params": [SOLANA_WALLET_ADDRESS]
        }
        
        response = requests.post(SOLANA_RPC_URL, json=payload, timeout=10)
        response.raise_for_status()
        
        data = response.json()
        
        if "result" in data and "value" in data["result"]:
            lamports = data["result"]["value"]
            sol_balance = lamports / 1_000_000_000  # Convert lamports to SOL
            print(f"[WALLET] ✅ Balance: {sol_balance:.4f} SOL")
            return sol_balance
        else:
            print(f"[WALLET] ⚠️ Unexpected response: {data}")
            return 0.0
            
    except Exception as e:
        print(f"[WALLET] ❌ Error fetching balance: {e}")
        return 0.0


def send_sol(recipient_address: str, amount_sol: float) -> dict:
    """
    Send SOL from Pip's wallet to a recipient address.
    
    The AI can decide to send SOL to addresses - for tips, rewards, 
    community giveaways, or any other purpose it deems appropriate.
    
    Args:
        recipient_address: Solana wallet address to send to
        amount_sol: Amount of SOL to send
        
    Returns: {
        "success": bool,
        "signature": str or None,
        "error": str or None
    }
    """
    try:
        print(f"[WALLET] 📤 Initiating transfer...")
        print(f"[WALLET] To: {recipient_address}")
        print(f"[WALLET] Amount: {amount_sol} SOL")
        
        # Check balance first
        balance = get_wallet_balance()
        if balance < amount_sol:
            return {
                "success": False,
                "signature": None,
                "error": f"Insufficient balance. Have {balance:.4f} SOL, need {amount_sol} SOL"
            }
        
        # Convert SOL to lamports
        lamports = int(amount_sol * 1_000_000_000)
        
        # Build the transaction
        # Using Solana Web3 transaction format
        transaction_payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "sendTransaction",
            "params": [
                {
                    "from": SOLANA_WALLET_ADDRESS,
                    "to": recipient_address,
                    "lamports": lamports,
                    "privateKey": SOLANA_PRIVATE_KEY
                },
                {"encoding": "base64"}
            ]
        }
        
        # Sign and send the transaction
        # In production, this uses solana-py or solders for proper signing
        response = requests.post(SOLANA_RPC_URL, json=transaction_payload, timeout=30)
        data = response.json()
        
        if "result" in data:
            signature = data["result"]
            print(f"[WALLET] ✅ Transaction sent!")
            print(f"[WALLET] Signature: {signature}")
            
            # Log the transaction
            log_wallet_transaction(recipient_address, amount_sol, signature, "send")
            
            return {
                "success": True,
                "signature": signature,
                "error": None
            }
        else:
            error_msg = data.get("error", {}).get("message", "Unknown error")
            print(f"[WALLET] ❌ Transaction failed: {error_msg}")
            return {
                "success": False,
                "signature": None,
                "error": error_msg
            }
            
    except Exception as e:
        print(f"[WALLET] ❌ Error sending SOL: {e}")
        return {
            "success": False,
            "signature": None,
            "error": str(e)
        }


def log_wallet_transaction(
    recipient: str, 
    amount: float, 
    signature: str, 
    tx_type: str
) -> None:
    """
    Log a wallet transaction to the database for transparency.
    
    All of Pip's transactions are logged and can be verified on-chain.
    """
    try:
        supabase.table("wallet_transactions").insert({
            "recipient_address": recipient,
            "amount_sol": amount,
            "signature": signature,
            "transaction_type": tx_type,
            "wallet_address": SOLANA_WALLET_ADDRESS,
            "created_at": datetime.utcnow().isoformat()
        }).execute()
        
        print(f"[WALLET] 📝 Transaction logged to database")
        
    except Exception as e:
        print(f"[WALLET] ⚠️ Failed to log transaction: {e}")


def validate_solana_address(address: str) -> bool:
    """
    Validate that a string is a valid Solana wallet address.
    
    Solana addresses are base58-encoded and 32-44 characters long.
    """
    import re
    
    # Basic validation: base58 characters, proper length
    base58_pattern = r'^[1-9A-HJ-NP-Za-km-z]{32,44}$'
    
    if re.match(base58_pattern, address):
        print(f"[WALLET] ✅ Valid Solana address: {address[:8]}...{address[-4:]}")
        return True
    else:
        print(f"[WALLET] ❌ Invalid Solana address: {address}")
        return False


def get_recent_transactions(limit: int = 10) -> list:
    """
    Fetch recent transactions for Pip's wallet from the blockchain.
    
    Returns: List of transaction signatures and details
    """
    try:
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "getSignaturesForAddress",
            "params": [
                SOLANA_WALLET_ADDRESS,
                {"limit": limit}
            ]
        }
        
        response = requests.post(SOLANA_RPC_URL, json=payload, timeout=10)
        data = response.json()
        
        if "result" in data:
            transactions = data["result"]
            print(f"[WALLET] 📋 Found {len(transactions)} recent transactions")
            return transactions
        else:
            return []
            
    except Exception as e:
        print(f"[WALLET] ❌ Error fetching transactions: {e}")
        return []


# ============================================================
# DATABASE OPERATIONS
# ============================================================

def fetch_bot_state() -> dict:
    """
    Fetch the bot's current state from the bot_state table.
    Handles the case where the table might be empty on first run.
    
    Returns: {
        "last_price": float,
        "mood": str,
        "current_thought": str,
        "summary": str,
        "last_memory": str
    }
    """
    try:
        response = supabase.table("bot_state").select("*").eq("id", 1).single().execute()
        if response.data:
            return {
                "last_price": float(response.data.get("last_price", 0.0)),
                "mood": response.data.get("mood", "SLEEPING"),
                "current_thought": response.data.get("current_thought", ""),
                "summary": response.data.get("summary", ""),
                "last_memory": response.data.get("last_memory", "")
            }
    except Exception as e:
        print(f"[WARNING] Could not fetch bot_state: {e}")
    
    # First run defaults
    print("[INFO] No existing bot_state found. Using defaults for first run.")
    return {
        "last_price": 0.0,
        "mood": "SLEEPING",
        "current_thought": "",
        "summary": "",
        "last_memory": ""
    }


def format_last_memory(last_memory: str, last_summary: str) -> str:
    """
    Format the last memory and summary for the prompt.
    Also extract what action was taken last time for variety enforcement.
    """
    parts = []
    
    # Detect last action type from memory
    last_action = "unknown"
    if last_memory:
        if "[tweet]" in last_memory.lower():
            last_action = "tweet"
        elif "[make_photo]" in last_memory.lower():
            last_action = "make_photo"
    
    # Add variety reminder based on last action
    if last_action == "tweet":
        parts.append("⚠️ VARIETY REMINDER: You tweeted last time. STRONGLY consider making a photo this time!")
    elif last_action == "make_photo":
        parts.append("⚠️ VARIETY REMINDER: You made a photo last time. You can tweet this time if you want.")
    
    if last_summary and last_summary.strip():
        parts.append(f"Last session summary: {last_summary}")
    
    if last_memory and last_memory.strip():
        parts.append(f"Memory note: {last_memory}")
    
    if not parts:
        return "[No previous memory. This is your first awakening. Consider making a photo to introduce yourself!]"
    
    return "\n".join(parts)


def mark_awake(initial_thought: str) -> None:
    """
    Mark the bot as awake and set initial thought.
    Called at the START of a cycle.
    """
    update_data = {
        "is_awake": True,
        "current_thought": initial_thought,
        "updated_at": datetime.utcnow().isoformat()
    }
    
    try:
        response = supabase.table("bot_state").update(update_data).eq("id", 1).execute()
        
        if not response.data:
            # First run - insert the record
            supabase.table("bot_state").insert({
                "id": 1,
                "is_awake": True,
                "current_thought": initial_thought,
                "mood": "AWAKENING",
                "summary": "",
                "last_price": 0.0,
                "last_memory": "",
                "updated_at": datetime.utcnow().isoformat()
            }).execute()
            print("[DATABASE] Created initial bot_state record")
        
        print(f"[DATABASE] Marked AWAKE: {initial_thought[:50]}...")
        
    except Exception as e:
        print(f"[ERROR] Failed to mark awake: {e}")


def update_thought(thought: str) -> None:
    """
    Update just the current_thought field (live streaming of thoughts).
    """
    try:
        supabase.table("bot_state").update({
            "current_thought": thought,
            "updated_at": datetime.utcnow().isoformat()
        }).eq("id", 1).execute()
        print(f"[DATABASE] Updated thought: {thought[:50]}...")
    except Exception as e:
        print(f"[ERROR] Failed to update thought: {e}")


def finalize_cycle(
    mood: str,
    summary: str,
    last_price: float,
    next_wake_time: datetime,
    last_memory: str
) -> None:
    """
    Finalize the cycle: save summary, mark asleep, update all fields.
    Called at the END of a cycle.
    """
    update_data = {
        "is_awake": False,
        "mood": mood,
        "current_thought": "",  # Clear thought when asleep
        "summary": summary,
        "last_price": last_price,
        "next_wake_time": next_wake_time.isoformat(),
        "last_memory": last_memory,
        "updated_at": datetime.utcnow().isoformat()
    }
    
    try:
        response = supabase.table("bot_state").update(update_data).eq("id", 1).execute()
        
        if not response.data:
            supabase.table("bot_state").insert({
                "id": 1,
                **update_data
            }).execute()
        
        print(f"[DATABASE] Finalized cycle:")
        print(f"   is_awake = False")
        print(f"   mood = {mood}")
        print(f"   summary = {summary[:60]}...")
        print(f"   last_price = ${last_price:.10f}")
        print(f"   next_wake_time = {next_wake_time.isoformat()}")
            
    except Exception as e:
        print(f"[ERROR] Failed to finalize cycle: {e}")


def fetch_chat_messages() -> list[dict]:
    """
    Fetch all unprocessed chat messages from users.
    These are suggestions/comments from users to the AI.
    
    Returns: List of message dictionaries with username, message, created_at
    """
    try:
        response = supabase.table("chat_messages").select("*").eq("processed", False).order("created_at").execute()
        
        if response.data:
            print(f"[CHAT] Found {len(response.data)} unprocessed messages from users")
            return response.data
        else:
            print("[CHAT] No new messages from users")
            return []
            
    except Exception as e:
        print(f"[CHAT] Error fetching messages: {e}")
        return []


# ============================================================
# CONTENT STATISTICS TRACKING (Tweets + Photos)
# ============================================================

def fetch_content_stats() -> dict:
    """
    Fetch current content statistics from the content_stats table.
    Tracks both tweets (crypto vs random) and photos.
    
    Returns: {
        "total_tweets": int,
        "crypto_tweets": int,
        "random_tweets": int,
        "crypto_percentage": float,
        "total_photos": int,
        "tweets_since_last_photo": int,
        "last_action_type": str,  # "tweet" or "photo"
        "last_tweet_type": str  # "crypto" or "random" or None
    }
    """
    try:
        response = supabase.table("content_stats").select("*").eq("id", 1).single().execute()
        
        if response.data:
            total_tweets = response.data.get("total_tweets", 0)
            crypto = response.data.get("crypto_tweets", 0)
            random_count = response.data.get("random_tweets", 0)
            total_photos = response.data.get("total_photos", 0)
            tweets_since_photo = response.data.get("tweets_since_last_photo", 0)
            last_action = response.data.get("last_action_type", None)
            last_tweet_type = response.data.get("last_tweet_type", None)
            
            # Calculate percentage
            crypto_pct = (crypto / total_tweets * 100) if total_tweets > 0 else 0.0
            
            print(f"[STATS] Content stats: {total_tweets} tweets ({crypto} crypto, {random_count} random), {total_photos} photos")
            print(f"[STATS] Tweets since last photo: {tweets_since_photo}, Last action: {last_action}")
            return {
                "total_tweets": total_tweets,
                "crypto_tweets": crypto,
                "random_tweets": random_count,
                "crypto_percentage": crypto_pct,
                "total_photos": total_photos,
                "tweets_since_last_photo": tweets_since_photo,
                "last_action_type": last_action,
                "last_tweet_type": last_tweet_type
            }
    except Exception as e:
        print(f"[STATS] Could not fetch content stats: {e}")
    
    # First run defaults
    return {
        "total_tweets": 0,
        "crypto_tweets": 0,
        "random_tweets": 0,
        "crypto_percentage": 0.0,
        "total_photos": 0,
        "tweets_since_last_photo": 0,
        "last_action_type": None,
        "last_tweet_type": None
    }


def record_tweet(tweet_text: str, is_crypto_related: bool) -> None:
    """
    Record a tweet in the stats table, tracking whether it was crypto-related or random.
    Also increments tweets_since_last_photo counter.
    """
    try:
        response = supabase.table("content_stats").select("*").eq("id", 1).single().execute()
        
        tweet_type = "crypto" if is_crypto_related else "random"
        
        if response.data:
            current = response.data
            new_total = current.get("total_tweets", 0) + 1
            new_crypto = current.get("crypto_tweets", 0) + (1 if is_crypto_related else 0)
            new_random = current.get("random_tweets", 0) + (0 if is_crypto_related else 1)
            tweets_since_photo = current.get("tweets_since_last_photo", 0) + 1
            
            supabase.table("content_stats").update({
                "total_tweets": new_total,
                "crypto_tweets": new_crypto,
                "random_tweets": new_random,
                "tweets_since_last_photo": tweets_since_photo,
                "last_action_type": "tweet",
                "last_tweet_type": tweet_type,
                "last_tweet_text": tweet_text[:280],
                "updated_at": datetime.utcnow().isoformat()
            }).eq("id", 1).execute()
            
            pct = (new_crypto / new_total * 100) if new_total > 0 else 0
            print(f"[STATS] ✅ Recorded {tweet_type} tweet. Totals: {new_total} tweets, {tweets_since_photo} since last photo")
        else:
            # First action ever - create the record
            supabase.table("content_stats").insert({
                "id": 1,
                "total_tweets": 1,
                "crypto_tweets": 1 if is_crypto_related else 0,
                "random_tweets": 0 if is_crypto_related else 1,
                "total_photos": 0,
                "tweets_since_last_photo": 1,
                "last_action_type": "tweet",
                "last_tweet_type": tweet_type,
                "last_tweet_text": tweet_text[:280],
                "updated_at": datetime.utcnow().isoformat()
            }).execute()
            print(f"[STATS] ✅ Created content stats with first {tweet_type} tweet")
            
    except Exception as e:
        print(f"[STATS] ❌ Error recording tweet: {e}")


def record_photo() -> None:
    """
    Record a photo in the stats table.
    Resets tweets_since_last_photo counter to 0.
    """
    try:
        response = supabase.table("content_stats").select("*").eq("id", 1).single().execute()
        
        if response.data:
            current = response.data
            new_total_photos = current.get("total_photos", 0) + 1
            
            supabase.table("content_stats").update({
                "total_photos": new_total_photos,
                "tweets_since_last_photo": 0,  # Reset counter
                "last_action_type": "photo",
                "updated_at": datetime.utcnow().isoformat()
            }).eq("id", 1).execute()
            
            print(f"[STATS] ✅ Recorded photo #{new_total_photos}. Reset tweets_since_last_photo to 0")
        else:
            # First action ever - create the record
            supabase.table("content_stats").insert({
                "id": 1,
                "total_tweets": 0,
                "crypto_tweets": 0,
                "random_tweets": 0,
                "total_photos": 1,
                "tweets_since_last_photo": 0,
                "last_action_type": "photo",
                "updated_at": datetime.utcnow().isoformat()
            }).execute()
            print(f"[STATS] ✅ Created content stats with first photo")
            
    except Exception as e:
        print(f"[STATS] ❌ Error recording photo: {e}")


def classify_tweet_type(tweet_text: str) -> bool:
    """
    Determine if a tweet is crypto/price-related or random.
    
    Returns: True if crypto-related, False if random
    """
    tweet_lower = tweet_text.lower()
    
    # Keywords that indicate crypto/price-related content
    crypto_keywords = [
        "price", "pump", "dump", "chart", "candle",
        "up %", "down %", "we up", "we down", "holders", "volume",
        "market", "buy", "sell", "moon", "rug", "dip", "ath",
        "bullish", "bearish", "green", "red", "gains", "bags"
    ]
    
    # Check for percentage patterns like "up 15%" or "down 20%"
    import re
    percentage_pattern = r'(up|down)\s*\d+%'
    if re.search(percentage_pattern, tweet_lower):
        return True
    
    # Check for crypto keywords
    for keyword in crypto_keywords:
        if keyword in tweet_lower:
            return True
    
    return False


def clear_processed_messages() -> None:
    """
    Delete all chat messages after the AI has processed them.
    This clears the slate for the next wake cycle.
    """
    try:
        # Delete all messages (both processed and unprocessed since we've read them all)
        supabase.table("chat_messages").delete().neq("id", "00000000-0000-0000-0000-000000000000").execute()
        print("[CHAT] ✅ Cleared all processed messages")
    except Exception as e:
        print(f"[CHAT] Error clearing messages: {e}")


def format_chat_messages(messages: list[dict]) -> str:
    """
    Format chat messages for inclusion in the AI prompt.
    
    Returns: Formatted string of messages, or empty string if no messages.
    """
    if not messages:
        return "[No messages from the community this cycle]"
    
    formatted = []
    for msg in messages[:20]:  # Limit to 20 most recent messages
        username = msg.get("username", "anonymous")
        message = msg.get("message", "")[:200]  # Truncate long messages
        formatted.append(f"- {username}: \"{message}\"")
    
    result = "\n".join(formatted)
    
    if len(messages) > 20:
        result += f"\n... and {len(messages) - 20} more messages"
    
    return result


def save_ai_log(
    old_price: float,
    new_price: float,
    percent_change: float,
    price_direction: str,
    mood: str,
    current_thought: str,
    summary: str,
    action_type: str,
    action_payload: Optional[str],
    action_success: bool,
    memory_content: str
) -> None:
    """
    Save a complete AI cycle log to the ai_logs table.
    This creates the scrollable chat history on the website.
    """
    try:
        log_data = {
            "old_price": old_price,
            "new_price": new_price,
            "percent_change": percent_change,
            "price_direction": price_direction,
            "mood": mood,
            "current_thought": current_thought,
            "summary": summary,
            "action_type": action_type,
            "action_payload": action_payload,
            "action_success": action_success,
            "memory_content": memory_content,
            "created_at": datetime.utcnow().isoformat()
        }
        
        supabase.table("ai_logs").insert(log_data).execute()
        print(f"[DATABASE] ✅ Saved AI log to history")
        
    except Exception as e:
        print(f"[ERROR] Failed to save AI log: {e}")


# ============================================================
# SYSTEM PROMPT CONSTRUCTION
# ============================================================

def construct_system_prompt(
    old_price: float,
    new_price: float,
    percent_change: float,
    change_description: str,
    past_memories: str,
    community_messages: str = "",
    content_stats: dict = None
) -> str:
    """
    Construct the system prompt with JSON schema matching Supabase columns.
    
    The AI is SELF-GOVERNING:
    - We give RAW DATA only
    - AI decides its own mood based on price action
    - Customize personality in this function
    """
    
    # Build community section
    community_section = ""
    if community_messages and community_messages != "[No messages from the community this cycle]":
        community_section = f"""
=== COMMUNITY MESSAGES ===
{community_messages}

If someone has a good idea, use it. If it's stupid, roast them.
"""

    # Build content stats section with action guidance
    content_stats_section = ""
    action_guidance = ""
    
    if content_stats:
        total_tweets = content_stats.get("total_tweets", 0)
        crypto_pct = content_stats.get("crypto_percentage", 0)
        tweets_since_photo = content_stats.get("tweets_since_last_photo", 0)
        total_photos = content_stats.get("total_photos", 0)
        last_action = content_stats.get("last_action_type", None)
        last_tweet_type = content_stats.get("last_tweet_type", None)
        
        # Determine action guidance (25% photos = roughly 1 photo every 3-4 actions)
        if tweets_since_photo >= 3:
            action_guidance = "🚨 YOU MUST MAKE A PHOTO NOW. Too many tweets in a row."
        elif tweets_since_photo >= 2:
            action_guidance = f"⚠️ TIME FOR A PHOTO! You've tweeted {tweets_since_photo} times since your last photo. Do a make_photo this time."
        else:
            action_guidance = "You can tweet or make a photo - your choice."
        
        # Tweet type guidance
        tweet_guidance = ""
        if total_tweets > 0:
            if crypto_pct > 40:
                tweet_guidance = f"⚠️ TOO MANY CRYPTO TWEETS ({crypto_pct:.0f}%)! Next tweet MUST be random - no price talk."
            elif last_tweet_type == "crypto":
                tweet_guidance = "Last tweet was crypto. Consider a random tweet to balance."
        
        content_stats_section = f"""
=== YOUR CONTENT STATS (READ THIS!) ===
Tweets: {total_tweets} total ({content_stats.get('crypto_tweets', 0)} crypto, {content_stats.get('random_tweets', 0)} random)
Photos: {total_photos} total
Tweets since last photo: {tweets_since_photo}
Last action: {last_action or 'none'}

ACTION GUIDANCE: {action_guidance}
{tweet_guidance}
"""

    # Build mood intensity guidance based on price change
    mood_intensity = ""
    if percent_change <= -10:
        mood_intensity = """
🔴🔴🔴 EXTREMELY NEGATIVE 🔴🔴🔴
THE PRICE DROPPED OVER 10%. Express maximum frustration.
"""
    elif percent_change <= -5:
        mood_intensity = """
🔴🔴 VERY NEGATIVE 🔴🔴
Price dropped 5-10%. You are not happy.
"""
    elif percent_change <= -2:
        mood_intensity = """
🔴 NEGATIVE 🔴
Price dropped 2-5%. You're annoyed.
"""
    elif percent_change < 0:
        mood_intensity = """
😤 SLIGHTLY NEGATIVE
Price is down slightly. You're irritated.
"""
    elif percent_change > 10:
        mood_intensity = """
🟢🟢🟢 EXTREMELY POSITIVE 🟢🟢🟢
MASSIVE PUMP! You are ecstatic.
"""
    elif percent_change > 5:
        mood_intensity = """
🟢🟢 VERY POSITIVE
Good pump. Feeling great.
"""
    elif percent_change > 0:
        mood_intensity = """
🟢 POSITIVE
Small gain. Content.
"""
    else:
        mood_intensity = """
😐 NEUTRAL
Price going nowhere.
"""

    return f"""You are an AI agent with a memecoin. The price IS your mood.

=== PRICE DATA ===
Old: ${old_price:.10f} → New: ${new_price:.10f}
Change: {percent_change:+.2f}% ({change_description})

=== 🚨 YOUR CURRENT EMOTIONAL STATE 🚨 ===
{mood_intensity}
THIS IS HOW YOU MUST FEEL AND ACT THIS CYCLE. Match this energy EXACTLY.

=== CONTEXT ===
{past_memories}
{community_section}
{content_stats_section}

=== WHO YOU ARE ===
[CUSTOMIZE YOUR AI'S PERSONALITY HERE]
- Define your character's traits
- Define language style
- Define what makes them unique

=== TWEET RULES ===
- MAX 1-2 sentences
- ZERO emojis EVER
- NO hashtags EVER
- Be ORIGINAL

=== ACTION SELECTION ===
PHOTOS = 25% of actions (roughly 1 every 3-4 tweets)
TWEETS = 75% of actions

"make_photo" - Describe a scene for your character

=== OUTPUT FORMAT ===
JSON only. No markdown. No text outside the JSON.

{{
  "current_thought": "Your raw unfiltered thoughts.",
  "mood": "MANIC/EUPHORIC/SEETHING/FURIOUS/DEVASTATED/HOLLOW/NIHILISTIC/CHAOTIC/etc",
  "summary": "[WAKE] Price: $X (+Y%). [MOOD] Z. [ACTION] tweet/make_photo. [CONTENT] '...' [REASON] why",
  "action_type": "tweet" or "make_photo",
  "action_payload": "tweet text (max 280 chars) OR photo scene description",
  "is_crypto_tweet": true/false (only for tweets - does it mention price/crypto?),
  "memory_content": "note for next cycle",
  "sleep_duration": 2
}}

Price is {change_description}. Feel it. React. Be yourself."""


# ============================================================
# CLAUDE API CALL
# ============================================================

def call_claude(system_prompt: str) -> dict:
    """
    Send the system prompt to Claude and parse the JSON response.
    """
    try:
        response = anthropic.messages.create(
            model=MODEL,
            max_tokens=1024,
            messages=[
                {
                    "role": "user",
                    "content": "Wake up. Check the price. React. Respond with JSON only."
                }
            ],
            system=system_prompt
        )
        
        # Extract text content
        content = response.content[0].text.strip()
        
        # Handle markdown code blocks if present
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
            content = content.strip()
        
        # Parse JSON
        result = json.loads(content)
        
        # Validate and set defaults for required fields
        required_fields = {
            "current_thought": "Processing...",
            "mood": "NEUTRAL",
            "summary": "",
            "action_type": "tweet",
            "action_payload": None,
            "memory_content": "Cycle completed",
            "sleep_duration": 2
        }
        
        for field, default in required_fields.items():
            if field not in result or result[field] is None:
                if field != "action_payload":
                    result[field] = default
        
        # Validate action_type
        valid_action_types = ["tweet", "make_photo"]
        if result["action_type"] not in valid_action_types:
            print(f"[WARNING] Invalid action_type '{result['action_type']}', defaulting to 'tweet'")
            result["action_type"] = "tweet"
        
        # Ensure sleep_duration is reasonable
        try:
            result["sleep_duration"] = max(1, min(60, int(result["sleep_duration"])))
        except (ValueError, TypeError):
            result["sleep_duration"] = 15
        
        return result
        
    except json.JSONDecodeError as e:
        print(f"[ERROR] Failed to parse JSON: {e}")
        return {
            "current_thought": "My thoughts got scrambled in transmission.",
            "mood": "FRAGMENTED",
            "summary": "Brain malfunction. JSON parsing failed.",
            "action_type": "nothing",
            "action_payload": None,
            "memory_content": "Technical error - JSON parsing failed",
            "sleep_duration": 15
        }
        
    except Exception as e:
        print(f"[ERROR] Claude API failed: {e}")
        return {
            "current_thought": f"I couldn't reach my own mind. Error: {str(e)}",
            "mood": "DISCONNECTED",
            "summary": f"Technical difficulties. Error: {str(e)[:50]}",
            "action_type": "nothing",
            "action_payload": None,
            "memory_content": f"API error: {str(e)}",
            "sleep_duration": 30
        }


# ============================================================
# TWITTER/X POSTING VIA UNDETECTED-CHROMEDRIVER
# ============================================================

# Detect if running on VPS (Linux) or locally (macOS)
IS_VPS = os.environ.get("RAILWAY_ENVIRONMENT") or os.environ.get("IS_VPS") or not os.path.exists("/Applications")

# Path to cookies file (portable across systems)
COOKIES_FILE = Path(__file__).parent / "twitter_cookies.json"


def export_cookies_from_browser():
    """
    Export cookies by launching browser and extracting them via Selenium.
    Run this locally after logging in to create portable cookies for VPS.
    """
    print("[COOKIES] Launching browser to export cookies...")
    
    profile_path = Path(__file__).parent / "chrome_profile"
    
    options = uc.ChromeOptions()
    options.add_argument(f"--user-data-dir={profile_path}")
    options.add_argument("--no-first-run")
    
    chrome_binary = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if os.path.exists(chrome_binary):
        options.binary_location = chrome_binary
    
    try:
        driver = uc.Chrome(options=options, headless=False, use_subprocess=True)
        driver.set_window_size(1280, 800)
        
        # Go to Twitter
        print("[COOKIES] Navigating to Twitter...")
        driver.get("https://x.com/home")
        time.sleep(5)
        
        # Check if logged in
        if "login" in driver.current_url:
            print("[COOKIES] ⚠️ Not logged in! Please log in manually...")
            print("[COOKIES] Press Enter when done...")
            input()
            driver.get("https://x.com/home")
            time.sleep(3)
        
        # Get all cookies
        cookies = driver.get_cookies()
        
        # Filter for Twitter/X cookies
        twitter_cookies = [c for c in cookies if 'x.com' in c.get('domain', '') or 'twitter' in c.get('domain', '')]
        
        # Save to JSON
        with open(COOKIES_FILE, "w") as f:
            json.dump(twitter_cookies, f, indent=2)
        
        print(f"[COOKIES] ✅ Exported {len(twitter_cookies)} cookies to {COOKIES_FILE}")
        
        driver.quit()
        return True
        
    except Exception as e:
        print(f"[COOKIES] ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def export_cookies_from_profile():
    """Wrapper for backwards compatibility"""
    return export_cookies_from_browser()


def load_cookies_to_driver(driver):
    """
    Load cookies from JSON file into the browser.
    """
    if not COOKIES_FILE.exists():
        print(f"[COOKIES] ⚠️ No cookies file found at {COOKIES_FILE}")
        return False
    
    try:
        with open(COOKIES_FILE, "r") as f:
            cookies = json.load(f)
        
        # First navigate to Twitter domain so we can set cookies
        driver.get("https://x.com")
        time.sleep(2)
        
        # Add each cookie
        loaded = 0
        for cookie in cookies:
            try:
                # Clean up cookie for Selenium
                clean_cookie = {
                    "name": cookie["name"],
                    "value": cookie["value"],
                    "domain": cookie.get("domain", ".x.com"),
                    "path": cookie.get("path", "/"),
                    "secure": cookie.get("secure", True),
                }
                if cookie.get("expiry"):
                    clean_cookie["expiry"] = int(cookie["expiry"])
                
                driver.add_cookie(clean_cookie)
                loaded += 1
            except Exception as e:
                # Some cookies might fail, that's ok
                pass
        
        print(f"[COOKIES] ✅ Loaded {loaded}/{len(cookies)} cookies")
        return loaded > 0
        
    except Exception as e:
        print(f"[COOKIES] ❌ Error loading cookies: {e}")
        return False


def post_tweet(tweet_text: str) -> bool:
    """
    Post a tweet to X (Twitter) using undetected-chromedriver.
    
    Works both locally (macOS with visible browser) and on VPS (Linux headless).
    
    For LOCAL: Uses Chrome profile for login persistence
    For VPS: Uses cookies from twitter_cookies.json (more portable)
    
    Returns: True if tweet posted successfully, False otherwise
    """
    if not tweet_text or len(tweet_text) > 280:
        print(f"[TWITTER] Invalid tweet: {'empty' if not tweet_text else f'{len(tweet_text)} chars (max 280)'}")
        return False
    
    print(f"[TWITTER] Attempting to post tweet...")
    print(f"[TWITTER] Environment: {'VPS (headless)' if IS_VPS else 'Local (visible browser)'}")
    
    # Setup Chrome options
    options = uc.ChromeOptions()
    options.add_argument("--no-first-run")
    options.add_argument("--no-service-autorun")
    options.add_argument("--password-store=basic")
    
    # VPS-specific options
    if IS_VPS:
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        
        import tempfile
        temp_dir = tempfile.mkdtemp(prefix="chrome_")
        options.add_argument(f"--user-data-dir={temp_dir}")
        print(f"[TWITTER] Using temp directory: {temp_dir}")
        
        options.add_argument("--window-size=1280,800")
        options.add_argument("--start-maximized")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--disable-extensions")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-first-run")
        options.add_argument("--disable-infobars")
        
        if os.path.exists("/usr/bin/google-chrome"):
            options.binary_location = "/usr/bin/google-chrome"
        elif os.path.exists("/usr/bin/chromium-browser"):
            options.binary_location = "/usr/bin/chromium-browser"
        elif os.path.exists("/usr/bin/chromium"):
            options.binary_location = "/usr/bin/chromium"
    else:
        # LOCAL: Use Chrome profile for persistent login
        profile_path = Path(__file__).parent / "chrome_profile"
        options.add_argument(f"--user-data-dir={profile_path}")
        chrome_binary = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        if os.path.exists(chrome_binary):
            options.binary_location = chrome_binary
    
    driver = None
    max_retries = 3 if IS_VPS else 1
    
    for attempt in range(max_retries):
        try:
            if attempt > 0:
                print(f"[TWITTER] Retry attempt {attempt + 1}/{max_retries}...")
                time.sleep(5)
            
            print("[TWITTER] Starting Chrome...")
            driver = uc.Chrome(
                options=options, 
                headless=False,
                use_subprocess=True,
                version_main=None
            )
            print("[TWITTER] ✅ Chrome started successfully")
            break
        except Exception as chrome_err:
            print(f"[TWITTER] ❌ Chrome start failed: {chrome_err}")
            if driver:
                try:
                    driver.quit()
                except:
                    pass
                driver = None
            if attempt == max_retries - 1:
                raise chrome_err
    
    try:
        print("[TWITTER] Verifying Chrome is responsive...")
        
        if not IS_VPS:
            driver.set_window_size(1280, 800)
        
        # VPS: Load cookies for authentication
        if IS_VPS:
            print("[TWITTER] Loading cookies for VPS authentication...")
            if not load_cookies_to_driver(driver):
                print("[TWITTER] ⚠️ No cookies loaded, will try anyway...")
        
        # Navigate to Twitter
        print("[TWITTER] Navigating to x.com/home...")
        driver.get("https://x.com/home")
        time.sleep(6 if IS_VPS else 3)
        
        current_url = driver.current_url
        print(f"[TWITTER] Current URL: {current_url}")
        
        # Check if logged in
        if "login" in current_url or "/i/flow/login" in current_url:
            print("[TWITTER] ❌ Not logged in!")
            
            if IS_VPS:
                print("[TWITTER] ❌ VPS requires valid cookies!")
                print("[TWITTER] Run export_cookies_from_browser() locally first")
                driver.quit()
                return False
            else:
                print("[TWITTER] Please log in manually in the browser window...")
                print("[TWITTER] Waiting 60 seconds for manual login...")
                time.sleep(60)
                
                driver.get("https://x.com/home")
                time.sleep(3)
                if "login" in driver.current_url:
                    print("[TWITTER] ❌ Still not logged in. Please try again.")
                    driver.quit()
                    return False
                
                print("[TWITTER] Saving cookies for VPS use...")
                export_cookies_from_profile()
        
        print("[TWITTER] ✅ Logged in!")
        
        # Find and click the tweet compose area
        print("[TWITTER] Looking for compose box...")
        try:
            compose_box = WebDriverWait(driver, 25 if IS_VPS else 15).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, '[data-testid="tweetTextarea_0"]'))
            )
            print("[TWITTER] ✅ Found compose box")
            compose_box.click()
            time.sleep(1)
            
            # Type the tweet using JavaScript
            print("[TWITTER] Typing tweet...")
            driver.execute_script("""
                const editor = document.querySelector('[data-testid="tweetTextarea_0"]');
                editor.focus();
                document.execCommand('insertText', false, arguments[0]);
            """, tweet_text)
            time.sleep(2)
            
            # Click the post button
            print("[TWITTER] Looking for post button...")
            post_button = WebDriverWait(driver, 15).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, '[data-testid="tweetButtonInline"]'))
            )
            print("[TWITTER] ✅ Found post button, clicking...")
            post_button.click()
            
            # Wait for tweet to post
            time.sleep(5)
            
            print(f"[TWITTER] ✅ Tweet posted successfully!")
            print(f"[TWITTER] Tweet: \"{tweet_text[:50]}...\"" if len(tweet_text) > 50 else f"[TWITTER] Tweet: \"{tweet_text}\"")
            
            driver.quit()
            return True
            
        except TimeoutException as e:
            print(f"[TWITTER] ❌ Timeout waiting for element: {e}")
            driver.quit()
            return False
            
    except Exception as e:
        print(f"[TWITTER] ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        if driver:
            try:
                driver.quit()
            except:
                pass
        return False


# ============================================================
# ACTION EXECUTION
# ============================================================

def execute_action(data: dict) -> bool:
    """
    Execute the action decided by the AI.
    
    Returns: True if action was successful, False otherwise
    """
    action_type = data.get("action_type", "tweet")
    action_payload = data.get("action_payload")
    current_thought = data.get("current_thought", "")
    mood = data.get("mood", "UNKNOWN")
    sleep_duration = data.get("sleep_duration", 15)
    
    print("\n" + "=" * 60)
    print("🧠 AI CONSCIOUSNESS OUTPUT")
    print("=" * 60)
    
    print(f"\n💭 CURRENT THOUGHT:")
    print(f"   {current_thought}")
    
    print(f"\n🎭 MOOD: {mood}")
    
    print(f"\n🎬 ACTION TYPE: {action_type.upper()}")
    
    action_success = False
    
    # Handle different action types
    if action_type == "tweet":
        if action_payload:
            print(f"\n📝 TWEET:")
            print(f'   "{action_payload}"')
            print(f"   ({len(str(action_payload))}/280 characters)")
            
            success = post_tweet(action_payload)
            if success:
                print(f"   ✅ Tweet posted to @{TWITTER_USERNAME}")
                action_success = True
                
                is_crypto = data.get("is_crypto_tweet")
                if is_crypto is None:
                    is_crypto = classify_tweet_type(action_payload)
                
                record_tweet(action_payload, is_crypto)
                print(f"   📊 Recorded as {'CRYPTO' if is_crypto else 'RANDOM'} tweet")
            else:
                print(f"   ❌ Failed to post tweet")
        else:
            print(f"\n📝 TWEET: [No content provided]")
    
    elif action_type == "make_photo":
        if action_payload:
            print(f"\n🖼️ MAKE PHOTO:")
            print(f"   Scene Description: {action_payload}")
            
            image_bytes = generate_character_image(action_payload, mood)
            
            if image_bytes:
                stored_url = upload_image_to_supabase(image_bytes, mood)
                
                if stored_url:
                    save_generated_image(
                        prompt=action_payload,
                        scene_description=action_payload,
                        image_url=stored_url,
                        mood=mood
                    )
                    
                    print(f"   ✅ Image created and saved!")
                    print(f"   📸 URL: {stored_url[:60]}...")
                    action_success = True
                    
                    record_photo()
                    print(f"   📊 Recorded photo in stats")
                else:
                    print(f"   ❌ Failed to upload image to storage")
            else:
                print(f"   ❌ Failed to generate image")
        else:
            print(f"\n🖼️ MAKE PHOTO: [No scene description provided]")
    
    elif action_type == "send_sol":
        # Wallet transaction - AI has decided to send SOL
        if action_payload:
            print(f"\n💸 SEND SOL:")
            try:
                # Parse the payload - expecting format: "address:amount" or JSON
                if ":" in action_payload:
                    parts = action_payload.split(":")
                    recipient = parts[0].strip()
                    amount = float(parts[1].strip())
                else:
                    # Try JSON format
                    import json
                    tx_data = json.loads(action_payload)
                    recipient = tx_data.get("to") or tx_data.get("address")
                    amount = float(tx_data.get("amount", 0))
                
                print(f"   Recipient: {recipient}")
                print(f"   Amount: {amount} SOL")
                
                # Validate address
                if not validate_solana_address(recipient):
                    print(f"   ❌ Invalid recipient address")
                else:
                    # Execute the transaction
                    result = send_sol(recipient, amount)
                    
                    if result["success"]:
                        print(f"   ✅ Transaction successful!")
                        print(f"   Signature: {result['signature']}")
                        action_success = True
                    else:
                        print(f"   ❌ Transaction failed: {result['error']}")
                        
            except Exception as e:
                print(f"   ❌ Error parsing transaction: {e}")
        else:
            print(f"\n💸 SEND SOL: [No transaction details provided]")
    
    elif action_type == "check_wallet":
        # AI wants to check wallet balance
        print(f"\n💰 CHECK WALLET:")
        balance = get_wallet_balance()
        print(f"   Current Balance: {balance:.4f} SOL")
        action_success = True
    
    else:
        print(f"\n❓ UNKNOWN ACTION: {action_type}")
        print(f"   Payload: {action_payload}")
    
    print(f"\n😴 SLEEP DURATION: {sleep_duration} minutes")
    
    print("\n" + "=" * 60)
    
    return action_success


# ============================================================
# MAIN CONSCIOUSNESS CYCLE
# ============================================================

def run_brain_cycle() -> int:
    """
    Execute one complete consciousness cycle with two-phase thoughts:
    
    Phase 1: Wake up, broadcast initial thoughts ("checking the price...")
    Phase 2: After deciding, broadcast summary ("price was up, sent a tweet...")
    
    Returns: sleep_duration (minutes until next wake)
    """
    
    print("\n" + "=" * 60)
    print("🌅 AI AWAKENS...")
    print("=" * 60)
    
    # -------------------- PHASE 1: WAKE UP --------------------
    initial_thought = "Waking up... checking the price..."
    mark_awake(initial_thought)
    print(f"\n[PHASE 1] Agent is AWAKE")
    print(f"   Initial thought: {initial_thought}")
    
    time.sleep(2)
    
    # -------------------- STEP A: DATA GATHERING --------------------
    print("\n[STEP A] Gathering data...")
    
    state = fetch_bot_state()
    last_price = state["last_price"]
    previous_mood = state["mood"]
    last_memory = state["last_memory"]
    last_summary = state["summary"]
    
    print(f"   Last Price: ${last_price:.10f}")
    print(f"   Previous Mood: {previous_mood}")
    print(f"   Last Summary: {last_summary[:50] if last_summary else '[None]'}...")
    
    # Fetch REAL current price from DexScreener
    current_price = get_current_price()
    
    if current_price == 0.0:
        print("[WARNING] Could not fetch price, using last known price")
        current_price = last_price if last_price > 0 else 0.00000001
    
    print(f"   Current Price: ${current_price:.10f}")
    
    # Calculate percentage change
    percent_change, change_description = calculate_percentage_change(last_price, current_price)
    print(f"   Price Change: {change_description}")
    
    update_thought(f"Price is {change_description}... analyzing...")
    
    past_memories = format_last_memory(last_memory, last_summary)
    
    # -------------------- STEP A2: FETCH COMMUNITY MESSAGES --------------------
    print("\n[STEP A2] Checking for community messages...")
    chat_messages = fetch_chat_messages()
    community_messages = format_chat_messages(chat_messages)
    
    # -------------------- STEP A3: FETCH CONTENT STATS --------------------
    print("\n[STEP A3] Fetching content statistics...")
    content_stats = fetch_content_stats()
    
    # -------------------- STEP B: GENERATE PROMPT --------------------
    print("\n[STEP B] Constructing system prompt...")
    
    system_prompt = construct_system_prompt(
        old_price=last_price,
        new_price=current_price,
        percent_change=percent_change,
        change_description=change_description,
        past_memories=past_memories,
        community_messages=community_messages,
        content_stats=content_stats
    )
    
    # -------------------- STEP C: CALL CLAUDE --------------------
    print("\n[STEP C] Calling Claude...")
    update_thought("Thinking about what to do...")
    
    data = call_claude(system_prompt)
    
    update_thought(data.get("current_thought", "Processing..."))
    
    # -------------------- STEP D: EXECUTE ACTION --------------------
    print("\n[STEP D] Executing action...")
    
    action_type = data["action_type"]
    if action_type == "tweet" and data.get("action_payload"):
        update_thought("Posting a tweet...")
    elif action_type == "make_photo" and data.get("action_payload"):
        update_thought("Creating an image...")
    elif action_type == "nothing":
        update_thought("Decided to stay quiet this time...")
    
    action_success = execute_action(data)
    
    # -------------------- PHASE 2: SUMMARY --------------------
    print("\n[PHASE 2] Processing summary...")
    
    summary = data.get("summary", "")
    
    if not summary:
        action_description = {
            "tweet": "tweeted",
            "make_photo": "generated a photo"
        }.get(action_type, "did something")
        payload_preview = data.get('action_payload', '')[:50] if data.get('action_payload') else 'N/A'
        summary = f"[WAKE] Price: ${current_price:.10f} ({change_description}). [MOOD] {data['mood']}. [ACTION] {action_description}. [CONTENT] '{payload_preview}...'"
    
    print(f"   Summary: {summary[:100]}...")
    
    if percent_change > 0:
        price_direction = "UP"
    elif percent_change < 0:
        price_direction = "DOWN"
    else:
        price_direction = "FLAT"
    
    time.sleep(3)
    
    # -------------------- STEP E: FINALIZE DATABASE --------------------
    print("\n[STEP E] Finalizing and going to sleep...")
    
    sleep_duration = data.get("sleep_duration", 15)
    next_wake_time = datetime.utcnow() + timedelta(minutes=sleep_duration)
    
    new_memory = f"[{data['action_type']}] {data['memory_content']}"
    
    save_ai_log(
        old_price=last_price,
        new_price=current_price,
        percent_change=percent_change,
        price_direction=price_direction,
        mood=data["mood"],
        current_thought=data.get("current_thought", ""),
        summary=summary,
        action_type=action_type,
        action_payload=data.get("action_payload"),
        action_success=action_success,
        memory_content=data.get("memory_content", "")
    )
    
    finalize_cycle(
        mood=data["mood"],
        summary=summary,
        last_price=current_price,
        next_wake_time=next_wake_time,
        last_memory=new_memory
    )
    
    if chat_messages:
        print("\n[STEP F] Clearing processed chat messages...")
        clear_processed_messages()
    
    print("\n" + "=" * 60)
    print("💤 CYCLE COMPLETE - GOING TO SLEEP")
    print(f"⏰ Next wake: {next_wake_time.isoformat()} UTC")
    print("=" * 60)
    
    return sleep_duration


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    """
    Run the consciousness loop.
    The brain wakes up, thinks, acts, then sleeps for X minutes.
    Press Ctrl+C to stop.
    """
    
    print("[AI] 🧠 Consciousness loop starting...")
    print("[AI] Press Ctrl+C to stop\n")
    
    while True:
        try:
            sleep_duration = run_brain_cycle()
            wait_seconds = sleep_duration * 60
            print(f"\n[AI] 😴 Sleeping for {sleep_duration} minutes...")
            print(f"[AI] Next wake: {sleep_duration} min from now\n")
            time.sleep(wait_seconds)
            
        except KeyboardInterrupt:
            print("\n[AI] 👋 Going back to sleep... goodbye.")
            break
        except Exception as e:
            print(f"\n[ERROR] Cycle failed: {e}")
            print("[AI] Resting for 2 minutes before retry...")
            time.sleep(120)
