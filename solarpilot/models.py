"""Dataclasses shared by all modules."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime


# Values read from a STEG bill, in the order of the bill reader's JSON answer.
BILL_FIELDS = ["steg_ref", "customer_name", "address", "period_start", "period_end",
               "months", "electricity_kwh", "power_kva", "amount_to_pay_dt"]


@dataclass
class Field:
    """One value read by the AI. `uncertain` fields are highlighted on the Check step."""
    value: str | float | int | None = None
    uncertain: bool = False


@dataclass
class BillData:
    is_steg_bill: bool = False
    complete: bool = False           # reference, period, kWh and amount are all visible
    estimated_reading: bool = False  # "Facture estimative": the STEG did not read the meter
    steg_ref: Field = field(default_factory=Field)
    customer_name: Field = field(default_factory=Field)
    address: Field = field(default_factory=Field)
    period_start: Field = field(default_factory=Field)      # YYYY-MM-DD
    period_end: Field = field(default_factory=Field)
    months: Field = field(default_factory=Field)
    electricity_kwh: Field = field(default_factory=Field)
    power_kva: Field = field(default_factory=Field)
    amount_to_pay_dt: Field = field(default_factory=Field)

    @classmethod
    def empty(cls) -> BillData:
        """Blank bill for manual entry."""
        return cls()

    @classmethod
    def from_json(cls, data: dict) -> BillData:
        """Build from the bill reader's JSON answer."""
        uncertain = set(data.get("uncertain_fields") or [])
        values = {name: Field(data.get(name), name in uncertain) for name in BILL_FIELDS}
        return cls(is_steg_bill=bool(data.get("is_steg_bill")), complete=bool(data.get("complete")),
                   estimated_reading=bool(data.get("estimated_reading")), **values)


@dataclass
class MonthlyUsage:
    kwh: list[float]                 # 12 values, January -> December


@dataclass
class SystemOption:
    coverage: float                  # 0.5, 0.8, 1.0
    kwp: float
    panels: int
    production_kwh: float


@dataclass
class OfferResult:
    option: SystemOption
    price_dt: float
    subsidy_dt: float
    net_price_dt: float
    monthly_savings_dt: float
    payback_years: float


@dataclass
class Settings:
    company_name: str
    phone: str
    logo_path: str | None
    region: str
    panel_watt: int
    price_per_kwp_dt: float
    margin: float
    advisor_name: str = ""           # name shown to customers in their space
    site_tagline: str = ""           # website texts
    site_about: str = ""
    site_zone: str = ""
    site_photos: list[str] = field(default_factory=list)  # photos of installations on the website
    site_color: str = "#F97316"      # website main color (buttons, titles)
    site_color2: str = "#1F2937"     # website second color (top banner, footer)
    site_years: int = 0              # years of work shown on the website (0: hidden)
    site_services: str = ""          # one per line: "Title : description"
    site_steps: str = ""             # how we work, one step per line: "Title : description"
    ai_document_check: bool = False  # documents sent by customers are checked by the AI


@dataclass
class Member:
    """A person of the installer's team, with their own login (the team list is the accounts)."""
    id: int
    name: str
    role: str                        # owner (responsable: everything) | sales (commercial)
    active: bool = True
    company_id: int = 1
    password_stamp: str = ""         # changes with the password: older sessions are closed

    @property
    def is_owner(self) -> bool:
        return self.role == "owner"


@dataclass
class Customer:
    id: int | None
    name: str
    phone: str
    address: str
    steg_ref: str
    region: str
    status: str = "offer_sent"       # a key of solarpilot.core.stages
    lost_reason: str | None = None
    notes: str = ""
    last_contact_at: datetime | None = None
    created_at: datetime | None = None
    token: str = ""                  # secret of the customer space link
    salesperson: str = ""
    source: str = ""                 # Site web, Facebook, ...
    temperature: str = ""            # hot | warm | cold (website contacts)
    temperature_reason: str = ""
    lead_answers: dict = field(default_factory=dict)   # answers given on the website
    next_action: str = ""
    next_action_date: date | None = None
    stage_since: datetime | None = None
    company_id: int = 1              # every record belongs to one installer company


@dataclass
class DocumentCheck:
    doc_type: str                    # a key of solarpilot.core.documents.DOC_LABELS
    status: str                      # ok | warning (to check) | rejected | missing
    notes: str = ""


@dataclass
class LLMResponse:
    text: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_s: float
    served_model: str = ""           # model that answered (can differ after a fallback)
    fallback_used: bool = False
