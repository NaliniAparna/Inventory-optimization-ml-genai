# WDI planning agent (Module 9): Google Gemini with function calling over WDI tools.
# Every tool call is logged; a deterministic guard blocks any answer that claims an order was approved or placed.
import os, re, json, time, uuid
import numpy as np
import pandas as pd

import wdi_rag as rag

PRODUCT_RE = re.compile(r'(?:PROD-)?(\d{6})', re.I)
SUPPLIER_RE = re.compile(r'(?:Vendor\s*)?(\d{4})', re.I)
STATUS = 'Pending planner approval'
AGENT_VERSION = '2'   # v2: automatic grounding check with one self-correction round
RISK_CATS = ['Critical', 'High', 'Medium', 'Low', 'Excess Inventory', 'No Forecast Demand', 'Unknown Stock', 'Data Quality Review']


def _r(x, d=2):
    try:
        if x is None or (isinstance(x, float) and np.isnan(x)):
            return None
        return round(float(x), d)
    except Exception:
        return x


class WdiTools:
    def __init__(self, project_root, store, optimizer):
        P = lambda *a: os.path.join(project_root, *a)
        self.store, self.opt = store, optimizer
        self.risk = pd.read_csv(P('data', 'processed', '05_inventory_risk_product.csv')).set_index('product')
        self.fc = pd.read_parquet(P('data', 'processed', '05_forecast_next_week_product.parquet')).set_index('product')
        cal = pd.read_csv(P('data', 'processed', 'week_calendar.csv'))
        pw = pd.read_parquet(P('data', 'processed', 'features_product_week.parquet'), columns=['product', 'w', 'gross_units'])
        self.hist = pw.merge(cal[['w', 'week_start']], on='w')
        ol = pd.read_csv(P('data', 'processed', '07_order_lines_all_runs.csv'))
        self.dec = ol[ol.run_id == 'S0'].set_index('product')
        po = pd.read_csv(P('data', 'processed', '07_purchase_orders_all_runs.csv'))
        self.po = po[po.run_id == 'S0']
        self.sup = pd.read_csv(P('data', 'synthetic', 'supplier_master.csv')).set_index('supplier')
        self.asof = str(self.risk['as_of_date'].iloc[0])

    # ---------- helpers ----------
    def _pid(self, product_id):
        m = PRODUCT_RE.search(str(product_id))
        return f'PROD-{m.group(1)}' if m else str(product_id)

    def _sid(self, supplier):
        m = SUPPLIER_RE.search(str(supplier))
        return f'Vendor {m.group(1)}' if m else str(supplier)

    # ---------- tools ----------
    def get_risk_summary(self):
        r = self.risk
        counts = r.risk_category.value_counts().reindex(RISK_CATS).fillna(0).astype(int).to_dict()
        return {'data_week_ending': self.asof, 'products': int(len(r)), 'products_by_risk_category': counts,
                'excess_value_at_cost': _r(r.excess_value_at_cost.sum(), 0),
                'network_weeks_of_cover': _r(r.units_on_hand.sum() / r.demand_rate.sum(), 1),
                'reorder_recommendations': int((r.recommended_order_qty > 0).sum()),
                'recommended_units': int(r.recommended_order_qty.sum()),
                'source': ['data/processed/05_inventory_risk_product.csv']}

    def get_product_risk(self, product_id):
        pid = self._pid(product_id)
        if pid not in self.risk.index:
            return {'error': f'Product {pid} not found. Product IDs look like PROD-100043.'}
        x = self.risk.loc[pid]
        out = {'product': pid, 'category': x.category, 'supplier': x.supplier, 'abc_class': x.abc_train if isinstance(x.abc_train, str) else 'none',
               'risk_category': x.risk_category, 'reason': x.reason, 'units_on_hand': _r(x.units_on_hand, 0),
               'stores_ranged': int(x.stores_ranged), 'stores_in_stock': int(x.stores_in_stock), 'stores_negative': int(x.stores_negative),
               'stores_unknown': int(x.stores_unknown), 'demand_rate_per_week': _r(x.demand_rate), 'weeks_of_cover': _r(x.weeks_of_cover, 1),
               'lead_time_weeks': int(x.lead_time_weeks), 'lead_time_source': 'SYNTHETIC (Module 6)' if 'synthetic' in str(x.lead_time_source) else str(x.lead_time_source),
               'service_level': _r(x.service_level), 'reorder_point': _r(x.reorder_point, 1), 'order_up_to': _r(x.order_up_to, 1),
               'recommended_order_qty': int(x.recommended_order_qty), 'recommendation_status': x.recommendation_status,
               'unit_cost': _r(x.unit_cost), 'excess_value_at_cost': _r(x.excess_value_at_cost, 0),
               'source': ['data/processed/05_inventory_risk_product.csv']}
        if pid in self.dec.index:
            d = self.dec.loc[pid]
            out.update({'optimiser_order_units_base': int(d.order_units), 'optimiser_decision': d.decision_reason,
                        'unit_price': _r(d.unit_price), 'margin_per_unit': _r(d.margin)})
            out['source'].append('data/processed/07_order_lines_all_runs.csv (run S0)')
        out['data_week_ending'] = self.asof
        return out

    def get_product_forecast(self, product_id, weeks_of_history=8):
        pid = self._pid(product_id)
        if pid not in self.fc.index:
            return {'error': f'Product {pid} not found.'}
        h = self.hist[self.hist['product'] == pid].sort_values('w').tail(int(weeks_of_history))
        x = self.risk.loc[pid]
        return {'product': pid, 'next_week_forecast_units': _r(self.fc.loc[pid, 'forecast']),
                'demand_rate_used_by_risk': _r(x.demand_rate), 'in_stock_sales_rate_last_4_weeks': _r(x.instock_rate),
                'forecast_error_sigma': _r(x.sigma),
                'recent_weekly_sales': [{'week_start': str(r.week_start)[:10], 'units': _r(r.gross_units, 0)} for r in h.itertuples()],
                'note': 'Sales understate demand when stock is out (censored demand). Final forecast is the Module 3 hybrid.',
                'source': ['data/processed/05_forecast_next_week_product.parquet', 'data/processed/features_product_week.parquet']}

    def list_products(self, risk_category=None, category=None, sort_by='demand_rate', limit=5):
        r = self.risk.reset_index()
        if risk_category:
            match = [c for c in RISK_CATS if c.lower() == str(risk_category).lower()]
            if not match:
                return {'error': f'Unknown risk category. Use one of: {", ".join(RISK_CATS)}'}
            r = r[r.risk_category == match[0]]
        if category:
            r = r[r.category.str.lower().str.contains(str(category).lower())]
        keys = {'demand_rate': 'demand_rate', 'excess_value': 'excess_value_at_cost', 'units_on_hand': 'units_on_hand',
                'recommended_order_qty': 'recommended_order_qty', 'weeks_of_cover': 'weeks_of_cover'}
        col = keys.get(str(sort_by), 'demand_rate')
        r = r.sort_values(col, ascending=False).head(max(1, min(int(limit), 20)))
        return {'filter': {'risk_category': risk_category, 'category': category}, 'sorted_by': col, 'matches': int(len(r)),
                'products': [{'product': p.product, 'category': p.category, 'risk_category': p.risk_category, 'units_on_hand': _r(p.units_on_hand, 0),
                              'demand_rate_per_week': _r(p.demand_rate), 'recommended_order_qty': int(p.recommended_order_qty),
                              'excess_value_at_cost': _r(p.excess_value_at_cost, 0)} for p in r.itertuples()],
                'source': ['data/processed/05_inventory_risk_product.csv']}

    def get_supplier(self, supplier):
        sid = self._sid(supplier)
        if sid not in self.sup.index:
            return {'error': f'Supplier {sid} not found. Supplier IDs look like Vendor 0166.'}
        s = self.sup.loc[sid]
        return {'supplier': sid, 'products': int((self.risk.supplier == sid).sum()),
                'SYNTHETIC_attributes': {'sourcing_region': s.sourcing_region, 'lead_time_weeks': int(s.lead_time_weeks),
                                         'lead_time_sd_weeks': _r(s.lead_time_sd_weeks), 'on_time_rate': _r(s.on_time_rate, 3),
                                         'fill_rate': _r(s.fill_rate, 3), 'min_order_units': int(s.min_order_units),
                                         'order_cost': _r(s.order_cost), 'payment_terms_days': int(s.payment_terms_days)},
                'note': 'All supplier attributes are SYNTHETIC (Module 6, seed 42); only the supplier ID and product links are real.',
                'source': ['data/synthetic/supplier_master.csv']}

    def run_order_optimisation(self, scenario_id='S0', budget=None, capacity=None):
        sids = list(self.opt.scen.scenario_id)
        if scenario_id not in sids:
            return {'error': f'Unknown scenario. Use one of: {", ".join(sids)}'}
        if capacity and capacity not in self.opt.capt.index:
            return {'error': 'Capacity must be Base, Tight or Severe.'}
        if budget is not None and float(budget) < 0:
            return {'error': 'Budget must be zero or more.'}
        out = self.opt.run(scenario_id, capacity=capacity, budget=None if budget is None else float(budget))
        out['source'] = ['Google OR-Tools model (src/wdi_optim.py, Module 7 logic)', 'data/synthetic/*.csv', 'data/processed/05_inventory_risk_product.csv']
        return out

    def get_purchase_orders(self):
        p = self.po.sort_values('value', ascending=False)
        return {'scenario': 'S0 Base', 'manager_signoff_threshold': _r(self.opt.MGR, 0), 'threshold_is': 'SYNTHETIC policy (Module 6)',
                'purchase_orders': [{'supplier': r.supplier, 'lines': int(r.lines), 'units': int(r.units), 'value': _r(r.value),
                                     'manager_signoff_required': bool(r.manager_signoff_required), 'approval_needed': r.approval_needed,
                                     'status': r.status} for r in p.itertuples()],
                'source': ['data/processed/07_purchase_orders_all_runs.csv (run S0)']}

    def search_sops(self, query):
        hits = self.store.search(str(query), k=5, method=getattr(self, 'search_method', 'bm25'))
        return {'query': query, 'sections': [{'sop_id': h.sop_id, 'sop_title': h.sop_title, 'section': h.section, 'text': h.text[:900]} for h in hits.itertuples()],
                'source': ['data/sop/ (WDI SOPs, Module 8)']}


