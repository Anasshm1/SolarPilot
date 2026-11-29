"""Sort new contacts into hot, warm and cold, so the installer calls the right people first.

Rules only, no AI: it costs nothing and the installer can understand every decision.
The answers come from 3 short questions (the demo data has them). The website asks only name, phone
and city, so its contacts get no label: a label with nothing behind it would mislead.
"""

# Short questions asked on the website, with their possible answers (French, shown as is).
QUESTIONS = {
    "owner": {"label": "Vous êtes", "options": {"yes": "Propriétaire", "no": "Locataire"}},
    "roof": {"label": "Toit ou terrasse libre ?", "options": {"yes": "Oui", "no": "Non", "unknown": "Je ne sais pas"}},
    "timing": {"label": "Quand voulez-vous installer ?",
               "options": {"now": "Dès que possible", "soon": "Dans les 3 mois",
                           "later": "Plus tard", "info": "Je me renseigne"}},
}

TIMING_POINTS = {"now": 2, "soon": 1, "later": 0, "info": -1}
HIGH_YEARLY_KWH = 3000      # big consumers save more, so they are more motivated
LOW_YEARLY_KWH = 1200       # small consumers save little


def score_lead(answers: dict, yearly_kwh: float | None = None) -> tuple[str, str]:
    """Return (temperature, reason): temperature is "hot", "warm" or "cold", or ("", "") when
    nothing is known (no answer, no consumption)."""
    if answers.get("owner") == "no":
        return "cold", "Locataire : il faut l'accord du propriétaire."
    if answers.get("roof") == "no":
        return "cold", "Pas de toit ou de terrasse libre."

    points = TIMING_POINTS.get(answers.get("timing", ""), 0)
    reasons = [QUESTIONS["timing"]["options"].get(answers.get("timing", ""), "")]
    if yearly_kwh:
        if yearly_kwh >= HIGH_YEARLY_KWH:
            points += 1
            reasons.append("forte consommation")
        elif yearly_kwh < LOW_YEARLY_KWH:
            points -= 1
            reasons.append("faible consommation")
    if answers.get("owner") == "yes":
        reasons.append("propriétaire")

    temperature = "hot" if points >= 2 else "warm" if points >= 0 else "cold"
    reason = ", ".join(r for r in reasons if r)
    if not reason:
        return "", ""
    return temperature, reason[0].upper() + reason[1:] + "."
