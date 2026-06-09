# USPS API setup and multi-business package tracking notes

Session learning: USPS official tracking is the right primary path for recurring/productized tracking, but the user may hesitate because the USPS portal asks for business details.

## Credentials vs payment

USPS API “creds” are API credentials, not payment credentials:
- Consumer Key
- Consumer Secret

They are obtained by creating a USPS developer/customer onboarding portal account, creating an app, and enabling/adding the Tracking API product. Do not ask the user to paste secrets into chat.

## OAuth token request

```bash
curl -s -X POST "https://apis.usps.com/oauth2/v3/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "grant_type=client_credentials" \
  --data-urlencode "client_id=$USPS_CONSUMER_KEY" \
  --data-urlencode "client_secret=$USPS_CONSUMER_SECRET" \
  --data-urlencode "scope=tracking"
```

Expected output includes `access_token`, `token_type`, `expires_in`, and scope info. Cache the token until near expiry.

## Tracking request

```bash
curl -s "https://apis.usps.com/tracking/v3/tracking/$TRACKING_NUMBER?expand=DETAIL" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Accept: application/json"
```

Use `expand=DETAIL` when the user needs event history. For only delivered/not-delivered/date, summary may be enough if USPS returns delivery status/date, but detail is safer for verification.

## Rate-limit posture

Assume rate limits exist even if not visible during setup.

Implementation discipline:
- Cache delivered results and stop polling them.
- Poll in-transit shipments on a schedule, not in tight loops.
- Store `source`, `retrieved_at`, raw carrier status, normalized status, and delivery date if present.
- Back off on 429s.
- Do not equate transient `no information` with invalid tracking numbers; retry later or via fallback.

## Multi-business authorization framing

If the product tracks packages for multiple customer businesses, register the app under the operator/platform (e.g. Pathway) unless USPS specifically requires separate tenant apps.

Safe description:

> Pathway provides operations tooling for restaurant businesses. Customers authorize Pathway to collect purchase/order/invoice data from vendor portals and email inboxes. We use USPS Tracking API to retrieve delivery status for package tracking numbers associated with those customer-authorized business orders so operators can see whether supplies/documents have arrived.

Risks / avoid:
- Tracking random unrelated packages.
- Saying “we scrape arbitrary businesses” without customer authorization context.
- Using package data outside the customer’s authorized operational workflow.

## Fallback stack

1. USPS official Tracking API.
2. Third-party tracking API if chosen.
3. Browser/rendered fallback using Browse.sh/Browserbase skills or a third-party rendered tracker.
4. Return grounded unavailable/not found with source and timestamp.