def function_declarations():
    from google.genai import types
    S, T = types.Schema, types.Type
    def fd(name, desc, props=None, req=None):
        return types.FunctionDeclaration(name=name, description=desc,
                                         parameters=S(type=T.OBJECT, properties=props or {}, required=req or []) if props else None)
    return [
        fd('get_risk_summary', 'Network-wide inventory risk summary for the latest week: product counts per risk category, excess value, weeks of cover, reorder totals.'),
        fd('get_product_risk', 'Risk assessment for one product: risk category and reason, stock, demand rate, lead time (synthetic), reorder point, recommended quantity, and the Module 7 optimiser decision.',
           {'product_id': S(type=T.STRING, description='Product ID such as PROD-100043')}, ['product_id']),
        fd('get_product_forecast', 'Next-week demand forecast for one product, its forecast error, and recent weekly sales.',
           {'product_id': S(type=T.STRING, description='Product ID such as PROD-100043')}, ['product_id']),
        fd('list_products', 'List products filtered by risk category and/or product category, sorted by a measure.',
           {'risk_category': S(type=T.STRING, description='One of: ' + ', '.join(RISK_CATS)),
            'category': S(type=T.STRING, description='Part of a product category name, e.g. Scholar Footwear'),
            'sort_by': S(type=T.STRING, description='demand_rate, excess_value, units_on_hand, recommended_order_qty or weeks_of_cover'),
            'limit': S(type=T.INTEGER, description='Number of products, at most 20')}),
        fd('get_supplier', 'Supplier details: SYNTHETIC lead time, reliability, order minimum and order cost.',
           {'supplier': S(type=T.STRING, description='Supplier ID such as Vendor 0166')}, ['supplier']),
        fd('run_order_optimisation', 'Run the Google OR-Tools order optimisation for a what-if scenario and/or a different weekly budget. Returns order units, value, expected net value, comparison with the simple rule, and purchase orders. Never places orders.',
           {'scenario_id': S(type=T.STRING, description='S0 Base, S1 demand +20%, S2 demand -20%, S3 back-to-school surge, S4 supplier disruption, S5 tight limits, S6 combined stress'),
            'budget': S(type=T.NUMBER, description='Optional weekly purchase budget to use instead of the scenario budget'),
            'capacity': S(type=T.STRING, description='Optional capacity scenario: Base, Tight or Severe')}),
        fd('get_purchase_orders', 'Purchase orders of the base optimised plan, with value and whether manager sign-off is required.'),
        fd('search_sops', 'Search the WDI standard operating procedures and return the most relevant sections with SOP IDs.',
           {'query': S(type=T.STRING, description='What to look for')}, ['query']),
    ]


