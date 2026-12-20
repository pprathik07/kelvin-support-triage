"""The team's work screen: complete, consistent, safe to open, and honest about its data."""

import html
import os
import re
import unittest

from helpers import fresh_run


def text(fragment):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


class ReviewHtml(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, _, cls.tmp = fresh_run()
        with open(os.path.join(cls.tmp.name, "review.html"), encoding="utf-8") as f:
            cls.page = f.read()
        cls.cards = re.findall(r'<article class="card s-(\w+)"[^>]*data-ids="([^"]*)"', cls.page)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def card(self, ids):
        return re.search(r'<article[^>]*data-ids="' + ids + r'".*?</article>', self.page, re.S).group(0)

    # --- complete and safe ---

    def test_every_message_is_on_the_page_once(self):
        ids = " ".join(i for _, i in self.cards).split()
        self.assertEqual(sorted(ids), [f"m{i:02d}" for i in range(1, 25)])

    def test_no_raw_personal_numbers(self):
        for secret in ("4521 8890 1234", "452188901234", "90000 11223", "9000011223", "11223"):
            self.assertNotIn(secret, self.page)
        self.assertIn("[AADHAAR REDACTED]", self.page)
        self.assertIn("[PHONE ••••••1223]", self.page)
        self.assertIn("Aadhaar and phone numbers are masked", self.page)

    def test_works_offline(self):
        self.assertIsNone(re.search(r'(src|href)="(https?:)?//', self.page))
        self.assertNotIn("@import", self.page)

    # --- one unit (cases) everywhere, and the numbers add up ---

    def test_one_card_per_case(self):
        by_ids = {i: s for s, i in self.cards}
        self.assertEqual(by_ids["m01 m07 m15"], "p1")     # three angry emails, one urgent card
        self.assertEqual(by_ids["m12 m22"], "draft")       # repeat question, one reply
        self.assertEqual(len(self.cards), 21)             # 24 emails -> 21 cases

    def test_team_pills_sum_to_total_cases(self):
        pills = {t: int(n) for t, n in re.findall(r'class="chip" data-team="([^"]+)" data-count="(\d+)"', self.page)}
        self.assertIn("Ignore", pills)                     # the sales pitch is counted too
        self.assertEqual(sum(pills.values()), len(self.cards))
        for team, n in pills.items():
            self.assertEqual(n, self.page.count(f'data-team="{team}" data-case='), team)

    def test_tiles_match_section_counts(self):
        tiles = re.findall(r'class="tile t-(\w+)" data-filter="\w+" data-count="(\d+)"', self.page)
        sections = re.findall(r'data-sec="(\w+)">(?:<details class="collapsed"><summary>)?<h2>[^<]*'
                              r'<span class="cnt" data-total="(\d+)"', self.page)
        self.assertEqual(tiles, sections)
        self.assertEqual(sum(int(n) for _, n in tiles), len(self.cards))
        self.assertEqual(dict(tiles), {"p1": "4", "person": "7", "draft": "8", "noreply": "2"})
        self.assertIn("4 cases (6 emails)", self.page)
        self.assertIn("8 cases (9 emails)", self.page)

    def test_progress_counts_replies_and_holding_replies(self):
        self.assertIn("0 of 8 replies · 0 of 3 holding replies reviewed", self.page)
        self.assertEqual(self.page.count('data-review="draft"'), 8)
        self.assertEqual(self.page.count('data-review="holding"'), 3)
        script = re.search(r"<script>(.*)</script>", self.page, re.S).group(1)
        self.assertIn("' of ' + n.draft + ' replies \\u00b7 '", script)  # the script updates the same words
        self.assertIn("' of ' + n.holding + ' holding replies reviewed'", script)

    def test_tiles_filters_and_progress_stick_to_the_top(self):
        bar = re.search(r'<div class="bar" id="bar">.*?\n</div>', self.page, re.S).group(0)
        for part in ('class="tiles"', 'class="chips"', 'id="ptext"', 'id="download"', 'id="showing"'):
            self.assertIn(part, bar)
        self.assertIn(".bar{position:sticky;top:0", self.page)
        self.assertIn("scroll-margin-top:var(--bar-h", self.page)  # j/k never hide a card under the bar

    def test_draft_boxes_grow_to_fit_their_text(self):
        script = re.search(r"<script>(.*)</script>", self.page, re.S).group(1)
        self.assertIn("ta.style.height = (ta.scrollHeight + 2) + 'px'", script)
        self.assertIn("addEventListener('input'", script)
        self.assertIn("overflow:hidden}", re.search(r"textarea\{[^}]*\}", self.page).group(0))

    # --- review actions ---

    def test_drafts_have_approve_edit_reject_copy(self):
        drafts = re.findall(r'<article[^>]*data-review="draft".*?</article>', self.page, re.S)
        self.assertEqual(len(drafts), 8)
        for d in drafts:
            for act in ("approve", "edit", "reject", "copy"):
                self.assertIn(f'data-act="{act}"', d)
        self.assertIn("Download decisions", self.page)

    def test_dangerous_cases_have_no_approve_button(self):
        for ids in ("m01 m07 m15", "m03", "m20", "m08"):
            self.assertNotIn('data-act="approve"', self.card(ids), ids)

    def test_holding_replies_have_approve_edit_copy(self):
        for ids in ("m04", "m21", "m11"):
            card = self.card(ids)
            self.assertIn('data-review="holding"', card, ids)
            self.assertIn(">Approve holding reply <kbd>a</kbd></button>", card, ids)
            self.assertIn('data-act="edit"', card, ids)
            self.assertIn('data-act="copy"', card, ids)
            self.assertNotIn('data-act="reject"', card, ids)  # a person still owns the case
            self.assertNotIn("<details class=\"holding\"", card, ids)
        for ids in ("m04", "m21"):  # only the safety reply is locked
            self.assertIn('data-act="approve">Approve holding reply', self.card(ids), ids)
            self.assertNotIn("ack-box", self.card(ids), ids)
        drafts = re.findall(r'<article[^>]*data-review="draft".*?</article>', self.page, re.S)
        self.assertTrue(all(">Approve <kbd>a</kbd>" in d for d in drafts))

    def test_safety_hint_clears_once_the_box_is_ticked(self):
        script = re.search(r"<script>(.*)</script>", self.page, re.S).group(1)
        change = script.split("document.addEventListener('change'", 1)[1].split("});", 1)[0]
        self.assertIn("e.target.checked && status.textContent === SAFETY_HINT", change)
        self.assertIn("'Not reviewed yet.'", change)
        self.assertEqual(script.count("before approving."), 1)  # one hint text, defined once

    def test_safety_holding_reply_is_locked_until_acknowledged(self):
        m11 = self.card("m11")
        self.assertIn('data-review="holding"', m11)
        self.assertIn('data-act="approve" disabled', m11)
        self.assertIn("ack-box", m11)
        self.assertIn("I&#x27;ve read this is a safety case", m11)
        self.assertIn('data-act="edit"', m11)
        self.assertIn('data-act="copy"', m11)
        self.assertNotIn('data-act="reject"', m11)
        draft = re.search(r"<textarea[^>]*>(.*?)</textarea>", m11, re.S).group(1)
        body = html.unescape(draft).split("\n\n")[1]
        self.assertEqual(body.splitlines(), ["Please keep the appliance unplugged.", "Please don't use it.",
                                             "A service manager will contact you today."])
        # The line above the draft explains the holding reply; "Why" doesn't repeat it.
        why = text(re.search(r'<p class="why">.*?</p>', m11).group(0))
        self.assertNotIn("holding reply", why.lower())
        self.assertIn("A service manager must contact the customer today", why)

    def test_keyboard_approve_is_blocked_until_safety_box_is_ticked(self):
        """Pressing 'a' must hit the same safety gate as clicking Approve.
        unittest has no JavaScript engine, so this checks the page's script; the README notes the
        browser check that exercises it for real."""
        script = re.search(r"<script>(.*)</script>", self.page, re.S).group(1)
        act = script.split("function act(card, action)", 1)[1].split("document.addEventListener('click'", 1)[0]
        keys = script.split("addEventListener('keydown'", 1)[1]
        # The 'a' key goes through act(), the only place a decision is recorded ...
        self.assertIn("e.key === 'a') { act(current, 'approve')", keys)
        self.assertEqual(script.count("st.action ="), 1)
        self.assertIn("st.action =", act)
        # ... and act() refuses an unticked safety case before it records or marks anything.
        gate = act.index("action === 'approve' && ack && !ack.checked")
        self.assertLess(gate, act.index("return;", gate))
        self.assertLess(act.index("return;", gate), act.index("st.action ="))
        self.assertLess(act.index("return;", gate), act.index("d-approved"))
        # Clicking the box (or anywhere in the card) makes that card the one the keys act on,
        # and the keys still work while the cursor is in the read-only draft.
        self.assertIn("addEventListener('focusin', selectFrom)", script)
        self.assertIn("addEventListener('mousedown', selectFrom)", script)
        self.assertIn("(tag === 'textarea' && !t.readOnly)", keys)

    # --- grounding: match, freshness, conflict, thread timeline ---

    def test_match_chip_on_every_card(self):
        matches = dict(re.findall(r'data-ids="([^"]+)"[^>]*data-match="([^"]+)"', self.page))
        self.assertEqual(len(matches), len(self.cards))
        self.assertEqual(matches["m05"], "Ticket found")
        self.assertNotIn("Matched", self.page)       # "found" is all it means; it isn't a green light
        self.assertIn('<span class="match m-none">Ticket found</span>', self.card("m01 m07 m15"))
        self.assertEqual(matches["m14"], "Invalid ID")
        self.assertEqual(matches["m21"], "Not in export")
        self.assertEqual(matches["m02"], "Order only (no refund data)")
        self.assertEqual(matches["m11"], "No ticket")
        self.assertEqual(self.page.count('<span class="match '), len(self.cards))

    def test_freshness_is_relative_to_the_email_never_now(self):
        self.assertIn("Ticket data from 07:00, 2h 5m before this email.", text(self.card("m05")))
        self.assertIn("Ticket data from 07:00, 5h 22m before the latest email (12:22).", text(self.card("m01 m07 m15")))
        self.assertIn("Checked the 07:00 ticket export, 8h 1m before this email.", text(self.card("m21")))
        self.assertNotIn('class="fresh"', self.card("m11"))   # no ticket, no ticket data to date
        for word in ("ago", "stale", "Date.now", "days old"):
            self.assertNotIn(word, self.page)

    def test_visit_at_risk_shows_both_sides(self):
        """The SR-40112 emails came before the 13:00 window end: at risk, not (yet) a data conflict."""
        card = self.card("m01 m07 m15")
        self.assertIn("Visit at risk", card)
        self.assertNotIn("Data conflict", card)
        self.assertIn("Ticket export: scheduled for today, Friday 11 December, 10 AM–1 PM (window still open) · "
                      "Customer: “Still nobody.” (m07, 09:41)", text(card))
        self.assertNotIn("Visit at risk", self.card("m12 m22"))  # visit is tomorrow: nothing missed yet

    def test_thread_timeline_uses_only_the_emails_own_words(self):
        card = self.card("m01 m07 m15")
        lines = [text(li) for li in re.findall(r"<li>.*?</li>",
                                               re.search(r'<ol class="compact">.*?</ol>', card, re.S).group(0))]
        self.assertEqual(lines, ["08:02 m01 My AC service was booked for today between 10 and 1.",
                                 "09:41 m07 Following up on my earlier mail. Still nobody.",
                                 "12:22 m15 Third mail. I took the day off for this."])
        self.assertIn("3 emails in 4h 20m · visit window ends 13:00", text(card))
        self.assertIn("2 emails in 4h 16m · visit window ends 13:00 on Sat 12 Dec", text(self.card("m12 m22")))
        for row in self.rows.values():  # every timeline line is a verbatim piece of the (masked) email
            if row["thread_key"] in ("SR-40112", "SR-40099"):
                line = next(l for l in lines + [text(li) for li in re.findall(
                    r"<li>.*?</li>", self.card("m12 m22"))] if f" {row['id']} " in f" {l} ")
                opening = line.split(f"{row['id']} ", 1)[1]
                for sentence in re.split(r"(?<=[.!?])\s+", opening):
                    self.assertIn(sentence, row["body"], row["id"])

    def test_every_card_says_why_and_source(self):
        self.assertEqual(self.page.count("<b>Why:</b>"), len(self.cards))
        self.assertEqual(self.page.count("<b>Source:</b>"), len(self.cards))
        self.assertIn("Contact them from the ticket", self.page)
        self.assertNotIn("Call them", self.page)
        self.assertIn("get the full number from the original email or ticket SR-39877", text(self.card("m03")))


if __name__ == "__main__":
    unittest.main()
