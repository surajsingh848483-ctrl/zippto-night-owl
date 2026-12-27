"""Zippto v1.1 | Run uv run python src/forecasting.py after Phase 4."""
from pathlib import Path
import math
import numpy as np
import pandas as pd
import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
OUT = ROOT / "outputs" / "forecasting"
REPORT = ROOT / "reports" / "forecasting.md"
LAUNCH = pd.Timestamp("2026-09-28")
DATES = pd.date_range(LAUNCH, periods=56)
FUTURE = pd.date_range(DATES[-1]+pd.Timedelta(days=1), periods=28)
MODELS = ["Last week", "Two-week mean", "Three-week mean", "Exponential smoothing"]
ALL = "All cities"


def check(ok, message):
    if not ok:
        raise ValueError(message)


# 1. Use delivered night orders only. Pre-launch dates did not offer the service.
def load_history():
    cols = ["order_id","city","hour_band","order_date","cm_before_store"]
    orders = pd.read_parquet(DATA/"order_economics.parquet", columns=cols)
    night = orders.loc[orders.hour_band.eq("Night")].copy()
    night["order_date"] = pd.to_datetime(night.order_date).dt.normalize()
    stores = pd.read_parquet(DATA/"stores.parquet")
    costs = pd.read_parquet(DATA/"cost_sheet.parquet")
    enabled = stores.loc[stores.night_enabled].groupby("city").size().sort_index()
    per_night = costs.night_store_cost_per_store_per_night_inr.iloc[0]
    check(len(night)==night.order_id.nunique()==29343, "Expected 29,343 unique night orders")
    check(night.order_date.isin(DATES).all() and set(night.city)==set(enabled.index), "Unexpected date or city")
    check(enabled.sum()==16 and per_night==2300, "Review store schedule or cost sheet")
    # Fill missing city-dates with zero after reconciling to the known complete extract.
    daily = pd.crosstab(night.order_date,night.city).reindex(index=DATES,columns=enabled.index,fill_value=0)
    weekly = daily.groupby(np.arange(56)//7).sum()
    weekly.index = DATES[::7]  # Mondays, each covering seven nights.
    weekly.index.name = daily.index.name = "date"
    variable = night.groupby("city").cm_before_store.mean().reindex(enabled.index)
    check(weekly.to_numpy().sum()==29343 and weekly.iloc[-1].sum()==3538,"History mismatch")
    check(abs((weekly.sum()*variable).sum()-56*enabled.sum()*per_night+631513.43)<.005,
          "Phase 4 contribution mismatch")
    return daily, weekly, variable, enabled*per_night*7


# 2. All baselines forecast a weekly level. No fabricated holiday or trend coefficients.
def predict(train, model):
    if model=="Last week":
        return train.iloc[-1]
    if model=="Two-week mean":
        return train.tail(2).mean()
    if model=="Three-week mean":
        return train.tail(3).mean()
    if model=="Exponential smoothing":
        return train.ewm(alpha=.5,adjust=False).mean().iloc[-1]  # Fixed alpha, no tuning on week 8.
    raise ValueError(model)


def score(df):
    error = df.forecast - df.actual
    return {"n_city_weeks":len(df), "MAE":error.abs().mean(),"RMSE":np.sqrt((error**2).mean()),
            "MAPE_pct":100*(error.abs()/df.actual.replace(0,np.nan)).mean(),"bias":error.mean()}


# 3. Each forecast uses only data available at its origin. Week 8 is held out from selection.
def backtest(weekly):
    records = []
    for end in range(3,7):  # Train through week 3, 4, 5 or 6.
        for model in MODELS:
            prediction = predict(weekly.iloc[:end],model)
            for target in range(end,7):  # Max lead 4. Never use week 8 to choose a model.
                for city in weekly.columns:
                    records.append(dict(model=model,train_weeks=end,lead=target-end+1,
                                        target_week=target+1,city=city,actual=weekly.iloc[target][city],
                                        forecast=prediction[city]))
    raw = pd.DataFrame(records)
    scores = pd.DataFrame([dict(model=m,**score(g)) for m,g in raw.groupby("model")])
    scores = scores.sort_values(["MAE","RMSE"]).reset_index(drop=True)
    winner = scores.loc[0,"model"]
    # Evaluate the selected rule once on the last unseen week.
    hold = pd.DataFrame({"actual":weekly.iloc[-1],"forecast":predict(weekly.iloc[:-1],winner)})
    hold["error"] = hold.forecast-hold.actual
    return raw,scores,winner,hold


# 4. Pool the last four weeks' weekday shares for a separate optional daily allocation.
def forecast(weekly, daily, winner, variable, fixed):
    level = predict(weekly,winner)
    # Largest remainders make city counts sum to the rounded network total.
    point = np.floor(level).astype(int)
    extra = round(level.sum())-int(point.sum())
    point.loc[(level-point).nlargest(extra).index] += 1
    recent = daily.tail(28)
    shares = recent.groupby(recent.index.weekday).sum()/recent.sum()
    allocation = []
    for city in weekly.columns:
        ideal = shares[city]*point[city]
        counts = np.floor(ideal).astype(int)
        counts.loc[(ideal-counts).nlargest(int(point[city]-counts.sum())).index] += 1
        for date in FUTURE:
            allocation.append(dict(date=date,city=city,orders=counts[date.weekday()]))
    detail = pd.DataFrame(allocation)
    # Resample whole weeks of city deviations together to retain same-week co-movement.
    # These are illustrative scenarios, not calibrated prediction intervals.
    deviations = (weekly.tail(6)-weekly.tail(6).mean()).to_numpy()
    rng = np.random.default_rng(42)
    draws = deviations[rng.integers(0,6,size=(10000,4))] + point.to_numpy()
    draws = np.maximum(draws,0)
    rows = []
    for i,city in enumerate(weekly.columns):
        for w,start in enumerate(FUTURE[::7]):
            rows.append(dict(week_start=start,week_end=start+pd.Timedelta(days=6),city=city,
                             orders=int(point[city]),variable_per_order=variable[city],
                             fixed_cost=fixed[city],projected_cm=point[city]*variable[city]-fixed[city]))
    f = pd.DataFrame(rows)
    totals = []
    for i,city in enumerate([*weekly.columns,ALL]):
        g = f if city==ALL else f[f.city.eq(city)]
        n = int(g.orders.sum())
        cost = g.fixed_cost.sum()
        cm = g.projected_cm.sum()
        unit = (cm+cost)/n  # Network break-even holds forecast city mix constant.
        sims = draws.sum(axis=(1,2)) if city==ALL else draws[:,:,i].sum(axis=1)
        lo,hi = np.quantile(sims,[.1,.9])
        required = math.ceil(cost/unit) if unit>0 else None
        totals.append(dict(city=city,forecast_orders=n,scenario_p10=round(lo),scenario_p90=round(hi),
                           variable_per_order=unit,fixed_cost=cost,projected_cm=cm,
                           break_even_orders=required,additional_orders=max(0,required-n) if required else None))
    check(detail.orders.sum()==f.orders.sum(),"Daily totals do not reconcile")
    check(f.fixed_cost.sum()==1030400,"Expected 448 store-nights")
    return detail,f,pd.DataFrame(totals)


# 5. Interactive chart, written as a self-contained file with no network dependency.
def chart(weekly,f):
    fig = go.Figure()
    names = [ALL,*weekly.columns]
    for i,name in enumerate(names):
        h = weekly.sum(axis=1) if name==ALL else weekly[name]
        future = f if name==ALL else f[f.city.eq(name)]
        y = future.groupby("week_start").orders.sum()
        fig.add_scatter(x=h.index,y=h,name="Observed",mode="lines+markers",
                        line=dict(color="#384D94",width=3),visible=i==0)
        fig.add_scatter(x=[h.index[-1],*y.index],y=[h.iloc[-1],*y],name="Forecast",
                        mode="lines+markers",line=dict(color="#008779",dash="dash",width=3),visible=i==0)
    buttons = [dict(label=n,method="update",args=[{"visible":[j//2==i for j in range(2*len(names))]},
                {"title.text":"Night deliveries per week · "+n}]) for i,n in enumerate(names)]
    fig.update_layout(template="plotly_white",title="Night deliveries per week · All cities",
                      updatemenus=[dict(buttons=buttons,x=1,xanchor="right",y=1.21)],
                      xaxis_title="Week beginning Monday · 2026",yaxis_title="Delivered orders",
                      margin=dict(t=115),legend=dict(orientation="h",y=-.19))
    fig.update_xaxes(dtick=604800000,tickformat="%d %b")
    fig.update_yaxes(rangemode="tozero")
    fig.write_html(OUT/"forecast.html",include_plotlyjs=True)


    # GitHub can preview a PNG directly. Put actuals and forecasts on a common scale.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(10.4,4.8),layout="constrained")
    history = weekly.sum(axis=1)
    future = f.groupby("week_start").orders.sum()
    ax.axvspan(7.5,11.48,color="#e2f4f1")
    ax.plot(range(8),history,color="#334988",lw=2.6,marker="o")
    ax.plot(range(7,12),[history.iloc[-1],*future],color="#007a6b",lw=2.6,ls="--",marker="o")
    for i,v in enumerate(history):
        ax.text(i,v+36,f"{v:,}",ha="center",fontsize=9,color="#253c77")
    ax.text(9.5,future.iloc[0]+70,f"{future.iloc[0]:,} per week",ha="center",weight="bold",color="#006858")
    ax.text(9.5,4030,"FORECAST",ha="center",color="#006858",size=9,weight="bold")
    ax.set_title("Night deliveries across four cities",loc="left",size=16,weight="bold",pad=14)
    ax.set_xticks(range(12),[d.strftime("%d %b") for d in [*history.index,*future.index]])
    ax.tick_params(axis="x",labelsize=9)
    ax.set_xlabel("Week starting Monday · 2026",labelpad=12)
    ax.set_xlim(-.5,11.5)
    ax.set_ylim(3300,4120)
    ax.spines[["top","right","left"]].set_visible(False)
    ax.grid(axis="y",alpha=.18)
    fig.savefig(OUT/"night_forecast.png",dpi=145)
    plt.close(fig)


def main():
    daily,weekly,variable,fixed = load_history()
    raw,scores,winner,hold = backtest(weekly)
    detail,f,totals = forecast(weekly,daily,winner,variable,fixed)
    OUT.mkdir(parents=True,exist_ok=True)
    REPORT.parent.mkdir(exist_ok=True)
    for name,frame in [("daily_history",daily.reset_index()),("weekly_history",weekly.reset_index()),
                       ("backtests",raw),("model_comparison",scores),("week8_holdout",hold.reset_index()),
                       ("daily_forecast",detail),("weekly_forecast",f),("four_week_summary",totals)]:
        frame.to_csv(OUT/f"{name}.csv",index=False,float_format="%.6f")
    chart(weekly,f)
    net = totals.iloc[-1]
    lines = ["# Four-week night demand forecast", "", "23 November – 20 December 2026 · IST · Zippto v1.1", "",
             f"Expect **{net.forecast_orders:,} delivered night orders** if the launch-period offer and store footprint continue. "
             f"Projected contribution is **INR {net.projected_cm:,.2f}** after INR {net.fixed_cost:,.0f} of store costs. "
             f"Covering those costs at the projected city mix would require {net.break_even_orders:,} orders.", "",
             "![Weekly delivery forecast](../outputs/forecasting/night_forecast.png)", "",
             "| City | Orders | Scenario P10–P90 | Contribution (INR) | Break-even orders |",
             "|---|---:|---:|---:|---:|"]
    for r in totals.itertuples():
        lines.append(f"| {r.city} | {r.forecast_orders:,} | {r.scenario_p10:,}–{r.scenario_p90:,} | {r.projected_cm:,.2f} | {r.break_even_orders:,} |")
    lines += ["","## Model selection","",
              "Rolling origins used weeks 1–3 through 1–6 to predict subsequent weeks through week 7. "
              "The rule with the lowest pooled city-week MAE was selected. Short leads occur more often. "
              "Overlapping errors are dependent. Only one origin covers four weeks.", "",
              "| Model | MAE | RMSE | MAPE |","|---|---:|---:|---:|"]
    for r in scores.itertuples():
        lines.append(f"| {r.model} | {r.MAE:.2f} | {r.RMSE:.2f} | {r.MAPE_pct:.2f}% |")
    lines += ["",f"**{winner}** scored a city MAE of {score(hold)['MAE']:.2f} in the separate week 8 check. "
              f"It projected {hold.forecast.sum():,.1f} network orders versus {hold.actual.sum():,} delivered. "
              "This is one holdout week. The final model uses all eight weeks.", "",
              "## Planning assumptions","",
              "Each week repeats the selected level. Daily counts allocate that total using the last four weeks’ weekday shares. "
              "There are only 56 nights of service. No annual seasonality, holiday uplift or price response is estimated.", "",
              "The scenario range uses 10,000 resamples of centered city volumes from the last six weeks, drawing cities together "
              "and weeks independently. It excludes structural shifts, serial dependence and model uncertainty. "
              "It is an illustrative range, not a calibrated prediction interval.", "",
              "The margin scenario holds eight-week city contribution before store costs per order constant. "
              "It covers 16 enabled stores for 28 nights at INR 2,300 each. Network and city break-even targets use "
              "different mixes. The estimates describe unchanged operations. Reforecast after restoring fees or changing coverage.",
              "", "Review actual orders and contribution weekly before increasing capacity. Open the [interactive chart](../outputs/forecasting/forecast.html) locally after downloading it."]
    REPORT.write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(scores.round(3).to_string(index=False))
    print("Selected:",winner,"| Week 8 check:",{k:round(float(v),3) for k,v in score(hold).items()})
    print(hold)
    print(totals.round(2).to_string(index=False))
    print("Reports:",OUT,REPORT)


if __name__=="__main__":
    main()
