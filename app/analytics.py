"""Pure filtering and metrics: no UI, file writing, model fit or simulation."""

import numpy as np
import pandas as pd
from typing import Any

from src.forecasting import metrics
from src.powerbi_inventory import selection_metrics
from app.runtime import is_demo


def filter_frame(frame, categories=None, products=None, start=None, end=None):
    selected = pd.Series(True,index=frame.index)
    if categories is not None:
        selected &= frame.cat_id.isin(categories)
    if products is not None:
        selected &= frame.item_id.isin(products)
    if start is not None:
        selected &= frame.calendar_date.ge(pd.Timestamp(start))
    if end is not None:
        selected &= frame.calendar_date.le(pd.Timestamp(end))
    return frame.loc[selected].copy()


def sales_kpis(frame):
    if frame.empty:
        return None
    return {"units":int(frame.units_sold.sum()),
        "estimated_value":frame.estimated_gross_sales_value.sum(min_count=1),
        "average_daily_units":float(frame.units_sold.sum()/frame.calendar_date.nunique()),
        "price_row_coverage_pct":float(100*(~frame.is_price_missing).mean()),
        "price_unit_coverage_pct":100*frame.priced_units.sum()/frame.units_sold.sum() if frame.units_sold.sum() else None}


def product_performance(frame):
    result = frame.groupby(["item_id","store_id","cat_id"],as_index=False).agg(
        total_units=("units_sold","sum"),average_daily_units=("units_sold","mean"),
        population_std=("units_sold",lambda s:s.std(ddof=0)))
    result["coefficient_of_variation"]=result.population_std/result.average_daily_units.replace(0,np.nan)
    return result.sort_values(["total_units","item_id"],ascending=[False,True]).reset_index(drop=True)


def category_performance(frame):
    result=frame.groupby("cat_id",as_index=False).units_sold.sum().rename(columns={"units_sold":"total_units"})
    denominator=result.total_units.sum()
    result["share_pct"]=100*result.total_units/denominator if denominator else np.nan
    return result.sort_values("total_units",ascending=False)


def weekday_performance(frame):
    result=frame.groupby(["iso_weekday","weekday"],as_index=False).agg(units=("units_sold","sum"),days=("calendar_date","nunique"))
    result["average_daily_units"]=result.units/result.days
    return result.sort_values("iso_weekday")


def forecast_kpis(frame):
    if frame.empty:
        return None
    result: dict[str, Any] = {prefix:metrics(frame.actual_units,frame[f"{prefix}_predicted_units"]) for prefix in ["baseline","lightgbm"]}
    b,m=result["baseline"]["wape_pct"],result["lightgbm"]["wape_pct"]
    result["relative_reduction_pct"]=100*(b-m)/b if b is not None and m is not None and b!=0 else None
    return result


def forecast_products(frame):
    records=[]
    for (item,category),part in frame.groupby(["item_id","cat_id"]):
        for prefix in ["baseline","lightgbm"]:
            records.append({"item_id":item,"cat_id":category,"model":prefix,**metrics(part.actual_units,part[f"{prefix}_predicted_units"])})
    return pd.DataFrame(records)


def inventory_kpis(tables,policy,products=None,start=None,end=None):
    demand=filter_frame(tables["inventory_demand"],products=products,start=start,end=end)
    if is_demo():
        from src.inventory_simulation import summarize
        daily = filter_frame(tables["inventory_daily"], products=products, start=start, end=end)
        daily = daily.loc[daily.policy.eq(policy)]
        if daily.empty or demand.empty:
            return {"selection_valid": False, "observed_demand_units": None, "metrics": None}
        joined = daily.merge(demand[["item_id", "store_id", "date_key", "observed_sales_proxy_units"]], on=["item_id", "store_id", "date_key"], validate="one_to_one")
        score = summarize(joined)
        reviews = filter_frame(tables["inventory_reviews"], products=products, start=start, end=end)
        reviews = reviews.loc[reviews.policy.eq(policy)]
        score["suggested_reorder_units"] = int(reviews.suggested_reorder_units.sum())
        score["blocked_reviews"] = int(reviews.status.eq("blocked_forecast_horizon").sum())
        return {"selection_valid": True, "observed_demand_units": int(demand.observed_sales_proxy_units.sum()), "metrics": score}
    return selection_metrics(tables,policy,items=products,dates=demand.date_key.unique().tolist())
