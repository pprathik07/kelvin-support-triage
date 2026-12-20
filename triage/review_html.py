"""out/review.html: the support team's work screen. One static file, no server, no outside libraries.

- The unit is the *case*: emails about the same ticket are one card. Tiles, section headers,
  team pills and the progress bar all count cases, and they add up.
- Every card shows why it is there, where its facts come from, whether the ticket matched the
  export, and how old the ticket data was *when the email arrived* (never relative to "now").
- Threads show a compact timeline built only from the emails' own words and times.
- Drafts can be approved, edited, rejected or copied. Holding replies (a person still owns the
  case) can be approved, edited or copied; the safety one needs an "I've read this is a safety
  case" tick before Approve works. Nothing is ever sent from here.
- Tiles, team filters and progress sit in a bar that sticks to the top while you scroll.
- No raw personal numbers: everything on the page comes from already-masked text.
"""

import html
import re
from datetime import datetime

ESC = html.escape

# (section key, title, matching case keys). Tiles use the same keys and titles.
SECTIONS = [
    ("p1", "Contact today (P1)", ("p1",)),
    ("person", "Needs a person", ("p2", "p3")),
    ("draft", "Ready to approve", ("draft",)),
    ("noreply", "No reply needed", ("noreply",)),
]
RANK = {"p1": 0, "p2": 1, "p3": 2, "draft": 3, "noreply": 4}
LABEL = {"p1": "P1 · Urgent", "p2": "P2 · Today", "p3": "P3", "draft": "Draft ready", "noreply": "No reply"}
TEAM_ORDER = ["Dispatch", "Service manager", "Refunds", "Warranty", "Support", "Accounts payable", "Ignore"]
TEAM_LABEL = {"Accounts payable": "Accounts", "Ignore": "Ignored"}
CATEGORY = {
    "status": "Visit status", "refund": "Refund", "cancel": "Cancellation", "safety": "Safety",
    "misconduct": "Technician conduct", "legal_or_repeat_failure": "Repeat failure / legal",
    "pii_documents": "Documents", "new_request": "New request", "vendor_invoice": "Supplier invoice",
    "sales_spam": "Sales pitch", "other": "Other",
}
NOTICE = ("Nothing has been sent. Aadhaar and phone numbers are masked. "
          "Ticket facts are from the 07:00 ticket export and may have changed since.")
SAFETY_ACK = "I've read this is a safety case"

SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
ONLY_REF = re.compile(r"^\s*(?:ticket\s*)?(?:SR[\s-]?\d+|KH-\d+)[\s.,!?]*$", re.IGNORECASE)


# ---------- small, pure helpers (each one only reformats data already in the row) ----------

def _key(r):
    if r["outcome"] == "NEEDS_HUMAN":
        return r["priority"].lower()
    return "draft" if r["outcome"] == "DRAFT_READY" else "noreply"


def _dt(iso):
    return datetime.fromisoformat(iso)


def _duration(minutes):
    """125 -> '2h 5m', 45 -> '45m', 120 -> '2h'."""
    h, m = divmod(int(round(minutes)), 60)
    if h and m:
        return f"{h}h {m}m"
    return f"{h}h" if h else f"{m}m"


def match_status(lead):
    """How the email's reference matched the export: (label, css class)."""
    status = lead["ticket_status"]
    if status == "invalid_id":
        return "Invalid ID", "warn"
    if status == "not_in_export":
        return "Not in export", "warn"
    if not lead["ticket_id"] and lead.get("order_ids"):
        return "Order only (no refund data)", "warn"
    if not lead["ticket_id"]:
        return "No ticket", "none"
    # Only means the ID exists in the export; it says nothing about whether the data is right.
    return "Ticket found", "none"


def freshness(case):
    """'Ticket data from 07:00, 2h 5m before this email.' Measured against the email, never 'now'."""
    lead, rows = case["lead"], case["rows"]
    label, _ = match_status(lead)
    if not lead.get("ticket_data_from") or label not in ("Ticket found", "Not in export"):
        return ""
    exported = _dt(lead["ticket_data_from"])
    latest = max(rows, key=lambda r: r["received"])
    gap = (_dt(latest["received"]) - exported).total_seconds() / 60
    which = "this email" if len(rows) == 1 else f"the latest email ({latest['received'][11:16]})"
    when = f"{_duration(abs(gap))} {'before' if gap >= 0 else 'after'} {which}"
    if label == "Not in export":
        return f"Checked the {exported.strftime('%H:%M')} ticket export, {when}. The ticket may be newer than the export."
    return f"Ticket data from {exported.strftime('%H:%M')}, {when}."


