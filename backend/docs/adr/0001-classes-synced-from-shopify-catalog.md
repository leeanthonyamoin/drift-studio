# Classes come from the studio's public Shopify catalog, not studio.json

> **Drift Studio note (2026-12-21):** this decision was inherited from the project this one was copied from. Drift Studio has no Shopify store, so the live sync is off (`SYNC_ENABLED=false`, empty `SHOPIFY_STORE_URL`). Instead, a sample schedule in the same products.json shape (`data/products.json`, made by `scripts/make_demo_catalog.py`) is loaded on every seed. Classes from it have no register link.

Studio facts are hand-collected into `data/studio.json` and seeded into Postgres, but the regular class schedule changes every few days and the studio already publishes it as Shopify products (coach = product, each class = a variant). So Classes are read from the public `/products.json` every few hours into the `classes` table, and only variants that parse cleanly (style, date, weekday-checked year, time, price) are shown; anything else is held back and listed in the admin view. A one-off snapshot in `studio.json` was rejected because "who's teaching this week?" would go stale within days, which is the question the demo most needs to answer.

## Consequences

- The variant title format is the studio's informal convention, not a contract; if they change it, classes silently drop into the "unparsed" list rather than showing wrong data.
- The store can rate-limit automated reads (it answered 429 during development). The sync backs off for an hour after a failure, keeps the last good data, and the assistant tells visitors when the schedule is more than a day old. `python -m scripts.sync_classes --from-file` loads a saved catalog when needed.
- Once the studio is on board, this should switch to an agreed feed (for example the Shopify Storefront API with their token).
