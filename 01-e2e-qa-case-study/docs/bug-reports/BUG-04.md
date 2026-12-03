# BUG-04: Catalog search builds SQL by string formatting → HTTP 500 on quotes; injectable

| Field | Value |
|---|---|
| ID | BUG-04 |
| Component | Catalog search (`GET /?q=...`) |
| Severity | **Critical** (availability: user-controlled 500s; security: SQL injection) |
| Priority | P1 |
| Environment | BookHaven demo build (this repo), 2026-12-03 |
| Status | Open — reproduced by `tests/test_bh_defects.py::test_search_handles_quote_characters_safely` (xfail strict) |
| Evidence | `reports/evidence/bug-04-search-500.png` + curl transcript below |

## Summary
The search query is interpolated into SQL with `%`-formatting instead of bound parameters.
Two consequences, both verified live:

1. **Crash (availability):** a benign apostrophe breaks the SQL string.
   ```
   $ curl -s -o /dev/null -w "HTTP %{http_code}\n" "http://127.0.0.1:8001/?q=can%27t"
   HTTP 500
   ```
   Server log (real traceback, 2026-12-03):
   ```
   sqlite3.OperationalError: near "t": syntax error
     File ".../bookhaven/server.py", line 161, in catalog
       books = conn.execute(sql).fetchall()
   ```
2. **Injection (security):** the tautology payload returns **all 8 catalog rows** instead of
   none:
   ```
   $ curl -s "http://127.0.0.1:8001/?q=%27+OR+%271%27+LIKE+%271" | \
       grep -o 'data-testid="catalog-book-[0-9]*"' | wc -l
   8
   ```

## Steps to reproduce
1. Open the catalog and search for `can't` → error 500 page.
2. Search for `' OR '1' LIKE '1` → the full catalog is listed regardless of the "filter".

## Root cause (first principles)
SQL engines distinguish **code** (SQL text) from **data** (values) at parse time. String
formatting ships user data *inside the code region*, so quote characters flip data into code.
Bound parameters keep code and data in separate wire-protocol fields — the driver guarantees
the value can never be parsed as SQL. This is why "sanitize with string replaces" is never an
acceptable fix: escaping rules are dialect- and context-dependent, while parameterization is
structural.

## Suggested fix
`conn.execute("SELECT * FROM books WHERE title LIKE ? OR author LIKE ? ORDER BY title",
              (f"%{q}%", f"%{q}%"))` — parameters carry the wildcards too.

## Regression coverage
`xfail(strict=True)`; asserts HTTP 200 for the quote payload. A follow-up hardening test
should also pin the injection payload to return 0 rows.
