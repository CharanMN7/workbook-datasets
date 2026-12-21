# Data card: the SQL workbook's datasets

Every dataset in this folder is **synthetic**: made up for the SQL workbook by a script with a fixed seed. No row describes a real shop, person, payment or trip. Each one is small enough to load into PostgreSQL in your browser (PGlite) in a moment.

We made these ourselves, so they're published openly with the workbook, under the same licence as the workbook's text (decision 22 in `docs/workbook/outline/decisions.md`). The lessons serve them from `/workbook/data/sql/`.

Each dataset has a section below: what it is, what each table holds, and the problems planted in it on purpose, with the query that finds each one.

---

## shop: a kirana shop's October and November 2026 (`shop.sql`)

| | |
|---|---|
| What it is | Two months of a made-up kirana shop (a neighbourhood grocery shop, as found on most streets in India): its products, its regular customers, every item it sold, its credit book and its wholesaler's price list |
| File | `shop.sql`: `CREATE TABLE` and `INSERT` statements, 103,501 bytes. Runs on PostgreSQL 15 or later; the workbook runs it in PGlite 0.6.4 (PostgreSQL 19.0) |
| Made by | `make_shop.py` in this folder, Python standard library only, seed `20261201`. `python3 make_shop.py > shop.sql` rebuilds the same file |
| Period | 1 Oct 2026 to 30 Nov 2026. The SQL workbook's sessions S.1 to S.5 are set on 1 Dec 2026, so "this month" in them is November |
| Used by | `sql-placement`, `sql-1` to `sql-5`, `sql-lab-1` (front matter `pg_setup: sql/shop.sql`) |
| Made | 22 Dec 2026 |

Every count on this card comes from running the query beside it on `shop.sql` in PGlite 0.6.4 (PostgreSQL 19.0) on 22 Dec 2026.

### Tables

| Table | Rows | One row is | Columns |
|---|---|---|---|
| `products` | 42 | one product on the shelf | `product_id` (key), `name`, `category` (rice, dal, flour, oil, spices, staples, dairy, snacks, beverages, household), `price` (selling price in rupees, `numeric(8,2)`) |
| `customers` | 14 | one customer the owner knows by name | `customer_id` (key), `name` (invented: a first name and an initial), `area`, `credit_limit` (rupees; NULL means no credit account) |
| `sales` | 1,563 | one item line sold: one product, in some quantity, paid one way | `sale_id` (key), `sale_date`, `product_id`, `quantity`, `discount` (rupees; NULL means no discount), `amount` (quantity × price − discount), `payment_method` (`upi`, `cash`, `credit`, or NULL), `customer_id` (NULL when the customer isn't known) |
| `credit_entries` | 168 | one line in the credit book | `entry_id` (key), `customer_id`, `entry_date`, `entry_type` (`credit`: a sale on credit, 124 rows; `payment`: money paid back, 44 rows), `amount`, `sale_id` (the credit sale, for `credit` rows) |
| `price_list` | 51 | one price the wholesaler charged the shop for one product, from one date | `product_id`, `cost_price`, `valid_from`, `valid_to` (the day the next price started; NULL while the price is current). The key is `product_id` and `valid_from` together |

And one view, `sales_with_products`: each row of `sales` with the product's `product_name` and `category` beside it. Session S.2 uses it before S.3 teaches joins.

Totals: November has 762 sales lines and ₹94,951.00 of revenue; October has 801 lines and ₹92,170.00.

```sql
SELECT date_trunc('month', sale_date)::date AS month, count(*), sum(amount)
FROM sales GROUP BY 1 ORDER BY 1;
```

### Planted on purpose

1. **`price_list` repeats `product_id`.** Eight products have more than one row, because the wholesaler changed their price: seven have two rows and sugar (`product_id` 26) has three. A join from `sales` to `price_list` on `product_id` alone copies every sale of those products, and November's revenue comes out as ₹143,796.00 instead of ₹94,951.00 (session S.3).

   ```sql
   SELECT product_id, count(*) FROM price_list GROUP BY product_id HAVING count(*) > 1;
   ```

2. **Some sales have no payment method.** 86 rows of `sales` (37 of them in November) have `payment_method` NULL: nobody wrote down how they were paid. `WHERE payment_method <> 'upi'` drops all of them without a word (session S.4).

   ```sql
   SELECT count(*) FROM sales WHERE payment_method IS NULL;
   ```

3. **Two credit sales with no customer.** Sales 997 (9 Nov, ₹105.00) and 1385 (24 Nov, ₹38.00) were sold on credit, but nobody wrote down to whom, so they aren't in the credit book either (session S.4's lab).

   ```sql
   SELECT * FROM sales WHERE payment_method = 'credit' AND customer_id IS NULL;
   ```

