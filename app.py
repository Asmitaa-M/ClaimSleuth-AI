import csv, io, os
from pathlib import Path
from fastapi import FastAPI, UploadFile, HTTPException
from fastapi.responses import HTMLResponse, Response
import engine

app = FastAPI(title="ClaimSleuth AI")
def pub(cs): return cs if os.environ.get('CS_INTERNAL')=='1' else [{k:v for k,v in c.items() if k!='hospital'} for c in cs]
S = {"df": None, "bad": [], "cases": []}

@app.get("/", response_class=HTMLResponse)
def home(): return Path(__file__).with_name("index.html").read_text()

@app.post("/api/upload")
async def upload(file: UploadFile):
    data = await file.read(5_000_001)
    if len(data) > 5_000_000: raise HTTPException(413, "File is over 5 MB")
    try: df, bad = engine.load(data, file.filename)
    except Exception as e: raise HTTPException(400, str(e))
    if df.empty: raise HTTPException(400, "No valid records")
    S.update(df=df, bad=bad, cases=engine.analyze(df))
    return {"valid": len(df), "rejected": len(bad), "flagged": sum(c["flagged"] for c in S["cases"])}

@app.get("/api/cases")
def cases(level: int | None = None):
    if level not in (None,1,2,3,4): raise HTTPException(422, "level must be 1-4")
    return pub(engine.analyze(S["df"], level) if level and S["df"] is not None else S["cases"])

@app.get("/api/quality")
def quality(): return S["bad"]

@app.get("/api/graph")
def graph(): return engine.graph(S["cases"])

@app.get("/api/explain")
def explain(id: str):
    for c in S["cases"]:
        if c["id"] == id: return engine.explain(c)
    raise HTTPException(404, "Unknown case")

@app.get("/api/report.{fmt}")
def report(fmt: str):
    flagged = [c for c in S["cases"] if c["flagged"]]
    flagged = pub(flagged)
    if fmt == "json": return flagged
    if fmt != "csv": raise HTTPException(404, "Use csv or json")
    out = io.StringIO(); cols = ["id","alias","payer","drg","rate","deviation","score","confidence","peers","exposure_proxy","source_file","source_row"]
    w = csv.DictWriter(out, cols, extrasaction="ignore"); w.writeheader()
    w.writerows({k: "'"+v if isinstance(v,str) and v[:1] in ("=","+","-","@") else v for k,v in c.items()} for c in flagged)
    return Response(out.getvalue(), media_type="text/csv", headers={"Content-Disposition":"attachment; filename=report.csv"})
