import io, re, os, json, hashlib, datetime as dt
import pay
import numpy as np, pandas as pd, networkx as nx
from sklearn.ensemble import IsolationForest

REQ = ["hospital_id","hospital_name","payer","drg_code","negotiated_rate","rate_type","source_record_id"]
OPT = ["method","gross_charge","p10","p90","median_allowed","drg_description","cash_rate","state","hospital_type","source_file","source_url"]
LEVELS = {1:["drg_code","rate_type","payer","state"], 2:["drg_code","rate_type","payer"],
          3:["drg_code","rate_type","hospital_type"], 4:["drg_code","rate_type"]}

def alias(h): return "Hospital-"+hashlib.sha1((os.environ.get("CS_SALT","dev-salt")+h).encode()).hexdigest()[:6]

def load(data: bytes, name: str):
    if name.lower().endswith(".csv"): df = pd.read_csv(io.BytesIO(data), dtype=str)
    elif name.lower().endswith(".json"): df = pd.DataFrame(json.loads(data), dtype=object)
    else: raise ValueError("Upload a .csv or .json file")
    miss = [c for c in REQ if c not in df]
    if miss: raise ValueError(f"Missing columns: {miss}")
    rows, bad, seen = [], [], set()
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    for i, r in enumerate(df.to_dict("records")):
        r = {k: "" if pd.isna(r.get(k)) else str(r.get(k)).strip() for k in REQ+OPT}
        why = [f"missing {c}" for c in REQ if not r[c]]; st = "INVALID"; rate = None; drg = None
        try:
            rate = float(r["negotiated_rate"].replace(",",""))
            if not np.isfinite(rate) or rate <= 0: why.append("rate must be positive")
        except ValueError: why.append("malformed rate")
        code = r["drg_code"]
        if re.match(r"\s*APR", code, re.I): why.append("APR-DRG code, expected MS-DRG")
        else:
            drg = re.fullmatch(r"(?:(?:MS-)?DRG[\s-]*)?(\d{1,3})(?:\.0)?", code, re.I)
            if code and not drg: why.append("malformed DRG")
        key = (r["hospital_id"], r["source_record_id"])
        if key in seen: why.append("duplicate record ID")
        if not why and rate >= 9_999_999: why.append("placeholder rate"); st = "QUARANTINED"
        try:
            p = [float(r[k]) for k in ("p10","median_allowed","p90") if r[k]]
            if len(p) == 3 and not p[0] <= p[1] <= p[2]: why.append("percentiles out of order"); st = "QUARANTINED"
        except ValueError: why.append("malformed percentile")
        method = r["method"] or "case_rate"; val = formula = None
        if not why:
            try: gc = float(r["gross_charge"]) if r["gross_charge"] else None
            except ValueError: gc = None
            val, formula = pay.normalize(rate, method, drg[1].zfill(3), gc)
            if val is None: why.append(formula); st = "INSUFFICIENT_DATA"
        if why: bad.append({"row": i+1, "record": r["source_record_id"], "status": st, "reasons": "; ".join(why)}); continue
        seen.add(key)
        r.update(negotiated_rate=val, orig_rate=rate, method=method, formula=formula, drg_code=drg[1].zfill(3),
                 source_file=r["source_file"] or name, ingested_at=now, row=i+1)
        rows.append(r)
    return pd.DataFrame(rows), bad

def cohort(df, r, level=None):
    """Narrowest peer group with 5+ other hospitals; one median per hospital."""
    for lv in ([level] if level else LEVELS):
        m = df.hospital_id != r.hospital_id
        for c in LEVELS[lv]:
            m &= (df[c] == getattr(r, c)) & (getattr(r, c) != "")
        p = df[m].groupby("hospital_id").negotiated_rate.median()
        if len(p) >= 5 or level: return lv, p.values
    return lv, p.values

def stats(v):
    q1, med, q3 = np.percentile(v, [25,50,75])
    return dict(n=len(v), mean=float(np.mean(v)), std=float(np.std(v, ddof=1)) if len(v)>1 else 0.0,
                q1=float(q1), median=float(med), q3=float(q3), iqr=float(q3-q1), mad=float(np.median(np.abs(v-med))))

