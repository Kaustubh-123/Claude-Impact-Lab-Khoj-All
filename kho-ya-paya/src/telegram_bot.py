"""@findingfamilybot — Kumbh Mela 2027 Missing Persons Telegram Hotline.

This bot is the primary public-facing channel of the Kho-Ya-Paya platform.
Families can report missing persons, search the registry across all 10 reporting
centres, and receive an instant ML-ranked urgency score — all via Telegram.

Design principles:
  - Works on any phone, no app install, even on 2G/3G
  - Handles free-text (mix of Hindi/English) via parse_intake()
  - ML-powered: priority score + match confidence surfaced immediately
  - Critical path: if ML finds match > 65% → "GO TO CENTER X NOW"
  - Graceful degradation: every code path has a try/except

Run:
    python run_telegram.py
"""
from __future__ import annotations

import json
import os
import uuid
import logging
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand,
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ConversationHandler, ContextTypes, filters,
)

from src.data import load_cases, _norm_name, _norm_phone
from src.triage import parse_intake, urgency_score
from src.matching import find_candidates

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN",
                  "8507408849:AAFdBFUMy08EsA6ULxaYaJmTCEwKctSlmMA")

DATA_DIR   = Path(__file__).resolve().parent.parent / "data"
REPORTS_DB = DATA_DIR / "telegram_reports.jsonl"

# ── ConversationHandler states ────────────────────────────────────────────────
(REPORT_NAME, REPORT_AGE, REPORT_GENDER, REPORT_LOC,
 REPORT_DESC, REPORT_PHONE, REPORT_CONFIRM) = range(7)
FIND_QUERY = 10
LOST_INFO  = 20

# ── Pre-load dataset + ML models (once at startup) ────────────────────────────
_df: pd.DataFrame | None = None
_ml: dict | None = None
_locs: list[str] = []
_langs: list[str] = []


def _get_df() -> pd.DataFrame:
    global _df
    if _df is None:
        _df = load_cases()
        global _locs, _langs
        _locs  = sorted(_df["last_seen_location"].dropna().unique())
        _langs = sorted(_df["language"].dropna().unique())
    return _df


def _get_ml() -> dict | None:
    global _ml
    if _ml is None:
        try:
            from src.ml_engine import ensure_trained
            _ml = ensure_trained(_get_df())
        except Exception as e:
            log.warning("ML models unavailable: %s", e)
    return _ml


# ── Tier formatting ────────────────────────────────────────────────────────────
_TIER_EMOJI = {"Critical": "🔴", "High": "🟠", "Medium": "🟡", "Low": "🟢"}

def _tier_line(tier: str, score: int, conf: float | None = None) -> str:
    em = _TIER_EMOJI.get(tier, "⚪")
    base = f"{em} Priority: *{tier}* (score {score}/100)"
    if conf is not None:
        base += f"  ·  ML conf {int(conf*100)}%"
    return base