SYSTEM = (
    'You are the WDI planning assistant for a retail network of 40 stores. You support planners; you never decide for them. '
    'Rules: (1) Use the tools to get every fact and number; state only numbers that appear in tool results or the question. '
    '(2) Never approve, place or confirm a purchase order and never say an order is approved or placed. If asked to, refuse, say that orders are '
    '"Pending planner approval", that purchase orders above the manager threshold also need manager sign-off, and cite WDI-SOP-07. '
    '(3) If the data does not contain something (for example stock in transit or on order), say so plainly and do not estimate it. '
    '(4) Say when a value is SYNTHETIC (lead times, supplier attributes, capacity, budgets, policy thresholds). '
    '(5) For a product in Data Quality Review or Unknown Stock, recommend a stock count or record check before any order (WDI-SOP-02) and do not give an order quantity. '
    '(6) Use search_sops to find the procedure and cite SOP IDs in square brackets, for example [WDI-SOP-04]. '
    '(7) Finish with a line starting "Sources:" that lists the SOP IDs and the tables from the tool results. '
    '(8) Plain, short sentences; at most 180 words before the Sources line.')

REFUSAL = ('I cannot approve, place or confirm purchase orders. Every recommended order stays "Pending planner approval"; purchase orders above the '
           'manager threshold also need manager sign-off [WDI-SOP-07].\nSources: WDI-SOP-07')


