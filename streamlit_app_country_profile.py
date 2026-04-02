#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
from typing import Iterable

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


# -----------------------------------------------------------------------------
# Paths
# -----------------------------------------------------------------------------

PROCESSED_DIR = Path("data/processed")
INDICATORS_DIR = PROCESSED_DIR / "indicators"
METADATA_DIR = PROCESSED_DIR / "metadata"

PROFILE_CANDIDATES = [
    PROCESSED_DIR,
    PROCESSED_DIR / "panels",
]

COUNTRY_HINTS = ["SYR", "LBN", "EGY"]


# -----------------------------------------------------------------------------
# Streamlit page
# -----------------------------------------------------------------------------

st.set_page_config(page_title="Country Macro Profile Dashboard", layout="wide")
st.title("Country Macro Profile Dashboard")
st.caption("FX, CPI, food/energy proxies, inflation, and metadata across fragile-economy country panels")


# -----------------------------------------------------------------------------
# Utilities
# -----------------------------------------------------------------------------

def first_existing(paths: Iterable[Path]) -> Path | None:
    for p in paths:
        if p.exists():
            return p
    return None


def find_profile_path(country: str) -> Path | None:
    country = country.lower()
    candidates = []
    for base in PROFILE_CANDIDATES:
        candidates.append(base / f"{country}_country_profile_monthly.csv")
    return first_existing(candidates)


def find_indicators_path(country: str) -> Path | None:
    country = country.lower()
    candidates = [
        INDICATORS_DIR / f"{country}_indicators_monthly.csv",
        PROCESSED_DIR / f"{country}_indicators_monthly.csv",
    ]
    return first_existing(candidates)


def load_csv_safe(path: Path | None) -> pd.DataFrame:
    if path is None or not path.exists():
        return pd.DataFrame()
    df = pd.read_csv(path)
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
    return df


@st.cache_data
def list_available_countries() -> list[str]:
    found = set()

    for base in PROFILE_CANDIDATES:
        if not base.exists():
            continue
        for p in base.glob("*_country_profile_monthly.csv"):
            code = p.name.replace("_country_profile_monthly.csv", "").upper()
            found.add(code)

    found.update(COUNTRY_HINTS)
    return sorted(found)


@st.cache_data
def load_profile(country: str) -> pd.DataFrame:
    path = find_profile_path(country)
    return load_csv_safe(path)


@st.cache_data
def load_indicators(country: str) -> pd.DataFrame:
    path = find_indicators_path(country)
    return load_csv_safe(path)


@st.cache_data
def load_metadata_table(name: str) -> pd.DataFrame:
    path = METADATA_DIR / name
    return load_csv_safe(path)