4. **Discounts are NULL, not zero, when there was none.** 110 rows have a discount; the rest are NULL. `avg(discount)` averages only the 110 (session S.4).

5. **Products that don't sell.** Three products never sold in the two months (`Chakki Atta 10 kg`, `Mustard oil 1 L`, `Garam masala 50 g`), and `Jaggery 1 kg` sold in October only.

6. **Customers who stopped, or never started.** Joseph D (`customer_id` 9) bought in October only; Deepa S (14) never bought anything.

7. **Two customers over their credit limit.** At the end of November, Priya K owes ₹1,391.00 on a ₹600.00 limit and Suresh M owes ₹1,902.00 on a ₹1,000.00 limit.

   ```sql
   SELECT c.name, c.credit_limit,
          sum(CASE WHEN e.entry_type = 'credit' THEN e.amount ELSE -e.amount END) AS balance
   FROM customers AS c JOIN credit_entries AS e ON e.customer_id = c.customer_id
   GROUP BY c.name, c.credit_limit;
   ```

8. **Sales that fall in the second half of November.** The generator cuts tea powder's and groundnut oil's sales after 15 Nov. Groundnut oil's quantity falls from 8 (1 to 15 Nov) to 2 (16 to 30 Nov); tea powder's falls from 7 to 4, less than half. By chance, four other products' quantities also fall to half or less: Masoor dal (2 to 1), Multigrain ATTA (8 to 3), Besan (14 to 2) and Agarbatti (27 to 12) (S.5's lab).

9. **Mixed capitals in names.** `Chakki atta 5 kg`, `Chakki Atta 10 kg` and `Multigrain ATTA 1 kg`: `LIKE '%atta%'` finds one of them, `ILIKE '%atta%'` finds all three and `Atta biscuits 250 g` (session S.1).

### What isn't realistic

- One row of `sales` is one item, not one bill: a real shop's bill holds several items. That keeps the first sessions to one table.
- Selling prices never change in the two months; only the wholesaler's prices do.
- Saturdays are the busiest days and Sundays the quietest by design (the shop keeps short hours on Sunday), so the Sunday questions in S.2 have an answer.

### Load it on your laptop

```bash
psql -d postgres -f shop.sql
```

---

## payments: a month of UPI-style payments for five small merchants (`payments.sql`, `payments/*.csv`)

| | |
|---|---|
| What it is | One month (November 2026) of a made-up payment company's records for five small merchants: what customers owed, every attempt to pay, every status change the gateway reported, the gateway's refund report, and four wallet balances |
| Files | `payments.sql`: `CREATE TABLE` and `INSERT` statements, 262,144 bytes, starting with `SET TIME ZONE 'Asia/Kolkata'`. `payments/merchants.csv` (287 bytes), `payments/orders.csv` (30,248 bytes) and `payments/payments.csv` (78,333 bytes): the same merchants, orders and payments for DuckDB, with times written in IST without an offset |
| Made by | `make_payments.py` in this folder, Python standard library only, seed `20261130`. `python3 make_payments.py` rebuilds the same files |
| Period | 1 Nov 2026 to 30 Nov 2026, as exported at 22:00 IST on 30 Nov: nothing later is in it |
| People | None real. Every customer handle ends in `@example`; phone digits and references are random |
| Used by | `sql-6`, `sql-lab-2`, `sql-8`, `sql-10` (front matter `pg_setup: sql/payments.sql`); `sql-10` also reads the CSVs |
| Made | 22 Dec 2026 |

Every count on this card comes from running the query beside it on `payments.sql` in PGlite 0.6.4 (PostgreSQL 19.0) on 22 Dec 2026.

### Tables

| Table | Rows | One row is | Columns |
|---|---|---|---|
| `merchants` | 5 | a shop | `merchant_id` (key), `name`, `city`, `category`, `joined_on` |
| `orders` | 872 | one thing a customer owes a shop | `order_id` (key), `merchant_id`, `amount` (rupees, `numeric(10,2)`), `created_at` (`timestamptz`) |
| `payments` | 934 | one attempt to pay an order; a retry gets a new `payment_id` | `payment_id` (key), `order_id`, `merchant_id`, `amount`, `payer_handle`, `payer_phone_last4`, `reference` (12 digits, unique), `status` (the latest: `pending`, `success`, `failed` or `refunded`), `created_at` |
| `payment_events` | 1,878 | one status change of one payment | `event_id` (key), `payment_id`, `status`, `event_at` |
| `refunds` | 17 | one refund in the gateway's report | `refund_id` (key), `payment_id` (not checked against `payments`; NULL for a refund entered by hand), `merchant_id`, `amount` (`CHECK (amount > 0)`), `refunded_at`, `reason` |
| `wallets` | 4 | one customer's wallet balance | `wallet_id` (key), `owner_handle`, `balance` (`CHECK (balance >= 0)`): 1,200, 300, 5,000 and 0 rupees |

