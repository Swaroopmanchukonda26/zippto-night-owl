"""Zippto Night Owl — Streamlit dashboard (AccioJob Round 2).
Run: streamlit run app.py   Data: data/dashboard_cube.csv (built by analysis.py)
"""
import json, os
import pandas as pd, plotly.express as px, streamlit as st

BASE = os.path.dirname(os.path.abspath(__file__))
st.set_page_config(page_title="Zippto Night Owl", page_icon="🦉", layout="wide")
st.markdown("""<style>
.stApp{background:linear-gradient(160deg,#0b1026,#141b3d 55%,#1d1440);color:#eef}
h1,h2,h3{color:#ffd166!important} [data-testid=stMetricValue]{color:#7bf1a8}
[data-testid=stMetric]{background:rgba(255,255,255,.06);border:1px solid rgba(255,209,102,.35);
border-radius:14px;padding:12px}</style>""", unsafe_allow_html=True)

cube = pd.read_csv(os.path.join(BASE,"data/dashboard_cube.csv"), parse_dates=["date"])
rep = pd.read_csv(os.path.join(BASE,"data/repeat_cube.csv"))
res = json.load(open(os.path.join(BASE,"results/results.json")))
A = res["answers"]

st.title("Zippto Night Owl - do late night orders make money?")
st.caption("Midnight to 4 AM delivery. 4 cities. 8 weeks from 28 Sep 2026. Cleaned delivered orders, IST.")

with st.sidebar:
    st.header("Filters")
    cities = st.multiselect("City", sorted(cube.city_clean.unique()), default=sorted(cube.city_clean.unique()))
    band = st.selectbox("Hour band", ["All","Night 00–04","Day 04–24","04–06","06–12","12–18","18–24","00–01","01–02","02–03","03–04"])
    weeks = st.slider("Week since launch", 1, 8, (1,8))
    groups = st.multiselect("Experiment group", ["free_delivery","control"], default=["free_delivery","control"])
    drill = st.selectbox("Drill-down by", ["city_clean","week","hour","experiment_group"])

f = cube[cube.city_clean.isin(cities) & cube.week.between(*weeks) & cube.experiment_group.isin(groups)].copy()
if band == "Night 00–04": f = f[f.night==True]
elif band == "Day 04–24": f = f[f.night==False]  # day = everything not 00-04; no 04-06 orders in data
elif band in ("04–06","06–12","12–18","18–24"):
    lo,hi = int(band[:2]), int(band[3:5]); f = f[f.hour.between(lo,hi-1)]
elif "–" in band and band[0].isdigit(): f = f[f.hour == int(band[:2])]
# night store cost: 2300 x 4 stores/city x nights in scope, allocated by selected night-order share
scope = cube[cube.city_clean.isin(cities) & cube.week.between(*weeks)]
nights_in_scope = scope[scope.night==True].date.nunique()
store_cost_total = 2300*4*len(cities)*nights_in_scope
night_sel, night_scope = f[f.night==True].orders.sum(), scope[scope.night==True].orders.sum()
store_cost = store_cost_total*(night_sel/night_scope) if night_scope else 0

orders, gmv = f.orders.sum(), f.gmv.sum()
margin = (f.margin_pre_store.sum()-store_cost)/orders if orders else 0
repeat_f = rep[rep.city_clean.isin(cities) & rep.experiment_group.isin(groups)]
repeat_rate = 100*repeat_f.repeaters.sum()/repeat_f.customers.sum() if repeat_f.customers.sum() else 0
k = st.columns(6)
k[0].metric("Orders", f"{orders:,}")
k[1].metric("GMV", f"₹{gmv/1e7:.2f} cr")
k[2].metric("AOV", f"₹{gmv/orders:.0f}" if orders else "—")
k[3].metric("Margin / order", f"₹{margin:.2f}", delta="after night store cost" if night_sel else "day only")
k[4].metric("On-time %", f"{100*f.on_time_orders.sum()/orders:.1f}%" if orders else "—")
k[5].metric("Night repeat % (8 wks)", f"{repeat_rate:.1f}%")
st.caption("Repeat % is for the full 8 weeks by selected city/group. Other KPIs follow all filters. Margin includes night store cost spread over selected night orders.")