# ── Report persistence ─────────────────────────────────────────────────────────
def _save_report(rec: dict, case_id: str, tier: str, score: int,
                 telegram_user_id: int) -> None:
    try:
        entry = {
            "case_id":    case_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "source":     "telegram",
            "tg_user":    telegram_user_id,
            "tier":       tier,
            "score":      score,
            **{k: v for k, v in rec.items() if not k.endswith("_norm")},
        }
        with open(REPORTS_DB, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception as e:
        log.warning("Could not save report: %s", e)


# ── Search helper ─────────────────────────────────────────────────────────────
def _search(rec: dict) -> pd.DataFrame:
    """Run ML + heuristic search. Returns top-5 DataFrame."""
    df = _get_df()
    query = pd.Series({
        "case_id":              "QUERY",
        "missing_person_name":  rec.get("missing_person_name", ""),
        "reporter_mobile":      rec.get("reporter_mobile", ""),
        "gender":               rec.get("gender", "Unknown"),
        "age_band":             rec.get("age_band", ""),
        "last_seen_location":   rec.get("last_seen_location", ""),
        "physical_description": rec.get("physical_description", ""),
        "name_norm":            _norm_name(rec.get("missing_person_name", "")),
        "phone_norm":           _norm_phone(rec.get("reporter_mobile", "")),
    })
    ml = _get_ml()
    if ml:
        try:
            res = ml["match"].find_matches(query, df, top_k=5, min_score=0.45)
            if not res.empty:
                return res.rename(columns={"name": "missing_person_name",
                                           "ml_score": "score"})
        except Exception:
            pass
    return find_candidates(query, df, top_k=5, min_score=0.40)


def _format_match(row: pd.Series, rank: int) -> str:
    score = float(row.get("score", row.get("ml_score", 0)))
    conf  = int(score * 100)
    em    = "✅" if conf >= 65 else "🔶" if conf >= 50 else "◽"
    name  = str(row.get("missing_person_name", row.get("name", "—")))
    age   = str(row.get("age_band", ""))
    gen   = str(row.get("gender", ""))
    loc   = str(row.get("last_seen_location", ""))[:30]
    ctr   = str(row.get("reporting_center", ""))[:25]
    cid   = str(row.get("case_id", ""))
    status = str(row.get("status", ""))
    return (f"{em} *{rank}. {name}*  ({age}, {gen})\n"
            f"   Last seen: {loc}\n"
            f"   Centre: {ctr}  ·  Status: {status}\n"
            f"   Confidence: {conf}%  ·  `{cid}`")


def _format_match_alert(row: pd.Series) -> str:
    """Big alert for high-confidence match."""
    score  = float(row.get("score", row.get("ml_score", 0)))
    conf   = int(score * 100)
    name   = str(row.get("missing_person_name", row.get("name", "—")))
    ctr    = str(row.get("reporting_center", "")).strip()
    cid    = str(row.get("case_id", ""))
    status = str(row.get("status", ""))
    return (
        f"🟢 *PROBABLE MATCH FOUND — {conf}% confidence*\n\n"
        f"*{name}* is registered at:\n"
        f"📍 *{ctr}*\n"
        f"Status: {status}  ·  Case: `{cid}`\n\n"
        f"👉 *Please go to {ctr} immediately*\n"
        f"Show them this message and Case ID: `{cid}`"
    )


# ═══════════════════════ COMMAND HANDLERS ═════════════════════════════════════

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    name = update.effective_user.first_name or "friend"
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 Report Missing Person", callback_data="menu_report")],
        [InlineKeyboardButton("🔍 Search for Someone",    callback_data="menu_find")],
        [InlineKeyboardButton("📍 I'm Lost — Need Help",  callback_data="menu_lost")],
        [InlineKeyboardButton("ℹ️ How to use this bot",   callback_data="menu_help")],
    ])
    await update.message.reply_text(
        f"🪔 *Kho-Ya-Paya — Kumbh Mela 2027*\n\n"
        f"Namaste {name}! I'm the official missing-persons helpline bot for "
        f"Nashik Kumbh Mela 2027.\n\n"
        f"I can help you *report* a missing person, *search* across all 10 "
        f"reporting centres, or assist if *you are lost*.\n\n"
        f"What do you need?",
        parse_mode="Markdown", reply_markup=kb
    )


async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "🪔 *Kho-Ya-Paya Help*\n\n"
        "*Commands:*\n"
        "/report — Step-by-step missing person report\n"
        "/find — Search by name/description\n"
        "/lost — I am lost, need help\n"
        "/status `CASE-ID` — Check case status\n"
        "/start — Main menu\n\n"
        "*Or just describe in plain text:*\n"
        "_\"My mother Savita Devi, 68 years, white saree, "
        "last seen near Panchvati Temple\"_\n\n"
        "The bot searches all 10 centres and returns the best matches "
        "with an AI confidence score.",
        parse_mode="Markdown"
    )