def opening_line(body, limit=120):
    """The email's own opening: its first sentence, plus the next one if the first is very short.
    Sentences that are only a ticket number are skipped. Nothing is summarised or reworded."""
    sentences = [s.strip() for s in SENTENCE_END.split(body) if s.strip() and not ONLY_REF.match(s)]
    if not sentences:
        return body.strip()[:limit]
    text = sentences[0]
    if len(text) < 40 and len(sentences) > 1:
        text += " " + sentences[1]
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def thread_note(case):
    """'3 emails in 4h 20m · visit window ends 13:00' (computed from times and the ticket record)."""
    rows = case["rows"]
    times = sorted(_dt(r["received"]) for r in rows)
    note = f"{len(rows)} emails in {_duration((times[-1] - times[0]).total_seconds() / 60)}"
    lead = case["lead"]
    if lead["ticket_status"] == "scheduled" and lead.get("slot") and lead.get("visit_date"):
        end = lead["slot"].split("-")[1]
        visit = datetime.fromisoformat(lead["visit_date"]).date()
        if visit == times[-1].date():
            note += f" · visit window ends {end}"
        else:
            note += f" · visit window ends {end} on {visit.strftime('%a')} {visit.day} {visit.strftime('%b')}"
    return note


def build_cases(rows):
    """Group emails by ticket (thread_key) into cases. The most urgent email decides the case."""
    groups = {}
    for r in rows:
        groups.setdefault(r["thread_key"], []).append(r)
    cases = []
    for key, members in groups.items():
        lead = min(members, key=lambda r: RANK[_key(r)])
        flags = set()
        for r in members:
            flags.update(r["flags"])
        draft_row = next((r for r in members if r["draft_reply"]), None)
        cases.append({
            "key": key, "rows": members, "lead": lead, "section": _key(lead),
            "flags": flags, "draft": draft_row["draft_reply"] if draft_row else "",
        })
    cases.sort(key=lambda c: (RANK[c["section"]], c["rows"][0]["received"]))
    return cases


# ---------- card pieces ----------

def _badges(case):
    f, lead = case["flags"], case["lead"]
    masked = set()
    for r in case["rows"]:
        masked.update(r["pii_redacted"])
    out = []
    if "aadhaar" in masked:
        out.append("Aadhaar masked")
    if "phone" in masked:
        out.append("Phone partly masked")
    if "lang:hinglish" in f:
        out.append("Hinglish")
    if "repeat_contact" in f or len(case["rows"]) > 1:
        out.append("Repeat contact")
    if "missed_slot" in f:
        out.append("Missed slot")
    if "stop_collecting_aadhaar_by_email" in f:
        out.append("Stop asking for Aadhaar by email")
    if lead["outcome"] == "NEEDS_HUMAN" and case["draft"]:
        out.append("Holding reply ready")
    tags = "".join(f'<span class="tag">{ESC(b)}</span>' for b in out)
    if "data_conflict" in f:      # the window has ended and the two sources disagree
        tags = '<span class="tag warn">Data conflict</span>' + tags
    elif "visit_at_risk" in f:    # nobody has come yet, but the window is still open
        tags = '<span class="tag warn">Visit at risk</span>' + tags
    return tags


def _messages(case):
    rows = case["rows"]
    if len(rows) == 1:
        r = rows[0]
        return (f'<ol class="timeline"><li><span class="mid">{ESC(r["id"])}</span> '
                f'<time>{ESC(r["received"][11:16])}</time> <span class="subj">{ESC(r["subject"])}</span>'
                f'<blockquote>{ESC(r["body"])}</blockquote></li></ol>')
    lines = "".join(
        f'<li><time>{ESC(r["received"][11:16])}</time> <span class="mid">{ESC(r["id"])}</span> '
        f'<span class="open">{ESC(opening_line(r["body"]))}</span></li>' for r in rows)
    full = "".join(
        f'<p class="fullmsg"><span class="mid">{ESC(r["id"])}</span> <time>{ESC(r["received"][11:16])}</time> '
        f'<span class="subj">{ESC(r["subject"])}</span><blockquote>{ESC(r["body"])}</blockquote></p>' for r in rows)
    return (f'<ol class="compact">{lines}</ol>'
            f'<p class="tnote">{ESC(thread_note(case))}</p>'
            f'<details class="full"><summary>Full emails (masked)</summary>{full}</details>')