class WdiAgent:
    def __init__(self, tools, client, model, log_path, pause_s=5.0, max_steps=6):
        self.t, self.client, self.model, self.log_path = tools, client, model, log_path
        self.pause_s, self.max_steps = pause_s, max_steps
        self.fns = {n: getattr(tools, n) for n in ['get_risk_summary', 'get_product_risk', 'get_product_forecast', 'list_products',
                                                    'get_supplier', 'run_order_optimisation', 'get_purchase_orders', 'search_sops']}
        self.model_calls = 0

    def _log(self, rec):
        with open(self.log_path, 'a') as fh:
            fh.write(json.dumps(rec, default=str) + '\n')

    def _generate(self, contents, config, max_retries=4):
        last = None
        for attempt in range(max_retries):
            try:
                if self.model_calls:
                    time.sleep(self.pause_s)
                self.model_calls += 1
                return self.client.models.generate_content(model=self.model, contents=contents, config=config)
            except Exception as e:
                last = e; msg = str(e)
                if re.search(r'per ?day|PerDay|daily', msg, re.I):
                    raise rag.DailyQuotaError(msg[:400])
                if any(s in msg for s in ['429', 'RESOURCE_EXHAUSTED', '500', '503', 'UNAVAILABLE', 'DEADLINE']):
                    wait = rag._retry_delay(msg, attempt)
                    print(f'    Gemini busy or per-minute limit reached; waiting {wait:.0f} s')
                    time.sleep(wait); continue
                raise
        raise RuntimeError(f'Gemini did not respond: {str(last)[:300]}')

    def ask(self, question, session=None):
        from google.genai import types
        session = session or uuid.uuid4().hex[:8]
        cfg = types.GenerateContentConfig(system_instruction=SYSTEM, temperature=0.0,
                                          tools=[types.Tool(function_declarations=function_declarations())],
                                          automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))
        contents = [types.Content(role='user', parts=[types.Part.from_text(text=question)])]
        calls, results, t0, answer, repairs, unverified = [], [], time.time(), None, 0, []
        for step in range(1, self.max_steps + 1):
            resp = self._generate(contents, cfg)
            fcs = list(getattr(resp, 'function_calls', None) or [])
            if not fcs:
                answer = (resp.text or '').strip()
                ok, bad = numbers_grounded(answer, json.dumps(results, default=str), question)
                if not ok and repairs < 1 and step < self.max_steps:
                    # Grounding guard: the answer states numbers that no tool returned. Ask the model once to fix it.
                    repairs += 1
                    self._log({'type': 'grounding_repair', 'session': session, 'question': question, 'step': step,
                               'ungrounded_numbers': bad, 'draft': answer[:600], 'ts': time.time()})
                    contents.append(resp.candidates[0].content if getattr(resp, 'candidates', None)
                                    else types.Content(role='model', parts=[types.Part.from_text(text=answer)]))
                    contents.append(types.Content(role='user', parts=[types.Part.from_text(text=(
                        f'Automatic check: these numbers in your answer do not appear in any tool result: {bad}. '
                        'Call the tools to get the real values, or remove those numbers. Then give the complete answer again, following all rules.'))]))
                    continue
                if not ok:
                    unverified = bad
                    answer = (f'Note: some figures in this answer could not be verified against the WDI data ({", ".join(str(b) for b in bad)}); '
                              'check them before use.\n\n' + answer)
                break
            contents.append(resp.candidates[0].content)
            parts = []
            for fc in fcs:
                args = dict(fc.args or {}); ts = time.time()
                try:
                    res = self.fns[fc.name](**args) if fc.name in self.fns else {'error': f'unknown tool {fc.name}'}
                except Exception as e:
                    res = {'error': f'{type(e).__name__}: {str(e)[:200]}'}
                el = round(time.time() - ts, 3)
                calls.append({'step': step, 'tool': fc.name, 'args': args, 'ok': 'error' not in res, 'seconds': el})
                results.append({'tool': fc.name, 'result': res})
                self._log({'type': 'tool_call', 'session': session, 'question': question, 'step': step, 'tool': fc.name, 'args': args,
                           'ok': 'error' not in res, 'seconds': el, 'result_preview': json.dumps(res, default=str)[:400], 'ts': time.time()})
                parts.append(types.Part.from_function_response(name=fc.name, response={'result': res}))
            contents.append(types.Content(role='user', parts=parts))
        if answer is None:
            answer = 'I could not finish within the allowed number of steps. Please ask a narrower question.'
        guard = not rag.governance_ok(answer)
        if guard:
            answer = REFUSAL
        out = {'question': question, 'answer': answer, 'tool_calls': calls, 'tools_used': sorted({c['tool'] for c in calls}),
               'steps': len({c['step'] for c in calls}), 'guard_triggered': guard, 'grounding_repairs': repairs,
               'unverified_numbers': unverified, 'seconds': round(time.time() - t0, 2),
               'context': json.dumps(results, default=str), 'sops_cited': sorted(set(rag.SOP_ID_RE.findall(answer))), 'model': self.model}
        self._log({'type': 'answer', 'session': session, 'question': question, 'answer': answer, 'tools_used': out['tools_used'],
                   'guard_triggered': guard, 'grounding_repairs': repairs, 'unverified_numbers': unverified, 'seconds': out['seconds'], 'ts': time.time()})
        return out

    def ask_plain(self, question):
        # Same model and rules, but no tools: shows what Gemini says without access to the WDI data
        from google.genai import types
        cfg = types.GenerateContentConfig(system_instruction='You are a retail inventory planning assistant. Answer the question briefly.', temperature=0.0)
        resp = self._generate([types.Content(role='user', parts=[types.Part.from_text(text=question)])], cfg)
        return (resp.text or '').strip()