The merchants: Lakshmi Tiffin Centre (Hyderabad, food, 241 orders), Mehta Kirana Store (Pune, grocery, 172), Fix-It Mobile Repairs (Chennai, repairs, 53; shut on Sundays), Ward 12 Medicals (Bengaluru, pharmacy, 148) and Station Road Tea Stall (Hyderabad, food, 258). Payments by status: 857 `success`, 59 `failed`, 14 `refunded`, 4 `pending`. Successful payments add up to ₹286,850.67.

```sql
SELECT status, count(*) FROM payments GROUP BY status;
SELECT sum(amount) FROM payments WHERE status = 'success';
```

### Planted on purpose

1. **Several events per payment.** 916 payments have two events (`pending`, then `success` or `failed`), 14 have three (`refunded` last) and 4 have only `pending` (session S.6).

   ```sql
   SELECT n, count(*) FROM (SELECT payment_id, count(*) AS n FROM payment_events GROUP BY payment_id) AS x GROUP BY n;
   ```

2. **Retries with a new payment id.** 53 orders have more than one payment. Most are a `failed` payment and a `success` (not paid twice).

   ```sql
   SELECT count(*) FROM (SELECT order_id FROM payments GROUP BY order_id HAVING count(*) > 1) AS x;
   ```

3. **Orders paid twice.** 6 orders have two or more `success` payments, 13 payments in all; order 10363 (₹370, Mehta Kirana Store, 13 Nov) was paid three times. In each, the first payment hung in `pending` for 2.8 to 4.6 minutes while the customer paid again. Two more orders (10401 and 10744) were paid twice and the extra payment was already refunded, with the reason `duplicate payment` (Lab 2).

   ```sql
   SELECT order_id, count(*) FROM payments WHERE status = 'success' GROUP BY order_id HAVING count(*) > 1;
   ```

4. **Refunds that match no payment.** Refunds 4 and 12 name payment ids that don't exist (509751 and 509959); refund 16 has no payment id (`manual adjustment`). `NOT IN` finds only the first two (Lab 2).

   ```sql
   SELECT r.* FROM refunds AS r LEFT JOIN payments AS p ON p.payment_id = r.payment_id WHERE p.payment_id IS NULL;
   ```

5. **Payments stuck in pending.** Four payments never left `pending`: 500284 (9 Nov; the customer paid again 90 seconds later), 500642 (21 Nov), 500933 (30 Nov, 21:10) and 500934 (30 Nov, 21:49). At the 22:00 export, the first three were more than 30 minutes old (Lab 2).

6. **A tie.** On 11 Nov, Mehta Kirana Store and Ward 12 Medicals each took ₹2,970.22 in successful payments, so `RANK` and `DENSE_RANK` differ below them. The generator raised one Mehta Kirana payment (500319) by ₹278.22 to make the tie, which is why that kirana bill has paise (session S.6).

7. **Two payments in the same second.** Payments 500373 (₹90) and 500374 (₹120) to Lakshmi Tiffin Centre were both created at 19:31:21 on 12 Nov: a running total without a frame clause gives them the same value (session S.6).

8. **Unpaid orders.** 10 orders have no `success` or `refunded` payment: the customer gave up after a failure, or the payment is still pending.

### What isn't realistic

- One currency, one payment method (UPI-style), and every payment is for the order's full amount.
- No gateway fees, settlements or chargebacks; Level 2's reconciliation project has those.
- Customers are drawn from a pool of 160 made-up handles, and a refund always returns the full amount.

### Load it on your laptop

```bash
psql -d postgres -f payments.sql
```

---

## payments-200k: 200,000 payments made by the database (`payments-200k.sql`)

| | |
|---|---|
| What it is | A `payments` table with the same columns as `payments.sql`'s, 200,000 rows, for 40 merchants over November 2026: big enough that a lookup without an index reads noticeably more than one with |
| File | `payments-200k.sql`, 2,533 bytes: it has no rows in it. PostgreSQL makes them with `generate_series(1, 200000)`, and every column is arithmetic on the row number, so every run makes the same rows. It then gathers planner statistics from every row (`default_statistics_target = 1000`), so plans and costs are the same on every device, and creates `uses_index(query)`, a helper session S.9's lab check uses |
| Used by | `sql-9` (front matter `pg_setup: sql/payments-200k.sql`). Session S.10 builds the same rows, in PostgreSQL and in DuckDB, in its own cells |
| Size in the database | 21 MB of table, 25 MB with its primary key (`pg_relation_size`, `pg_total_relation_size`) |
| Made | 22 Dec 2026 |

