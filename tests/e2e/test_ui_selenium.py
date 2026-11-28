"""Selenium UI smoke test. Skipped automatically when selenium or a browser
is not installed (e.g. on a laptop without Chrome); runs in CI."""
import json
import threading
import urllib.request

import pytest

pytest.importorskip("selenium")
from selenium import webdriver  # noqa: E402
from selenium.webdriver.common.by import By  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

from app.api import create_app  # noqa: E402


@pytest.fixture
def live_url():
    server = make_server("127.0.0.1", 0, create_app(":memory:"))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture
def driver():
    opts = webdriver.ChromeOptions()
    for arg in ("--headless=new", "--no-sandbox", "--disable-dev-shm-usage"):
        opts.add_argument(arg)
    try:
        drv = webdriver.Chrome(options=opts)
    except Exception as exc:  # no chrome/driver on this machine
        pytest.skip(f"Chrome WebDriver unavailable: {exc}")
    yield drv
    drv.quit()


def test_homepage_shows_doctor_added_via_api(live_url, driver):
    req = urllib.request.Request(
        live_url + "/doctors",
        data=json.dumps({"name": "Nusrat", "specialty": "ENT", "fee": 600}).encode(),
        headers={"Content-Type": "application/json"},
    )
    urllib.request.urlopen(req)
    driver.get(live_url + "/")
    items = driver.find_elements(By.CSS_SELECTOR, "#doctor-list li")
    assert [i.text for i in items] == ["Nusrat - ENT"]


def test_swagger_ui_loads(live_url, driver):
    driver.get(live_url + "/apidocs/")
    assert "Flasgger" in driver.title or "Swagger" in driver.page_source
