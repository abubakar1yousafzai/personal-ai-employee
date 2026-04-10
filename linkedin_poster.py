import os
import shutil
from datetime import datetime
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

# --- Paths ---
BASE_DIR = Path(__file__).parent
SESSION_DIR = BASE_DIR / "linkedin_session"
POST_FILE = BASE_DIR / "linkedin_post.md"
DONE_DIR = BASE_DIR / "Done"
LOGS_DIR = BASE_DIR / "Logs"

SESSION_DIR.mkdir(exist_ok=True)
DONE_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)


def ts():
    return datetime.now().strftime("[%Y-%m-%d %H:%M:%S]")


def log(message: str, level: str = "INFO"):
    today = datetime.now().strftime("%Y-%m-%d")
    log_file = LOGS_DIR / f"LOG_{today}.txt"
    entry = f"{ts()} LINKEDIN_{level} | {message}\n"
    print(entry.strip())
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(entry)


def read_post_content() -> str:
    if not POST_FILE.exists():
        raise FileNotFoundError(f"Post file not found: {POST_FILE}")
    content = POST_FILE.read_text(encoding="utf-8").strip()
    if not content:
        raise ValueError("linkedin_post.md is empty. Nothing to post.")
    return content


def move_post_to_done():
    today = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = DONE_DIR / f"linkedin_post_{today}.md"
    shutil.move(str(POST_FILE), str(dest))
    log(f"Moved linkedin_post.md → Done/{dest.name}")
    # Create fresh empty template for next post
    POST_FILE.write_text(
        "Write your next LinkedIn post here...\n",
        encoding="utf-8"
    )
    log("Created new empty linkedin_post.md for next post.")


def ensure_logged_in(page):
    """Check if already logged in, else do manual login."""
    page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded")
    try:
        # If feed loads we're logged in
        page.wait_for_selector("div.share-box-feed-entry__trigger", timeout=8000)
        log("Session valid — already logged in.")
        return
    except PlaywrightTimeoutError:
        pass

    # Not logged in — go to login page
    log("Not logged in. Opening LinkedIn login page...")
    print(f"{ts()} Please log in manually in the browser. You have 60 seconds.")
    page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded")

    try:
        # Wait until feed appears (user logged in)
        page.wait_for_url("**/feed/**", timeout=60000)
        log("Manual login successful.")
    except PlaywrightTimeoutError:
        raise RuntimeError("Login timeout (60s). Please run again and log in faster.")


DEBUG_SCREENSHOT = BASE_DIR / "linkedin_debug.png"

START_POST_SELECTORS = [
    'button[aria-label="Start a post"]',
    'button.share-box-feed-entry__trigger',
    'div.share-box-feed-entry__top-bar button',
    'button:has-text("Start a post")',
    'div[data-control-name="share.sharebox_trigger"]',
    '.share-creation-state__placeholder',
    'button.artdeco-button:has-text("Start a post")',
]

EDITOR_SELECTORS = [
    'div.ql-editor[contenteditable="true"]',
    'div[role="textbox"][contenteditable="true"]',
    'div.mentions-texteditor__content',
    '.share-creation-state__editor div[contenteditable="true"]',
]

POST_BTN_SELECTORS = [
    'button.share-actions__primary-action',
    'button[aria-label="Post"]',
    'button:has-text("Post"):not([aria-label="Start a post"])',
    '.share-creation-state__footer button.artdeco-button--primary',
]


def try_selectors(page, selectors: list, label: str, timeout: int = 5000):
    """Try each selector in order. Return the first visible locator found, or None."""
    for selector in selectors:
        try:
            locator = page.locator(selector).first
            locator.wait_for(state="visible", timeout=timeout)
            log(f"Found {label} with selector: {selector}")
            return locator
        except PlaywrightTimeoutError:
            log(f"Selector not found ({label}): {selector}")
    return None


def post_to_linkedin(page, content: str):
    log("Navigating to LinkedIn feed...")
    page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded")
    page.wait_for_timeout(3000)  # Let feed fully render

    # --- Step 1: Click "Start a post" ---
    log("Clicking 'Start a post' button...")
    start_btn = try_selectors(page, START_POST_SELECTORS, "Start a post button")
    if start_btn is None:
        page.screenshot(path=str(DEBUG_SCREENSHOT))
        raise RuntimeError(
            f"Could not find 'Start a post' button with any known selector. "
            f"Screenshot saved to: {DEBUG_SCREENSHOT}"
        )
    start_btn.click()
    page.wait_for_timeout(2000)  # Wait for dialog animation

    # --- Step 2: Find text editor ---
    log("Waiting for post editor...")
    editor = try_selectors(page, EDITOR_SELECTORS, "post editor", timeout=8000)
    if editor is None:
        page.screenshot(path=str(DEBUG_SCREENSHOT))
        raise RuntimeError(
            f"Post editor did not appear after clicking 'Start a post'. "
            f"Screenshot saved to: {DEBUG_SCREENSHOT}"
        )

    log("Typing post content...")
    editor.click()
    # Use type() for contenteditable divs — more reliable than fill()
    editor.type(content, delay=20)
    page.wait_for_timeout(1000)

    # --- Step 3: Click Post/Submit button ---
    log("Clicking 'Post' button...")
    post_btn = try_selectors(page, POST_BTN_SELECTORS, "Post button", timeout=8000)
    if post_btn is None:
        page.screenshot(path=str(DEBUG_SCREENSHOT))
        raise RuntimeError(
            f"Could not find 'Post' submit button. "
            f"Screenshot saved to: {DEBUG_SCREENSHOT}"
        )
    post_btn.click()

    # --- Step 4: Confirm post published ---
    log("Waiting for post confirmation...")
    try:
        # Modal closes and feed reappears — any start-post trigger means success
        confirmed = try_selectors(
            page, START_POST_SELECTORS, "post confirmation (feed reload)", timeout=15000
        )
        if confirmed:
            log("Post published successfully! | status=success", level="SUCCESS")
        else:
            raise PlaywrightTimeoutError("confirmation timeout")
    except PlaywrightTimeoutError:
        page.screenshot(path=str(DEBUG_SCREENSHOT))
        raise RuntimeError(
            f"Could not confirm post was published. "
            f"Screenshot saved to: {DEBUG_SCREENSHOT}"
        )


def main():
    print(f"{ts()} LinkedIn Poster started...")
    log("LinkedIn Poster started.")

    # Read post content first — fail fast if missing
    print(f"{ts()} Reading post content...")
    try:
        content = read_post_content()
        log(f"Post content loaded ({len(content)} chars).")
    except (FileNotFoundError, ValueError) as e:
        log(f"Aborted — {e}", level="ERROR")
        return

    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=str(SESSION_DIR),
            headless=False,
            args=["--start-maximized"],
            no_viewport=True,
        )

        page = browser.pages[0] if browser.pages else browser.new_page()

        try:
            print(f"{ts()} Logging into LinkedIn...")
            ensure_logged_in(page)

            print(f"{ts()} Posting to LinkedIn...")
            post_to_linkedin(page, content)
            print(f"{ts()} Post published successfully!")

            move_post_to_done()

        except Exception as e:
            log(f"Post FAILED — {e} | status=error | linkedin_post.md NOT deleted", level="ERROR")
            print(f"{ts()} ERROR: {e}")
            print(f"{ts()} linkedin_post.md was NOT deleted. Fix the issue and try again.")

        finally:
            browser.close()


if __name__ == "__main__":
    main()
