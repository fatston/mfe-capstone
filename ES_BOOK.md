# ES order book

This project is for paper trading research only. The Chrome dashboard is read-only and starts with synthetic data.

## Chrome dashboard

Start the local dashboard with Python 3.11 or newer.

~~~powershell
python es_dashboard.py
~~~

Open http://127.0.0.1:8765 in Chrome. The page shows up to five bid and ask levels. Both size columns share the same scale. Use Pause to freeze the replay clock, Resume to keep playing, or Restart to return to the first quote. The synthetic sequence includes a depth reset and recovery. Press Ctrl+C in the terminal to stop the dashboard.

Use `--port` to select a different local port. Replay uses only synthetic data and needs no broker connection.

## Command-line snapshot

Run the repeatable offline example with Python 3.11 or newer.

~~~powershell
python es_book.py
~~~

This uses synthetic data and the standard library. Each row pairs bid and ask quantities in contracts with prices in index points. The best quotes appear first. A bid of 6000.00 and ask of 6000.25 give a one-tick spread and midpoint of 6000.125. A midpoint can lie between valid quote prices.

The book applies inserts, updates and deletes by position on each side. A depth reset clears both sides. The command withholds snapshots with missing sides, invalid updates, unsorted quotes or a locked or crossed spread.

## Optional IBKR snapshot

Sign in manually to the Paper Trading session in TWS or IB Gateway. Enable socket clients, keep Read-Only API enabled, restrict connections to localhost and check the configured socket port. CME Level 2 API access is needed. The port alone does not identify a paper or live session.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-depth.txt
.\.venv\Scripts\python es_book.py --ibkr 202703 --port 7497
~~~

Replace the example March 2027 expiry with the intended listed ES contract month in YYYYMM format. Use March, June, September or December. There is no automatic rollover.

The client connects to 127.0.0.1 using client number 72 with a five-second connection deadline. It requests five rows from CME for one contract, observes for five seconds, cancels and disconnects. A valid result can have fewer than five rows on either side. This is a single snapshot of displayed liquidity. No prices are saved. A failed request exits nonzero without substituting demo prices.

Run the offline tests with python -B -m unittest -v.