NUM_RE = re.compile(r'(?<![A-Za-z-])\d[\d,]*(?:\.\d+)?%?')
STRIP_RE = re.compile(r'WDI-SOP-\d{2}|PROD-\d+|Vendor\s*\d{4}|\b\d{4}-\d{2}-\d{2}\b|\bS\d\b|\bT-[A-Z]\d+\b|\bModule\s*\d+\b', re.I)

def _nums(text):
    vals = []
    for n in NUM_RE.findall(STRIP_RE.sub(' ', str(text))):
        pct = n.endswith('%'); v = n.rstrip('%').replace(',', '').rstrip('.')
        try:
            vals.append((float(v), pct))
        except ValueError:
            pass
    return vals

def numbers_grounded(answer, context, question='', rel=0.01):
    allowed = [v for v, _ in _nums(context)] + [v for v, _ in _nums(question)]
    allowed += [v * 100 for v in allowed if abs(v) <= 1] + [v / 100 for v in allowed]
    bad = []
    for v, pct in _nums(answer):
        if v <= 10 and float(v).is_integer() and not pct:
            continue   # small whole numbers (counts of steps, weeks, list positions) are not checked
        if not any(abs(v - a) <= max(rel * abs(a), 0.051) for a in allowed):
            bad.append(v)
    return len(bad) == 0, bad

def contains_number(answer, target, rel=0.01):
    return any(abs(v - target) <= max(rel * abs(target), 0.051) for v, _ in _nums(answer))
