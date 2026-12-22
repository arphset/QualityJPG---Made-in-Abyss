"""Playwright smoke test. Use a disposable local lab instance only."""
from pathlib import Path
import os
import time
from playwright.sync_api import sync_playwright

failed = []
with sync_playwright() as pw:
    for channel in ("chrome", "msedge", "firefox"):
        browser = None
        try:
            browser = pw.firefox.launch() if channel == "firefox" else pw.chromium.launch(channel=channel)
            page = browser.new_page(viewport={"width": 1366, "height": 768})
            page.on("pageerror", lambda e: print(str(e)[:160], flush=True))
            page.goto("http://127.0.0.1:18501")
            page.locator('input[aria-label="Логин"]').first.fill("admin")
            page.locator('input[type="password"]').first.fill(os.environ["LAB_PASSWORD"])
            page.get_by_text("Войти", exact=True).first.click()
            upload = page.locator('input[type="file"]')
            upload.wait_for(state="attached")
            page.locator('[data-testid="stFileUploaderDropzone"] button').filter(has_text="Загрузить фото").wait_for(timeout=8000)
            print(channel, browser.version, page.locator('[data-testid="stFileUploader"]').inner_text(), flush=True)
            assert "Drag and drop" not in page.locator('[data-testid="stFileUploader"]').inner_text(), page.locator('[data-testid="stFileUploaderDropzoneInstructions"]').inner_html()[-1400:]
            if channel == "chrome":
                upload.set_input_files(dict(name="bad.jpg", mimeType="image/jpeg", buffer=b"bad"))
                page.get_by_text("Содержимое файла", exact=False).first.wait_for()
                upload.set_input_files(dict(name="big.jpg", mimeType="image/jpeg", buffer=b"x"*(10485761)))
                page.get_by_text("Файл слишком большой", exact=False).first.wait_for(timeout=8000)
                upload.set_input_files([])
                print("upload errors OK", flush=True)
            page.screenshot(path=f"dataset/{channel}.png")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            start = time.monotonic()
            upload.set_input_files("dataset/photos/001.jpg")
            page.locator(".score-value").wait_for(timeout=30000)
            print(channel, "primary", round(time.monotonic()-start, 2), page.locator(".score-value").inner_text(), flush=True)
            page.get_by_text("Результат сохранён", exact=False).first.wait_for(timeout=120000)
            cards = page.locator(".score-grid")
            assert cards.locator("strong").all_inner_texts() == ["9.0/10", "7.5/10", "7.5/10"]
            assert "MUSIQ" not in " ".join(page.locator(".penalty-item").all_inner_texts())
            if channel == "chrome":
                cards.screenshot(path="dataset/scores.png")
                page.context.grant_permissions(["clipboard-read", "clipboard-write"])
                page.locator('[data-testid="stCode"]').first.hover()
                page.locator('[data-testid="stCode"] button').first.click()
                page.wait_for_function("async () => (await navigator.clipboard.readText()).includes('Рекомендации')", timeout=5000)
                print("clipboard OK", flush=True)
            page.get_by_text("JSON", exact=False).first.click()
            page.get_by_text("Скопируйте JSON", exact=False).first.wait_for()
            exported = page.locator('[data-testid="stCode"]').first.inner_text()
            assert '"rule_score": 9.0' in exported and '"opinion_limit": 7.5' in exported
            page.get_by_text("Мои проверки", exact=False).first.click()
            page.locator('[data-testid="stSelectbox"]').filter(has_text="001.jpg").wait_for()
            page.locator(".score-grid").wait_for()
            assert page.locator(".score-grid strong").all_inner_texts() == ["9.0/10", "7.5/10", "7.5/10"]
            print(channel, "scores and history OK", flush=True)
            print(channel, "OK", flush=True)
        except Exception as exc:
            failed.append(channel)
            print(channel, str(exc)[-900:], flush=True)
            if browser:
                print(page.locator("body").inner_text()[-450:], flush=True)
        finally:
            if browser:
                browser.close()

if failed:
    raise SystemExit(", ".join(failed))
