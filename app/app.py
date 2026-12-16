# WDI Planner App (Module 10). Streamlit decision-support app; it recommends, a person decides.
# Run: streamlit run app.py   (environment variable WDI_ROOT = project folder; optional GEMINI_API_KEY for the assistant)
import os, sys, json, time, base64, random
from contextlib import contextmanager
try:
    import fcntl   # file locks on Linux and macOS (Colab, Streamlit Cloud, Docker)
except ImportError:
    fcntl = None
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import altair as alt
import streamlit as st

ROOT = os.environ.get('WDI_ROOT', os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = lambda *a: os.path.join(ROOT, *a)
sys.path.insert(0, P('src'))
RISK_ORDER = ['Critical', 'High', 'Medium', 'Low', 'Excess Inventory', 'No Forecast Demand', 'Unknown Stock', 'Data Quality Review']
RISK_COL = {'Critical': '#d03b3b', 'High': '#ec835a', 'Medium': '#fab01f', 'Low': '#0ca30a', 'Excess Inventory': '#257de0',
            'No Forecast Demand': '#9c9c9c', 'Unknown Stock': '#b0b0b0', 'Data Quality Review': '#ee7fac'}
BLUE, ORANGE = '#257de0', '#f47230'
NAVY, ACCENT = '#0b2545', '#f28c28'
LOG_DIR = os.environ.get('WDI_LOG_DIR', P('outputs', 'logs'))   # tests point this to a temporary folder
DECISIONS_LOG = os.path.join(LOG_DIR, '10_planner_decisions.csv')
MANAGER_LOG = os.path.join(LOG_DIR, '10_manager_signoffs.csv')
def _policy(name, default):
    try:
        pol = pd.read_csv(P('data', 'synthetic', 'inventory_policies.csv')).set_index('parameter')['value']
        return float(pol[name])
    except Exception:
        return default


def _budget(default=92000.0):
    try:
        cap = pd.read_csv(P('data', 'synthetic', 'warehouse_capacity_scenarios.csv')).set_index('capacity_scenario')
        return float(cap.loc['Base', 'weekly_purchase_budget'])
    except Exception:
        return default


APPROVAL_LIMIT = _policy('manager_approval_value_threshold', 5000.0)   # simulated policy value (Module 6)
WEEKLY_BUDGET = _budget()                                               # simulated Base weekly purchase budget (Module 6)
PLANNER_COLS = ['decision', 'product', 'supplier', 'order_units', 'approved_units', 'comment', 'status', 'planner', 'recorded_at_utc']
MANAGER_COLS = ['supplier', 'lines', 'approved_units', 'approved_value', 'planners', 'manager', 'decision', 'comment', 'status', 'recorded_at_utc']

st.set_page_config(page_title='WDI | Warehouse Decision Intelligence', page_icon='\U0001F4E6', layout='wide', initial_sidebar_state='expanded')

# ---------------- look and feel ----------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stMarkdown, .stText, button, input, textarea, select { font-family: 'Inter', 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; }
.stApp { background: #f4f6fa; }
[data-testid="stToolbar"], [data-testid="stDecoration"], footer, #MainMenu { display: none !important; }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.6rem; padding-bottom: 2rem; max-width: 1400px; }
h1, h2, h3 { color: #0b2545; letter-spacing: -0.01em; }
/* sidebar */
[data-testid="stSidebar"] { background: linear-gradient(180deg, #0b2545 0%, #13315c 100%); }
[data-testid="stSidebar"] * { color: #dbe4f0; }
[data-testid="stSidebar"] [role="radiogroup"] { gap: 2px; }
[data-testid="stSidebar"] [role="radiogroup"] label { padding: 9px 12px; border-radius: 8px; width: 100%; transition: background .15s; }
[data-testid="stSidebar"] [role="radiogroup"] label:hover { background: rgba(255,255,255,0.08); }
[data-testid="stSidebar"] label[data-testid="stRadioOption"] p { font-size: 14.5px; font-weight: 600; color: #e8eef6; }
[data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected="true"] { background: rgba(242,140,40,0.18); box-shadow: inset 3px 0 0 #f28c28; }
[data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected="true"] p { color: #ffffff; font-weight: 700; }
[data-testid="stSidebar"] label[data-testid="stRadioOption"] > div > div:not([data-testid="stMarkdownContainer"]) { display: none; }
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p { text-transform: uppercase; font-size: 11px; letter-spacing: .08em; color: #8fa6c4; }
.brand { display: flex; align-items: center; gap: 10px; margin: 4px 0 2px 0; }
.brand-mark { width: 38px; height: 38px; border-radius: 9px; background: #f28c28; display: flex; align-items: center; justify-content: center; font-weight: 800; color: #0b2545 !important; font-size: 15px; }
.brand-name { font-weight: 700; font-size: 17px; color: #ffffff !important; line-height: 1.1; }
.brand-sub { font-size: 11.5px; color: #8fa6c4 !important; }
.side-note { margin-top: 14px; padding: 12px 14px; border-radius: 10px; background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.10); font-size: 12.5px; line-height: 1.45; }
.side-week { display: inline-block; margin-top: 10px; padding: 4px 10px; border-radius: 999px; background: rgba(255,255,255,0.08); font-size: 12px; }
/* hero and page headers */
.hero { position: relative; border-radius: 16px; overflow: hidden; background-size: cover; background-position: center right; min-height: 290px; box-shadow: 0 10px 30px rgba(11,37,69,0.18); margin-bottom: 22px; }
.hero-inner { position: relative; padding: 38px 42px; max-width: 640px; }
.eyebrow { text-transform: uppercase; letter-spacing: .14em; font-size: 12px; font-weight: 700; color: #f6b26b; }
.hero h1 { color: #ffffff; font-size: 38px; font-weight: 800; margin: 8px 0 10px 0; line-height: 1.12; }
.hero p { color: #d6e1ef; font-size: 16px; line-height: 1.55; margin: 0 0 18px 0; max-width: 520px; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip { background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.18); color: #ffffff; border-radius: 999px; padding: 5px 12px; font-size: 12.5px; font-weight: 500; }
.page-head { position: relative; border-radius: 14px; overflow: hidden; background-size: cover; background-position: center right; min-height: 128px; margin-bottom: 20px; box-shadow: 0 6px 20px rgba(11,37,69,0.14); }
.page-head-inner { position: relative; padding: 24px 32px; max-width: 560px; }
.page-head h1 { color: #ffffff; font-size: 28px; font-weight: 750; margin: 4px 0 6px 0; }
.page-head p { color: #d6e1ef; font-size: 14.5px; margin: 0; line-height: 1.5; }
/* cards */
[data-testid="stMetric"] { background: #ffffff; border: 1px solid #e3e8ef; border-radius: 12px; padding: 14px 18px; box-shadow: 0 1px 3px rgba(16,24,40,0.06); }
[data-testid="stMetricLabel"] p { font-size: 12.5px; color: #5b6b7f; font-weight: 600; white-space: normal; overflow: visible; }
[data-testid="stMetricLabel"] div { overflow: visible; }
[data-testid="stMetricValue"] { color: #0b2545; font-weight: 700; }
[data-testid="stMetricValue"] > div { font-size: 1.75rem; overflow: visible; }
.card { background: #ffffff; border: 1px solid #e3e8ef; border-radius: 12px; padding: 18px 20px; box-shadow: 0 1px 3px rgba(16,24,40,0.06); height: 100%; }
.card h4 { margin: 0 0 6px 0; color: #0b2545; font-size: 15px; }
.card p { margin: 0; color: #4a5a70; font-size: 13.5px; line-height: 1.5; }
.step { display: inline-block; width: 26px; height: 26px; border-radius: 50%; background: #0b2545; color: #fff; text-align: center; line-height: 26px; font-weight: 700; font-size: 13px; margin-bottom: 8px; }
.section-title { font-size: 18px; font-weight: 700; color: #0b2545; margin: 18px 0 10px 0; }
.notice { background: #fff7ed; border: 1px solid #fcd9b6; border-left: 4px solid #f28c28; border-radius: 10px; padding: 12px 16px; color: #5a3b17; font-size: 14px; line-height: 1.5; margin-bottom: 14px; }
.stButton > button[kind="primary"], .stDownloadButton > button { background: #1b5fd1; border: 1px solid #1b5fd1; color: #ffffff; border-radius: 8px; font-weight: 600; }
.stButton > button[kind="primary"]:hover { background: #164db0; border-color: #164db0; }
[data-testid="stDataFrame"], [data-testid="stDataEditor"] { border-radius: 10px; }
.app-footer { margin-top: 36px; padding: 16px 4px 4px 4px; border-top: 1px solid #e3e8ef; color: #7a8aa0; font-size: 12.5px; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px; }
</style>
""", unsafe_allow_html=True)


def warehouse_svg(seed=7):
    # Original vector illustration of a warehouse aisle: pallet racks, boxes, lights and a forklift
    rnd = random.Random(seed)
    s = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 340" preserveAspectRatio="xMaxYMid slice">',
         '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b2545"/><stop offset="0.55" stop-color="#13315c"/><stop offset="1" stop-color="#1d4e89"/></linearGradient>',
         '<radialGradient id="lamp" cx="0.5" cy="0" r="0.9"><stop offset="0" stop-color="#fff4d6" stop-opacity="0.55"/><stop offset="1" stop-color="#fff4d6" stop-opacity="0"/></radialGradient>',
                  '<linearGradient id="floor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0d2a4d"/><stop offset="1" stop-color="#081a31"/></linearGradient></defs>',
         '<rect width="1400" height="340" fill="url(#bg)"/>']
    for x in range(0, 1400, 70):   # wall panels
        s.append(f'<rect x="{x}" y="0" width="68" height="282" fill="#ffffff" fill-opacity="0.025"/>')
    for x in [700, 960, 1220]:     # ceiling lamps
        s.append(f'<ellipse cx="{x}" cy="60" rx="170" ry="150" fill="url(#lamp)"/><rect x="{x - 40}" y="6" width="80" height="7" rx="3" fill="#fff3cf"/>')
    s.append('<rect x="0" y="282" width="1400" height="58" fill="url(#floor)"/>')
    for x in range(520, 1400, 70):
        s.append(f'<rect x="{x}" y="310" width="38" height="4" fill="#f2c94c" fill-opacity="0.75"/>')
    kraft = ['#c8955c', '#b98049', '#d6a66e', '#a86f3d', '#cf9a5f']
    beams = [118, 186, 254]
    for r0 in range(4):            # four rack bays
        x0 = 560 + r0 * 200
        for ly, top in zip(beams, [52] + beams[:-1]):
            x = x0 + 14
            while x < x0 + 176:
                w = rnd.randint(34, 58); h = rnd.randint(30, min(56, ly - top - 8))
                if x + w > x0 + 178: break
                c = rnd.choice(kraft)
                s.append(f'<rect x="{x}" y="{ly - h}" width="{w}" height="{h}" rx="2" fill="{c}"/>'
                         f'<rect x="{x + w / 2 - 3}" y="{ly - h}" width="6" height="{h}" fill="#e9c99a" fill-opacity="0.65"/>'
                         f'<rect x="{x + 5}" y="{ly - h + 7}" width="{min(16, w - 12)}" height="9" rx="1" fill="#ffffff" fill-opacity="0.85"/>')
                x += w + rnd.randint(4, 10)
            s.append(f'<rect x="{x0 + 6}" y="{ly}" width="182" height="8" fill="#2f6db5"/><rect x="{x0 + 6}" y="{ly + 8}" width="182" height="2" fill="#1b4a80"/>')
        for ux in [x0, x0 + 186]:
            s.append(f'<rect x="{ux}" y="44" width="9" height="240" fill="{ACCENT}"/><rect x="{ux + 2}" y="44" width="2" height="240" fill="#ffb066" fill-opacity="0.6"/>')
    # forklift carrying a pallet
    fx, fy = 1075, 282
    s.append(f'<rect x="{fx + 92}" y="{fy - 150}" width="9" height="150" fill="#2b2f36"/><rect x="{fx + 104}" y="{fy - 150}" width="5" height="150" fill="#3a3f47"/>'
             f'<rect x="{fx + 108}" y="{fy - 70}" width="58" height="6" fill="#4a5058"/><rect x="{fx + 108}" y="{fy - 64}" width="58" height="8" fill="#8b6a43"/>'
             f'<rect x="{fx + 114}" y="{fy - 112}" width="46" height="48" rx="2" fill="#c8955c"/><rect x="{fx + 134}" y="{fy - 112}" width="6" height="48" fill="#e9c99a" fill-opacity="0.65"/>'
             f'<rect x="{fx + 108}" y="{fy - 8}" width="62" height="5" fill="#4a5058"/>'
             f'<path d="M{fx} {fy - 18} L{fx} {fy - 62} L{fx + 30} {fy - 62} L{fx + 40} {fy - 110} L{fx + 88} {fy - 110} L{fx + 92} {fy - 62} L{fx + 92} {fy - 18} Z" fill="#f2b01e"/>'
             f'<path d="M{fx + 44} {fy - 104} L{fx + 84} {fy - 104} L{fx + 86} {fy - 66} L{fx + 36} {fy - 66} Z" fill="#0b2545" fill-opacity="0.55"/>'
             f'<rect x="{fx - 6}" y="{fy - 56}" width="22" height="34" rx="3" fill="#d79a12"/>'
             f'<circle cx="{fx + 22}" cy="{fy - 14}" r="15" fill="#15181d"/><circle cx="{fx + 22}" cy="{fy - 14}" r="6" fill="#6b7280"/>'
             f'<circle cx="{fx + 76}" cy="{fy - 14}" r="15" fill="#15181d"/><circle cx="{fx + 76}" cy="{fy - 14}" r="6" fill="#6b7280"/>')
    s.append('</svg>')
    return ''.join(s)


FADE = 'linear-gradient(90deg, rgba(11,37,69,0.97) 0%, rgba(11,37,69,0.92) 42%, rgba(11,37,69,0.45) 62%, rgba(11,37,69,0.05) 82%)'
FADE_HEAD = 'linear-gradient(90deg, rgba(11,37,69,0.98) 0%, rgba(11,37,69,0.95) 52%, rgba(11,37,69,0.50) 68%, rgba(11,37,69,0.08) 88%)'

@st.cache_data(show_spinner=False)
def hero_background(fade=FADE):
    # A real photo can be used instead: save it as app/assets/warehouse.jpg (or .png) next to app.py
    for ext, mime in [('jpg', 'jpeg'), ('jpeg', 'jpeg'), ('png', 'png'), ('webp', 'webp')]:
        f = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', f'warehouse.{ext}')
        if os.path.exists(f):
            b64 = base64.b64encode(open(f, 'rb').read()).decode()
            return f"{fade}, url('data:image/{mime};base64,{b64}')"
    return f"{fade}, url('data:image/svg+xml;base64,{base64.b64encode(warehouse_svg().encode()).decode()}')"


def page_header(title, subtitle, eyebrow='Warehouse Decision Intelligence'):
    st.markdown(f'<div class="page-head" style="background-image:{hero_background(FADE_HEAD)}"><div class="page-head-inner">'
                f'<div class="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{subtitle}</p></div></div>', unsafe_allow_html=True)


def lines(n, verb_one, verb_many):
    return f"{n} line{'' if n == 1 else 's'} {verb_one if n == 1 else verb_many}"


DISPLAY_TZ, TZ_LABEL = 'Asia/Kolkata', 'IST'   # decisions are stored in UTC and shown in local time


def _when(col):
    t = pd.to_datetime(col, utc=True, errors='coerce').dt.tz_convert(DISPLAY_TZ)
    return t.dt.strftime('%d %b %Y, %H:%M').fillna('')


def _name(col):
    return col.fillna('').astype(str).str.strip().str.title()


def _yes(col):
    return np.where(col.astype(str).str.lower().eq('true'), 'Yes', 'No')


def show_planner_history(path, n=50):
    d = read_log(path, PLANNER_COLS, 'planner decision')
    if not isinstance(d, pd.DataFrame):
        return
    d = d.tail(n).iloc[::-1]
    esc = d['escalated_to_manager'] if 'escalated_to_manager' in d else d.get('manager_signoff', pd.Series(False, index=d.index))
    out = pd.DataFrame({'Recorded on (' + TZ_LABEL + ')': _when(d.recorded_at_utc), 'Planner': _name(d.planner), 'Product': d['product'],
                        'Supplier': d.supplier, 'Risk': d.risk_category_scenario, 'Decision': d.decision,
                        'Recommended units': d.order_units.astype(int), 'Approved units': d.approved_units.astype(int),
                        'Approved value': approved_value_of(d).map(lambda v: f'{v:,.2f}'), 'Escalated': _yes(esc),
                        'In plan': _yes(d['in_plan']) if 'in_plan' in d else 'Yes',
                        'Comment': d.comment.fillna('').astype(str).str.strip().replace('', '-'), 'Status': d.status})
    st.dataframe(out, width='stretch', hide_index=True,
                 column_config={'Comment': st.column_config.TextColumn(width='medium'), 'Status': st.column_config.TextColumn(width='large')})


def show_manager_history(path, n=50):
    d = read_log(path, MANAGER_COLS, 'manager decision')
    if not isinstance(d, pd.DataFrame):
        return
    d = d.tail(n).iloc[::-1]
    out = pd.DataFrame({'Recorded on (' + TZ_LABEL + ')': _when(d.recorded_at_utc), 'Manager': _name(d.manager), 'Purchase order (supplier)': d.supplier,
                        'Lines': d['lines'].astype(int), 'Approved units': d.approved_units.astype(int),
                        'Approved value': d.approved_value.map(lambda v: f'{v:,.2f}'),
                        'Planner(s)': d.planners.fillna('').astype(str).map(lambda x: ', '.join(w.strip().title() for w in x.split(','))),
                        'Decision': d.decision, 'Comment': d.comment.fillna('').astype(str).str.strip().replace('', '-'), 'Status': d.status})
    st.dataframe(out, width='stretch', hide_index=True,
                 column_config={'Comment': st.column_config.TextColumn(width='medium'), 'Status': st.column_config.TextColumn(width='large')})



def read_log(path, required, label):
    """None = no log yet; False = a log that cannot be used (a message is shown); otherwise the table."""
    if not os.path.exists(path):
        return None
    try:
        d = pd.read_csv(path)
    except Exception as e:
        st.error(f'The {label} log ({os.path.basename(path)}) could not be read ({type(e).__name__}). Rename the file to start a new log; the old file is kept.')
        return False
    miss = [c for c in required if c not in d.columns]
    if miss:
        st.error(f'The {label} log ({os.path.basename(path)}) is missing the columns {", ".join(miss)}, so it was not used. '
                 'Rename the file to start a new log; the old file is kept.')
        return False
    return d


def approved_value_of(d):
    if 'approved_value' in d.columns and d['approved_value'].notna().all():
        return d['approved_value'].astype(float)
    per_unit = (d.order_value / d.order_units.where(d.order_units > 0)).fillna(0)
    return d['approved_value'].fillna(per_unit * d.approved_units) if 'approved_value' in d.columns else per_unit * d.approved_units


@contextmanager
def log_lock():
    # one writer at a time, so two people saving together cannot overwrite each other's decisions
    os.makedirs(LOG_DIR, exist_ok=True)
    fh = open(os.path.join(LOG_DIR, '.decisions.lock'), 'w')
    try:
        if fcntl is not None:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX)
            except OSError:
                pass   # some network drives do not support locks
        yield
    finally:
        if fcntl is not None:
            try:
                fcntl.flock(fh, fcntl.LOCK_UN)
            except OSError:
                pass
        fh.close()


def notice(text):
    st.markdown(f'<div class="notice">{text}</div>', unsafe_allow_html=True)


def section(text):
    st.markdown(f'<div class="section-title">{text}</div>', unsafe_allow_html=True)


def styled(chart):
    return (chart.configure(font='Inter', background='transparent').configure_view(stroke=None)
            .configure_axis(labelColor='#5b6b7f', titleColor='#334155', gridColor='#eef2f7', domainColor='#cbd5e1', labelFontSize=12, titleFontSize=12)
            .configure_title(fontSize=15, color='#0b2545', anchor='start', fontWeight=600)
            .configure_legend(labelColor='#334155', titleColor='#334155'))


# ---------------- data ----------------
def _csv(*a):
    p = P(*a)
    return pd.read_csv(p) if os.path.exists(p) else None

@st.cache_data(show_spinner=False)
def load():
    d = {}
    d['risk'] = pd.read_csv(P('data', 'processed', '05_inventory_risk_product.csv'))
    d['fc'] = pd.read_parquet(P('data', 'processed', '05_forecast_next_week_product.parquet'))
    cal = pd.read_csv(P('data', 'processed', 'week_calendar.csv'))
    pw = pd.read_parquet(P('data', 'processed', 'features_product_week.parquet'), columns=['product', 'w', 'gross_units'])
    d['hist'] = pw.merge(cal[['w', 'week_start']], on='w')
    d['res7'] = _csv('outputs', 'metrics', '07_scenario_results.csv')
    d['lines'] = _csv('data', 'processed', '07_order_lines_all_runs.csv')
    d['po'] = _csv('data', 'processed', '07_purchase_orders_all_runs.csv')
    d['curve'] = _csv('outputs', 'tables', '07_budget_sensitivity.csv')
    d['sops'] = _csv('data', 'sop', 'sop_index.csv')
    return d

@st.cache_resource(show_spinner=False)
def optimizer():
    import wdi_optim
    return wdi_optim.OrderOptimizer(ROOT)

@st.cache_resource(show_spinner=False)
def sop_store():
    import wdi_rag
    return wdi_rag.SopStore.load(P('vector_db'))   # keyword search (BM25): fast, no model download


REQUIRED_FILES = [('data', 'processed', '05_inventory_risk_product.csv'), ('data', 'processed', '05_forecast_next_week_product.parquet'),
                  ('data', 'processed', 'week_calendar.csv'), ('data', 'processed', 'features_product_week.parquet')]
_missing = [os.path.join(*f) for f in REQUIRED_FILES if not os.path.exists(P(*f))]
if _missing:
    st.error('The app cannot start because these project files are missing: ' + ', '.join(_missing)
             + f'. Run notebooks 02 to 05 first, and check that the project folder is correct ({ROOT}).')
    st.stop()
D = load()
risk = D['risk']
ASOF = str(risk['as_of_date'].iloc[0])
N_STORES = int(risk['stores_ranged'].max())
N_SUPPLIERS = risk['supplier'].nunique()

st.sidebar.markdown('<div class="brand"><div class="brand-mark">WDI</div><div><div class="brand-name">WDI Planner</div>'
                    '<div class="brand-sub">Warehouse Decision Intelligence</div></div></div>'
                    f'<div class="side-week">Data week ending {ASOF}</div>', unsafe_allow_html=True)
PAGES = ['Overview', 'Inventory Risk', 'Product Insights', 'Scenario Planning', 'Order Review', 'Manager Approval', 'Procedures', 'AI Assistant']
page = st.sidebar.radio('Navigation', PAGES, key='page')
st.sidebar.markdown('<div class="side-note"><b>Decision support only.</b><br>Every purchase order is approved by people. '
                    'The system never places orders with suppliers.</div>', unsafe_allow_html=True)


def footer():
    st.markdown(f'<div class="app-footer"><span>WDI Planner &middot; Warehouse Decision Intelligence</span>'
                f'<span>Data week ending {ASOF} &middot; Recommendations require human approval</span></div>', unsafe_allow_html=True)


# ---------------- pages ----------------
if page == 'Overview':
    cnt = risk.risk_category.value_counts().reindex(RISK_ORDER).fillna(0).astype(int)
    st.markdown(f'<div class="hero" style="background-image:{hero_background()}"><div class="hero-inner">'
                f'<div class="eyebrow">Warehouse Decision Intelligence</div>'
                f'<h1>Plan the right stock,<br>at the right time.</h1>'
                f'<p>Forecast demand, detect stock-out and overstock risk early, and build purchase plans that respect budget, '
                f'capacity and supplier rules. Every order is reviewed and approved by your team.</p>'
                f'<div class="chips"><span class="chip">Week ending {ASOF}</span><span class="chip">{N_STORES} stores</span>'
                f'<span class="chip">{len(risk):,} products</span><span class="chip">{N_SUPPLIERS} suppliers</span></div></div></div>', unsafe_allow_html=True)
    c = st.columns(6)
    c[0].metric('Products monitored', f'{len(risk):,}')
    c[1].metric('Critical risk', f"{cnt['Critical']:,}")
    c[2].metric('High risk', f"{cnt['High']:,}")
    c[3].metric('Excess inventory', f"{cnt['Excess Inventory']:,}")
    c[4].metric('Excess stock value', f'{risk.excess_value_at_cost.sum():,.0f}')
    c[5].metric('Weeks of cover', f'{risk.units_on_hand.sum() / risk.demand_rate.sum():.1f}')
    section('How the platform works')
    steps = [('Forecast', 'Machine learning predicts next week’s demand for every product and category.'),
             ('Assess risk', 'Each product is classified from Critical to Excess using stock, demand and lead time.'),
             ('Optimise', 'Google OR-Tools builds the best purchase plan within budget, capacity and supplier rules.'),
             ('Approve', 'Planners review every line; large purchase orders are escalated to a manager.')]
    for col, (i, (h, t)) in zip(st.columns(4), enumerate(steps, 1)):
        col.markdown(f'<div class="card"><div class="step">{i}</div><h4>{h}</h4><p>{t}</p></div>', unsafe_allow_html=True)
    section('Inventory health this week')
    left, right = st.columns([3, 2])
    df = cnt.rename_axis('risk_category').reset_index(name='products')
    chart = alt.Chart(df).mark_bar(cornerRadiusEnd=4).encode(
        x=alt.X('products:Q', title='Number of products'), y=alt.Y('risk_category:N', title=None, sort=RISK_ORDER, axis=alt.Axis(labelLimit=220)),
        color=alt.Color('risk_category:N', scale=alt.Scale(domain=RISK_ORDER, range=[RISK_COL[k] for k in RISK_ORDER]), legend=None),
        tooltip=[alt.Tooltip('risk_category', title='Risk category'), alt.Tooltip('products', title='Products')]).properties(title='Products by risk category', height=300)
    left.altair_chart(styled(chart), width='stretch')
    left.caption('Critical and High products need action this week; Excess products tie up working capital.')
    sh = risk.groupby('risk_category').agg(units=('units_on_hand', 'sum'), demand=('demand_rate', 'sum'))
    sh = (sh / sh.sum()).reindex(RISK_ORDER).fillna(0)
    right.markdown('**Where the stock sits**')
    right.dataframe(sh.rename(columns={'units': 'Share of stock', 'demand': 'Share of demand'}).rename_axis('Risk category').style.format('{:.0%}'), width='stretch')
    right.caption('Most stock is held in slow-moving products, while products at risk hold very little.')

elif page == 'Inventory Risk':
    page_header('Inventory Risk', 'Every product is classified by risk so planners can focus on the items that need attention this week.')
    f1, f2, f3, f4 = st.columns(4)
    cats = f1.multiselect('Risk category', RISK_ORDER, default=['Critical', 'High'])
    divs = f2.multiselect('Division', sorted(risk.division.unique()))
    sup = f3.selectbox('Supplier', ['All'] + sorted(risk.supplier.unique()))
    txt = f4.text_input('Search product or category')
    t = risk.copy()
    if cats: t = t[t.risk_category.isin(cats)]
    if divs: t = t[t.division.isin(divs)]
    if sup != 'All': t = t[t.supplier == sup]
    if txt: t = t[t['product'].str.contains(txt, case=False) | t.category.str.contains(txt, case=False)]
    t['unknown_share'] = (t.stores_unknown / t.stores_ranged.where(t.stores_ranged > 0)).fillna(0).mul(100).round(0)
    cols = ['product', 'category', 'supplier', 'risk_category', 'reason', 'units_on_hand', 'unknown_share', 'demand_rate', 'weeks_of_cover', 'lead_time_weeks',
            'recommended_order_qty', 'recommendation_status', 'excess_value_at_cost']
    t = t.assign(rank=t.risk_category.map({k: i for i, k in enumerate(RISK_ORDER)})).sort_values(['rank', 'demand_rate'], ascending=[True, False])[cols]
    nice = {'product': 'Product', 'category': 'Category', 'supplier': 'Supplier', 'risk_category': 'Risk', 'reason': 'Reason',
            'units_on_hand': 'Units on hand', 'unknown_share': 'Stores with no stock record (%)', 'demand_rate': 'Weekly demand', 'weeks_of_cover': 'Weeks of cover', 'lead_time_weeks': 'Lead time (weeks)',
            'recommended_order_qty': 'Recommended order', 'recommendation_status': 'Status', 'excess_value_at_cost': 'Excess value'}
    st.caption(f'{len(t):,} products shown, sorted by risk and then by demand. Supplier lead times are simulated. '
               'Units on hand count only stores with a stock record, so a high share of stores with no record means stock may be understated.')
    st.dataframe(t.round(2).rename(columns=nice), width='stretch', height=520, hide_index=True)
    st.download_button('Download table (CSV)', t.to_csv(index=False), 'wdi_inventory_risk.csv', 'text/csv')

elif page == 'Product Insights':
    page_header('Product Insights', 'Sales history, next-week forecast, stock position and the recommended action for a single product.')
    order = risk.assign(rank=risk.risk_category.map({k: i for i, k in enumerate(RISK_ORDER)})).sort_values(['rank', 'demand_rate'], ascending=[True, False])
    pid = st.selectbox('Select a product', order['product'], format_func=lambda p: f"{p}  ({risk.set_index('product').loc[p, 'risk_category']})", key='pid')
    x = risk.set_index('product').loc[pid]
    st.markdown(f"<div class='card'><h4>{pid} &middot; <span style='color:{RISK_COL.get(x.risk_category, NAVY)}'>{x.risk_category}</span></h4>"
                f"<p>{x.category} &middot; {x.supplier} &middot; ABC class {x.abc_train if isinstance(x.abc_train, str) else 'not classified'}</p>"
                f"<p style='margin-top:8px'>{str(x.reason)[:1].upper() + str(x.reason)[1:]}.</p></div>", unsafe_allow_html=True)
    unk = x.stores_unknown / x.stores_ranged if x.stores_ranged > 0 else 0
    if unk > 0.25:
        st.warning(f'Stock is not recorded in {int(x.stores_unknown)} of {int(x.stores_ranged)} stores ({unk:.0%}), so units on hand may be understated '
                   'and the risk may be lower than shown. Check the stock records before ordering (WDI-SOP-01).')
    st.write('')
    c = st.columns(5)
    c[0].metric('Units on hand', f'{x.units_on_hand:,.0f}')
    c[1].metric('Weekly demand', f'{x.demand_rate:.2f}')
    c[2].metric('Weeks of cover', f'{x.weeks_of_cover:.1f}' if np.isfinite(x.weeks_of_cover) else 'No demand')
    c[3].metric('Lead time (simulated)', f'{int(x.lead_time_weeks)} weeks')
    c[4].metric('Recommended order', f'{int(x.recommended_order_qty)}')
    h = D['hist'][D['hist']['product'] == pid].sort_values('w').tail(16).copy()
    h['week_start'] = pd.to_datetime(h.week_start)
    fc = float(D['fc'].set_index('product').loc[pid, 'forecast'])
    nxt = pd.DataFrame({'week_start': [h.week_start.max() + pd.Timedelta(days=7)], 'units': [fc], 'series': ['Forecast (next week)']})
    hh = h.rename(columns={'gross_units': 'units'}).assign(series='Actual sales')[['week_start', 'units', 'series']]
    both = pd.concat([hh, nxt])
    enc = dict(x=alt.X('week_start:T', title='Week starting'), y=alt.Y('units:Q', title='Units sold per week'),
               color=alt.Color('series:N', scale=alt.Scale(domain=['Actual sales', 'Forecast (next week)'], range=[BLUE, ORANGE]), title=None),
               tooltip=[alt.Tooltip('week_start:T', title='Week'), alt.Tooltip('units:Q', format='.2f', title='Units'), alt.Tooltip('series:N', title='Series')])
    line = (alt.Chart(both[both.series == 'Actual sales']).mark_line(point=True, strokeWidth=2).encode(**enc)
            + alt.Chart(both[both.series != 'Actual sales']).mark_point(size=150, filled=True).encode(**enc)
            ).properties(title='Weekly sales (last 16 weeks) and next-week forecast', height=290)
    st.altair_chart(styled(line), width='stretch')
    st.caption('Sales drop to zero when shelves are empty, so a low week can reflect missing stock rather than low demand (WDI-SOP-03).')
    stores = pd.DataFrame({'Stores': [x.stores_in_stock, x.stores_zero + x.stores_inferred_zero, x.stores_negative, x.stores_unknown]},
                          index=['In stock', 'Out of stock (recorded or inferred)', 'Negative stock (record to check)', 'Not recorded'])
    s1, s2 = st.columns(2)
    s1.markdown(f'**Stock position across {int(x.stores_ranged)} stores**'); s1.dataframe(stores, width='stretch')
    if D['lines'] is not None:
        l0 = D['lines'][(D['lines'].run_id == 'S0') & (D['lines']['product'] == pid)]
        s2.markdown('**Optimised purchase plan (normal week)**')
        if len(l0):
            r = l0.iloc[0]
            s2.write(f"{int(r.order_units)} of {int(r.need_units)} required units are included in the plan. {r.decision_reason}. Status: {r.recommendation_status}.")
        else:
            s2.write('No order is required under the current replenishment rules.')
    with st.expander('Relevant procedures'):
        try:
            for hrow in sop_store().search(f'{x.risk_category} action', k=2, method='bm25').itertuples():
                st.markdown(f'**{hrow.sop_id}, {hrow.section}**'); st.write(hrow.text)
        except Exception:
            st.info('Procedure search is not available: run notebook 08 to build the SOP index.')

elif page == 'Scenario Planning':
    page_header('Scenario Planning', 'Test how demand changes, supplier delays and tighter limits affect the optimal purchase plan, solved with Google OR-Tools.')
    if D['res7'] is not None:
        r7 = D['res7'][['run_id', 'scenario', 'capacity', 'opt_units', 'opt_spend', 'optimiser_value', 'rule_units', 'rule_spend', 'rule_value']].copy()
        r7.columns = ['Run', 'Scenario', 'Capacity', 'Optimised units', 'Optimised spend', 'Optimised net value', 'Rule-based units', 'Rule-based spend', 'Rule-based net value']
        r7['Scenario'] = np.where(r7.Capacity.ne('Base') & r7.Scenario.eq('Base'), 'Base, ' + r7.Capacity.str.lower() + ' limits', r7.Scenario)
        section('Optimised plan compared with a rule-based plan')
        st.dataframe(r7.round(0), width='stretch', hide_index=True)
        long = r7.melt(id_vars='Run', value_vars=['Optimised net value', 'Rule-based net value'], var_name='Plan', value_name='value')
        ch = alt.Chart(long).mark_bar(cornerRadiusEnd=3).encode(x=alt.X('Run:N', title='Scenario run', sort=list(r7.Run), axis=alt.Axis(labelAngle=0)), xOffset='Plan:N',
                                                                y=alt.Y('value:Q', title='Expected net value per week'),
                                                                color=alt.Color('Plan:N', scale=alt.Scale(range=[BLUE, ORANGE]), title=None),
                                                                tooltip=['Run', 'Plan', alt.Tooltip('value:Q', format=',.0f', title='Net value')]).properties(title='Expected net value per week by scenario', height=290)
        st.altair_chart(styled(ch), width='stretch')
        st.caption('Higher is better. The optimised plan is never below the rule-based plan, because the rule-based plan is one of the options it considers.')
    section('Run your own scenario')
    opt = optimizer()
    sc = opt.scen.set_index('scenario_id')['name'].to_dict()
    a, b, c = st.columns(3)
    sid = a.selectbox('Scenario', list(sc), format_func=lambda s: f'{s}: {sc[s]}')
    cap = b.selectbox('Warehouse capacity', ['(scenario default)', 'Base', 'Tight', 'Severe'])
    bud = c.number_input('Weekly budget (0 uses the scenario default)', min_value=0, value=0, step=2500)
    if st.button('Run optimisation', type='primary'):
        with st.spinner('Solving with Google OR-Tools...'):
            out = opt.run(sid, capacity=None if cap.startswith('(') else cap, budget=None if bud == 0 else float(bud))
        st.session_state['whatif'] = out
    out = st.session_state.get('whatif')
    if out:
        m = st.columns(5)
        m[0].metric('Solver status', out['status']); m[1].metric('Units ordered', f"{out['order_units']:,}")
        m[2].metric('Order value', f"{out['order_value']:,.0f}"); m[3].metric('Expected net value', f"{out['expected_net_value']:,.0f}")
        m[4].metric('Rule-based net value', f"{out['rule_expected_net_value']:,.0f}")
        st.write('Share of requirement covered: ' + ', '.join(f'{k} {v:.0%}' for k, v in out['share_of_need_ordered'].items() if v is not None))
        po = pd.DataFrame(out['purchase_orders'])
        if len(po):
            st.dataframe(po.round(0), width='stretch', hide_index=True)
        st.caption(out['note'] + ' Every order is ' + out['status_of_every_order'] + '.')
    if D['curve'] is not None:
        cv = D['curve'].melt(id_vars='budget', value_vars=['optimiser_value', 'rule_value'], var_name='plan', value_name='value')
        cv['plan'] = cv.plan.map({'optimiser_value': 'Optimised plan', 'rule_value': 'Rule-based plan'})
        lc = alt.Chart(cv).mark_line(point=True, strokeWidth=2).encode(x=alt.X('budget:Q', title='Weekly purchase budget'), y=alt.Y('value:Q', title='Expected net value per week'),
                                                                       color=alt.Color('plan:N', scale=alt.Scale(range=[BLUE, ORANGE]), title=None),
                                                                       tooltip=[alt.Tooltip('budget:Q', format=',.0f', title='Budget'), alt.Tooltip('value:Q', format=',.0f', title='Net value'), alt.Tooltip('plan:N', title='Plan')]
                                                                       ).properties(title='Budget sensitivity (normal demand)', height=270)
        st.altair_chart(styled(lc), width='stretch')

elif page == 'Order Review':
    page_header('Order Review', 'Review each recommended order line, record your decision and escalate purchase orders that need manager approval.', eyebrow='Step 1 of 2: Planner review')
    notice('<b>Tick Select</b> on the lines you want to decide; only selected lines are recorded, and the rest stay pending. '
           'The decision is <b>Approve</b> unless you change it in the Decision column to <b>Change</b> (a different quantity), <b>Reject</b> (return for revision) '
           'or <b>Deny</b> (no order this week); these three need a comment. Tick <b>Escalate to manager</b> to send an approved line for final approval '
           f'(ticking it also selects the line). Purchase orders above {APPROVAL_LIMIT:,.0f} are marked <i>Review advised</i>. '
           'Every changed quantity is checked again against the case pack, the 13-week cover limit, the approval limit and the weekly budget. '
           'Recording a decision does not place an order; approved orders are placed by your team in the purchasing system (WDI-SOP-07).')
    if D['lines'] is None or D['po'] is None:
        st.error('The optimised purchase plan is missing. Run notebook 07 first.')
    else:
        s0 = D['lines'][D['lines'].run_id == 'S0'].copy()
        po = D['po'][D['po'].run_id == 'S0'].set_index('supplier')
        info = s0.set_index('product')[['unit_cost', 'max_allowed_units', 'case_pack_units', 'order_value', 'order_units', 'supplier']]
        q = s0[s0.order_units > 0].copy()
        q['advised'] = q.supplier.map(po['manager_signoff_required']).fillna(False).astype(bool)
        q = q.sort_values(['advised', 'order_value'], ascending=False)
        sk = s0[(s0.order_units == 0) & (s0.need_units > 0)].copy()
        sk['rank'] = sk.risk_category_scenario.map({k: i for i, k in enumerate(RISK_ORDER)})
        sk = sk.sort_values(['rank', 'need_units'], ascending=[True, False])
        k = st.columns(4)
        k[0].metric('Recommended order lines', f'{len(q):,}'); k[1].metric('Units', f'{q.order_units.sum():,}')
        k[2].metric('Order value', f'{q.order_value.sum():,.0f}'); k[3].metric(f'Purchase orders above {APPROVAL_LIMIT:,.0f}', f'{int(po.manager_signoff_required.sum())}')
        if 'flash_planner' in st.session_state:
            st.success(st.session_state.pop('flash_planner'))
        planner = st.text_input('Planner name (required to record decisions)', key='planner')
        section('Recommended purchase order lines')
        st.caption('Order lines recommended by the optimisation engine for this week, within the purchase budget, warehouse receiving capacity and supplier terms.')
        ed = q[['product', 'supplier', 'risk_category_scenario', 'order_units', 'case_pack_units', 'order_value']].copy()
        ed['order_value'] = ed.order_value.round(2)
        ed['manager_review_advised'] = np.where(q.advised, 'Yes', 'No')
        ed.insert(0, 'decision', 'Approve'); ed.insert(0, 'select', False); ed['escalate'] = False; ed['approved_units'] = ed.order_units; ed['comment'] = ''
        edited = st.data_editor(ed, hide_index=True, width='stretch', height=400, key='queue',
                                column_order=['select', 'decision', 'product', 'supplier', 'risk_category_scenario', 'order_units', 'order_value', 'manager_review_advised',
                                              'escalate', 'comment', 'approved_units', 'case_pack_units'],
                                column_config={'select': st.column_config.CheckboxColumn('Select', width=78, help='Tick the lines you want to record a decision for.'),
                                               'decision': st.column_config.SelectboxColumn('Decision', options=['Approve', 'Change', 'Reject', 'Deny'], required=True, width=100,
                                                                                            help='Click the cell to choose Approve, Change, Reject or Deny.'),
                                               'product': st.column_config.TextColumn('Product', width=112),
                                               'supplier': st.column_config.TextColumn('Supplier', width=100),
                                               'risk_category_scenario': st.column_config.TextColumn('Risk', width=72),
                                               'order_units': st.column_config.NumberColumn('Units', width=58),
                                               'case_pack_units': st.column_config.NumberColumn('Case pack', width=80),
                                               'order_value': st.column_config.NumberColumn('Line value', format='%.2f', width=88),
                                               'manager_review_advised': st.column_config.TextColumn('Review advised', width=112,
                                                                                                     help=f'Yes when the supplier purchase order is above {APPROVAL_LIMIT:,.0f} (simulated policy value).'),
                                               'escalate': st.column_config.CheckboxColumn('Escalate to manager', width=155,
                                                                                           help='Tick to send this approved line to the Manager Approval page for the final decision.'),
                                               'approved_units': st.column_config.NumberColumn('Approved units', min_value=0, step=1, width=110),
                                               'comment': st.column_config.TextColumn('Comment', width=240,
                                                                                      help='Required for Change, Reject and Deny, and when an advised line is approved without escalation.')},
                                disabled=['product', 'supplier', 'risk_category_scenario', 'order_units', 'case_pack_units', 'order_value', 'manager_review_advised'])
        section('Exceptions requiring planner review')
        st.caption(f'{len(sk):,} products have a replenishment need but were excluded from the recommended plan, for the reason shown '
                   '(for example, a selling price at or below unit cost, or a quantity that would exceed 13 weeks of cover). '
                   'To order one anyway, approve a quantity and record the justification; otherwise, deny it with a comment.')
        e2 = sk[['product', 'supplier', 'risk_category_scenario', 'need_units', 'max_allowed_units', 'case_pack_units', 'decision_reason']].copy()
        e2['decision_reason'] = e2.decision_reason.astype(str).str.replace(r'^Not ordered:\s*', '', regex=True).str.replace(r'^\w', lambda m: m.group(0).upper(), regex=True)
        pk = e2.case_pack_units.clip(lower=1)
        e2['approved_units'] = np.minimum(np.ceil(e2.need_units / pk) * pk, np.floor(e2.max_allowed_units / pk) * pk).clip(lower=0).astype(int)
        e2.insert(0, 'decision', 'Approve'); e2.insert(0, 'select', False); e2['escalate'] = False; e2['comment'] = ''
        edited2 = st.data_editor(e2, hide_index=True, width='stretch', height=300, key='skipped',
                                 column_order=['select', 'decision', 'product', 'supplier', 'risk_category_scenario', 'need_units', 'max_allowed_units', 'decision_reason',
                                               'approved_units', 'escalate', 'comment', 'case_pack_units'],
                                 column_config={'select': st.column_config.CheckboxColumn('Select', width=78),
                                                'decision': st.column_config.SelectboxColumn('Decision', options=['Approve', 'Deny'], required=True, width=100),
                                                'product': st.column_config.TextColumn('Product', width=112),
                                                'supplier': st.column_config.TextColumn('Supplier', width=100),
                                                'risk_category_scenario': st.column_config.TextColumn('Risk', width=72),
                                                'need_units': st.column_config.NumberColumn('Need', width=60),
                                                'max_allowed_units': st.column_config.NumberColumn('Max within 13 weeks', width=130,
                                                                                                   help='The most that can be ordered without pushing cover above 13 weeks.'),
                                                'decision_reason': st.column_config.TextColumn('Reason for exclusion', width=330),
                                                'approved_units': st.column_config.NumberColumn('Approved units', min_value=0, step=1, width=110),
                                                'escalate': st.column_config.CheckboxColumn('Escalate to manager', width=155),
                                                'case_pack_units': st.column_config.NumberColumn('Case pack', width=80),
                                                'comment': st.column_config.TextColumn('Comment (always required here)', width=240)},
                                 disabled=['product', 'supplier', 'risk_category_scenario', 'need_units', 'max_allowed_units', 'case_pack_units', 'decision_reason'])
        pick1 = edited.select.astype(bool) | edited.escalate.astype(bool) | (edited.decision != 'Approve')
        pick2 = edited2.select.astype(bool) | edited2.escalate.astype(bool) | (edited2.decision != 'Approve')
        if pick1.any() or pick2.any():
            both = pd.concat([edited[pick1], edited2[pick2]])
            vc = both.decision.value_counts()
            st.caption(f"Selected: {lines(len(both), '', '').strip()} ({', '.join(f'{v} {k}' for k, v in vc.items())}); "
                       f"{int((both.escalate.astype(bool) & both.decision.isin(['Approve', 'Change'])).sum())} to be escalated to the manager.")
        if st.button('Record decisions', type='primary'):
            a = edited[pick1].drop(columns=['manager_review_advised']).assign(in_plan=True)
            b = edited2[pick2].drop(columns=['need_units', 'max_allowed_units', 'decision_reason']).assign(in_plan=False, order_units=0, order_value=0.0)
            dec = pd.concat([a, b], ignore_index=True)
            dec['unit_cost'] = dec['product'].map(info.unit_cost)
            dec['max_allowed_units'] = dec['product'].map(info.max_allowed_units)
            dec['approved_units'] = np.where(dec.decision.isin(['Reject', 'Deny']), 0,
                                             np.where((dec.decision == 'Approve') & dec.in_plan, dec.order_units, dec.approved_units)).astype(int)
            dec['approved_value'] = (dec.approved_units * dec.unit_cost).round(2)
            approving = dec.decision.isin(['Approve', 'Change'])
            dec['escalate'] = dec.escalate.astype(bool) & approving
            # purchase-order value after this batch's changes, per supplier
            delta = (dec.approved_value - np.where(dec.in_plan, dec.order_value, 0.0)).groupby(dec.supplier).sum()
            po_after = po['value'].reindex(delta.index).fillna(0) + delta
            dec['po_value_after'] = dec.supplier.map(po_after).round(2)
            dec['manager_review_advised'] = dec.po_value_after > APPROVAL_LIMIT
            problems = []
            if not planner.strip():
                problems.append('Please enter the planner name.')
            nocom = dec.comment.fillna('').str.strip() == ''
            bad = dec[dec.decision.isin(['Change', 'Reject', 'Deny']) & nocom]
            if len(bad):
                problems.append(lines(len(bad), 'marked Change, Reject or Deny has no comment.', 'marked Change, Reject or Deny have no comment.'))
            off = dec[~dec.in_plan & approving & nocom]
            if len(off):
                problems.append(lines(len(off), 'excluded from the recommended plan is approved without a comment; record the justification for ordering it.',
                                      'excluded from the recommended plan are approved without a comment; record the justification for ordering them.'))
            skip = dec[approving & dec.manager_review_advised & ~dec.escalate & nocom]
            if len(skip):
                problems.append(lines(len(skip), 'is on a purchase order above the approval limit', 'are on purchase orders above the approval limit')
                                + f' ({APPROVAL_LIMIT:,.0f}) but approved without escalation and without a comment. Tick Escalate to manager, or explain the decision in the comment.')
            first = dec.comment.fillna('').str.strip().str.split().str[0].fillna('').str.strip('.,;:!').str.capitalize()
            for r in dec[first.isin(['Approve', 'Change', 'Reject', 'Deny']) & (first != dec.decision)].itertuples():
                problems.append(f"{r.product}: the comment says {r.comment.split()[0].strip('.,;:!')} but the decision is {r.decision}; choose the decision in the Decision column.")
            zero = dec[approving & (dec.approved_units <= 0)]
            if len(zero):
                problems.append(lines(len(zero), 'is approved with 0 units; choose Deny instead, or enter a quantity.', 'are approved with 0 units; choose Deny instead, or enter a quantity.'))
            badpack = dec[approving & (dec.approved_units > 0) & ((dec.approved_units % dec.case_pack_units.clip(lower=1)) != 0)]
            if len(badpack):
                problems.append(lines(len(badpack), 'has a quantity that is not a whole number of case packs.', 'have quantities that are not whole numbers of case packs.'))
            for r in dec[approving & (dec.approved_units > dec.max_allowed_units)].itertuples():
                problems.append(f'{r.product}: {r.approved_units} units would push stock cover above 13 weeks; the most allowed is {int(r.max_allowed_units)}.')
            prior = read_log(DECISIONS_LOG, PLANNER_COLS, 'planner decision')
            if prior is False:
                problems.append('The existing planner log could not be read (see the message above), so nothing was saved.')
            else:
                week_before = 0.0
                if prior is not None and len(prior):
                    pw = prior[prior.get('data_week', pd.Series(ASOF, index=prior.index)).astype(str) == ASOF]
                    pw = pw[~pw['product'].isin(dec['product'])].groupby('product').tail(1)
                    pw = pw[pw.decision.isin(['Approve', 'Change'])]
                    week_before = float(approved_value_of(pw).sum())
                week_after = week_before + float(dec.loc[approving, 'approved_value'].sum())
                if week_after > WEEKLY_BUDGET:
                    problems.append(f'Approved orders this week would total {week_after:,.0f}, above the weekly purchase budget of {WEEKLY_BUDGET:,.0f} (simulated). Reduce quantities or deny some lines.')
            if problems:
                st.error(' '.join(problems))
            elif dec.empty:
                st.info('No lines selected. Tick Select on the lines you want to record; the other lines stay pending.')
            else:
                dec['escalated_to_manager'] = dec.escalate
                dec['status'] = np.select([dec.decision == 'Reject', dec.decision == 'Deny', dec.escalated_to_manager],
                                          ['Rejected by planner; returned for revision', 'Denied by planner; no order this week',
                                           'Approved by planner; awaiting manager approval'], 'Approved by planner; to be placed by a person')
                dec['planner'] = planner.strip(); dec['recorded_at_utc'] = datetime.now(timezone.utc).isoformat(timespec='milliseconds'); dec['data_week'] = ASOF
                dec = dec.drop(columns=['escalate', 'select'])
                n_new, n_esc = len(dec), int(dec.escalated_to_manager.sum())
                with log_lock():
                    old = read_log(DECISIONS_LOG, PLANNER_COLS, 'planner decision')
                    out = pd.concat([old, dec], ignore_index=True) if isinstance(old, pd.DataFrame) else dec
                    out.to_csv(DECISIONS_LOG, index=False)
                st.session_state['flash_planner'] = (f"{n_new} decision{'' if n_new == 1 else 's'} recorded for {planner.strip().title()}. No order has been sent to any supplier."
                                                     + (' ' + lines(n_esc, 'has been escalated to the Manager Approval page.', 'have been escalated to the Manager Approval page.') if n_esc else ''))
                for key in ['queue', 'skipped']:   # clear the ticks so the next planner starts from a clean table
                    st.session_state.pop(key, None)
                st.rerun()
        if os.path.exists(DECISIONS_LOG):
            with st.expander('Planner decision history (latest first)'):
                show_planner_history(DECISIONS_LOG)
        if os.path.exists(MANAGER_LOG):
            with st.expander('Manager decisions and comments (latest first)'):
                show_manager_history(MANAGER_LOG)

elif page == 'Manager Approval':
    page_header('Manager Approval', 'Final approval of escalated purchase orders by a manager who is independent of the reviewing planner.', eyebrow='Step 2 of 2: Final approval')
    notice('Purchase orders escalated by a planner require a final decision from a manager. The manager must be a <b>different person</b> from the planner (WDI-SOP-07). '
           'Choose <b>Approve</b>, <b>Reject</b> (return to the planner for revision) or <b>Deny</b> (no order this week); a comment is required for Reject and Deny. '
           'Recording a decision does not place an order.')
    if not os.path.exists(DECISIONS_LOG):
        st.info('No planner decisions have been recorded yet. Review and escalate lines on the Order Review page first.')
    else:
        dl = read_log(DECISIONS_LOG, PLANNER_COLS, 'planner decision')
        if not isinstance(dl, pd.DataFrame):
            st.stop()
        if 'data_week' in dl.columns:
            dl = dl[dl.data_week.astype(str) == ASOF]   # only this week's decisions reach the manager
        esc_col = 'escalated_to_manager' if 'escalated_to_manager' in dl.columns else 'manager_signoff'
        if esc_col not in dl.columns:
            dl[esc_col] = False
        latest = dl.groupby('product').tail(1)
        appr = latest[latest.decision.isin(['Approve', 'Change']) & (latest.approved_units > 0) & latest[esc_col].astype(str).str.lower().eq('true')].copy()
        if appr.empty:
            st.info('No escalated purchase orders are waiting for approval. Lines appear here after a planner approves them and ticks Escalate to manager.')
        else:
            appr['approved_value'] = approved_value_of(appr)
            pos = (appr.groupby('supplier').agg(lines=('product', 'size'), approved_units=('approved_units', 'sum'), approved_value=('approved_value', 'sum'),
                                                planners=('planner', lambda x: ', '.join(sorted(set(map(str, x))))), last_planner_time=('recorded_at_utc', 'max'))
                      .reset_index())
            ms = read_log(MANAGER_LOG, MANAGER_COLS, 'manager decision')
            if ms is False:
                st.stop()
            if ms is None:
                ms = pd.DataFrame(columns=MANAGER_COLS)
            last = ms.groupby('supplier').tail(1).set_index('supplier')
            def status(r):
                if r.supplier in last.index and str(last.loc[r.supplier, 'recorded_at_utc']) >= str(r.last_planner_time):
                    return last.loc[r.supplier, 'status']
                return 'Awaiting manager approval'
            pos['status'] = pos.apply(status, axis=1)
            waiting = pos[pos.status == 'Awaiting manager approval']
            if 'flash_manager' in st.session_state:
                st.success(st.session_state.pop('flash_manager'))
            k = st.columns(3)
            k[0].metric('Escalated purchase orders', f'{len(pos)}'); k[1].metric('Awaiting decision', f'{len(waiting)}')
            k[2].metric('Value awaiting decision', f'{waiting.approved_value.sum():,.0f}')
            show = pos.drop(columns='last_planner_time').round({'approved_value': 2})
            show.columns = ['Purchase order (supplier)', 'Lines', 'Approved units', 'Approved value', 'Planner(s)', 'Status']
            show['Planner(s)'] = show['Planner(s)'].map(lambda x: ', '.join(w.strip().title() for w in str(x).split(',')))
            show['Approved value'] = show['Approved value'].map(lambda v: f'{v:,.2f}')
            st.dataframe(show, width='stretch', hide_index=True)
            if len(waiting):
                section('Record the final decision')
                manager = st.text_input('Manager name (required; must be different from the planner)', key='manager')
                sup = st.selectbox('Purchase order (supplier)', waiting.supplier, key='mgr_po')
                act = st.radio('Decision', ['Approve', 'Reject', 'Deny'], horizontal=True, key='mgr_act',
                               help='Approve: the order can be placed by your team. Reject: returned to the planner for revision. Deny: no order this week.')
                comment = st.text_area('Comment (required for Reject and Deny)', key='mgr_comment', height=80)
                if st.button('Record manager decision', type='primary'):
                    row = waiting.set_index('supplier').loc[sup]
                    planners = {x.strip().lower() for x in str(row.planners).split(',')}
                    problems = []
                    if not manager.strip():
                        problems.append('Please enter the manager name.')
                    elif manager.strip().lower() in planners:
                        problems.append('The manager must be a different person from the planner who approved this purchase order.')
                    if act in ('Reject', 'Deny') and not comment.strip():
                        problems.append(f'Please add a comment explaining why you chose {act}.')
                    if problems:
                        st.error(' '.join(problems))
                    else:
                        rec = pd.DataFrame([{'supplier': sup, 'lines': int(row.lines), 'approved_units': int(row.approved_units), 'approved_value': round(float(row.approved_value), 2),
                                             'planners': row.planners, 'manager': manager.strip(), 'decision': act, 'comment': comment.strip(),
                                             'status': {'Approve': 'Approved by planner and manager; to be placed by a person',
                                                        'Reject': 'Rejected by manager; returned to planner for revision',
                                                        'Deny': 'Denied by manager; no order this week'}[act],
                                             'recorded_at_utc': datetime.now(timezone.utc).isoformat(timespec='milliseconds'), 'data_week': ASOF}])
                        with log_lock():
                            rec.to_csv(MANAGER_LOG, mode='a', header=not os.path.exists(MANAGER_LOG), index=False)
                        st.session_state['flash_manager'] = f'Decision recorded: {act} for {sup} by {manager.strip().title()}. No order has been sent to any supplier.'
                        st.session_state.pop('mgr_comment', None)   # a fresh comment box for the next purchase order
                        st.rerun()
            if os.path.exists(MANAGER_LOG):
                with st.expander('Manager decision history (latest first)', expanded=True):
                    show_manager_history(MANAGER_LOG)

elif page == 'Procedures':
    page_header('Policies and Procedures', 'Search and read the standard operating procedures that govern inventory and purchasing decisions.')
    if D['sops'] is None:
        st.error('Run notebook 08 first.')
    else:
        qtext = st.text_input('Search the procedures', placeholder='For example: what to do with negative stock')
        if qtext:
            try:
                for hrow in sop_store().search(qtext, k=5, method='bm25').itertuples():
                    st.markdown(f'**{hrow.sop_id}, {hrow.section}**'); st.write(hrow.text); st.divider()
            except Exception:
                st.info('Procedure search is not available: run notebook 08 to build the SOP index.')
        sel = st.selectbox('Read a procedure', D['sops'].sop_id, format_func=lambda s: f"{s}: {D['sops'].set_index('sop_id').loc[s, 'title']}")
        f = D['sops'].set_index('sop_id').loc[sel, 'file']
        with st.container(border=True):
            st.markdown(open(P('data', 'sop', f)).read())

elif page == 'AI Assistant':
    page_header('AI Planning Assistant', 'Ask questions in plain English. Answers come from live project data with sources; the assistant cannot approve or place orders.')
    key = os.environ.get('GEMINI_API_KEY')
    if not key:
        st.info('The AI Assistant is not connected because the app was started without a Gemini API key. To enable it in Colab: '
                '(1) click the key icon (Secrets) in the left panel of the notebook, (2) turn on Notebook access for GEMINI_API_KEY, '
                '(3) run notebook 10 again (first cell on its own, then Run all) and open the new link. All other pages work without the key.')
    else:
        import wdi_agent as ag, wdi_rag
        @st.cache_resource(show_spinner=False)
        def make_agent():
            from google import genai
            cfgp = P('models', '09_agent_config.json')
            model = (json.load(open(cfgp)).get('model') if os.path.exists(cfgp) else None) or 'gemini-3.1-flash-lite'
            tools = ag.WdiTools(ROOT, sop_store(), optimizer()); tools.search_method = 'bm25'
            return ag.WdiAgent(tools, genai.Client(api_key=key), model, P('outputs', 'logs', '10_app_agent_log.jsonl'), pause_s=1.0)
        agent = make_agent()
        st.caption(f'Model: {agent.model}. Every tool call is logged.')
        hist = st.session_state.setdefault('chat', [])
        for m in hist:
            with st.chat_message(m['role']):
                st.markdown(m['text'])
                if m.get('tools'):
                    with st.expander('Data sources used'):
                        st.json(m['tools'])
        q = st.chat_input('Ask about a product, a risk category, a scenario or a procedure')
        if q:
            hist.append({'role': 'user', 'text': q})
            with st.spinner('Analysing project data...'):
                try:
                    a = agent.ask(q)
                    hist.append({'role': 'assistant', 'text': a['answer'], 'tools': a['tool_calls']})
                except wdi_rag.DailyQuotaError:
                    hist.append({'role': 'assistant', 'text': 'The daily Gemini free-tier quota has been reached. Please try again after it resets.'})
                except Exception as e:
                    why = ('Gemini rejected the request; check that the API key is valid and has quota left.' if 'Client' in type(e).__name__
                           else 'Gemini could not be reached; check the internet connection and try again.' if any(w in type(e).__name__ for w in ['Connect', 'Timeout', 'Network'])
                           else f'An unexpected error occurred ({type(e).__name__}).')
                    hist.append({'role': 'assistant', 'text': 'Sorry, the assistant could not answer. ' + why})
            st.rerun()

footer()
