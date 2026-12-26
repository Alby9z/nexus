import universe_scanner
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
        if self.headers.get("Origin")!="http://127.0.0.1:8771" or self.headers.get("Host")!="127.0.0.1:8771" or self.headers.get("Content-Type")!="application/json":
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
        elif u.path=="/" or u.path=="/index.html" or u.path in ("/app.js","/style.css","/quantum3d.mjs","/market.mjs","/senior.mjs","/visual27.mjs","/nexus28.mjs") or u.path.startswith("/node_modules/three/build/") or u.path=="/node_modules/lightweight-charts/dist/lightweight-charts.standalone.production.mjs":
            super().do_GET()
        else:
            self.send_error(404)
class ExclusiveServer(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=False
server=ExclusiveServer(("127.0.0.1",8771),Handler)
nexus_start()
universe_scanner.start()
server.serve_forever()



