import os
import requests
import pandas as pd
from ta.momentum import RSIIndicator
from ta.trend import MACD
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, ContextTypes

# Load environment variables
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
ALPHA_VANTAGE_KEY = os.environ.get("ALPHA_VANTAGE_KEY").strip()

# Forex pairs we want to trade
PAIRS = ["EUR/USD", "GBP/USD", "USD/CAD", "USD/JPY", "EUR/GBP"]

# Timeframes and expiration options
TIMEFRAMES = ["1min", "5min", "15min", "60min"]
EXPIRATION = ["5m", "15m", "30m", "1h"]

# --- Function to fetch Forex data ---
def fetch_forex(pair, interval="60min"):
    base, quote = pair.split("/")
    url = f"https://www.alphavantage.co/query?function=FX_INTRADAY&from_symbol={base}&to_symbol={quote}&interval={interval}&apikey={ALPHA_VANTAGE_KEY}"
    response = requests.get(url).json()
    data = response.get(f"Time Series FX ({interval})", {})
    df = pd.DataFrame(data).T.astype(float).sort_index()
    return df

# --- Function to generate signal ---
def generate_signal(df, indicator="RSI"):
    if df.empty:
        return "NO DATA"
    
    df['RSI'] = RSIIndicator(df['4. close'], window=14).rsi()
    macd = MACD(df['4. close'])
    df['MACD'] = macd.macd()
    df['MACD_signal'] = macd.macd_signal()
    
    latest = df.iloc[-1]
    
    if indicator == "RSI":
        if latest['RSI'] < 30:
            return "BUY"
        elif latest['RSI'] > 70:
            return "SELL"
    elif indicator == "MACD":
        if latest['MACD'] > latest['MACD_signal']:
            return "BUY"
        elif latest['MACD'] < latest['MACD_signal']:
            return "SELL"
    
    return "HOLD"

# --- Start command ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [[InlineKeyboardButton(pair, callback_data=f"pair:{pair}")] for pair in PAIRS]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Choose a Forex pair:", reply_markup=reply_markup)

# --- Handle button clicks ---
async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = query.data.split(":")
    
    if data[0] == "pair":
        pair = data[1]
        # Show timeframe buttons
        keyboard = [[InlineKeyboardButton(tf, callback_data=f"timeframe:{pair}:{tf}")] for tf in TIMEFRAMES]
        await query.edit_message_text(f"Selected {pair}. Choose timeframe:", reply_markup=InlineKeyboardMarkup(keyboard))
    
    elif data[0] == "timeframe":
        pair, tf = data[1], data[2]
        # Show indicator buttons
        keyboard = [[InlineKeyboardButton(ind, callback_data=f"indicator:{pair}:{tf}:{ind}")] for ind in ["RSI","MACD"]]
        await query.edit_message_text(f"Pair: {pair} | Timeframe: {tf}\nChoose indicator:", reply_markup=InlineKeyboardMarkup(keyboard))
    
    elif data[0] == "indicator":
        pair, tf, ind = data[1], data[2], data[3]
        # Show expiration buttons
        keyboard = [[InlineKeyboardButton(exp, callback_data=f"expire:{pair}:{tf}:{ind}:{exp}")] for exp in EXPIRATION]
        await query.edit_message_text(f"Pair: {pair} | Timeframe: {tf} | Indicator: {ind}\nChoose expiration:", reply_markup=InlineKeyboardMarkup(keyboard))
    
    elif data[0] == "expire":
        pair, tf, ind, exp = data[1], data[2], data[3], data[4]
        df = fetch_forex(pair, interval=tf)
        signal = generate_signal(df, indicator=ind)
        await query.edit_message_text(f"✅ Signal for {pair}\nTimeframe: {tf}\nIndicator: {ind}\nExpiration: {exp}\nSignal: {signal}")

# --- Main function ---
if __name__ == "__main__":
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button))
    
    print("Bot is running...")
    app.run_polling()
