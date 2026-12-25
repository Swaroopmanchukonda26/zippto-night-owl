"""Make report.pdf from results/results.json. I keep the numbers from analysis.py here, I do not recalculate them."""
import json, os, csv, html
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak

BASE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(BASE, "results/results.json")))
A, E, DQ = R["answers"], R["experiment"], R["data_quality"]

# two simple charts
cities = list(R["city_night_margin"])
margins = [R["city_night_margin"][c]["margin_per_order"] for c in cities]
plt.figure(figsize=(6, 3))
plt.bar(cities, margins, color=["#c0392b" if m < -20 else "#e67e22" for m in margins])
plt.axhline(0, color="k"); plt.ylabel("Rs per night order")
plt.title("Margin per night order, by city"); plt.tight_layout()
plt.savefig(os.path.join(BASE, "results/chart_city_margin.png"), dpi=160); plt.close()

weeks = list(E["weekly"]["lift_pct"]); lifts = list(E["weekly"]["lift_pct"].values())
plt.figure(figsize=(6, 3)); plt.plot(weeks, lifts, marker="o"); plt.axhline(0, color="k")
plt.xlabel("Week after launch"); plt.ylabel("Free delivery lift %")
plt.title("Free delivery lift, week by week"); plt.tight_layout()
plt.savefig(os.path.join(BASE, "results/chart_lift.png"), dpi=160); plt.close()

ss = getSampleStyleSheet()
H = ParagraphStyle("H", parent=ss["Heading1"], fontSize=15, leading=18, textColor=colors.black, spaceBefore=10, spaceAfter=6)
B = ParagraphStyle("B", parent=ss["BodyText"], fontSize=10.5, leading=15, spaceAfter=6)

CELL = ParagraphStyle("CELL", parent=ss["BodyText"], fontSize=8.5, leading=11, spaceAfter=0)
CELLH = ParagraphStyle("CELLH", parent=CELL, fontName="Helvetica-Bold")

def tbl(data, widths=None):
    # Every cell is a Paragraph so long text wraps inside its column
    # instead of running over the next column / off the page.
    wrapped = [[Paragraph(str(c), CELLH if r == 0 else CELL) for c in row]
               for r, row in enumerate(data)]
    t = Table(wrapped, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#eeeeee")),
        ("GRID", (0,0), (-1,-1), .4, colors.grey),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("LEFTPADDING", (0,0), (-1,-1), 5), ("RIGHTPADDING", (0,0), (-1,-1), 5),
        ("TOPPADDING", (0,0), (-1,-1), 4), ("BOTTOMPADDING", (0,0), (-1,-1), 4)]))
    return t

def p(x, style=B):
    return Paragraph(x, style)

