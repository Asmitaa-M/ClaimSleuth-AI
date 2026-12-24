"""SYNTHETIC data only. Labels are kept separately and never used by the model."""
import csv, random
random.seed(7); rows=[]; labels=[]
drgs={"871":15000,"470":18000,"291":11000,"064":13000}; G={"871":4.7,"470":2.2,"291":3.9,"064":4.5}
for h in range(24):
    for p in ["PayerA","PayerB","PayerC"]:
        for d,base in drgs.items():
            rid=f"R{len(rows):04}"; rate=base*random.uniform(.88,1.12); m="case_rate"
            if h==3 and p=="PayerA": rate*=2.4; labels.append(f"H03:{rid}")
            if h==11 and p=="PayerB" and d in("470","871"): rate*=.35; labels.append(f"H11:{rid}")
            if h%4==0: m="per_diem"; rate=rate/G[d]
            rows.append(dict(hospital_id=f"H{h:02}",hospital_name=f"Synthetic Hospital {h:02}",payer=p,drg_code=d,negotiated_rate=round(rate,2),rate_type="usd_per_case",method=m,gross_charge="",p10="",p90="",median_allowed="",source_record_id=rid,state=["TX","OH","CA"][h%3],hospital_type=["teaching","community"][h%2]))
rows += [dict(rows[0]), dict(rows[1],source_record_id="BAD1",negotiated_rate=-5), dict(rows[2],source_record_id="BAD2",negotiated_rate=""),
 dict(rows[3],source_record_id="BAD3",negotiated_rate=9999999), dict(rows[4],source_record_id="BAD4",drg_code="APR-DRG 720"),
 dict(rows[5],source_record_id="BAD5",p10=500,median_allowed=100,p90=200)]
with open("synthetic_mrf.csv","w",newline="") as f:
    w=csv.DictWriter(f,rows[0]); w.writeheader(); w.writerows(rows)
open("ground_truth.txt","w").write("\n".join(labels))
