---
title: Data Sync Troubleshooting
category: technical
---

# Data Sync Troubleshooting

## Quick checks
1. Both devices are signed in to the same account.
2. The app is on the latest version.
3. The device clock is correct. Sync fails if the clock is off by more than 5 minutes.

## Fix steps
1. Open Settings, then Sync, then select Sync now.
2. Sign out and sign back in on the affected device.
3. Clear the local cache (Settings, then Storage, then Clear cache). Unsynced changes are not lost, because they are saved to the cloud first.

## Recurring problems
If sync fails again after these steps, collect the device model, app version, and time of the last successful sync. Three or more sync failures for the same customer in 60 days should be escalated to engineering as a possible account-level issue.