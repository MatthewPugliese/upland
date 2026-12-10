# Public UplandScope — plan

Last updated: 2026-12-10.

UplandScope already runs on the tower at `http://192.168.1.32:8080`. The pages that help a player are built. This plan opens a read-only slice of them to other players, and asks for support the game already knows how to do: Send UPX to `pugs08`, or stake Sparklet on a build that is short.

Support is a footer. It is not a business. UPX cannot be cashed out. Staked Sparklet returns to the other player when the build finishes, so a stake is build speed, not a gift of the token. A few regular users may send something. Most will not.

## Read these before changing the UI

Do this at the start of the implementation session, before editing `webapp/templates/` or `webapp/static/style.css`.

1. **Ponytail.** Lazy-senior mode: the smallest change that does the job. Install in Grok with `grok plugin install DietrichGebert/ponytail --trust`, then enable it. Source: `DietrichGebert/ponytail`. The site exists. Add the support block to the footer in `webapp/templates/base.html`. Leave the Flask routes, the scraper, and the page list alone unless a public slice requires one guard.

2. **frontend-design.** The skill that keeps a page from looking like a default generated UI. It ships as the `frontend-design` plugin. Read its `SKILL.md` before touching layout or CSS. Design from the subject: addresses, UPX asks, and lot sizes. The skill calls out the looks to avoid unless the brief asks for them: cream and terracotta, black with one acid accent, identical rounded cards, all-caps eyebrow labels, and an arrow on every link.

## What a supporter can do

Both actions happen inside Upland. The page tells people where. It does not move tokens.

| Ask | What the other player does | What `pugs08` receives |
| --- | --- | --- |
| Send UPX | Profile button on `pugs08`. Minimum 20 UPX. | UPX, after the fee. Spend it in the game. |
| Stake Sparklet | Stake on a listed build that is under its spark minimum. | A faster finish. The Sparklet goes back to them. |

Send UPX charges 10%, split 5% to the sender and 5% to the receiver. Sending 1,000 UPX costs the sender 1,050 and `pugs08` gets 950. Store prices are about 1,000 UPX per dollar. Received UPX waits 60 days before it can be sent onward.

The support block shows three things:

- The username `pugs08`, and the sentence "Send UPX from the profile. Staked Sparklet comes back to you."
- The builds that are actually short on spark: address, structure name, and how far along. An empty queue hides the stake list and keeps the UPX line.
- The existing disclaimer: UplandScope is a community tool and is not affiliated with Upland.

## What opens first

These pages answer a question from data the scraper already stores. They are the public slice:

- `/valuation`
- `/deals`
- `/floor` and `/listings`
- `/economy`

The first implementation session lists which of those call the developer API. A page that needs the developer credential stays off the public process. Strangers do not get a path that spends that quota or shows the credential.

These stay on the LAN until that same pass says they are safe to show:

- `/optimizer`, `/score`, `/report`
- `/portfolio` and `/collections` when they are looking at `pugs08`
- The scraper, the SQLite files, and `.env`

## Gates before anyone off the LAN can open it

1. Read the Upland terms of 8 June 2026 and the developer agreement. Automated access and republishing sales data are restricted. Stop if a public page would break those terms.
2. The tower is LAN-only. Remote access is homelab Phase 9. Do not open a port on the router as a shortcut. Pick one of the Phase 9 options in the homelab plan, in its own session.
3. The public process gets a read-only view of the stored sales. It does not get the developer secret, the age key, or a write path to the scraper database.

## Order of work

1. Read ponytail and frontend-design.
2. Write down which public-slice routes touch the developer API. That list decides what can be served.
3. Add the support block to `base.html`. Wire the build list only if a current short-spark build can be read without a new subsystem. A static username line ships even if the build list waits.
4. Apply frontend-design to that footer and to the public pages only where the current CSS fights the skill. Do not restyle the whole app in the same change.
5. Clear the terms gate, then do homelab Phase 9 for this site alone.

## Left out

- A tip processor, accounts, or a subscription.
- Promising income. The footer collects in-game help.
- A trading bot. The Polymarket repo stays paper and readonly until a separate decision.
- Rewriting UplandScope as a new frontend.
