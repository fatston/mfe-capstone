# ES order book

This project is for market-data research. The Chrome dashboard is read-only and starts with synthetic data.

## Chrome dashboard

Start the local dashboard with Python 3.11 or newer.

~~~powershell
python es_dashboard.py
~~~

Open http://127.0.0.1:8765 in Chrome. The page shows up to five bid and ask levels. Both size columns share the same scale. Use Pause to freeze the replay clock, Resume to keep playing, or Restart to return to the first quote. The synthetic sequence includes a depth reset and recovery. Press Ctrl+C in the terminal to stop the dashboard.

Use `--port` to select a different local port. Replay uses only synthetic data and needs no broker connection.

Depth imbalance compares the summed bid and ask sizes over the same number of near levels, from three to five per side. A signed imbalance of ±30% or more highlights the heavier side after one continuous second of active source time. Pause freezes the timer. Stale, shallow, or invalid depth clears the highlight. Replay demonstrates a brief crossing followed by sustained bid-heavy and ask-heavy depth.

## IBKR regular-account dashboard

Sign in to your regular IBKR account in TWS or IB Gateway. In **API → Settings**, enable socket clients, keep **Read-Only API** enabled, restrict connections to localhost, and note the configured socket port. Use the API settings under **Global Configuration** in TWS or **Configure → Settings** in IB Gateway.

~~~powershell
python -m pip install -r requirements-depth.txt
$ibkrPort = Read-Host 'Configured IBKR API socket port'
python es_dashboard.py --regular 202703 --ibkr-port $ibkrPort --confirm-regular --confirm-read-only
~~~

Replace `202703` with the listed quarterly ES month you want to watch. Use the two confirmation flags after verifying your login mode and Read-Only API. Open http://127.0.0.1:8765 in Chrome and look for **IBKR regular · Read-only · CME**. CME Level 2 API data is required for depth. Confirm the two-sided ladder first, then check the options IV panel. Missing options data has its own status. Press Ctrl+C to stop the subscriptions and disconnect.

## IBKR paper depth dashboard

Sign in manually to Paper Trading in TWS or IB Gateway. Enable socket clients, restrict connections to localhost, and verify that Read-Only API is enabled. Use your configured API port. A port number alone cannot identify the account mode. The feed requires CME Level 2 permissions and an explicit quarterly ES month.

~~~powershell
python -m pip install -r requirements-depth.txt
python es_dashboard.py --paper 202703 --ibkr-port 7497 --confirm-paper --confirm-read-only
~~~

Use both confirmation flags only after verifying the session settings. The app subscribes to one direct CME ES depth stream. A reset clears the ladder until fresh quotes arrive. Depth older than three seconds is withheld. A denied or disconnected feed shows its state and stays in paper mode. Restart the command to reconnect. Ctrl+C cancels the subscription where possible and disconnects.

The display delay starts at the local depth callback and ends when Chrome renders the update in an animation frame. p50 and p95 cover the most recent 512 distinct displayed updates, with coalesced updates excluded. Quote age and mean publication interval are shown separately. Exchange-to-callback delay is unavailable because the feed lacks a trusted exchange timestamp for that measurement.

## Short-dated options IV

Both IBKR modes look up qualified options on the exact ES future in the ladder. The dashboard checks expiries three to five calendar days away in Chicago, preferring four days and then the earlier date on a tie. It picks the call and put at the shared strike closest to the fresh midpoint, with the lower strike on a tie. The pair stays fixed while eligible. Restart the dashboard to refresh it.

The displayed annualized percentage averages the two IBKR model IV values. Both legs must be current within 30 seconds. CME options and underlying market data permissions are required. The panel reports stale, delayed, missing and permission-denied data when detected. Replay has a separate synthetic reference with a fixed example expiry and strike.

## Five-minute volatility comparison

The dashboard samples fresh ES midpoints every five seconds. After 61 observations, it shows the square root of the sum of the 60 squared log returns as a percentage. It compares that value with the annualized IV from the start of the same window, scaled by the square root of five minutes divided by 365 days. The scaling assumes a steady rate of variation.

The amber highlight appears when realized variation is more than 1.25 times the estimate. It can appear alongside a depth imbalance highlight. A quote gap restarts the window, and an unavailable start-of-window IV leaves the comparison blank. The built-in replay runs for five and a half minutes and shows both highlights at around 5:20.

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

Install `requirements-depth.txt` and run the offline tests with `python -B -m unittest -v`. The suite uses fake brokers and local test servers.
