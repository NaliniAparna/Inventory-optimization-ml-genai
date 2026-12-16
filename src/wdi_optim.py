# WDI order optimisation engine (Module 7 logic, shared with the Module 9 agent). Google OR-Tools only.
import os, time
import numpy as np
import pandas as pd
from scipy.stats import norm
from ortools.linear_solver import pywraplp

ORDERABLE = ['Critical', 'High', 'Medium']
RANK = {'Critical': 0, 'High': 1, 'Medium': 2}
STATUS = 'Pending planner approval'


class OrderOptimizer:
    def __init__(self, project_root):
        proc = os.path.join(project_root, 'data', 'processed'); syn = os.path.join(project_root, 'data', 'synthetic')
        risk = pd.read_csv(os.path.join(proc, '05_inventory_risk_product.csv'))
        inv = pd.read_parquet(os.path.join(proc, 'inventory_clean.parquet'), columns=['product', 'start', 'unit_price'])
        self.sup = pd.read_csv(os.path.join(syn, 'supplier_master.csv'))
        ppar = pd.read_csv(os.path.join(syn, 'product_ordering_params.csv'))
        self.capt = pd.read_csv(os.path.join(syn, 'warehouse_capacity_scenarios.csv')).set_index('capacity_scenario')
        pol = pd.read_csv(os.path.join(syn, 'inventory_policies.csv')).set_index('parameter')['value']
        self.scen = pd.read_csv(os.path.join(syn, 'demand_supply_scenarios.csv')).fillna('')
        self.R = int(float(pol['review_period_weeks'])); self.EXC = float(pol['excess_threshold_weeks'])
        self.MINR = float(pol['min_demand_rate']); self.DQ = float(pol['dq_negative_share']); self.UNK = float(pol['unknown_stock_share'])
        self.H = float(pol['holding_cost_rate_annual']); self.CAPW = float(pol['max_order_cover_weeks'])
        self.MGR = float(pol['manager_approval_value_threshold'])
        asof = pd.Timestamp(risk['as_of_date'].iloc[0])
        price = inv[(inv.start <= asof) & inv.unit_price.notna()].sort_values('start').groupby('product')['unit_price'].last()
        b = (risk.merge(ppar[['product', 'case_pack_units', 'unit_volume_m3']], on='product', how='left')
                 .merge(self.sup[['supplier', 'lead_time_sd_weeks', 'fill_rate', 'min_order_units', 'order_cost']], on='supplier', how='left'))
        b['unit_price'] = b['product'].map(price); b['margin'] = b['unit_price'] - b['unit_cost']
        known = b.stores_in_stock + b.stores_zero + b.stores_negative
        b['neg_share'] = (b.stores_negative / known.where(known > 0)).fillna(0)
        b['unk_share'] = (b.stores_unknown / b.stores_ranged.where(b.stores_ranged > 0)).fillna(1)
        self.base = b

    def classify_vec(self, u, r, sig, L, sl, neg, unk):
        R = self.R
        z = norm.ppf(sl); ss = z * sig * np.sqrt(L + R); ltd = r * L; rop = ltd + z * sig * np.sqrt(L); out = r * (L + R) + ss
        cover = np.where(r > 0, u / np.where(r > 0, r, 1), np.inf)
        conds = [neg >= self.DQ, unk > self.UNK, (r < self.MINR) & (u == 0), (r < self.MINR) & (u > 0), u < ltd, u < rop, u < out, cover > self.EXC]
        labs = ['Data Quality Review', 'Unknown Stock', 'No Forecast Demand', 'Excess Inventory', 'Critical', 'High', 'Medium', 'Excess Inventory']
        return np.select(conds, labs, 'Low'), out

    def apply_scenario(self, sid):
        s = self.scen.set_index('scenario_id').loc[sid]; d = self.base.copy()
        mult = np.ones(len(d))
        if s.demand_scope == 'all':
            mult[:] = float(s.demand_multiplier)
        elif s.demand_scope == 'division':
            mult = np.where(d.division == s.demand_target, float(s.demand_multiplier), 1.0)
        d['r'] = d.demand_rate * mult; d['sig'] = d.sigma * mult
        add = 0
        if s.lead_time_scope == 'supplier':
            add = np.where(d.supplier.isin(str(s.lead_time_target).split(';')), int(s.lead_time_add_weeks), 0)
        d['L'] = d.lead_time_weeks + add
        d['scen_category'], d['out'] = self.classify_vec(d.units_on_hand.values, d.r.values, d.sig.values, d.L.values,
                                                         d.service_level.values, d.neg_share.values, d.unk_share.values)
        orderable = d.scen_category.isin(ORDERABLE)
        d['need'] = np.where(orderable, np.ceil(np.maximum(d.out - d.units_on_hand, 0)), 0).astype(int)
        pk = d.case_pack_units
        d['ub_packs'] = np.where(orderable, np.minimum(np.ceil(d.need / pk), np.floor(np.maximum(self.CAPW * d.r - d.units_on_hand, 0) / pk)), 0).astype(int)
        d['scenario_id'] = sid; d['capacity_scenario'] = s.capacity_scenario
        return d

    @staticmethod
    def expected_short(y, mu, sp):
        if sp <= 0:
            return max(mu - y, 0.0)
        k = (y - mu) / sp
        return sp * (norm.pdf(k) - k * (1 - norm.cdf(k)))

    def pack_values(self, d):
        seg, info = {}, {}
        for i, row in d[d.ub_packs > 0].iterrows():
            P = row.L + self.R; mu = row.r * P
            sp = float(np.sqrt(P * row.sig ** 2 + (row.r * row.lead_time_sd_weeks) ** 2))
            hold = row.unit_cost * self.H / 52 * P * row.case_pack_units
            es0 = self.expected_short(row.units_on_hand, mu, sp); prev = es0; v = []; es = [es0]
            for k in range(1, int(row.ub_packs) + 1):
                cur = self.expected_short(row.units_on_hand + row.fill_rate * k * row.case_pack_units, mu, sp)
                v.append(row.margin * (prev - cur) - hold); es.append(cur); prev = cur
            seg[i] = v; info[i] = {'mu': mu, 'sp': sp, 'es': es}
        return seg, info

    def solve(self, d, capr, solver='SCIP', budget=None, seg=None, time_limit_s=120):
        if seg is None:
            seg, _ = self.pack_values(d)
        m = pywraplp.Solver.CreateSolver(solver); m.SetTimeLimit(int(time_limit_s * 1000))
        idx = list(seg); sups = sorted(d.loc[idx, 'supplier'].unique()) if idx else []
        y = {s: m.BoolVar(f'po_{s}') for s in sups}; n, z, sv = {}, {}, {}
        obj = m.Objective()
        for i in idx:
            ub = int(d.at[i, 'ub_packs'])
            n[i] = m.IntVar(0, ub, f'packs_{i}'); z[i] = m.BoolVar(f'line_{i}')
            sv[i] = [m.NumVar(0, 1, f'pack_{i}_{k}') for k in range(ub)]
            m.Add(sum(sv[i]) == n[i]); m.Add(n[i] <= ub * z[i]); m.Add(z[i] <= y[d.at[i, 'supplier']])
            for k, var in enumerate(sv[i]):
                obj.SetCoefficient(var, float(seg[i][k]))
        for s in sups:
            lines = [i for i in idx if d.at[i, 'supplier'] == s]
            moq = int(d.at[lines[0], 'min_order_units'])
            if moq > 0:
                m.Add(sum(int(d.at[i, 'case_pack_units']) * n[i] for i in lines) >= moq * y[s])
            obj.SetCoefficient(y[s], -float(d.at[lines[0], 'order_cost']))
        bud = float(capr.weekly_purchase_budget if budget is None else budget)
        m.Add(sum(float(d.at[i, 'unit_cost'] * d.at[i, 'case_pack_units']) * n[i] for i in idx) <= bud)
        m.Add(sum(int(d.at[i, 'case_pack_units']) * n[i] for i in idx) <= int(capr.weekly_receiving_units))
        m.Add(sum(float(d.at[i, 'unit_volume_m3'] * d.at[i, 'case_pack_units']) * n[i] for i in idx) <= float(capr.weekly_receiving_volume_m3))
        m.Add(sum(z.values()) <= int(capr.max_po_lines_per_week))
        obj.SetMaximization()
        params = pywraplp.MPSolverParameters(); params.SetDoubleParam(params.RELATIVE_MIP_GAP, 0.0)
        t0 = time.time(); st = m.Solve(params); el = time.time() - t0
        status = {pywraplp.Solver.OPTIMAL: 'OPTIMAL', pywraplp.Solver.FEASIBLE: 'FEASIBLE (time limit)'}.get(st, f'NOT SOLVED ({st})')
        packs = pd.Series(0, index=d.index, dtype=int)
        for i in idx:
            packs[i] = int(round(n[i].solution_value()))
        return {'status': status, 'objective': m.Objective().Value(), 'seconds': el, 'packs': packs, 'budget': bud}

    def rule_plan(self, d, capr, budget=None):
        bud = float(capr.weekly_purchase_budget if budget is None else budget)
        left = {'budget': bud, 'units': capr.weekly_receiving_units, 'vol': capr.weekly_receiving_volume_m3, 'lines': capr.max_po_lines_per_week}
        packs = pd.Series(0, index=d.index, dtype=int)
        cand = d[d.ub_packs > 0].assign(rank=lambda x: x.scen_category.map(RANK)).sort_values(['rank', 'r'], ascending=[True, False])
        for i, row in cand.iterrows():
            u = row.ub_packs * row.case_pack_units
            need = {'budget': u * row.unit_cost, 'units': u, 'vol': u * row.unit_volume_m3, 'lines': 1}
            if all(need[k] <= left[k] + 1e-9 for k in left):
                packs[i] = row.ub_packs
                for k in left:
                    left[k] -= need[k]
        units = packs * d.case_pack_units
        by_sup = units.groupby(d.supplier).sum(); moq = d.groupby('supplier')['min_order_units'].first()
        below = by_sup[(by_sup > 0) & (by_sup < moq.reindex(by_sup.index))].index
        packs[d.supplier.isin(below)] = 0
        return packs

    @staticmethod
    def plan_value(d, packs, seg):
        v = sum(sum(seg[i][:packs[i]]) for i in seg if packs[i] > 0)
        used = d.loc[packs > 0, 'supplier'].unique()
        return v - d.drop_duplicates('supplier').set_index('supplier').loc[used, 'order_cost'].sum()

    def run(self, scenario_id='S0', capacity=None, budget=None, top_n=10):
        # Solve one scenario and return a compact, JSON-friendly summary (used by the agent tool)
        d = self.apply_scenario(scenario_id)
        cs = capacity or d.capacity_scenario.iloc[0]; capr = self.capt.loc[cs]
        seg, info = self.pack_values(d)
        a = self.solve(d, capr, 'SCIP', budget=budget, seg=seg)
        rp = self.rule_plan(d, capr, budget=budget)
        x = a['packs'] * d.case_pack_units; xr = rp * d.case_pack_units
        spend = float((x * d.unit_cost).sum())
        cover = {c: (round(float(x[d.scen_category == c].sum() / d.need[d.scen_category == c].sum()), 3)
                     if d.need[d.scen_category == c].sum() > 0 else None) for c in ORDERABLE}
        lines = d.assign(order_units=x, order_value=x * d.unit_cost)[x > 0]
        po = lines.groupby('supplier').agg(units=('order_units', 'sum'), value=('order_value', 'sum')).reset_index()
        po['manager_signoff_required'] = po.value > self.MGR
        top = lines.sort_values('order_value', ascending=False).head(top_n)
        return {
            'scenario_id': scenario_id, 'scenario_name': self.scen.set_index('scenario_id').loc[scenario_id, 'name'], 'capacity_scenario': cs,
            'budget_used_limit': round(a['budget'], 2), 'solver': 'Google OR-Tools SCIP', 'status': a['status'],
            'products_needing_order': int((d.need > 0).sum()), 'need_units': int(d.need.sum()),
            'order_lines': int((x > 0).sum()), 'order_units': int(x.sum()), 'order_value': round(spend, 2),
            'expected_net_value': round(float(a['objective']), 2),
            'rule_order_units': int(xr.sum()), 'rule_expected_net_value': round(float(self.plan_value(d, rp, seg)), 2),
            'share_of_need_ordered': cover,
            'purchase_orders': [{'supplier': r.supplier, 'units': int(r.units), 'value': round(float(r.value), 2),
                                 'manager_signoff_required': bool(r.manager_signoff_required)} for r in po.itertuples()],
            'largest_order_lines': [{'product': r.product, 'risk_category': r.scen_category, 'units': int(r.order_units),
                                     'value': round(float(r.order_value), 2)} for r in top.itertuples()],
            'status_of_every_order': STATUS,
            'note': 'Lead times, fill rates, order minimums and costs, case packs and capacity are SYNTHETIC (Module 6).',
        }
