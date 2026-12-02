import streamlit as st
import pandas as pd
import requests
from io import StringIO

st.set_page_config(page_title='FRED Macro Intelligence', page_icon='📊', layout='wide')
# name: (FRED ID, frequency, transformation, units, interpretation)
INDICATORS = {
 'Real GDP growth': ('GDPC1','Quarterly','annualized','%', 'Faster real output growth suggests stronger economic activity; negative growth indicates contraction in that quarter.'),
 'CPI inflation': ('CPIAUCSL','Monthly','yoy','%', 'Lower inflation means slower price growth when inflation remains positive, not falling prices. Persistent inflation may constrain monetary easing.'),
 'Core CPI inflation': ('CPILFESL','Monthly','yoy','%', 'Excludes food and energy and helps assess underlying consumer price pressures.'),
 'PCE inflation': ('PCEPI','Monthly','yoy','%', 'The Federal Reserve targets 2% inflation over the longer run using the overall PCE price index.'),
 'Core PCE inflation': ('PCEPILFE','Monthly','yoy','%', 'Excludes food and energy and helps assess underlying inflation pressures.'),
 'Unemployment rate': ('UNRATE','Monthly','level','%', 'Rising unemployment may indicate labor market softening; falling unemployment may indicate strengthening.'),
 'Nonfarm payrolls': ('PAYEMS','Monthly','difference','thousand jobs', 'Positive payroll changes indicate net job gains; negative changes indicate net job losses.'),
 'Federal funds rate': ('FEDFUNDS','Monthly','level','%', 'Higher effective rates generally increase short-term funding costs. This is a monthly average, not the policy target range.'),
 '10-year Treasury yield': ('DGS10','Daily','level','%', 'Higher yields generally reduce existing fixed-rate bond prices, all else equal.'),
 '2-year Treasury yield': ('DGS2','Daily','level','%', 'Shorter-term yields reflect expected policy rates and risk premia.'),
 'Treasury yield curve spread': ('T10Y2Y','Daily','level','pp', 'A negative spread indicates an inverted 10-year/2-year curve; inversion does not guarantee recession.'),
 'Retail sales growth': ('RSAFS','Monthly','mom','%', 'Positive nominal sales growth suggests higher retail spending, but can also reflect price increases.'),
 'Industrial production growth': ('INDPRO','Monthly','mom','%', 'Positive growth indicates rising industrial output during the month.'),
 'Initial jobless claims': ('ICSA','Weekly','level','claims', 'Rising initial claims may indicate more layoffs; weekly observations can be volatile.')
}

@st.cache_data(ttl=3600, show_spinner=False)
def load_fred(series_id):
    response = requests.get('https://fred.stlouisfed.org/graph/fredgraph.csv', params={'id':series_id}, timeout=25)
    response.raise_for_status()
    df = pd.read_csv(StringIO(response.text))
    if series_id not in df.columns or len(df.columns) < 2:
        raise ValueError('FRED returned an unexpected data format.')
    dates = pd.to_datetime(df.iloc[:,0], errors='coerce')
    values = pd.to_numeric(df[series_id], errors='coerce')
    s = pd.Series(values.to_numpy(), index=dates, name=series_id)
    return s.loc[~s.index.isna()].sort_index().dropna()

def transform(s, method, frequency):
    # Reindex monthly/quarterly data so missing periods are not silently skipped.
    if frequency in ('Monthly','Quarterly'):
        s = s.asfreq('MS' if frequency == 'Monthly' else 'QS')
    if method == 'yoy': return (s / s.shift(12) - 1) * 100
    if method == 'annualized': return ((s / s.shift(1)) ** 4 - 1) * 100
    if method == 'mom': return (s / s.shift(1) - 1) * 100
    if method == 'difference': return s.diff()
    return s

def format_value(value, unit):
    if unit == '%': return f'{value:,.2f}%'
    if unit == 'pp': return f'{value:,.2f} pp'
    return f'{value:,.0f} {unit}'

