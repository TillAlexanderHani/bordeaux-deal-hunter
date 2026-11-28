# Bordeaux Deal Hunter

Les meilleurs prix **au départ de Bordeaux**, envoyés par **e-mail**, 100 % gratuit.
Pensé pour des voyageurs Flying Blue qui préfèrent **payer leurs billets** (ils rapportent des XP)
plutôt que d'utiliser des miles, et qui voyagent surtout en économie.

Dérivé de `skyteam-deal-hunter` (version Londres), qui reste indépendant.

## Ce que contient l'e-mail

Il n'est envoyé que s'il y a de **nouveaux** bons plans (5 au maximum). Un deal déjà envoyé ne revient que s'il baisse
d'au moins 10 % ou au bout de 14 jours.

**1. Air France · KLM · SkyTeam** (2 maximum) — allers-retours payés, uniquement sur des compagnies
SkyTeam, jusqu'à 11 mois à l'avance.
- Long-courriers (5 à 21 nuits) et moyen-courriers (2 à 10 nuits), via Paris ou Amsterdam.
- Économie en priorité : signalé quand le prix est au moins 45 % sous le prix habituel de la route
  (« prix exceptionnel » à −60 %).
- Premium et business : seulement si la réduction est forte (−50 %) **et** que le prix reste proche
  d'un billet éco (premium ≤ 1,6 fois, business ≤ 2 fois le prix éco habituel).
- XP Flying Blue gagnés (estimation), prix pour deux, lien Google Vols avec les dates déjà remplies.

**2. Escapades courtes** (2 maximum) — 1 à 3 nuits, n'importe quel jour de la semaine,
toutes compagnies, jusqu'à 4 mois, moins de 120 € et au moins 45 % sous le prix habituel. La compagnie et l'heure de départ sont vérifiées.

**3. Billet Prime exceptionnel** (1 maximum, rare) — seulement les vraies anomalies Flying Blue (prix en miles très
en dessous du plancher habituel), au départ de Bordeaux ou de Paris (TGV). Un membre Flying Blue peut
réserver un billet Prime pour un proche avec ses miles.

## Sources (gratuites)

| Rubrique | Source | Horizon |
|---|---|---|
| Cash SkyTeam | [Kiwi.com](https://mcp.kiwi.com) (MCP), filtré sur SkyTeam | 11 mois |
| Week-ends | [Skiplagged](https://mcp.skiplagged.com/mcp) (MCP) | 4 mois |
| Billets Prime | [seats.aero](https://seats.aero/mcp) (MCP, anonyme) | 60 jours |

Kiwi bloque après ~200 requêtes par jour : les destinations sont réparties sur 3 jours. Chaque route est donc
revérifiée tous les 3 jours.

## Mise en route

1. **Une adresse Gmail d'envoi** (idéalement dédiée) avec la validation en deux étapes activée, puis un
   **mot de passe d'application** : https://myaccount.google.com/apppasswords
2. Dans le dépôt GitHub (privé) : **Settings → Secrets and variables → Actions**

   | Secret | Valeur |
   |---|---|
   | `SMTP_HOST` | `smtp.gmail.com` |
   | `SMTP_USER` | l'adresse Gmail d'envoi |
   | `SMTP_PASSWORD` | le mot de passe d'application (16 caractères) |
   | `ALERT_EMAIL_TO` | les destinataires, séparés par des virgules |
   | `SMTP_FROM` (optionnel) | ex. `Coups de bambou <adresse@gmail.com>` |
   | `EMAIL_SUBJECT` (optionnel) | début de l'objet, ex. `Coup de bambou pour la famille …` (le meilleur deal est ajouté après) |
   | `EMAIL_GREETING` (optionnel) | la salutation, ex. `Michèle et Hakim` |

3. **Actions → Bordeaux deal scan → Run workflow** : coche « Envoyer le dernier e-mail généré » pour tester l'envoi,
   puis lance un scan `deep`. Ensuite, un scan tourne le lundi, le mercredi et le vendredi (5h47 UTC).

Astuce : mets d'abord **ta propre adresse** dans `ALERT_EMAIL_TO` pour valider pendant quelques jours, puis ajoute
celles de tes parents.

## Réglages (`config.toml`)

- `skyteam_cash.long` / `skyteam_cash.medium` : destinations et durées de séjour.
- `skyteam_cash.deal_ratio`, `premium_max_vs_economy`, `business_max_vs_economy` : sensibilité.
- `weekend` : destinations, jours, nuits, prix maximum, réduction minimale.
- `digest` : nombre de deals par rubrique, objet de l'e-mail, anti-doublon.

## En local

```bash
pip install -r requirements.txt
python -m dealhunter --mode deep --dry-run --all   # scan complet, écrit reports/email.html sans rien envoyer
python -m unittest discover -s tests
```