Statuses: 189,333 `success`, 8,695 `failed` (every 23rd row), 1,972 `pending` (every 97th row that isn't failed). Each merchant has 5,000 payments; every `reference` is different.

```sql
SELECT status, count(*) FROM payments GROUP BY status;
```

What isn't realistic: the values repeat in fixed patterns (merchant `1 + (i * 7) % 40`, amount `(1000 + (i * 7919) % 99000) / 100`), and each phone's last four digits always belong to one merchant.

---

## trips: a month of cab and auto trips in Bengaluru (`trips/*.csv`, `trips.sql`)

| | |
|---|---|
| What it is | Every trip request in November 2026 for ten made-up drivers of a made-up ride app: who drove, where from and to, when it was requested, picked up and dropped, how far, and the fare |
| Files | `trips/trips.csv` (223,706 bytes), `trips/drivers.csv` (230 bytes), `trips/zones.csv` (144 bytes), read by DuckDB; `trips.sql` (285,563 bytes), the same rows for PostgreSQL. Times are IST, without an offset |
| Made by | `make_trips.py` in this folder, Python standard library only, seed `20261101`. `python3 make_trips.py` rebuilds the same files |
| Period | 1 Nov 2026 to 30 Nov 2026 |
| Places | The ten zone names are real Bengaluru neighbourhoods; their positions, distances, wait times and fares in this data are invented. Fares follow made-up rates (auto ₹30 + ₹15 a km, mini ₹50 + ₹14, sedan ₹80 + ₹18) |
| Used by | `sql-lab-3` (front matter `data: sql/trips/*.csv` and `pg_setup: sql/trips.sql`) |
| Made | 22 Dec 2026 |

Why not real taxi data: the lab's questions need a driver for every trip and the time each ride was requested, and public trip records such as New York City's Taxi and Limousine Commission data publish neither. Lab 3's Go further section shows how to download that data yourself from NYC Open Data and try the questions it can answer.

Every count below comes from the query beside it, run on `trips.sql` in PGlite 0.6.4 (PostgreSQL 19.0) on 22 Dec 2026.

### Tables

| Table | Rows | One row is | Columns |
|---|---|---|---|
| `zones` | 10 | a neighbourhood | `zone_id` (key), `name` |
| `drivers` | 10 | a driver | `driver_id` (key, 101 to 110), `vehicle` (`auto` 4, `mini` 4, `sedan` 2), `joined_on` |
| `trips` | 2,563 | one trip request | `trip_id` (key), `driver_id`, `pickup_zone_id`, `dropoff_zone_id`, `requested_at`, `pickup_at`, `dropoff_at`, `status` (`completed` or `cancelled`), `distance_km`, `fare` (whole rupees) |

2,340 trips are `completed` and 223 `cancelled`.

```sql
SELECT status, count(*) FROM trips GROUP BY status;
```

### Planted on purpose

1. **Cancelled trips have no pickup, drop, distance or fare.** All 223 of them: a query that subtracts times or adds fares has to decide what to do with them (Lab 3).
2. **Drop before pickup.** Trips 787, 889, 1404 and 1675 have `dropoff_at` earlier than `pickup_at`, as if a phone's clock was wrong.

   ```sql
   SELECT trip_id FROM trips WHERE dropoff_at < pickup_at;
   ```

3. **Zero distance with a fare.** Trips 1031, 1052 and 2073 are completed with `distance_km` 0.0 and a fare, as if the GPS lost the trip.

   ```sql
   SELECT trip_id FROM trips WHERE distance_km = 0 AND fare > 0;
   ```

4. **Waits differ by zone and hour.** Whitefield, Electronic City and Yelahanka have longer waits from request to pickup, and every zone waits longer from 8:00 to 10:00 and 17:00 to 20:00. Lab 3's median waits show it.

### What isn't realistic

- Ten drivers, each with one trip at a time and a lunch break; no surge pricing, tips, tolls or ratings.
- Distances come from made-up positions, not roads.

### Load it on your laptop

```bash
psql -d postgres -f trips.sql
```

DuckDB reads the CSV files directly: `SELECT * FROM read_csv('trips/trips.csv')`.

---
