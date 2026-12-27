"""Zippto Night Owl | python app.py --prepare, then streamlit run app.py."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
ASSETS = ROOT / "dashboard" / "data"
DATA = ASSETS / "launch.parquet"
EXPERIMENT = ROOT / "outputs" / "experiment"
START = pd.Timestamp("2026-09-28")
ARMS = {"control": "Control", "free_delivery": "Free delivery"}


# 1. Local preparation only. No raw CSV files or DuckDB connection on the public server.
def prepare():
    source = ROOT / "data" / "processed" / "order_economics.parquet"
    if not source.exists():
        raise FileNotFoundError("Run src/data_cleaning.py and src/unit_economics.py first.")
    cols = ["city", "store_id", "launch_week", "hour", "hour_band", "experiment_group",
            "gmv", "refund_amount", "on_time", "net_revenue", "rider_cost", "packaging_cost",
            "store_cost", "contribution_margin"]
    d = pd.read_parquet(source, columns=cols + ["customer_id", "order_id"])
    if not d.order_id.is_unique or d.isna().any().any() or len(d) != 173726:
        raise ValueError("Expected 173,726 complete, distinct launch orders.")
    # Replace real customer IDs with random local codes to count repeat buyers across filters.
    # Codes remain linkable within this synthetic extract. Never publish real personal data.
    codes, buyers = pd.factorize(d.customer_id)
    rng = np.random.default_rng()
    d["buyer"] = rng.permutation(len(buyers))[codes].astype("int32")
    d = d[cols + ["buyer"]].sample(frac=1, random_state=rng).reset_index(drop=True)
    d["launch_week"] = d.launch_week.astype("int8")
    d["hour"] = d.hour.astype("int8")
    nights = pd.read_csv(ROOT / "outputs/unit_economics/store_nights.csv")
    if len(nights) != 896 or nights.night_orders.eq(0).any():
        raise ValueError("This v1.1 extract expects 896 occupied store-nights. Review idle costs before publishing.")
    if abs(d.store_cost.sum() - nights.fixed_cost.sum()) > .005:
        raise ValueError("Allocated store cost does not reconcile to the calendar.")
    if not set(d.experiment_group) == set(ARMS) or not set(d.launch_week) == set(range(1,9)):
        raise ValueError("Missing experiment groups or weeks.")
    for name in ["effects", "weekly", "arm_totals"]:
        if not (EXPERIMENT / f"{name}.csv").exists():
            raise FileNotFoundError("Run src/experiment_analysis.py first.")
    ASSETS.mkdir(parents=True, exist_ok=True)
    d.to_parquet(DATA, index=False, compression="zstd")
    print(f"Prepared {len(d):,} rows in {DATA} ({DATA.stat().st_size/1e6:.2f} MB)")


if __name__ == "__main__" and "--prepare" in sys.argv:
    prepare()
    raise SystemExit(0)

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="Zippto | Night Owl", page_icon="🌙", layout="wide")
TEAL, NAVY, RED = "#00877B", "#4855A5", "#C05034"
BANDS = {"Day": TEAL, "Night": NAVY}
st.markdown("""<style>
.block-container{padding-top:3.6rem;padding-bottom:2rem}
h1,h2,h3{letter-spacing:-.035em}
[data-testid="stMetricValue"]{font-size:clamp(1.15rem,1.75vw,1.95rem);font-weight:650}
[data-testid="stMetricLabel"]{font-size:0.9rem}
[data-testid="stSidebar"] .block-container{padding-top:1rem}
</style>""", unsafe_allow_html=True)


@st.cache_data
def load(version):
    return pd.read_parquet(DATA)


def plot(fig, height=300):
    fig.update_layout(height=height, margin=dict(t=14,b=12,l=10,r=12),
                      legend=dict(orientation="h",title=None,y=1.02,yanchor="bottom"),
                      font=dict(size=13), hovermode="closest")
    fig.update_yaxes(gridcolor="rgba(120,135,150,.17)", zerolinecolor="#8A96A3")
    st.plotly_chart(fig, width='stretch', config={"displayModeBar":False})


# 2. Recompute ratios on each filtered set. Averages of subgroup percentages can be biased.
def metrics(x):
    counts = x.buyer.value_counts()
    return {"Orders":len(x), "GMV (₹)":x.gmv.sum(), "AOV (₹)":x.gmv.mean(),
            "CM/order (₹)":x.contribution_margin.mean(), "Repeat (%)":100*counts.ge(2).mean(),
            "On time (%)":100*x.on_time.mean(), "Total CM (₹)":x.contribution_margin.sum(),
            "Refund (%)":100*x.refund_amount.sum()/x.gmv.sum(), "Buyers":len(counts)}


def breakdown(x, keys):
    rows = []
    for key, part in x.groupby(keys, observed=True, sort=True):
        key = key if isinstance(key,tuple) else (key,)
        rows.append({**dict(zip(keys,key)), **metrics(part)})
    return pd.DataFrame(rows)


def download(table, name):
    st.download_button("Download " + name.replace("_"," ") + " · CSV", table.to_csv(index=False, float_format="%.4f").encode("utf-8-sig"),
                       file_name=name+".csv", mime="text/csv", key=name)


def reset():
    # Set explicit values so the browser also receives the reset on rerun.
    st.session_state.update({
        "city": "All cities",
        "band": "Night",
        "weeks": (1, 8),
        "group": "All users",
        "store": "All stores",
        "hour": "All hours",
    })


def week_name(i):
    date = START + pd.Timedelta(weeks=i-1)
    return f"W{i} · {date:%d %b}"


# 3. Separate experiment page: filtering to buyers would silently drop assigned non-buyers.
def experiment():
    st.caption("EXPERIMENT   /   ALL ASSIGNED USERS   •   EIGHT WEEKS")
    st.title("Did free delivery build a habit?")
    paths = [EXPERIMENT / f"{n}.csv" for n in ["effects", "weekly", "arm_totals"]]
    if not all(p.exists() for p in paths):
        st.error("Include the Phase 6 effects, weekly and arm_totals CSV files in the repository.")
        return
    effects, weekly, totals = [pd.read_csv(p) for p in paths]
    p = effects.iloc[0]
    st.info("Full randomized population, including zero-order users. Store and order filters do not apply here.")
    a,b,c = st.columns(3)
    a.metric("Assigned customers",f"{totals.assigned.sum():,}",border=True)
    b.metric("Night order lift",f"{p.lift_pct:+.4f}%",border=True)
    c.metric("Night CM change / user",f"₹{effects.loc[effects.metric=='Night CM / assigned user (INR)','difference'].iloc[0]:+.2f}",border=True)
    st.write(f"The 95% interval for relative lift is {p.lift_low:.2f}% to {p.lift_high:.2f}%. "
             "The weekly gap narrowed. The experiment cannot show whether the effect persisted after the offer ended.")
    with st.container(border=True):
        st.subheader("Night orders per 100 assigned users")
        fig = go.Figure()
        for col, name, color in [("control","Control",NAVY),("free","Free delivery",TEAL)]:
            fig.add_scatter(x=weekly.metric,y=100*weekly[col],name=name,mode="lines+markers",
                            line=dict(color=color,width=3),hovertemplate="%{x} · %{y:.2f}<extra>%{fullData.name}</extra>")
        fig.update_yaxes(rangemode="tozero")
        plot(fig)
    st.subheader("Treatment effects")
    st.caption("Free minus control. Conversion differences are percentage points. Intervals are pointwise 95% estimates.")
    shown = effects[["metric","control","free","difference","ci_low","ci_high","p_value"]].copy()
    shown["p_value"] = shown.p_value.map(lambda x:"<0.001" if x < .001 else f"{x:.3f}")
    st.dataframe(shown.round(5), hide_index=True, width='stretch')
    st.caption("The table shows unadjusted p-values. The download includes Holm-adjusted secondary tests.")
    download(effects,"experiment_effects")


# 4. Use the published study populations rather than filtering out non-buyers.
def read_output(folder, name):
    path = ROOT / "outputs" / folder / (name+".csv")
    if not path.exists():
        st.error(f"Missing {path.relative_to(ROOT)}. Rebuild the earlier phase and include its CSV in the repository.")
        st.stop()
    return pd.read_csv(path)


def kpis(items):
    for col,(name,value) in zip(st.columns(len(items)),items):
        col.metric(name,value,border=True)


def rupees(v):
    return ("−" if v<0 else "") + f"₹{abs(v):,.2f}"


def behaviour():
    st.caption("CUSTOMER BEHAVIOUR   /   EIGHT WEEKS BEFORE AND AFTER LAUNCH")
    st.title("Do night buyers order more during the day?")
    table = read_output("customer_behaviour","comparisons")
    cities = read_output("customer_behaviour","cities")
    selected = st.selectbox("Customer city",["All cities",*cities.comparison],key="cohort_city")
    r = (table if selected=="All cities" else cities[cities.comparison.eq(selected)]).iloc[0]
    kpis([("Night buyers · day orders/user",f"{r.night_mean:.4f}"),
          ("Other users · day orders/user",f"{r.other_mean:.4f}"),
          ("Difference",f"{r.difference:+.4f}"),("p-value",f"{r.p_value:.4f}")])
    st.write(f"**{int(r.night_users):,} night buyers** and **{int(r.other_users):,} other customers** in this selection. "
             f"The 95% interval for the difference is {r.ci_low:+.4f} to {r.ci_high:+.4f} daytime orders per person.")
    st.caption("Night buyers placed at least one night order during the launch period. Customers with zero day orders are included.")
    with st.container(border=True):
        st.subheader("Daytime order gap by city")
        st.caption("Night buyers minus other customers · 95% intervals · all cities for context")
        fig=go.Figure()
        for row in cities.itertuples():
            fig.add_scatter(x=[row.difference],y=[row.comparison],mode="markers",
                marker=dict(size=12,color=TEAL if selected in ("All cities",row.comparison) else "#9CA9B9"),
                error_x=dict(type="data",array=[row.ci_high-row.difference],color=NAVY,thickness=2),
                hovertemplate="%{y} · %{x:+.4f} orders<extra></extra>",showlegend=False)
        fig.add_vline(x=0,line_dash="dot",line_color="#77869C")
        fig.update_xaxes(title="Difference in daytime orders per customer")
        plot(fig,245)
    st.info("Every city interval crosses zero. The study found no clear daytime increase. Customers chose when to buy, so this comparison cannot establish causality.")
    st.subheader("Before and after launch · all cities")
    st.caption("The final comparison groups customers by night activity in weeks 1–4 and measures day orders in weeks 5–8. These checks are exploratory.")
    st.dataframe(table.rename(columns=lambda s:s.replace("_"," ").title()).round(4),hide_index=True,width="stretch")
    download(cities,"city_cohorts")
    download(table,"cohort_checks")


def forecasting():
    st.caption("DEMAND FORECAST   /   23 NOV – 20 DEC 2026   •   IST")
    st.title("Four weeks of night demand")
    summary=read_output("forecasting","four_week_summary")
    city=st.selectbox("Forecast area",["All cities",*sorted(set(summary.city)-{"All cities"})],key="forecast_city")
    r=summary[summary.city.eq(city)].iloc[0]
    freq=st.radio("Time interval",["Weekly","Daily"],horizontal=True,key="forecast_interval")
    daily=freq=="Daily"
    h=read_output("forecasting","daily_history" if daily else "weekly_history").set_index("date")
    f=read_output("forecasting","daily_forecast" if daily else "weekly_forecast")
    if city!="All cities":
        f=f[f.city.eq(city)]
    observed=h.sum(axis=1) if city=="All cities" else h[city]
    future=f.groupby("date" if daily else "week_start").orders.sum()
    if future.sum()!=r.forecast_orders:
        st.error("Forecast totals disagree. Rebuild the Phase 11 reports together.")
        return
    kpis([("28-day forecast",f"{r.forecast_orders:,.0f}"),("Projected contribution",rupees(r.projected_cm)),
          ("Break-even orders",f"{r.break_even_orders:,.0f}"),("Extra orders needed",f"{r.additional_orders:,.0f}")])
    with st.container(border=True):
        st.subheader(f"{city} · night deliveries")
        fig=go.Figure()
        for name,values,color,style in [("Observed",observed,NAVY,"solid"),("Projected",future,TEAL,"dash")]:
            fig.add_scatter(x=pd.to_datetime(values.index),y=values.values,mode="lines+markers",name=name,
                line=dict(color=color,width=3,dash=style),marker_size=4 if daily else 8,
                hovertemplate="%{x|%d %b} · %{y:,} orders<extra>%{fullData.name}</extra>")
        fig.add_vrect(x0="2026-11-23",x1="2026-12-20",line_width=0,fillcolor=TEAL,opacity=.07)
        fig.update_xaxes(tickformat="%d %b",tick0="2026-09-28",dtick=604800000)
        fig.update_yaxes(rangemode="tozero",title="Orders")
        plot(fig,295)
        st.caption("Daily volumes use recent weekday shares." if daily else "Dates mark the start of each week. The selected model repeats the latest observed weekly volume.")
    st.write(f"**Planning range for 28 nights: {r.scenario_p10:,.0f}–{r.scenario_p90:,.0f} orders.** "
             "The simulation gives planning scenarios. Their coverage is unverified. Pricing and store coverage are held constant.")
    with st.expander("Model comparison and assumptions"):
        st.dataframe(read_output("forecasting","model_comparison").round(3),hide_index=True,width="stretch")
        st.write("Phase 11 used expanding training windows to compare city-level errors. The last week was reserved for validation. Only eight weeks of delivery history are available.")
        st.write("Projected contribution uses the city-level contribution before store costs and a fixed bill of ₹2,300 per enabled store-night.")
    a,b=st.columns(2)
    with a:
        download(f,"selected_"+freq.lower()+"_forecast")
    with b:
        download(summary,"network_forecast")


def cfo():
    st.caption("CFO INSIGHTS   /   ALL FOUR CITIES   •   EIGHT LAUNCH WEEKS")
    st.title("Restore the ₹25 fee and pause expansion")
    st.write("Keep paid night service in Bengaluru and Mumbai. Test whether fewer stores can cover Gurugram and Hyderabad before changing the network.")
    orders=load(DATA.stat().st_mtime_ns)
    night=orders[orders.hour_band.eq("Night")]
    effects=read_output("experiment","effects").set_index("metric")
    cm=effects.loc["Night CM before store / user (INR)","difference"]
    lift=effects.loc["Night orders / assigned user","lift_pct"]
    kpis([("Night contribution",rupees(night.contribution_margin.sum())),("Night order lift",f"{lift:+.4f}%"),
          ("Before-store change / user",rupees(cm))])
    summary=night.groupby("city").agg(Orders=("buyer","size"),Total=("contribution_margin","sum"),Margin=("contribution_margin","mean")).sort_values("Margin")
    share=100*summary.loc[["Hyderabad","Gurugram"],"Total"].sum()/summary.Total.sum()
    a,b=st.columns([1.1,1])
    with a.container(border=True):
        st.subheader("Night contribution per order")
        fig=go.Figure(go.Bar(y=summary.index,x=summary.Margin,orientation="h",marker_color=[RED,RED,NAVY,NAVY],
                        text=[rupees(v) for v in summary.Margin],textposition="outside",cliponaxis=False))
        fig.update_xaxes(range=[-68,0],title="INR per order")
        plot(fig,255)
    with b.container(border=True):
        st.subheader("Four-week review")
        st.write(f"**{share:.1f}% of night losses** came from Gurugram and Hyderabad. Confirm which costs can actually be avoided.")
        st.write("Compare pilot areas with unchanged areas each week. Track total contribution, delivery punctuality and repeat purchases.")
        st.write("The fee experiment tested the promotion. Store closures need a separate evaluation.")
    st.subheader("Reports and supporting evidence")
    files=[("CFO memo · PDF","reports/cfo_memo.pdf"),("12 answers + SQL · Excel","outputs/business_questions/answer_table.xlsx"),
           ("Experiment · MD","reports/experiment_analysis.md"),("Customer behaviour · MD","reports/customer_behaviour.md"),
           ("Forecast · MD","reports/forecasting.md"),("AI judgment · MD","reports/ai_judgment.md")]
    grid=st.columns(3)
    for i,(label,rel) in enumerate(files):
        path=ROOT/rel
        if path.is_file():
            grid[i%3].download_button(label,path.read_bytes(),file_name=path.name,width="stretch",key=rel,
                mime={".pdf":"application/pdf",".xlsx":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",".md":"text/markdown"}[path.suffix])
        else:
            grid[i%3].warning(f"Missing {rel}")


# 5. One navigation control. Only the order pages use the four operational filters.
PAGES=["Overview","Unit economics","Store drill-down","Experiment","Customer behaviour",
       "Demand forecast","Ask the Data","CFO insights"]
st.sidebar.markdown("## Zippto / Night Owl")
st.sidebar.caption("DELIVERY ANALYTICS   •   2026")
page=st.sidebar.radio("View",PAGES,key="page",label_visibility="collapsed")
# Retain shared filters when switching away from the order pages.
for key in ["city","band","weeks","group"]:
    if page in PAGES[3:] and key in st.session_state:
        st.session_state[key]=st.session_state[key]
if page in PAGES[3:]:
    st.sidebar.divider()
    st.sidebar.caption("This view uses its own study population and dates. The order filters are paused.")
    if page=="Ask the Data":
        from src.chatbot import render_chat
        render_chat()
    elif page=="Experiment":
        experiment()
    elif page=="Customer behaviour":
        behaviour()
    elif page=="Demand forecast":
        forecasting()
    elif DATA.is_file():
        cfo()
    else:
        st.error("Missing dashboard/data/launch.parquet. Run uv run python app.py --prepare.")
    st.stop()
if not DATA.exists():
    st.error("Dashboard data missing. Run uv run python app.py --prepare locally and include dashboard/data/launch.parquet.")
    st.stop()
d = load(DATA.stat().st_mtime_ns)
st.sidebar.button("Reset filters", on_click=reset, width='stretch')
city = st.sidebar.selectbox("City", ["All cities", *sorted(d.city.unique())], key="city")
band = st.sidebar.selectbox("Hour band", ["Night","Day","Both"], key="band")
weeks = st.sidebar.slider("Launch weeks",1,8,(1,8),key="weeks")
group = st.sidebar.selectbox("Experiment group",["All users","Control","Free delivery"],key="group")
x = d[d.launch_week.between(*weeks)]
if city != "All cities":
    x = x[x.city == city]
if band != "Both":
    x = x[x.hour_band == band]
if group != "All users":
    x = x[x.experiment_group.map(ARMS) == group]
period = f"{START + pd.Timedelta(weeks=weeks[0]-1):%d %b} – {START + pd.Timedelta(days=7*weeks[1]-1):%d %b}"
st.sidebar.caption(f"{period}  ·  Weeks start Monday\n\nNight covers 00:00 to just before 04:00 IST.")
st.caption(f"{city.upper()}   /   {band.upper()}   /   {period.upper()}   /   {group.upper()}")
st.title({"Overview":"Delivery performance","Unit economics":"Where the margin goes",
          "Store drill-down":"Explore stores and hours"}[page])
if page == "Store drill-down":
    a,b = st.columns(2)
    store = a.selectbox("Store",["All stores", *sorted(x.store_id.unique())],key="store")
    if store != "All stores":
        x = x[x.store_id == store]
    hour = b.selectbox("Placement hour (IST)",["All hours", *sorted(x.hour.unique().tolist())],
                       format_func=lambda h:h if isinstance(h,str) else f"{h:02d}:00 – {h:02d}:59",key="hour")
    if hour != "All hours":
        x = x[x.hour == hour]
if x.empty:
    st.warning("No orders match these filters. Use Reset filters to return to all night orders.")
    st.stop()

# 6. KPI cards share the exact same selection as the charts and exports.
m = metrics(x)
cards = [("Orders",f"{len(x):,}"),("GMV",f"₹{m['GMV (₹)']/100000:.2f} L" if m['GMV (₹)']>=100000 else f"₹{m['GMV (₹)']:,.0f}"),
         ("AOV",f"₹{x.gmv.mean():,.2f}"),("CM / order",f"₹{x.contribution_margin.mean():,.2f}"),
         ("Repeat rate",f"{m['Repeat (%)']:.2f}%"),("On time",f"{m['On time (%)']:.2f}%")]
for col,(label,value) in zip(st.columns(6), cards):
    col.metric(label,value,border=True)
st.caption(f"{m['Buyers']:,} unique buyers · ₹{m['Total CM (₹)']:,.2f} total contribution · "
           f"{m['Refund (%)']:.2f}% of GMV refunded · L = lakh")
if group != "All users":
    st.caption("This selection describes delivered orders. Use Experiment for assigned-user comparisons.")

if page == "Overview":
    metric = st.selectbox("Compare",["Orders","GMV (₹)","AOV (₹)","CM/order (₹)","Repeat (%)","On time (%)"],key="compare")
    by_week = breakdown(x,["launch_week","hour_band"])
    by_week["Week"] = by_week.launch_week.map(week_name)
    cities = breakdown(x,["city","hour_band"])
    a,b = st.columns([1.2,1])
    with a.container(border=True):
        st.subheader("Weekly trend")
        fig = px.line(by_week,x="Week",y=metric,color="hour_band",markers=True,color_discrete_map=BANDS)
        fig.update_traces(line_width=3,marker_size=8)
        fig.update_xaxes(title=None,tickangle=-35,categoryorder="array",categoryarray=[week_name(i) for i in range(1,9)])
        plot(fig)
    with b.container(border=True):
        st.subheader("City comparison")
        fig = px.bar(cities,x=metric,y="city",color="hour_band",orientation="h",barmode="group",color_discrete_map=BANDS)
        fig.update_yaxes(title=None)
        plot(fig)
    st.subheader("City performance")
    table = cities.rename(columns={"city":"City","hour_band":"Band"})
    st.dataframe(table.round(2),hide_index=True,width='stretch')
    download(table,"city_performance")
    download(by_week,"weekly_performance")
elif page == "Unit economics":
    a,b = st.columns([1.35,1])
    with a.container(border=True):
        st.subheader("Contribution per order")
        values = [x.net_revenue.mean(),-x.rider_cost.mean(),-x.packaging_cost.mean(),-x.store_cost.mean(),0]
        fig = go.Figure(go.Waterfall(x=["Revenue","Rider","Packing","Store","Margin"],
              measure=["absolute","relative","relative","relative","total"],y=values,
              text=[f"₹{v:.2f}" for v in values[:-1]+[x.contribution_margin.mean()]],textposition="auto",
              decreasing={"marker":{"color":RED}},totals={"marker":{"color":NAVY}},increasing={"marker":{"color":TEAL}}))
        plot(fig)
    with b.container(border=True):
        st.subheader("Revenue calculation")
        st.write("22% × (GMV − discounts) + delivery fees")
        st.write(f"Average net revenue **₹{x.net_revenue.mean():.2f}**")
        st.write(f"Before store costs **₹{(x.net_revenue-x.rider_cost-x.packaging_cost).mean():.2f}**")
        st.write(f"Allocated store costs **₹{x.store_cost.sum():,.2f}**")
        st.caption("The ₹2,300 night bill is split among each store’s deliveries that night before filtering. Day orders receive no night expense.")
    table = x.groupby(["city","hour_band"],as_index=False).agg(Orders=("buyer","size"),Revenue=("net_revenue","sum"),
        Rider=("rider_cost","sum"),Packaging=("packaging_cost","sum"),Store=("store_cost","sum"),CM=("contribution_margin","sum"))
    table["CM/order"] = table.CM/table.Orders
    st.subheader("City costs and contribution · INR")
    st.dataframe(table.round(2),hide_index=True,width='stretch')
    download(table,"unit_economics")
else:
    st.subheader("Orders by placement hour")
    hourly = breakdown(x,["hour","hour_band"])
    fig = px.bar(hourly,x="hour",y="Orders",color="hour_band",color_discrete_map=BANDS,
                 hover_data={"CM/order (₹)":":.2f","On time (%)":":.2f"})
    fig.update_xaxes(dtick=1,title="Hour in IST")
    plot(fig,260)
    table = breakdown(x,["city","store_id","hour_band"])
    st.subheader("Store performance")
    st.dataframe(table.round(2),hide_index=True,width='stretch')
    download(table,"store_performance")
    download(hourly,"hourly_performance")

with st.expander("Metric definitions and scope"):
    st.write("Only cleaned, delivered orders placed during the eight launch weeks are included. "
             "GMV is gross basket value. AOV is GMV divided by orders. Contribution subtracts rider, packaging "
             "and allocated store costs from net revenue. On time includes deliveries exactly at the promise.")
    st.write("Repeat rate is the share of buyers with at least two orders inside the current selection. "
             "Each chart point and table row recalculates repeat within that subgroup. "
             "Select Night and all eight weeks to reproduce Q8. Both combines day and night in the cards.")
    st.write("Source: Zippto Night Owl v1.1 · Synthetic assessment data.")
