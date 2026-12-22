"""Only for the disposable labjpg compose project. Stop and restore its ML service."""
import os
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright


def compose(*args):
    subprocess.run(["docker", "compose", "-p", "labjpg", "-f", "docker-compose.yml",
                    "-f", "compose.lab.yml", *args], check=True)


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1366, "height": 768})
    page.goto("http://127.0.0.1:18501")
    page.locator('input[aria-label="Логин"]').first.fill("admin")
    page.locator('input[type="password"]').first.fill(os.environ["LAB_PASSWORD"])
    page.get_by_text("Войти", exact=True).first.click()
    upload = page.locator('input[type="file"]')
    upload.wait_for(state="attached")
    try:
        compose("stop", "ml")
        upload.set_input_files("dataset/photos/001.jpg")
        page.get_by_text("Не удалось проанализировать", exact=False).first.wait_for()
        print("Error reported", flush=True)
    finally:
        compose("up", "-d", "--no-build", "--wait", "ml")
    page.get_by_text("Повторить анализ", exact=True).click()
    page.get_by_text("Результат сохранён", exact=False).first.wait_for(timeout=90000)
    print("Retry OK", page.locator(".score-value").inner_text(), flush=True)
    # Same filename but different bytes must trigger a new analysis.
    upload.set_input_files(dict(name="001.jpg", mimeType="image/jpeg",
                                buffer=Path("dataset/photos/011.jpg").read_bytes()))
    page.locator(".score-value").filter(has_text="4.0/10").wait_for()
    page.get_by_text("Результат сохранён", exact=False).first.wait_for(timeout=90000)
    print("Same name OK", page.locator(".score-value").inner_text(), flush=True)
    browser.close()
