"""Session state, navigation and login helpers shared by the screens."""
import time

import streamlit as st

from solarpilot.config import DAILY_LIMITS
from solarpilot.models import Member

# Keys used by the offer page (pages/Offer.py).
OFFER_KEYS = ("bill", "bill_hash", "edit", "saved_customer_id", "saved_offer_id", "pdf_path", "offer_customer_id")


def get(key: str, default=None):
    return st.session_state.get(key, default)


def put(key: str, value) -> None:
    st.session_state[key] = value


def reset_offer() -> None:
    """Start a new offer: clear its values and give the photo field a fresh (empty) widget."""
    for key in OFFER_KEYS:
        st.session_state.pop(key, None)
    st.session_state["offer_no"] = st.session_state.get("offer_no", 0) + 1


def start_offer(customer_id: int | None = None) -> None:
    """Open the offer page, empty, for an existing customer or a new one."""
    reset_offer()
    if customer_id is not None:
        st.session_state["offer_customer_id"] = customer_id
    st.switch_page("pages/Offer.py")


def open_customer(customer_id: int) -> None:
    st.session_state["customer_id"] = customer_id
    st.switch_page("pages/Customer.py")


@st.cache_resource(show_spinner=False)   # no element before set_page_config
def _database_ready() -> bool:
    """Create or upgrade the database once per app start."""
    from solarpilot.db.connection import get_connection
    get_connection().close()
    return True


def db():
    """This session's own SQLite connection: two people never share one, so their writes
    cannot mix (Streamlit runs each session in its own thread)."""
    from solarpilot.db.connection import connect
    _database_ready()
    if "_db" not in st.session_state:
        st.session_state["_db"] = connect()
    conn = st.session_state["_db"]
    if conn.in_transaction:            # a write that failed last run must not keep the database locked
        conn.rollback()
    return conn


# ---------- CRM login (one account per person) ----------

SESSION_HOURS = 12
_SESSION_KEYS = ("member_id", "password_stamp", "login_at", "user")


def user() -> str:
    """Name of the team member using this session ("" before login)."""
    return st.session_state.get("user", "")


def require_login(conn, settings) -> Member:
    """CRM screens only: each person logs in with their own account, and gets it back.

    Checked again on every run, so a deactivated account or a changed password closes the
    session at once; a session also ends after 12 hours. On first use, the responsable creates
    their account here. The customer space and the website never call this."""
    from solarpilot.db import repositories as repo
    member = _session_member(conn)
    if member is not None:
        repo.set_actor(member.name)
        st.session_state["user"] = member.name
        return member
    repo.set_actor("")
    from solarpilot.ui import theme
    first_use = not repo.has_accounts(conn)
    with st.container(key="login_box"):          # a centered card, like the sign-in page of any business tool
        theme.show(f'<div class="sp-login-head">{theme.LOGO}<div><div class="sp-login-name">SolarPilot</div>'
                   f'<div class="sp-muted">CRM des installateurs solaires</div></div></div>'
                   f'<div class="sp-login-title">{"Créer votre compte" if first_use else "Connexion"}</div>'
                   f'<div class="sp-muted">Espace équipe · {theme.esc(settings.company_name)}</div>')
        if reason := st.session_state.pop("logout_reason", None):
            st.info(reason)
        if first_use:
            _first_account_form(conn)
        else:
            _login_form(conn)
        theme.show(f'<div class="sp-login-foot">Session fermée automatiquement après {SESSION_HOURS} heures.</div>')
    st.stop()


def _session_member(conn) -> Member | None:
    from solarpilot.db import repositories as repo
    member_id = st.session_state.get("member_id")
    if member_id is None:
        return None
    member = repo.get_member(conn, member_id)
    if member is None or not member.active:
        end_session("Ce compte a été désactivé par le responsable.")
    elif member.password_stamp != st.session_state.get("password_stamp"):
        end_session("Le mot de passe de ce compte a été changé. Reconnectez-vous.")
    elif time.time() - st.session_state.get("login_at", 0) > SESSION_HOURS * 3600:
        end_session(f"Session terminée après {SESSION_HOURS} heures. Reconnectez-vous.")
    else:
        return member
    return None


def start_session(member: Member) -> None:
    st.session_state["member_id"] = member.id
    st.session_state["password_stamp"] = member.password_stamp
    st.session_state["login_at"] = time.time()
    st.session_state["user"] = member.name


def refresh_session(conn) -> None:
    """After changing one's own password: keep this session open (the others are closed)."""
    from solarpilot.db import repositories as repo
    member = repo.get_member(conn, st.session_state["member_id"])
    st.session_state["password_stamp"] = member.password_stamp


def end_session(reason: str = "") -> None:
    for key in _SESSION_KEYS:
        st.session_state.pop(key, None)
    if reason:
        st.session_state["logout_reason"] = reason


def _login_form(conn) -> None:
    from solarpilot.db import repositories as repo
    members = {m.id: m for m in repo.list_members(conn, active_only=True)}
    with st.form("login"):
        who = st.selectbox("Votre compte", list(members),
                           format_func=lambda i: f"{members[i].name} ({repo.ROLES[members[i].role]})")
        password = st.text_input("Mot de passe", type="password")
        if st.form_submit_button("Se connecter", type="primary", use_container_width=True):
            fails = f"login_fail:{who}"       # counted per account: other tabs or browsers do not reset it
            if repo.quota_used(conn, fails) >= DAILY_LIMITS["login_fail"]:
                st.error("Trop d'essais aujourd'hui avec ce compte. Réessayez demain.")
            else:
                member = repo.login(conn, who, password) if who is not None else None
                if member:
                    start_session(member)
                    st.rerun()
                repo.use_quota(conn, fails, DAILY_LIMITS["login_fail"])
                time.sleep(1)                 # slows down password guessing
                st.error("Mot de passe incorrect.")
    st.caption("Mot de passe oublié ? Le responsable peut vous en donner un nouveau dans Réglages > Équipe.")


def _first_account_form(conn) -> None:
    from solarpilot.db import repositories as repo
    st.caption("Première utilisation : ce compte sera celui du responsable. "
               "Vous ajouterez ensuite votre équipe dans Réglages.")
    with st.form("first_account"):
        name = st.text_input("Votre nom")
        password = st.text_input("Mot de passe (6 caractères minimum)", type="password")
        again = st.text_input("Le même mot de passe", type="password")
        if st.form_submit_button("Créer le compte", type="primary", use_container_width=True):
            if password != again:
                st.error("Les deux mots de passe sont différents.")
            else:
                try:
                    member = repo.add_first_owner(conn, name, password)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    start_session(member)
                    st.rerun()


def logout() -> None:
    end_session()
    st.switch_page("app.py")
