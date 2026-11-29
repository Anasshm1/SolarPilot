"""Build the PDF offer (one page, A4)."""
from datetime import date
from pathlib import Path

from fpdf import FPDF

from solarpilot.config import PDF_DIR
from solarpilot.models import Customer, MonthlyUsage, OfferResult, Settings
from solarpilot.formatting import format_dt

MONTHS = ["Jan", "Fév", "Mar", "Avr", "Mai", "Juin", "Juil", "Août", "Sep", "Oct", "Nov", "Déc"]
ORANGE = (230, 126, 34)


def _t(text) -> str:
    """Built-in PDF fonts are Latin-1 only: replace other characters (e.g. Arabic)."""
    return str(text).encode("latin-1", "replace").decode("latin-1")


def build_offer_pdf(customer: Customer, usage: MonthlyUsage, options: list[OfferResult],
                    settings: Settings, chosen: int = -1, out_dir: Path = PDF_DIR) -> Path:
    best = options[chosen]
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()

    # Header
    if settings.logo_path and Path(settings.logo_path).exists():
        pdf.image(settings.logo_path, x=10, y=10, h=18)
        pdf.set_x(35)
    pdf.set_font("helvetica", "B", 16)
    pdf.cell(0, 8, _t(settings.company_name), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 10)
    pdf.cell(0, 6, _t(f"{settings.phone}    Devis du {date.today():%d/%m/%Y}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.set_font("helvetica", "B", 13)
    pdf.cell(0, 8, _t("Devis d'installation photovoltaïque"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 10)
    pdf.multi_cell(0, 5, _t(f"Client : {customer.name}\nAdresse : {customer.address}\n"
                            f"Référence STEG : {customer.steg_ref}"))
    pdf.ln(3)

    # Key figures
    pdf.set_fill_color(*ORANGE)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("helvetica", "B", 12)
    years = f"{best.payback_years:.1f}".replace(".", ",")
    pdf.cell(95, 12, _t(f"Économie : {format_dt(best.monthly_savings_dt)} / mois"), fill=True, align="C")
    pdf.cell(95, 12, _t(f"Rentabilisé en {years} ans"), fill=True, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(4)

    # Options table
    pdf.set_font("helvetica", "B", 10)
    headers = ["Couverture", "Panneaux", "kWc", "Prix", "Subvention", "Reste à payer", "Économie/mois"]
    widths = [22, 20, 18, 32, 30, 34, 34]
    for h, w in zip(headers, widths):
        pdf.cell(w, 8, _t(h), border=1, align="C")
    pdf.ln()
    pdf.set_font("helvetica", "", 9)
    for i, o in enumerate(options):
        bold = "B" if o is best else ""
        pdf.set_font("helvetica", bold, 9)
        row = [f"{o.option.coverage:.0%}", o.option.panels, f"{o.option.kwp:.2f}".replace(".", ","),
               format_dt(o.price_dt), format_dt(o.subsidy_dt), format_dt(o.net_price_dt),
               format_dt(o.monthly_savings_dt)]
        for value, w in zip(row, widths):
            pdf.cell(w, 7, _t(value), border=1, align="C")
        pdf.ln()
    pdf.ln(5)

    # Monthly consumption vs production chart (simple bars)
    pdf.set_font("helvetica", "B", 11)
    pdf.cell(0, 7, _t("Consommation estimée par mois (kWh)"), new_x="LMARGIN", new_y="NEXT")
    top, height, left, bar_w = pdf.get_y() + 2, 45, 15, 14
    peak = max(usage.kwh) or 1
    pdf.set_fill_color(*ORANGE)
    pdf.set_font("helvetica", "", 7)
    for m, kwh in enumerate(usage.kwh):
        h = height * kwh / peak
        x = left + m * (bar_w + 1.5)
        pdf.rect(x, top + height - h, bar_w, h, style="F")
        pdf.text(x + 1, top + height + 4, _t(MONTHS[m]))
        pdf.text(x + 1, top + height - h - 1, f"{kwh:.0f}")
    pdf.set_y(top + height + 8)

    pdf.set_font("helvetica", "", 8)
    pdf.multi_cell(0, 4, _t(
        f"Consommation annuelle estimée : {sum(usage.kwh):.0f} kWh, à partir d'une facture STEG. "
        "Économies calculées avec les tarifs STEG en vigueur et la compensation des surplus. "
        "La subvention PROSOL est une estimation, sous réserve d'acceptation du dossier par l'ANME et la STEG. "
        "Devis valable 30 jours."))

    out_dir.mkdir(parents=True, exist_ok=True)
    safe = "".join(ch for ch in customer.name if ch.isalnum())[:30] or "client"
    path = out_dir / f"devis_{customer.id or 0}_{safe}_{date.today():%Y%m%d}.pdf"
    pdf.output(str(path))
    return path
