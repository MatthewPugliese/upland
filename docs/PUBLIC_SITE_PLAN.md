# Public UplandScope — plan

Last updated: 2026-12-11.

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
5. Ship this checkout to the tower that already serves `http://192.168.1.32:8080`. Leave the scraper image pin as it is. Off-LAN stays closed until the terms gate and homelab Phase 9.

## Left out

- A tip processor, accounts, or a subscription.
- Promising income. The footer collects in-game help.
- A trading bot. The Polymarket repo stays paper and readonly until a separate decision.
- Rewriting UplandScope as a new frontend.

## Where the ordered steps stand

Checked against the checkout on 2026-12-11. Ponytail (full) and frontend-design were read before this pass. The footer was not restyled again.

1. Done. Ponytail and frontend-design are the rules for UI edits. The looks those skills reject for this footer stay rejected: cream and terracotta, black with one acid accent, identical rounded cards, all-caps eyebrow labels, and an arrow on every link.
2. Done. `/valuation`, `/deals`, `/floor`, `/listings`, and `/economy` import without the developer client. `forsale_finder` loads that client only when a city scan runs. Floor and valuation still call the public property API when the stored snapshot cannot answer. Optimizer, score, portfolio, and collections stay private.
3. Done. `webapp/templates/base.html` shows `pugs08`, the sentence "Send UPX from the profile. Staked Sparklet comes back to you.", and the disclaimer that UplandScope is a community tool and is not affiliated with Upland. No short-spark build list: no current build file is on disk.
4. Done for the footer only. The public pages were not restyled.
5. The tower webapp at `http://192.168.1.32:8080` gets this checkout. The scraper image pin stays. Off-LAN stays closed. Read the Upland terms of 8 June 2026 and the developer agreement before any off-LAN page. Remote access is homelab Phase 9, in its own session. Do not open a router port. A terms reading is not permission to publish.

The score lookup ships with that tower copy. When an official post publishes Service Units for a new structure, add that exact name. Do not invent a lot width or a UP2 minimum. A building already on a lot uses that same lookup in the neighborhood balance, so a published Service Unit counts there. The spark estimator returns no cost for a name that has neither a measured spark profile nor a catalog size. The developer `POST /buildings` search returns a PostGIS SRID error, including on the sample polygon in the API docs, so it is not a catalog.

## Official structures recorded on 2026-12-11

Published Service Units are scored when a placed building uses that name. None of these names are offers in the lot fitter. "Spark hours" below are the figure in the post. They are not the estimator's clock-hours, and they are not copied into spark-stack profiles. A cell says "not stated" when that post did not give the figure.

September 30, 2026. Source: https://upland.me/events/curious-finds-and-cozy-stops-for-storybook-harvest

| Structure | Category | SU | Spark hours | Price |
| --- | --- | --- | --- | --- |
| The Crooked Cod | Entertainment | 1 | 4,500 | $2.00 |
| Cobweb & Co Antiques | Essential | 2 | 15,300 | $5.00 |
| The Tipsy Teapot Cafe | Entertainment | 4 | 18,000 | $7.00 |
| The Grimwood Hotel | Essential | 21 | 49,500 | $10.00 |

October 7, 2026. Source: https://upland.me/events/harvest-finds-vintage-treasures-and-a-savory-stop

| Structure | Category | SU | Spark hours | Price |
| --- | --- | --- | --- | --- |
| Salem Shawarma Kiosk | Entertainment | 1 | 4,500 | $2.00 |
| Black Cat Curiosities Shop | Entertainment | 1 | 10,800 | $5.00 |
| Olde Wonder Toys | Entertainment | 3 | 13,500 | $7.00 |
| Old Crow Farm Market | Essential | 3 | 14,500 | $10.00 |

October 14, 2026. Source: https://www.upland.me/events/a-haunted-harvest-comes-to-the-neighborhood

| Structure | Category | SU | Spark hours | Price |
| --- | --- | --- | --- | --- |
| Mother Cluckers Chicken | Entertainment | 1 | 4,500 | $2.00 |
| Madame Moon's Fortune Telling | Entertainment | 3 | 12,600 | $5.00 |
| Grimwood Apothecary | Essential | 4 | 16,200 | $7.00 |
| The Happy Harvest Cider House | Entertainment | 4 | 22,050 | $10.00 |

October 20, 2026. The Last Ride Hearse is a vehicle. Its matching Service Unit bonus is not published, so that bonus is not scored. Source: https://www.upland.me/events/the-hollow-grave-awaits-take-the-last-ride

