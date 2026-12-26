#!/usr/bin/env python3
"""
Day Trader Live v3 PRO — All 12 Skills (All 2,663+ NSE Stocks + US Stocks)
Standard library Python 3.8+ only. Zero pip install, zero API key.

Features:
- Live search across ALL 2,663+ NSE stocks + Yahoo BSE/US live search
- Buy (Long) & Sell (Short) intraday plans
- Stop rules: or_mid, or_outer (or_low/or_high), pct_1, atr_1.5
- Classic Pivot Points (P, R1, R2, S1, S2) + Previous Day High/Low (PDH/PDL)
- Multi-Timeframe Confluence Score (0-100) + Volume Spike Detector
- Real 10,000-replay Time Machine comparing 1R vs 2R vs 3R + Historical Equity Curve
- Sector-wise live NSE scanner (Nifty 50, Bank, IT, Auto, Pharma, FMCG, Metal, Energy)
"""

import concurrent.futures
import datetime
import http.client
import http.server
import json
import math
import os
import random
import socket
import statistics
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

PORT = int(os.environ.get("PORT", "8000"))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UA = "Mozilla/5.0 (compatible; day-trader-live-pro/3.0; +https://github.com/Jakeschincariol/day-trader-skill)"
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

NSE_STOCKS = []

SECTORS = {
    "nifty50": [
        "ADANIENT.NS", "ADANIPORTS.NS", "APOLLOHOSP.NS", "ASIANPAINT.NS", "AXISBANK.NS",
        "BAJAJ-AUTO.NS", "BAJFINANCE.NS", "BAJAJFINSV.NS", "BEL.NS", "BHARTIARTL.NS",
        "BPCL.NS", "BRITANNIA.NS", "CIPLA.NS", "COALINDIA.NS", "DRREDDY.NS",
        "EICHERMOT.NS", "GRASIM.NS", "HCLTECH.NS", "HDFCBANK.NS", "HDFCLIFE.NS",
        "HEROMOTOCO.NS", "HINDALCO.NS", "HINDUNILVR.NS", "ICICIBANK.NS", "INDUSINDBK.NS",
        "INFY.NS", "ITC.NS", "JSWSTEEL.NS", "KOTAKBANK.NS", "LT.NS",
        "M&M.NS", "MARUTI.NS", "NESTLEIND.NS", "NTPC.NS", "ONGC.NS",
        "POWERGRID.NS", "RELIANCE.NS", "SBILIFE.NS", "SBIN.NS", "SHRIRAMFIN.NS",
        "SUNPHARMA.NS", "TATACONSUM.NS", "TATASTEEL.NS", "TCS.NS", "TECHM.NS",
        "TITAN.NS", "TRENT.NS", "ULTRACEMCO.NS", "WIPRO.NS"
    ],
    "bank": [
        "HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS", "KOTAKBANK.NS", "AXISBANK.NS",
        "INDUSINDBK.NS", "BANKBARODA.NS", "PNB.NS", "FEDERALBNK.NS", "IDFCFIRSTB.NS",
        "AUBANK.NS", "BANDHANBNK.NS", "CANBK.NS", "UNIONBANK.NS"
    ],
    "it": [
        "TCS.NS", "INFY.NS", "HCLTECH.NS", "WIPRO.NS", "TECHM.NS",
        "LTIM.NS", "PERSISTENT.NS", "COFORGE.NS", "MPHASIS.NS", "LTTS.NS",
        "OFSS.NS", "TATAELXSI.NS"
    ],
    "auto": [
        "MARUTI.NS", "M&M.NS", "BAJAJ-AUTO.NS", "EICHERMOT.NS", "HEROMOTOCO.NS",
        "TVSMOTOR.NS", "ASHOKLEY.NS", "BHARATFORG.NS", "BALKRISIND.NS", "MRF.NS",
        "MOTHERSON.NS", "TMPV.NS"
    ],
    "pharma": [
        "SUNPHARMA.NS", "CIPLA.NS", "DRREDDY.NS", "DIVISLAB.NS", "LUPIN.NS",
        "AUROPHARMA.NS", "TORNTPHARM.NS", "ALKEM.NS", "BIOCON.NS", "ZYDUSLIFE.NS",
        "GLENMARK.NS", "APOLLOHOSP.NS"
    ],
    "fmcg": [
        "HINDUNILVR.NS", "ITC.NS", "NESTLEIND.NS", "BRITANNIA.NS", "TATACONSUM.NS",
        "DABUR.NS", "GODREJCP.NS", "MARICO.NS", "COLPAL.NS", "VBL.NS", "PIDILITIND.NS"
    ],
    "metal": [
        "TATASTEEL.NS", "HINDALCO.NS", "JSWSTEEL.NS", "VEDL.NS", "COALINDIA.NS",
        "NMDC.NS", "SAIL.NS", "NATIONALUM.NS", "JINDALSTEL.NS", "HINDCOPPER.NS"
    ],
    "energy": [
        "RELIANCE.NS", "ONGC.NS", "NTPC.NS", "POWERGRID.NS", "BPCL.NS",
        "IOC.NS", "GAIL.NS", "ADANIGREEN.NS", "ADANIPOWER.NS", "TATAPOWER.NS",
        "SUZLON.NS", "INOXWIND.NS", "NHPC.NS"
    ]
}


