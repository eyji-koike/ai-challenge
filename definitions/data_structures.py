from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List


@dataclass
class Company:
    id: str
    name: str
    industry: str
    size_label: str
    employees: int
    growth_stage: str
    city: str
    country: str


@dataclass
class Contact:
    id: str
    company_id: str
    full_name: str
    title: str
    seniority: str
    email: str


@dataclass
class SalesRep:
    id: str
    full_name: str
    tier: str # Top / Good / Average / Underperformer


@dataclass
class Deal:
    id: str
    company_id: str
    owner_id: str # SalesRep
    stage: str
    health: str
    value: int
    start_date: datetime
    close_date: Optional[datetime]


@dataclass
class Activity:
    id: str
    deal_id: str
    company_id: str
    type: str # email/meeting
    timestamp: datetime
    subject: str
    body: str
    participants: List[str] # emails
    outcome: str