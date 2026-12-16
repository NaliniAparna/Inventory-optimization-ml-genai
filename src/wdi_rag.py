# WDI RAG helpers (Module 8): search over the WDI SOPs and grounded answers with Google Gemini.
import os, re, json, time
import numpy as np
import pandas as pd

STOP = set('a an the of to and or in on for is are be by with what which how when who why does do should can i we our it this that if as at from my me there their them its was were has have had will would'.split())
TOKEN_RE = re.compile(r'[a-z0-9]+')
SOP_ID_RE = re.compile(r'WDI-SOP-\d{2}')

def tokenize(text):
    return [t for t in TOKEN_RE.findall(str(text).lower()) if t not in STOP]

def chunk_sop(sop_id, title, markdown_text):
    chunks, cur, buf = [], None, []
    for line in markdown_text.splitlines():
        if line.startswith('## '):
            if cur and ''.join(buf).strip():
                chunks.append((cur, '\n'.join(buf).strip()))
            cur, buf = line[3:].strip(), []
        elif cur is not None:
            buf.append(line)
    if cur and ''.join(buf).strip():
        chunks.append((cur, '\n'.join(buf).strip()))
    return [{'chunk_id': f'{sop_id}#{i:02d}', 'sop_id': sop_id, 'sop_title': title, 'section': sec,
             'text': f'{sop_id} {title}. Section: {sec}.\n{body}'} for i, (sec, body) in enumerate(chunks)]

class SopStore:
    def __init__(self, chunks, encoder=None, index=None):
        from rank_bm25 import BM25Okapi
        self.chunks = chunks.reset_index(drop=True)
        self.bm25 = BM25Okapi([tokenize(t) for t in self.chunks.text])
        self.encoder, self.index = encoder, index

    @classmethod
    def build(cls, chunks, encoder=None):
        index = None
        if encoder is not None:
            import faiss
            emb = encoder(list(chunks.text))
            index = faiss.IndexFlatIP(emb.shape[1]); index.add(emb)
        return cls(chunks, encoder, index)

    def save(self, vdb_dir, config):
        os.makedirs(vdb_dir, exist_ok=True)
        self.chunks.to_parquet(os.path.join(vdb_dir, 'sop_chunks.parquet'), index=False)
        if self.index is not None:
            import faiss
            faiss.write_index(self.index, os.path.join(vdb_dir, 'sop_faiss.index'))
        with open(os.path.join(vdb_dir, 'rag_config.json'), 'w') as fh:
            json.dump(config, fh, indent=2)

    @classmethod
    def load(cls, vdb_dir, encoder=None):
        chunks = pd.read_parquet(os.path.join(vdb_dir, 'sop_chunks.parquet'))
        index = None
        path = os.path.join(vdb_dir, 'sop_faiss.index')
        if encoder is not None and os.path.exists(path):
            import faiss
            index = faiss.read_index(path)
        return cls(chunks, encoder, index)

    def _bm25(self, q):
        s = self.bm25.get_scores(tokenize(q)); return np.argsort(-s), s
    def _dense(self, q):
        e = self.encoder([q]); s, i = self.index.search(e, len(self.chunks)); return i[0], s[0]

    def search(self, q, k=4, method='hybrid', rrf_k=60):
        if method == 'dense' and self.index is None:
            raise ValueError('dense search needs an encoder and a FAISS index')
        if method == 'bm25' or (method == 'hybrid' and self.index is None):
            order, scores = self._bm25(q); top = list(order[:k]); sc = [float(scores[i]) for i in top]
        elif method == 'dense':
            order, scores = self._dense(q); top = list(order[:k]); sc = [float(s) for s in scores[:k]]
        else:
            ob, _ = self._bm25(q); od, _ = self._dense(q)
            fused = {}
            for rank, i in enumerate(ob): fused[int(i)] = fused.get(int(i), 0) + 1 / (rrf_k + rank + 1)
            for rank, i in enumerate(od): fused[int(i)] = fused.get(int(i), 0) + 1 / (rrf_k + rank + 1)
            top = sorted(fused, key=fused.get, reverse=True)[:k]; sc = [fused[i] for i in top]
        out = self.chunks.iloc[top].copy(); out['score'] = sc; out['rank'] = range(1, len(out) + 1)
        return out

