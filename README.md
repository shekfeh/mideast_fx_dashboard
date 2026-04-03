# 📊 Middle East (Fragile) Economies Macro Dashboard  
**FX, Inflation, and Cost-of-Living Analysis for Crisis Economies**

---

## 🧠 Overview

This project builds a **data pipeline and interactive dashboard** for analyzing macroeconomic dynamics in fragile and crisis-affected economies.

live preview is available under:

https://mideastfx.streamlit.app/


It integrates:

- Foreign exchange (official vs parallel)
- Consumer price indices (FAO, World Bank)
- Food and energy price proxies
- Cost-of-living indices
- Derived inflation metrics

The system transforms **heterogeneous, incomplete, and inconsistent data sources** into a **coherent monthly analytical panel** suitable for:

- economic analysis
- policy research
- financial monitoring
- humanitarian assessment

---

## 🎯 Key Features

### 📈 Multi-source data integration
- World Bank (macro + market datasets)
- FAOSTAT (monthly CPI, food indices)
- WFP / market price datasets
- Custom FX datasets (official, parallel, estimated)

### Proxy construction (core innovation)
- Food price proxy (median/mean of normalized products)
- Energy proxy
- Cost-of-living index
- FX market estimates

### Standardized data model
```
date | country | series_name | value | unit | frequency | source
```

### 📊 Derived indicators
- FX spread (parallel – official)
- FX ratio (parallel / official)
- Inflation proxies (food, energy, COL)

---

## Project Structure

```
data/
  raw/
  interim/
  processed/
    indicators/
    metadata/

apps/
README.md
requirments.txt
```

## 📊 Dashboard

Tabs:
- Overview
- Prices & CPI
- FX
- Inflation
- Indicators
- Metadata

---

## Methodology

Inflation:

```
Inflation_t = (X_t / X_{t-1}) - 1
```

Cost of living:

```
COL = Food + Energy
```

---

## ⚠️ Notes

- FAO CPI ≠ WB CPI (food vs general)
- Duplicate dates expected
- FX convergence may be policy or data issue

---

## Use Cases

- Crisis monitoring
- FX distortion analysis
- Inflation tracking
- Policy research

---

## Stack

- Python
- Pandas
- Plotly
- Streamlit

---

## 👤 Author

Suhaib Shekfeh
