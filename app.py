import os
import threading
from datetime import datetime, date
from zoneinfo import ZoneInfo

import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from dotenv import load_dotenv
from supabase import create_client, Client
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

load_dotenv()

# Pull secrets from Streamlit Cloud if available (overrides .env)
try:
    for _k in ["SUPABASE_URL", "SUPABASE_ANON_KEY", "SENDGRID_API_KEY", "SENDGRID_FROM_EMAIL"]:
        if _k in st.secrets and not os.environ.get(_k):
            os.environ[_k] = st.secrets[_k]
except Exception:
    pass

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Quant Edge | Stock Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

NYSE_TZ = ZoneInfo("America/New_York")

TOP_50 = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "BRK-B", "JPM", "JNJ",
    "V", "UNH", "XOM", "PG", "MA", "HD", "CVX", "MRK", "ABBV", "PEP",
    "KO", "AVGO", "COST", "MCD", "WMT", "BAC", "TMO", "CSCO", "ABT", "ACN",
    "LLY", "DHR", "TXN", "NEE", "PM", "RTX", "UPS", "SPGI", "MS", "BLK",
    "AMGN", "SBUX", "AMD", "INTC", "QCOM", "GS", "CAT", "DE", "BA", "DIS",
]

# ---------------------------------------------------------------------------
# Global CSS — Quant Edge dark theme
# ---------------------------------------------------------------------------
def inject_css():
    st.markdown("""
<style>
  /* ── Reset & base ── */
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

  html, body, [class*="css"] {
    font-family: 'Inter', sans-serif !important;
  }

  /* Full-page dark background */
  .stApp {
    background: #0d0f1a !important;
    color: #e2e8f0 !important;
  }

  /* Hide default Streamlit chrome */
  #MainMenu, footer, header { visibility: hidden; }
  .block-container {
    padding-top: 1.5rem !important;
    padding-bottom: 2rem !important;
    max-width: 1400px !important;
  }

  /* ── Buttons ── */
  .stButton > button {
    background: linear-gradient(135deg, #1e3a5f 0%, #1a2f50 100%) !important;
    color: #e2e8f0 !important;
    border: 1px solid #2d4a7a !important;
    border-radius: 8px !important;
    font-family: 'Inter', sans-serif !important;
    font-weight: 500 !important;
    font-size: 0.85rem !important;
    padding: 0.4rem 1rem !important;
    transition: all 0.2s ease !important;
    letter-spacing: 0.02em !important;
  }
  .stButton > button:hover {
    background: linear-gradient(135deg, #2d5a96 0%, #1e3a5f 100%) !important;
    border-color: #44d290 !important;
    color: #44d290 !important;
    transform: translateY(-1px) !important;
    box-shadow: 0 4px 16px rgba(68,210,144,0.15) !important;
  }

  /* Green primary button (login) */
  .btn-primary > button {
    background: linear-gradient(135deg, #1db96e 0%, #0fa05c 100%) !important;
    color: #fff !important;
    border: none !important;
    font-weight: 600 !important;
    font-size: 0.95rem !important;
    padding: 0.6rem 1.2rem !important;
    border-radius: 10px !important;
    letter-spacing: 0.05em !important;
  }
  .btn-primary > button:hover {
    background: linear-gradient(135deg, #22d47e 0%, #1db96e 100%) !important;
    box-shadow: 0 6px 24px rgba(29,185,110,0.3) !important;
    transform: translateY(-2px) !important;
    color: #fff !important;
  }

  /* Logout button */
  .btn-logout > button {
    background: transparent !important;
    border: 1px solid #3d2020 !important;
    color: #f57101 !important;
    font-size: 0.8rem !important;
    padding: 0.3rem 0.8rem !important;
  }
  .btn-logout > button:hover {
    background: rgba(245,113,1,0.1) !important;
    border-color: #f57101 !important;
    color: #f57101 !important;
    transform: none !important;
    box-shadow: none !important;
  }

  /* ── Inputs ── */
  .stTextInput > div > div > input {
    background: #141625 !important;
    border: 1px solid #2a3050 !important;
    border-radius: 8px !important;
    color: #e2e8f0 !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 0.9rem !important;
    padding: 0.55rem 0.9rem !important;
    transition: border-color 0.2s !important;
  }
  .stTextInput > div > div > input:focus {
    border-color: #44d290 !important;
    box-shadow: 0 0 0 3px rgba(68,210,144,0.12) !important;
  }
  .stTextInput > div > div > input::placeholder { color: #4a5568 !important; }
  .stTextInput label { color: #8892a4 !important; font-size: 0.8rem !important; letter-spacing: 0.05em !important; }

  /* ── Number input ── */
  .stNumberInput > div > div > input {
    background: #141625 !important;
    border: 1px solid #2a3050 !important;
    border-radius: 8px !important;
    color: #e2e8f0 !important;
  }

  /* ── Tabs ── */
  .stTabs [data-baseweb="tab-list"] {
    background: #141625 !important;
    border-radius: 10px !important;
    padding: 4px !important;
    gap: 4px !important;
    border: 1px solid #1e2540 !important;
  }
  .stTabs [data-baseweb="tab"] {
    background: transparent !important;
    color: #6b7a99 !important;
    border-radius: 8px !important;
    font-weight: 500 !important;
    font-size: 0.88rem !important;
    padding: 0.4rem 1rem !important;
    transition: all 0.2s !important;
  }
  .stTabs [aria-selected="true"] {
    background: #1e2a4a !important;
    color: #44d290 !important;
    border-bottom: 2px solid #44d290 !important;
  }
  .stTabs [data-baseweb="tab-panel"] {
    padding-top: 1.2rem !important;
  }

  /* ── Dataframe ── */
  .stDataFrame {
    border-radius: 12px !important;
    overflow: hidden !important;
    border: 1px solid #1e2540 !important;
  }
  .stDataFrame iframe { border-radius: 12px !important; }

  /* ── Metrics ── */
  [data-testid="metric-container"] {
    background: #141625 !important;
    border: 1px solid #1e2540 !important;
    border-radius: 10px !important;
    padding: 0.8rem 1rem !important;
  }
  [data-testid="metric-container"] label {
    color: #6b7a99 !important;
    font-size: 0.75rem !important;
    letter-spacing: 0.06em !important;
    text-transform: uppercase !important;
  }
  [data-testid="metric-container"] [data-testid="stMetricValue"] {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 1.1rem !important;
    color: #e2e8f0 !important;
  }
  [data-testid="stMetricDelta"] { font-size: 0.78rem !important; }

  /* ── Divider ── */
  hr { border-color: #1e2540 !important; margin: 1rem 0 !important; }

  /* ── Spinner / info / warning / error ── */
  .stSpinner > div { border-top-color: #44d290 !important; }
  .stAlert { border-radius: 8px !important; font-size: 0.88rem !important; }
  [data-testid="stExpander"] {
    background: #141625 !important;
    border: 1px solid #1e2540 !important;
    border-radius: 10px !important;
  }
  [data-testid="stExpander"] summary { color: #8892a4 !important; }

  /* ── Scrollbar ── */
  ::-webkit-scrollbar { width: 6px; height: 6px; }
  ::-webkit-scrollbar-track { background: #0d0f1a; }
  ::-webkit-scrollbar-thumb { background: #2a3050; border-radius: 3px; }
  ::-webkit-scrollbar-thumb:hover { background: #44d290; }
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Supabase client
# ---------------------------------------------------------------------------
@st.cache_resource
def get_supabase() -> Client:
    url = os.environ.get("SUPABASE_URL", "")
    key = os.environ.get("SUPABASE_ANON_KEY", "")
    if not url or not key:
        return None
    return create_client(url, key)


# ---------------------------------------------------------------------------
# Session state defaults
# ---------------------------------------------------------------------------
def init_session():
    defaults = {
        "user": None,
        "session": None,
        "watchlist": [],
        "portfolio": [],
        "alert_sent_today": set(),
        "last_alert_reset": date.today(),
        "editing_position": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


# ---------------------------------------------------------------------------
# Market hours helpers
# ---------------------------------------------------------------------------
def now_et() -> datetime:
    return datetime.now(NYSE_TZ)


def is_market_open() -> bool:
    n = now_et()
    if n.weekday() >= 5:
        return False
    market_open = n.replace(hour=9, minute=30, second=0, microsecond=0)
    market_close = n.replace(hour=16, minute=0, second=0, microsecond=0)
    return market_open <= n < market_close


def is_weekday() -> bool:
    return now_et().weekday() < 5


# ---------------------------------------------------------------------------
# Stock data helpers
# ---------------------------------------------------------------------------
@st.cache_data(ttl=300)
def fetch_top_movers() -> pd.DataFrame:
    rows = []
    tickers = yf.Tickers(" ".join(TOP_50))
    for sym in TOP_50:
        try:
            t = tickers.tickers[sym]
            info = t.fast_info
            prev_close = getattr(info, "previous_close", None) or getattr(info, "regularMarketPreviousClose", None)
            price = getattr(info, "last_price", None) or getattr(info, "regularMarketPrice", None)
            volume = getattr(info, "three_month_average_volume", None) or getattr(info, "regularMarketVolume", None)
            try:
                name = t.info.get("shortName", sym)
            except Exception:
                name = sym
            if price and prev_close and prev_close > 0:
                chg = price - prev_close
                pct = (chg / prev_close) * 100
                rows.append({
                    "Ticker": sym,
                    "Company": name,
                    "Price": round(price, 2),
                    "$ Change": round(chg, 2),
                    "% Change": round(pct, 2),
                    "Volume": int(volume) if volume else 0,
                })
        except Exception:
            pass
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.reindex(df["% Change"].abs().sort_values(ascending=False).index)
    df.insert(0, "Rank", range(1, len(df) + 1))
    return df.head(10).reset_index(drop=True)


@st.cache_data(ttl=300)
def fetch_watchlist_data(tickers: tuple) -> dict:
    result = {}
    for sym in tickers:
        try:
            t = yf.Ticker(sym)
            info = t.fast_info
            price = getattr(info, "last_price", None) or getattr(info, "regularMarketPrice", None)
            open_price = getattr(info, "open", None) or getattr(info, "regularMarketOpen", None)
            day_high = getattr(info, "day_high", None) or getattr(info, "regularMarketDayHigh", None)
            day_low = getattr(info, "day_low", None) or getattr(info, "regularMarketDayLow", None)
            volume = getattr(info, "three_month_average_volume", None) or getattr(info, "regularMarketVolume", None)
            try:
                name = t.info.get("shortName", sym)
            except Exception:
                name = sym
            if price and open_price and open_price > 0:
                chg = price - open_price
                pct = (chg / open_price) * 100
            else:
                chg = pct = 0
            try:
                hist = yf.download(sym, period="1d", interval="5m", progress=False)
                sparkline = hist["Close"].dropna().tolist() if not hist.empty else []
            except Exception:
                sparkline = []
            result[sym] = {
                "name": name,
                "price": round(price, 2) if price else None,
                "open": round(open_price, 2) if open_price else None,
                "chg": round(chg, 2),
                "pct": round(pct, 2),
                "high": round(day_high, 2) if day_high else None,
                "low": round(day_low, 2) if day_low else None,
                "volume": int(volume) if volume else 0,
                "sparkline": sparkline,
            }
        except Exception as e:
            result[sym] = {"error": str(e)}
    return result


@st.cache_data(ttl=300)
def fetch_portfolio_prices(tickers: tuple) -> dict:
    result = {}
    for sym in tickers:
        try:
            t = yf.Ticker(sym)
            info = t.fast_info
            price = getattr(info, "last_price", None) or getattr(info, "regularMarketPrice", None)
            prev_close = getattr(info, "previous_close", None) or getattr(info, "regularMarketPreviousClose", None)
            try:
                name = t.info.get("shortName", sym)
            except Exception:
                name = sym
            result[sym] = {
                "name": name,
                "price": round(price, 2) if price else None,
                "prev_close": round(prev_close, 2) if prev_close else None,
            }
        except Exception as e:
            result[sym] = {"error": str(e)}
    return result


def validate_ticker(sym: str) -> bool:
    try:
        t = yf.Ticker(sym.upper())
        info = t.fast_info
        price = getattr(info, "last_price", None) or getattr(info, "regularMarketPrice", None)
        return price is not None and price > 0
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Supabase watchlist persistence
# ---------------------------------------------------------------------------
def load_watchlist_from_db(user_id: str) -> list:
    sb = get_supabase()
    if not sb:
        return []
    try:
        res = sb.table("watchlists").select("ticker").eq("user_id", user_id).execute()
        return [row["ticker"] for row in res.data]
    except Exception:
        return []


def add_ticker_to_db(user_id: str, ticker: str):
    sb = get_supabase()
    if not sb:
        return
    try:
        sb.table("watchlists").insert({"user_id": user_id, "ticker": ticker}).execute()
    except Exception:
        pass


def remove_ticker_from_db(user_id: str, ticker: str):
    sb = get_supabase()
    if not sb:
        return
    try:
        sb.table("watchlists").delete().eq("user_id", user_id).eq("ticker", ticker).execute()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Supabase portfolio persistence
# ---------------------------------------------------------------------------
def load_portfolio_from_db(user_id: str) -> list:
    sb = get_supabase()
    if not sb:
        return []
    try:
        res = sb.table("portfolios").select("*").eq("user_id", user_id).execute()
        return res.data or []
    except Exception:
        return []


def add_position_to_db(user_id: str, ticker: str, shares: float, cost_basis: float) -> dict | None:
    sb = get_supabase()
    if not sb:
        return None
    try:
        res = sb.table("portfolios").insert({
            "user_id": user_id,
            "ticker": ticker,
            "shares": shares,
            "cost_basis": cost_basis,
        }).execute()
        return res.data[0] if res.data else None
    except Exception:
        return None


def update_position_in_db(position_id: str, shares: float, cost_basis: float):
    sb = get_supabase()
    if not sb:
        return
    try:
        sb.table("portfolios").update({"shares": shares, "cost_basis": cost_basis}).eq("id", position_id).execute()
    except Exception:
        pass


def remove_position_from_db(position_id: str):
    sb = get_supabase()
    if not sb:
        return
    try:
        sb.table("portfolios").delete().eq("id", position_id).execute()
    except Exception:
        pass


def get_all_user_emails() -> list:
    sb = get_supabase()
    if not sb:
        return []
    try:
        res = sb.auth.admin.list_users()
        return [u.email for u in res if u.email]
    except Exception:
        return []


# ---------------------------------------------------------------------------
# SendGrid email helpers
# ---------------------------------------------------------------------------
def send_email(to_emails: list, subject: str, html_body: str):
    api_key = os.environ.get("SENDGRID_API_KEY", "")
    from_email = os.environ.get("SENDGRID_FROM_EMAIL", "")
    if not api_key or not from_email:
        print("SendGrid not configured — skipping email")
        return
    try:
        sg = SendGridAPIClient(api_key)
        for email in to_emails:
            msg = Mail(from_email=from_email, to_emails=email, subject=subject, html_content=html_body)
            sg.send(msg)
    except Exception as e:
        print(f"Email error: {e}")


def build_open_email(top10_df: pd.DataFrame, watchlist_data: dict) -> str:
    today = now_et().strftime("%B %d, %Y")
    rows_html = ""
    for _, r in top10_df.iterrows():
        color = "#27ae60" if r["% Change"] >= 0 else "#e74c3c"
        rows_html += f"<tr><td>{r['Rank']}</td><td><b>{r['Ticker']}</b></td><td>{r['Company']}</td><td>${r['Price']}</td><td style='color:{color}'>{r['% Change']:+.2f}%</td></tr>"
    wl_html = ""
    for sym, d in watchlist_data.items():
        if "error" not in d:
            wl_html += f"<tr><td><b>{sym}</b></td><td>${d['price']}</td><td>Open: ${d['open']}</td></tr>"
    return f"""
    <html><body style='font-family:Arial,sans-serif;max-width:600px;margin:auto'>
    <h2>📈 Market Open — Daily Brief {today}</h2>
    <h3>Top 10 Movers at Open</h3>
    <table border='1' cellpadding='6' cellspacing='0' style='border-collapse:collapse;width:100%'>
    <tr style='background:#2c3e50;color:white'><th>#</th><th>Ticker</th><th>Company</th><th>Price</th><th>% Chg</th></tr>
    {rows_html}
    </table>
    <h3>Your Watchlist</h3>
    <table border='1' cellpadding='6' cellspacing='0' style='border-collapse:collapse;width:100%'>
    <tr style='background:#2c3e50;color:white'><th>Ticker</th><th>Price</th><th>Open</th></tr>
    {wl_html}
    </table>
    </body></html>
    """


def build_close_email(top10_df: pd.DataFrame, watchlist_data: dict, alerted: set) -> str:
    today = now_et().strftime("%B %d, %Y")
    rows_html = ""
    for _, r in top10_df.iterrows():
        color = "#27ae60" if r["% Change"] >= 0 else "#e74c3c"
        rows_html += f"<tr><td>{r['Rank']}</td><td><b>{r['Ticker']}</b></td><td>{r['Company']}</td><td>${r['Price']}</td><td style='color:{color}'>{r['% Change']:+.2f}%</td></tr>"
    wl_html = ""
    for sym, d in watchlist_data.items():
        if "error" not in d:
            alert_flag = "⚠️ 2% Alert Triggered" if sym in alerted else ""
            color = "#27ae60" if d["pct"] >= 0 else "#e74c3c"
            wl_html += f"<tr><td><b>{sym}</b></td><td>${d['open']}</td><td>${d['price']}</td><td style='color:{color}'>{d['pct']:+.2f}%</td><td>{alert_flag}</td></tr>"
    return f"""
    <html><body style='font-family:Arial,sans-serif;max-width:600px;margin:auto'>
    <h2>📉 Market Close — End of Day Summary {today}</h2>
    <h3>Final Top 10 Movers</h3>
    <table border='1' cellpadding='6' cellspacing='0' style='border-collapse:collapse;width:100%'>
    <tr style='background:#2c3e50;color:white'><th>#</th><th>Ticker</th><th>Company</th><th>Price</th><th>% Chg</th></tr>
    {rows_html}
    </table>
    <h3>Your Watchlist — End of Day</h3>
    <table border='1' cellpadding='6' cellspacing='0' style='border-collapse:collapse;width:100%'>
    <tr style='background:#2c3e50;color:white'><th>Ticker</th><th>Open</th><th>Close</th><th>% Chg</th><th>Alert</th></tr>
    {wl_html}
    </table>
    </body></html>
    """


def build_alert_email(ticker: str, price: float, open_price: float, pct: float) -> str:
    direction = "up" if pct > 0 else "down"
    color = "#27ae60" if pct > 0 else "#e74c3c"
    return f"""
    <html><body style='font-family:Arial,sans-serif;max-width:600px;margin:auto'>
    <h2 style='color:{color}'>⚠️ ALERT: {ticker} is {direction} {abs(pct):.1f}% today</h2>
    <p><b>Current Price:</b> ${price:.2f}</p>
    <p><b>Opening Price:</b> ${open_price:.2f}</p>
    <p><b>Change:</b> <span style='color:{color}'>{pct:+.2f}%</span></p>
    <p>This stock has moved more than 2% from its opening price today.</p>
    </body></html>
    """


# ---------------------------------------------------------------------------
# Scheduler jobs
# ---------------------------------------------------------------------------
_scheduler_lock = threading.Lock()
_scheduler_started = False


def job_market_open():
    if not is_weekday():
        return
    emails = get_all_user_emails()
    if not emails:
        return
    top10 = fetch_top_movers()
    if "alert_sent_today" in st.session_state:
        st.session_state["alert_sent_today"] = set()
    html = build_open_email(top10, {})
    subject = f"Market Open — Daily Brief {now_et().strftime('%B %d, %Y')}"
    send_email(emails, subject, html)


def job_market_close():
    if not is_weekday():
        return
    emails = get_all_user_emails()
    if not emails:
        return
    top10 = fetch_top_movers()
    alerted = st.session_state.get("alert_sent_today", set())
    html = build_close_email(top10, {}, alerted)
    subject = f"Market Close — End of Day Summary {now_et().strftime('%B %d, %Y')}"
    send_email(emails, subject, html)


def job_check_2pct_alerts():
    if not is_market_open():
        return
    today = date.today()
    if st.session_state.get("last_alert_reset") != today:
        st.session_state["alert_sent_today"] = set()
        st.session_state["last_alert_reset"] = today

    watchlist = st.session_state.get("watchlist", [])
    if not watchlist:
        return
    emails = get_all_user_emails()
    alerted = st.session_state.get("alert_sent_today", set())

    for sym in watchlist:
        if sym in alerted:
            continue
        try:
            t = yf.Ticker(sym)
            info = t.fast_info
            price = getattr(info, "last_price", None) or getattr(info, "regularMarketPrice", None)
            open_price = getattr(info, "open", None) or getattr(info, "regularMarketOpen", None)
            if price and open_price and open_price > 0:
                pct = ((price - open_price) / open_price) * 100
                if abs(pct) >= 2.0:
                    direction = "up" if pct > 0 else "down"
                    subject = f"[ALERT] {sym} is {direction} {abs(pct):.1f}% today"
                    html = build_alert_email(sym, price, open_price, pct)
                    send_email(emails, subject, html)
                    alerted.add(sym)
        except Exception:
            pass
    st.session_state["alert_sent_today"] = alerted


def start_scheduler():
    global _scheduler_started
    with _scheduler_lock:
        if _scheduler_started:
            return
        scheduler = BackgroundScheduler(timezone="America/New_York")
        scheduler.add_job(job_market_open, CronTrigger(day_of_week="mon-fri", hour=9, minute=30))
        scheduler.add_job(job_market_close, CronTrigger(day_of_week="mon-fri", hour=16, minute=0))
        scheduler.add_job(job_check_2pct_alerts, CronTrigger(day_of_week="mon-fri", minute="*/5"))
        scheduler.start()
        _scheduler_started = True


# ---------------------------------------------------------------------------
# Auth UI — "Quant Edge" login card
# ---------------------------------------------------------------------------
def render_auth():
    inject_css()

    # Centered login card
    st.markdown("""
<style>
  /* Extra login-page centering */
  .login-wrapper {
    display: flex;
    justify-content: center;
    align-items: center;
    min-height: 80vh;
  }
  .login-card {
    background: #141625;
    border: 1px solid #1e2540;
    border-radius: 20px;
    padding: 2.8rem 2.6rem 2.2rem;
    width: 100%;
    max-width: 420px;
    box-shadow: 0 24px 60px rgba(0,0,0,0.5);
  }
  .login-logo {
    font-family: 'Inter', sans-serif;
    font-size: 1.5rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    color: #44d290;
    margin-bottom: 0.2rem;
  }
  .login-logo span { color: #e2e8f0; }
  .login-tagline {
    color: #4a5568;
    font-size: 0.82rem;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    margin-bottom: 2rem;
  }
  .login-heading {
    font-size: 1.6rem;
    font-weight: 700;
    color: #e2e8f0;
    margin-bottom: 0.3rem;
    letter-spacing: -0.02em;
  }
  .login-sub {
    color: #6b7a99;
    font-size: 0.88rem;
    margin-bottom: 1.8rem;
  }
  .divider-text {
    text-align: center;
    color: #2a3050;
    font-size: 0.8rem;
    margin: 1rem 0;
    position: relative;
  }
  .divider-text::before, .divider-text::after {
    content: '';
    position: absolute;
    top: 50%;
    width: 42%;
    height: 1px;
    background: #1e2540;
  }
  .divider-text::before { left: 0; }
  .divider-text::after { right: 0; }
</style>
""", unsafe_allow_html=True)

    _, center, _ = st.columns([1, 1.4, 1])
    with center:
        st.markdown("""
<div class="login-card">
  <div class="login-logo">Quant<span>Edge</span></div>
  <div class="login-tagline">Professional Market Intelligence</div>
  <div class="login-heading">Welcome Back</div>
  <div class="login-sub">Sign in to access your dashboard</div>
</div>
""", unsafe_allow_html=True)

        sb = get_supabase()
        if not sb:
            st.error("Supabase not configured. Set SUPABASE_URL and SUPABASE_ANON_KEY in your .env file.")
            return

        tab_login, tab_signup = st.tabs(["Sign In", "Create Account"])

        with tab_login:
            st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
            email = st.text_input("Email address", key="login_email", placeholder="you@example.com")
            password = st.text_input("Password", type="password", key="login_password", placeholder="••••••••")
            st.markdown("<div style='height:0.4rem'></div>", unsafe_allow_html=True)
            st.markdown('<div class="btn-primary">', unsafe_allow_html=True)
            login_clicked = st.button("Initialize Login", use_container_width=True, key="login_btn")
            st.markdown("</div>", unsafe_allow_html=True)
            if login_clicked:
                if not email or not password:
                    st.error("Please enter your email and password.")
                else:
                    try:
                        res = sb.auth.sign_in_with_password({"email": email, "password": password})
                        st.session_state["user"] = res.user
                        st.session_state["session"] = res.session
                        st.session_state["watchlist"] = load_watchlist_from_db(res.user.id)
                        st.session_state["portfolio"] = load_portfolio_from_db(res.user.id)
                        st.rerun()
                    except Exception as e:
                        st.error(f"Login failed: {e}")

        with tab_signup:
            st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
            new_email = st.text_input("Email address", key="signup_email", placeholder="you@example.com")
            new_pw = st.text_input("Password", type="password", key="signup_pw", placeholder="Min. 6 characters")
            confirm_pw = st.text_input("Confirm password", type="password", key="confirm_pw", placeholder="Repeat password")
            st.markdown("<div style='height:0.4rem'></div>", unsafe_allow_html=True)
            st.markdown('<div class="btn-primary">', unsafe_allow_html=True)
            signup_clicked = st.button("Create Account", use_container_width=True, key="signup_btn")
            st.markdown("</div>", unsafe_allow_html=True)
            if signup_clicked:
                if new_pw != confirm_pw:
                    st.error("Passwords do not match.")
                elif len(new_pw) < 6:
                    st.error("Password must be at least 6 characters.")
                else:
                    try:
                        sb.auth.sign_up({"email": new_email, "password": new_pw})
                        st.success("Account created! Check your email to confirm, then sign in.")
                    except Exception as e:
                        st.error(f"Signup failed: {e}")


# ---------------------------------------------------------------------------
# Dashboard header
# ---------------------------------------------------------------------------
def render_header():
    user = st.session_state.get("user")
    email_display = user.email if user else ""

    if is_market_open():
        status_html = """
<div style="display:inline-flex;align-items:center;gap:8px;
            background:rgba(68,210,144,0.1);border:1px solid rgba(68,210,144,0.3);
            border-radius:20px;padding:6px 14px">
  <span style="width:8px;height:8px;background:#44d290;border-radius:50%;
               box-shadow:0 0 8px #44d290;display:inline-block;
               animation:pulse 2s infinite"></span>
  <span style="color:#44d290;font-weight:600;font-size:0.82rem;letter-spacing:0.05em">MARKET OPEN</span>
</div>
<style>@keyframes pulse{0%,100%{opacity:1}50%{opacity:0.5}}</style>
"""
    else:
        now = now_et()
        status_html = f"""
<div style="display:inline-flex;align-items:center;gap:8px;
            background:rgba(245,113,1,0.08);border:1px solid rgba(245,113,1,0.25);
            border-radius:20px;padding:6px 14px">
  <span style="width:8px;height:8px;background:#f57101;border-radius:50%;display:inline-block"></span>
  <span style="color:#f57101;font-weight:600;font-size:0.82rem;letter-spacing:0.05em">MARKET CLOSED</span>
</div>
"""

    h_left, h_mid, h_right = st.columns([3, 2, 1])

    with h_left:
        st.markdown("""
<div style="display:flex;align-items:center;gap:12px">
  <div style="font-size:1.6rem;font-weight:800;letter-spacing:-0.03em;color:#e2e8f0;line-height:1">
    Quant<span style="color:#44d290">Edge</span>
  </div>
  <div style="width:1px;height:24px;background:#1e2540"></div>
  <div style="font-size:0.75rem;color:#6b7a99;letter-spacing:0.08em;text-transform:uppercase">
    Stock Market Dashboard
  </div>
</div>
""", unsafe_allow_html=True)

    with h_mid:
        st.markdown(f"<div style='padding-top:4px'>{status_html}</div>", unsafe_allow_html=True)

    with h_right:
        st.markdown('<div class="btn-logout">', unsafe_allow_html=True)
        if st.button("Sign Out", key="logout_btn"):
            sb = get_supabase()
            if sb:
                try:
                    sb.auth.sign_out()
                except Exception:
                    pass
            for key in ["user", "session", "watchlist", "portfolio", "alert_sent_today", "editing_position"]:
                st.session_state.pop(key, None)
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("<hr style='margin:0.8rem 0 1.2rem'>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Top 10 movers panel
# ---------------------------------------------------------------------------
def render_top10():
    col_title, col_btn = st.columns([5, 1])
    with col_title:
        st.markdown("""
<div style="margin-bottom:0.8rem">
  <span style="font-size:1rem;font-weight:700;color:#e2e8f0;letter-spacing:-0.01em">
    Top 10 Movers Today
  </span>
  <span style="margin-left:8px;font-size:0.72rem;color:#4a5568;letter-spacing:0.05em;
               text-transform:uppercase">by % change</span>
</div>
""", unsafe_allow_html=True)
    with col_btn:
        if st.button("↻ Refresh", key="refresh_top10"):
            st.cache_data.clear()

    with st.spinner("Fetching market data..."):
        df = fetch_top_movers()

    if df.empty:
        st.markdown("""
<div style="background:#141625;border:1px dashed #1e2540;border-radius:12px;
            padding:2rem;text-align:center;color:#4a5568">
  No market data available
</div>
""", unsafe_allow_html=True)
        return

    # Build custom HTML table
    rows_html = ""
    for _, row in df.iterrows():
        pct = row["% Change"]
        chg = row["$ Change"]
        is_pos = pct >= 0
        pct_color = "#44d290" if is_pos else "#f57101"
        arrow = "▲" if is_pos else "▼"
        row_bg = "rgba(68,210,144,0.04)" if is_pos else "rgba(245,113,1,0.04)"
        vol_str = f"{row['Volume']:,.0f}" if row["Volume"] else "—"

        rows_html += f"""
<tr style="background:{row_bg};border-bottom:1px solid #1e2540;transition:background 0.15s"
    onmouseover="this.style.background='rgba(255,255,255,0.04)'"
    onmouseout="this.style.background='{row_bg}'">
  <td style="padding:10px 12px;color:#4a5568;font-size:0.8rem;width:36px">{int(row['Rank'])}</td>
  <td style="padding:10px 8px">
    <span style="font-family:'JetBrains Mono',monospace;font-weight:600;
                 color:#e2e8f0;font-size:0.92rem">{row['Ticker']}</span><br>
    <span style="color:#4a5568;font-size:0.72rem">{row['Company'][:22]}</span>
  </td>
  <td style="padding:10px 8px;text-align:right">
    <span style="font-family:'JetBrains Mono',monospace;font-weight:500;
                 color:#e2e8f0;font-size:0.9rem">${row['Price']:.2f}</span>
  </td>
  <td style="padding:10px 8px;text-align:right">
    <span style="color:{pct_color};font-size:0.82rem">{'+' if is_pos else ''}{chg:.2f}</span>
  </td>
  <td style="padding:10px 12px;text-align:right">
    <span style="background:{'rgba(68,210,144,0.12)' if is_pos else 'rgba(245,113,1,0.12)'};
                 color:{pct_color};padding:3px 8px;border-radius:6px;
                 font-weight:600;font-size:0.82rem;font-family:'JetBrains Mono',monospace">
      {arrow} {abs(pct):.2f}%
    </span>
  </td>
  <td style="padding:10px 12px;text-align:right;color:#4a5568;font-size:0.78rem">{vol_str}</td>
</tr>
"""

    st.markdown(f"""
<div style="background:#141625;border:1px solid #1e2540;border-radius:14px;overflow:hidden">
  <table style="width:100%;border-collapse:collapse">
    <thead>
      <tr style="border-bottom:1px solid #1e2540">
        <th style="padding:10px 12px;text-align:left;color:#4a5568;font-size:0.72rem;
                   letter-spacing:0.08em;text-transform:uppercase;font-weight:500">#</th>
        <th style="padding:10px 8px;text-align:left;color:#4a5568;font-size:0.72rem;
                   letter-spacing:0.08em;text-transform:uppercase;font-weight:500">Ticker</th>
        <th style="padding:10px 8px;text-align:right;color:#4a5568;font-size:0.72rem;
                   letter-spacing:0.08em;text-transform:uppercase;font-weight:500">Price</th>
        <th style="padding:10px 8px;text-align:right;color:#4a5568;font-size:0.72rem;
                   letter-spacing:0.08em;text-transform:uppercase;font-weight:500">$ Chg</th>
        <th style="padding:10px 12px;text-align:right;color:#4a5568;font-size:0.72rem;
                   letter-spacing:0.08em;text-transform:uppercase;font-weight:500">% Chg</th>
        <th style="padding:10px 12px;text-align:right;color:#4a5568;font-size:0.72rem;
                   letter-spacing:0.08em;text-transform:uppercase;font-weight:500">Volume</th>
      </tr>
    </thead>
    <tbody>
      {rows_html}
    </tbody>
  </table>
</div>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Sparkline chart
# ---------------------------------------------------------------------------
def render_sparkline(sparkline_data: list, pct: float) -> go.Figure:
    color = "#44d290" if pct >= 0 else "#f57101"
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        y=sparkline_data,
        mode="lines",
        line=dict(color=color, width=1.5),
        fill="tozeroy",
        fillcolor=f"rgba({'68,210,144' if pct >= 0 else '245,113,1'}, 0.08)",
        showlegend=False,
    ))
    fig.update_layout(
        height=64,
        margin=dict(l=0, r=0, t=0, b=0),
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


# ---------------------------------------------------------------------------
# Watchlist panel
# ---------------------------------------------------------------------------
def render_watchlist():
    st.markdown("""
<div style="margin-bottom:0.8rem">
  <span style="font-size:1rem;font-weight:700;color:#e2e8f0;letter-spacing:-0.01em">
    My Watchlist
  </span>
</div>
""", unsafe_allow_html=True)

    user = st.session_state.get("user")
    watchlist = st.session_state.get("watchlist", [])

    # Add ticker input
    col_input, col_btn = st.columns([3, 1])
    with col_input:
        new_ticker = st.text_input(
            "ticker_input",
            placeholder="Add ticker  e.g. TSLA",
            label_visibility="collapsed",
            key="new_ticker_input",
        )
    with col_btn:
        if st.button("+ Add", use_container_width=True, key="add_ticker_btn"):
            sym = new_ticker.strip().upper()
            if not sym:
                st.warning("Enter a ticker symbol.")
            elif sym in watchlist:
                st.warning(f"{sym} already in watchlist.")
            elif not validate_ticker(sym):
                st.error(f"Ticker '{sym}' not found.")
            else:
                watchlist.append(sym)
                st.session_state["watchlist"] = watchlist
                if user:
                    add_ticker_to_db(user.id, sym)
                st.rerun()

    if not watchlist:
        st.markdown("""
<div style="background:#141625;border:1px dashed #1e2540;border-radius:12px;
            padding:2rem 1.5rem;text-align:center;margin-top:0.8rem">
  <div style="font-size:1.4rem;margin-bottom:0.5rem">📋</div>
  <div style="color:#6b7a99;font-size:0.88rem">Your watchlist is empty</div>
  <div style="color:#4a5568;font-size:0.78rem;margin-top:0.3rem">Add a ticker above to get started</div>
</div>
""", unsafe_allow_html=True)
        return

    with st.spinner("Loading watchlist..."):
        data = fetch_watchlist_data(tuple(watchlist))

    alerted = st.session_state.get("alert_sent_today", set())

    for sym in watchlist:
        d = data.get(sym, {})
        if "error" in d:
            st.error(f"{sym}: {d['error']}")
            continue

        pct = d.get("pct", 0)
        chg = d.get("chg", 0)
        is_pos = pct >= 0
        alert_flag = sym in alerted
        pct_color = "#44d290" if is_pos else "#f57101"
        border_color = "#f59e0b" if alert_flag else ("#44d290" if is_pos else "#f57101")
        arrow = "▲" if is_pos else "▼"
        sign = "+" if is_pos else ""

        alert_badge = ""
        if alert_flag:
            alert_badge = "<span style='background:rgba(245,158,11,0.15);color:#f59e0b;border:1px solid rgba(245,158,11,0.3);padding:2px 8px;border-radius:10px;font-size:0.7rem;font-weight:600;letter-spacing:0.04em'>⚡ ALERT</span>"

        st.markdown(f"""
<div style="background:#141625;border:1px solid {border_color}33;
            border-left:3px solid {border_color};border-radius:12px;
            padding:14px 16px 10px;margin-bottom:10px">
  <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:6px">
    <div>
      <span style="font-family:'JetBrains Mono',monospace;font-weight:700;
                   color:#e2e8f0;font-size:1rem">{sym}</span>
      <span style="color:#4a5568;font-size:0.78rem;margin-left:8px">{d.get('name','')[:28]}</span>
      <span style="margin-left:8px">{alert_badge}</span>
    </div>
    <div style="text-align:right">
      <div style="font-family:'JetBrains Mono',monospace;font-weight:700;
                  color:#e2e8f0;font-size:1.15rem">${d.get('price','—')}</div>
      <div style="color:{pct_color};font-size:0.82rem;font-weight:600">
        {arrow} {sign}{pct:.2f}% &nbsp; ({sign}{chg:.2f})
      </div>
    </div>
  </div>
  <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-top:8px">
    <div style="background:#0d0f1a;border-radius:8px;padding:6px 8px">
      <div style="color:#4a5568;font-size:0.65rem;letter-spacing:0.06em;text-transform:uppercase">Open</div>
      <div style="font-family:'JetBrains Mono',monospace;color:#e2e8f0;font-size:0.85rem;font-weight:500">${d.get('open','—')}</div>
    </div>
    <div style="background:#0d0f1a;border-radius:8px;padding:6px 8px">
      <div style="color:#4a5568;font-size:0.65rem;letter-spacing:0.06em;text-transform:uppercase">High</div>
      <div style="font-family:'JetBrains Mono',monospace;color:#44d290;font-size:0.85rem;font-weight:500">${d.get('high','—')}</div>
    </div>
    <div style="background:#0d0f1a;border-radius:8px;padding:6px 8px">
      <div style="color:#4a5568;font-size:0.65rem;letter-spacing:0.06em;text-transform:uppercase">Low</div>
      <div style="font-family:'JetBrains Mono',monospace;color:#f57101;font-size:0.85rem;font-weight:500">${d.get('low','—')}</div>
    </div>
    <div style="background:#0d0f1a;border-radius:8px;padding:6px 8px">
      <div style="color:#4a5568;font-size:0.65rem;letter-spacing:0.06em;text-transform:uppercase">Vol</div>
      <div style="font-family:'JetBrains Mono',monospace;color:#e2e8f0;font-size:0.85rem;font-weight:500">{f"{d.get('volume',0):,.0f}" if d.get('volume') else '—'}</div>
    </div>
  </div>
</div>
""", unsafe_allow_html=True)

        # Sparkline + remove button side by side
        sp_col, rm_col = st.columns([4, 1])
        with sp_col:
            if d.get("sparkline"):
                st.plotly_chart(
                    render_sparkline(d["sparkline"], pct),
                    use_container_width=True,
                    config={"displayModeBar": False},
                    key=f"spark_{sym}",
                )
        with rm_col:
            st.markdown("<div style='padding-top:8px'>", unsafe_allow_html=True)
            if st.button("✕", key=f"remove_{sym}", help=f"Remove {sym}"):
                watchlist.remove(sym)
                st.session_state["watchlist"] = watchlist
                if user:
                    remove_ticker_from_db(user.id, sym)
                st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Portfolio panel
# ---------------------------------------------------------------------------
def render_portfolio():
    user = st.session_state.get("user")
    portfolio = st.session_state.get("portfolio", [])

    # ── Add position form ──────────────────────────────────────────────────
    with st.expander("➕ Add Position", expanded=not portfolio):
        col_t, col_s, col_c, col_btn = st.columns([2, 1, 1, 1])
        with col_t:
            new_sym = st.text_input("Ticker", placeholder="e.g. AAPL", key="port_ticker")
        with col_s:
            new_shares = st.number_input("Shares", min_value=0.0001, step=1.0, format="%.4f", key="port_shares")
        with col_c:
            new_cost = st.number_input("Cost / Share ($)", min_value=0.01, step=0.01, format="%.2f", key="port_cost")
        with col_btn:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("Add", use_container_width=True, key="port_add_btn"):
                sym = new_sym.strip().upper()
                if not sym:
                    st.warning("Enter a ticker symbol.")
                elif not validate_ticker(sym):
                    st.error(f"Ticker '{sym}' not found.")
                else:
                    row = add_position_to_db(user.id, sym, new_shares, new_cost) if user else None
                    if row:
                        portfolio.append(row)
                        st.session_state["portfolio"] = portfolio
                        st.rerun()
                    elif not user:
                        import uuid
                        portfolio.append({"id": str(uuid.uuid4()), "ticker": sym, "shares": new_shares, "cost_basis": new_cost})
                        st.session_state["portfolio"] = portfolio
                        st.rerun()
                    else:
                        st.error("Failed to save position.")

    if not portfolio:
        st.markdown("""
<div style="background:#141625;border:1px dashed #1e2540;border-radius:12px;
            padding:2.5rem;text-align:center;margin-top:0.8rem">
  <div style="font-size:1.6rem;margin-bottom:0.6rem">💼</div>
  <div style="color:#6b7a99;font-size:0.9rem">No positions yet</div>
  <div style="color:#4a5568;font-size:0.8rem;margin-top:0.3rem">Add your first position above</div>
</div>
""", unsafe_allow_html=True)
        return

    # ── Fetch current prices ───────────────────────────────────────────────
    unique_tickers = tuple(dict.fromkeys(p["ticker"] for p in portfolio))
    with st.spinner("Loading portfolio data..."):
        prices = fetch_portfolio_prices(unique_tickers)

    # ── Summary metrics ────────────────────────────────────────────────────
    total_cost = 0.0
    total_value = 0.0
    valid_positions = []
    for pos in portfolio:
        sym = pos["ticker"]
        pd_info = prices.get(sym, {})
        if "error" in pd_info or not pd_info.get("price"):
            continue
        cost = float(pos["shares"]) * float(pos["cost_basis"])
        value = float(pos["shares"]) * pd_info["price"]
        total_cost += cost
        total_value += value
        valid_positions.append({**pos, **pd_info, "cost": cost, "value": value})

    total_pl = total_value - total_cost
    total_return_pct = ((total_pl / total_cost) * 100) if total_cost > 0 else 0.0
    pl_color = "#44d290" if total_pl >= 0 else "#f57101"
    sign = "+" if total_pl >= 0 else ""

    # Summary cards
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.markdown(f"""
<div style="background:#141625;border:1px solid #1e2540;border-radius:12px;padding:16px 18px">
  <div style="color:#4a5568;font-size:0.7rem;letter-spacing:0.08em;text-transform:uppercase;margin-bottom:4px">Total Invested</div>
  <div style="font-family:'JetBrains Mono',monospace;font-size:1.2rem;font-weight:700;color:#e2e8f0">${total_cost:,.2f}</div>
</div>
""", unsafe_allow_html=True)
    with m2:
        st.markdown(f"""
<div style="background:#141625;border:1px solid #1e2540;border-radius:12px;padding:16px 18px">
  <div style="color:#4a5568;font-size:0.7rem;letter-spacing:0.08em;text-transform:uppercase;margin-bottom:4px">Current Value</div>
  <div style="font-family:'JetBrains Mono',monospace;font-size:1.2rem;font-weight:700;color:#e2e8f0">${total_value:,.2f}</div>
</div>
""", unsafe_allow_html=True)
    with m3:
        st.markdown(f"""
<div style="background:#141625;border:1px solid {'rgba(68,210,144,0.3)' if total_pl >= 0 else 'rgba(245,113,1,0.3)'};
            border-radius:12px;padding:16px 18px;
            background:{'rgba(68,210,144,0.06)' if total_pl >= 0 else 'rgba(245,113,1,0.06)'}">
  <div style="color:#4a5568;font-size:0.7rem;letter-spacing:0.08em;text-transform:uppercase;margin-bottom:4px">Unrealized P&L</div>
  <div style="font-family:'JetBrains Mono',monospace;font-size:1.2rem;font-weight:700;color:{pl_color}">
    {sign}${abs(total_pl):,.2f}
  </div>
  <div style="color:{pl_color};font-size:0.8rem;margin-top:2px">{sign}{total_return_pct:.2f}%</div>
</div>
""", unsafe_allow_html=True)
    with m4:
        st.markdown(f"""
<div style="background:#141625;border:1px solid #1e2540;border-radius:12px;padding:16px 18px">
  <div style="color:#4a5568;font-size:0.7rem;letter-spacing:0.08em;text-transform:uppercase;margin-bottom:4px">Positions</div>
  <div style="font-family:'JetBrains Mono',monospace;font-size:1.2rem;font-weight:700;color:#e2e8f0">{len(portfolio)}</div>
</div>
""", unsafe_allow_html=True)

    st.markdown("<div style='height:1rem'></div>", unsafe_allow_html=True)

    # ── Allocation pie chart ───────────────────────────────────────────────
    if len(valid_positions) > 1:
        labels = [p["ticker"] for p in valid_positions]
        values = [p["value"] for p in valid_positions]
        colors = ["#44d290", "#f57101", "#4a9eff", "#a78bfa", "#f472b6",
                  "#34d399", "#fb923c", "#60a5fa", "#c084fc", "#f9a8d4"]
        fig = go.Figure(go.Pie(
            labels=labels, values=values, hole=0.5,
            textinfo="label+percent",
            hovertemplate="%{label}<br>$%{value:,.2f}<extra></extra>",
            marker=dict(colors=colors[:len(labels)], line=dict(color="#0d0f1a", width=2)),
        ))
        fig.update_layout(
            height=280, margin=dict(l=0, r=0, t=10, b=0),
            showlegend=False,
            paper_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Inter", color="#e2e8f0"),
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    # ── Positions list ─────────────────────────────────────────────────────
    editing_id = st.session_state.get("editing_position")

    for pos in portfolio:
        sym = pos["ticker"]
        pos_id = pos["id"]
        pd_info = prices.get(sym, {})

        if "error" in pd_info:
            st.error(f"{sym}: {pd_info['error']}")
            continue
        if not pd_info.get("price"):
            st.warning(f"{sym}: price unavailable")
            continue

        shares = float(pos["shares"])
        cost_basis = float(pos["cost_basis"])
        price = pd_info["price"]
        cost = shares * cost_basis
        value = shares * price
        pl = value - cost
        pl_pct = ((pl / cost) * 100) if cost > 0 else 0.0
        alloc_pct = ((value / total_value) * 100) if total_value > 0 else 0.0
        is_pos = pl >= 0
        row_color = "#44d290" if is_pos else "#f57101"
        s = "+" if is_pos else ""

        st.markdown(f"""
<div style="background:#141625;border:1px solid {row_color}22;
            border-left:3px solid {row_color};border-radius:12px;
            padding:14px 16px;margin-bottom:8px">
  <div style="display:flex;justify-content:space-between;align-items:flex-start">
    <div>
      <span style="font-family:'JetBrains Mono',monospace;font-weight:700;
                   color:#e2e8f0;font-size:1rem">{sym}</span>
      <span style="color:#4a5568;font-size:0.78rem;margin-left:8px">{pd_info.get('name', sym)[:28]}</span>
      <span style="background:#1e2540;color:#6b7a99;padding:2px 8px;border-radius:8px;
                   font-size:0.72rem;margin-left:8px">{alloc_pct:.1f}%</span>
    </div>
    <div style="text-align:right">
      <div style="font-family:'JetBrains Mono',monospace;font-weight:700;color:#e2e8f0;font-size:1.1rem">${price:.2f}</div>
      <div style="color:{row_color};font-size:0.82rem;font-weight:600">{s}${abs(pl):,.2f} ({s}{pl_pct:.2f}%)</div>
    </div>
  </div>
  <div style="color:#4a5568;font-size:0.78rem;margin-top:8px">
    {shares:,.4g} shares &nbsp;·&nbsp; avg cost ${cost_basis:.2f} &nbsp;·&nbsp; value ${value:,.2f}
  </div>
</div>
""", unsafe_allow_html=True)

        if editing_id == pos_id:
            with st.form(key=f"edit_form_{pos_id}"):
                ec1, ec2, ec3, ec4 = st.columns([2, 2, 1, 1])
                new_shares_val = ec1.number_input("Shares", value=shares, min_value=0.0001, step=1.0, format="%.4f")
                new_cost_val = ec2.number_input("Cost / Share ($)", value=cost_basis, min_value=0.01, step=0.01, format="%.2f")
                save = ec3.form_submit_button("Save", use_container_width=True)
                cancel = ec4.form_submit_button("Cancel", use_container_width=True)
                if save:
                    pos["shares"] = new_shares_val
                    pos["cost_basis"] = new_cost_val
                    update_position_in_db(pos_id, new_shares_val, new_cost_val)
                    st.session_state["portfolio"] = portfolio
                    st.session_state["editing_position"] = None
                    st.cache_data.clear()
                    st.rerun()
                if cancel:
                    st.session_state["editing_position"] = None
                    st.rerun()
        else:
            btn_col1, btn_col2, _ = st.columns([1, 1, 4])
            if btn_col1.button("Edit", key=f"edit_{pos_id}"):
                st.session_state["editing_position"] = pos_id
                st.rerun()
            if btn_col2.button("Remove", key=f"remove_pos_{pos_id}"):
                portfolio = [p for p in portfolio if p["id"] != pos_id]
                st.session_state["portfolio"] = portfolio
                remove_position_from_db(pos_id)
                st.cache_data.clear()
                st.rerun()


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
def render_dashboard():
    inject_css()
    render_header()

    tab_market, tab_portfolio = st.tabs(["📊  Market", "💼  My Portfolio"])

    with tab_market:
        left_col, right_col = st.columns([3, 2], gap="large")
        with left_col:
            render_top10()
        with right_col:
            render_watchlist()

    with tab_portfolio:
        render_portfolio()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    init_session()
    start_scheduler()

    if st.session_state.get("user") is None:
        render_auth()
    else:
        render_dashboard()


if __name__ == "__main__":
    main()
