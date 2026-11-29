"""WhatsApp messages and links. WhatsApp is used through free wa.me links (no paid API):
the installer taps the button, WhatsApp opens with the message ready, the installer sends it."""
from urllib.parse import quote

from solarpilot.core import stages
from solarpilot.formatting import clean_phone, first_name, format_dt
from solarpilot.models import Customer, OfferResult, Settings
from solarpilot.network import public_base_url


def space_link(customer: Customer) -> str:
    """Private link to the customer space (the token is the only key: never show it to others)."""
    return f"{public_base_url()}/Client?t={customer.token}"


def offer_message(customer: Customer, result: OfferResult, settings: Settings, published: bool) -> str:
    """Short devis summary for WhatsApp (French). The space link only once the devis is published there:
    before that, the customer would find an empty space."""
    o = result.option
    years = f"{result.payback_years:.1f}".replace(".", ",")
    lines = [f"Bonjour {first_name(customer.name)},",
             "Voici notre devis pour votre installation solaire :",
             f"- {o.panels} panneaux, {o.kwp:.2f} kWc".replace(".", ","),
             f"- Prix : {format_dt(result.price_dt)}",
             f"- Subvention PROSOL estimée : {format_dt(result.subsidy_dt)}",
             f"- Reste à payer : {format_dt(result.net_price_dt)}",
             f"- Économie estimée : {format_dt(result.monthly_savings_dt)} par mois",
             f"- Rentabilisé en {years} ans environ"]
    if published and customer.token:
        lines.append(f"Votre devis et vos questions : {space_link(customer)}")
    lines.append(f"{settings.company_name} {settings.phone}".strip())
    return "\n".join(lines)


def followup_message(customer: Customer, settings: Settings, published: bool) -> str:
    """Reminder about the devis; the space link only once the devis is published there."""
    link = f" Votre devis est aussi ici : {space_link(customer)}" if published and customer.token else ""
    return (f"Bonjour {first_name(customer.name)}, avez-vous pu regarder notre devis pour les "
            f"panneaux solaires ? Je reste disponible pour vos questions.{link} {settings.company_name}")


def stage_message(customer: Customer) -> str:
    """Message for the customer's current stage ('' when the stage has none)."""
    return stages.stage_message(customer.status, first_name(customer.name), space_link(customer))


def space_code(customer: Customer) -> str:
    """Code typed to open the customer space: the last 4 digits of the phone ("" = no phone, link only)."""
    digits = "".join(ch for ch in customer.phone or "" if ch.isdigit())
    return digits[-4:] if len(digits) >= 4 else ""


def space_message(customer: Customer, settings: Settings) -> str:
    code = " Code d'accès : les 4 derniers chiffres de votre numéro de téléphone." if space_code(customer) else ""
    return (f"Bonjour {first_name(customer.name)}, suivez votre projet solaire, envoyez vos "
            f"documents et posez vos questions ici : {space_link(customer)}{code} "
            f"— {settings.company_name}")


def _international(phone: str) -> str:
    """Digits with the country code: '22 123 456', '+216 22 123 456', '00216 22 123 456' -> '21622123456'.
    A number from another country keeps its digits, without a leading 00."""
    if local := clean_phone(phone):
        return "216" + local
    digits = "".join(ch for ch in phone if ch.isdigit())
    return digits[2:] if digits.startswith("00") else digits


def tel_link(phone: str) -> str:
    """Link that opens the phone's dialer."""
    return f"tel:+{_international(phone)}"


def wa_link(phone: str, message: str) -> str:
    """wa.me link with the message filled in."""
    return f"https://wa.me/{_international(phone)}?text={quote(message)}"
