import os, requests, json, time, threading
from flask import Flask
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

TOKEN = os.environ.get("TOKEN")
FILE = "trades.json"
app_flask = Flask(__name__)

@app_flask.route('/')
def home():
    return "FRIDAY is ONLINE!"

def get_candles():
    url = "https://query1.finance.yahoo.com/v8/finance/chart/XAUUSD=X?interval=15m&range=5d"
    headers = {"User-Agent": "Mozilla/5.0"}
    r = requests.get(url, headers=headers, timeout=15).json()
    q = r['chart']['result'][0]['indicators']['quote'][0]
    closes = [x for x in q['close'] if x]
    highs = [x for x in q['high'] if x]
    lows = [x for x in q['low'] if x]
    return closes, highs, lows

def ema(prices, period):
    k = 2/(period+1)
    e = prices[0]
    for p in prices[1:]:
        e = p*k + e*(1-k)
    return e

def rsi(prices, period=14):
    gains, losses = [], []
    for i in range(1, len(prices)):
        d = prices[i]-prices[i-1]
        gains.append(max(d,0)); losses.append(max(-d,0))
    avg_gain = sum(gains[-period:])/period
    avg_loss = sum(losses[-period:])/period
    if avg_loss == 0: return 100
    rs = avg_gain/avg_loss
    return 100 - (100/(1+rs))

def atr(highs, lows, closes, period=14):
    trs = []
    for i in range(1, len(closes)):
        trs.append(max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1])))
    return sum(trs[-period:])/period

def analyze():
    closes, highs, lows = get_candles()
    price = closes[-1]
    e20, e50 = ema(closes,20), ema(closes,50)
    r = rsi(closes); a = atr(highs,lows,closes)
    trend = "UP" if e20 > e50 else "DOWN"
    if trend=="UP" and r < 70:
        bias="BUY"; sl=price-1.5*a; tp=price+2.5*a
    elif trend=="DOWN" and r > 30:
        bias="SELL"; sl=price+1.5*a; tp=price-2.5*a
    else:
        bias="WAIT"; sl=tp=price
    return price, trend, r, a, bias, sl, tp

def save_trade(t):
    trades=[]
    if os.path.exists(FILE):
        try: trades=json.load(open(FILE))
        except: trades=[]
    trades.append(t)
    json.dump(trades, open(FILE,'w'), indent=2)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("FRIDAY ONLINE Boss\n\n/gold - Live Price\n/signal - Real EMA+RSI Signal\n/stats - Learning Stats\n/lesson - Trading Lesson")

async def gold(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        price,trend,r,a,bias,sl,tp = analyze()
        await update.message.reply_text(f"XAUUSD: ${price:.2f}\nTrend: {trend}\nRSI: {r:.1f}\nATR: {a:.2f}")
    except Exception as e:
        await update.message.reply_text(f"Error Boss: {e}")

async def signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        price,trend,r,a,bias,sl,tp = analyze()
        if bias != "WAIT":
            save_trade({"time":int(time.time()),"bias":bias,"entry":price,"sl":sl,"tp":tp,"rsi":r})
        await update.message.reply_text(f"FRIDAY SIGNAL\nPair: XAUUSD 15m\nBias: {bias}\nEntry: ${price:.2f}\nSL: ${sl:.2f}\nTP: ${tp:.2f}\n\nReason: Trend {trend} (EMA20/50), RSI {r:.1f}, ATR {a:.2f}\nRisk: Max 1% per trade Boss")
    except Exception as e:
        await update.message.reply_text(f"Error Boss: {e}")

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not os.path.exists(FILE):
        await update.message.reply_text("No signals saved yet Boss. Use /signal first.")
        return
    trades=json.load(open(FILE))
    price,_,_,_,_,_,_ = analyze()
    wins=losses=open_trades=0
    for t in trades:
        if t['bias']=="BUY":
            if price>=t['tp']: wins+=1
            elif price<=t['sl']: losses+=1
            else: open_trades+=1
        else:
            if price<=t['tp']: wins+=1
            elif price>=t['sl']: losses+=1
            else: open_trades+=1
    total=wins+losses
    rate=(wins/total*100) if total else 0
    await update.message.reply_text(f"FRIDAY LEARNING\nTotal Signals: {len(trades)}\nWins: {wins} | Losses: {losses} | Open: {open_trades}\nWin Rate: {rate:.1f}%")

async def lesson(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lessons=["Risk first: Never risk >1% on Gold.","Trend is friend: Only BUY when EMA20 > EMA50.","RSI >70 = overbought, don't chase BUY.","ATR tells volatility. Bigger ATR = wider SL, smaller lot."]
    await update.message.reply_text("LESSON:\n"+lessons[int(time.time())%len(lessons)])

def run_bot():
    app=Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start",start))
    app.add_handler(CommandHandler("gold",gold))
    app.add_handler(CommandHandler("signal",signal))
    app.add_handler(CommandHandler("stats",stats))
    app.add_handler(CommandHandler("lesson",lesson))
    print("FRIDAY ONLINE")
    app.run_polling()

if __name__ == "__main__":
    threading.Thread(target=run_bot).start()
    port = int(os.environ.get("PORT", 8080))
    app_flask.run(host="0.0.0.0", port=port)