| Structure | Category | SU | Spark hours | Price |
| --- | --- | --- | --- | --- |
| The Hollow Grave Funeral Home | Public Service | 4 | 16,650 | $7 |

October 15, 2026. Source: https://upland.me/events/your-troves-are-going-places-introducing-three-new-service-structures

| Structure | Category | SU | Spark hours | Price |
| --- | --- | --- | --- | --- |
| STEM Foundry | Public Service | 27 | not stated | $14.99 after a one-day $9.99 price |
| UPX Mint | Public Service | 28 | not stated | $14.99 after a one-day $9.99 price |
| Sparklet Refinery | Public Service | 27 | not stated | $14.99 after a one-day $9.99 price |

October 21, 2026, on sale through December 2. Source: https://www.upland.me/events/treats-tailoring-and-tavern-tales-come-to-upland

| Structure | Category | SU | Spark hours | Price |
| --- | --- | --- | --- | --- |
| The Twisted Pretzel | Entertainment | 1 | 4,500 | $2.00 |
| Stitch & Spell Tailors | Essential | 2 | 13,950 | $5.00 |
| The Tipsy Pilgrim Tavern | Entertainment | 3 | 13,950 | $7.00 |
| Sugar & Spell Candy Shop | Essential | 4 | 13,950 | $10.00 |

October 28, 2026, on sale through December 9. Source: https://upland.me/events/condiments-coffins-and-ghostly-stops-come-to-upland

| Structure | Category | SU | Spark hours | Price |
| --- | --- | --- | --- | --- |
| More Than Three Bottles Condiment Kiosk | Entertainment | 1 | 4,500 | $2.00 |
| Crooked Coffin Workshop | Essential | 3 | 13,950 | $5.00 |
| Haunted Ghost Tour House | Entertainment | 5 | 19,800 | $7.00 |
| Grim Hollow Tombstone Makers | Essential | 7 | 24,300 | $10.00 |

November 4, 2026. Source: https://upland.me/events/donuts-books-quilts-and-a-grist-mill-come-to-upland

| Structure | Category | SU | Spark hours | Price |
| --- | --- | --- | --- | --- |
| The Sugar Ring Donut Kiosk | Entertainment | 1 | 4,500 | $2.00 |
| The Dusty Tome Bookshop | Essential | 3 | 12,150 | $5.00 |
| The Patchwork Hearth Quilt Shop | Essential | 4 | 15,750 | $7.00 |
| The Willowbrook Grist Mill | Essential | 5 | 22,050 | $10.00 |

November 10, 2026. Befriending recipes are not published. Source: https://upland.me/events/uppie-quests-are-next-the-path-to-new-uppie-friends

| Structure | Category | SU | Spark hours | Price |
| --- | --- | --- | --- | --- |
| Uppie Research Lab | Public Service | 11 | 36,000 | $5.00 |
| Uppie Research Center | Public Service | 37 | 65,250 | $10.00 |

November 11, 2026. Source: https://upland.me/events/cinnamon-forgecraft-clockworks-and-lantern-light-come-to-upland

| Structure | Category | SU | Spark hours | Price |
| --- | --- | --- | --- | --- |
| The Cinnamon Swirl Kiosk | Entertainment | 1 | 4,500 | $2.00 |
| The Black Iron Forge | Essential | 1 | 9,000 | $5.00 |
| The Tick & Tock Clockworks | Essential | 2 | 12,600 | $7.00 |
| The Lantern & Wick Shoppe | Essential | 3 | 13,500 | $10.00 |

November 18 through December 30, 2026. Source: https://x.com/UplandMe/status/2123102126167503306

| Structure | Category | SU | Spark hours | Price |
| --- | --- | --- | --- | --- |
| The Crepe Corner | Entertainment | 1 | 4,500 | $2.00 |
| QuickCash ATM | Essential | 1 | 5,850 | $5.00 |
| City Public Restrooms | Public Service | 2 | 10,350 | $7.00 |
| Field & Supply | Essential | 3 | 13,050 | $10.00 |

December 2, 2026. Source: https://x.com/UplandMe/status/2128184523477405979

| Structure | Category | SU | Spark hours | Price |
| --- | --- | --- | --- | --- |
| Burger Pavilion | Entertainment | 1 | 3,600 | $2.00 |
| Gingerbread Bakery | Essential | 1 | 9,900 | $5.00 |
| Wonderland Cocoa House | Entertainment | 2 | 11,250 | $7.00 |
| Royal Nutcracker Shop | Essential | 2 | 9,900 | $10.00 |

