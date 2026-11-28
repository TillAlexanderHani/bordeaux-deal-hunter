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

log = logging.getLogger(__name__)

# Sections are chosen by WHO flies (the parents care about Flying Blue vs low-cost), not by data source.
SECTIONS = [
    ("skyteam", "Avec Air France · KLM", "Billets payés : ils rapportent des miles et des XP Flying Blue."),
    ("lowcost", "Petits prix low-cost", "easyJet, Volotea, Ryanair… Très bon marché, mais sans miles et bagage en supplément."),
    ("miles", "Avec les miles Flying Blue", "Rare. Un billet Prime peut être réservé pour un proche avec ses miles."),
]
BADGE = {"skyteam": ("#e7eefc", "#0b3d91"), "lowcost": ("#fdf0e6", "#9a4a12"), "miles": ("#e8f5ee", "#1d6b45")}
INK, MUTED, LINE, BG, CARD, BUTTON, HOT = "#1a2030", "#4a5365", "#dfe3ea", "#f2f4f7", "#ffffff", "#0b3d91", "#b3261e"
FONT = "Georgia,'Times New Roman',serif"
SANS = "-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"


def _date(now: dt.datetime) -> str:
    return f"{JOURS_LONG[now.weekday()]} {now.day} {MOIS_LONG[now.month - 1]} {now.year}"


JOURS_LONG = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS_LONG = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
             "novembre", "décembre"]


def _esc(x: str) -> str:
    return html.escape(x, quote=False)


def _money(x: float) -> str:
    return f"{x:,.0f}".replace(",", "\u202f")


def group(deals: dict[str, list[Deal]]) -> dict[str, list[Deal]]:
    out: dict[str, list[Deal]] = {"skyteam": [], "lowcost": [], "miles": []}
    for sec in ("cash", "weekend", "awards"):
        for d in deals.get(sec) or []:
            out[d.badge_kind if d.badge_kind in out else "lowcost"].append(d)
    return out


def _card(d: Deal, travellers: int) -> str:
    first, rest = (d.lines[0], d.lines[1:]) if d.lines else ("", [])
    hot = first.startswith("Prix exceptionnel") or first.startswith("Anomalie")
    first = first.replace("Prix exceptionnel — ", "").replace("Anomalie — ", "")
    price, _, detail = first.partition(" (")
    detail = detail.rstrip(")")
    bg, fg = BADGE.get(d.badge_kind, BADGE["lowcost"])
    badge = (f'<div style="font-family:{SANS};font-size:14px;font-weight:600;color:{fg};background:{bg};'
             f'border-radius:6px;padding:6px 10px;margin-bottom:12px">{_esc(d.badge)}</div>' if d.badge else "")
    hot_tag = (f'<div style="font-family:{SANS};font-size:14px;font-weight:700;color:{HOT};margin-bottom:4px">'
               f'Prix exceptionnel</div>' if hot else "")
    both = (f'<div style="font-family:{SANS};font-size:16px;color:{INK};margin-top:2px">soit '
            f'<b>{_money(d.price_eur * travellers)} € pour vous deux</b></div>'
            if d.price_eur and travellers > 1 else "")
    rows = "".join(f'<div style="font-family:{SANS};font-size:16px;color:{MUTED};line-height:1.5;margin-top:6px">'
                   f'{_esc(x)}</div>' for x in rest if x)
    buttons = "".join(
        f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin-top:16px"><tr><td '
        f'style="background:{BUTTON};border-radius:8px"><a href="{html.escape(u)}" style="display:inline-block;'
        f'font-family:{SANS};font-size:17px;font-weight:600;color:#ffffff;text-decoration:none;padding:13px 22px">'
        f'{_esc(lbl)}</a></td></tr></table>' for lbl, u in d.links if u)
    return (f'<tr><td style="background:{CARD};border:1px solid {LINE};border-radius:12px;padding:22px 22px 24px">'
            f'{badge}{hot_tag}<div style="font-family:{FONT};font-size:22px;font-weight:700;color:{INK};'
            f'line-height:1.25">{_esc(d.title)}</div>'
            f'<div style="font-family:{SANS};font-size:30px;font-weight:800;color:{INK};margin-top:10px">{_esc(price)}</div>'
            f'{both}<div style="font-family:{SANS};font-size:15px;color:{MUTED};margin-top:4px">{_esc(detail)}</div>'
            f'{rows}{buttons}</td></tr><tr><td style="height:16px"></td></tr>')


def render(deals: dict[str, list[Deal]], now: dt.datetime, greeting: str = "", travellers: int = 2,
           title: str = "Les bons plans au départ de Bordeaux") -> tuple[str, str]:
    """Returns (html, plain text)."""
    groups = group(deals)
    total = sum(map(len, groups.values()))
    hello = f"Bonjour {greeting}," if greeting else "Bonjour,"
    intro = (f"Voici {'un bon plan repéré' if total == 1 else f'{total} bons plans repérés'} au départ de Bordeaux. "
             "Les prix changent vite : si l'un d'eux vous plaît, regardez-le dans la journée.")
    parts, text = [], [hello, "", intro, ""]
    for key, name, sub in SECTIONS:
        items = groups[key]
        if not items:
            continue
        parts.append(f'<tr><td style="padding:26px 2px 10px"><div style="font-family:{FONT};font-size:24px;'
                     f'font-weight:700;color:{INK}">{_esc(name)}</div><div style="font-family:{SANS};font-size:16px;'
                     f'color:{MUTED};margin-top:4px;line-height:1.45">{_esc(sub)}</div></td></tr>')
        parts += [_card(d, travellers) for d in items]
        text += [name.upper(), sub, ""]
        for d in items:
            text += [d.title, d.badge, *[x for x in d.lines if x]]
            if d.price_eur and travellers > 1:
                text.append(f"soit {_money(d.price_eur * travellers)} € pour vous deux")
            text += [f"{lbl} : {u}" for lbl, u in d.links if u] + [""]
    how = ("Comment faire : cliquez sur le bouton. Google Vols s'ouvre avec les dates déjà remplies. Choisissez "
           "le vol, puis « Réserver » : vous arrivez sur le site de la compagnie (Air France, easyJet…). "
           "Le prix indiqué est le tarif le plus bas, souvent sans bagage en soute.")
    foot = f"Prix par personne, relevés le {_date(now)}."
    body = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{_esc(title)}</title></head>
<body style="margin:0;padding:0;background:{BG}">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{BG}">
<tr><td align="center" style="padding:28px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:620px">
<tr><td style="padding:0 2px">
<div style="font-family:{SANS};font-size:15px;color:{MUTED}">{_esc(_date(now))}</div>
<div style="font-family:{FONT};font-size:30px;font-weight:700;color:{INK};margin-top:6px;line-height:1.2">{_esc(title)}</div>
<div style="font-family:{SANS};font-size:18px;color:{INK};margin-top:18px">{_esc(hello)}</div>
<div style="font-family:{SANS};font-size:18px;color:{INK};margin-top:8px;line-height:1.5">{_esc(intro)}</div>
</td></tr>
{''.join(parts)}
<tr><td style="padding:10px 2px 0;border-top:1px solid {LINE}">
<div style="font-family:{SANS};font-size:16px;color:{INK};line-height:1.55;margin-top:14px">{_esc(how)}</div>
<div style="font-family:{SANS};font-size:14px;color:{MUTED};margin-top:12px">{_esc(foot)}</div>
</td></tr>
</table></td></tr></table></body></html>"""
    text += [how, "", foot]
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