def analyze(df, level=None):
    cases = []
    for r in df.itertuples():
        lv, v = cohort(df, r, level)
        if len(v) < 3: continue
        s = stats(v); x = r.negotiated_rate
        z = 0.6745*(x-s["median"])/s["mad"] if s["mad"] else None
        iqr = bool(s["iqr"] and (x < s["q1"]-1.5*s["iqr"] or x > s["q3"]+1.5*s["iqr"]))
        dev = x/s["median"]-1
        cases.append(dict(id=f"{r.hospital_id}:{r.source_record_id}", hospital=r.hospital_name, payer=r.payer, drg=r.drg_code,
            state=r.state, rate_type=r.rate_type, rate=x, level=lv, peers=s["n"], benchmark=s, z=z, iqr_outlier=iqr,
            deviation=dev, direction="high" if dev>0 else "low", source_file=r.source_file, source_row=r.row, alias=alias(r.hospital_id), method=r.method, formula=r.formula, orig_rate=r.orig_rate, medicare_benchmark=pay.benchmark(r.drg_code), medicare_ratio=(x/pay.benchmark(r.drg_code) if pay.benchmark(r.drg_code) else None), medicare_verified=pay.VERIFIED,
            flagged=bool((iqr or (z is not None and abs(z)>3.5)) and abs(dev)>=.25)))
    if not cases: return []
    X = np.log1p([[c["deviation"]] for c in cases])
    iso = IsolationForest(random_state=42, contamination="auto").fit(X).predict(X)
    seen = {}
    for c in cases:
        if c["flagged"]: seen.setdefault((c["hospital"], c["direction"]), set()).add(c["drg"])
    for c, f in zip(cases, iso):
        rep = c["flagged"] and len(seen[(c["hospital"], c["direction"])]) >= 3
        zs = c["z"] is not None and abs(c["z"])>3.5
        sig = {"distribution (z or IQR)": 45 if zs else 35 if c["iqr_outlier"] else 0,
               "median deviation": round(30*min(abs(c["deviation"]),1),1),
               "isolation forest": 10 if f == -1 else 0, "repeated pattern": 15 if rep else 0}
        conf, w = ("high",1) if c["peers"]>=10 else ("medium",.8) if c["peers"]>=5 else ("low",.5)
        c.update(signals=sig, confidence=conf, score=round(sum(sig.values())*w,1),
                 exposure_proxy=round(max(c["rate"]-c["benchmark"]["median"],0),2))
    return sorted(cases, key=lambda c: -c["score"])

def graph(cases):
    g = nx.Graph()
    for c in cases:
        if not c["flagged"]: continue
        rec = "rec:"+c["id"]
        for n in ("hospital:"+c["alias"], "payer:"+c["payer"], "drg:"+c["drg"]): g.add_edge(rec, n, record=c["id"])
    hubs = [{"node": n, "records": sorted(g[n][m]["record"] for m in g[n])} for n in g if not n.startswith("rec:")]
    return {"nodes": list(g), "edges": [[a,b,d["record"]] for a,b,d in g.edges(data=True)],
            "hubs": sorted(hubs, key=lambda h: -len(h["records"]))}

def explain(c):
    b = c["benchmark"]
    return {"detected": f"{c['id']}: ${c['rate']:,.0f} is {abs(c['deviation']):.0%} {'above' if c['deviation']>0 else 'below'} the peer median ${b['median']:,.0f}.",
     "why": {k:v for k,v in c["signals"].items() if v}, "cohort": f"Level {c['level']} ({', '.join(LEVELS[c['level']])}), {c['peers']} peer hospitals, {c['confidence']} confidence.",
     "possible_legitimate_reasons": ["Different contract terms or bundled services","Case mix, teaching or trauma status","Outlier or carve-out provisions","Publishing or unit error"],
     "request": ["Payer contract and fee schedule","Original MRF entry and billing notes","Claims data, if authorised"],
     "normalization": f"{c['method']}: {c['formula']} (original {c['orig_rate']:,.2f})", "medicare": (f"Ratio to illustrative reference {c['medicare_ratio']:.2f}; shown only, not scored, because the reference is not CMS-verified" if c["medicare_ratio"] else "No Medicare reference"), "next": "Human review. This is a statistical finding, not proof of fraud or overpayment."}
