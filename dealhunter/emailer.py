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

from . import links as L
from .models import Deal

log = logging.getLogger(__name__)

# Sections are chosen by WHO flies (the parents care about Flying Blue vs low-cost), not by data source.
SECTIONS = [
    ("skyteam", "Avec Air France · KLM", "Billets payés : ils rapportent des miles et des XP Flying Blue."),
    ("lowcost", "Petits prix low-cost", "easyJet, Volotea, Ryanair… Très bon marché, mais sans miles Flying Blue et avec le bagage en supplément."),
    ("miles", "Avec les miles Flying Blue", "Rare. Un billet Prime peut être réservé pour un proche avec ses miles."),
]
BADGE = {"skyteam": ("#e7eefc", "#0b3d91"), "lowcost": ("#fdf0e6", "#9a4a12"), "miles": ("#e8f5ee", "#1d6b45")}
INK, MUTED, LINE, BG, CARD, BUTTON, HOT = "#1a2030", "#4a5365", "#dfe3ea", "#f2f4f7", "#ffffff", "#0b3d91", "#b3261e"
DEST = "#0b5cad"   # the destination stands out in every card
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


def _hotels_block(h: dict | None, travellers: int, stay: tuple | None = None) -> str:
    if not h or not h.get("picks"):
        return ""
    head = "Où dormir pas cher (notes des voyageurs)"
    if h.get("deal") and h.get("avg3"):
        head += f" · nettement sous le prix moyen d'un 3 étoiles ici (~{_money(h['avg3'])} € la nuit)"
    rows = "".join(
        f'<div style="margin-top:3px">• <a href="{html.escape(_booking(p, stay, travellers))}" style="color:{INK};text-decoration:underline">'
        f'{_esc(p["name"])}</a> — {str(p["rating"]).replace(".", ",")}/10 ({_money(p["reviews"])} avis), '
        f'{_money(p["night"])} € la nuit pour {"vous deux" if travellers == 2 else str(travellers) + " personnes"}'
        + (f', à {str(p["km"]).replace(".", ",")} km du centre' if p.get("km") is not None else "") + '</div>'
        for p in h["picks"])
    return (f'<div style="font-family:{SANS};font-size:13px;color:{MUTED};line-height:1.45;margin-top:16px;'
            f'padding-top:12px;border-top:1px dashed {LINE}"><div style="font-weight:600;color:{INK}">{_esc(head)}</div>'
            f'{rows}</div>')


def _booking(p: dict, stay: tuple | None, travellers: int) -> str:
    if not stay:
        return p.get("url", "")
    where = p.get("where") or ""
    return L.booking_hotels(where, stay[0], stay[1], travellers, hotel=p["name"])


def _title(d: Deal, home: str) -> str:
    """'Vienne' big and coloured, 'depuis Bordeaux · Économie' small."""
    head, _, rest = d.title.partition(" · ")
    dest = head.split(" ⇄ ")[-1].split(" → ")[-1]
    origin = head.split(" ⇄ ")[0].split(" → ")[0] if (" ⇄ " in head or " → " in head) else home
    small = f"depuis {origin}" + (f" · {rest}" if rest else "")
    return (f'<div style="margin-top:10px"><span style="font-family:{FONT};font-size:24px;font-weight:700;'
            f'color:{DEST}">{_esc(dest)}</span> <span style="font-family:{SANS};font-size:14px;color:{MUTED}">'
            f'{_esc(small)}</span></div>')


def _card(d: Deal, travellers: int, home: str = "Bordeaux") -> str:
    first, rest = (d.lines[0], d.lines[1:]) if d.lines else ("", [])
    hot = first.startswith("Prix exceptionnel") or first.startswith("Anomalie")
    first = first.replace("Prix exceptionnel — ", "").replace("Anomalie — ", "")
    price, _, detail = first.partition(" (")
    detail = detail[:-1] if detail.endswith(")") else detail
    bg, fg = BADGE.get(d.badge_kind, BADGE["lowcost"])
    badge = (f'<span style="font-family:{SANS};font-size:12px;font-weight:600;color:{fg};background:{bg};'
             f'border-radius:4px;padding:3px 8px">{_esc(d.badge)}</span>' if d.badge else "")
    hot_tag = (f' <span style="font-family:{SANS};font-size:12px;font-weight:700;color:{HOT}">· prix rarement vu</span>'
               if hot else "")
    both = (f' <span style="font-weight:400;color:{MUTED};font-size:15px">· {_money(d.price_eur * travellers)} € pour vous deux</span>'
            if d.price_eur and travellers > 1 else "")
    rows = "".join(f'<div style="font-family:{SANS};font-size:15px;color:{MUTED};line-height:1.5;margin-top:4px">'
                   f'{_esc(x)}</div>' for x in rest if x)
    buttons = "".join(
        f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin-top:14px"><tr><td '
        f'style="background:{BUTTON};border-radius:6px"><a href="{html.escape(u)}" style="display:inline-block;'
        f'font-family:{SANS};font-size:15px;font-weight:600;color:#ffffff;text-decoration:none;padding:10px 18px">'
        f'{_esc(lbl)}</a></td></tr></table>' for lbl, u in d.links if u)
    alt = (f'<div style="font-family:{SANS};font-size:13px;color:{MUTED};margin-top:6px">ou directement sur '
           f'<a href="{html.escape(d.alt[1])}" style="color:{BUTTON}">{_esc(d.alt[0])}</a></div>' if d.alt else "")
    return (f'<tr><td style="background:{CARD};border:1px solid {LINE};border-radius:10px;padding:18px 20px 20px">'
            f'<div>{badge}{hot_tag}</div>{_title(d, home)}'
            f'<div style="font-family:{SANS};font-size:22px;font-weight:700;color:{INK};margin-top:6px">{_esc(price)}{both}</div>'
            f'<div style="font-family:{SANS};font-size:14px;color:{MUTED};margin-top:2px">{_esc(detail)}</div>'
            f'{rows}{buttons}{alt}{_hotels_block(d.hotels, travellers, _stay(d))}</td></tr>'
            f'<tr><td style="height:14px"></td></tr>')