def _review_box(case, kind):
    """Editable reply.
    'draft':   Approve / Edit / Reject / Copy.
    'holding': Approve holding reply / Edit / Copy (a person still owns the case, so no Reject).
               On a safety case, Approve stays disabled until "I've read this is a safety case" is ticked.
    """
    tid = "txt-" + case["key"]
    lead = case["lead"]
    ack = ""
    if kind == "draft":
        label = "Draft reply. Approve, then copy it into your mail tool to send."
        approve = '<button type="button" class="act approve" data-act="approve">Approve <kbd>a</kbd></button>'
        reject = '<button type="button" class="act reject" data-act="reject">Reject <kbd>r</kbd></button>'
    else:
        reject = ""
        if lead["category"] == "safety":
            label = ("Holding reply: it only says keep it unplugged, don't use it, and a service manager will "
                     "contact you today. A service manager must still make that contact.")
            ack_id = "ack-" + case["key"]
            ack = (f'<label class="ack" for="{ESC(ack_id)}"><input type="checkbox" class="ack-box" '
                   f'id="{ESC(ack_id)}"> {ESC(SAFETY_ACK)}</label>')
            approve = ('<button type="button" class="act approve" data-act="approve" disabled '
                       'title="Tick the safety box first">Approve holding reply <kbd>a</kbd></button>')
        else:
            label = (f"Holding reply: it tells the customer we're on it. {lead['route']} must still act "
                     f"on the case (see Why).")
            approve = ('<button type="button" class="act approve" data-act="approve">'
                       'Approve holding reply <kbd>a</kbd></button>')
    return (f'<div class="draft"><label for="{ESC(tid)}" class="dlabel">{ESC(label)}</label>'
            f'<textarea id="{ESC(tid)}" readonly rows="4">{ESC(case["draft"])}</textarea>'
            f'{ack}<div class="actions">{approve}'
            f'<button type="button" class="act" data-act="edit">Edit <kbd>e</kbd></button>{reject}'
            f'<button type="button" class="act" data-act="copy">Copy <kbd>c</kbd></button>'
            f'<input type="text" class="note" aria-label="Note (optional)" placeholder="Note (optional)">'
            f'</div><p class="status" role="status">Not reviewed yet.</p></div>')


def _card(case):
    lead, rows, sec = case["lead"], case["rows"], case["section"]
    ids = " ".join(r["id"] for r in rows)
    title = (f"{lead['ticket_id'] or case['key']} · {len(rows)} emails" if len(rows) > 1
             else lead["subject"] or "(no subject)")
    meta = CATEGORY.get(lead["category"], lead["category"])
    if lead["ticket_id"]:
        meta += f" · {lead['ticket_id']}"
        if lead["ticket_status"] not in ("", "invalid_id", "not_in_export"):
            meta += f" ({lead['ticket_status'].replace('_', ' ')})"
    match_label, match_cls = match_status(lead)
    review = "draft" if sec == "draft" else "holding" if case["draft"] else ""

    parts = [
        f'<article class="card s-{sec}" id="case-{ESC(case["key"])}" tabindex="-1" data-section="{sec}" '
        f'data-team="{ESC(lead["route"])}" data-case="{ESC(case["key"])}" data-ids="{ESC(ids)}" '
        f'data-ticket="{ESC(lead["ticket_id"])}" data-match="{ESC(match_label)}"'
        + (f' data-review="{review}"' if review else "") + ">",
        f'<div class="head"><span class="pill p-{sec}">{ESC(LABEL[sec])}</span>'
        f'<h3>{ESC(title)}</h3><span class="route">→ {ESC(lead["route"])}</span></div>',
        f'<div class="meta">{ESC(meta)} <span class="match m-{match_cls}">{ESC(match_label)}</span></div>',
    ]
    fresh = freshness(case)
    if fresh:
        parts.append(f'<p class="fresh">{ESC(fresh)}</p>')
    parts.append(f'<div class="tags">{_badges(case)}</div>')
    if lead.get("conflict"):
        export_side, _, customer_side = lead["conflict"].partition(" · Customer: ")
        parts.append(f'<p class="conflict"><b>Ticket export:</b> {ESC(export_side.replace("Ticket export: ", "", 1))} · '
                     f'<b>Customer:</b> {ESC(customer_side)}</p>')
    parts += [
        _messages(case),
        f'<p class="why"><b>Why:</b> {ESC(lead["reason"])}</p>',
        f'<p class="source"><b>Source:</b> {ESC(lead["source"])}</p>',
    ]
    if review:
        parts.append(_review_box(case, review))
    parts.append("</article>")
    return "\n".join(parts)


