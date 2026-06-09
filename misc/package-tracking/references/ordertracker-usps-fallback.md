# Ordertracker USPS fallback

Use this only for one-off package-status lookups when official USPS API credentials are unavailable and the USPS public page is blocked/challenged. It is a fallback, not the primary source.

## Why this matters

USPS public tracking may return Akamai `Access Denied` from normal browser/curl sessions. In one session, the official public page was blocked, but Ordertracker rendered usable current status for USPS-style tracking numbers after a headed local browser allowed the Cloudflare Turnstile flow to complete.

Do not record this as "USPS is broken". The durable lesson is the fallback sequence and verification shape.

## Browse CLI sequence

```bash
# A headed local browse session was important; headless stayed as placeholders for some pages.
browse stop --session ot >/dev/null 2>&1 || true
browse open "https://www.ordertracker.com/track/<TRACKING_NUMBER>" \
  --local --headed --session ot --timeout 45000 --wait load
browse wait timeout 12000 --local --session ot
```

For each number, extract the rendered DOM:

```bash
browse eval '(()=>{
  const txt=s=>document.querySelector(s)?.innerText?.trim()||null;
  return {
    heading: txt("[data-status-heading]"),
    label: txt("[data-status-label]"),
    sublabel: txt("[data-status-sublabel]"),
    tracking: txt("[data-trackingnumber] td:last-of-type"),
    carriers: txt("[data-carriers] td:last-of-type"),
    transit: txt("[data-transit-daysInTransitHumanReadable] td:last-of-type"),
    shipping: txt("[data-transit-shippingDateHumanReadable] td:last-of-type"),
    delivery: txt("[data-transit-deliveryDateHumanReadable] td:last-of-type"),
    estimated: txt("[data-forecast-estimatedDeliveryDateHumanReadable] td:last-of-type"),
    statusCode: document.querySelector("[data-status-code]")?.className,
    events: [...document.querySelectorAll("[data-events] .tracker-item")]
      .slice(0,3)
      .map(e=>e.innerText.trim().replace(/\s+/g," "))
  };
})()' --local --session ot
```

## Classification

- Delivered:
  - `heading` is `Delivered`, and/or `statusCode` contains `delivered`.
  - Use `delivery` if it is a real date, not a placeholder.
- In transit / out for delivery:
  - `heading` may be `Estimated delivery`.
  - `statusCode` contains `transit`.
  - Events may mention "out for delivery".
  - Do not put an estimated date in the delivery-date column.
- No information:
  - `heading` is `Status`, `label` is `No information`, or event says the shipment cannot be found.
  - `statusCode` contains `unknown`.
  - Report no delivery date.
- Still loading / placeholder:
  - Fields are `...` or `..................` and `statusCode` lacks a terminal class.
  - Wait longer, retry headed, or force carrier query.

## Carrier-forcing retry

If the generic page stays as placeholders, try forcing likely carriers:

```bash
for carrier in "PITNEY BOWES" "UPS" "YANWEN" "USPS"; do
  encoded=$(python3 - <<PY
import urllib.parse
print(urllib.parse.quote("$carrier"))
PY
)
  browse open "https://www.ordertracker.com/track/<TRACKING_NUMBER>?carriers=$encoded" \
    --local --headed --session ot --timeout 45000 --wait load
  browse wait timeout 15000 --local --session ot
  # run the extraction eval again
done
```

This helped distinguish true `No information available` from a page that was merely stuck loading.

## Verification checklist

Before reporting:
- Confirm the rendered `tracking` field equals the input tracking number.
- Confirm delivered date is not a placeholder.
- Do not trust the first page if the status fields are all `...`; wait/retry.
- Mention if the result is from a third-party fallback rather than USPS official API when that distinction matters.