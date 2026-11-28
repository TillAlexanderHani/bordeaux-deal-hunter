"""HTML e-mail for the parents: few deals, big prices, one button each. Inline CSS only
(e-mail clients ignore <style> blocks), table layout, 600 px wide, readable on a phone."""
from __future__ import annotations

import datetime as dt
import html
import logging
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from .models import Deal
from .names import JOURS, MOIS

log = logging.getLogger(__name__)

SECTIONS = [
    ("cash", "Méga deals Air France · KLM · SkyTeam",
     "Billets payés : ils rapportent des XP et des miles Flying Blue."),
    ("weekend", "Week-ends depuis Bordeaux",
     "2 ou 3 nuits, toutes compagnies (low-cost compris), bien en dessous du prix habituel."),
    ("awards", "Billet Prime exceptionnel",
     "Rare. Un membre Flying Blue peut réserver un billet Prime pour un proche avec ses miles."),
]

INK, MUTED, LINE, BG, CARD, ACCENT, HOT = "#1d2433", "#5b6475", "#e3e7ee", "#f3f5f9", "#ffffff", "#0b3d91", "#c0392b"
FONT = "-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif"


def _date(now: dt.datetime) -> str:
    return f"{JOURS[now.weekday()]} {now.day} {MOIS[now.month - 1]} {now.year}"


def _esc(x: str) -> str:
    return html.escape(x, quote=False)


def _card(d: Deal) -> str:
    first, rest = (d.lines[0], d.lines[1:]) if d.lines else ("", [])
    hot = first.startswith("Erreur de prix") or first.startswith("Anomalie")
    badge = (f'<div style="display:inline-block;background:{HOT};color:#fff;font-size:11px;font-weight:700;'
             f'letter-spacing:.04em;padding:3px 8px;border-radius:4px;margin-bottom:8px">PRIX EXCEPTIONNEL</div><br>'
             if hot else "")
    first = first.replace("Erreur de prix probable — ", "").replace("Anomalie — ", "")
    price, _, detail = first.partition(" (")
    detail = f"({detail}" if detail else ""
    rows = "".join(f'<div style="font-size:14px;color:{MUTED};line-height:1.5">{_esc(x)}</div>' for x in rest if x)
    buttons = "".join(
        f'<a href="{html.escape(u)}" style="display:inline-block;background:{ACCENT};color:#ffffff;'
        f'text-decoration:none;font-size:14px;font-weight:600;padding:9px 16px;border-radius:6px;'
        f'margin:10px 8px 0 0">{_esc(lbl)}</a>' for lbl, u in d.links if u)
    return (f'<tr><td style="background:{CARD};border:1px solid {LINE};border-radius:10px;padding:18px 20px">'
            f'{badge}<div style="font-size:17px;font-weight:700;color:{INK};line-height:1.3">{_esc(d.title)}</div>'
            f'<div style="font-size:24px;font-weight:800;color:{INK};margin:6px 0 2px">{_esc(price)}</div>'
            f'<div style="font-size:14px;color:{MUTED};margin-bottom:6px">{_esc(detail)}</div>'
            f'{rows}{buttons}</td></tr><tr><td style="height:12px"></td></tr>')


def render(deals: dict[str, list[Deal]], now: dt.datetime, subject: str) -> tuple[str, str]:
    """Returns (html, plain text)."""
    total = sum(map(len, deals.values()))
    parts, text = [], [f"{subject} — {_date(now)}", ""]
    for key, title, sub in SECTIONS:
        items = deals.get(key) or []
        if not items:
            continue
        parts.append(f'<tr><td style="padding:18px 4px 8px"><div style="font-size:13px;font-weight:700;'
                     f'letter-spacing:.06em;text-transform:uppercase;color:{ACCENT}">{_esc(title)}</div>'
                     f'<div style="font-size:13px;color:{MUTED};margin-top:2px">{_esc(sub)}</div></td></tr>')
        parts += [_card(d) for d in items]
        text += [title.upper(), ""]
        for d in items:
            text += [d.title, *[x for x in d.lines if x], *[f"{lbl} : {u}" for lbl, u in d.links if u], ""]
    intro = (f"{total} bon{'s' if total > 1 else ''} plan{'s' if total > 1 else ''} repéré{'s' if total > 1 else ''} "
             f"au départ de Bordeaux." if total else "Rien d'exceptionnel cette fois-ci.")
    foot = ("Prix par personne, trouvés le " + _date(now) + ". Ils changent vite : vérifiez sur airfrance.fr, "
            "klm.fr ou le site de la compagnie avant de réserver. Pour les billets Prime, vérifiez la "
            "disponibilité sur airfrance.fr avant de dépenser des miles.")
    body = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{_esc(subject)}</title></head>
<body style="margin:0;padding:0;background:{BG};font-family:{FONT}">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{BG}">
<tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px">
<tr><td style="padding:0 4px 4px">
<div style="font-size:12px;color:{MUTED}">{_esc(_date(now))}</div>
<div style="font-size:24px;font-weight:800;color:{INK};margin-top:2px">{_esc(subject)}</div>
<div style="font-size:15px;color:{MUTED};margin-top:6px">{_esc(intro)}</div>
</td></tr>
{''.join(parts)}
<tr><td style="padding:16px 4px 0;font-size:12px;color:{MUTED};line-height:1.5;border-top:1px solid {LINE}">{_esc(foot)}</td></tr>
</table></td></tr></table></body></html>"""
    text += [intro, "", foot]
    return body, "\n".join(text)


def send(subject: str, html_body: str, text_body: str) -> bool:
    host, user, pwd, to = (os.getenv(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "ALERT_EMAIL_TO"))
    if not all((host, user, pwd, to)):
        log.info("E-mail not configured (SMTP_HOST / SMTP_USER / SMTP_PASSWORD / ALERT_EMAIL_TO)")
        return False
    recipients = [x.strip() for x in to.split(",") if x.strip()]
    msg = MIMEMultipart("alternative")
    msg["Subject"], msg["From"], msg["To"] = subject, os.getenv("SMTP_FROM", user), ", ".join(recipients)
    msg.attach(MIMEText(text_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))
    try:
        with smtplib.SMTP_SSL(host, int(os.getenv("SMTP_PORT") or 465), timeout=30) as s:
            s.login(user, pwd)
            s.send_message(msg, to_addrs=recipients)
        log.info("E-mail sent to %d recipient(s)", len(recipients))
        return True
    except Exception as e:  # noqa: BLE001
        log.warning("E-mail failed: %s", e)
        return False
