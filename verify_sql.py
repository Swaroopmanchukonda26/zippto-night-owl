"""Cross-check pandas answers (results/results.json) against independent DuckDB SQL."""
import duckdb, json, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
con = duckdb.connect()
sql = open("queries.sql").read()
# execute view creation, then each SELECT statement separately
stmts = [s.strip() for s in sql.split(";\n") if s.strip() and "SELECT" in s.upper()]
con.execute(stmts[0])  # CREATE VIEW cleaned
out = []
for s in stmts[1:]:
    # strip leading comment lines
    q = "\n".join(l for l in s.splitlines() if not l.strip().startswith("--"))
    out.append(con.execute(q).fetchall())
for i, rows in enumerate(out, 1):
    print(f"Q{i}: {rows}")
r = json.load(open("results/results.json"))["answers"]
assert out[0][0][0] == r["Q1_delivered_orders_cleaned_all_16w"]
assert abs(out[2][0][0] - r["Q3_night_share_pct_since_launch"]) < 1e-6
assert out[9][0][0] == r["Q10_duplicate_rows_removed"] and out[10][0][0] == r["Q11_utc_rows_raw"]
# assert every one of the 12 answers against pandas (tolerance 0.01 / 1e-4)
def close(a,b,tol=0.01): assert abs(float(a)-float(b))<tol, (a,b)
for city,val in out[1]: close(val, r["Q2_net_gmv_by_city_since_launch_ranked"][city])
q4={bool(k):v for k,v in out[3]}; close(q4[True],r["Q4_aov_gmv"]["night"]); close(q4[False],r["Q4_aov_gmv"]["day"])
q5={bool(k):v for k,v in out[4]}; close(q5[True],r["Q5_on_time_pct"]["night"],1e-4); close(q5[False],r["Q5_on_time_pct"]["day"],1e-4)
q6={bool(k):v for k,v in out[5]}; close(q6[True],r["Q6_contribution_margin_per_order"]["night"]); close(q6[False],r["Q6_contribution_margin_per_order"]["day"])
assert out[6][0][0]==r["Q7_worst_city_night_margin"]["city"]; close(out[6][0][1],r["Q7_worst_city_night_margin"]["margin_per_order"])
close(out[7][0][0],r["Q8_night_repeat_rate_pct"],1e-4)
q9={bool(k):v for k,v in out[8]}; close(q9[True],r["Q9_refund_rate_pct"]["night"],1e-4); close(q9[False],r["Q9_refund_rate_pct"]["day"],1e-4)
q12={k:v for k,v in out[11]}
close(q12["free_delivery"],r["Q12_experiment"]["free_delivery_per_user"],1e-6)
close(q12["control"],r["Q12_experiment"]["control_per_user"],1e-6)
close((q12["free_delivery"]/q12["control"]-1)*100,r["Q12_experiment"]["lift_pct"],1e-4)
print("SQL vs pandas: ALL 12 answers match")
