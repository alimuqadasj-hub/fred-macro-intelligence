# FRED Macro Intelligence
A classroom-ready Streamlit dashboard with 14 U.S. economic indicators. No API key needed; uses public FRED graph CSV downloads one series at a time.

## Deploy
Upload app.py and requirements.txt to the root of a GitHub repository. At https://share.streamlit.io choose the repository, branch main, entry point app.py, and deploy. No secrets required.

## Local run
pip install -r requirements.txt
streamlit run app.py

## Methods
Inflation = 100*(index/index 12 months ago - 1). GDP growth = 100*((GDP/GDP previous quarter)^4 - 1). Retail and industrial production growth = 100*(level/previous month - 1). Payroll change = current employment minus previous month in thousands. Rates and claims use original levels. Changes between percentage rates are percentage points. Previous means previous valid transformed observation; check both observation dates. FRED data can be revised. Commentary is deterministic and conditional, not a forecast. The public CSV endpoint may be unavailable or change. No live deployment has been verified.
