import statistics as s
from datetime import datetime,timezone
import server_clock
def detect(b):
    h=[x["high"] for x in b];l=[x["low"] for x in b];c=[x["close"] for x in b];o=[x["open"] for x in b]
    n=len(b); atr=s.mean(max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1])) for i in range(n-14,n))
    tol=atr*.1
    highs=[];lows=[];blocks=[];gaps=[];trend=0;events=[]
    for i in range(2,n):
        j=i-2
        if j>=2:
            if h[j]>max(h[j-2:j]+h[j+1:j+3]): highs.append((j,h[j]))
            if l[j]<min(l[j-2:j]+l[j+1:j+3]): lows.append((j,l[j]))
        direction=1 if highs and c[i-1]<=highs[-1][1]<c[i] else -1 if lows and c[i-1]>=lows[-1][1]>c[i] else 0
        local=s.mean(h[k]-l[k] for k in range(max(0,i-14),i))
        impulse=abs(c[i]-o[i])>=1.5*local and local>0
        if direction:
            change=trend!=0 and trend!=direction
            events.append(dict(time=b[i]["time"],type="MSS" if change and impulse else "CHoCH" if change else "BOS",direction=direction))
            trend=direction
            if impulse:
                k=next((k for k in range(i-1,max(-1,i-11),-1) if (c[k]-o[k])*direction<0),None)
                if k is not None: blocks.append(dict(time=b[k]["time"],created=b[i]["time"],low=l[k],high=h[k],direction=direction,state="active"))
        if l[i]>h[i-2]: gaps.append(dict(time=b[i]["time"],low=h[i-2],high=l[i],direction=1,state="active"))
        elif h[i]<l[i-2]: gaps.append(dict(time=b[i]["time"],low=h[i],high=l[i-2],direction=-1,state="active"))
        for zones,kind in ((blocks,"breaker"),(gaps,"ifvg")):
            for z in zones:
                if z.get("created",z["time"])>=b[i]["time"]: continue
                broken=c[i]<z["low"] if z["direction"]==1 else c[i]>z["high"]
                if z["state"] in ("active","mitigated") and broken:
                    z["state"]=kind;z["direction"]*=-1
                elif z["state"]==kind and broken: z["state"]="invalidated"
                elif z["state"]=="active" and l[i]<=z["high"] and h[i]>=z["low"]: z["state"]="mitigated"
    def equal(points):
        return [round((a[1]+d[1])/2,8) for a,d in zip(points[-12:-1],points[-11:]) if abs(a[1]-d[1])<=tol] if len(points)>=12 else [round((a[1]+d[1])/2,8) for a,d in zip(points,points[1:]) if abs(a[1]-d[1])<=tol]
    top=max(h[-50:]);bottom=min(l[-50:]);width=top-bottom;mid=(top+bottom)/2
    ote=[top-.79*width,top-.62*width] if trend>=0 else [bottom+.62*width,bottom+.79*width]
    # Session clock in New York, with Windows-compatible US DST calculation.
    from datetime import timedelta
    t=datetime.fromtimestamp(server_clock.utc(b[-1]["time"]),timezone.utc)
    def sunday(month,nth):
        d=datetime(t.year,month,1,tzinfo=timezone.utc)
        return d+timedelta(days=(6-d.weekday())%7+7*(nth-1))
    dst=sunday(3,2)+timedelta(hours=7)<=t<sunday(11,1)+timedelta(hours=6)
    ny=t-timedelta(hours=4 if dst else 5);hour=ny.hour+ny.minute/60
    kz="London" if 2<=hour<5 else "New York" if 7<=hour<10 else "Outside"
    ah=max(h[-21:-5]);al=min(l[-21:-5]);compressed=ah-al<=4*atr
    manipulation=1 if min(l[-5:])<al and c[-1]>al else -1 if max(h[-5:])>ah and c[-1]<ah else 0
    amd="distribution_candidate" if compressed and manipulation and ((manipulation==1 and c[-1]>ah) or (manipulation==-1 and c[-1]<al)) else "manipulation_candidate" if compressed and manipulation else "accumulation_candidate" if compressed else "none"
    return dict(structure=events[-8:],order_blocks=[z for z in blocks if z["state"] in ("active","mitigated")][-8:],breaker_blocks=[z for z in blocks if z["state"]=="breaker"][-8:],ifvg=[z for z in gaps if z["state"]=="ifvg"][-8:],equal_highs=equal(highs),equal_lows=equal(lows),kill_zone=kz,ny_time=ny.strftime("%H:%M"),premium_discount="premium" if c[-1]>mid else "discount" if c[-1]<mid else "equilibrium",range_low=bottom,range_high=top,ote=ote,displacement=abs(c[-1]-o[-1])>=1.5*atr if atr else False,amd=amd,tolerance=tol)