def load_nse_stocks():
    global NSE_STOCKS
    fp = os.path.join(BASE_DIR, "nse_stocks.json")
    if os.path.exists(fp):
        try:
            with open(fp, "r", encoding="utf-8") as f:
                NSE_STOCKS = json.load(f)
        except Exception:
            NSE_STOCKS = []


def http_get(url, timeout=18):
    last_err = None
    for _ in range(3):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": UA, "Accept-Encoding": "identity", "Connection": "close"}
            )
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except (http.client.IncompleteRead, OSError, urllib.error.URLError) as e:
            last_err = e
    raise RuntimeError(f"Network error: {last_err}")


def fetch_yahoo(sym, rng, interval):
    ysym = urllib.parse.quote(sym.upper())
    last_err = None
    for host in ("query2.finance.yahoo.com", "query1.finance.yahoo.com"):
        url = f"https://{host}/v8/finance/chart/{ysym}?range={rng}&interval={interval}"
        try:
            raw = http_get(url)
            doc = json.loads(raw)
            res = (doc.get("chart") or {}).get("result")
            if not res:
                err = (doc.get("chart") or {}).get("error") or {}
                raise RuntimeError(err.get("description") or f"No data for {sym}")
            return res[0]
        except Exception as e:
            last_err = e
    raise RuntimeError(str(last_err))


def fetch_news(sym, limit=6):
    ysym = urllib.parse.quote(sym.upper())
    is_in = sym.upper().endswith((".NS", ".BO"))
    region, lang = ("IN", "en-IN") if is_in else ("US", "en-US")
    url = f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={ysym}&region={region}&lang={lang}"
    try:
        xml_text = http_get(url, timeout=10)
        root = ET.fromstring(xml_text)
        items = []
        for item in root.findall(".//item")[:limit]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub = (item.findtext("pubDate") or "").strip()
            if title:
                items.append({"title": title, "link": link, "pubDate": pub})
        return items
    except Exception:
        return []


def search_stocks(query, limit=18):
    q = (query or "").strip().upper()
    if not q:
        return []
    results, seen = [], set()
    exact, starts, contains = [], [], []
    for item in NSE_STOCKS:
        sym = item["s"].upper()
        base_sym = sym.replace(".NS", "")
        name = item["n"].upper()
        if base_sym == q or sym == q:
            exact.append(item)
        elif base_sym.startswith(q) or name.startswith(q):
            starts.append(item)
        elif q in base_sym or q in name:
            contains.append(item)
    for bucket in (exact, starts, contains):
        for item in bucket:
            if item["s"] not in seen:
                seen.add(item["s"])
                results.append({"symbol": item["s"], "name": item["n"], "exchange": item.get("x", "NSE")})
            if len(results) >= limit:
                break
        if len(results) >= limit:
            break
    try:
        url = f"https://query2.finance.yahoo.com/v1/finance/search?q={urllib.parse.quote(query)}&quotesCount=10&newsCount=0"
        raw = http_get(url, timeout=6)
        quotes = json.loads(raw).get("quotes", [])
        for x in quotes:
            sym = str(x.get("symbol") or "").upper()
            if not sym or sym in seen:
                continue
            qtype = str(x.get("quoteType") or "").upper()
            if qtype not in ("EQUITY", "ETF", "INDEX", ""):
                continue
            exch = "NSE" if sym.endswith(".NS") else ("BSE" if sym.endswith(".BO") else str(x.get("exchange") or "US"))
            name = str(x.get("shortname") or x.get("longname") or sym)
            seen.add(sym)
            results.append({"symbol": sym, "name": name, "exchange": exch})
            if len(results) >= limit + 5:
                break
    except Exception:
        pass
    return results[:limit + 5]


