# Invoices, payments & client deposits

## Invoice lifecycle

`draft` → `confirmed` → (optional) `cancelled`

Totals are server-authoritative. The **header** (client, issue date, notes) is draft-only; the **pieces and services** stay editable until the invoice is printed — see [Changing an invoice](#changing-an-invoice).

## Listing & filters

`GET /api/v1/invoices/` (paginated with `limit`/`offset`; the UI uses 25 per page). Query params: `search`, `status`, `client`, `issue_date` (exact), `issue_date_from` / `issue_date_to` (inclusive, `YYYY-MM-DD`).

## Payment method & deposits

- Every `Payment` has a `method`: `cash` (كاش, default), `instapay` (انستا), `wallet` (محفظة). Accepted by `POST /invoices/{id}/confirm/` (with `amount_paid`), `POST /invoices/{id}/pay/` and `POST /clients/{id}/deposits/`; returned on statement deposits.
- `POST /clients/{id}/deposits/` also takes an optional `invoice` (id). It must belong to that client and be confirmed, and `amount` cannot exceed the invoice's `amount_remaining` (400 otherwise). Without `invoice` it is a general deposit.
- UI: «إضافة وديعة» button on the invoices list opens a dialog (client picker → optional open invoice → amount → method → notes).

## Cash box (الخزنة)

- `GET /api/v1/payments/` — read-only list of all `Payment` rows (client receipts), newest first, paginated. Filters: `client`, `invoice`, `method`, `date`, `start_date`, `end_date` (on `paid_at`), `search` (client name/phone, invoice number, notes).
- `GET /api/v1/payments/summary/` — same filters; returns `total_payments`, `count`, `by_method[]`.
- UI «الخزنة» (sidebar): two buttons — المدفوعات (payments) and المصروفات (expenses, from `/expenses/`) — with a client filter and a from/to date filter that apply to both. Summary cards show total payments, total expenses and net (payments − expenses) for the current filters.

## Changing an invoice

Print status, not confirmation, is what closes an invoice to changes.

- Pieces and services can be **added, edited and removed** while the invoice is **not printed and not cancelled** — so a confirmed bill is still open for changes. `printed_at` (or a cancellation) rejects all of it with 400.
  - add: `POST .../pieces/`, `POST .../items/`
  - edit: `PATCH .../pieces/{id}/`, `PATCH .../items/{id}/`
  - remove: `DELETE .../pieces/{id}/`, `DELETE .../items/{id}/`
- `POST /api/v1/invoices/{id}/print/` stamps `printed_at` the **first** time an invoice is printed (later prints keep the original time). Cancelled invoices cannot be printed. `printed_at` is exposed read-only on the invoice.
- Every change recalculates the invoice totals. On a **confirmed** invoice it is rejected if no item would remain, or if `amount_paid` would exceed the new `total` (`{"amount": ...}`, 400) — so lower a payment before lowering a bill. Adding only raises the total, so it never hits that guard; it does reopen `amount_remaining` and clears `is_settled`.
- The invoice **header** stays draft-only (apart from `discount_amount`, below), and `confirm` / `delete` stay draft-only.
- UI: pieces and services on a confirmed, unprinted invoice carry «تعديل» / «حذف» buttons plus «إضافة خدمة لهذه القطعة» and «تعديل القطعة (المقاس / العدد)», and the «إضافة قطعة / خدمة» card stays open. A note above the list says the bill is confirmed but still changeable; after printing it says the invoice is frozen. Editing (not adding) on a confirmed invoice asks for confirmation first, since the total moves.
- UI: the «إضافة قطعة / خدمة» form is two panels — size, count and price on the right, category and service on the left. When the form itself is narrower than `40rem` (phones, small windows beside the sidebar) it stacks into one column: size → service → count and price.
- UI: «طباعة» button in the invoice form header; the invoice discount is a «خصم الفاتورة» button (opens a dialog) next to «حفظ الرأس»; the client is chosen with a searchable picker (name or phone, server-side `?search=`); the client name is shown in a large sticky banner (and again above «إضافة قطعة / خدمة») with the client's debt (`balance_due` from the statement). The first line of the notes is auto-set to «على العميل مديونية: X» or «لا توجد مديونية» for editable invoices.

## Pieces (physical items)

An invoice is a list of **pieces**. A piece is one physical item (for example glass `3 × 2`) that can carry **one or more services**, each with its own price.

Example: piece `3 × 2` with area glass + perimeter polish + a fixed install fee.

| Field | Meaning |
|-------|---------|
| `length` / `width` | **Centimetres** (converted to metres, ÷100, when pricing). Shared dimensions for every service on the piece. Required when any service uses `area` or `perimeter`. |
| `quantity` | How many identical pieces (عدد القطع). A **whole number** (`PositiveIntegerField`), default `1`, minimum `1`. A fraction is rejected with 400 `{"quantity": ...}` — on create, on update and as `piece_quantity` on `POST .../items/`. It is sent and returned as a JSON **integer**, not a decimal string. |
| `piece_subtotal` | Sum of service `line_total` values **for one** piece |
| `piece_total` | `piece_subtotal × quantity` |
| `items` | Services applied to this piece |

Invoice `subtotal` = sum of all `piece_total`. The net amount = `subtotal` minus invoice `discount_amount`.

#### Invoice total rounding (5-step)

The billed invoice `total` is the net amount **rounded to a whole unit, then up to the next multiple of 5** (`round_invoice_total` in `apps/services/pricing.py`, step size `TOTAL_STEP = 5`):

1. drop the fraction to the nearest whole unit — `9.60 → 10`, `9.20 → 9`;
2. round that whole unit **up** to the next multiple of 5 — `93 → 95`, `97 → 100`, `95 → 95`.

Order matters: `95.20` bills as `95.00`, not `100.00`. `total` is therefore always a multiple of 5 and may be **greater** than `subtotal − discount_amount`; the gap is exposed read-only as `rounding_adjustment` (= `total − (subtotal − discount_amount)`) and shown in the editor summary and on the print sheet as «تقريب لأقرب 5» when non-zero. Line, item and piece amounts are **not** rounded — only the invoice total. `amount_remaining`, `is_settled`, statements and dashboard sums all follow the rounded `total`.

Only a recalculation re-applies the rule, so invoices confirmed before this rule shipped keep their stored `total` until they are edited.

The invoice discount can be changed (`PATCH /invoices/{id}/` with only `discount_amount`) while the invoice is a draft, **or** while it is confirmed, not printed (`printed_at` empty) and unpaid (`amount_paid = 0`); otherwise 400. Other header fields stay draft-only. The UI has a «خصم الفاتورة» input + «تطبيق» in the summary card. The confirm panel defaults to «بدون دفع».

Removing the last service/piece (or any removal after which the discount exceeds the new subtotal) **cancels the invoice discount automatically** (`discount_amount = 0`) instead of failing.

**Auto-settle on deposit:** a standalone deposit (`POST /clients/{id}/deposits/` without `invoice`) is applied to the client's latest confirmed invoice when `amount >= amount_remaining` and `amount − amount_remaining < 50` (`AUTO_SETTLE_LIMIT` in `apps/clients/services.py`). The invoice is marked paid via a linked `Payment` of the remaining amount; any excess stays as a separate standalone deposit (client credit). Otherwise the deposit stays standalone.

### Piece rules

1. A piece must have at least one service.
2. Dimensions live on the piece, not on each service. Changing `length` / `width` recalculates every service on that piece.
3. When selecting a service in the invoice editor, if piece dimensions (`length` and `width`) are blank, they auto-fill from the service's `default_length` and `default_width` if configured.
4. `area` (one dimension) measure = `length × width ÷ 10000` (i.e. each side ÷ 100: 200×100 cm → 2 m²; width squared when length is blank). `perimeter` (two dimensions) measure = `2 × (length + width) ÷ 100`. `length` / `width` are entered in cm; `measure` is already in metres.
5. Dimension services (`area` / `perimeter`) accept an optional item-level `measure` (e.g. `30` for `2×(5+10)`). When set, line subtotal = `unit_price × measure`, `length`/`width` are ignored (and not required). The editor pre-fills it from the dimensions and lets the user override it; piece `quantity` (count) then multiplies the piece subtotal.
6. `fixed` and `quantity` services may sit on a piece that also has dimensions; `quantity` on an **item** is still the service count (holes, units), not the piece count — and an *item* quantity stays decimal (3 places), unlike the whole-number piece count.
7. Deleting the last service on a piece deletes the piece.
8. Confirm still requires at least one service (hence at least one piece).
9. A piece or service may be added to, or edited on, a **confirmed** invoice until it is printed; a confirmed invoice can never be left with zero services.

### API — pieces

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/v1/invoices/{id}/pieces/` | Create a piece with one or more services (draft, or confirmed and unprinted) |
| PATCH | `/api/v1/invoices/{id}/pieces/{piece_id}/` | Update dimensions / piece count (whole number) / notes |
| DELETE | `/api/v1/invoices/{id}/pieces/{piece_id}/` | Soft-delete the piece and its services |
| POST | `/api/v1/invoices/{id}/items/` | Add one service. Omit `piece` to create a new 1-service piece; send `piece` to attach to an existing piece |
| PATCH / DELETE | `/api/v1/invoices/{id}/items/{item_id}/` | Update or remove one service |

#### Create piece payload

```json
{
  "length": "3.000",
  "width": "2.000",
  "quantity": 1,
  "notes": "",
  "items": [
    { "service": 1, "unit_price": "10.00" },
    { "service": 2, "unit_price": "5.00" },
    { "service": 3, "quantity": "4" }
  ]
}
```

#### Invoice response (pieces)

```json
{
  "subtotal": "220.00",
  "rounding_adjustment": "0.00",
  "total": "220.00",
  "pieces": [
    {
      "id": 1,
      "length": "3.000",
      "width": "2.000",
      "quantity": 2,
      "notes": "",
      "piece_subtotal": "110.00",
      "piece_total": "220.00",
      "position": 1,
      "items": [
        {
          "id": 1,
          "piece": 1,
          "service": 1,
          "service_name": "Glass",
          "cost_method": "area",
          "unit_price": "10.00",
          "line_total": "60.00"
        },
        {
          "id": 2,
          "piece": 1,
          "service": 2,
          "service_name": "Polish",
          "cost_method": "perimeter",
          "unit_price": "5.00",
          "line_total": "50.00"
        }
      ]
    }
  ],
  "items": [ "...same service rows flattened..." ]
}
```

`items` on the invoice is a flattened read-only list of every service (same rows as nested `pieces[].items`).

### Invoice money fields

| Field | Meaning |
|-------|---------|
| `subtotal` | Sum of all `piece_total` (not rounded) |
| `rounding_adjustment` | `total − (subtotal − discount_amount)`, i.e. what the 5-step rounding added (read-only) |
| `total` | Final billed total: after discounts, whole units rounded **up** to a multiple of 5 |
| `amount_paid` | Sum of payments linked to this invoice |
| `amount_remaining` | `max(total − amount_paid, 0)` (read-only) |
| `payment_status` | `unpaid` \| `partial` \| `paid` (read-only) |
| `is_settled` | `true` when the invoice is fully paid (`amount_remaining = 0`) |

## Payment (deposit) entity

`Payment` stores every receipt from a client.

| Field | Required | Notes |
|-------|----------|-------|
| client | yes | Owner of the deposit |
| invoice | no | Set when paying against a confirmed invoice |
| amount | yes | `> 0` |
| paid_at | yes | Defaults to today |
| notes | no | Free text |

### Rules

1. Invoice-linked payments only on `confirmed` invoices.
2. Payment amount cannot exceed the invoice’s current `amount_remaining`.
3. Recording a payment increments `Invoice.amount_paid`.
4. Standalone payments (no invoice) are general client deposits.
5. Soft-deleted clients cannot receive payments.

## Confirm with payment

`POST /api/v1/invoices/{id}/confirm/`

```json
{ "amount_paid": "40.00" }
```

- Omit or `0` → confirm unpaid (`amount_paid` stays `0`).
- Equal to `total` → fully paid.
- Less than `total` → partial; remainder stays on the client balance via statement math.

## Pay after confirm

`POST /api/v1/invoices/{id}/pay/`

```json
{ "amount": "60.00", "notes": "cash", "paid_at": "2026-07-26" }
```

## Client statement

`GET /api/v1/clients/{id}/statement/`

```json
{
  "client": { "...": "..." },
  "total_charged": "100.00",
  "total_deposits": "50.00",
  "balance_due": "50.00",
  "invoices": [
    {
      "id": 1,
      "number": "INV-2026-00001",
      "issue_date": "2026-07-26",
      "status": "confirmed",
      "total": "100.00",
      "amount_paid": "30.00",
      "amount_remaining": "70.00",
      "payment_status": "partial"
    }
  ],
  "deposits": [
    {
      "id": 1,
      "amount": "30.00",
      "paid_at": "2026-07-26",
      "notes": "",
      "invoice": 1,
      "invoice_number": "INV-2026-00001",
      "created_at": "2026-07-26T12:00:00Z"
    }
  ]
}
```

### Balance formula

- `total_charged` = sum of **confirmed** invoice `total`
- `total_deposits` = sum of **all** client `Payment.amount`
- `balance_due` = `total_charged − total_deposits`

Cancelled invoices are listed for history but excluded from `total_charged`.

## Standalone deposit

`POST /api/v1/clients/{id}/deposits/`

```json
{ "amount": "20.00", "notes": "advance" }
```

Returns the refreshed statement (HTTP 201).

## UX mapping

| UI action | API |
|-----------|-----|
| Confirm with full/partial/no pay | `POST .../confirm/` + optional `amount_paid` |
| Record more payment on confirmed bill | `POST .../pay/` |
| Client page «كشف حساب» | `GET .../statement/` |
| Add deposit on client page | `POST .../deposits/` |