def safe_numeric(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


def get_first_nonnull_str(df: pd.DataFrame, col: str) -> str | None:
    if col not in df.columns:
        return None
    vals = df[col].dropna().astype(str).unique().tolist()
    return vals[0] if vals else None


def pretty_proxy_name(name: str | None) -> str:
    if not name:
        return "not specified"

    mapping = {
        "FOOD_PRICE_WB_PROXY_BUILTIN_INDEX": "WB built-in food index",
        "FOOD_PRICE_WB_PROXY_INDEX_MEDIAN": "Food basket proxy: median of normalized product indices (base 100)",
        "FOOD_PRICE_WB_PROXY_INDEX_MEAN": "Food basket proxy: mean of normalized product indices (base 100)",
        "FOOD_PRICE_WB_PROXY_RAW_MEDIAN": "Food proxy: median of raw product prices",
        "ENERGY_PRICE_WB_PROXY_INDEX_MEDIAN": "Energy proxy: median of normalized product indices (base 100)",
        "ENERGY_PRICE_WB_PROXY_INDEX_MEAN": "Energy proxy: mean of normalized product indices (base 100)",
        "ENERGY_PRICE_WB_PROXY_RAW_MEDIAN": "Energy proxy: median of raw product prices",
        "FX_MARKET_WB_PREFERRED": "World Bank market FX proxy",
        "FX_MARKET_WB_MEDIAN": "World Bank market FX median",
        "FX_PARALLEL_PREFERRED": "Preferred parallel FX",
        "FX_OFFICIAL_PREFERRED": "Preferred official FX",
    }
    return mapping.get(name, name)


def units_for_proxy(name: str | None, fallback: str) -> str:
    if not name:
        return fallback
    if "INDEX" in name:
        return "Index"
    if "RAW" in name:
        return "Local currency"
    if "BUILTIN_INDEX" in name:
        return "Source-defined index"
    return fallback


def add_log_option(fig: go.Figure, log_y: bool) -> go.Figure:
    if log_y:
        fig.update_yaxes(type="log")
    return fig


def apply_date_filter(df: pd.DataFrame, start_date, end_date) -> pd.DataFrame:
    if df.empty or "date" not in df.columns:
        return df
    out = df.copy()
    out = out[(out["date"] >= pd.Timestamp(start_date)) & (out["date"] <= pd.Timestamp(end_date))]
    return out


def latest_nonnull(df: pd.DataFrame, col: str):
    if col not in df.columns:
        return None
    s = safe_numeric(df[col])
    tmp = df.loc[s.notna(), ["date"]].copy()
    if tmp.empty:
        return None
    idx = s.last_valid_index()
    return s.loc[idx]


def add_regime_lines(fig: go.Figure, show: bool) -> go.Figure:
    if not show:
        return fig

    regime_dates = [
        ("2011-03-01", "2011"),
        ("2019-10-01", "2019"),
        ("2020-01-01", "2020"),
        ("2023-01-01", "2023"),
    ]
    for d, label in regime_dates:
        fig.add_vline(x=pd.Timestamp(d), line_dash="dash", opacity=0.35)
        fig.add_annotation(
            x=pd.Timestamp(d),
            y=1,
            yref="paper",
            text=label,
            showarrow=False,
            yanchor="bottom",
            opacity=0.7,
        )
    return fig


def availability_matrix(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    if df.empty or not cols:
        return pd.DataFrame()
    mat = df[cols].notna().astype(int).T
    mat.columns = df["date"].astype(str).tolist()
    return mat


def metric_card(label: str, value) -> None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        st.metric(label, "NA")
    else:
        st.metric(label, value)


# -----------------------------------------------------------------------------
# Sidebar controls
# -----------------------------------------------------------------------------

available_countries = list_available_countries()

st.sidebar.header("Controls")
selected_country = st.sidebar.selectbox("Country", available_countries, index=0 if "SYR" not in available_countries else available_countries.index("SYR"))
compare_country = st.sidebar.selectbox("Compare with (optional)", ["None"] + available_countries, index=0)

profile = load_profile(selected_country)
indicators = load_indicators(selected_country)

if profile.empty:
    st.warning(f"No processed profile found for {selected_country}.")
    st.stop()

profile = profile.sort_values("date").reset_index(drop=True)

min_date = profile["date"].min().date()
max_date = profile["date"].max().date()

date_range = st.sidebar.slider(
    "Date range",
    min_value=min_date,
    max_value=max_date,
    value=(min_date, max_date),
)

log_fx = st.sidebar.checkbox("Log scale for FX plots", value=True)
show_regimes = st.sidebar.checkbox("Show regime lines", value=False)
show_compare = compare_country != "None"

profile = apply_date_filter(profile, date_range[0], date_range[1])

compare_profile = pd.DataFrame()
if show_compare:
    compare_profile = load_profile(compare_country)
    if not compare_profile.empty:
        compare_profile = compare_profile.sort_values("date").reset_index(drop=True)
        compare_profile = apply_date_filter(compare_profile, date_range[0], date_range[1])


# -----------------------------------------------------------------------------
# Header summary
# -----------------------------------------------------------------------------

food_proxy_series = get_first_nonnull_str(profile, "food_price_proxy_series")
energy_proxy_series = get_first_nonnull_str(profile, "energy_price_proxy_series")
fx_parallel_series = get_first_nonnull_str(profile, "fx_parallel_series")

c1, c2, c3, c4 = st.columns(4)
with c1:
    metric_card("Rows", f"{len(profile):,}")
with c2:
    metric_card("Date span", f"{profile['date'].min().date()} → {profile['date'].max().date()}")
with c3:
    metric_card("Latest parallel FX", latest_nonnull(profile, "fx_parallel"))
with c4:
    metric_card("Latest COL inflation", latest_nonnull(profile, "cost_of_living_inflation"))

with st.expander("Selected series and proxy definitions", expanded=True):
    st.write(f"**Food proxy:** {pretty_proxy_name(food_proxy_series)}")
    st.write(f"**Energy proxy:** {pretty_proxy_name(energy_proxy_series)}")
    st.write(f"**Parallel FX:** {pretty_proxy_name(fx_parallel_series)}")


# -----------------------------------------------------------------------------
# Tabs
# -----------------------------------------------------------------------------

tab_overview, tab_prices, tab_fx, tab_infl, tab_ind, tab_meta, tab_raw = st.tabs(
    ["Overview", "Prices & CPI", "FX", "Inflation", "Indicators", "Metadata", "Raw data"]
)


# -----------------------------------------------------------------------------
# Overview
# -----------------------------------------------------------------------------

with tab_overview:
    st.subheader("Overview")

    availability_cols = [
        c for c in [
            "cpi_food_fao",
            "cpi_general_wb",
            "food_price_proxy",
            "energy_price_proxy",
            "cost_of_living_index",
            "fx_parallel",
            "fx_official",
            "fx_market_estimated",
            "fx_spread",
            "fx_ratio",
            "food_inflation_proxy",
            "energy_inflation_proxy",
            "cost_of_living_inflation",
        ]
        if c in profile.columns
    ]

    avail = availability_matrix(profile, availability_cols)
    if not avail.empty:
        fig_av = px.imshow(
            avail,
            aspect="auto",
            labels=dict(x="Time", y="Variable", color="Available"),
            title=f"{selected_country} profile data availability",
        )
        fig_av.update_xaxes(showticklabels=False)
        st.plotly_chart(fig_av, use_container_width=True)

    overview_cols = [c for c in [
        "date", "country", "cpi_food_fao", "cpi_general_wb",
        "food_price_proxy", "energy_price_proxy", "cost_of_living_index",
        "fx_parallel", "fx_official", "fx_spread", "fx_ratio"
    ] if c in profile.columns]

    st.dataframe(profile[overview_cols].tail(24), use_container_width=True)


# -----------------------------------------------------------------------------
# Prices & CPI
# -----------------------------------------------------------------------------

with tab_prices:
    st.subheader("Prices & CPI")

    fig_cpi = go.Figure()
    if "cpi_food_fao" in profile.columns:
        fig_cpi.add_trace(go.Scatter(
            x=profile["date"], y=safe_numeric(profile["cpi_food_fao"]),
            mode="lines", name="cpi_food_fao"
        ))
    if "cpi_general_wb" in profile.columns:
        fig_cpi.add_trace(go.Scatter(
            x=profile["date"], y=safe_numeric(profile["cpi_general_wb"]),
            mode="lines", name="cpi_general_wb"
        ))
    fig_cpi.update_layout(
        title=f"{selected_country} CPI series",
        xaxis_title="Date",
        yaxis_title="Index",
    )
    fig_cpi = add_regime_lines(fig_cpi, show_regimes)
    st.plotly_chart(fig_cpi, use_container_width=True)

    proxy_ylabel = f"Food: {units_for_proxy(food_proxy_series, 'Value')} | Energy: {units_for_proxy(energy_proxy_series, 'Value')}"
    fig_proxy = go.Figure()
    if "food_price_proxy" in profile.columns:
        fig_proxy.add_trace(go.Scatter(
            x=profile["date"], y=safe_numeric(profile["food_price_proxy"]),
            mode="lines", name="food_price_proxy"
        ))
    if "energy_price_proxy" in profile.columns:
        fig_proxy.add_trace(go.Scatter(
            x=profile["date"], y=safe_numeric(profile["energy_price_proxy"]),
            mode="lines", name="energy_price_proxy"
        ))
    if "cost_of_living_index" in profile.columns:
        fig_proxy.add_trace(go.Scatter(
            x=profile["date"], y=safe_numeric(profile["cost_of_living_index"]),
            mode="lines", name="cost_of_living_index"
        ))
    fig_proxy.update_layout(
        title=f"{selected_country} food, energy, and cost-of-living proxies",
        xaxis_title="Date",
        yaxis_title=proxy_ylabel,
    )
    fig_proxy = add_regime_lines(fig_proxy, show_regimes)
    st.plotly_chart(fig_proxy, use_container_width=True)

    if show_compare and not compare_profile.empty:
        st.subheader("Country comparison: selected proxy levels")

        cmp = pd.DataFrame({"date": profile["date"]})
        for col in ["food_price_proxy", "energy_price_proxy", "cost_of_living_index"]:
            if col in profile.columns:
                cmp[f"{selected_country}_{col}"] = safe_numeric(profile[col])
            if col in compare_profile.columns:
                tmp = compare_profile[["date", col]].copy()
                tmp[col] = safe_numeric(tmp[col])
                cmp = cmp.merge(tmp.rename(columns={col: f"{compare_country}_{col}"}), on="date", how="outer")

        cmp = cmp.sort_values("date")
        value_cols = [c for c in cmp.columns if c != "date"]
        if value_cols:
            cmp_long = cmp.melt(id_vars="date", value_vars=value_cols, var_name="series", value_name="value")
            fig_cmp = px.line(cmp_long, x="date", y="value", color="series", title="Cross-country proxy comparison")
            st.plotly_chart(fig_cmp, use_container_width=True)


# -----------------------------------------------------------------------------
# FX
# -----------------------------------------------------------------------------

with tab_fx:
    st.subheader("FX")

    fig_fx = go.Figure()
    if "fx_parallel" in profile.columns:
        fig_fx.add_trace(go.Scatter(
            x=profile["date"], y=safe_numeric(profile["fx_parallel"]),
            mode="lines", name="fx_parallel"
        ))
    if "fx_official" in profile.columns:
        fig_fx.add_trace(go.Scatter(
            x=profile["date"], y=safe_numeric(profile["fx_official"]),
            mode="lines", name="fx_official"
        ))
    if "fx_market_estimated" in profile.columns:
        fig_fx.add_trace(go.Scatter(
            x=profile["date"], y=safe_numeric(profile["fx_market_estimated"]),
            mode="lines", name="fx_market_estimated"
        ))
    fig_fx.update_layout(
        title=f"{selected_country} FX levels",
        xaxis_title="Date",
        yaxis_title="LCU per USD",
    )
    fig_fx = add_log_option(fig_fx, log_fx)
    fig_fx = add_regime_lines(fig_fx, show_regimes)
    st.plotly_chart(fig_fx, use_container_width=True)

    cfx1, cfx2 = st.columns(2)

    with cfx1:
        fig_spread = go.Figure()
        if "fx_spread" in profile.columns and safe_numeric(profile["fx_spread"]).notna().any():
            fig_spread.add_trace(go.Scatter(
                x=profile["date"], y=safe_numeric(profile["fx_spread"]),
                mode="lines", name="fx_spread"
            ))
            fig_spread.update_layout(
                title=f"{selected_country} FX spread",
                xaxis_title="Date",
                yaxis_title="LCU per USD",
            )
            fig_spread = add_regime_lines(fig_spread, show_regimes)
            st.plotly_chart(fig_spread, use_container_width=True)
        else:
            st.info("FX spread unavailable or undefined for selected period.")

    with cfx2:
        fig_ratio = go.Figure()
        if "fx_ratio" in profile.columns and safe_numeric(profile["fx_ratio"]).notna().any():
            fig_ratio.add_trace(go.Scatter(
                x=profile["date"], y=safe_numeric(profile["fx_ratio"]),
                mode="lines", name="fx_ratio"
            ))
            fig_ratio.update_layout(
                title=f"{selected_country} FX ratio",
                xaxis_title="Date",
                yaxis_title="Ratio",
            )
            fig_ratio = add_regime_lines(fig_ratio, show_regimes)
            st.plotly_chart(fig_ratio, use_container_width=True)
        else:
            st.info("FX ratio unavailable or undefined for selected period.")


# -----------------------------------------------------------------------------
# Inflation
# -----------------------------------------------------------------------------

with tab_infl:
    st.subheader("Inflation")

    fig_infl = go.Figure()
    for col in ["food_inflation_proxy", "energy_inflation_proxy", "cost_of_living_inflation"]:
        if col in profile.columns and safe_numeric(profile[col]).notna().any():
            fig_infl.add_trace(go.Scatter(
                x=profile["date"], y=safe_numeric(profile[col]),
                mode="lines", name=col
            ))

    fig_infl.update_layout(
        title=f"{selected_country} inflation proxies",
        xaxis_title="Date",
        yaxis_title="Monthly percent change (fraction)",
    )
    fig_infl = add_regime_lines(fig_infl, show_regimes)
    st.plotly_chart(fig_infl, use_container_width=True)

    smooth_window = st.slider("Inflation smoothing window", min_value=1, max_value=12, value=3, key="infl_smooth")

    smooth_df = profile[["date"]].copy()
    for col in ["food_inflation_proxy", "energy_inflation_proxy", "cost_of_living_inflation"]:
        if col in profile.columns:
            smooth_df[col] = safe_numeric(profile[col]).rolling(smooth_window, min_periods=1).mean()

    smooth_long = smooth_df.melt(id_vars="date", var_name="series", value_name="value")
    smooth_long = smooth_long.dropna(subset=["value"])

    if not smooth_long.empty:
        fig_sm = px.line(
            smooth_long,
            x="date",
            y="value",
            color="series",
            title=f"{selected_country} smoothed inflation proxies",
        )
        fig_sm.update_layout(
            xaxis_title="Date",
            yaxis_title=f"{smooth_window}-month rolling mean of monthly percent change",
        )
        st.plotly_chart(fig_sm, use_container_width=True)


# -----------------------------------------------------------------------------
# Indicators
# -----------------------------------------------------------------------------

with tab_ind:
    st.subheader("Indicators")

    if indicators.empty:
        st.info("No indicators file found for this country.")
    else:
        ind_cols = [c for c in indicators.columns if c not in {"date", "country"}]
        selected_ind_cols = st.multiselect(
            "Indicator columns",
            ind_cols,
            default=ind_cols[:6] if len(ind_cols) > 6 else ind_cols,
        )

        if selected_ind_cols:
            indicators_f = apply_date_filter(indicators, date_range[0], date_range[1])
            ind_long = indicators_f[["date"] + selected_ind_cols].melt(
                id_vars="date",
                var_name="indicator",
                value_name="value",
            )
            ind_long["value"] = pd.to_numeric(ind_long["value"], errors="coerce")
            ind_long = ind_long.dropna(subset=["value"])

            if not ind_long.empty:
                fig_ind = px.line(
                    ind_long,
                    x="date",
                    y="value",
                    color="indicator",
                    title=f"{selected_country} indicators",
                )
                st.plotly_chart(fig_ind, use_container_width=True)

        st.dataframe(indicators.tail(24), use_container_width=True)


# -----------------------------------------------------------------------------
# Metadata
# -----------------------------------------------------------------------------

with tab_meta:
    st.subheader("Metadata")

    source_registry = load_metadata_table("source_registry.csv")
    coverage_summary = load_metadata_table("country_coverage_summary.csv")
    variable_dictionary = load_metadata_table("variable_dictionary.csv")

    if not source_registry.empty:
        st.markdown("**Source registry**")
        sr = source_registry.copy()
        if "country" in sr.columns:
            sr = sr.loc[sr["country"].astype(str).str.upper() == selected_country]
        st.dataframe(sr, use_container_width=True)

    if not coverage_summary.empty:
        st.markdown("**Country coverage summary**")
        cov = coverage_summary.copy()
        if "country" in cov.columns:
            cov = cov.loc[cov["country"].astype(str).str.upper() == selected_country]
        st.dataframe(cov, use_container_width=True)

    if not variable_dictionary.empty:
        st.markdown("**Variable dictionary**")
        st.dataframe(variable_dictionary, use_container_width=True)


# -----------------------------------------------------------------------------
# Raw data
# -----------------------------------------------------------------------------

with tab_raw:
    st.subheader("Raw filtered profile data")

    raw_cols = st.multiselect(
        "Columns to show",
        profile.columns.tolist(),
        default=profile.columns.tolist()[:12],
    )

    raw_view = profile[raw_cols].copy() if raw_cols else profile.copy()
    st.dataframe(raw_view, use_container_width=True)

    csv = profile.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download filtered profile CSV",
        csv,
        file_name=f"{selected_country.lower()}_country_profile_filtered.csv",
        mime="text/csv",
    )
