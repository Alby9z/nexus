import universe_scanner,server_clock,http_guard,lab_bridge,learner,data_sources
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from pathlib import Path
import os,json,re
from quote_reader import quote
from desk_reader import markets as desk_markets, account as desk_account, calculate as desk_calculate, calculate_eur, symbol_catalog, transactions
from calendar_reader import snapshot as day_calendar
from semantic_memory import search as memory_search
from nexus_cycle import snapshot as nexus_snapshot, financial_snapshot, ollama_snapshot, start as nexus_start, configure_risk
from mt5_reader import candles,FRAMES
from macro_reader import snapshot
from strategy_engine import snapshot as strategy_snapshot
from backtest_engine import snapshot as backtest_snapshot
PORT=int(os.environ.get("NEXUS_PORT","8771"))
os.chdir(Path(__file__).resolve().parents[1])
class Handler(SimpleHTTPRequestHandler):
    def send_json(self,result,status=200):
        body=json.dumps(result,allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_POST(self):
        if self.path!="/api/nexus/risk":
            self.send_error(404);return
        if self.headers.get("Origin") not in (f"http://127.0.0.1:{PORT}",f"http://localhost:{PORT}") or self.headers.get("Content-Type")!="application/json":
            self.send_json({"ok":False,"error":"Origine locale requise"},403);return
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 1<=n<=1024: raise ValueError("Taille invalide")
            payload=json.loads(self.rfile.read(n))
            if not isinstance(payload,dict) or set(payload)!={"daily","total"}: raise ValueError("Deux planchers requis")
            self.send_json(configure_risk(payload["daily"],payload["total"]))
        except Exception as e: self.send_json({"ok":False,"error":str(e)},400)
    def do_GET(self):
        u=urlparse(self.path)
        if u.path=="/api/universe":
            self.send_json(universe_scanner.snapshot())
        elif u.path=="/api/nexus":
            self.send_json(nexus_snapshot())
        elif u.path in ("/api/desk/markets","/api/desk/account","/api/desk/calculate","/api/desk/calendar","/api/desk/calculate-eur","/api/desk/symbols","/api/desk/transactions"):
            q=parse_qs(u.query)
            try:
                if u.path=="/api/desk/markets": result=desk_markets(q.get("symbols",["BTCUSD,EURUSD,XAUUSD,GBPUSD"])[0].split(","))
                elif u.path=="/api/desk/account": result=desk_account()
                elif u.path=="/api/desk/calculate": result=desk_calculate(q)
                elif u.path=="/api/desk/calculate-eur": result=calculate_eur(q)
                elif u.path=="/api/desk/symbols": result=symbol_catalog()
                elif u.path=="/api/desk/transactions": result=transactions()
                else: result=day_calendar()
            except Exception as e: result={"ok":False,"error":str(e)}
            body=json.dumps(result,allow_nan=False).encode()
            self.send_response(200 if result["ok"] else 400)
            self.send_header("Content-Type","application/json; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif u.path=="/api/memory-search":
            try:
                query=parse_qs(u.query).get("q",[""])[0].strip()
                if not 1<=len(query)<=500: raise ValueError("Invalid query")
                result={"ok":True,"matches":memory_search(query)}
            except Exception as e: result={"ok":False,"error":str(e)}
            self.send_response(200 if result["ok"] else 503)
            self.send_header("Content-Type","application/json")
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
        elif u.path=="/api/financial-agents":
            body=json.dumps(financial_snapshot()).encode()
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            self.wfile.write(body)
        elif u.path=="/api/quote":
            try:
                symbol=parse_qs(u.query).get("symbol",["EURUSD"])[0]
                if not re.fullmatch(r"[A-Za-z0-9._-]{1,32}",symbol): raise ValueError("Invalid symbol")
                result=quote(symbol)
            except Exception as e: result={"ok":False,"error":str(e)}
            body=json.dumps(result).encode()
            self.send_response(200 if result["ok"] else 503)
            self.send_header("Content-Type","application/json")
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            self.wfile.write(body)
        elif u.path=="/api/backtest":
            q=parse_qs(u.query)
            try:
                symbol=q.get("symbol",["EURUSD"])[0]
                frame=q.get("frame",["H1"])[0]
                if not re.fullmatch(r"[A-Za-z0-9._-]{1,32}",symbol) or frame not in FRAMES: raise ValueError("Invalid parameters")
                result=backtest_snapshot(symbol,frame,int(q.get("count",["500"])[0]),q.get("spread",["2"])[0],q.get("commission",["1"])[0],q.get("slippage",["1"])[0])
            except Exception as e: result={"ok":False,"error":str(e)}
            body=json.dumps(result,allow_nan=False).encode()
            self.send_response(200 if result["ok"] else 400)
            self.send_header("Content-Type","application/json; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif u.path=="/api/strategies":
            q=parse_qs(u.query)
            symbol=q.get("symbol",["EURUSD"])[0]
            frame=q.get("frame",["H1"])[0]
            try:
                if not re.fullmatch(r"[A-Za-z0-9._-]{1,32}",symbol) or frame not in FRAMES: raise ValueError("Invalid parameters")
                result=strategy_snapshot(symbol,frame)
            except Exception as e: result={"ok":False,"error":str(e)}
            body=json.dumps(result).encode()
            self.send_response(200 if result["ok"] else 503)
            self.send_header("Content-Type","application/json")
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif u.path=="/api/ollama":
            body=json.dumps(ollama_snapshot(parse_qs(u.query).get("run")==["1"])).encode()
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif u.path=="/api/macro":
            body=json.dumps(snapshot()).encode()
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif u.path=="/api/candles":
            q=parse_qs(u.query)
            symbol=q.get("symbol",["EURUSD"])[0]
            frame=q.get("frame",["H1"])[0]
            try:
                if not re.fullmatch(r"[A-Za-z0-9._-]{1,32}",symbol) or frame not in FRAMES:
                    raise ValueError("Invalid parameters")
                result=candles(symbol,frame,500)
            except Exception as e:
                result={"ok":False,"error":str(e),"bars":[]}
            body=json.dumps(result).encode()
            self.send_response(200 if result["ok"] else 503)
            self.send_header("Content-Type","application/json")
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif u.path.startswith("/api/lab/"):
            q=parse_qs(u.query)
            try: result=lab(u.path[9:],q)
            except Exception as e: self.send_json({"ok":False,"error":str(e)},400);return
            self.send_json(result)
        elif u.path in ("/api/learner","/api/sources"):
            try: self.send_json(learner.snapshot() if u.path=="/api/learner" else data_sources.snapshot())
            except Exception as e: self.send_json({"ok":False,"error":str(e)},503)
        elif u.path=="/api/health":
            self.send_json(dict(ok=True,version="4.2.2",port=PORT,clock=server_clock.status(),cycle=nexus_snapshot().get("status"),scanner=universe_scanner.snapshot().get("status"),execution="locked"))
        elif (safe:=http_guard.static_path(self.path)):
            self.path=safe
            super().do_GET()
        else:
            self.send_error(404)
    def do_HEAD(self): self.send_error(405)
    def parse_request(self):
        if not super().parse_request(): return False
        if not http_guard.host_ok(self.headers.get("Host"),PORT):
            self.send_error(403);return False
        return True
    def end_headers(self):
        for k,v in (("X-Content-Type-Options","nosniff"),("X-Frame-Options","DENY"),("Referrer-Policy","no-referrer"),("Cross-Origin-Resource-Policy","same-origin")): self.send_header(k,v)
        super().end_headers()
    def handle_one_request(self):
        try: super().handle_one_request()
        except ConnectionError: self.close_connection=True # onglet ferme pendant la reponse
    def log_request(self,code="-",size="-"):
        if str(getattr(code,"value",code))[:1] not in "23": super().log_request(code,size)
def lab(kind,q):
    def text(k,d): return q.get(k,[d])[0]
    def sym(v):
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,32}",v): raise ValueError("Symbole invalide")
        return v
    def num(k,d,lo,hi):
        try: v=float(text(k,d))
        except ValueError: raise ValueError("Nombre invalide : "+k)
        if not lo<=v<=hi: raise ValueError(f"{k} : entre {lo} et {hi}")
        return v
    if kind=="health": return lab_bridge.health()
    if kind=="calc":
        args={}
        for k,v in q.items():
            if k=="op": continue
            args[k]=v[0] if k=="kind" else [float(x) for x in v[0].split(",")][:400] if k=="flows" else float(v[0])
        return dict(ok=True,**lab_bridge.call("calc",kind=text("op",""),args=args))
    frame=text("frame","M15");count=int(num("count",500,100,2000))
    if frame not in FRAMES: raise ValueError("Temporalite invalide")
    if kind=="analytics": return lab_bridge.analytics(sym(text("symbol","EURUSD")),frame,count)
    if kind=="pair": return lab_bridge.pair(sym(text("a","EURUSD")),sym(text("b","GBPJPY")),frame,count)
    if kind=="portfolio": return lab_bridge.portfolio([sym(x) for x in text("symbols","EURUSD,GBPJPY,GER40.cash,XAUEUR").split(",")],frame,count,num("cap",1,.05,1))
    if kind=="backtest": return lab_bridge.backtest(sym(text("symbol","EURUSD")),frame,count,num("sl",1.5,.2,10),num("tp",3,.2,20),int(num("hold",48,1,500)),num("spread",2,0,100))
    raise ValueError("Module inconnu")
class ExclusiveServer(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=False
if __name__=="__main__":
    server=ExclusiveServer(("127.0.0.1",PORT),Handler)
    nexus_start()
    universe_scanner.start()
    learner.start()
    server.serve_forever()



