SCHEMA_COMPANIES = """
    {
    "companies": [
        {"id":"uuid","name":"string","industry":"<industry>","size_label":"Small|Mid-Market|Enterprise","employees":123,"growth_stage":"Seed|Series A|Series B|Series C|Public","city":"string","country":"string"}
    ]
}
""".strip()


SCHEMA_CONTACTS = """
{
    "company_id": "uuid",
    "contacts": [
        {"id":"uuid","company_id":"uuid","full_name":"First Last","title":"string","seniority":"IC|Manager|Director|VP|C-level","email":"first.last@domain.com"}
    ]
}
""".strip()


SCHEMA_DEALS = """
{
    "company_id":"uuid",
    "deals": [
        {"id":"uuid","company_id":"uuid","owner_id":"<sales_rep_id>","stage":"Prospecting|Qualified|Demo/Presentation|Proposal|Negotiation","health":"Positive|Neutral|Negative","value":25000,"start_date":"YYYY-MM-DD","close_date":"YYYY-MM-DD"}
    ]
}
""".strip()


SCHEMA_THREAD = """
{
  "thread_id":"uuid",
  "company": {"id":"uuid","name":"string","industry":"string"},
  "deal": {"id":"uuid","stage_start":"Prospecting","health_start":"Positive|Neutral|Negative","value": 50000},
  "sequence": [
    {"type":"email|meeting","message_index":1,"ts_offset_days":0,
     "direction":"outbound|inbound","sender_role":"rep|prospect",
     "subject":"string (emails)",
     "agenda":["bullet"],"notes":"2-4 sentences (meetings)",
     "summary":"1-2 sentence summary of this message (model-written)",
     "body":"natural prose body (model-written; no headings/lists)",
     "in_reply_to": null,
     "stage_at_send":"Prospecting|Qualified|Demo/Presentation|Proposal|Negotiation",
     "health_at_send":"Positive|Neutral|Negative",
     "outcome":"quick reply|no response|held|rescheduled|no-show|accepted|declined",
     "trackers":["term1","term2"]
    }
  ]
}
""".strip()
