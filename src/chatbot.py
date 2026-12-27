"""Zippto Ask the Data. Standalone: uv run streamlit run src/chatbot.py
Dashboard integration: from src.chatbot import render_chat; render_chat()
"""
from pathlib import Path
import re
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "orders":"dashboard/data/launch.parquet",
    "experiment":"outputs/experiment/effects.csv",
    "cohorts":"outputs/customer_behaviour/comparisons.csv",
    "forecast":"outputs/forecasting/four_week_summary.csv",
}
CITIES = {"bengaluru":"Bengaluru","bangalore":"Bengaluru","blr":"Bengaluru",
          "mumbai":"Mumbai","bombay":"Mumbai","hyderabad":"Hyderabad","hyd":"Hyderabad",
          "gurugram":"Gurugram","gurgaon":"Gurugram"}
EXAMPLES = [
    "Which city has the highest night revenue?",
    "Why is Hyderabad losing money at night?",
    "Compare day and night contribution margin per order",
    "What is the night repeat rate?",
    "How many night orders in Mumbai in week 3?",
    "Did free delivery increase customer conversion?",
    "Do night users order more during the day?",
    "What is the forecast for the next four weeks?",
    "How many additional orders are required to break even?",
    "Should Zippto continue midnight delivery?",
]
HELP = "Please ask about one supported metric. Try “Night AOV in Mumbai”, “Rank cities by night GMV” or “Forecast for Hyderabad”."
HISTORY = "28 Sep–22 Nov 2026 IST"
FUTURE = "23 Nov–20 Dec 2026 IST"


def load_data(root=ROOT):
    missing = [p for p in FILES.values() if not (root/p).is_file()]
    if missing:
        raise FileNotFoundError("Missing project files: " + ", ".join(missing))
    data = {key:(pd.read_parquet(root/path) if key=="orders" else pd.read_csv(root/path))
            for key,path in FILES.items()}
    orders = data["orders"]
    if len(orders)!=173726 or orders.hour_band.eq("Night").sum()!=29343:
        raise ValueError("Unexpected v1.1 counts. Rebuild the Phase 7 dashboard extract.")
    return data


def money(n):
    return ("−" if n<0 else "")+f"₹{abs(n):,.2f}"


def result(text,source="",scope="",method=""):
    return {"answer":text,"source":source,"scope":scope,"method":method}


# Only approved aggregate functions can run. No prompt is evaluated as SQL or Python.
METRICS = {
    "orders": ("Orders",lambda x:len(x),"count","Count of delivered orders"),
    "gmv": ("GMV",lambda x:x.gmv.sum(),"money","Sum of gross basket values"),
    "net gmv": ("Net GMV",lambda x:(x.gmv-x.refund_amount).sum(),"money","GMV less linked refunds"),
    "revenue": ("Net revenue",lambda x:x.net_revenue.sum(),"money","22% × (GMV − discounts) + delivery fees"),
    "aov": ("AOV",lambda x:x.gmv.mean(),"money","GMV divided by delivered orders"),
    "margin": ("Contribution per order",lambda x:x.contribution_margin.mean(),"money","Net revenue less rider, packaging and allocated store costs, divided by orders"),
    "total margin": ("Total contribution",lambda x:x.contribution_margin.sum(),"money","Sum of contribution across selected orders"),
    "refund": ("Refund rate",lambda x:100*x.refund_amount.sum()/x.gmv.sum(),"pct","Refund amount divided by GMV"),
    "repeat": ("Repeat rate",lambda x:100*x.buyer.value_counts().ge(2).mean(),"pct","Buyers with at least two selected orders divided by all selected buyers"),
    "on time": ("On-time rate",lambda x:100*x.on_time.mean(),"pct","Share delivered within promised minutes"),
    "buyers": ("Unique buyers",lambda x:x.buyer.nunique(),"count","Distinct buyer codes in the selection"),
}


def fmt(value,unit):
    if unit=="money":
        return money(value)
    return f"{value:.2f}%" if unit=="pct" else f"{value:,}"


