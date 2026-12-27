"""Test navigateur du cockpit V3. Usage : python test_cockpit_ui.py [url] (Playwright requis, serveur deja lance)."""
import os,sys
from playwright.sync_api import sync_playwright
URL=sys.argv[1] if len(sys.argv)>1 else "http://127.0.0.1:8772/cockpit"
exe=os.environ.get("CHROME")
with sync_playwright() as p:
    b=p.chromium.launch(**(dict(executable_path=exe) if exe else {}),args=["--no-sandbox","--enable-unsafe-swiftshader"]); g=b.new_page(viewport=dict(width=1920,height=1080)); errs=[]
    g.on("pageerror",lambda e:errs.append(str(e))); g.goto(URL); g.wait_for_function("document.querySelectorAll('.p[data-id=bt] tr.pickrow').length===8",timeout=120000)
    def check(name,v): print("OK " if v else "ECHEC",name); assert v,name
    check("modules presents, sans doublon",g.locator("#grid .p").count()==len(g.evaluate("[...new Set([...document.querySelectorAll('.p')].map(x=>x.dataset.id))]")) and g.locator("#grid .p").count()>=20)
    check("aucune erreur affichee",g.locator(".err").count()==0)
    f=g.locator(".p[data-id=lab] form"); f.locator("button").click(); g.wait_for_selector(".p[data-id=lab] output .kv"); check("option BSM = 6,3710","6,3710" in g.locator(".p[data-id=lab] output").inner_text())
    g.get_by_role("button",name="TRI",exact=True).click(); f.locator("button").click(); g.wait_for_selector(".p[data-id=lab] output .kv"); r=g.locator(".p[data-id=lab] output").inner_text(); check("TRI = 8,8963 %","8,896" in r)
    c=g.locator(".p[data-id=calc] form"); c.locator("[name=e]").fill("1,0700"); c.locator("[name=l]").fill("1,0680"); c.locator("button").click(); g.wait_for_selector(".p[data-id=calc] .big"); print("   ",g.locator(".p[data-id=calc] output").inner_text().replace("\n"," | "))
    c.locator("[name=l]").fill("1,0700"); c.locator("button").click(); g.wait_for_selector(".p[data-id=calc] .err"); check("stop = entree refuse",True)
    g.locator(".c4").nth(3).locator(".host").click(position=dict(x=80,y=60)); g.wait_for_function("document.querySelector('.p[data-id=signals] h2 span').textContent.startsWith('XAUEUR')&&document.querySelector('.p[data-id=bt] h2 span').textContent.startsWith('XAUEUR')",timeout=60000); check("selection synchronisee",g.locator("#symbol").input_value()=="XAUEUR")
    g.get_by_role("button",name="H1",exact=True).click(); g.wait_for_function("document.querySelector('.p[data-id=stats] h2 span').textContent==='XAUEUR H1'",timeout=60000); check("temporalite synchronisee",True)
    g.locator(".hs-symbol").select_option("GBPJPY"); g.locator(".hs-frame").select_option("M15"); g.wait_for_function("quantumNexus.HL.key?.startsWith('GBPJPYM15')",timeout=60000); check("scanner : selection reliee au cockpit",g.locator("#symbol").input_value()=="GBPJPY" and g.locator(".hs-state").inner_text() in ("BUY","SELL","NEUTRE"))
    g.locator(".p[data-id=risk] h2").drag_to(g.locator(".p[data-id=scan]")); o=g.evaluate("[...document.querySelectorAll('.p')].map(x=>x.dataset.id)"); check("glisser-deposer",o.index("risk")<o.index("scan"))
    g.reload(); g.wait_for_selector("#frames button"); check("disposition memorisee",g.evaluate("[...document.querySelectorAll('.p')].map(x=>x.dataset.id)")==o)
    k=g.locator(".p[data-id=stats] .grip"); k.scroll_into_view_if_needed(); x=k.bounding_box(); w=g.locator(".p[data-id=stats]").bounding_box()["width"]; g.mouse.move(x["x"]+5,x["y"]+5); g.mouse.down(); g.mouse.move(x["x"]+180,x["y"]+60); g.mouse.up(); check("redimensionnement",g.locator(".p[data-id=stats]").bounding_box()["width"]>w+60)
    g.set_viewport_size(dict(width=390,height=844)); g.wait_for_timeout(800); check("mobile sans debordement",g.evaluate("document.documentElement.scrollWidth<=innerWidth"))
    check("aucune erreur JavaScript",not errs); b.close()