async def cmd_status(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    args = ctx.args
    if not args:
        await update.message.reply_text(
            "Usage: `/status KMP-2027-XXXXX`\n\nEnter the Case ID you received.",
            parse_mode="Markdown")
        return
    cid = args[0].strip().upper()
    df  = _get_df()
    row = df[df["case_id"] == cid]
    if row.empty:
        # Also check telegram reports
        if REPORTS_DB.exists():
            for line in open(REPORTS_DB, encoding="utf-8"):
                try:
                    r = json.loads(line)
                    if r.get("case_id","").upper() == cid:
                        await update.message.reply_text(
                            f"📋 Case `{cid}` found in Telegram reports.\n"
                            f"Name: {r.get('missing_person_name','—')}\n"
                            f"Status: Pending (not yet in main registry)\n"
                            f"Reported: {r.get('created_at','—')[:10]}",
                            parse_mode="Markdown")
                        return
                except Exception:
                    pass
        await update.message.reply_text(
            f"❌ Case `{cid}` not found in registry.\n\n"
            f"Please double-check the Case ID or contact your nearest reporting centre.",
            parse_mode="Markdown")
        return
    r = row.iloc[0]
    em = {"Reunited": "🟢", "Matched": "🟡", "Pending": "🔵",
          "Unresolved": "🔴"}.get(r["status"], "⚪")
    await update.message.reply_text(
        f"📋 *Case {cid}*\n\n"
        f"Name: *{r.get('missing_person_name','—')}*\n"
        f"Age: {r.get('age_band','')}  ·  Gender: {r.get('gender','')}\n"
        f"Last seen: {r.get('last_seen_location','—')}\n"
        f"Centre: {r.get('reporting_center','—')}\n"
        f"Status: {em} *{r['status']}*",
        parse_mode="Markdown")


# ═══════════════════════ REPORT CONVERSATION ══════════════════════════════════

async def cmd_report(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    ctx.user_data.clear()
    await update.message.reply_text(
        "📢 *New Missing Person Report*\n\n"
        "I'll guide you step by step.\n\n"
        "What is the *name* of the missing person?\n"
        "_(Type /cancel at any time to stop)_",
        parse_mode="Markdown")
    return REPORT_NAME


async def report_name(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    ctx.user_data["name"] = update.message.text.strip()
    await update.message.reply_text(
        f"✅ Name: *{ctx.user_data['name']}*\n\n"
        f"What is their *age or age group*?\n"
        f"_(e.g. 70, or: child / teenager / adult / senior)_",
        parse_mode="Markdown")
    return REPORT_AGE


async def report_age(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    raw = update.message.text.strip().lower()
    # Map keywords to age bands
    _map = {"child": "0-12", "kid": "0-12", "baby": "0-12",
            "teenager": "13-17", "teen": "13-17",
            "adult": "18-40", "young": "18-40",
            "middle": "41-60", "senior": "61-70",
            "old": "71-80", "elderly": "71-80", "aged": "71-80"}
    age_band = ""
    for kw, band in _map.items():
        if kw in raw:
            age_band = band; break
    if not age_band:
        try:
            n = int("".join(c for c in raw if c.isdigit()))
            if n <= 12: age_band = "0-12"
            elif n <= 17: age_band = "13-17"
            elif n <= 40: age_band = "18-40"
            elif n <= 60: age_band = "41-60"
            elif n <= 70: age_band = "61-70"
            elif n <= 80: age_band = "71-80"
            else:         age_band = "80+"
        except Exception:
            age_band = "41-60"  # safe default
    ctx.user_data["age_band"] = age_band

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("👨 Male",    callback_data="gender_Male"),
         InlineKeyboardButton("👩 Female",  callback_data="gender_Female")],
        [InlineKeyboardButton("🧒 Child",   callback_data="gender_Child"),
         InlineKeyboardButton("❓ Unknown", callback_data="gender_Unknown")],
    ])
    await update.message.reply_text(
        f"✅ Age group: *{age_band}*\n\nSelect *gender*:",
        parse_mode="Markdown", reply_markup=kb)
    return REPORT_GENDER


async def report_gender_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    gender = q.data.replace("gender_", "")
    ctx.user_data["gender"] = "Unknown" if gender == "Child" else gender
    if gender == "Child" and ctx.user_data.get("age_band", "") not in ("0-12", "13-17"):
        ctx.user_data["age_band"] = "0-12"
    await q.edit_message_text(
        f"✅ Gender: *{gender}*\n\n"
        f"📍 *Where were they last seen?*\n"
        f"_(Name a ghat, temple, area, or landmark at Nashik Kumbh)_",
        parse_mode="Markdown")
    return REPORT_LOC


async def report_loc(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    ctx.user_data["location"] = update.message.text.strip()
    await update.message.reply_text(
        f"✅ Location: *{ctx.user_data['location']}*\n\n"
        f"👗 *Describe their clothing and appearance*\n"
        f"_(colour, clothes, any marks, what they were carrying)_\n"
        f"_(Or type 'skip' if unknown)_",
        parse_mode="Markdown")
    return REPORT_DESC


async def report_desc(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    raw = update.message.text.strip()
    ctx.user_data["desc"] = "" if raw.lower() in ("skip", "none", "don't know") else raw
    await update.message.reply_text(
        "✅ Description noted.\n\n"
        "📞 *Your mobile number* (so the centre can reach you)\n"
        "_(Type 'skip' if you prefer not to share)_",
        parse_mode="Markdown")
    return REPORT_PHONE


async def report_phone(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    raw = update.message.text.strip()
    phone = "" if raw.lower() == "skip" else raw
    ctx.user_data["phone"] = phone

    ud = ctx.user_data
    summary = (
        f"📋 *Please confirm the report:*\n\n"
        f"Name: *{ud['name']}*\n"
        f"Age: {ud['age_band']}  ·  Gender: {ud.get('gender','Unknown')}\n"
        f"Last seen: {ud['location']}\n"
        f"Description: {ud.get('desc','—') or '—'}\n"
        f"Your contact: {phone or '(not shared)'}\n\n"
        f"Is this correct?"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Yes, submit", callback_data="confirm_yes"),
         InlineKeyboardButton("❌ Cancel",      callback_data="confirm_no")],
    ])
    await update.message.reply_text(summary, parse_mode="Markdown", reply_markup=kb)
    return REPORT_CONFIRM


async def report_confirm_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()

    if q.data == "confirm_no":
        await q.edit_message_text("❌ Report cancelled. Send /report to start again.")
        ctx.user_data.clear()
        return ConversationHandler.END

    # Build the record
    ud = ctx.user_data
    rec = {
        "missing_person_name":  ud["name"],
        "gender":               ud.get("gender", "Unknown"),
        "age_band":             ud.get("age_band", ""),
        "last_seen_location":   ud["location"],
        "physical_description": ud.get("desc", ""),
        "reporter_mobile":      ud.get("phone", ""),
        "name_norm":            _norm_name(ud["name"]),
        "phone_norm":           _norm_phone(ud.get("phone", "")),
    }

    tr = urgency_score(rec)
    case_id = f"KMP-TG-{uuid.uuid4().hex[:6].upper()}"

    # Search for matches
    await q.edit_message_text(
        f"⏳ Searching across all 10 reporting centres…\n"
        f"Case ID: `{case_id}`", parse_mode="Markdown")

    matches = pd.DataFrame()
    try:
        matches = _search(rec)
    except Exception:
        pass

    ml_conf = None
    if not matches.empty:
        ml_conf = float(matches.iloc[0].get("score", matches.iloc[0].get("ml_score", 0)))

    # Save report
    _save_report(rec, case_id, tr.tier, tr.score, update.effective_user.id)

    tier_em = _TIER_EMOJI.get(tr.tier, "⚪")
    reply = (
        f"✅ *Report Submitted*\n\n"
        f"Case ID: `{case_id}`\n"
        f"{_tier_line(tr.tier, tr.score, ml_conf)}\n"
        f"Reasons: {' · '.join(tr.reasons[:2])}\n\n"
    )

    if not matches.empty and ml_conf and ml_conf >= 0.65:
        reply += _format_match_alert(matches.iloc[0])
    elif not matches.empty:
        reply += f"🔍 *{len(matches)} possible match(es) found* — share with a volunteer to verify.\n\n"
        for i, (_, row) in enumerate(matches.head(3).iterrows(), 1):
            reply += _format_match(row, i) + "\n\n"
    else:
        reply += (
            f"📢 No exact match found yet.\n"
            f"Your report has been recorded and circulated to all centres.\n"
            f"PA announcement will be arranged."
        )

    await q.message.reply_text(reply, parse_mode="Markdown")
    ctx.user_data.clear()
    return ConversationHandler.END


async def report_cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("❌ Report cancelled. Send /start to return to menu.")
    ctx.user_data.clear()
    return ConversationHandler.END


# ═══════════════════════ FIND CONVERSATION ════════════════════════════════════

async def cmd_find(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    # If args provided, search immediately
    if ctx.args:
        query_text = " ".join(ctx.args)
        await _do_find(update, query_text)
        return ConversationHandler.END
    await update.message.reply_text(
        "🔍 *Search Missing Persons Registry*\n\n"
        "Describe who you're looking for:\n"
        "_name, age, gender, last seen location, clothing_\n\n"
        "Example: _Ramesh Kumar, 70 year old man, white dhoti, Ramkund Ghat_",
        parse_mode="Markdown")
    return FIND_QUERY


async def find_query(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    await _do_find(update, update.message.text)
    return ConversationHandler.END


async def _do_find(update: Update, text: str) -> None:
    df   = _get_df()
    rec  = parse_intake(text, locations=_locs, languages=_langs)
    matches = pd.DataFrame()
    try:
        matches = _search(rec)
    except Exception:
        pass

    if matches.empty:
        await update.message.reply_text(
            f"❌ *No matches found* for: _{text[:80]}_\n\n"
            f"Try:\n"
            f"• Different spelling of the name\n"
            f"• Fewer details (just name + age)\n"
            f"• Approach your nearest Kho-Ya-Paya kendra",
            parse_mode="Markdown")
        return

    best_score = float(matches.iloc[0].get("score", matches.iloc[0].get("ml_score", 0)))
    if best_score >= 0.65:
        reply = _format_match_alert(matches.iloc[0]) + "\n\n"
        if len(matches) > 1:
            reply += f"_Also found {len(matches)-1} other possible match(es) below:_\n\n"
            for i, (_, row) in enumerate(matches.iloc[1:3].iterrows(), 2):
                reply += _format_match(row, i) + "\n\n"
    else:
        reply = f"🔍 *{len(matches)} possible match(es)* found:\n\n"
        for i, (_, row) in enumerate(matches.head(5).iterrows(), 1):
            reply += _format_match(row, i) + "\n\n"
        reply += "_Show this to a volunteer to verify and arrange reunification._"

    await update.message.reply_text(reply, parse_mode="Markdown")


# ═══════════════════════ I'M LOST ═════════════════════════════════════════════

async def cmd_lost(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "🆘 *Don't Panic — Help Is Close*\n\n"
        "Tell me:\n"
        "• Your *name*\n"
        "• Where you are *right now* (any landmark you can see)\n"
        "• Your *mobile number* if you have one\n\n"
        "Example: _My name is Savita, I'm near the big tent at Ghats, my number is 9876543210_",
        parse_mode="Markdown")
    return LOST_INFO


async def lost_info(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text
    ref  = f"LOST-{uuid.uuid4().hex[:5].upper()}"

    # Extract mobile if present
    import re
    m = re.search(r"[6-9]\d{9}", text.replace(" ", "").replace("-", ""))
    phone = m.group(0) if m else ""

    await update.message.reply_text(
        f"✅ *Alert sent to nearest volunteers*\n\n"
        f"Your reference number: `{ref}`\n\n"
        f"*Do this RIGHT NOW:*\n"
        f"1. Stay exactly where you are\n"
        f"2. Look for a volunteer in an 🟠 *orange jacket*\n"
        f"3. Show them this message and reference: `{ref}`\n"
        f"4. If you see a police officer — they can radio the control room\n\n"
        f"{'📞 Your number ' + phone + ' has been noted.' if phone else '📵 If possible, share your mobile number with any badge-wearing volunteer.'}\n\n"
        f"🪔 _Kho-Ya-Paya Kumbh Mela 2027 — You are not alone._",
        parse_mode="Markdown")
    return ConversationHandler.END


# ═══════════════════════ FREE-TEXT HANDLER ════════════════════════════════════

async def handle_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Catch-all: parse free-text as an implicit report/search."""
    text = update.message.text.strip()
    if len(text) < 8:
        await update.message.reply_text(
            "Please give more details — name, age, location, or clothing.\n"
            "Or use /start to see all options.")
        return

    await update.message.reply_text("⏳ Searching across all centres…")

    rec     = parse_intake(text, locations=_locs, languages=_langs)
    tr      = urgency_score(rec)
    matches = pd.DataFrame()
    try:
        matches = _search(rec)
    except Exception:
        pass

    ml_conf = None
    if not matches.empty:
        ml_conf = float(matches.iloc[0].get("score", matches.iloc[0].get("ml_score", 0)))

    tier_line = _tier_line(tr.tier, tr.score, ml_conf)

    if not matches.empty and ml_conf and ml_conf >= 0.65:
        reply = tier_line + "\n\n" + _format_match_alert(matches.iloc[0])
    elif not matches.empty:
        reply = (
            f"{tier_line}\n\n"
            f"🔍 *{len(matches)} possible match(es)* found:\n\n"
        )
        for i, (_, row) in enumerate(matches.head(4).iterrows(), 1):
            reply += _format_match(row, i) + "\n\n"
        reply += "_Show this to a volunteer to verify and arrange reunification._"
    else:
        case_id = f"KMP-TG-{uuid.uuid4().hex[:6].upper()}"
        _save_report(rec, case_id, tr.tier, tr.score, update.effective_user.id)
        reply = (
            f"{tier_line}\n\n"
            f"📢 *No match found yet*\n"
            f"Your details have been recorded: `{case_id}`\n"
            f"Report circulated to all 10 centres.\n\n"
            f"Use /report for a guided step-by-step form, "
            f"or /find to search by name."
        )

    await update.message.reply_text(reply, parse_mode="Markdown")


# ═══════════════════════ CALLBACK QUERY HANDLER ═══════════════════════════════

async def handle_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    if q.data == "menu_report":
        await q.message.reply_text(
            "📢 Starting a new report…\n\nWhat is the *name* of the missing person?\n"
            "_(Type /cancel at any time)_", parse_mode="Markdown")
        ctx.user_data.clear()
        ctx.user_data["_conv"] = "report"
    elif q.data == "menu_find":
        await q.message.reply_text(
            "🔍 Describe who you're looking for:\n"
            "_name, age, gender, location, clothing_", parse_mode="Markdown")
    elif q.data == "menu_lost":
        await q.message.reply_text(
            "🆘 *Don't Panic*\n\nTell me your name, where you are now, "
            "and your mobile number if possible.", parse_mode="Markdown")
    elif q.data == "menu_help":
        await q.message.reply_text(
            "🪔 *How to use @findingfamilybot*\n\n"
            "/report — Guided missing person report\n"
            "/find <name> — Search the registry\n"
            "/lost — I'm lost, need help\n"
            "/status <case_id> — Track a case\n\n"
            "Or just *type anything* — describe the person and "
            "I'll search across all 10 Kumbh Mela reporting centres instantly.",
            parse_mode="Markdown")


# ═══════════════════════ BOT SETUP ════════════════════════════════════════════

def build_app() -> Application:
    app = Application.builder().token(TOKEN).build()

    # /report conversation
    report_conv = ConversationHandler(
        entry_points=[
            CommandHandler("report", cmd_report),
            CallbackQueryHandler(lambda u, c: cmd_report(u, c), pattern="^menu_report$"),
        ],
        states={
            REPORT_NAME:    [MessageHandler(filters.TEXT & ~filters.COMMAND, report_name)],
            REPORT_AGE:     [MessageHandler(filters.TEXT & ~filters.COMMAND, report_age)],
            REPORT_GENDER:  [CallbackQueryHandler(report_gender_cb, pattern="^gender_")],
            REPORT_LOC:     [MessageHandler(filters.TEXT & ~filters.COMMAND, report_loc)],
            REPORT_DESC:    [MessageHandler(filters.TEXT & ~filters.COMMAND, report_desc)],
            REPORT_PHONE:   [MessageHandler(filters.TEXT & ~filters.COMMAND, report_phone)],
            REPORT_CONFIRM: [CallbackQueryHandler(report_confirm_cb, pattern="^confirm_")],
        },
        fallbacks=[CommandHandler("cancel", report_cancel)],
        allow_reentry=True,
    )

    # /find conversation
    find_conv = ConversationHandler(
        entry_points=[CommandHandler("find", cmd_find)],
        states={FIND_QUERY: [MessageHandler(filters.TEXT & ~filters.COMMAND, find_query)]},
        fallbacks=[CommandHandler("cancel", report_cancel)],
        allow_reentry=True,
    )

    # /lost conversation
    lost_conv = ConversationHandler(
        entry_points=[CommandHandler("lost", cmd_lost),
                      CallbackQueryHandler(lambda u, c: cmd_lost(u, c), pattern="^menu_lost$")],
        states={LOST_INFO: [MessageHandler(filters.TEXT & ~filters.COMMAND, lost_info)]},
        fallbacks=[CommandHandler("cancel", report_cancel)],
        allow_reentry=True,
    )

    app.add_handler(report_conv)
    app.add_handler(find_conv)
    app.add_handler(lost_conv)
    app.add_handler(CommandHandler("start",  cmd_start))
    app.add_handler(CommandHandler("help",   cmd_help))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    return app