story = [
 p("Zippto Night Owl: do late night orders make money?", H),
 p("Swaroop Manchukonda. AccioJob Round 2, Data Analyst (Gen AI)."),
 p("Night means 12 AM to 4 AM IST. Since launch means on or after 28 Sep 2026. "
   "I used cleaned, delivered orders only. My code is in analysis.py and queries.sql. "
   "I checked the 12 answers in pandas and again in SQL. Both gave the same answers. "
   "The dashboard is app.py in Streamlit (M5)."),
 p("<b>My answer:</b> night orders lose money. After all costs, one night order loses "
   f"Rs {abs(A['Q6_contribution_margin_per_order']['night']):.2f}. One day order makes "
   f"Rs {A['Q6_contribution_margin_per_order']['day']:.2f}. Free delivery gave "
   f"{A['Q12_experiment']['lift_pct']:.1f}% more night orders, but by week 8 this lift was gone. "
   "So the CFO is right about money. Growth is also right that people order again at night. "
   "But repeat orders are not enough to pay for keeping 16 stores open."),

 p("M1. Cleaning the data", H),
 p("The raw data had some problems. This is what I found and what I did:"),
 tbl([["Problem", "How many rows", "What I did"],
  ["Same order came twice. Some were exact copies. Some came once from the app and once from legacy_pos.",
   f"{DQ['duplicate_rows_removed']:,} rows removed ({DQ['exact_duplicate_rows']:,} exact copies)",
   "I kept one row per order_id. I kept the app row."],
  ["Time was mixed. legacy_pos time was in UTC. App time was in IST.",
   f"{DQ['utc_rows']:,} rows in UTC",
   "I changed UTC to IST by adding 5 hours 30 minutes. This is important. If I miss this, night orders will be counted wrong."],
  ["City names were written in many ways. Bombay, BLR, Bangalore, Hyd, Gurgaon, small letters, extra spaces.",
   f"{DQ['city_noncanonical_rows']:,} rows, 13 spellings",
   "I changed all to Bengaluru, Mumbai, Gurugram and Hyderabad. I checked with store city. No mismatch was left."],
  ["Test orders", f"{DQ['test_rows_raw']:,} rows in raw data, {DQ['test_rows_after_dedup']:,} after removing duplicates",
   "I removed them."],
  ["Refunds came as separate negative rows. The id had -R at the end, and time was 6 hours later.",
   f"{DQ['refund_rows_clean']:,} rows, Rs {abs(DQ['refund_gmv_total'])/1e5:.1f} lakh",
   "I joined the refund back to the first order. Net GMV is GMV minus refund. I used the city and night/day of the first order, not the refund time."],
  ["Cancelled orders", f"{DQ['status_raw']['CANCELLED']:,} in raw data, {DQ['status_clean']['CANCELLED']:,} after cleaning duplicates and test orders", "I removed them. I used delivered orders only."],
  ["Missing delivery time", "18,921 rows in raw data", "I checked. All of these were cancelled or refund rows. No delivered order was missing delivery time, so on-time % is safe. Promo code was blank in many rows. That only means no promo was used."],
  ["Total rows",
   f"Raw {DQ['raw_rows']:,} to {DQ['after_dedup']:,} after duplicates, to {DQ['after_test_removal']:,} after test orders, to {A['Q1_delivered_orders_cleaned_all_16w']:,} delivered",
   ""]],
  [58*mm, 38*mm, 74*mm]),
]
ans = [["No.", "Question", "Answer"],
 ["1", "Delivered orders after cleaning, all 16 weeks", f"{A['Q1_delivered_orders_cleaned_all_16w']:,}"],
 ["2", "Net GMV by city since launch, in order", "; ".join(f"{c} Rs {v/1e7:.3f} cr" for c, v in A["Q2_net_gmv_by_city_since_launch_ranked"].items())],
 ["3", "Night orders as share of all orders since launch", f"{A['Q3_night_share_pct_since_launch']:.2f}%"],
 ["4", "Average order value, night / day", f"Rs {A['Q4_aov_gmv']['night']:.2f} / Rs {A['Q4_aov_gmv']['day']:.2f}"],
 ["5", "On-time %, night / day", f"{A['Q5_on_time_pct']['night']:.2f}% / {A['Q5_on_time_pct']['day']:.2f}%"],
 ["6", "Margin per order, night / day", f"Rs {A['Q6_contribution_margin_per_order']['night']:.2f} / Rs {A['Q6_contribution_margin_per_order']['day']:.2f}"],
 ["7", "City with worst night margin", f"Hyderabad, Rs {R['city_night_margin']['Hyderabad']['margin_per_order']:.2f} per order"],
 ["8", "Night repeat rate, 2 or more night orders", f"{A['Q8_night_repeat_rate_pct']:.2f}%"],
 ["9", "Refund rate, night / day, % of GMV", f"{A['Q9_refund_rate_pct']['night']:.2f}% / {A['Q9_refund_rate_pct']['day']:.2f}%"],
 ["10", "Duplicate rows removed", f"{A['Q10_duplicate_rows_removed']:,}"],
 ["11", "Raw rows with UTC time", f"{A['Q11_utc_rows_raw']:,}"],
 ["12", "Night orders per user, free delivery vs control", f"{A['Q12_experiment']['free_delivery_per_user']:.4f} vs {A['Q12_experiment']['control_per_user']:.4f}, lift +{A['Q12_experiment']['lift_pct']:.2f}%"]]
# M2 table: final margin per order by hour band and city (from analysis.py output)
_hb = list(csv.DictReader(open(os.path.join(BASE, "results/margin_by_hourband_city.csv"))))
_cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
_bands = ["00-04 Night", "06-12 Morning", "12-18 Afternoon", "18-24 Evening"]
_m2 = [["Hour band"] + _cities]
for _b in _bands:
    _row = [_b]
    for _c in _cities:
        _r = next(x for x in _hb if x["hour_band"] == _b and x["city_clean"] == _c)
        _row.append(f"Rs {float(_r['margin_per_order']):.2f} ({int(_r['orders']):,} orders)")
    _m2.append(_row)

