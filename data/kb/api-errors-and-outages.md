---
title: API Errors and Outages
category: technical
---

# API Errors and Outages

## Checking for an outage
Check the public status page first. A spike of 500 or 503 errors across many requests usually means a platform incident, not a problem in the customer's integration.

## What customers should do
Retry failed requests with exponential backoff. Include the request ID from the error response whenever contacting support.

## Uptime commitments (SLA)
Pro plan: 99.5% monthly uptime. Enterprise plan: 99.9% monthly uptime.
Enterprise service credits: 10% of the monthly fee if uptime falls below 99.9%, and 25% if it falls below 99.0%. Credits are requested through support within 30 days.

## Enterprise priority handling
Enterprise outages are priority 1, with a first response within 1 hour and an assigned engineer who stays on the ticket until it is resolved.