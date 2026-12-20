# Support inbox review queue

24 messages -> 9 draft-ready, 13 need a human (6 urgent P1 emails across 4 cases), 2 no customer reply

Nothing has been sent. Aadhaar and phone numbers are masked. Ticket facts are from the 07:00 ticket export and may have changed since.

Tip: open `review.html` for the same queue with approve / edit / reject buttons.

## P1: urgent, contact today (6)

### Thread SR-40112: 3 emails (m01, m07, m15)
#### m01 · Where is my technician? · P1 → Dispatch
Received 08:02 · status · SR-40112 (scheduled)

> My AC service was booked for today between 10 and 1. Nobody has called. Ticket SR-40112. Please tell me when he will come.

**Why:** Customer has written 3 times about SR-40112 today (m01, m07, m15). Contact them from the ticket; send one reply for the whole thread.
**Source:** SR-40112, ticket export 07:00
**Visit at risk:** Ticket export: scheduled for today, Friday 11 December, 10 AM–1 PM (window still open) · Customer: “Still nobody.” (m07, 09:41)
**Flags:** visit_at_risk, repeat_contact

#### m07 · Re: Where is my technician? · P1 → Dispatch
Received 09:41 · status · SR-40112 (scheduled)

> Following up on my earlier mail. Still nobody. SR-40112. It is 9:40 now.

**Why:** Customer has written 3 times about SR-40112 today (m01, m07, m15). Contact them from the ticket; send one reply for the whole thread.
**Source:** SR-40112, ticket export 07:00
**Visit at risk:** Ticket export: scheduled for today, Friday 11 December, 10 AM–1 PM (window still open) · Customer: “Still nobody.” (m07, 09:41)
**Flags:** visit_at_risk, repeat_contact

#### m15 · Re: Re: Where is my technician? · P1 → Dispatch
Received 12:22 · status · SR-40112 (scheduled)

> Third mail. SR-40112. I took the day off for this. Very disappointed.

**Why:** Customer has written 3 times about SR-40112 today (m01, m07, m15). Contact them from the ticket; send one reply for the whole thread.
**Source:** SR-40112, ticket export 07:00
**Visit at risk:** Ticket export: scheduled for today, Friday 11 December, 10 AM–1 PM (window still open) · Customer: “Still nobody.” (m07, 09:41)
**Flags:** visit_at_risk, repeat_contact

### m03 · washing machine leaking AGAIN · P1 → Service manager
Received 08:31 · legal_or_repeat_failure · SR-39877 (closed)

> This is the third visit. Third. The technician replaced the same pipe twice and it is leaking again. If this is not fixed this week I am going to the consumer forum. SR-39877. Call me on [PHONE ••••••1223].

**Why:** Repeat failure / legal threat (mentions 'third visit', 'consumer forum') on SR-39877. Manager to contact the customer. The phone number shown here ends in 1223; get the full number from the original email or ticket SR-39877.
**Source:** SR-39877, ticket export 07:00
**Flags:** pii_redacted:phone

### m11 · Burning smell from the microwave · P1 → Service manager
Received 10:59 · safety

> The microwave started smelling of burning plastic while heating milk and the display went off. I have unplugged it. Is it safe to use? Do I need a technician? Model KMW-25, bought in October.

**Why:** Safety risk (mentions 'burning', 'smell', 'smelling'). A service manager must contact the customer today (reply to their email; there is no ticket yet).
**Source:** Email text only (no ticket or order number)
**Flags:** holding_draft

**Holding reply (optional):**

```text
Hello,

Please keep the appliance unplugged.
Please don't use it.
A service manager will contact you today.

Regards,
Kelvin Customer Support
```

### m20 · Wrong technician behaviour · P1 → Service manager
Received 14:25 · misconduct · SR-40093 (closed)

> The technician who came yesterday for SR-40093 was rude to my mother and asked for ₹500 extra in cash 'for parts'. Is this your policy?

**Why:** Possible technician misconduct (mentions 'behaviour', 'rude', 'cash') on SR-40093. Manager to investigate; do not send a template.
**Source:** SR-40093, ticket export 07:00

## P2: needs a person today (6)

### m02 · Refund · P2 → Refunds
Received 08:15 · refund

> I returned the mixer grinder on 2 December, courier picked it up. Still no refund. Order KH-77821.

**Why:** Refund question (KH-77821). No refund or order data was shared with us, so we can't answer it.
**Source:** KH-77821: no order or refund data was shared

### m04 · technician kab aayega · P2 → Dispatch
Received 08:47 · status · SR-40130 (unassigned)

> Bhaiya mera fridge repair ka ticket SR-40130 hai, technician kab aayega? Kal se wait kar rahe hain.

