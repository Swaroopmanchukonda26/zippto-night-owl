"""Zippto Night Owl — AccioJob Round 2 (Data Analyst, Gen AI).
Reproducible end-to-end analysis. Run: python analysis.py
Outputs: results/results.json, results/answers.csv, results/*.csv, data/dashboard_cube.csv
Definitions (questions.md): Night = 00:00-04:00 IST; Since launch >= 2026-09-28 00:00 IST;
cleaned delivered orders; refunds are negative rows linked by order_id (suffix -R).
Margin (cost_sheet.json): net revenue = 22%*(GMV-discount)+delivery_fee;
contribution = net revenue - rider(hour) - packaging(7) - night store cost
(2300 per night-enabled store per night since launch, all 896 store-nights,
including any with zero orders). A refund-adjusted margin sensitivity is also reported.
"""
import json, math, os
import numpy as np, pandas as pd
from scipy import stats

BASE = os.path.dirname(os.path.abspath(__file__))
LAUNCH = pd.Timestamp("2026-09-28")
CITY = {"bengaluru":"Bengaluru","bangalore":"Bengaluru","blr":"Bengaluru",
        "mumbai":"Mumbai","bombay":"Mumbai","gurugram":"Gurugram","gurgaon":"Gurugram",
        "hyderabad":"Hyderabad","hyd":"Hyderabad"}

