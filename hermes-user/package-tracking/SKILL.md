---
name: package-tracking
description: Track package/shipment status across carriers, especially one-off USPS lookups where the user provides tracking numbers and wants delivery status + delivery date. Covers official carrier APIs first, browser/Browse.sh skills, and cautious third-party fallback extraction.
version: 1.0.0
author: Hermes
license: private
metadata:
  hermes:
    tags: [logistics, tracking, usps, shipping, browser, browse]
---

# Package Tracking

## When to use

Use this skill when the user asks for current delivery/shipping status for one or more tracking numbers, especially:
- USPS delivery status and delivered date.
- Bulk one-off reconciliation of tracking numbers.
- "Is this delivered yet?" / "when was it delivered?" questions.

Keep the final answer compact: table with tracking number, status, delivered yes/no, delivery date. Add short notes only for ambiguous/not-found/in-transit entries.

## Preferred workflow

1. Normalize tracking numbers.
   - Strip spaces/dashes/prefixes.
   - Preserve the original number in the final table.
   - Do not publish screenshots/logs containing full tracking numbers unless the user explicitly asks.

2. Try the official carrier API first when credentials are available.
   - USPS modern API: `apis.usps.com/tracking/v3/tracking/{trackingNumber}?expand=DETAIL` with OAuth2 `scope=tracking`.
   - If no USPS credentials are present, do not pretend. Use browser or third-party fallback and state the source/limitation if relevant.

3. If the user gives Browse.sh skill URLs, install with `browse skills add`, not `npx skills add`.
   - Correct form: `browse skills add usps.com/track-package-854rdc`
   - Correct form: `browse skills add tools.usps.com/track-a-package-use-this-number-for-test-49gcl7`
   - The full `https://browse.sh/skills/...` URL is for human viewing; the CLI argument is `<domain>/<task-slug>`.

4. For USPS public page fallback, know the shape before wasting time.
   - `tools.usps.com/go/TrackConfirmAction...` is Akamai-protected.
   - A normal datacenter/headless browser or bare curl often sees an Access Denied/challenge page, not tracking data.
   - The robust path is official USPS API credentials or a verified/residential Browse/Browserbase session.

5. For one-off lookups without USPS creds, a third-party rendered tracking page can be acceptable if you verify the page echoed the same tracking number.
   - See `references/ordertracker-usps-fallback.md` for the Ordertracker fallback that worked for USPS-style numbers.
   - Treat third-party carrier normalization cautiously: it may identify PITNEY BOWES/UPS/YANWEN alongside USPS for consolidator shipments.
   - Prefer current status + delivered date over full event history unless the user asks for history.

## USPS API Setup Guidance

Use this when the user decides to set up official USPS API access.

- USPS “credentials” means API credentials, not payment credentials: Consumer Key + Consumer Secret from the USPS developer/customer onboarding portal.
- Register the app under the platform/operator business (for example, Pathway) when tracking numbers come from customer-authorized order/invoice/vendor data across multiple businesses.
- Do not ask the user to paste secrets into chat. Have them set env vars or configure the deployment secrets manager.
- Use OAuth client credentials with `scope=tracking`, then call the Tracking v3 endpoint with `expand=DETAIL` for event history.
- Assume rate limits exist. Cache tokens, cache tracking responses, stop polling delivered packages, and back off on 429s.

Safe USPS/business-purpose language:
> The platform provides operations/order-management tooling. Customers authorize the platform to collect purchase/order/invoice data from vendor portals and email inboxes. Tracking API calls retrieve delivery status for tracking numbers associated with those authorized customer business orders.

Avoid describing the use case as “scraping random businesses” or tracking unrelated packages. The durable requirement is authorization from the customer/business whose order data produced the tracking number.

See `references/usps-api-setup-and-business-use.md` for OAuth commands, endpoint notes, and multi-business approval positioning.

## Output rules

For each tracking number, return:
- `status` — raw visible status if possible, e.g. `Delivered`, `In transit / out for delivery`, `No information available`.
- `delivered` — Yes/No.
- `delivery_date` — date only if delivered; otherwise `—`.

Example:

```text
Tracking number              Status                         Delivered?   Delivery date
9434...                      Delivered                       Yes          May 26, 2026
9434...                      In transit / out for delivery   No           —
```

## Pitfalls

- Do not classify `Estimated delivery` as delivered. Delivered requires status text like `Delivered` and/or an actual delivery date field.
- Do not confuse `No information available` with delivered. It means no usable tracking data was found from that source.
- Do not report dates from placeholder cells like `..................`.
- If a page is still loading and shows `...`, wait/retry or force a carrier; do not emit the placeholders.
- If retrying with explicit carriers still yields `No information`, report `No information available`, not an invented USPS status.

## References

- `references/ordertracker-usps-fallback.md` — DOM selectors and notes from a successful one-off USPS fallback through Ordertracker.