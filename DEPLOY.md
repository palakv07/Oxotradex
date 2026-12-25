# Free deployment (Render + Neon)

1. Create a free Postgres project at neon.tech. Copy the **direct** connection string (`postgresql://...?sslmode=require`).
2. At render.com choose New > Blueprint and pick this repo.
3. Paste the string as `DATABASE_URL` and apply.
4. Open the service URL, register your account, then set `ALLOW_REGISTRATION=false` in Render > Environment.
5. In Connections, add your Alpaca **paper** keys and, optionally, an LLM key.

## Limits
- The free service sleeps when idle, so the first request is slow.
- No background worker: scans run only when you click the scan button, and open positions are not monitored automatically.
- Trades, positions and the kill switch are shared by all accounts. Keep it to one user.