**Why:** SR-40130 has no technician assigned yet. Dispatch to assign; holding reply ready.
**Source:** SR-40130, ticket export 07:00
**Flags:** lang:hinglish, holding_draft

**Holding reply (optional):**

```text
Hello!

Sorry for the wait. Your refrigerator ticket SR-40130 is with us, but a technician is not assigned yet. Our team is checking and will send you the visit date soon.

Regards,
Kelvin Customer Support
```

### m08 · Warranty claim documents · P2 → Warranty
Received 10:02 · pii_documents · SR-40141 (awaiting_documents)

> Attaching my Aadhaar for the warranty claim as your technician asked. Aadhaar no [AADHAAR REDACTED]. Ticket SR-40141. Invoice also attached.

**Why:** Customer emailed personal documents for SR-40141 (masked in this file). Handle the claim; stop asking customers to email Aadhaar.
**Source:** SR-40141, ticket export 07:00
**Flags:** pii_redacted:aadhaar, stop_collecting_aadhaar_by_email

### m13 · Cancel my service request · P2 → Dispatch
Received 11:40 · cancel · SR-40126 (scheduled)

> Please cancel SR-40126, I got it fixed locally.

**Why:** Cancel SR-40126: visit is tomorrow, Saturday 12 December, 2–5 PM. Cancel it before a technician is sent. (This tool never changes tickets.)
**Source:** SR-40126, ticket export 07:00

### m18 · Refund status KH-77960 · P2 → Refunds
Received 13:36 · refund

> Returned the air fryer last week. When will I get my money back?

**Why:** Refund question (KH-77960). No refund or order data was shared with us, so we can't answer it.
**Source:** KH-77960: no order or refund data was shared

### m21 · Service date? · P2 → Support
Received 15:01 · status · SR-40160 (not_in_export)

> Ticket SR-40160, when is the visit?

**Why:** SR-40160 is not in the 07:00 export; it may be new. Check the live system (don't tell the customer it doesn't exist).
**Source:** SR-40160: not in the 07:00 ticket export
**Flags:** holding_draft, not_in_export

**Holding reply (optional):**

```text
Hello,

Thank you for writing to us about ticket SR-40160. We're checking the latest details for this request and will reply with your visit information shortly.

Regards,
Kelvin Customer Support
```

## P3: needs a person (1)

### m23 · Geyser installation · P3 → Support
Received 16:12 · new_request

> I want to book installation for a new geyser I bought from Amazon. How do I do that?

**Why:** New installation/booking request. There's no installation process in the data we have.
**Source:** Email text only (no ticket or order number)

## Drafts to approve (9)

### m05 · Status of my service request → Support
Received 09:05 · status · SR-40087 (scheduled)

> Hi, could you share the status of SR-40087? Thanks.

**Why:** SR-40087 is 'scheduled' in the export; reply filled from the ticket.
**Source:** SR-40087, ticket export 07:00

**Draft reply (approve to send):**

```text
Hello,

Thank you for writing to us. As of this morning's update, the technician visit for your split AC (ticket SR-40087) is scheduled for tomorrow, Saturday 12 December, 2–5 PM.

If this time no longer suits you, just reply to this email and our team will help.

Regards,
Kelvin Customer Support
```

### m09 · When will my service happen → Support
Received 10:18 · status · SR-40155 (scheduled)

> Ticket SR-40155. Please confirm the date.

**Why:** SR-40155 is 'scheduled' in the export; reply filled from the ticket.
**Source:** SR-40155, ticket export 07:00

**Draft reply (approve to send):**

```text
Hello,

Thank you for writing to us. As of this morning's update, the technician visit for your dishwasher (ticket SR-40155) is scheduled for Tuesday 15 December, 10 AM–1 PM.

If this time no longer suits you, just reply to this email and our team will help.

Regards,
Kelvin Customer Support
```

### m10 · Status → Support
Received 10:33 · status · SR-40102 (awaiting_part)

> SR-40102 status please

**Why:** SR-40102 is 'awaiting_part' in the export; reply filled from the ticket.
**Source:** SR-40102, ticket export 07:00

**Draft reply (approve to send):**

```text
Hello,

Thank you for checking in. As of this morning's update, the repair for your chimney (ticket SR-40102) is waiting for a spare part, so there is no visit date yet.

We'll write to you with a visit date as soon as the part arrives.

Regards,
Kelvin Customer Support
```

### Thread SR-40099: 2 emails (m12, m22)
#### m12 · Service request status → Support
Received 11:14 · status · SR-40099 (scheduled)

> Can you tell me when SR-40099 is scheduled? I need to take leave from work.