# ---------- page ----------

def render(rows):
    cases = build_cases(rows)
    by_section = {skey: [c for c in cases if c["section"] in keys] for skey, _, keys in SECTIONS}

    # Tiles are the sections: same title and the same case count, plus how many emails that is.
    tile_html = ""
    for skey, title, _ in SECTIONS:
        chosen = by_section[skey]
        emails = sum(len(c["rows"]) for c in chosen)
        tile_html += (
            f'<button type="button" class="tile t-{skey}" data-filter="{skey}" data-count="{len(chosen)}" '
            f'aria-pressed="false"><b>{len(chosen)}</b><span class="tl">{ESC(title)}</span>'
            f'<span class="ts">{len(chosen)} {"case" if len(chosen) == 1 else "cases"} '
            f'({emails} {"email" if emails == 1 else "emails"})</span></button>')

    chips = ['<button type="button" class="chip" data-team="" aria-pressed="true">All '
             f'<span class="cnt">{len(cases)}</span></button>']
    for t in TEAM_ORDER:
        count = sum(c["lead"]["route"] == t for c in cases)
        if count:
            chips.append(f'<button type="button" class="chip" data-team="{ESC(t)}" data-count="{count}" '
                         f'aria-pressed="false">{ESC(TEAM_LABEL.get(t, t))} <span class="cnt">{count}</span></button>')

    body = []
    for skey, title, _ in SECTIONS:
        chosen = by_section[skey]
        cards = "\n".join(_card(c) for c in chosen)
        heading = f'<h2>{ESC(title)} <span class="cnt" data-total="{len(chosen)}">{len(chosen)}</span></h2>'
        if skey == "noreply":
            body.append(f'<section class="sec" data-sec="{skey}"><details class="collapsed">'
                        f'<summary>{heading}</summary>{cards}</details></section>')
        else:
            body.append(f'<section class="sec" data-sec="{skey}">{heading}{cards or "<p class=empty>None.</p>"}</section>')

    n_holding = sum(1 for c in cases if c["section"] != "draft" and c["draft"])
    return TEMPLATE.format(
        style=STYLE, script=SCRIPT, notice=ESC(NOTICE), tiles=tile_html, chips="".join(chips),
        progress=ESC(progress_text(0, len(by_section["draft"]), 0, n_holding)),
        n_emails=len(rows), n_cases=len(cases), body="\n".join(body))


def progress_text(done_replies, replies, done_holding, holding):
    """'0 of 8 replies · 0 of 3 holding replies reviewed' (the page's script writes the same words)."""
    return f"{done_replies} of {replies} replies · {done_holding} of {holding} holding replies reviewed"


def write_review_html(rows, path):
    with open(path, "w", encoding="utf-8") as f:
        f.write(render(rows))


TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Support inbox review queue</title>
<style>{style}</style></head>
<body><main>
<header>
  <h1>Support inbox review queue</h1>
  <p class="notice">{notice}</p>
</header>
<div id="bar-top" aria-hidden="true"></div>
<div class="bar" id="bar">
  <div class="tiles">{tiles}</div>
  <div class="chips" role="group" aria-label="Filter by team">{chips}</div>
  <div class="progress-row">
    <span class="showing" id="showing">{n_cases} cases from {n_emails} emails</span>
    <div class="progress" aria-hidden="true"><div id="pbar"></div></div>
    <span id="ptext">{progress}</span>
    <button type="button" id="download" class="act">Download decisions</button>
  </div>
