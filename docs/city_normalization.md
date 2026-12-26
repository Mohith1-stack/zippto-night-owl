# City Normalization Report (Phase 1)

All `city` strings in `orders.csv` and dimension tables are trimmed, lowercased, and mapped to the four canonical cities: **Bengaluru**, **Mumbai**, **Gurugram**, and **Hyderabad**. Unrecognized strings are flagged with `is_unknown_city = True` and assigned `UNKNOWN` rather than silently coerced.

## Orders City Mapping (`orders.csv`, 340,249 raw rows)

- **Raw distinct city values:** 13
- **Rows normalized from non-canonical representation:** 102,359
- **Unknown / unmapped city rows:** 0

| Raw City (`city_raw`) | Canonical City (`city`) | Unknown Flag | Raw Row Count |
|---|---|---:|---:|
| `Bengaluru` | `Bengaluru` | `false` | 80,300 |
| `bengaluru ` *(trailing space)* | `Bengaluru` | `false` | 11,624 |
| `Bangalore` | `Bengaluru` | `false` | 11,578 |
| `BLR` | `Bengaluru` | `false` | 11,501 |
| `Mumbai` | `Mumbai` | `false` | 72,839 |
| `Bombay` | `Mumbai` | `false` | 15,687 |
| `mumbai` | `Mumbai` | `false` | 15,577 |
| `Gurugram` | `Gurugram` | `false` | 42,640 |
| `Gurgaon` | `Gurugram` | `false` | 9,228 |
| `gurugram` | `Gurugram` | `false` | 9,088 |
| `Hyderabad` | `Hyderabad` | `false` | 42,111 |
| `hyderabad ` *(trailing space)* | `Hyderabad` | `false` | 9,041 |
| `Hyd` | `Hyderabad` | `false` | 9,035 |

## Dimension Tables

- `customers.csv` (`42,000` rows), `stores.csv` (`28` rows), and `riders.csv` (`240` rows) already contained only the 4 canonical city values (`0` non-canonical rows, `0` unknown rows).
- Post-cleaning cross-check confirmed **0** city mismatches between `cleaned_orders` and `customers`, `stores`, or `riders`.
