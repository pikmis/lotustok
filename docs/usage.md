# Community activity

The project records aggregate snapshots here so readers can compare releases without needing access to the production database. These figures are maintainer-reported. The raw records are private.

## Account activity

At **19:14 UTC on 22 December 2026**, the server had seen **906** distinct account IDs. **153** had checked in during the previous 24 hours, **303** during the previous seven days, and **155** first appeared in those seven days.

The [server](../lotustokserver/badges.py) keeps one row per account ID in `seen` and limits updates to the last-seen timestamp to once every ten minutes. A check-in can occur without account verification. One person can use multiple accounts. These figures describe accounts and cannot establish a unique person or installation count.

Maintainers can reproduce the calculation on a current snapshot with SQLite. Save the time of the query alongside the result.

```sql
SELECT datetime('now') AS snapshot_utc,
       COUNT(*) AS accounts,
       SUM(last > unixepoch() - 86400) AS active_24h,
       SUM(last > unixepoch() - 604800) AS active_7d,
       SUM(first > unixepoch() - 604800) AS new_7d
FROM seen;
```

## Update traffic

Available live access logs for **1 November through 21 December 2026**, using the date recorded by the server, contained **73** matching APK responses.

| Update version | HTTP 200 responses |
| --- | ---: |
| 1.3.0 | 33 |
| 1.4.0 | 4 |
| 1.5.0 | 36 |

The count includes GET requests to `/updates/lotustok-<version>.apk` returning HTTP 200 with more than 100,000,000 bytes sent. It excludes partial responses (206), rotated archives, Telegram distribution, and GitHub source archives. Logs can be incomplete and repeat requests count again. A response does not establish a completed download or installation.