story += [
 p("M2. Money per order", H),
 p(f"I used the cost sheet. Net revenue is 22% of (GMV minus discount), plus delivery fee. "
   f"At night, average order value is Rs {A['Q4_aov_gmv']['night']:.0f}. In day it is Rs {A['Q4_aov_gmv']['day']:.0f}. "
   f"Rider cost is Rs 58 at night and Rs 34 in day. Packaging is Rs 7. "
   f"Before store cost, a night order makes Rs {A['Q6_contribution_margin_per_order']['night_pre_store_cost']:.2f}."),
 p(f"Then store cost comes. It is Rs 2,300 per store per night. There are 16 stores and 56 nights. "
   f"So total store cost is Rs {R['store_cost_total']/1e5:.2f} lakh. I counted all {R['store_nights_costed']} store-nights, "
   f"even if a store had no order that night. In this data, every store-night had some orders. "
   f"Store cost per night order is Rs {R['store_cost_total']/29343:.2f}. "
   f"So final night margin is <b>minus Rs {abs(A['Q6_contribution_margin_per_order']['night']):.2f} per order</b>."),
 p(f"I also checked after taking refunds. Then night is minus Rs {abs(A['Q6_contribution_margin_per_order']['night_refund_adj']):.2f} "
   f"and day is Rs {A['Q6_contribution_margin_per_order']['day_refund_adj']:.2f}. The answer does not change. Nights still lose money."),
 p("City wise, Bengaluru is minus Rs 1.77 per night order. Mumbai is minus Rs 9.41. These two are close to zero. "
   "Hyderabad is minus Rs 52.14 and Gurugram is minus Rs 50.65. The reason is simple. All cities have 4 stores, "
   "so store cost is same. But Hyderabad and Gurugram get about half the night orders of Bengaluru. "
   "The table below is margin per order by hour band and city. Night row is after store cost. "
   "There were no orders from 4 AM to 6 AM, so that band is empty. Full details are in results/margin_by_hourband_city.csv."),
 tbl(_m2, [34*mm, 34*mm, 34*mm, 34*mm, 34*mm]),
 Spacer(1, 4*mm),
 Image(os.path.join(BASE, "results/chart_city_margin.png"), width=150*mm, height=75*mm),

 p("M3. Answers to the 12 questions", H),
 p("I kept the query for each question with my answers. The SQL is in queries.sql, and each answer with its query is also in results/answers.csv. I ran the same questions in pandas and in SQL. All 12 answers matched."),
 tbl(ans, [10*mm, 68*mm, 92*mm]),

 p("M4. Free delivery experiment", H),
 p(f"First I checked if groups were fair. Free delivery group had {E['assigned']['free_delivery']:,} users. "
   f"Control group had {E['assigned']['control']:,} users. SRM test p value is {E['srm']['p']:.2f}, so group sizes look fine. "
   f"City mix was also similar. Before launch, orders per user were {E['balance_pre_orders_per_user']['mean_a']:.2f} and "
   f"{E['balance_pre_orders_per_user']['mean_b']:.2f} (p = {E['balance_pre_orders_per_user']['p']:.2f}). So both groups were similar at start."),
 p(f"After launch, free delivery users placed {A['Q12_experiment']['free_delivery_per_user']:.3f} night orders per user. "
   f"Control users placed {A['Q12_experiment']['control_per_user']:.3f}. Lift is <b>+{A['Q12_experiment']['lift_pct']:.1f}%</b>. "
   f"95% confidence interval is {E['lift_ci95_pct'][0]:.1f}% to {E['lift_ci95_pct'][1]:.1f}%. Welch test p value is {E['welch_night_per_user']['p']:.1e}. "
   "So the lift is real. It is not just luck."),
 p(f"But how did lift come? Not from new users. Users who ordered at night were {E['conversion_pct']['free_delivery']:.1f}% in free delivery "
   f"and {E['conversion_pct']['control']:.1f}% in control. Almost same. The change was in repeat orders. "
   f"One night user ordered {E['freq_among_converters']['free_delivery']:.2f} times in free delivery and "
   f"{E['freq_among_converters']['control']:.2f} times in control. Average order value did not change much. "
   f"It was Rs {E['aov_night']['free_delivery']:.0f} vs Rs {E['aov_night']['control']:.0f}."),
 p(f"Money side is bad. When delivery fee of Rs 25 is removed, margin before store cost falls to "
   f"Rs {E['margin_pre_store_per_night_order']['free_delivery']:.2f} per night order. Control is Rs {E['margin_pre_store_per_night_order']['control']:.2f}. "
   f"Per assigned user, free delivery is Rs {E['contribution_per_assigned_user']['free_delivery']:.2f} and control is "
   f"Rs {E['contribution_per_assigned_user']['control']:.2f}. So we got more orders, but we lost more money."),
 p(f"Also, lift did not stay. In week 1 lift was {E['weekly']['lift_pct']['1']:.0f}%. In week 8 it was {E['weekly']['lift_pct']['8']:.0f}%. "
   f"It fell by about {abs(E['novelty_trend']['lift_slope_pp_per_week']):.1f} points every week (p = {E['novelty_trend']['p']:.3f}). "
   "I think people tried it because it was new and free. It does not look like a strong habit."),
 Image(os.path.join(BASE, "results/chart_lift.png"), width=150*mm, height=75*mm),

 p("M5. Dashboard", H),
 p("My dashboard is in app.py. I made it in Streamlit. On top it shows orders, GMV, average order value, "
   "margin per order, repeat rate and on-time %. I can filter by city, hour band, week and experiment group. "
   "There is also a drill-down by city, week, hour or experiment group, and a small ask-the-data box. "
   "The numbers in dashboard come from the same cleaned data as this report."),
 p(f"<b>Bonus checks.</b> I checked if night users also order more in day time. Free delivery users placed {R['bonus']['day_halo_welch']['mean_a']:.2f} day orders per user. "
   f"Control placed {R['bonus']['day_halo_welch']['mean_b']:.2f}. Difference is {R['bonus']['day_halo_welch']['diff']:+.3f}, p = {R['bonus']['day_halo_welch']['p']:.2f}. "
   "So I do not see a clear day benefit from free night delivery."),
 p(f"Night orders are slowly going down, about {abs(R['bonus']['forecast_slope_per_week']):.0f} orders per week. "
   "My simple forecast for next 4 weeks is " +
   ", ".join(f"{x:,.0f}" for x in R["bonus"]["forecast_next_4w_night_orders"]) +
   " night orders. I used only 8 weeks of data and a straight line, so please take this as a rough idea only. "
   "I also added a small ask-the-data box in the dashboard."),

 PageBreak(),
 p("M6. Memo for CFO", H),
 p("<b>What I suggest:</b> do not grow midnight to 4 AM delivery like this. Keep night delivery in Bengaluru. "
   "In Mumbai, keep it only with delivery fee. In Hyderabad and Gurugram, reduce night stores or pause for some time. "
   "Stop free delivery. Take the Rs 25 night fee."),
 p("<b>Reason 1. Nights lose money.</b> One night order loses Rs 21.52 after rider, packaging and store cost. "
   "After refunds, loss is Rs 24.36. Day order makes Rs 97.17. Main problem is store cost. "
   "Total store cost is Rs 20.61 lakh for 29,343 night orders. Bengaluru loses only Rs 1.77 per order. Hyderabad loses Rs 52.14."),
 p("<b>Reason 2. Free delivery does not help money.</b> It gave 14.9% more night orders. "
   "95% confidence interval is 10.1% to 19.8%, and p is less than 0.001. But money per user was minus Rs 24.62 in free delivery "
   "and minus Rs 5.36 in control. Order value did not increase. Lift fell from 37% to 0% in 8 weeks. "
   "Day orders also did not increase in a clear way (p = 0.28)."),
 p("<b>Reason 3. Service is good, but order value is small.</b> Night on-time is 80.3%. Day on-time is 66.6%. "
   "85.7% of night customers order again. This part is good. But night order value is Rs 475 and day is Rs 575. "
   "Refund rate is 2.72% at night and 1.81% in day. This small order cannot pay Rs 58 rider cost and about Rs 70 store cost per order."),
 p("<b>Risks:</b> if we close stores, some repeat customers may go to another app. Bengaluru is near zero now, "
   "but orders are slowly falling, about 52 orders per week. Refund or rider cost can also increase. "
   "So I suggest a small test for 4 weeks. Take delivery fee. Keep fewer stores in Hyderabad and Gurugram. "
   "Check margin per order every week. If loss is still more than Rs 10 per order, stop night delivery there."),

 PageBreak(),
 p("M7. How I used AI, and where it was wrong", H),
 p("I used AI help for writing code, making the SQL check, building the dashboard, and making this report. "
   "It also suggested checks like SRM, confidence interval and weekly lift. I did not trust the first answer. "
   "I calculated the main numbers two times, once in pandas and once in SQL. All 12 answers matched. "
   "I also opened some duplicate rows and refund rows and saw them myself."),
 p("AI was wrong in the start. It took all times as IST. But 102,224 legacy_pos rows were in UTC. "
   "If I kept that, those orders would shift by 5.5 hours and night counting would go wrong. "
   "It also first divided store cost only on store-nights with orders. I fixed both after reading questions.md and cost_sheet.json again. "
   "For margin, I followed the cost sheet. I also showed the refund-adjusted number, so my choice does not hide the result."),

 p("Appendix. Where my work is", H),
 p("I did not paste all the code in this report. It is in my repo, so it is easy to open and check. "
   "My SQL queries for the 12 questions are in queries.sql. Each answer and its query are also in results/answers.csv. "
   "My pandas work is in analysis.py. I ran both ways and all 12 answers matched."),
 p("The dashboard code is in app.py. The other result files are in the results folder, like margin by hour band and city. "
   "If any number in this report looks wrong, please check it from these files. That is how I checked it myself."),
]

SimpleDocTemplate(os.path.join(BASE, "report.pdf"), pagesize=A4,
    leftMargin=18*mm, rightMargin=18*mm, topMargin=16*mm, bottomMargin=16*mm,
    title="Zippto Night Owl - Swaroop Manchukonda").build(story)
print("report.pdf built")
