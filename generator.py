import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from datetime import datetime, timedelta
import json
import os
import random
import re
from typing import List
import uuid

from definitions.csv_fields import FIELDS_ACTIVITIES, FIELDS_COMPANIES, FIELDS_CONTACTS, FIELDS_DEALS, FIELDS_REPS
from definitions.schemas import SCHEMA_COMPANIES, SCHEMA_CONTACTS, SCHEMA_DEALS, SCHEMA_THREAD
from knowledge_base import KB
from llm import LLMFn, build_llm
from utils import cached_call_json

class Pipeline:
    def __init__(self, kb: KB, llm: LLMFn, out: str, timeout: int = 180):
        self.kb = kb
        self.llm = llm
        self.out = out
        os.makedirs(out, exist_ok=True)
        # simple in-memory store
        self.sales_reps = self._gen_reps()
        self.companies = []
        self.contacts_by_company = {}
        self.deals_by_company = {}
        self.threads = []


    # --- static data for sales reps
    def _gen_reps(self, n: int = 12):
        FIRST = ["Avery","Jordan","Taylor","Morgan","Devon","Riley","Casey","Sydney","Drew","Quinn","Sam","Alex","Jamie","Robin","Cameron","Lee","Ari","Nico","Kai","Rowan"]
        LAST = ["Garcia","Patel","Kim","Nguyen","Brown","Davis","Martinez","Lopez","Wilson","Anderson","Thomas","Jackson","White","Harris","Clark","Lewis","Robinson","Walker"]
        tiers = (["Top"]*2 + ["Good"]*4 + ["Average"]*4 + ["Underperformer"]*2)[:n]
        random.shuffle(tiers)
        reps = []
        for i in range(n):
            reps.append({"id": str(uuid.uuid4()), "full_name": f"{random.choice(FIRST)} {random.choice(LAST)}", "tier": tiers[i]})
        return reps


    # --- Stage 1: Companies
    def gen_companies(self, n: int, industry: str):
        context = self._retrieve(f"{industry} industry overview objections integrations")
        companies_template = f"""
        Industry: {industry}

        Return EXACTLY this JSON shape:
        {SCHEMA_COMPANIES}    

        Constraints:
        - Generate exactly {n} items.
        - `industry` must be exactly {industry}.
        - Names must be unique and not collide with known product names.
        - Countries must be real.

        Output ONLY the JSON object above. Do not include markdown.

        For ideas:
        {[f"[p{i+1}] {p}" for i,p in enumerate(context)]}
        """
        sys = {"role":"system","content":"You are a JSON API. Respond with VALID JSON only. No comments, no code fences, no prose."}
        user = {"role":"user","content": companies_template}
        data = self._call_json(sys, user, key="companies")
        self.companies = data


    # --- Stage 2: Contacts per company
    def gen_contacts(self, industry: str, workers: int, cache_dir: str):
        titles = self.kb.cfg.get("job_titles", [])

        def contacts_for_company(company):
            context = self._retrieve(f"{industry} buyer roles titles objections")
            contacts_template =f"""
            Industry: {industry}

            Company:
            {json.dumps(company)}

            Return EXACTLY this JSON shape:
            {SCHEMA_CONTACTS}    

            Constraints:
            - `industry` must be exactly {industry}.
            - Generate 8-10 contacts with realistic titles from this industry.
            - Seniority must match the title.
            - use the company name as domain for the email


            Output ONLY the JSON object above. Do not include markdown.

            Prefer titles from:
            {titles}

            For ideas:
            {[f"[p{i+1}] {p}" for i,p in enumerate(context)]}
            """
            sys = {"role":"system","content":"You are a JSON API. Respond with VALID JSON only. No comments, no code fences, no prose."}
            user = {"role":"user","content": contacts_template}
            obj = cached_call_json(cache_dir, stage="contacts", fn=self.llm, sys_msg=sys, user_msg=user, expect_object=True, required_keys=["company_id","contacts"])
            return obj["company_id"], obj["contacts"]

        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(contacts_for_company, comp) for comp in self.companies]
            for f in as_completed(futs):
                cid, contacts = f.result()
                self.contacts_by_company[cid] = contacts


    # --- Stage 3: Deals per company
    def gen_deals(self, industry: str, workers: int, cache_dir: str):

        def deals_for_company(company):
            reps = random.sample(self.sales_reps, k=min(3, len(self.sales_reps)))
            context = self._retrieve(f"{industry} sales cycle durations deal values pipeline stages")
            deals_template = f"""
            Industry: {industry}

            Company:
            {json.dumps(company)}

            Contacts:
            {json.dumps(self.contacts_by_company.get(company['id'], []))}

            Sales reps:
            {json.dumps(reps)}

            Return EXACTLY this JSON shape:
            {SCHEMA_DEALS}
            
            Constraints:
            - Choose owner_id from sales reps
            - Create 1-4 active deals per company. Bigger companies more deals.
            - Larger companies -> higher values (Small 8k-20k, Mid 20k-80k, Enterprise 80k-300k).
            - Cycle 30-90 days.

            Output ONLY the JSON object above. Do not include markdown.

            for ideas:
            {[f"[p{i+1}] {p}" for i,p in enumerate(context)]}
            """

            sys = {"role":"system","content":"You are a JSON API. Respond with VALID JSON only. No comments, no code fences, no prose."}
            user = {"role":"user","content": deals_template}
            obj = cached_call_json(cache_dir, stage="deals", fn=self.llm, sys_msg=sys, user_msg=user, expect_object=True, required_keys=["company_id","deals"])
            return obj["company_id"], obj["deals"]
        
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(deals_for_company, comp) for comp in self.companies]
            for f in as_completed(futs):
                cid, deals = f.result()
                self.deals_by_company[cid] = deals




    # --- Stage 4: Thread per deal
    def gen_threads(self, industry: str, workers: int, cache_dir: str):
        trackers = self.kb.cfg.get("trackers", [])
        integ = self.kb.cfg.get("integrations", [])
        comp_terms = self.kb.cfg.get("compliance", [])
        

        tasks = []
        for comp in self.companies:
            contacts = self.contacts_by_company.get(comp["id"], [])
            if not contacts:
                continue
            primary = contacts[0]
            for deal in self.deals_by_company.get(comp["id"], []):
                tasks.append((comp, deal, primary))

        def thread_for_deal(comp, deal, primary):
            context = self._retrieve(f"{industry} objections integrations compliance {','.join(trackers[:3])}")
            email_thread_template = f"""
            company:
            {json.dumps({k:comp[k] for k in ['id','name','industry','size_label','employees','city','country']})}

            arc: 
            Create 9-11 messages alternating rep/prospect; include two meetings (Discovery ~3, Demo ~7); advance stages only if realistic. For each message, include a concise `summary` (1–2 sentences). `body` should be natural prose (no headings/lists). Vary subjects.

            
            primary contact:
            {json.dumps(primary)}

            deal:
            {json.dumps(deal)}

            Allowed integrations: 
            {', '.join(integ)}

            Compliance: 
            {', '.join(comp_terms)}

            Trackers (1-2 per message, naturally): {trackers}

            Retrieved context:
            {[f"[p{i+1}] {p}" for i,p in enumerate(context)]}

            Return EXACTLY this JSON shape:
            {SCHEMA_THREAD}

            Constraints:
                - 8-12 messages alternating rep/prospect; include 2 meetings: Discovery (~step 3) and Demo (~step 7).
                - Advance stage only when realistic based on replies.
                - Include 1–2 trackers from the allowed list exactly once per message if natural.
                - Email subjects must vary and be specific.
                - For every message, include `summary` (1–2 sentences). The `body` must be normal email/meeting prose — DO NOT include headings like "Summary:" or lists.

            Output ONLY the JSON object above. Do not include markdown.

            """

            sys = {"role":"system","content":"You are a precise B2B conversation writer. Output ONLY the requested JSON. No comments."}
            user = {"role":"user","content": email_thread_template}
            thread = cached_call_json(
                cache_dir=cache_dir,
                stage="thread",
                fn=self.llm,
                sys_msg=sys,
                user_msg=user,
                expect_object=True,
                required_keys=["thread_id","sequence","company","deal"],
            )
            return thread
        
        self.threads = []
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(thread_for_deal, comp, deal, primary) for comp, deal, primary in tasks]
            for f in as_completed(futs):
                self.threads.append(f.result())


    # -----------------
    # Low-level helpers
    # -----------------
    def _retrieve(self, query: str) -> List[str]:
        return self.kb.search(query, k=5)


    def _call_json(self, sys, user, key: str):
        txt = self.llm([sys, user])
        print("Received answer", txt)
        try:
            data = json.loads(txt)
        except Exception as e:
        # one retry with a stricter instruction
            user2 = {**user, "content": user["content"] + "\n\nIMPORTANT: Output valid JSON only."}
            data = json.loads(self.llm([sys, user2]))
        if key not in data: raise RuntimeError(f"Missing key '{key}' in LLM output")
        return data[key]


    def _call_obj(self, sys, user, required_keys: List[str]):
        txt = self.llm([sys, user])
        print("Received answer", txt)
        try:
            data = json.loads(txt)
        except Exception as e:
            user2 = {**user, "content": user["content"] + "\n\nIMPORTANT: Output valid JSON only."}
            data = json.loads(self.llm([sys, user2]))
        for k in required_keys:
            if k not in data: raise RuntimeError(f"Missing key '{k}'")
        return data


    # -----------------
    # Export
    # -----------------
    def export(self):
    # derive CSV rows from staged data
        companies_rows = self.companies
        contacts_rows = [c for lst in self.contacts_by_company.values() for c in lst]
        reps_rows = self.sales_reps
        deals_rows = [d for lst in self.deals_by_company.values() for d in lst]


        activities_rows, email_rows, meeting_rows, tracker_rows = [], [], [], []
        for th in self.threads:
            thread_id = th["thread_id"]
            company_id = th["company"]["id"]
            deal_id = th["deal"]["id"]
            start = datetime.utcnow()
            for msg in th["sequence"]:
                ts = start + timedelta(days=int(msg.get("ts_offset_days", 0)))
                base = {
                "id": str(uuid.uuid4()),
                "deal_id": deal_id,
                "company_id": company_id,
                "timestamp": ts.isoformat(),
                "thread_id": thread_id,
                "message_index": msg.get("message_index", 0),
                "direction": msg.get("direction",""),
                "sender_role": msg.get("sender_role",""),
                "in_reply_to": msg.get("in_reply_to"),
                "stage_at_send": msg.get("stage_at_send",""),
                "health_at_send": msg.get("health_at_send",""),
                "outcome": msg.get("outcome",""),
                "summary": (msg.get("summary") or summary_of(msg.get("body") or ("\n".join(msg.get("agenda",[])) + "\n" + (msg.get("notes") or ""))))
                }
                if msg["type"] == "email":
                    row = {**base, "type":"email", "subject": msg.get("subject",""), "body": msg.get("body",""), "participants":""}
                    email_rows.append(row); activities_rows.append(row)
                else:
                    body = msg.get("body") or ("Agenda:\n- " + "\n- ".join(msg.get("agenda", [])) + ("\n\nNotes:\n" + (msg.get("notes") or "") if msg.get("notes") else ""))
                    row = {**base, "type":"meeting", "subject": "Meeting", "body": body, "participants":""}
                    meeting_rows.append(row); activities_rows.append(row)
                for tr in msg.get("trackers", []):
                    tracker_rows.append({"activity_id": row["id"], "company_id": company_id, "deal_id": deal_id, "tracker": tr, "industry": th["company"]["industry"]})


        def dump(path, rows, fields):
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); [w.writerow(r) for r in rows]

        dump(os.path.join(self.out, "companies.csv"), companies_rows, FIELDS_COMPANIES)
        dump(os.path.join(self.out, "contacts.csv"), contacts_rows, FIELDS_CONTACTS)
        dump(os.path.join(self.out, "sales_reps.csv"), reps_rows, FIELDS_REPS)
        dump(os.path.join(self.out, "deals.csv"), deals_rows, FIELDS_DEALS)
        dump(os.path.join(self.out, "activities.csv"), activities_rows, FIELDS_ACTIVITIES)
        dump(os.path.join(self.out, "emails.csv"), [r for r in email_rows], FIELDS_ACTIVITIES)
        dump(os.path.join(self.out, "meetings.csv"), [r for r in meeting_rows], FIELDS_ACTIVITIES)
        dump(os.path.join(self.out, "trackers.csv"), tracker_rows, ["activity_id","company_id","deal_id","tracker","industry"])