**Why:** SR-40099 is 'scheduled' in the export; reply filled from the ticket. 2 emails about SR-40099 (m12, m22): send one reply, opening with an apology. Opens with 'Yes,': the customer asked “Is it tomorrow or not?” and the ticket confirms it.
**Source:** SR-40099, ticket export 07:00

**Draft reply (approve to send):**

```text
Hello,

Sorry we didn't reply sooner. Yes, as of this morning's update, the technician visit for your refrigerator (ticket SR-40099) is scheduled for tomorrow, Saturday 12 December, 10 AM–1 PM.

If this time no longer suits you, just reply to this email and our team will help.

Regards,
Kelvin Customer Support
```

#### m22 · Status please → Support
Received 15:30 · status · SR-40099 (scheduled)

> SR-40099 again. Is it tomorrow or not?

**Why:** SR-40099 is 'scheduled' in the export; reply filled from the ticket. 2 emails about SR-40099 (m12, m22): send one reply, opening with an apology. Opens with 'Yes,': the customer asked “Is it tomorrow or not?” and the ticket confirms it.
**Source:** SR-40099, ticket export 07:00
**Flags:** repeat_contact

**Draft reply (approve to send):**

```text
Hello,

Sorry we didn't reply sooner. Yes, as of this morning's update, the technician visit for your refrigerator (ticket SR-40099) is scheduled for tomorrow, Saturday 12 December, 10 AM–1 PM.

If this time no longer suits you, just reply to this email and our team will help.

Regards,
Kelvin Customer Support
```

### m14 · Status update needed → Support
Received 12:05 · status · SR-4011 (invalid_id)

> SR-4011 status please, booked on Monday.

**Why:** Ticket number 'SR-4011' is not 5 digits. Ask the customer to confirm it (not guessed).
**Source:** SR-4011: not a valid ticket number
**Flags:** invalid_ticket_id

**Draft reply (approve to send):**

```text
Hello,

Thank you for writing to us. The ticket number in your message, "SR-4011", looks incomplete: our ticket numbers are "SR-" followed by 5 digits.

Could you reply with the full ticket number? We'll check the status for you straight away.

Regards,
Kelvin Customer Support
```

### m17 · Technician visit → Support
Received 13:10 · status · SR-40144 (scheduled)

> My service SR-40144 - is it confirmed for tomorrow?

**Why:** SR-40144 is 'scheduled' in the export; reply filled from the ticket. Opens with 'Yes,': the customer asked “My service SR-40144 - is it confirmed for tomorrow?” and the ticket confirms it.
**Source:** SR-40144, ticket export 07:00

**Draft reply (approve to send):**

```text
Hello,

Yes, as of this morning's update, the technician visit for your split AC (ticket SR-40144) is scheduled for tomorrow, Saturday 12 December, 2–5 PM.

If this time no longer suits you, just reply to this email and our team will help.

Regards,
Kelvin Customer Support
```

### m19 · Status → Support
Received 14:02 · status · SR-40118 (scheduled)

> Hi, SR-40118, any update?

**Why:** SR-40118 is 'scheduled' in the export; reply filled from the ticket.
**Source:** SR-40118, ticket export 07:00

**Draft reply (approve to send):**

```text
Hello,

Thank you for writing to us. As of this morning's update, the technician visit for your water purifier (ticket SR-40118) is scheduled for Sunday 13 December, 10 AM–1 PM.

If this time no longer suits you, just reply to this email and our team will help.

Regards,
Kelvin Customer Support
```

### m24 · service request → Support
Received 16:40 · status · SR-40133 (scheduled)

> sr 40133 kab hoga please batao

**Why:** SR-40133 is 'scheduled' in the export; reply filled from the ticket.
**Source:** SR-40133, ticket export 07:00
**Flags:** lang:hinglish

**Draft reply (approve to send):**

```text
Hello!

Your microwave visit for ticket SR-40133 is on Monday 14 December, 2–5 PM (as of this morning's update). Thank you!

Regards,
Kelvin Customer Support
```

## No customer reply (2)

### m06 · Invoice 2291 – payment reminder → Accounts payable
Received 09:20 · vendor_invoice

> Dear team, this is a reminder that invoice 2291 for compressor spares (Lot 14) is overdue by 21 days. Kindly arrange payment. Regards, Accounts, Sharma Cooling Components Pvt Ltd.

**Why:** Supplier invoice, not a customer. Forward to accounts.
**Source:** Email text only (no ticket or order number)

### m16 · Partnership → Ignore
Received 12:48 · sales_spam

> Hi, we run an AI customer support platform used by 200+ brands. Would love 15 minutes to show you how we can cut your ticket volume by 60%.

**Why:** Sales pitch, not a customer.
**Source:** Email text only (no ticket or order number)