def answer(question,data):
    q = re.sub(r"[^a-z0-9 ]"," ",question.lower())
    q = " ".join(q.split())
    def has(pattern):
        return bool(re.search(r"\b(?:"+pattern+r")\b",q))
    if not q or len(question)>300 or has("select|delete|drop|update|insert|ignore|password|phone|email|id|ids|csv|sql|python|api|customer details|address|individual|credit"):
        return result(HELP)
    cities = sorted({v for k,v in CITIES.items() if has(k)})
    city = cities[0] if len(cities)==1 else None
    # Reject unknown qualifiers instead of silently returning all-city or all-period results.
    known = set("""what are there was were is the a an our in for of by and how many much did does do we
        zippto get have has had would should can you tell me show give list rank compare vs versus
        at from to it across per all during since launch please which where who that why city cities market
        highest lowest best worst most negative biggest largest smallest top bottom more less than
        order orders deliveries total count number placed delivered night nights midnight daytime day both band bands
        week weeks w next four forecast forecasted expected demand projected prediction predict
        break even breakeven additional extra required need needed reach target losing lose money
        losses loss contribution margin margins cm profit profitable profitability revenue net
        gross gmv sales average basket value aov repeat rate percentage share percent on time late
        refund refunds buyers unique users buyer customer customers non too also more frequently
        free delivery control experiment treatment group increase increased affect improve impact
        conversion lift frequency effect significant statistically waive waiver fee fees continue
        stop recommend decision cfo recommendation service cost costs rider packaging store rate night time percentage
        seven eight first last after pre before different between difference change performance""".split())
    tokens = set(q.split())-known-set(CITIES)
    unknown = [v for v in tokens if not re.fullmatch(r"w?\d+",v)]
    if unknown:
        return result("Unsupported term or filter: "+", ".join(sorted(unknown))+". "+HELP)
    if len(cities)>1 or has("before|pre|first|last|seven|eight|late|sales"):
        return result("Please specify one city, a single launch week (1–8), or rank all cities. For sales choose GMV or net revenue.")
    future = has("forecast|forecasted|next|projected|prediction|predict|expected|breakeven|break even")
    n = has("night|nights|midnight")
    d = has("day|daytime")
    group = has("free|control|treatment|experiment|waiver|waive")
    nums = re.findall(r"\b(?:w)?(\d+)\b",q)
    w = re.search(r"\b(?:week |w)([1-8])\b",q)
    if future and has("week|weeks") and not has("4|four"):
        return result("Only a four-week night forecast is available.")
    if future:
        if d or group or (nums and nums!=["4"]) or w or has("aov|gmv|refund|revenue|repeat|conversion|on time|highest|lowest|rank"):
            return result("Forecasts cover four weeks of night orders, contribution and break-even volume by city.")
        r = data["forecast"].set_index("city").loc[city or "All cities"]
        return result(f"{int(r.forecast_orders):,} expected night deliveries. Projected contribution {money(r.projected_cm)}. "
                      f"Break-even requires {int(r.break_even_orders):,} orders, a gap of {int(r.additional_orders):,}.",
                      FILES["forecast"],f"{city or 'All cities'} · {FUTURE}",
                      "Last-week baseline. City unit economics and store footprint held constant. This is a projection.")
    if (nums and (not w or len(nums)!=1)) or (has("week|weeks|four|w") and not w):
        return result("Use one launch week, for example “Night orders in week 3”.")
    if n and d and has("night (?:users|buyers|customers)|night orders also") and has("more|frequently"):
        if city or group or w:
            return result("The cohort comparison covers all customers and all eight weeks.")
        r = data["cohorts"].set_index("comparison").loc["After launch"]
        return result(f"No clear daytime increase. Night buyers averaged {r.night_mean:.4f} day orders versus "
                      f"{r.other_mean:.4f} for other customers (p = {r.p_value:.4f}). This is an association.",
                      FILES["cohorts"],HISTORY,"Welch comparison across all 42,000 customers, including zero-order users.")
    if has("conversion|lift|effect|impact|increase|increased|improve|affect|significant|frequency|experiment") and (group or has("conversion|lift")):
        if city or w or has("both|highest|lowest|rank"):
            return result("Experiment estimates cover all cities and all eight weeks.")
        if d and (n or has("conversion|margin|cm|aov")):
            return result("The available daytime experiment effect is day orders per assigned user.")
        if d:
            metric="Day orders / assigned user"
        elif has("conversion"):
            metric="Night conversion (%)"
        elif has("aov|average order value"):
            metric="Night AOV (INR)"
        elif has("margin|cm|contribution"):
            metric="Night CM / order (INR)" if has("per order") else "Night CM / assigned user (INR)"
        else:
            metric="Night orders / assigned user"
        r = data["experiment"].set_index("metric").loc[metric]
        p = "< 0.001" if r.p_value<.001 else f"= {r.p_value:.4f}"
        lift = f" Relative lift {r.lift_pct:+.4f}%." if pd.notna(r.lift_pct) else ""
        units = " percentage points" if metric=="Night conversion (%)" else ""
        return result(f"{metric}: free {r.free:.4f}, control {r.control:.4f}. Difference {r.difference:+.4f}{units} "
                      f"(95% CI {r.ci_low:+.4f} to {r.ci_high:+.4f}, p {p}).{lift}",
                      FILES["experiment"],HISTORY,"Full randomized population. Free minus control. Unadjusted two-sided p-value.")
    orders = data["orders"]
    if has("should|recommend|recommendation|decision|cfo"):
        if city or w or d:
            return result("Ask for the overall CFO recommendation, or select a city’s night margin.")
        x = orders[orders.hour_band.eq("Night")]
        r = data["experiment"].set_index("metric").loc["Night CM before store / user (INR)"]
        return result(f"Restore the fee and test fewer overnight stores in Gurugram and Hyderabad. Night contribution was "
                      f"{money(x.contribution_margin.mean())} per order. Free delivery changed night contribution before "
                      f"store costs by {money(r.difference)} per assigned user. The fee experiment did not test closing stores.",
                      FILES["orders"]+" + "+FILES["experiment"],HISTORY,"Recommendation based on observed economics and the fee experiment.")
    if group or has("conversion|effect|frequency|significant|increase|difference|fee|fees"):
        return result("Try “Free delivery lift”, “Free delivery conversion” or “Experiment margin per order”.")
    if city:
        orders=orders[orders.city.eq(city)]
    if w:
        orders=orders[orders.launch_week.eq(int(w.group(1)))]
    scope = f"{city or 'All cities'} · " + (f"Launch week {w.group(1)}" if w else HISTORY)
    if orders.empty:
        return result("No orders match that selection.")
    if has("night (?:order )?share|share of (?:orders )?(?:were )?night"):
        return result(f"Night orders accounted for {100*orders.hour_band.eq('Night').mean():.4f}% of deliveries.",
                      FILES["orders"],scope,"Night deliveries divided by all delivered orders.")
    if has("why") and not has("losing|loss|money|margin|profit|profitable|costs"):
        return result("I can explain night contribution using the cost breakdown. I cannot infer other causes.")
    if has("why|losing|lose|profitable|profitability") and not has("which|rank|highest|lowest"):
        if d or has("both"):
            return result("Ask for night cost drivers or compare day and night margins.")
        x=orders[orders.hour_band.eq("Night")]
        before=(x.net_revenue-x.rider_cost-x.packaging_cost).mean()
        return result(f"Night contribution was {money(x.contribution_margin.mean())} per order. Each order generated "
                      f"{money(before)} before allocated store costs of {money(x.store_cost.mean())}.",
                      FILES["orders"],scope+" · Night","Revenue less rider, packaging and allocated store costs.")
    matches = []
    for pattern,key in [
        ("aov|average order value|basket value","aov"), ("gmv","net gmv" if has("net gmv") else "gmv"),
        ("revenue","revenue"),("repeat","repeat"),("refund|refunds","refund"),("on time","on time"),
        ("margin|margins|contribution|cm|profit|loss|losses|profitable","total margin" if has("total|loss|losses") and not has("per order") else "margin")]:
        if has(pattern):
            matches.append(key)
    if not matches and has("orders|deliveries") and not has("average|per|rate|percentage|percent"):
        matches=["orders"]
    if not matches and has("buyers|customers|users") and not has("average|per|rate|percentage|percent"):
        matches=["buyers"]
    if len(matches)!=1 or has("average orders|orders per|share|cost|costs|store|rider|packaging|per user|per buyer"):
        return result(HELP)
    label,fn,unit,method = METRICS[matches[0]]
    by_city=has("cities|rank|highest|lowest|worst|best|biggest|most|top|bottom|which city|by city")
    if by_city and city:
        return result("Choose either a city ranking or one named city.")
    bands = ["Night","Day"] if (n and d or has("both")) else ["Night"] if n else ["Day"] if d else ["All hours"]
    lines=[]
    for band in bands:
        part = orders if band=="All hours" else orders[orders.hour_band.eq(band)]
        if by_city:
            values = [(c,fn(g)) for c,g in part.groupby("city")]
            values.sort(key=lambda pair:pair[1],reverse=not has("lowest|worst|bottom|negative|loss|losses"))
            value = " · ".join(f"{c} {fmt(v,unit)}" for c,v in values)
        else:
            value=fmt(fn(part),unit)
        lines.append(f"{band} — {label}: {value}")
    return result("\n\n".join(lines),FILES["orders"],scope,method)


