# Timestamp Normalization Report (Phase 1)

## 1. Source System & Format Inspection

Raw `orders.csv` (`340,249` rows) contains two distinct timestamp regimes aligned 1:1 with `source_system`:

| `source_system` | Raw Format | Timezone Semantics | Row Count |
|---|---|---|---:|
| `app` | `YYYY-MM-DD HH:MM:SS` (naive) | Local `Asia/Kolkata` (IST) | 238,025 |
| `legacy_pos` | `YYYY-MM-DDTHH:MM:SSZ` (ISO-8601 UTC) | Explicit UTC (`Z`) | 102,224 |
| Invalid / Unparseable | — | — | **0** |

## 2. Conversion Rules

1. Strings ending in `Z` or explicit numeric offset (`±HH:MM`) are parsed with `utc=True` and converted to `Asia/Kolkata` (`+05:30`).
2. Naive timestamp strings are localized directly to `Asia/Kolkata`.
3. `created_at_raw` is preserved untouched; `created_at_ist` stores timezone-aware IST timestamps (`2026-08-03 06:00:31+05:30` to `2026-11-23 05:03:47+05:30`).
4. **Night classification:** `0 <= hour_ist < 4` (`00:00` inclusive to `04:00` exclusive).
5. **Launch boundary:** `created_at_ist >= 2026-09-28 00:00:00+05:30`.

## 3. Measured Impact of UTC → IST Conversion

Stripping `Z` without converting `+05:30` would corrupt midnight-window analysis across `17,911` boundary crossings among the `102,224` UTC-stamped rows:
- **7,504** rows stamped `00:00–03:59Z` (which appear to be Night in raw UTC) are actually **Day** (`05:30–09:29 IST`).
- **10,206** rows stamped `18:30–22:29Z` (which appear to be Day in raw UTC) are actually **Night** (`00:00–03:59 IST`).
- **201** rows stamped `2026-09-27 18:30–23:59Z` (which appear Pre-Launch in raw UTC) are actually **Post-Launch** (`2026-09-28 00:00–05:29 IST`).

## 4. Refund Timestamp Lag Discovery

Every `REFUNDED` row (`10,005` unique) is stamped exactly **+6.0 hours** after its parent `DELIVERED` order (`min = 6.0h, median = 6.0h, max = 6.0h`). Therefore, refund rows must be linked to parent orders via `base_order_id` rather than classified by the refund's own timestamp.