</div>
<p class="keys">Keys: <kbd>j</kbd>/<kbd>k</kbd> next/previous case · <kbd>a</kbd> approve · <kbd>e</kbd> edit ·
<kbd>r</kbd> reject · <kbd>c</kbd> copy · <kbd>Esc</kbd> stop editing</p>
{body}
</main>
<script>{script}</script>
</body></html>
"""

STYLE = """
:root{--ink:#1d2330;--muted:#5b6475;--line:#e3e6ec;--bg:#f6f7f9;--card:#fff;--focus:#2457d6;
--p1:#b42318;--p1bg:#fef3f2;--p2:#93370d;--p2bg:#fffaeb;--p3:#344054;--p3bg:#f2f4f7;--ok:#067647;--okbg:#ecfdf3}
*{box-sizing:border-box}
body{margin:0;font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg)}
main{max-width:960px;margin:0 auto;padding:28px 20px 80px}
h1{font-size:24px;margin:0 0 4px}
.notice{color:var(--muted);margin:0 0 18px}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:14px}
.bar{position:sticky;top:0;z-index:10;background:var(--bg);margin:0 -20px;padding:8px 20px 10px;border-bottom:1px solid transparent}
.bar.stuck{border-bottom-color:var(--line);box-shadow:0 2px 8px rgba(16,24,40,.08)}
.bar.stuck .tiles{gap:6px;margin-bottom:6px}
.bar.stuck .tile{flex-direction:row;align-items:baseline;gap:6px;padding:3px 10px;border-radius:8px}
.bar.stuck .tile b{font-size:17px}
.bar.stuck .tile .tl{font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bar.stuck .tile .ts{display:none}
.bar.stuck .chips{flex-wrap:nowrap;overflow-x:auto;margin-bottom:4px}
.bar.stuck #download{padding:2px 10px;font-size:13px}
.bar.stuck .progress{min-width:60px}.bar.stuck .showing,.bar.stuck #ptext{font-size:13px}
.tile{all:unset;box-sizing:border-box;min-width:0;cursor:pointer;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px;display:flex;flex-direction:column}
.tile b{font-size:30px;line-height:1.1;font-variant-numeric:tabular-nums}
.tile .tl{font-weight:600;font-size:15px}.tile .ts{color:var(--muted);font-size:13px}
.tile.t-p1 b{color:var(--p1)}.tile.t-draft b{color:var(--ok)}
.tile[aria-pressed=true]{border-color:var(--focus);box-shadow:0 0 0 2px var(--focus) inset}
.tile:focus-visible,.chip:focus-visible,.act:focus-visible{outline:3px solid var(--focus);outline-offset:2px}
.chips{display:flex;flex-wrap:wrap;gap:4px;margin-bottom:6px}
.chip{font:inherit;font-size:13px;line-height:1.3;padding:3px 7px;border-radius:999px;border:1px solid var(--line);background:var(--card);cursor:pointer;white-space:nowrap}
.chip[aria-pressed=true]{background:var(--ink);color:#fff;border-color:var(--ink)}
.cnt{font-size:12px;opacity:.75;font-weight:400}
.showing{color:var(--muted);font-size:14px;white-space:nowrap}
.progress-row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.progress{flex:1;min-width:140px;height:8px;background:var(--line);border-radius:999px;overflow:hidden}
#pbar{height:100%;width:0;background:var(--ok);transition:width .2s}
#ptext{font-size:14px;color:var(--muted);font-variant-numeric:tabular-nums}
.keys{color:var(--muted);font-size:13px;margin:10px 0 0}
kbd{font:12px ui-monospace,monospace;border:1px solid var(--line);border-bottom-width:2px;border-radius:4px;padding:0 4px;background:#fff;color:var(--ink)}
h2{font-size:18px;margin:30px 0 10px;padding-bottom:6px;border-bottom:1px solid var(--line)}
details.collapsed>summary{cursor:pointer;list-style:none}details.collapsed>summary h2{display:inline-block}
details.collapsed>summary::before{content:"▸ ";color:var(--muted)}details.collapsed[open]>summary::before{content:"▾ "}
.card{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--line);border-radius:12px;padding:14px 16px;margin:0 0 12px;scroll-margin-top:var(--bar-h,16px)}
.card.s-p1{border-left-color:var(--p1)}.card.s-p2{border-left-color:#dc6803}.card.s-p3{border-left-color:#98a2b3}.card.s-draft{border-left-color:var(--ok)}
.card:focus,.card.focused{outline:3px solid var(--focus);outline-offset:2px}
.head{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.head h3{font-size:16px;margin:0}
.route{margin-left:auto;font-size:14px;font-weight:600;color:var(--ink)}
.pill{font-size:12px;font-weight:700;padding:2px 9px;border-radius:999px;white-space:nowrap}
.p-p1{color:var(--p1);background:var(--p1bg)}.p-p2{color:var(--p2);background:var(--p2bg)}
.p-p3{color:var(--p3);background:var(--p3bg)}.p-draft{color:var(--ok);background:var(--okbg)}.p-noreply{color:var(--p3);background:var(--p3bg)}
.meta{font-size:14px;color:var(--muted);margin:2px 0 4px}
.match{font-size:12px;font-weight:600;border-radius:6px;padding:0 7px;margin-left:4px;border:1px solid}
.m-warn{color:var(--p2);background:var(--p2bg);border-color:#fedf89}
.m-none{color:var(--p3);background:var(--p3bg);border-color:var(--line)}
.fresh{font-size:13px;color:var(--muted);margin:0 0 6px}
.tags{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:6px}
.tag{font-size:12px;border:1px solid var(--line);border-radius:6px;padding:0 7px;color:var(--p3);background:var(--bg)}
.tag.warn{color:var(--p1);background:var(--p1bg);border-color:#fecdca;font-weight:700}
.conflict{margin:0 0 8px;padding:6px 10px;border:1px solid #fecdca;background:var(--p1bg);border-radius:8px;font-size:14px}
.timeline{list-style:none;padding:0;margin:0 0 8px}
.timeline li{margin:0 0 6px}
.mid{font-weight:700}time{color:var(--muted);font-size:14px;font-variant-numeric:tabular-nums}.subj{font-weight:600}
.compact{list-style:none;padding:0;margin:0 0 2px;border-left:2px solid var(--line)}
.compact li{padding:2px 0 2px 10px}
.compact time{display:inline-block;min-width:3.2em;color:var(--ink);font-weight:600}
.tnote{font-size:13px;color:var(--muted);margin:0 0 6px 12px}
.full{margin:0 0 8px}.full summary{cursor:pointer;font-size:14px;color:var(--muted)}
.fullmsg{margin:6px 0}
blockquote{margin:4px 0 0;padding:6px 10px;background:var(--bg);border-radius:6px}
.why,.source{margin:0 0 4px}.source{font-size:14px;color:var(--muted)}.source b{color:var(--ink)}
.draft{margin-top:10px}.dlabel{display:block;font-size:14px;font-weight:600;margin-bottom:4px}
textarea{width:100%;font:15px/1.5 system-ui,sans-serif;padding:10px 12px;border:1px solid var(--line);border-radius:8px;background:#fbfbfc;color:var(--ink);resize:none;overflow:hidden}
textarea:not([readonly]){background:#fff;border-color:var(--focus);box-shadow:0 0 0 2px #d6e2ff}
.ack{display:flex;gap:8px;align-items:center;margin-top:8px;font-size:14px;font-weight:600;color:var(--p1)}
.ack input{width:18px;height:18px}
.actions{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:8px}
.act{font:inherit;font-size:14px;padding:5px 12px;border-radius:8px;border:1px solid var(--line);background:var(--card);cursor:pointer;color:var(--ink)}
.act:disabled{opacity:.45;cursor:not-allowed}
.act.approve{border-color:#abefc6;background:var(--okbg);color:var(--ok);font-weight:600}
.act.reject{color:var(--p1)}
.note{flex:1;min-width:160px;font:inherit;font-size:14px;padding:5px 10px;border:1px solid var(--line);border-radius:8px}
.status{font-size:14px;color:var(--muted);margin:6px 0 0}
.card.d-approved .status{color:var(--ok);font-weight:600}.card.d-approved .draft{background:#f6fef9}
.card.d-rejected{opacity:.75}.card.d-rejected .status{color:var(--p1);font-weight:600}
.hidden{display:none!important}.empty{color:var(--muted)}
@media (max-width:700px){.tiles{grid-template-columns:repeat(2,1fr)}.route{margin-left:0}.keys{display:none}}
"""

SCRIPT = r"""
(function () {
  var state = {};            // case key -> {kind, action, original, final, edited, note, at}
  var filter = {section: '', team: ''};
  var dirty = false;
  var reviewCards = Array.prototype.slice.call(document.querySelectorAll('.card[data-review]'));
  reviewCards.forEach(function (c) {
    var t = c.querySelector('textarea');
    state[c.dataset.case] = {kind: c.dataset.review, action: 'pending', original: t.value, final: t.value,
                             edited: false, note: '', at: ''};
  });

  function visibleCards() {
    return Array.prototype.filter.call(document.querySelectorAll('.card'), function (c) {
      return !c.classList.contains('hidden') && c.offsetParent !== null;
    });
  }

  function matches(card) {
    var s = card.dataset.section, f = filter.section;
    var okS = !f || f === s || (f === 'person' && (s === 'p2' || s === 'p3'));
    var okT = !filter.team || card.dataset.team === filter.team;
    return okS && okT;
  }

  function applyFilters() {
    var shown = 0, total = 0;
    document.querySelectorAll('.card').forEach(function (c) {
      total++;
      var ok = matches(c);
      c.classList.toggle('hidden', !ok);
      if (ok) shown++;
    });
    document.querySelectorAll('section.sec').forEach(function (sec) {
      var visible = sec.querySelectorAll('.card:not(.hidden)').length;
      var cnt = sec.querySelector('h2 .cnt');
      if (cnt) cnt.textContent = visible;
      sec.classList.toggle('hidden', !visible && !!(filter.section || filter.team));
      if (filter.section === 'noreply') { var d = sec.querySelector('details.collapsed'); if (d) d.open = true; }
    });
    document.querySelectorAll('.tile').forEach(function (t) {
      t.setAttribute('aria-pressed', String(t.dataset.filter === filter.section));
    });
    document.querySelectorAll('.chip').forEach(function (ch) {
      ch.setAttribute('aria-pressed', String(ch.dataset.team === filter.team));
    });
    var nEmails = 0;
    document.querySelectorAll('.card[data-ids]').forEach(function (c) { nEmails += c.dataset.ids.split(' ').length; });
    document.getElementById('showing').textContent = (filter.section || filter.team)
      ? 'Showing ' + shown + ' of ' + total + ' cases' : total + ' cases from ' + nEmails + ' emails';
    fitAll();
  }

  document.querySelectorAll('.tile').forEach(function (t) {
    t.addEventListener('click', function () {
      filter.section = filter.section === t.dataset.filter ? '' : t.dataset.filter;
      applyFilters();
    });
  });
  document.querySelectorAll('.chip').forEach(function (ch) {
    ch.addEventListener('click', function () { filter.team = ch.dataset.team; applyFilters(); });
  });

  // "N of 8 replies · N of 3 holding replies reviewed"; the bar fills over both.
  function updateProgress() {
    var n = {draft: 0, holding: 0}, done = {draft: 0, holding: 0};
    Object.keys(state).forEach(function (k) {
      n[state[k].kind]++;
      if (state[k].action !== 'pending') done[state[k].kind]++;
    });
    document.getElementById('ptext').textContent = done.draft + ' of ' + n.draft + ' replies \u00b7 ' +
      done.holding + ' of ' + n.holding + ' holding replies reviewed';
    var all = n.draft + n.holding;
    document.getElementById('pbar').style.width = (all ? 100 * (done.draft + done.holding) / all : 0) + '%';
  }

  // Each draft box grows to fit its text (and keeps growing while you edit).
  function fit(ta) {
    if (!ta.offsetParent) return;          // hidden by a filter: fit it when it is shown
    ta.style.height = 'auto';
    ta.style.height = (ta.scrollHeight + 2) + 'px';
  }
  function fitAll() { document.querySelectorAll('.card textarea').forEach(fit); }
  document.addEventListener('input', function (e) { if (e.target.tagName === 'TEXTAREA') fit(e.target); });
  window.addEventListener('resize', fitAll);

  // The bar with tiles, filters and progress sticks to the top and shrinks once you scroll past it.
  var bar = document.getElementById('bar');
  function barHeight() { document.documentElement.style.setProperty('--bar-h', (bar.offsetHeight + 12) + 'px'); }
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(function (entries) {
      bar.classList.toggle('stuck', !entries[0].isIntersecting);
      barHeight();
    }).observe(document.getElementById('bar-top'));
  }
  window.addEventListener('resize', barHeight);

  function copyText(text, button, label) {
    function ok() { button.textContent = 'Copied'; setTimeout(function () { button.innerHTML = label; }, 1500); }
    function fallback() {
      var ta = document.createElement('textarea'); ta.value = text; document.body.appendChild(ta);
      ta.select(); try { document.execCommand('copy'); ok(); } catch (e) {} document.body.removeChild(ta);
    }
    if (navigator.clipboard && window.isSecureContext) { navigator.clipboard.writeText(text).then(ok, fallback); }
    else { fallback(); }
  }

  // Safety case: Approve stays disabled until the box is ticked. Ticking it clears the reminder.
  var SAFETY_HINT = 'Tick "I\u2019ve read this is a safety case" before approving.';
  document.addEventListener('change', function (e) {
    if (!e.target.classList.contains('ack-box')) return;
    var card = e.target.closest('.card'), status = card.querySelector('.status');
    card.querySelector('[data-act=approve]').disabled = !e.target.checked;
    if (e.target.checked && status.textContent === SAFETY_HINT) {
      status.textContent = state[card.dataset.case].action === 'pending' ? 'Not reviewed yet.' : '';
    }
  });

  function act(card, action) {
    if (!card || !card.dataset.review) return;
    var key = card.dataset.case, st = state[key];
    var ta = card.querySelector('textarea'), status = card.querySelector('.status');
    var ack = card.querySelector('.ack-box');
    st.note = card.querySelector('.note').value;
    if (action === 'edit') {
      ta.readOnly = false; ta.focus();
      status.textContent = 'Editing. Approve when you are happy with it.';
      return;
    }
    if (action === 'copy') { copyText(ta.value, card.querySelector('[data-act=copy]'), 'Copy <kbd>c</kbd>'); return; }
    if (action === 'reject' && st.kind !== 'draft') return;
    if (action === 'approve' && ack && !ack.checked) {
      status.textContent = SAFETY_HINT;
      ack.focus();
      return;
    }
    ta.readOnly = true;
    st.final = ta.value; st.edited = st.final !== st.original; st.at = new Date().toISOString();
    st.action = action === 'approve' ? (st.edited ? 'approved_edited' : 'approved') : 'rejected';
    card.classList.remove('d-approved', 'd-rejected');
    card.classList.add(action === 'approve' ? 'd-approved' : 'd-rejected');
    var extra = st.kind !== 'holding' ? ''
      : ack ? ' A service manager must still contact the customer today.'
      : ' ' + card.dataset.team + ' must still act on the case.';
    status.textContent = action === 'approve'
      ? (st.edited ? 'Approved with your edits.' : 'Approved.') + ' Copy it into your mail tool to send. Nothing was sent from here.' + extra
      : 'Rejected. Handle this one by hand.';
    dirty = true;
    updateProgress();
  }

  document.addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b || b.disabled) return;
    if (b.dataset.act) { var card = b.closest('.card'); setFocus(card, false); act(card, b.dataset.act); }
  });

  function csvCell(v) { v = String(v == null ? '' : v); return '"' + v.replace(/"/g, '""') + '"'; }
  document.getElementById('download').addEventListener('click', function () {
    var lines = [['case', 'kind', 'message_ids', 'ticket', 'action', 'edited', 'original_draft', 'final_text', 'note', 'decided_at'].join(',')];
    reviewCards.forEach(function (c) {
      var st = state[c.dataset.case];
      st.note = c.querySelector('.note').value || st.note;
      lines.push([c.dataset.case, st.kind, c.dataset.ids, c.dataset.ticket, st.action, st.edited ? 'y' : 'n',
                  st.original, st.final, st.note, st.at].map(csvCell).join(','));
    });
    var blob = new Blob(['\ufeff' + lines.join('\r\n') + '\r\n'], {type: 'text/csv;charset=utf-8'});
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob); a.download = 'decisions.csv';
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    dirty = false;
  });

  // Keyboard: j/k move between visible cases, a/e/r/c act on the focused case.
  var current = null;
  function setFocus(card, scroll) {
    if (current) current.classList.remove('focused');
    current = card;
    if (card) { card.classList.add('focused'); if (scroll) { card.focus({preventScroll: true}); card.scrollIntoView({block: 'nearest'}); } }
  }
  // Clicking or tabbing anywhere in a case (its text, the draft, the safety box) selects it,
  // so the shortcuts act on the case you are looking at.
  function selectFrom(e) { var card = e.target.closest && e.target.closest('.card'); if (card) setFocus(card, false); }
  document.addEventListener('mousedown', selectFrom);
  document.addEventListener('focusin', selectFrom);

  document.addEventListener('keydown', function (e) {
    var t = e.target, tag = (t.tagName || '').toLowerCase();
    // Typing: shortcuts are off only while you can actually type (an editable draft or the note box).
    var typing = (tag === 'textarea' && !t.readOnly) || (tag === 'input' && t.type === 'text');
    if (typing) {
      if (e.key === 'Escape') { t.blur(); if (tag === 'textarea') t.readOnly = true; }
      return;
    }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    var cards = visibleCards(), i = cards.indexOf(current);
    if (e.key === 'j') { setFocus(cards[Math.min(i + 1, cards.length - 1)], true); e.preventDefault(); }
    else if (e.key === 'k') { setFocus(cards[Math.max(i - 1, 0)], true); e.preventDefault(); }
    else if (e.key === 'a') { act(current, 'approve'); }
    else if (e.key === 'e') { act(current, 'edit'); e.preventDefault(); }
    else if (e.key === 'r') { act(current, 'reject'); }
    else if (e.key === 'c') { act(current, 'copy'); }
  });

  window.addEventListener('beforeunload', function (e) {
    if (dirty) { e.preventDefault(); e.returnValue = ''; }
  });

  applyFilters();
  updateProgress();
  barHeight();
})();
"""