def summarize(s, unit, frequency, context):
    valid = s.dropna()
    if len(valid) < 2: raise ValueError('Fewer than two usable observations.')
    previous, latest = valid.iloc[-2:]
    change = latest - previous
    delta_unit = 'pp' if unit in ('%', 'pp') else unit
    direction = 'increased' if change > 0 else 'decreased' if change < 0 else 'was unchanged'
    delta = f'{change:+,.2f} {delta_unit}' if delta_unit == 'pp' else f'{change:+,.0f} {delta_unit}'
    text = (f'The indicator {direction}: {format_value(previous,unit)} on '
            f'{valid.index[-2]:%Y-%m-%d} versus {format_value(latest,unit)} on '
            f'{valid.index[-1]:%Y-%m-%d} (change: {delta}). {context}')
    return latest, previous, delta, text, valid.index[-1], valid.index[-2]

st.title('FRED Macro Intelligence')
st.caption('U.S. economic dashboard | Federal Reserve Economic Data, St. Louis Fed')
with st.sidebar:
    st.header('Dashboard settings')
    selected = st.multiselect('Economic indicators', list(INDICATORS), default=['Real GDP growth','CPI inflation','Unemployment rate','Nonfarm payrolls','Federal funds rate','10-year Treasury yield'])
    years = st.slider('Chart history (years)', 1, 30, 5)
    if st.button('Refresh FRED data'):
        load_fred.clear()
    st.caption('Data cached for one hour. Each series retains its own observation frequency.')
if not selected:
    st.info('Choose at least one indicator in the sidebar.')
    st.stop()
results = {}
with st.spinner('Retrieving FRED observations...'):
    for name in selected:
        sid, freq, method, unit, context = INDICATORS[name]
        try:
            raw = load_fred(sid)
            series = transform(raw, method, freq)
            stats = summarize(series, unit, freq, context)
            results[name] = (raw, series, stats)
        except (requests.RequestException, ValueError, KeyError, IndexError) as exc:
            st.warning(f'{name}: data unavailable ({exc}). Try refreshing later.')
st.subheader('Economic snapshot')
cols = st.columns(3)
rows = []
for i,(name,(raw, series, stats)) in enumerate(results.items()):
    latest, previous, delta, commentary, date, prev_date = stats
    sid, freq, method, unit, context = INDICATORS[name]
    with cols[i%3]:
        st.metric(name, format_value(latest,unit), delta, delta_color='off')
        st.caption(f'Observation: {date:%Y-%m-%d} | {freq}')
    rows.append({'Indicator':name,'FRED ID':sid,'Frequency':freq,'Unit':unit,'Latest date':date.date(),'Latest':latest,'Previous date':prev_date.date(),'Previous':previous,'Change':latest-previous,'Commentary':commentary})
if not results:
    st.stop()
st.divider()
st.subheader('Economic commentary')
for name,(_,_,stats) in results.items():
    st.markdown(f'**{name}** — {stats[3]}')
st.subheader('Historical data explorer')
name = st.selectbox('Choose an indicator', list(results))
raw, series, stats = results[name]
sid, freq, method, unit, context = INDICATORS[name]
cutoff = series.dropna().index[-1] - pd.DateOffset(years=years)
chart = series.loc[series.index >= cutoff].rename(f'{name} ({unit})')
st.line_chart(chart)
st.markdown(f'[Original FRED series: {sid}](https://fred.stlouisfed.org/series/{sid})')
data = pd.concat([raw.rename('Original FRED value'),series.rename(f'Dashboard value ({unit})')],axis=1).rename_axis('Observation date')
st.dataframe(data.loc[data.index >= cutoff].sort_index(ascending=False))
st.download_button('Download complete indicator history (CSV)',data.to_csv().encode('utf-8'),file_name=f'{sid}.csv',mime='text/csv')
summary = pd.DataFrame(rows)
st.subheader('Latest versus previous observations')
st.dataframe(summary.drop(columns='Commentary'),hide_index=True)
st.download_button('Download economic snapshot and commentary (CSV)',summary.to_csv(index=False).encode('utf-8'),file_name='macro_snapshot.csv',mime='text/csv')
st.caption('Source: FRED, Federal Reserve Bank of St. Louis. Latest available revised data, not real-time historical vintages. Dates are observation periods, not release dates. Comparisons use the previous valid transformed observation, which may not be adjacent if data are missing. Commentary is rule-based, not investment advice or a forecast.')
