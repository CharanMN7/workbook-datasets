-- payments-200k.sql: 200,000 made-up payments for session S.9 (Why a query is slow).
-- SYNTHETIC DATA, made by the database itself with generate_series: every value is
-- arithmetic on the row number i, so every run makes exactly the same rows.
-- Same columns as payments.sql's payments table; handles end in @example.
-- Data card: README.md in the same folder. Runs on PostgreSQL 15 or later.

SET TIME ZONE 'Asia/Kolkata';

DROP TABLE IF EXISTS payments;

CREATE TABLE payments (
  payment_id        bigint PRIMARY KEY,
  order_id          bigint NOT NULL,
  merchant_id       integer NOT NULL,          -- 1 to 40
  amount            numeric(10,2) NOT NULL,    -- rupees, 10.00 to 999.99
  payer_handle      text NOT NULL,
  payer_phone_last4 text NOT NULL,
  reference         text NOT NULL,             -- 12 digits, different on every row
  status            text NOT NULL,             -- success, failed or pending
  created_at        timestamptz NOT NULL       -- November 2026, India time
);

INSERT INTO payments
SELECT i                                                       AS payment_id,
       1000000 + i                                             AS order_id,
       1 + (i * 7) % 40                                        AS merchant_id,
       round((1000 + (i * 7919) % 99000) / 100.0, 2)           AS amount,
       'payer' || (i * 31 % 9000) || '@example'                AS payer_handle,
       lpad((i * 37 % 10000)::text, 4, '0')                    AS payer_phone_last4,
       lpad(((i * 2654435761) % 1000000000000)::text, 12, '0') AS reference,
       CASE WHEN i % 23 = 0 THEN 'failed'
            WHEN i % 97 = 0 THEN 'pending'
            ELSE 'success' END                                 AS status,
       timestamptz '2026-11-01 00:00:00+05:30'
         + (i * 13 % 2592000) * interval '1 second'            AS created_at
FROM generate_series(1::bigint, 200000::bigint) AS g(i);

-- Statistics for the planner, read from every row (not a random sample), so the
-- plans and their cost estimates come out the same on every device.
SET default_statistics_target = 1000;
ANALYZE payments;
RESET default_statistics_target;

-- A helper for the lab's check: true when the plan for a query uses an index.
CREATE FUNCTION uses_index(query text) RETURNS boolean LANGUAGE plpgsql AS $$
DECLARE
  line text;
BEGIN
  FOR line IN EXECUTE 'EXPLAIN (COSTS OFF) ' || query LOOP
    IF line ~ 'Index Scan|Index Only Scan|Bitmap Index Scan' THEN
      RETURN true;
    END IF;
  END LOOP;
  RETURN false;
END
$$;