def load_clean():
    raw = pd.read_csv(os.path.join(BASE,"orders.csv"))
    dq = {"raw_rows": int(len(raw))}
    dq["utc_rows"] = int(raw.created_at.str.endswith("Z").sum())          # Q11
    dq["utc_by_source"] = raw.groupby("source_system").apply(
        lambda x: int(x.created_at.str.endswith("Z").sum())).to_dict()
    dq["city_variants"] = raw.city.value_counts().to_dict()
    raw["city_clean"] = raw.city.str.strip().str.lower().map(CITY)
    dq["city_noncanonical_rows"] = int((raw.city != raw.city_clean).sum())
    # timestamps -> IST: legacy_pos rows are UTC (Z), app rows are IST naive
    isutc = raw.created_at.str.endswith("Z")
    ts = pd.Series(pd.NaT, index=raw.index, dtype="datetime64[ns]")
    ts[isutc] = pd.to_datetime(raw.loc[isutc,"created_at"],utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    ts[~isutc] = pd.to_datetime(raw.loc[~isutc,"created_at"])
    raw["ts_ist"] = ts
    dq["status_raw"] = raw.status.value_counts().to_dict()
    dq["test_rows_raw"] = int(raw.is_test.sum())
    # duplicates: same order_id repeated (exact copies + app/legacy_pos twins of same instant)
    dq["duplicate_rows_removed"] = int(raw.duplicated("order_id").sum())  # Q10
    dq["duplicate_order_ids"] = int(raw.order_id.duplicated().sum())
    dq["exact_duplicate_rows"] = int(raw.drop(columns=["city_clean","ts_ist"]).duplicated().sum())
    o = raw.sort_values(["order_id","source_system"]).drop_duplicates("order_id").copy()  # keep app copy
    dq["after_dedup"] = int(len(o)); dq["test_rows_after_dedup"] = int(o.is_test.sum())
    o = o[~o.is_test].copy()
    dq["after_test_removal"] = int(len(o))
    dq["status_clean"] = o.status.value_counts().to_dict()
    # refunds: negative rows, order_id = <original>-R, timestamped +6h; attach to original order
    r = o[o.status=="REFUNDED"].copy(); r["base_id"] = r.order_id.str.removesuffix("-R")
    dq["refund_rows_clean"] = int(len(r)); dq["refund_gmv_total"] = float(r.gmv.sum())
    d = o[o.status=="DELIVERED"].copy()
    d = d.join(r.groupby("base_id").gmv.sum().rename("refund_gmv"), on="order_id")
    d["refund_gmv"] = d.refund_gmv.fillna(0.0)
    d["net_gmv"] = d.gmv + d.refund_gmv
    d["hour"] = d.ts_ist.dt.hour; d["night"] = d.hour < 4
    d["since_launch"] = d.ts_ist >= LAUNCH
    d["on_time"] = d.delivered_minutes <= d.promised_minutes
    rider = pd.read_csv(os.path.join(BASE,"cost_rider_by_hour.csv")).set_index("hour").rider_cost_per_order
    costs = json.load(open(os.path.join(BASE,"cost_sheet.json")))
    d["rider_cost"] = d.hour.map(rider)
    d["net_revenue"] = costs["gross_margin_on_goods"]*(d.gmv-d.discount) + d.delivery_fee
    d["margin_pre_store"] = d.net_revenue - d.rider_cost - costs["packaging_cost_per_order"]
    d["margin_pre_store_refund_adj"] = (costs["gross_margin_on_goods"]*(d.net_gmv-d.discount)
        + d.delivery_fee - d.rider_cost - costs["packaging_cost_per_order"])
    exp = pd.read_csv(os.path.join(BASE,"experiment_assignment.csv"))
    d = d.merge(exp[["customer_id","experiment_group"]], on="customer_id", how="left")
    stores = pd.read_csv(os.path.join(BASE,"stores.csv"))
    return raw, o, d, r, exp, stores, costs, dq

def welch(a,b):
    a,b = np.asarray(a,float), np.asarray(b,float)
    diff = a.mean()-b.mean(); se = math.sqrt(a.var(ddof=1)/len(a)+b.var(ddof=1)/len(b))
    t,p = stats.ttest_ind(a,b,equal_var=False)
    return {"mean_a":float(a.mean()),"mean_b":float(b.mean()),"diff":float(diff),
            "ci95":[float(diff-1.96*se),float(diff+1.96*se)],"t":float(t),"p":float(p)}

def main():
    raw,o,d,r,exp,stores,costs,dq = load_clean()
    s = d[d.since_launch].copy(); sn, sd = s[s.night], s[~s.night]
    nights = pd.date_range(LAUNCH, s.ts_ist.max().normalize()).size       # 56
    n_night_stores = int(stores.night_enabled.sum())                      # 16
    store_nights = nights*n_night_stores                                  # 896
    store_cost_total = store_nights*costs["night_store_cost_per_store_per_night_inr"]
    # store-nights actually with orders (check zero-order store-nights are still costed)
    with_orders = sn.groupby(["store_id",sn.ts_ist.dt.date]).ngroups

    def margin_per_order(x, store_cost=0.0, col="margin_pre_store"):
        return float((x[col].sum()-store_cost)/len(x))
    city_night = {}
    for city,x in sn.groupby("city_clean"):
        sc = nights*int(stores[(stores.city==city)&stores.night_enabled].shape[0])*2300
        city_night[city] = {"orders":int(len(x)),"store_cost":float(sc),
            "margin_per_order":margin_per_order(x,sc),
            "margin_per_order_refund_adj":margin_per_order(x,sc,"margin_pre_store_refund_adj"),
            "margin_pre_store_per_order":float(x.margin_pre_store.mean())}
    worst_city = min(city_night, key=lambda c: city_night[c]["margin_per_order"])

    # hour bands
    def band(h):
        return ("00-04 Night" if h<4 else "04-06 Early" if h<6 else "06-12 Morning" if h<12
                else "12-18 Afternoon" if h<18 else "18-24 Evening")
    s["hour_band"] = s.hour.map(band)
    hb = s.groupby(["hour_band","city_clean"]).agg(orders=("order_id","count"),gmv=("gmv","sum"),
        aov=("gmv","mean"),margin_pre_store=("margin_pre_store","mean"),on_time=("on_time","mean")).reset_index()
    # final margin: night band also carries that city's night store cost
    # (2300 x 4 night stores x 56 nights); day bands have no store cost.
    # Note: there are zero 04-06 orders in this data, so that band has no rows.
    hb["store_cost_per_order"] = hb.apply(
        lambda r: (2300*4*nights)/r.orders if r.hour_band=="00-04 Night" else 0.0, axis=1)
    hb["margin_per_order"] = hb.margin_pre_store - hb.store_cost_per_order
    band_order = {"00-04 Night":0,"04-06 Early":1,"06-12 Morning":2,"12-18 Afternoon":3,"18-24 Evening":4}
    hb = hb.sort_values(by=["hour_band","city_clean"], key=lambda c: c.map(band_order) if c.name=="hour_band" else c).reset_index(drop=True)

    # experiment: per assigned user (incl. zero-order users)
    per_user = exp.set_index("customer_id").copy()
    for name,x in [("night",sn),("day_since",sd),("pre",d[~d.since_launch])]:
        per_user[name+"_orders"] = x.groupby("customer_id").size()
    per_user = per_user.fillna(0)
    g = {k:per_user[per_user.experiment_group==k] for k in ["free_delivery","control"]}
    exp_res = {"assigned":{k:int(len(v)) for k,v in g.items()},
        "night_orders":{k:int(v.night_orders.sum()) for k,v in g.items()},
        "night_per_user":{k:float(v.night_orders.mean()) for k,v in g.items()}}
    exp_res["lift_pct"] = float((exp_res["night_per_user"]["free_delivery"]/exp_res["night_per_user"]["control"]-1)*100)
    exp_res["welch_night_per_user"] = welch(g["free_delivery"].night_orders, g["control"].night_orders)
    # lift CI by delta method on log ratio
    ma,mb = exp_res["night_per_user"]["free_delivery"], exp_res["night_per_user"]["control"]
    va,vb = g["free_delivery"].night_orders.var(ddof=1)/len(g["free_delivery"]), g["control"].night_orders.var(ddof=1)/len(g["control"])
    se_log = math.sqrt(va/ma**2+vb/mb**2); lr = math.log(ma/mb)
    exp_res["lift_ci95_pct"] = [float((math.exp(lr-1.96*se_log)-1)*100), float((math.exp(lr+1.96*se_log)-1)*100)]
    exp_res["conversion_pct"] = {k:float((v.night_orders>0).mean()*100) for k,v in g.items()}
    exp_res["freq_among_converters"] = {k:float(v.loc[v.night_orders>0,"night_orders"].mean()) for k,v in g.items()}
    exp_res["aov_night"] = sn.groupby("experiment_group").gmv.mean().to_dict()
    exp_res["margin_pre_store_per_night_order"] = sn.groupby("experiment_group").margin_pre_store.mean().to_dict()
    # margin per assigned user incl. store cost allocated by group order share
    for k in g:
        share = exp_res["night_orders"][k]/len(sn)
        exp_res.setdefault("contribution_per_assigned_user",{})[k] = float(
            (sn[sn.experiment_group==k].margin_pre_store.sum()-store_cost_total*share)/len(g[k]))
    # SRM + balance
    chi,p = stats.chisquare([len(g["free_delivery"]),len(g["control"])])
    exp_res["srm"] = {"chi2":float(chi),"p":float(p)}
    exp_res["balance_pre_orders_per_user"] = welch(g["free_delivery"].pre_orders, g["control"].pre_orders)
    cust = pd.read_csv(os.path.join(BASE,"customers.csv")).merge(exp,on="customer_id")
    exp_res["balance_city"] = pd.crosstab(cust.city,cust.experiment_group,normalize="columns").round(4).to_dict()
    # novelty: weekly lift
    snw = sn.copy(); snw["week"] = ((snw.ts_ist-LAUNCH).dt.days//7)+1
    weekly = snw.groupby(["week","experiment_group"]).size().unstack(fill_value=0)
    weekly_per_user = weekly.div(pd.Series(exp_res["assigned"]),axis=1)
    weekly_lift = ((weekly_per_user.free_delivery/weekly_per_user.control-1)*100)
    exp_res["weekly"] = {"orders":weekly.to_dict(),"lift_pct":{str(k):float(v) for k,v in weekly_lift.items()}}
    slope,intercept,rval,pval,stderr = stats.linregress(weekly_lift.index, weekly_lift.values)
    exp_res["novelty_trend"] = {"lift_slope_pp_per_week":float(slope),"p":float(pval)}

    # bonus: day halo (causal, by assignment) + forecast
    halo = welch(g["free_delivery"].day_since_orders, g["control"].day_since_orders)
    night_users = set(sn.customer_id)
    sd_by_user = sd.groupby("customer_id").size()
    halo_obs = {"day_orders_per_night_user":float(sd_by_user.reindex(list(night_users)).fillna(0).mean()),
                "day_orders_per_non_night_assigned":float(sd_by_user.reindex([c for c in exp.customer_id if c not in night_users]).fillna(0).mean())}
    wk = snw.groupby("week").size()
    sl,ic,rv,pv,se = stats.linregress(wk.index,wk.values)
    forecast = [float(ic+sl*w) for w in range(9,13)]

    answers = {
      "Q1_delivered_orders_cleaned_all_16w": int(len(d)),
      "Q2_net_gmv_by_city_since_launch_ranked": s.groupby("city_clean").net_gmv.sum().sort_values(ascending=False).round(2).to_dict(),
      "Q3_night_share_pct_since_launch": float(len(sn)/len(s)*100),
      "Q4_aov_gmv": {"night":float(sn.gmv.mean()),"day":float(sd.gmv.mean())},
      "Q5_on_time_pct": {"night":float(sn.on_time.mean()*100),"day":float(sd.on_time.mean()*100)},
      "Q6_contribution_margin_per_order": {"night":margin_per_order(sn,store_cost_total),"day":margin_per_order(sd),
          "night_refund_adj":margin_per_order(sn,store_cost_total,"margin_pre_store_refund_adj"),
          "day_refund_adj":margin_per_order(sd,0,"margin_pre_store_refund_adj"),
          "night_pre_store_cost":float(sn.margin_pre_store.mean())},
      "Q7_worst_city_night_margin": {"city":worst_city, **city_night[worst_city]},
      "Q8_night_repeat_rate_pct": float((sn.groupby("customer_id").size()>=2).mean()*100),
      "Q9_refund_rate_pct": {"night":float(-sn.refund_gmv.sum()/sn.gmv.sum()*100),
                             "day":float(-sd.refund_gmv.sum()/sd.gmv.sum()*100)},
      "Q10_duplicate_rows_removed": dq["duplicate_rows_removed"],
      "Q11_utc_rows_raw": dq["utc_rows"],
      "Q12_experiment": {"free_delivery_per_user":exp_res["night_per_user"]["free_delivery"],
          "control_per_user":exp_res["night_per_user"]["control"],"lift_pct":exp_res["lift_pct"]},
    }
    results = {"data_quality":dq,"nights_since_launch":int(nights),"night_stores":n_night_stores,
        "store_nights_costed":int(store_nights),"store_nights_with_orders":int(with_orders),
        "store_cost_total":float(store_cost_total),"answers":answers,"city_night_margin":city_night,
        "experiment":exp_res,"bonus":{"day_halo_welch":halo,"day_halo_observational":halo_obs,
        "weekly_night_orders":{str(k):int(v) for k,v in wk.items()},
        "forecast_next_4w_night_orders":forecast,"forecast_slope_per_week":float(sl)}}
    os.makedirs(os.path.join(BASE,"results"),exist_ok=True); os.makedirs(os.path.join(BASE,"data"),exist_ok=True)
    json.dump(results,open(os.path.join(BASE,"results/results.json"),"w"),indent=2,default=str)
    hb.to_csv(os.path.join(BASE,"results/margin_by_hourband_city.csv"),index=False)
    # flat answer table
    rows=[("Q1","Delivered orders after cleaning (16w)",answers["Q1_delivered_orders_cleaned_all_16w"])]
    for c,v in answers["Q2_net_gmv_by_city_since_launch_ranked"].items(): rows.append(("Q2",f"Net GMV since launch — {c} (INR)",round(v,2)))
    rows += [("Q3","Night share of orders since launch (%)",round(answers["Q3_night_share_pct_since_launch"],4)),
      ("Q4","AOV night (INR)",round(answers["Q4_aov_gmv"]["night"],2)),("Q4","AOV day (INR)",round(answers["Q4_aov_gmv"]["day"],2)),
      ("Q5","On-time % night",round(answers["Q5_on_time_pct"]["night"],4)),("Q5","On-time % day",round(answers["Q5_on_time_pct"]["day"],4)),
      ("Q6","Contribution margin/order night (INR)",round(answers["Q6_contribution_margin_per_order"]["night"],2)),
      ("Q6","Contribution margin/order day (INR)",round(answers["Q6_contribution_margin_per_order"]["day"],2)),
      ("Q7","Most negative night margin city",f"{worst_city} ({city_night[worst_city]['margin_per_order']:.2f} INR/order)"),
      ("Q8","Night repeat rate (%)",round(answers["Q8_night_repeat_rate_pct"],4)),
      ("Q9","Refund rate night (% GMV)",round(answers["Q9_refund_rate_pct"]["night"],4)),
      ("Q9","Refund rate day (% GMV)",round(answers["Q9_refund_rate_pct"]["day"],4)),
      ("Q10","Duplicate order rows removed",answers["Q10_duplicate_rows_removed"]),
      ("Q11","Raw rows with UTC timestamps",answers["Q11_utc_rows_raw"]),
      ("Q12","Night orders/assigned user — free delivery",round(answers["Q12_experiment"]["free_delivery_per_user"],6)),
      ("Q12","Night orders/assigned user — control",round(answers["Q12_experiment"]["control_per_user"],6)),
      ("Q12","Lift (%)",round(answers["Q12_experiment"]["lift_pct"],4))]
    queries = {
      "Q1":"SELECT COUNT(*) FROM cleaned;",
      "Q2":"SELECT city_clean, SUM(net_gmv) FROM cleaned WHERE since_launch GROUP BY 1 ORDER BY 2 DESC;",
      "Q3":"SELECT 100.0*SUM(night)/COUNT(*) FROM cleaned WHERE since_launch;",
      "Q4":"SELECT night, AVG(gmv) FROM cleaned WHERE since_launch GROUP BY 1;",
      "Q5":"SELECT night, 100.0*AVG(delivered_minutes<=promised_minutes) FROM cleaned WHERE since_launch GROUP BY 1;",
      "Q6":"SELECT night, (SUM(margin_pre_store)-CASE WHEN night THEN 2300*16*56 ELSE 0 END)/COUNT(*) FROM margin_cte GROUP BY 1; -- full CTE in queries.sql",
      "Q7":"SELECT city_clean, (SUM(margin_pre_store)-2300*4*56)/COUNT(*) FROM margin_cte WHERE night GROUP BY 1 ORDER BY 2; -- full CTE in queries.sql",
      "Q8":"SELECT 100.0*AVG(n>=2) FROM (SELECT customer_id, COUNT(*) n FROM cleaned WHERE since_launch AND night GROUP BY 1);",
      "Q9":"SELECT night, -100.0*SUM(refund_gmv)/SUM(gmv) FROM cleaned WHERE since_launch GROUP BY 1;",
      "Q10":"SELECT COUNT(*)-COUNT(DISTINCT order_id) FROM orders_raw;",
      "Q11":"SELECT COUNT(*) FROM orders_raw WHERE created_at LIKE '%Z';",
      "Q12":"SELECT experiment_group, AVG(night_orders) FROM per_user GROUP BY 1; -- per_user CTE in queries.sql"}
    ans_df = pd.DataFrame(rows,columns=["question","metric","answer"])
    ans_df["query"] = ans_df.question.map(queries)
    ans_df.to_csv(os.path.join(BASE,"results/answers.csv"),index=False)
    # dashboard cube (since launch) + repeat cube
    s["date"]=s.ts_ist.dt.date; s["week"]=((s.ts_ist-LAUNCH).dt.days//7)+1
    cube=s.groupby(["date","week","city_clean","hour","night","experiment_group"]).agg(
        orders=("order_id","count"),gmv=("gmv","sum"),net_gmv=("net_gmv","sum"),
        refund_gmv=("refund_gmv","sum"),margin_pre_store=("margin_pre_store","sum"),
        on_time_orders=("on_time","sum"),customers=("customer_id","nunique")).reset_index()
    cube.to_csv(os.path.join(BASE,"data/dashboard_cube.csv"),index=False)
    rep=sn.groupby(["city_clean","experiment_group","customer_id"]).size().rename("n").reset_index()
    rep.groupby(["city_clean","experiment_group"]).agg(customers=("customer_id","count"),
        repeaters=("n",lambda x:int((x>=2).sum()))).reset_index().to_csv(
        os.path.join(BASE,"data/repeat_cube.csv"),index=False)
    print(json.dumps(answers,indent=2,default=str))
    print("experiment lift CI",exp_res["lift_ci95_pct"],"p",exp_res["welch_night_per_user"]["p"])
    return results

if __name__=="__main__":
    main()
