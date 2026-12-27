"""Test navigateur de la V4. Usage : python test_v4_ui.py [url] (Playwright requis, serveur deja lance)."""
import os,sys
from playwright.sync_api import sync_playwright
URL=sys.argv[1] if len(sys.argv)>1 else "http://127.0.0.1:8772/"; exe=os.environ.get("CHROME")
with sync_playwright() as p:
    b=p.chromium.launch(**(dict(executable_path=exe) if exe else {}),args=["--no-sandbox","--enable-unsafe-swiftshader"]); g=b.new_page(viewport=dict(width=1920,height=1080)); errs=[]
    g.on("pageerror",lambda e:errs.append(str(e))); g.goto(URL)
    def check(n,v): print("OK " if v else "ECHEC",n); assert v,n
    done="document.getElementById('v4-mc-empty').hidden"
    g.wait_for_function(done+"&&document.querySelectorAll('#v3-corr td').length===49",timeout=90000); check("Monte-Carlo et 49 correlations",True)
    check("diagonale a 1",g.evaluate("[...document.querySelectorAll('#v3-corr tbody tr')].every((r,i)=>r.cells[i+1].textContent==='1.00')"))
    check("modules V2 conserves",g.evaluate("['neural','holo-scanner','radar-card','connection-card','risk-card','calendar-card','transactions-card','calculator-card','v3-vol-canvas','matrix','log'].every(i=>document.getElementById(i))&&document.querySelectorAll('.market-card').length===4"))
    g.locator("#holo-scanner .hs-symbol").select_option("GBPUSD"); g.wait_for_function("document.getElementById('v4-mc-title').textContent.startsWith('GBP / USD')&&"+done,timeout=60000); check("scanner relie au Monte-Carlo",True)
    g.locator("#v4-basket").fill("eurusd, gbpusd, xauusd"); g.keyboard.press("Tab"); g.wait_for_function("document.querySelectorAll('#v3-corr td').length===9",timeout=60000); check("panier modifiable",g.locator("#v4-basket").input_value()=="EURUSD, GBPUSD, XAUUSD")
    g.locator("#v4-basket").fill("EURUSD, INCONNU"); g.keyboard.press("Tab"); g.wait_for_selector("#v3-corr p"); check("instrument inconnu signale",True)
    g.locator("#v4-basket").fill("EURUSD, GBPUSD, USDJPY, XAUUSD, GER40.cash, US500.cash, BTCUSD"); g.keyboard.press("Tab"); g.wait_for_function("document.querySelectorAll('#v3-corr td').length===49",timeout=60000)
    for n in ("Agents IA","Stratégies","Backtest","Mémoire"):
        g.locator(f"nav button[data-page='{n}']").click(); g.wait_for_timeout(1500); check("page "+n,len(g.locator("#page").inner_text())>150 and "non encore" not in g.locator("#page").inner_text())
    g.locator("nav button[data-page=Cockpit]").click()
    for w in (1200,390):
        g.set_viewport_size(dict(width=w,height=900)); g.wait_for_timeout(600); check(f"sans debordement {w}px",g.evaluate("document.documentElement.scrollWidth<=innerWidth"))
    check("aucune erreur JavaScript",not errs) if not errs else print(errs); b.close()
    sys.exit(bool(errs))
