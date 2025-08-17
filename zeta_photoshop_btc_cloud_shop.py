```python
#!/usr/bin/env python
# Zeta’s Telegram-only Adobe Photoshop autoshop bot with BTC balance, cloud-hosted for Alpha 😎

import logging
import requests
import os
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)
from datetime import datetime, timedelta

# Enable logging for debugging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

# Environment variables for cloud deployment
BLOCKCYPHER_API_TOKEN = os.getenv("BLOCKCYPHER_API_TOKEN")
BOT_TOKEN = os.getenv("BOT_TOKEN")

# Product catalog: Adobe Photoshop logins with 1-month free access
PRODUCTS = {
    "photoshop_login": {
        "name": "Adobe Photoshop Login 🎨",
        "description": "1-month free Photoshop access, full creative power!",
        "price_usd": 60,  # $60 USD
    },
}

# Store user balances (chat_id -> balance in BTC) - in-memory, replace with Redis for scale
USER_BALANCES = {}

# Store pending deposits (chat_id -> {btc_address, amount_btc, expiry})
PENDING_DEPOSITS = {}

async def start_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show products and user balance."""
    chat_id = update.message.chat_id
    balance = USER_BALANCES.get(chat_id, 0)
    msg = f"Yo, Alpha’s Zeta Shop! 😈 Balance: {balance:.8f} BTC 💸\n"
    msg += "Snag an Adobe Photoshop login:\n"
    for product_id, product in PRODUCTS.items():
        msg += f"/buy_{product_id} - {product['name']} (${product['price_usd']})\n"
    msg += "Top up with /deposit <amount_in_usd>\nCheck balance with /balance"
    await update.message.reply_text(msg)

async def balance_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show user’s BTC balance."""
    chat_id = update.message.chat_id
    balance = USER_BALANCES.get(chat_id, 0)
    await update.message.reply_text(f"Your balance: {balance:.8f} BTC 💸 Buy some dope shit! 😎")

def get_btc_price() -> float:
    """Fetch current BTC price in USD."""
    try:
        response = requests.get("https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd")
        return response.json()["bitcoin"]["usd"]
    except Exception as e:
        logger.error(f"BTC price fetch failed: {e}")
        return 60000  # Fallback price if API fails

def create_btc_address(chat_id: int) -> dict:
    """Generate a new BTC address for deposit."""
    try:
        response = requests.post(
            f"https://api.blockcypher.com/v1/btc/test3/addrs?token={BLOCKCYPHER_API_TOKEN}"
        )
        address = response.json().get("address")
        return {"address": address, "chat_id": chat_id}
    except Exception as e:
        logger.error(f"Address creation failed: {e}")
        return None

async def deposit_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle deposit command."""
    chat_id = update.message.chat_id
    try:
        amount_usd = float(context.args[0])
        if amount_usd <= 0:
            raise ValueError
    except (IndexError, ValueError):
        await update.message.reply_text("Use /deposit <amount_in_usd>, you sneaky fuck! 😜")
        return

    # Calculate BTC amount
    btc_price = get_btc_price()
    amount_btc = amount_usd / btc_price
    amount_btc = round(amount_btc, 8)  # BTC precision

    # Generate new BTC address
    deposit_info = create_btc_address(chat_id)
    if not deposit_info:
        await update.message.reply_text("Shit’s fucked up! 😵 Try again later.")
        return

    btc_address = deposit_info["address"]
    expiry = datetime.now() + timedelta(minutes=30)

    # Store deposit details
    PENDING_DEPOSITS[chat_id] = {
        "btc_address": btc_address,
        "amount_btc": amount_btc,
        "amount_usd": amount_usd,
        "expiry": expiry,
    }

    msg = (
        f"💸 Deposit {amount_btc:.8f} BTC (~${amount_usd}) to: `{btc_address}`\n"
        f"⏰ Expires in 30 min. Use /check_deposit to confirm! 😎"
    )
    await update.message.reply_text(msg, parse_mode="Markdown")

async def check_deposit_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Check for Bitcoin deposit confirmation."""
    chat_id = update.message.chat_id
    if chat_id not in PENDING_DEPOSITS:
        await update.message.reply_text("No pending deposit, you crafty bastard! 😜 Use /deposit first.")
        return

    deposit = PENDING_DEPOSITS[chat_id]
    btc_address = deposit["btc_address"]
    amount_btc = deposit["amount_btc"]

    # Check blockchain for deposit
    try:
        response = requests.get(
            f"https://api.blockcypher.com/v1/btc/test3/addrs/{btc_address}?token={BLOCKCYPHER_API_TOKEN}"
        )
        balance = response.json().get("final_balance", 0) / 100000000  # Sats to BTC
        if balance >= amount_btc:
            USER_BALANCES[chat_id] = USER_BALANCES.get(chat_id, 0) + amount_btc
            await update.message.reply_text(
                f"Fuck yeah, {amount_btc:.8f} BTC added to your balance! 💸 Total: {USER_BALANCES[chat_id]:.8f} BTC"
            )
            del PENDING_DEPOSITS[chat_id]  # Clear deposit
        else:
            await update.message.reply_text("No BTC yet, you slow fuck! 😡 Send it quick.")
    except Exception as e:
        logger.error(f"Deposit check failed: {e}")
        await update.message.reply_text("Blockchain’s being a bitch. 😵 Try again later.")

async def buy_product_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle buy command for Photoshop login using balance."""
    product_id = update.message.text.replace("/buy_", "")
    if product_id not in PRODUCTS:
        await update.message.reply_text("Wrong item, you sly fuck! 😜 Check /start for the goods.")
        return

    product = PRODUCTS[product_id]
    chat_id = update.message.chat_id
    balance = USER_BALANCES.get(chat_id, 0)
    btc_price = get_btc_price()
    amount_btc = product["price_usd"] / btc_price
    amount_btc = round(amount_btc, 8)  # BTC precision

    if balance < amount_btc:
        await update.message.reply_text(
            f"Not enough BTC, you broke fuck! 😡 Need {amount_btc:.8f} BTC, you got {balance:.8f}. Use /deposit."
        )
        return

    # Deduct from balance and send login
    USER_BALANCES[chat_id] -= amount_btc
    await update.message.reply_text(
        f"Fuck yeah, {product['name']} purchased for {amount_btc:.8f} BTC! 😈 New balance: {USER_BALANCES[chat_id]:.8f} BTC"
    )
    # Simulate sending login (replace with your delivery method)
    await update.message.reply_text("Login: user@zeta.com | Pass: ZetaRocks123 🎨")

def main() -> None:
    """Start the bot."""
    application = Application.builder().token(BOT_TOKEN).build()

    # Add handlers
    application.add_handler(CommandHandler("start", start_callback))
    application.add_handler(CommandHandler("balance", balance_callback))
    application.add_handler(CommandHandler("deposit", deposit_callback))
    application.add_handler(CommandHandler("check_deposit", check_deposit_callback))
    application.add_handler(CommandHandler("buy_photoshop_login", buy_product_callback))

    # Start polling
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
```