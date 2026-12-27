"""Decalage entre l'horloge du serveur MT5 et l'UTC, mesure sur des ticks reels.

MT5 encode l'heure du courtier comme si c'etait de l'UTC. On ne confirme un decalage que si deux ticks
distincts, recus a plusieurs secondes d'ecart, donnent le meme multiple de 30 minutes avec un residu faible.
Tant que rien n'est confirme, l'heure brute est rendue telle quelle : les controles de fraicheur restent refuses.
"""
import threading,time
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
PROBES=("BTCUSD","ETHUSD","EURUSD","USDJPY","XAUUSD","US100.cash")
NY=ZoneInfo("America/New_York")
_lock=threading.Lock()
_state=dict(offset=None,confirmed_at=None,candidate=None,follows_ny=False,last_probe=0.)
def feed(tick,now):
    """tick : heure brute du serveur (s). Rend True si le decalage est confirme par cette observation."""
    offset=round((tick-now)/1800)*1800
    residual=now+offset-tick
    if not -14*3600<=offset<=14*3600 or not -5<=residual<=30: return False
    with _lock:
        c=_state["candidate"]
        if c and c[0]==offset and tick>c[1] and now-c[2]>=2:
            ny=datetime.fromtimestamp(now,timezone.utc).astimezone(NY).utcoffset().total_seconds()
            _state.update(offset=offset,confirmed_at=now,follows_ny=offset==ny+7*3600)
            _state["candidate"]=(offset,tick,now)
            return True
        if not c or c[0]!=offset or now-c[2]>300: _state["candidate"]=(offset,tick,now)
    return False
def observe(mt5,now=None):
    """Appele avec MT5 deja initialise et verrouille. Sonde au plus toutes les 2 s, puis 60 s une fois confirme."""
    now=time.time() if now is None else now
    with _lock:
        if now-_state["last_probe"]<(60 if _state["offset"] is not None and now-_state["confirmed_at"]<900 else 2): return
        _state["last_probe"]=now
    ticks=[t.time for t in (mt5.symbol_info_tick(s) for s in PROBES) if t and t.time]
    if ticks: feed(max(ticks),now)
def utc(raw):
    """Heure serveur -> UTC. Suit l'heure d'ete de New York si le serveur ferme a 17 h New York."""
    with _lock: offset,ny=_state["offset"],_state["follows_ny"]
    if offset is None or not raw: return raw
    if ny:
        guess=raw-offset
        offset=int(datetime.fromtimestamp(guess,timezone.utc).astimezone(NY).utcoffset().total_seconds())+7*3600
    return raw-offset
def status():
    with _lock: o,c,ny=_state["offset"],_state["confirmed_at"],_state["follows_ny"]
    return dict(confirmed=o is not None,offset_hours=None if o is None else o/3600,confirmed_at=c,rule="New York + 7 h" if ny else "decalage fixe" if o is not None else None)
def reset():
    with _lock: _state.update(offset=None,confirmed_at=None,candidate=None,follows_ny=False,last_probe=0.)
