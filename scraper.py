"""
Scraper for mytime.target.com (UKG/Kronos Workforce Dimensions).
"""
import asyncio
import re
import random
import subprocess
from datetime import datetime
from pathlib import Path

from playwright.async_api import async_playwright, TimeoutError as PWTimeout

MYTIME_URL = "https://mytime.target.com"


def _parse_time(raw: str) -> str | None:
    raw = raw.strip().upper()
    for fmt in ("%I:%M %p", "%I:%M%p", "%H:%M"):
        try:
            return datetime.strptime(raw, fmt).strftime("%H:%M")
        except ValueError:
            continue
    return None


def _parse_date(raw: str) -> str | None:
    raw = raw.strip()
    year = datetime.now().year
    for fmt in ("%m/%d/%Y", "%m/%d/%y", "%m/%d"):
        try:
            d = datetime.strptime(raw, fmt)
            if fmt == "%m/%d":
                d = d.replace(year=year)
            return d.strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def _hours(start: str, end: str) -> float:
    s = datetime.strptime(start, "%H:%M")
    e = datetime.strptime(end, "%H:%M")
    diff = (e - s).seconds / 3600
    return diff if diff > 0 else diff + 24


def _extract_from_text(text: str) -> list[dict]:
    shifts = []
    date_re = re.compile(r'\b(\d{1,2}/\d{1,2}(?:/\d{2,4})?)\b')
    time_re = re.compile(r'\b(\d{1,2}:\d{2}\s*[AaPp][Mm])\b')
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for line in lines:
        dates = date_re.findall(line)
        times = time_re.findall(line)
        if not dates or len(times) < 2:
            continue
        date = _parse_date(dates[0])
        start = _parse_time(times[0])
        end = _parse_time(times[1])
        if date and start and end:
            shifts.append({
                "date": date,
                "start_time": start,
                "end_time": end,
                "hours": _hours(start, end),
                "department": "",
            })
    return shifts