def render_chat():
    import streamlit as st
    st.caption("Zippto  /  NIGHT OWL     •     ASK THE DATA")
    st.title("What would you like to check?")
    st.caption("Ask one question at a time. Default: all hours and all eight launch weeks. "
               "Each question is independent. Use the word night to focus on midnight to 4 am IST.")
    @st.cache_resource
    def read(version):
        return load_data()
    try:
        data=read(tuple((ROOT/p).stat().st_mtime_ns if (ROOT/p).exists() else 0 for p in FILES.values()))
    except (FileNotFoundError, ValueError) as err:
        st.error(str(err))
        return
    history=st.session_state.setdefault("zippto_messages",[])
    with st.expander("Try a question",expanded=not history):
        choice=st.selectbox("Example",EXAMPLES,key="zippto_example")
        clicked=st.button("Ask example",type="primary")
    if st.button("Clear conversation"):
        history.clear()
        st.rerun()
    question=st.chat_input("Try: Compare day and night AOV in Bengaluru",max_chars=300)
    if clicked:
        question=choice
    if question:
        history.append((question,answer(question,data)))
        del history[:-20]
    for prompt,response in history:
        with st.chat_message("user"):
            st.text(prompt)
        with st.chat_message("assistant"):
            st.text(response["answer"])
            if response["source"]:
                st.caption(response["scope"])
                with st.expander("How this was calculated"):
                    st.write(response["method"])
                    st.code(response["source"],language=None)


if __name__=="__main__":
    import streamlit as st
    st.set_page_config(page_title="Zippto | Ask the Data", page_icon="🌙")
    render_chat()