def _stay(d: Deal):
    m = d.meta or {}
    try:
        return dt.date.fromisoformat(m["checkin"]), dt.date.fromisoformat(m["checkout"])
    except (KeyError, ValueError):
        return None


def render(deals: dict[str, list[Deal]], now: dt.datetime, greeting: str = "", travellers: int = 2,
           title: str = "Les coups de bambou de la semaine", home: str = "Bordeaux") -> tuple[str, str]:
    """Returns (html, plain text)."""
    groups = group(deals)
    total = sum(map(len, groups.values()))
    hello = f"Bonjour {greeting}," if greeting else "Bonjour,"
    intro = ("Voici " + ("le petit coup de bambou repéré" if total == 1 else f"les {total} coups de bambou repérés")
             + " au départ de Bordeaux. Les prix bougent vite : si quelque chose vous tente, mieux vaut regarder "
               "dans la journée.")
    parts, text = [], [hello, "", intro, ""]
    for key, name, sub in SECTIONS:
        items = groups[key]
        if not items:
            continue
        parts.append(f'<tr><td style="padding:22px 2px 10px"><div style="font-family:{FONT};font-size:19px;'
                     f'font-weight:700;color:{INK}">{_esc(name)}</div><div style="font-family:{SANS};font-size:14px;'
                     f'color:{MUTED};margin-top:3px;line-height:1.45">{_esc(sub)}</div></td></tr>')
        parts += [_card(d, travellers, home) for d in items]
        text += [name.upper(), sub, ""]
        for d in items:
            text += [d.title, d.badge, *[x for x in d.lines if x]]
            if d.price_eur and travellers > 1:
                text.append(f"{_money(d.price_eur * travellers)} € pour vous deux")
            text += [f"{lbl} : {u}" for lbl, u in d.links if u]
            if d.alt:
                text.append(f"ou directement sur {d.alt[0]} : {d.alt[1]}")
            if d.hotels and d.hotels.get("picks"):
                text.append("Où dormir : " + " ; ".join(f"{p['name']} {p['rating']}/10, {_money(p['night'])} €/nuit"
                                                       for p in d.hotels["picks"]))
            text.append("")
    summary = " · ".join(
        f"{d.title.split(' · ')[0].split(' ⇄ ')[-1].split(' → ')[-1]} {_money(d.price_eur)} €"
        for key, _, _ in SECTIONS for d in groups[key] if d.price_eur)
    bye = "Bons voyages !"
    foot = f"Prix par personne, relevés le {_date(now)}. Tarifs les plus bas, souvent sans bagage en soute."
    body = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{_esc(title)}</title></head>
<body style="margin:0;padding:0;background:{BG}">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{BG}">
<tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px">
<tr><td style="padding:0 2px">
<div style="font-family:{SANS};font-size:13px;color:{MUTED}">{_esc(_date(now))}</div>
<div style="font-family:{FONT};font-size:26px;font-weight:700;color:{INK};margin-top:4px;line-height:1.2">{_esc(title)}</div>
<div style="font-family:{SANS};font-size:16px;color:{INK};margin-top:16px">{_esc(hello)}</div>
<div style="font-family:{SANS};font-size:16px;color:{INK};margin-top:6px;line-height:1.55">{_esc(intro)}</div>
{f'<div style="font-family:{SANS};font-size:15px;font-weight:600;color:{DEST};margin-top:10px">{_esc(summary)}</div>' if summary else ''}
</td></tr>
{''.join(parts)}
<tr><td style="padding:8px 2px 0;border-top:1px solid {LINE}">
<div style="font-family:{FONT};font-size:17px;color:{INK};margin-top:14px">{_esc(bye)}</div>
<div style="font-family:{SANS};font-size:12px;color:{MUTED};margin-top:10px">{_esc(foot)}</div>
</td></tr>
</table></td></tr></table></body></html>"""
    if summary:
        text.insert(3, summary)
    text += [bye, "", foot]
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
