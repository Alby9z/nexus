"""Garde du serveur local : hote, methode et liste blanche des fichiers."""
import posixpath
from urllib.parse import unquote,urlsplit
FILES={"/","/index.html","/cockpit","/cockpit.html","/cockpit.mjs","/cockpit.css","/app.js","/style.css","/quantum3d.mjs","/market.mjs","/senior.mjs","/visual27.mjs","/nexus28.mjs",
       "/node_modules/lightweight-charts/dist/lightweight-charts.standalone.production.mjs"}
THREE="/node_modules/three/build/"
def host_ok(host,port): return host in (f"127.0.0.1:{port}",f"localhost:{port}")
def static_path(raw):
    """Chemin sur a servir, ou None. Decode puis normalise AVANT de comparer (../, %2f, antislash)."""
    p=unquote(urlsplit(raw).path)
    if "\\" in p or "\0" in p or ":" in p or "%" in p or posixpath.normpath(p)!=(p.rstrip("/") or "/"): return None
    if p in FILES: return "/cockpit.html" if p=="/cockpit" else p
    return p if p.startswith(THREE) and p.count("/")==4 and p.endswith(".js") else None
