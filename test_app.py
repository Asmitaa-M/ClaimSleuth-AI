import json, numpy as np
from fastapi.testclient import TestClient
import engine, pay; from app import app
c=TestClient(app); post=lambda n,d:c.post("/api/upload",files={"file":(n,d)})

def test_stats():
    s=engine.stats(np.array([1,2,3,4,100])); assert (s["median"],s["iqr"],s["mad"])==(3,2,1)

def test_payment_normalization():
    assert pay.normalize(900,"case_rate","871")[0]==900
    assert pay.normalize(1000,"per_diem","871")[0]==1000*pay.REF["871"][1]
    assert pay.normalize(.5,"pct_charge","871",40000)[0]==20000
    assert pay.normalize(.5,"pct_charge","871")[0] is None and pay.normalize(5,"pct_charge","871",9)[0] is None
    assert pay.normalize(5,"stop_loss","871")[0] is None

def test_workflow():
    r=post("s.csv",open("synthetic_mrf.csv","rb").read()); assert r.status_code==200 and r.json()["rejected"]==6
    st={b["status"] for b in c.get("/api/quality").json()}; assert st=={"INVALID","QUARANTINED"}
    found={x["id"] for x in c.get("/api/cases").json() if x["flagged"]}; truth=set(open("ground_truth.txt").read().split())
    tp=len(found&truth); print(f"\nprecision={tp/len(found):.2f} recall={tp/len(truth):.2f} flagged={len(found)} planted={len(truth)}")
    assert tp/len(truth)>=.9 and tp/len(found)>=.9
    assert "Synthetic Hospital" not in c.get("/api/cases").text+c.get("/api/graph").text+c.get("/api/report.json").text
    i=next(iter(found)); ex=c.get("/api/explain",params={"id":i}).json(); assert i in ex["detected"] and "normalization" in ex
    assert {e[2] for e in c.get("/api/graph").json()["edges"]}==found
    assert i in c.get("/api/report.csv").text and len(c.get("/api/report.json").json())==len(found)

def test_json_small_cohort_and_bad_input():
    rows=[dict(hospital_id=str(i),hospital_name="h",payer="p",drg_code="MS-DRG 64",negotiated_rate=100,rate_type="case",source_record_id=str(i)) for i in range(4)]
    assert post("a.json",json.dumps(rows)).json()["flagged"]==0
    assert c.get("/api/cases").json()[0]["confidence"]=="low"
    assert post("a.txt","x").status_code==400 and post("a.csv","a\n1").status_code==400