def calc_rsi(closes, n=14):
    if len(closes) < n + 1:
        return None
    gains = [max(0.0, closes[i] - closes[i - 1]) for i in range(1, len(closes))]
    losses = [max(0.0, closes[i - 1] - closes[i]) for i in range(1, len(closes))]
    ag = sum(gains[:n]) / n
    al = sum(losses[:n]) / n
    for i in range(n, len(gains)):
        ag = (ag * (n - 1) + gains[i]) / n
        al = (al * (n - 1) + losses[i]) / n
    return 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)


def calc_atr_bars(bars, n=14):
    if len(bars) < 2:
        return 0.0
    trs, prev = [], None
    for b in bars:
        tr = b["h"] - b["l"]
        if prev is not None:
            tr = max(tr, abs(b["h"] - prev), abs(b["l"] - prev))
        trs.append(tr)
        prev = b["c"]
    use = trs[-n:]
    return sum(use) / len(use) if use else 0.0


def find_setups(closes):
    if len(closes) < 30:
        return [], {}
    last = closes[-1]
    hi20 = max(closes[-21:-1])
    lo20 = min(closes[-21:-1])
    ma20 = sum(closes[-20:]) / 20.0
    ma20_prev = sum(closes[-21:-1]) / 20.0
    ma50 = sum(closes[-50:]) / 50.0 if len(closes) >= 50 else ma20
    run = closes[-6] / closes[-16] - 1.0
    rng5 = (max(closes[-5:]) - min(closes[-5:])) / last
    r = calc_rsi(closes)
    r_prev = calc_rsi(closes[:-1])
    tags = []
    if last > hi20:
        tags.append("breakout_20d")
    if last < lo20:
        tags.append("breakdown_20d")
    if run > 0.10 and rng5 < 0.05:
        tags.append("bull_flag")
    if closes[-2] < ma20_prev and last > ma20:
        tags.append("reclaim_ma20")
    if r is not None and r < 30:
        tags.append("oversold")
    if r_prev is not None and r_prev < 30 and last > closes[-2]:
        tags.append("oversold_bounce")
    if r is not None and r > 70:
        tags.append("overbought")
    return tags, {
        "rsi": round(r, 1) if r is not None else None,
        "ma20": round(ma20, 2),
        "ma50": round(ma50, 2),
        "high20": round(hi20, 2),
        "low20": round(lo20, 2),
    }


def is_indian(sym):
    s = sym.upper()
    return s.endswith(".NS") or s.endswith(".BO")


def market_tz_and_hours(sym):
    if is_indian(sym):
        return IST, 9 * 60 + 15, 75, 72, "IST", "15:20 IST", "₹"
    et = datetime.timezone(datetime.timedelta(hours=-5))
    return et, 9 * 60 + 30, 78, 76, "ET", "15:55 ET", "$"


def parse_intraday(res, tz, open_min, session_bars):
    stamps = res.get("timestamp") or []
    q = ((res.get("indicators") or {}).get("quote") or [{}])[0] or {}
    cols = [q.get(k) or [] for k in ("open", "high", "low", "close", "volume")]
    bars = {}
    for i, ts in enumerate(stamps):
        o, h, l, c, v = [col[i] if i < len(col) else None for col in cols]
        if ts is None or None in (o, h, l, c):
            continue
        ts = int(ts)
        if ts % 300:
            continue
        dt = datetime.datetime.fromtimestamp(ts, tz=tz)
        mins = dt.hour * 60 + dt.minute - open_min
        if mins < 0 or mins >= session_bars * 5:
            continue
        bars[ts] = {
            "date": dt.date().isoformat(),
            "slot": mins // 5,
            "time": dt.strftime("%H:%M"),
            "o": round(float(o), 2), "h": round(float(h), 2),
            "l": round(float(l), 2), "c": round(float(c), 2), "v": int(v or 0)
        }
    days = {}
    for b in sorted(bars.values(), key=lambda x: (x["date"], x["slot"])):
        days.setdefault(b["date"], {})[b["slot"]] = b
    return days


def clock12(mins):
    h, m = divmod(mins, 60)
    return f"{h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def compute_pivots(prev_bar):
    h, l, c = prev_bar["h"], prev_bar["l"], prev_bar["c"]
    p = (h + l + c) / 3.0
    return {
        "pdh": round(h, 2),
        "pdl": round(l, 2),
        "pdc": round(c, 2),
        "p": round(p, 2),
        "r1": round(2 * p - l, 2),
        "r2": round(p + (h - l), 2),
        "s1": round(2 * p - h, 2),
        "s2": round(p - (h - l), 2),
    }