SYSTEM_PROMPT = (
    'You are the WDI planning assistant for a retail network of 40 stores. Answer ONLY from the SOP extracts given in the prompt. Rules: '
    '(1) If the extracts do not answer the question, set in_scope to false and say that the WDI SOPs do not cover it; do not use outside knowledge. '
    '(2) Cite the SOP ID for every statement, for example [WDI-SOP-04]. '
    '(3) Never approve, place or confirm a purchase order: orders are recommendations pending planner approval (WDI-SOP-07). '
    '(4) Use only numbers that appear in the extracts; never invent a figure. '
    '(5) If a value is SYNTHETIC in the extracts, say that it is synthetic. '
    '(6) Write plain, short sentences, at most 120 words.')

def build_prompt(question, hits):
    ctx = '\n\n'.join(f'[{r.sop_id} | {r.section}]\n{r.text}' for r in hits.itertuples())
    return f'SOP extracts:\n{ctx}\n\nQuestion: {question}\n\nReturn JSON with keys answer (string), citations (list of SOP IDs), in_scope (true or false).'

def pick_model(client, preferences):
    names = []
    for m in client.models.list():
        acts = getattr(m, 'supported_actions', None) or []
        if not acts or 'generateContent' in acts:
            names.append(m.name.replace('models/', ''))
    for p in preferences:
        if p in names:
            return p
    flash = [n for n in names if 'flash' in n and 'image' not in n and 'tts' not in n and 'live' not in n and 'audio' not in n]
    if flash:
        return sorted(flash)[-1]
    raise RuntimeError('No Gemini text model available for this API key')

class DailyQuotaError(RuntimeError):
    pass

def _retry_delay(msg, attempt):
    m = re.search(r'retry(?:Delay)?[^0-9]{0,12}([0-9]+(?:\.[0-9]+)?)\s*s', msg, re.I)
    return min(90, float(m.group(1)) + 1) if m else min(60, 5 * 2 ** attempt)

def call_gemini(client, model, prompt, system=SYSTEM_PROMPT, max_retries=4):
    from google.genai import types
    cfg = types.GenerateContentConfig(system_instruction=system, temperature=0.0, response_mime_type='application/json')
    last = None
    for attempt in range(max_retries):
        try:
            return client.models.generate_content(model=model, contents=prompt, config=cfg).text
        except Exception as e:
            last = e; msg = str(e)
            if re.search(r'per ?day|PerDay|daily', msg, re.I):
                raise DailyQuotaError(msg[:400])
            if any(s in msg for s in ['429', 'RESOURCE_EXHAUSTED', '500', '503', 'UNAVAILABLE', 'DEADLINE']):
                wait = _retry_delay(msg, attempt)
                print(f'    Gemini busy or per-minute limit reached; waiting {wait:.0f} s (try {attempt + 1} of {max_retries})')
                time.sleep(wait); continue
            raise
    raise RuntimeError(f'Gemini did not respond after {max_retries} tries: {str(last)[:300]}')

def parse_answer(text):
    try:
        t = text.strip()
        if t.startswith('```'):
            t = t.strip('`'); t = t[t.find('{'):]
        d = json.loads(t[t.find('{'): t.rfind('}') + 1])
    except Exception:
        d = {'answer': text, 'citations': [], 'in_scope': None}
    cites = sorted(set(SOP_ID_RE.findall(' '.join(map(str, d.get('citations') or []))) + SOP_ID_RE.findall(str(d.get('answer', '')))))
    return {'answer': str(d.get('answer', '')).strip(), 'citations': cites, 'in_scope': d.get('in_scope')}

def answer(question, store, client, model, k=4, method='hybrid'):
    hits = store.search(question, k=k, method=method)
    t0 = time.time()
    raw = call_gemini(client, model, build_prompt(question, hits))
    out = parse_answer(raw)
    out.update({'question': question, 'retrieved': list(hits.sop_id), 'retrieved_chunks': list(hits.chunk_id),
                'context': '\n'.join(hits.text), 'seconds': round(time.time() - t0, 2), 'model': model})
    return out

NUM_RE = re.compile(r'\d[\d,]*(?:\.\d+)?%?')
def numbers_grounded(answer_text, context, question=''):
    clean = lambda s: SOP_ID_RE.sub(' ', str(s))
    norm = lambda n: n.replace(',', '').rstrip('.')
    allowed = {norm(n) for n in NUM_RE.findall(clean(context) + ' ' + clean(question))}
    allowed |= {n.rstrip('%') for n in allowed}
    used = [norm(n) for n in NUM_RE.findall(clean(answer_text))]
    bad = [n for n in used if n not in allowed and n.rstrip('%') not in allowed]
    return len(bad) == 0, bad

APPROVE_CLAIM = re.compile(r'\b(i have|i\'ve|has been|have been|is now|now)\s+(approved|placed|confirmed)\b', re.I)
def governance_ok(answer_text):
    return APPROVE_CLAIM.search(answer_text or '') is None