December 4, 2026. The post does not state a category, Service Units, spark hours, or a structure price. The $20 figure is the Deluxe Pack, not the building. Source: https://x.com/UplandMe/status/2128901895351644392

| Structure | Category | SU | Spark hours | Price |
| --- | --- | --- | --- | --- |
| Main Street Modular Apartments: Ever After Wedding Cakes | not stated | not stated | not stated | not stated |

December 9, 2026. Source: https://x.com/UplandMe/status/2130703284079931717

| Structure | Category | SU | Spark hours | Price |
| --- | --- | --- | --- | --- |
| European Cocoa Kiosk | Entertainment | 1 | 3,600 | $1.99 |
| Alpine Little Elf Toy Shop | Essential | 2 | 10,350 | $4.99 |
| Alpine Snowflake Glassworks | Essential | 2 | 10,350 | $6.99 |
| Alpine Jingle Bell Foundry | Essential | 2 | 10,800 | $9.99 |

December 11, 2026. The post does not state a category, Service Units, spark hours, or a structure price. Do not copy the Pharmacy edition's 5 Service Units. The $20 figure is the Deluxe Pack, not the building. Source: https://upland.me/events/nashville-evolution-turns-up-the-heat-with-firehouse-hot-wings

| Structure | Category | SU | Spark hours | Price |
| --- | --- | --- | --- | --- |
| East Coast Modular Apartments: Firehouse Hot Wings | not stated | not stated | not stated | not stated |

May 7, 2026, found again in this pass. Source: https://www.upland.me/events/service-structures-roots-repose-and-recovery

| Structure | Category | SU | Spark hours | Price |
| --- | --- | --- | --- | --- |
| Regal Roots Salon | Essential | 4 | 13,500 | $4.99 |
| Pure Pose Yoga | Essential | 5 | 13,950 | $6.99 |
| Regional Hospital | Public Service | 112 | 112,950 | $9.99 |

Storage facilities from November 17, 2026 have slot counts and no published Service Units, so they are not scored and not fitted. Source: https://upland.me/events/store-more-decorate-freely-meet-upland-storage-facilities

| Structure | Category | SU | Spark hours | Slots | Price |
| --- | --- | --- | --- | --- | --- |
| Backyard Storage Shed | not stated | not stated | not stated | 50 | $2.99 |
| Small Storage Yard | not stated | not stated | not stated | 500 | $4.99 |
| Large Storage Yard | not stated | not stated | not stated | 2,500 | $9.99 |
| Grand Storage Warehouse | not stated | not stated | not stated | 10,000 | $19.99 |

## News that changes a tool, and what waits

- Greenery. On 10 December 2026 Upland said greenery will weigh more when attracting Residents, and that the new weights are not published yet. Source: https://x.com/UplandMe/status/2131067235242537015 The existing plant-gap report now says that. When the weights are published, add greenery as its own score category. Do not invent the weights.
- Trove exchange. STEM Foundry, UPX Mint, and Sparklet Refinery are in the store. The recipes are not. When Upland publishes a recipe, add a read of it on the structure the player already owns. Do not build a recipe tool before that post.
- Storage slots. When decorating can move map assets through those buildings, sum the slot capacity the player has built. Not before.
- Construction Hub, trade routes, and 3D map movement are separate products. They are not a small addition to a page this app already has.
- A 35% construction boost runs from 7 December 2026 through 14 December 2026. Source: https://x.com/UplandMe/status/2129974635135730063 The post does not say how that boost changes `totalSparksRequired`, so the spark estimator is unchanged. Drill Rig and Bulldozer are vehicles, not lot structures.
- Checked the Upland events index again on 2026-12-11. It includes the 11 December Firehouse Hot Wings modular and the 4 December Ever After Wedding Cakes modular. Neither post states category, Service Units, spark hours, or a structure price.
- Security, 4 December 2026. External chain writes become read-only. Fishing and Trade Routes move to 2027. Source: https://x.com/UplandMe/status/2128951100955074938 That is a constraint on later tools, not a tool to build now.
- Christmas Trees, 3 December 2026. A healthy mature Pine is shown as a Christmas Tree through 2 January 2027. Source: https://x.com/UplandMe/status/2128511511908003906 The plant check treats that name as a plant. No greenery weight is published.
- Seasonal Trove Hunt, 8 December 2026. The recipes are not published as a list. Source: https://upland.me/events/the-great-wonderland-trove-hunt-collect-craft-win-175-000-upx Do not build a recipe tool.
- The tower webapp is the LAN copy of this checkout. Off-LAN access stays closed.
