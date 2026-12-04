"""Garde la démo Streamlit Community Cloud éveillée.

Une app sans visite finit par se mettre en veille. Ce script ouvre la démo dans un
navigateur sans interface (une simple requête HTTP ne compte pas comme une visite pour
Streamlit), clique sur le bouton de réveil s'il est affiché, puis attend que l'app soit
chargée. Aucune question n'est posée : aucun appel à l'API du LLM, donc aucun coût.

Lancé toutes les 8 h par `.github/workflows/keepalive.yml`. En local :
    pip install playwright && playwright install chromium
    python scripts/keepalive.py https://doc-aero.streamlit.app
"""

from __future__ import annotations

import os
import sys

from playwright.sync_api import Page, sync_playwright

DEFAULT_URL = "https://doc-aero.streamlit.app"
WAKE_BUTTON = "Yes, get this app back up"
APP_MARKER = "assistant CS-25"  # titre affiché par l'app une fois chargée
LOAD_TIMEOUT_MS = 6 * 60 * 1000  # un réveil complet prend quelques minutes


def app_is_loaded(page: Page) -> bool:
    """L'app est servie dans un iframe : on cherche le marqueur dans toutes les frames."""
    for frame in page.frames:
        try:
            if APP_MARKER in frame.inner_text("body", timeout=2000):
                return True
        except Exception:  # noqa: BLE001 - frame pas encore prête
            continue
    return False


def main() -> int:
    url = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("APP_URL", DEFAULT_URL)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=120_000)

        button = page.get_by_role("button", name=WAKE_BUTTON)
        if button.count() > 0:
            print("App en veille : clic sur le bouton de réveil.")
            button.first.click()

        waited = 0
        step = 10_000
        while waited < LOAD_TIMEOUT_MS:
            if app_is_loaded(page):
                print(f"App chargée ({url}) après ~{waited // 1000} s.")
                browser.close()
                return 0
            page.wait_for_timeout(step)
            waited += step

        page.screenshot(path="keepalive-failure.png", full_page=True)
        print(f"Échec : l'app ne s'est pas chargée en {LOAD_TIMEOUT_MS // 60000} min.")
        browser.close()
        return 1


if __name__ == "__main__":
    sys.exit(main())