def compute_confluence(side, price, nums, vol_ratio, orb_hit, setups):
    score = 50
    reasons = []
    ma20 = nums.get("ma20")
    ma50 = nums.get("ma50")
    rsi = nums.get("rsi")
    is_long = side == "buy"

    if ma20:
        if (is_long and price > ma20) or (not is_long and price < ma20):
            score += 12
            reasons.append("Price aligned with MA20")
        else:
            score -= 8
    if ma50:
        if (is_long and price > ma50) or (not is_long and price < ma50):
            score += 10
            reasons.append("Price aligned with MA50")
        else:
            score -= 6
    if rsi is not None:
        if is_long and 45 <= rsi <= 68:
            score += 10
            reasons.append(f"Healthy bullish RSI ({rsi})")
        elif not is_long and 32 <= rsi <= 55:
            score += 10
            reasons.append(f"Healthy bearish RSI ({rsi})")
        elif is_long and rsi > 72:
            score -= 8
        elif not is_long and rsi < 28:
            score -= 8
    if vol_ratio >= 1.8:
        score += 12
        reasons.append(f"Volume Surge ({vol_ratio:.1f}x avg)")
    elif vol_ratio >= 1.2:
        score += 6
        reasons.append(f"Above-avg volume ({vol_ratio:.1f}x)")
    if orb_hit:
        score += 10
        reasons.append("15m Opening Range aligned")
    if is_long and any(x in setups for x in ("breakout_20d", "bull_flag", "reclaim_ma20")):
        score += 8
    if not is_long and any(x in setups for x in ("breakdown_20d", "overbought")):
        score += 8

    score = max(0, min(100, int(round(score))))
    label = "STRONG CONFLUENCE" if score >= 75 else ("MODERATE" if score >= 55 else "WEAK / CAUTION")
    return {"score": score, "label": label, "reasons": reasons}


