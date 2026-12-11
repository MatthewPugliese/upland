# UPX earnings optimizer

There is no earnings optimizer in this repo. The two scripts here only poke the developers API and the chain. [UPXLand](https://upxland.me/) sells a Collection Optimizer, and that tool only re-slots properties you already own. This one answers a different question: given a UPX budget, what should you mint or buy so the portfolio earns more UPX per year?

## What “more earnings” means

Every property earns a base yield. Completing a collection multiplies the yield of the properties slotted into it. A property can sit in only one collection at a time. The boost applies only while that collection is full.

```
annual UPX = unboosted annual × collection boost
unboosted annual = mint price × season rate
```

The season rate is the Gamified Earnings rate. It is an input, defaulting to 14.7% (any 5 missions). It is not something this tool can raise by buying property.

| Missions completed | Rate |
| --- | --- |
| 0 | 4.9% |
| 1 | 5.88% |
| 2 | 7.35% |
| 3 | 9.8% |
| 4 | 12.25% |
| 5 | 14.7% |
| All of them | 15.2% |

Collection boosts come from the live catalog (`yield_boost`), not from a hardcoded table. The usual rarity labels on that catalog are Standard, Limited, Exclusive, Rare, and Ultra Rare (categories 1 through 5). A one-time UPX bonus is reported when a plan is what first completes a collection. It is not added into the annual figure, because it does not repeat.

Marketplace buys cost the ask plus the buyer fee on the property card (5% today). Mints cost the mint price and no buyer fee. Yield follows the mint price, so a property listed under mint is a better earner per UPX spent than the same mint listed above it. USD listings are skipped. They do not spend the UPX budget.

## Filled collections are in the search

Finishing a 9/10 collection is one option. It is not the whole search.

A full collection still has a fixed number of slots. Slotting a higher-mint property into it, and taking a cheaper one out, raises annual earnings by the boost on the mint you added minus the boost you give up on the mint you removed. The property you removed keeps earning the base rate. That upgrade can beat finishing a thin collection, because the boost applies to a much larger mint.

Three global collections are rules, not fixed address lists:

- Newbie (any one property, 1.1x)
- City Pro (five properties in one city, 1.4x)
- King of the Street (three properties on one street, 1.3x)

You complete City Pro once, for one city, and King of the Street once, for one street. The search enforces that. Every other collection uses the property’s membership from `GET /properties/match/{id}`.

The assignment search re-slots the portfolio for free after a purchase. Players can move properties between collections, so the recommendation assumes they will.

## Data the tool can see

| Fact | Source |
| --- | --- |
| UPX balance | Appchain token `upxtokenacct`, via `chain-history.upland.me` |
| Property IDs you own, and UPX/USD asks | Contract `playuplandme`, table `t2`, owner index |
| Address, city, street, sale price, public yield | `GET https://api.upland.me/properties/{id}` |
| Which collections a property can enter | `GET https://api.upland.me/properties/match/{id}` |
| Slots, boost, one-time bonus, rules | `GET https://api.upland.me/collections` |

Upland moved off EOS in April 2025. The reader uses the appchain at `chain-api.upland.me`, not eosflare.

The chain does not store mint price or collection membership in the clear. Collection rows on `playuplandme` are sealed until a reveal key is published. Mint price is inferred only when a portfolio file does not set it. Public `yield_per_hour` follows the current owner’s boost. For a property you do not own, that yield can differ from the yield you would earn at your season rate. A portfolio file with explicit mints is the accurate input. Live mode is labeled when it had to estimate.

Claimed one-time bonuses are not public (`/collections-completed` requires a login). If you already own enough properties to fill a collection, the loader treats that bonus as already claimed.

## What is built

- `earnings/` ranks buys and mints inside a UPX budget.
- It scores three kinds of plan: finishing a short collection, upgrading a collection that is already full, and a plain buy that only earns the base rate.
- Plans are the ones that are not beaten on annual earnings, one-time bonus, and cost at the same time. The list is ordered by the annual increase.
- `python -m earnings examples/portfolio.json` runs on a file.
- `python -m earnings --account YOUR_EOS_ACCOUNT` reads UPX and owned properties. Add `--budget 800000` to spend a chosen amount instead of the whole balance. Add `--candidate PROPERTY_ID` for each property you want priced. Repeat the flag for several.
- UplandScope serves the same ranking at `/earnings`. The sample portfolio is one button. An appchain account reads the chain balance and owned properties, then prices UPX listings on the streets that account owns the most of.

The assignment search is exact for modest portfolios. Above that it keeps the strongest candidate collections (and every collection a purchase can enter) and hill-climbs. The report says when the search was capped.

## How to run

The page is part of UplandScope:

```
pip install -r requirements-light.txt
cd webapp
python app.py
```

Open `http://127.0.0.1:5000/earnings`.

The command line still runs from the repo root:

```
python -m earnings examples/portfolio.json
python -m earnings --account YOUR_EOS_ACCOUNT --budget 800000 --rate 0.147 --candidate 34472216538071
```

`--rate` is the season rate from the table above. Game API responses are cached for one hour under the system temp directory.

A portfolio file looks like `examples/portfolio.json`. `price` is the UPX ask before the buyer fee. `source` is `mint` or `sale`. `collection_ids` are catalog ids. Set `reward_claimed` when you have already taken the one-time bonus.

## Next

1. Discover more candidates without pasting ids. The page already prices up to 20 snapshot listings in owned cities. A map scan around owned properties would add `For sale` and `Unlocked` properties the snapshot missed, including ones that upgrade a full collection.
2. Optional session token, so claimed bonuses and `/properties/mine/detailed` come from the account instead of being inferred.
3. Developers API key, if you want the official `mintPrice` field instead of a public yield estimate.

Out of scope: treasure, racing, construction, Sparklet staking, and buying UPX with dollars. Those are not passive property yield.
