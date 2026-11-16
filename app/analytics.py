"""Pure filtering and metrics: no UI, file writing, model fit or simulation."""

import numpy as np
import pandas as pd

from src.forecasting import metrics
from src.powerbi_inventory import selection_metrics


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
    result={prefix:metrics(frame.actual_units,frame[f"{prefix}_predicted_units"]) for prefix in ["baseline","lightgbm"]}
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
    return selection_metrics(tables,policy,items=products,dates=demand.date_key.unique().tolist())