def summary_of(text: str, n_sent: int = 2) -> str:
    if not text: return ""
    s = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(s[:n_sent])[:280]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kb", type=str, default="./kb")
    ap.add_argument("--industry", type=str, required=True)
    ap.add_argument("--companies", type=int, default=8)
    ap.add_argument("--llm", type=str, required=True, help="ollama:<model> or openai:<model>")
    ap.add_argument("--api_key", type=str, help="OpenAI key if using openai backend")
    ap.add_argument("--out", type=str, default="./out")
    ap.add_argument("--timeout", type=int, default=9000)
    ap.add_argument("--max_tokens", type=int, default=350)
    ap.add_argument("--workers", type=int, default=3, help="Parallel workers for LLM calls")
    ap.add_argument("--cache_dir", type=str, default="./.rag_cache", help="Disk cache for LLM JSON")
    args = ap.parse_args()


    llm = build_llm(args.llm, args.api_key, timeout=args.timeout, max_tokens=args.max_tokens)
    kb = KB(args.kb, args.industry)
    pipe = Pipeline(kb, llm, out=args.out+"/"+args.industry, timeout=args.timeout)


    # staged generation with context chaining
    print("Companies")
    pipe.gen_companies(n=args.companies, industry=args.industry)
    print("Contacts")
    pipe.gen_contacts(industry=args.industry, workers=args.workers, cache_dir=args.cache_dir)
    print("Deals")
    pipe.gen_deals(industry=args.industry, workers=args.workers, cache_dir=args.cache_dir)
    print("Threads")
    pipe.gen_threads(industry=args.industry, workers=args.workers, cache_dir=args.cache_dir)
    pipe.export()
    print(f"OK: generated staged dataset for industry={args.industry}. Output -> {args.out}")


if __name__ == "__main__":
    main()