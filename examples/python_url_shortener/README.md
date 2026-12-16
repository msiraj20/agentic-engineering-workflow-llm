# Pure Python URL Shortener

This example uses only the Python standard library and SQLite.

## Run

Open PowerShell:

```powershell
cd C:\GP2\examples\python_url_shortener
python app.py
```

The local server listens on `http://127.0.0.1:8080`. Keep that window open.

In another PowerShell window, create a short link:

```powershell
$body = @{ url = "https://example.com"; code = "mycode" } | ConvertTo-Json
Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8080/api/urls" `
  -ContentType "application/json" `
  -Body $body
```

Open `http://127.0.0.1:8080/mycode` to follow the redirect. Replace `mycode`
with the code returned by the API if no custom code was provided.

Other endpoints:

- `GET /health` checks server/database availability.
- `GET /api/urls/{code}/analytics` returns click count and latest click time.

## Test

Stop the server if running, then run:

```powershell
python -B -m unittest -v test_app
```

Tests use a temporary SQLite database and an ephemeral local port.