async def _scrape(employee_number: str, password: str, debug: bool) -> list[dict]:
    profile_dir = Path.home() / ".local" / "share" / "target-agent" / "browser-profile"
    profile_dir.mkdir(parents=True, exist_ok=True)

    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            str(profile_dir),
            headless=not debug,
            viewport={"width": 1280, "height": 800},
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="en-US",
            timezone_id="America/Chicago",
            args=["--disable-blink-features=AutomationControlled"],
            ignore_default_args=["--enable-automation"],
        )
        await ctx.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        page = await ctx.new_page()

        async def human_fill(selector: str, text: str):
            await page.click(selector, timeout=5_000)
            await asyncio.sleep(random.uniform(0.3, 0.6))
            for char in text:
                await page.keyboard.type(char)
                await asyncio.sleep(random.uniform(0.05, 0.18))

        # ── 1. Login ──────────────────────────────────────────────────────────
        await page.goto(MYTIME_URL, wait_until="domcontentloaded", timeout=30_000)
        await page.wait_for_load_state("networkidle", timeout=30_000)
        await asyncio.sleep(random.uniform(1.0, 2.0))

        for sel in ['[name="username"]', '[id="username"]', 'input[type="text"]']:
            try:
                await human_fill(sel, employee_number)
                break
            except Exception:
                continue

        await asyncio.sleep(random.uniform(0.4, 0.9))

        for sel in ['[name="password"]', '[id="password"]', 'input[type="password"]']:
            try:
                await human_fill(sel, password)
                break
            except Exception:
                continue

        await asyncio.sleep(random.uniform(0.3, 0.7))

        for sel in ['button[type="submit"]', 'input[type="submit"]',
                    'button:has-text("Sign In")', 'button:has-text("Log In")',
                    '[data-automation-id="signIn"]']:
            try:
                await page.click(sel, timeout=3_000)
                break
            except Exception:
                continue

        await page.wait_for_load_state("networkidle", timeout=30_000)

        # ── 1b. 2FA ───────────────────────────────────────────────────────────
        try:
            await page.wait_for_selector('text=2nd Step Verification', timeout=5_000)

            sms_clicked = False
            for sms_sel in [
                'li:has-text("SMS")', 'button:has-text("SMS")', 'tr:has-text("SMS")',
                'a:has-text("SMS")', '[role="button"]:has-text("SMS")',
                '[role="listitem"]:has-text("SMS")', '[class*="row"]:has-text("SMS")',
                '[class*="option"]:has-text("SMS")', '[class*="item"]:has-text("SMS")',
            ]:
                try:
                    await page.click(sms_sel, timeout=2_000)
                    sms_clicked = True
                    print("\n📱 SMS selected — code sent to your phone.")
                    break
                except Exception:
                    continue

            if not sms_clicked:
                try:
                    await page.evaluate("""
                        const all = [...document.querySelectorAll('*')];
                        const sms = all.find(el =>
                            el.children.length <= 3 &&
                            el.innerText &&
                            el.innerText.trim().startsWith('SMS')
                        );
                        if (sms) sms.click();
                    """)
                    print("\n📱 SMS selected (JS fallback).")
                    await asyncio.sleep(1)
                except Exception:
                    print("\n⚠ Could not click SMS automatically.")
                    input("   Click SMS manually in the browser, then press Enter...")

            await page.wait_for_load_state("networkidle", timeout=15_000)
            await asyncio.sleep(1)

            for sel in [
                'input[name="otpCode"]', 'input[name="otp"]',
                'input[placeholder*="code" i]', 'input[placeholder*="verification" i]',
                'input[type="tel"]', 'input[type="number"]', 'input[type="text"]',
            ]:
                try:
                    await page.wait_for_selector(sel, timeout=5_000)
                    await page.evaluate("window.blur()")
                    subprocess.run(["xdotool", "getactivewindow", "windowminimize"], check=False)
                    print("\n" + "="*50)
                    print("  📱 CHECK YOUR TEXTS — SMS code sent!")
                    print("="*50)
                    code = input("  >>> Type code here and press Enter: ").strip()
                    await page.fill(sel, code, timeout=3_000)
                    for submit in ['button[type="submit"]', 'button:has-text("Verify")',
                                   'button:has-text("Submit")', 'button:has-text("Continue")',
                                   'input[type="submit"]']:
                        try:
                            await page.click(submit, timeout=3_000)
                            break
                        except Exception:
                            continue
                    await page.wait_for_load_state("networkidle", timeout=30_000)
                    break
                except PWTimeout:
                    continue

        except PWTimeout:
            pass

        # ── 2. Navigate to schedule ───────────────────────────────────────────
        for sel in ['text=My Schedule', 'text=Schedule',
                    'a[href*="schedule"]', '[data-automation-id*="schedule"]']:
            try:
                await page.click(sel, timeout=4_000)
                await page.wait_for_load_state("networkidle", timeout=15_000)
                break
            except Exception:
                continue

        await asyncio.sleep(2)

        # ── 3. Extract shifts ─────────────────────────────────────────────────
        shifts = []
        for sel in ['.schedule-shift', '[class*="ShiftCard"]', '[class*="shift-row"]',
                    '[data-automation-id*="shift"]', 'tr[class*="schedule"]']:
            rows = await page.query_selector_all(sel)
            if rows:
                for row in rows:
                    text = await row.inner_text()
                    shifts.extend(_extract_from_text(text))
                break

        if not shifts:
            text = await page.inner_text("body")
            shifts = _extract_from_text(text)

        await ctx.close()

        seen = set()
        unique = []
        for s in shifts:
            key = (s["date"], s["start_time"])
            if key not in seen:
                seen.add(key)
                unique.append(s)
        return unique


def sync_schedule(employee_number: str, password: str, debug: bool = False) -> list[dict]:
    return asyncio.run(_scrape(employee_number, password, debug))