c1,c2 = st.columns(2)
by = f.groupby(drill).agg(orders=("orders","sum"),gmv=("gmv","sum"),
        margin_pre=("margin_pre_store","sum"),on_time_orders=("on_time_orders","sum")).reset_index()
by["on_time_pct"] = 100*by.on_time_orders/by.orders
by["aov"] = by.gmv/by.orders; by["margin_per_order_pre_store"] = by.margin_pre/by.orders
c1.plotly_chart(px.bar(by,x=drill,y="orders",color=drill,title=f"Orders by {drill}",
    template="plotly_dark"),use_container_width=True)
c2.plotly_chart(px.bar(by,x=drill,y="margin_per_order_pre_store",color=drill,
    title="Margin per order before store cost (Rs)",template="plotly_dark"),use_container_width=True)
trend = f.groupby(["week","night"]).orders.sum().reset_index()
trend["segment"] = trend.night.map({True:"Night",False:"Day"})
st.plotly_chart(px.line(trend,x="week",y="orders",color="segment",markers=True,
    title="Orders every week, night vs day",template="plotly_dark"),use_container_width=True)
st.dataframe(by,use_container_width=True)

st.header("What I found")
st.markdown(f"""I found that **one night order loses Rs {abs(A['Q6_contribution_margin_per_order']['night']):.2f}** after rider,
packaging and store cost. One day order makes Rs {A['Q6_contribution_margin_per_order']['day']:.2f}.
Free delivery gave **{A['Q12_experiment']['lift_pct']:.1f}%** more night orders
(95% CI {res['experiment']['lift_ci95_pct'][0]:.1f} to {res['experiment']['lift_ci95_pct'][1]:.1f}%, p<0.001),
but by week 8 this lift was almost zero. I think people tried it because it was new.
Keep night delivery only where orders can pay store cost. Bengaluru is close to zero.
Take delivery fee, and reduce night stores in Hyderabad and Gurugram.""")

st.header("The 12 answers")
st.dataframe(pd.read_csv(os.path.join(BASE,"results/answers.csv")),use_container_width=True)

st.header("Ask the data")
q = st.text_input("Try: 'margin Hyderabad', 'aov night', 'repeat', 'experiment lift', 'refund Mumbai'")
if q:
    ql = q.lower(); city = next((c for c in cities if c.lower() in ql), None)
    sub = cube[cube.city_clean==city] if city else cube
    if "margin" in ql and city:
        st.info(f"{city} night margin/order: ₹{res['city_night_margin'][city]['margin_per_order']:.2f} "
                f"({res['city_night_margin'][city]['orders']:,} night orders)")
    elif "aov" in ql:
        st.info(f"AOV night ₹{A['Q4_aov_gmv']['night']:.2f} vs day ₹{A['Q4_aov_gmv']['day']:.2f}")
    elif "repeat" in ql:
        st.info(f"Night repeat rate {A['Q8_night_repeat_rate_pct']:.1f}% of night customers ordered 2+ times")
    elif "lift" in ql or "experiment" in ql:
        st.info(f"Free delivery {A['Q12_experiment']['free_delivery_per_user']:.3f} vs control "
                f"{A['Q12_experiment']['control_per_user']:.3f} night orders/user = +{A['Q12_experiment']['lift_pct']:.1f}% lift")
    elif "refund" in ql:
        st.info(f"Refund rate night {A['Q9_refund_rate_pct']['night']:.2f}% of GMV vs day {A['Q9_refund_rate_pct']['day']:.2f}%")
    elif "order" in ql:
        st.info(f"{int(sub.orders.sum()):,} orders since launch" + (f" in {city}" if city else ""))
    else:
        st.warning("Ask about margin, AOV, repeat, lift, refunds or orders (add a city name for city answers).")