def run_single_tm(pool, full_sessions, entry, stop, target, target_r, kk, flat_slot, session_bars, seed, side, replays=10000):
    is_long = side == "buy"
    risk = (entry - stop) if is_long else (stop - entry)
    if risk <= 0:
        return None
    rng = random.Random(seed)
    outcomes, closes_mc = [], []
    for _ in range(replays):
        p = entry
        oc = None
        for i in range(kk + 1, flat_slot + 1):
            j = min(session_bars - 1, max(1, i + rng.randint(-2, 2)))
            o, h, l, c = rng.choice(pool[j])
            hi, lo, cl = p * h, p * l, p * c
            if oc is None:
                if is_long:
                    if lo <= stop:
                        oc = "stop"
                    elif hi >= target:
                        oc = "target"
                else:
                    if hi >= stop:
                        oc = "stop"
                    elif lo <= target:
                        oc = "target"
            p = cl
        outcomes.append(oc or "close")
        closes_mc.append(p)
    cnt = {x: outcomes.count(x) for x in ("target", "stop", "close")}
    green = sum(1 for o, p in zip(outcomes, closes_mc) if o == "target" or (o == "close" and (p > entry if is_long else p < entry)))
    Rs = [target_r if o == "target" else -1.0 if o == "stop" else (((p - entry) if is_long else (entry - p)) / risk) for o, p in zip(outcomes, closes_mc)]
    srt = sorted(closes_mc)
    pt, ps, pn = cnt["target"] / replays, cnt["stop"] / replays, cnt["close"] / replays
    share = pt / (pt + ps) if (pt + ps) > 0 else 0.0
    even = 1.0 / (1.0 + target_r)
    diff = share - even
    if abs(diff) < 0.05:
        verdict = "Close to a coin flip" if abs(target_r - 1.0) < 0.01 else "Close to break-even"
    elif abs(diff) < 0.15:
        verdict = "Leans toward the target" if diff > 0 else "Leans toward the stop"
    else:
        verdict = "Strongly toward the target" if diff > 0 else "Strongly toward the stop"

    # Real history replay + equity curve
    n_rng = 3
    hist_trades = []
    cum_r = 0.0
    equity_curve = [0.0]
    for d, D in full_sessions:
        oh = max(b["h"] for b in D[:n_rng])
        ol = min(b["l"] for b in D[:n_rng])
        tk = next((i for i in range(n_rng, flat_slot + 1) if (D[i]["c"] > oh if is_long else D[i]["c"] < ol)), None)
        if tk is None:
            continue
        te = round(D[tk]["c"], 2)
        mid = (oh + ol) / 2.0
        ts_stop = (math.floor(mid * 100) / 100.0) if is_long else (math.ceil(mid * 100) / 100.0)
        trisk = (te - ts_stop) if is_long else (ts_stop - te)
        if trisk <= 0 or trisk < te * 0.0005:
            continue
        ttgt = round((te + target_r * trisk) if is_long else (te - target_r * trisk), 2)
        oc = None
        for b in D[tk + 1:flat_slot + 1]:
            if is_long:
                if b["l"] <= ts_stop:
                    oc = "stop"
                    break
                if b["h"] >= ttgt:
                    oc = "target"
                    break
            else:
                if b["h"] >= ts_stop:
                    oc = "stop"
                    break
                if b["l"] <= ttgt:
                    oc = "target"
                    break
        cl = D[flat_slot]["c"]
        R = target_r if oc == "target" else -1.0 if oc == "stop" else (((cl - te) if is_long else (te - cl)) / trisk)
        R = round(R, 3)
        cum_r = round(cum_r + R, 3)
        equity_curve.append(cum_r)
        hist_trades.append({"date": d, "outcome": oc or "close", "R": R})

    return {
        "target_r": target_r,
        "target_price": round(target, 2),
        "replays": replays,
        "seed": seed,
        "pool_sessions": len(full_sessions),
        "low_sample_warning": len(full_sessions) < 20,
        "p_target": round(pt * 100, 1),
        "p_stop": round(ps * 100, 1),
        "p_neither": round(pn * 100, 1),
        "p_green": round(green / replays * 100, 1),
        "median_close": round(srt[len(srt) // 2], 2),
        "p5_close": round(srt[int(0.05 * len(srt))], 2),
        "p95_close": round(srt[int(0.95 * len(srt))], 2),
        "avg_R": round(statistics.mean(Rs), 3),
        "verdict": verdict,
        "hist_triggered": len(hist_trades),
        "hist_target": sum(1 for x in hist_trades if x["outcome"] == "target"),
        "hist_stop": sum(1 for x in hist_trades if x["outcome"] == "stop"),
        "hist_close": sum(1 for x in hist_trades if x["outcome"] == "close"),
        "hist_avg_R": round(statistics.mean(x["R"] for x in hist_trades), 3) if hist_trades else 0.0,
        "hist_cum_R": round(cum_r, 3),
        "equity_curve": equity_curve,
    }


def run_analysis(params):
    raw_sym = (params.get("symbol", ["GRASIM.NS"])[0] or "GRASIM.NS").strip().upper()
    nse_syms = {x["s"] for x in NSE_STOCKS}
    if "." not in raw_sym and (raw_sym + ".NS") in nse_syms:
        sym = raw_sym + ".NS"
    elif "." not in raw_sym and params.get("market", ["IN"])[0].upper() == "IN":
        sym = raw_sym + ".NS"
    else:
        sym = raw_sym

    side = (params.get("side", ["buy"])[0] or "buy").lower()
    if side not in ("buy", "sell"):
        side = "buy"
    is_long = side == "buy"

    capital = max(100.0, float(params.get("capital", ["100000"])[0] or 100000))
    max_loss = max(1.0, float(params.get("max_loss", ["1000"])[0] or 1000))
    pos_cap = max(5.0, min(100.0, float(params.get("pos_cap", ["50"])[0] or 50)))
    cash_buf = max(0.0, min(90.0, float(params.get("cash_buf", ["10"])[0] or 10)))
    target_r = max(0.5, float(params.get("target_r", ["2"])[0] or 2))
    stop_rule = (params.get("stop_rule", ["or_mid"])[0] or "or_mid").lower()
    seed = int(params.get("seed", ["19"])[0] or 19)

    daily_res = fetch_yahoo(sym, "3mo", "1d")
    intra_res = fetch_yahoo(sym, "60d", "5m")
    news = fetch_news(sym)

    meta = daily_res.get("meta") or {}
    tz, open_min, session_bars, flat_slot, tz_label, flat_by, curr = market_tz_and_hours(sym)
    last_price = float(meta.get("regularMarketPrice") or 0.0)
    prev_close = float(meta.get("chartPreviousClose") or meta.get("previousClose") or last_price)
    chg_pct = ((last_price / prev_close - 1) * 100) if prev_close else 0.0

    # Daily bars for scanner, pivots & volume surge
    d_ts = daily_res.get("timestamp") or []
    d_q = ((daily_res.get("indicators") or {}).get("quote") or [{}])[0] or {}
    d_map = {}
    for i, ts in enumerate(d_ts):
        o = (d_q.get("open") or [None])[i] if i < len(d_q.get("open") or []) else None
        h = (d_q.get("high") or [None])[i] if i < len(d_q.get("high") or []) else None
        l = (d_q.get("low") or [None])[i] if i < len(d_q.get("low") or []) else None
        c = (d_q.get("close") or [None])[i] if i < len(d_q.get("close") or []) else None
        v = (d_q.get("volume") or [0])[i] if i < len(d_q.get("volume") or []) else 0
        if None not in (o, h, l, c):
            d = datetime.datetime.fromtimestamp(ts, tz=tz).date()
            d_map[d] = {"d": d.isoformat(), "o": float(o), "h": float(h), "l": float(l), "c": float(c), "v": int(v or 0)}
    d_items = [d_map[k] for k in sorted(d_map)]
    closes = [b["c"] for b in d_items]
    latest_date = d_items[-1]["d"] if d_items else "unknown"
    setups, nums = find_setups(closes)
    pivots = compute_pivots(d_items[-2]) if len(d_items) >= 2 else (compute_pivots(d_items[-1]) if d_items else None)

    vols = [b["v"] for b in d_items[:-1] if b["v"] > 0]
    avg_vol20 = (sum(vols[-20:]) / len(vols[-20:])) if vols else 1.0
    last_vol = d_items[-1]["v"] if d_items else 0
    vol_ratio = round(last_vol / avg_vol20, 2) if avg_vol20 > 0 else 1.0
    vol_surge = vol_ratio >= 1.8

    # Intraday OHLC + ORB
    days = parse_intraday(intra_res, tz, open_min, session_bars)
    if not days:
        raise RuntimeError(f"No 5-minute intraday bars returned for {sym}")

    last_day = sorted(days.keys())[-1]
    ed = days[last_day]
    ed_list = [ed[k] for k in sorted(ed)]
    n_rng = 3
    or_bars = [ed[i] for i in range(n_rng) if i in ed]
    if len(or_bars) < n_rng:
        or_bars = ed_list[:3]
    or_high = round(max(b["h"] for b in or_bars), 2)
    or_low = round(min(b["l"] for b in or_bars), 2)

    kk = next((i for i in sorted(ed) if n_rng <= i <= flat_slot and (ed[i]["c"] > or_high if is_long else ed[i]["c"] < or_low)), None)
    orb_triggered = kk is not None
    if orb_triggered:
        entry = round(ed[kk]["c"], 2)
        entry_time = f"{clock12(open_min + 5 * (kk + 1))} {tz_label}"
    else:
        kk = min(8, max(ed.keys()))
        entry = round(ed[max(ed.keys())]["c"], 2)
        entry_time = f"Last bar ({ed[max(ed.keys())]['time']} {tz_label})"

    atr_val = calc_atr_bars(ed_list[:max(3, kk + 1)], 14)
    if stop_rule == "or_low" or stop_rule == "or_outer":
        raw_stop = or_low if is_long else or_high
    elif stop_rule == "pct_1":
        raw_stop = entry * (0.99 if is_long else 1.01)
    elif stop_rule == "atr_1.5":
        raw_stop = entry - 1.5 * atr_val if is_long else entry + 1.5 * atr_val
    else:
        raw_stop = (or_high + or_low) / 2.0

    stop = (math.floor(raw_stop * 100) / 100.0) if is_long else (math.ceil(raw_stop * 100) / 100.0)
    if (is_long and stop >= entry) or (not is_long and stop <= entry):
        stop = round(entry * (0.99 if is_long else 1.01), 2)

    risk = round(abs(entry - stop), 2)
    target = round((entry + target_r * risk) if is_long else (entry - target_r * risk), 2)

    confluence = compute_confluence(side, last_price, nums, vol_ratio, orb_triggered, setups)

    # Full past sessions for Time Machine (compare 1R, 2R, 3R!)
    full = []
    for d in sorted(days):
        if d >= last_day:
            continue
        s = days[d]
        if len(s) == session_bars:
            full.append((d, [s[i] for i in range(session_bars)]))

    tm = None
    tm_compare = []
    if len(full) >= 5:
        pool = [[] for _ in range(session_bars)]
        for _, D in full:
            for i in range(1, session_bars):
                pc = D[i - 1]["c"]
                pool[i].append((D[i]["o"] / pc, D[i]["h"] / pc, D[i]["l"] / pc, D[i]["c"] / pc))

        for r_mult in (1.0, 2.0, 3.0):
            tgt_r = round((entry + r_mult * risk) if is_long else (entry - r_mult * risk), 2)
            res_r = run_single_tm(pool, full, entry, stop, tgt_r, r_mult, kk, flat_slot, session_bars, seed, side, replays=10000)
            if res_r:
                tm_compare.append(res_r)
        if abs(target_r - 1.0) < 0.01:
            tm = tm_compare[0]
        elif abs(target_r - 2.0) < 0.01:
            tm = tm_compare[1]
        elif abs(target_r - 3.0) < 0.01:
            tm = tm_compare[2]
        else:
            tm = run_single_tm(pool, full, entry, stop, target, target_r, kk, flat_slot, session_bars, seed, side, replays=10000)

    # Budget & Risk
    by_loss = math.floor(max_loss / risk) if risk > 0 else 0
    by_pos = math.floor((capital * pos_cap / 100.0) / entry) if entry > 0 else 0
    by_cash = math.floor((capital * (100.0 - cash_buf) / 100.0) / entry) if entry > 0 else 0
    shares = max(0, min(by_loss, by_pos, by_cash))
    limit_by = "max loss"
    if shares == by_pos and by_pos < by_loss:
        limit_by = "position cap"
    if shares == by_cash and by_cash < min(by_loss, by_pos):
        limit_by = "cash buffer"
    total_risk = round(shares * risk, 2)
    order_val = round(shares * entry, 2)
    atr_pct = round((atr_val / entry * 100), 2) if entry else 0.0
    gap_risk = "HIGH" if atr_pct > 0.9 else ("MEDIUM" if atr_pct > 0.45 else "LOW")

    checks = [
        {"label": "Stop >= 0.05% of entry", "ok": risk >= entry * 0.0005},
        {"label": f"Total risk <= {curr}{max_loss:,.2f}", "ok": total_risk <= max_loss + 0.01},
        {"label": f"R:R ({target_r}R) >= 1.0", "ok": target_r >= 1.0},
        {"label": "Whole shares >= 1", "ok": shares >= 1},
        {"label": "Paper-trading safety ON", "ok": True},
    ]
    risk_verdict = "PASS" if all(c["ok"] for c in checks) else "BLOCK"

    return {
        "symbol": sym,
        "side": side,
        "exchange": meta.get("exchangeName") or ("NSI" if is_indian(sym) else "US"),
        "currency": curr,
        "is_indian": is_indian(sym),
        "last_price": round(last_price, 2),
        "prev_close": round(prev_close, 2),
        "change_pct": round(chg_pct, 2),
        "data_date": latest_date,
        "intraday_date": last_day,
        "scanner": {"setups": setups, "rsi": nums.get("rsi"), "ma20": nums.get("ma20"), "ma50": nums.get("ma50"), "high20": nums.get("high20"), "low20": nums.get("low20"), "vol_ratio": vol_ratio, "vol_surge": vol_surge},
        "pivots": pivots,
        "confluence": confluence,
        "news": news,
        "entry": {"orb_triggered": orb_triggered, "or_low": or_low, "or_high": or_high, "price": entry, "time": entry_time},
        "exit": {"stop": stop, "stop_rule": stop_rule, "target": target, "target_r": target_r, "risk": risk, "atr": round(atr_val, 2), "atr_pct": atr_pct, "gap_risk": gap_risk, "flat_by": flat_by},
        "timemachine": tm,
        "tm_compare": tm_compare,
        "budget": {"shares": shares, "limit_by": limit_by, "total_risk": total_risk, "order_val": order_val},
        "risk": {"verdict": risk_verdict, "checks": checks},
        "broker_ticket": {
            "mode": "PAPER",
            "symbol": sym,
            "qty": str(shares),
            "side": side,
            "type": "limit",
            "time_in_force": "day",
            "limit_price": f"{entry:.2f}",
            "order_class": "bracket",
            "stop_loss": {"stop_price": f"{stop:.2f}"},
            "take_profit": {"limit_price": f"{target:.2f}"},
            "flat_by": flat_by,
            "risk_verdict": risk_verdict,
        },
        "alerts": [
            {"ticker": sym, "kind": "stop", "level": f"{curr}{stop:.2f}"},
            {"ticker": sym, "kind": "target", "level": f"{curr}{target:.2f}"},
            {"ticker": sym, "kind": "time", "level": flat_by},
        ],
        "candles": ed_list,
    }


def scan_one_daily(sym):
    try:
        res = fetch_yahoo(sym, "3mo", "1d")
        meta = res.get("meta") or {}
        d_ts = res.get("timestamp") or []
        d_q = ((res.get("indicators") or {}).get("quote") or [{}])[0] or {}
        bars = {}
        for i, ts in enumerate(d_ts):
            c = (d_q.get("close") or [None])[i] if i < len(d_q.get("close") or []) else None
            v = (d_q.get("volume") or [0])[i] if i < len(d_q.get("volume") or []) else 0
            if c is not None:
                d = datetime.datetime.fromtimestamp(ts, tz=IST).date()
                bars[d] = (float(c), int(v or 0))
        items = sorted(bars.items())
        if len(items) < 30:
            return None
        closes = [c for _, (c, _) in items]
        vols = [v for _, (_, v) in items[:-1] if v > 0]
        avg_v = (sum(vols[-20:]) / len(vols[-20:])) if vols else 1.0
        vol_ratio = round(items[-1][1][1] / avg_v, 2) if avg_v > 0 else 1.0
        tags, nums = find_setups(closes)
        last_p = float(meta.get("regularMarketPrice") or closes[-1])
        prev_p = float(meta.get("chartPreviousClose") or closes[-2])
        return {
            "symbol": sym,
            "price": round(last_p, 2),
            "change_pct": round(((last_p / prev_p - 1) * 100) if prev_p else 0.0, 2),
            "rsi": nums.get("rsi"),
            "ma20": nums.get("ma20"),
            "vol_ratio": vol_ratio,
            "vol_surge": vol_ratio >= 1.8,
            "setups": tags,
            "date": items[-1][0].isoformat(),
        }
    except Exception:
        return None


def scan_sector_live(sector="nifty50"):
    key = (sector or "nifty50").lower()
    symbols = SECTORS.get(key, SECTORS["nifty50"])
    rows = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for r in ex.map(scan_one_daily, symbols):
            if r:
                rows.append(r)
    hits = [r for r in rows if r["setups"] or r["vol_surge"]]
    hits.sort(key=lambda x: (-len(x["setups"]), -(x["vol_ratio"] or 0)))
    return {
        "sector": key,
        "scanned": len(rows),
        "total": len(symbols),
        "as_of": rows[0]["date"] if rows else "unknown",
        "hits": hits,
    }


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"[v3-PRO] {fmt % args}")

    def send_json(self, obj, status=200):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        static_map = {
            "/manifest.json": ("manifest.json", "application/manifest+json; charset=utf-8"),
            "/sw.js": ("sw.js", "application/javascript; charset=utf-8"),
            "/icon-192.png": ("icon-192.png", "image/png"),
            "/icon-512.png": ("icon-512.png", "image/png"),
        }
        if parsed.path in static_map:
            fname, ctype = static_map[parsed.path]
            fp = os.path.join(BASE_DIR, fname)
            if os.path.exists(fp):
                with open(fp, "rb") as f:
                    body = f.read()
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

        if parsed.path in ("/", "/index.html"):
            fp = os.path.join(BASE_DIR, "index.html")
            with open(fp, "rb") as f:
                body = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/api/search":
            params = urllib.parse.parse_qs(parsed.query)
            q = (params.get("q", [""])[0] or "").strip()
            self.send_json({"query": q, "total_nse": len(NSE_STOCKS), "results": search_stocks(q)})
            return

        if parsed.path == "/api/nse-count":
            self.send_json({"count": len(NSE_STOCKS), "sectors": list(SECTORS.keys())})
            return

        if parsed.path == "/api/analyze":
            try:
                params = urllib.parse.parse_qs(parsed.query)
                self.send_json(run_analysis(params))
            except Exception as e:
                self.send_json({"error": str(e)}, status=400)
            return

        if parsed.path in ("/api/scan-nifty", "/api/scan-sector"):
            try:
                params = urllib.parse.parse_qs(parsed.query)
                sector = (params.get("sector", ["nifty50"])[0] or "nifty50").lower()
                self.send_json(scan_sector_live(sector))
            except Exception as e:
                self.send_json({"error": str(e)}, status=500)
            return

        self.send_response(404)
        self.end_headers()


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "YOUR-PC-IP"


if __name__ == "__main__":
    load_nse_stocks()
    ip = get_local_ip()
    print("=" * 64)
    print(f"  DAY TRADER LIVE v3 PRO ({len(NSE_STOCKS)} NSE + US Stocks)")
    print(f"  Desktop browser : http://localhost:{PORT}")
    print(f"  Mobile (Wi-Fi)  : http://{ip}:{PORT}")
    print("=" * 64)
    srv = http.server.ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
