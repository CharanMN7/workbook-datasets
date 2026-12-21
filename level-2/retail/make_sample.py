"""Draw this folder's sample of UCI's Online Retail II for the project proj-retail-customers.

Source: Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository.
https://doi.org/10.24432/C5CG6D. Licensed under CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/). Changes: see the data card, ../README.md.

Usage, with duckdb (run on 22 Dec 2026 with duckdb 1.5.1):
    1. Download online_retail_ii.zip from https://archive.ics.uci.edu/dataset/502/online+retail+ii
       and unzip online_retail_II.xlsx next to this script.
    2. python make_sample.py
It writes online_retail_ii_2009-2010_sample.csv.gz and online_retail_ii_2010-2011_sample.csv.gz.
The sample is deterministic: the same file always gives the same lines.
"""
import duckdb

RATE = 3  # percent of customer ids, and of guest invoices, kept whole

con = duckdb.connect()
con.execute("INSTALL excel")
con.execute("LOAD excel")
# Read every cell as text: the Invoice column starts with numbers and later holds 'C489449'.
con.execute("""
    CREATE TABLE r AS
    SELECT row_number() OVER () AS rn, *
    FROM (
        SELECT '2009-2010' AS sheet, *
        FROM read_xlsx('online_retail_II.xlsx', sheet = 'Year 2009-2010', all_varchar = true)
        UNION ALL
        SELECT '2010-2011' AS sheet, *
        FROM read_xlsx('online_retail_II.xlsx', sheet = 'Year 2010-2011', all_varchar = true)
    )
""")
# Whole customers (every line of a sampled customer id) and whole guest invoices.
con.execute(f"""
    CREATE TABLE s AS
    SELECT * FROM r
    WHERE ("Customer ID" IS NOT NULL AND md5_number("Customer ID") % 100 < {RATE})
       OR ("Customer ID" IS NULL AND md5_number(Invoice) % 100 < {RATE})
""")
for sheet in ["2009-2010", "2010-2011"]:
    # Excel stores dates as day counts from its 1900 epoch (written 1899-12-30 to allow for
    # its 1900 leap-year bug) and prices as binary floats: write both as plain text.
    con.execute(f"""
        COPY (
            SELECT Invoice, StockCode, Description, Quantity,
                   strftime(TIMESTAMP '1899-12-30'
                            + to_seconds(CAST(round(CAST(InvoiceDate AS DOUBLE) * 86400) AS BIGINT)),
                            '%Y-%m-%d %H:%M:%S') AS InvoiceDate,
                   CAST(CAST(Price AS DOUBLE) AS VARCHAR) AS Price,
                   "Customer ID", Country
            FROM s WHERE sheet = '{sheet}' ORDER BY rn
        ) TO 'online_retail_ii_{sheet}_sample.csv.gz' (HEADER, COMPRESSION gzip)
    """)
print(con.sql("""
    SELECT sheet, count(*) AS lines, count(DISTINCT "Customer ID") AS customers,
           count(*) FILTER (WHERE "Customer ID" IS NULL) AS guest_lines
    FROM s GROUP BY sheet ORDER BY sheet
"""))
