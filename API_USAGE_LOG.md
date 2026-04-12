# Arduino IoT Cloud API Usage Log

## Current API Call Schedule

| Job Name | Schedule | API Calls per Run | Daily Calls |
|----------|----------|-------------------|-------------|
| **Arduino IoT Battery Monitor - Hourly** | Every hour (0 * * * *) | 3 (token + properties + timeseries) | **72** |
| **battery-voltage-monitor-7am** | Daily 7:00 AM PT | 3 (token + properties + timeseries) | **3** |
| **battery-trend-analysis-730am** | Daily 7:30 AM PT | 3 (token + properties + timeseries) | **3** |

**Total Estimated Daily API Calls: ~78**

---

## Last Run Status

| Job | Last Run | Status | Duration |
|-----|----------|--------|----------|
| Hourly Monitor | 2026-03-26 ~23:03 PT | ✅ OK | 72s |
| 7am Daily Report | 2026-03-26 07:00 PT | ❌ **TIMEOUT** | 120s (hit limit) |
| 7:30am Trend Analysis | 2026-03-26 07:30 PT | ❌ **TIMEOUT** | 180s (hit limit) |

---

## Potential Issues

1. **Job Overlap**: Hourly job + daily jobs may overlap at 7:00 AM and 7:30 AM
2. **Timeout Errors**: Daily jobs failing due to 120s/180s timeout limits
3. **Token Caching**: OAuth token is fetched fresh every run (no caching)

---

## Rate Limit Information

Arduino IoT Cloud API limits (from documentation):
- **Free tier**: 10,000 requests/day
- **Rate limit**: ~100 requests/minute

Current usage (~78 calls/day) is well within limits.

**Where are you seeing rate limit messages?**
- Arduino IoT Cloud dashboard?
- Error logs?
- Email notifications?

Please share the exact error message so I can pinpoint the issue.

---

## Recommended Fixes

1. **Reduce API calls by caching OAuth tokens** (valid for 1 hour)
2. **Stagger daily jobs** to avoid overlap with hourly
3. **Increase timeout** for daily jobs (currently 120s/180s may not be enough)
4. **Disable or consolidate** duplicate monitoring jobs

Last updated: March 27, 2026 02:20 AM Asia/Shanghai
