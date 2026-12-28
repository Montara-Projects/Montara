"""Local interactive preview smoke test, no external network."""
from pathlib import Path
from playwright.sync_api import sync_playwright

def main():
    p=Path(__file__).with_name("index.html").resolve()
    with sync_playwright() as playwright:
        brave=Path("/Applications/Brave Browser.app/Contents/MacOS/Brave Browser")
        b=playwright.chromium.launch(headless=True,executable_path=str(brave) if brave.exists() else None)
        page=b.new_page(viewport={"width":1280,"height":900})
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.goto(p.as_uri())
        assert page.locator("#plans-grid .plan").count()==3
        assert "Developer" not in page.locator("#plans").inner_text()
        page.get_by_role("button",name="Elegir Studio").click()
        assert page.locator("#account-plan").input_value()=="pro"
        page.get_by_role("button",name="Simular exportación").click()
        assert page.locator("#queue-eta").inner_text()=="0 s"
        page.locator("#load").select_option("overload")
        assert page.locator("#queue-eta").inner_text()!="0 s"
        page.locator("#queue-plan").select_option("free")
        assert page.locator("#base").inner_text().strip()=="1 min"
        page.locator("#load").select_option("cold")
        assert "preparando" in page.locator("#queue-message").inner_text()
        page.locator("#simulate").click()
        page.locator("#cancel").click()
        assert "Cancelado" in page.locator("#queue-state").inner_text()
        page.set_viewport_size({"width":390,"height":844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors,errors
        b.close()
        print("Real browser desktop/mobile: PASS")
if __name__=="__main__":
    main()
