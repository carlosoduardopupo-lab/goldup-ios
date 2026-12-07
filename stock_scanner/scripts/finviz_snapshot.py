import csv, html, json, re, subprocess, sys, time, datetime
TICKERS = "AAPL GOOGL GOOG MSFT NVDA AMZN META AVGO TSLA WMT MU AMD COST CSCO PLTR PANW INTC AMGN CRWD TXN AMAT NFLX LIN LRCX GILD".split()
FIELDS = ["Index","Market Cap","Recom","Income","Price","Target Price","Book/sh","Insider Own","ROIC","Option/Short"]
rawdir, outdir = sys.argv[1], sys.argv[2]
pair = re.compile(r'snapshot-td-label">(.*?)</div>.*?snapshot-td-content">(.*?)</div>', re.S)
rows, errors = [], []
for t in TICKERS:
    path = f"{rawdir}/{t}.html"
    r = subprocess.run(["curl","-sSL","--max-time","30","-o",path,"-w","%{http_code}",f"https://finviz.com/quote.ashx?t={t}"],capture_output=True,text=True)
    if r.stdout != "200":
        errors.append(f"{t}: HTTP {r.stdout} {r.stderr.strip()}"); time.sleep(3); continue
    page = open(path, encoding="utf-8", errors="replace").read()
    data = {}
    for lab, val in pair.findall(page):
        lab = html.unescape(re.sub(r"<.*?>","",lab)).strip()
        val = html.unescape(re.sub(r"<.*?>","",val)).strip()
        data.setdefault(lab, val)
    row = {"Ticker": t, **{f: data.get(f, "N/A") for f in FIELDS}}
    rows.append(row)
    print(row, flush=True)
    time.sleep(3)
stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
with open(f"{outdir}/finviz_snapshot.csv","w",newline="") as f:
    w = csv.DictWriter(f, fieldnames=["Ticker"]+FIELDS); w.writeheader(); w.writerows(rows)
json.dump({"fetched_at": stamp, "source": "finviz.com quote pages", "rows": rows}, open(f"{outdir}/finviz_snapshot.json","w"), indent=2)
print("ERRORS:", errors)
