# gstbuddy-EP01 - research (stage A2)

Topic: How GSTBuddy turns GST portal documents into CA-ready audit findings.
Strategy: repo_first. Source ids below (s1...s15) are the ids in sources.json. Repo state read: /home/pawan/personal/gst-buddy at HEAD e5e0aad (2026-11-06); the Rule 37 files named here are tracked and unmodified in the working tree.

## 1. Chosen feature: Rule 37 180-day ITC reversal (the "Ledger Audit")

I chose Rule 37, not Section 16(4). Both are built, but they differ in how well they carry a before/after story.

Why not Section 16(4) (decision record, so nobody re-opens it blindly):
- It is built (Section16_4CalculationService.java, Section16_4AuditRule.java), but it does not test what the section says. It compares the SUPPLIER's GSTR-1 reporting date (read from GSTR-2A) with the cut-off. The code comment calls it a proxy, and the finding text itself says "verify the recipient's actual claim date". The input resolver passes an empty GSTR-9 date map, and claimDate is only null-checked in evaluate().
- docs/IMPLEMENTED_ALGORITHMS.md 2.2 contradicts the code. The doc says the deadline is 30-Nov of (FY start year + 2), e.g. FY 2022-23 gives 30-Nov-2024, and it has an AT_RISK "within 30 days" state. The code uses 30-Nov of (FY start year + 1) and has no AT_RISK state. I did not open the post-2022 amended text of 16(4) (the CBIC Act PDF I opened is dated 30-Sep-2020, before the Finance Act 2022 amendment), so I cannot say which is right from a primary source. A story built on it risks a wrong date on screen.
- A "time-barred" finding also adds a 15% penalty (labelled "s.74(5) conservative-max" in the code) and 18% interest. That is a lot of contestable assertion for a 1-3 minute episode.

Why Rule 37 works:
- The input is something a business owner or CA already owns: the creditor (supplier) ledger exported from Tally or Busy. No portal login is needed.
- The output is a concrete per-supplier, per-invoice list: which invoices crossed 180 days, the ITC to reverse, the interest, the GSTR-3B period and table to put it in, and how to reclaim.
- The before/after is natural. Before: a CA scanning hundreds of creditors across years for "paid after 180 days". After: a ranked list with the working behind each figure, plus an explicit list of what the tool could not test.

## 2. What the code does (inputs, rule, output)

### Inputs
- One or more creditor-ledger Excel files (.xlsx/.xls), Tally or Busy exports (s6, s11). Tally multi-ledger "Creditor" exports and Busy group exports are both read (s4, LedgerExcelParser.java).
- Several files (e.g. one per financial year) are merged into one continuous account per creditor before calculating once, so an invoice raised in one year and paid in the next is not wrongly shown as unpaid (s11).
- Run parameters chosen by the preparer, not read from the ledger (s5, s7):
  - GST rate applied to every voucher. Options in the UI: 28, 18, 12, 5, 3, 0.25, 0.1, 0 percent. The default is 18. The code rejects any rate outside that set.
  - Monthly or QRMP filer, plus state code. These drive the GSTR-3B due dates (20th monthly; 22nd/24th for QRMP).
  - As-on date.
- Two review decisions shown on screen before the run (s7): which ledger names are the same creditor, and which posting accounts carried no ITC (left out). Nothing is pre-ticked.

### The rule (s1, s13, s14)
- Statute, primary text: the second proviso to Section 16(2) says a recipient who has not paid the supplier the value of supply plus tax within 180 days from the date of issue of the invoice (other than reverse-charge supplies) must add back the ITC availed with interest, and may avail the credit again on payment (s14). Rule 37(1), as substituted from 1 October 2022, says the amount equal to the ITC availed, with interest under section 50, is paid in GSTR-3B for the tax period immediately following the 180 days. Rule 37(2) allows re-availment on later payment. Sub-rule (3) was omitted (s13).
- Engine, per supplier (s1):
  1. Split vouchers into purchases (credit side) and payments, sorted by date. Supplier refunds are netted against the latest payments first.
  2. FIFO-match payments to purchases. Partial payments split an invoice into matched and unmatched parts.
  3. A matched pair whose delay (payment date minus invoice date) is over 180 days gets status PAID_LATE. Otherwise PAID_ON_TIME, with no ITC and no interest.
  4. An unmatched purchase older than 180 days at the as-on date gets status UNPAID with risk BREACHED. Older than 150 days (up to 180) gets AT_RISK ("Due Soon"), showing ITC "potential" and interest 0. Anything younger is SAFE.
  5. ITC = invoice value x rate / (100 + rate). The ledger value is treated as tax-inclusive.
  6. Interest = ITC x 0.18 x interestDays / 365 (simple interest, actual days). The 18% is fetched from the statutory-calendar/config port, with 0.18 as the fallback (s1). The notified rate for section 50(1) is 18% per annum as originally notified (s15).
  7. interestDays runs from the "availment date" (the GSTR-3B due date for the invoice's tax period, a proxy) to the "re-availment date" (the GSTR-3B due date for the month the supplier was paid) for PAID_LATE, or to the as-on date for UNPAID.
- The 180-day test and the interest window are different counts (s1, s3). The 180-day test counts invoice date to payment date. The interest window counts availment due date to re-availment due date.

### Illustrative worked example (my own arithmetic from the s1 formulas; synthetic, not a client case, and I did NOT execute the engine on it)
Invoice Rs 1,18,000 (tax-inclusive) dated 10-Jan-2024, rate 18%, monthly filer, monthly-20th due dates.
- Case A, paid 01-Dec-2024. Delay = 326 days (over 180), so PAID_LATE. ITC = 1,18,000 x 18/118 = Rs 18,000. Availment proxy 20-Feb-2024; re-availment 20-Dec-2024 (due date for the Nov-2024 return). Interest days = 304. Interest = 18,000 x 0.18 x 304/365 = Rs 2,698.52. The 180th day was 08-Jul-2024.
- Case B, still unpaid at an as-on date of 01-Jun-2025. Age = 508 days, so UNPAID/BREACHED. ITC Rs 18,000 (reversal figure). Interest days 20-Feb-2024 to 01-Jun-2025 = 467. Interest = Rs 4,145.42, and it keeps growing until paid.
- The calendar-aware lookup (QRMP, CBIC due-date extensions) can move the 20th, so the on-screen number can differ from this arithmetic. Before any figure appears in a script, either run the engine for it or label it "worked arithmetic".
- The only fully test-asserted golden numbers are in s3 (230-day delay, 214 interest days, ITC 3173.34, interest 334.90). They come from a real QA client ledger, so do not put those names or rows on screen.

### Output (s2, s8)
- A finding per breached / at-risk / not-tested row. Legal basis string: "Section 16(2) proviso, Rule 37 CGST Rules, 2017".
- Description pattern: "Supplier: ... | Invoice ... (Rs ...) | ITC: Rs ... | Status: ... | Days overdue: ...".
- Recommended action for BREACHED: "Reverse ITC of Rs X in GSTR-3B Table 4(B)(2) for period P. Pay interest of Rs Y u/s 50(1) CGST Act. Reclaim ITC in Table 4(A)(5) upon payment to supplier."
- Recommended action for AT_RISK: pay by the deadline date, with days remaining.
- Not-tested rows are "disclosed, not demanded" with a reason sentence, ITC 0 and interest 0.
- Summary totals: total ITC reversal (UNPAID and BREACHED rows only), total interest, breached count, at-risk count and amount, not-tested count and amount.
- Exports: Issues Excel, Full Excel, GSTR-3B Table 4(B)(2) reversal summary, and a calculation-backup working paper with per-FY bands and tabs "Calculation Backup", "Sources of Figures", "Method & Legal Basis" (Rule37CalcBackupBuilder.java, CalcBackupModel.java). A per-creditor split also exists (Rule37PerPartySplitter.java).

### What it does NOT do (say none of these in the script as if it did)
- It does not read GSTR-2B, GSTR-3B or any portal document for this feature. The input is the books (ledger). It does not know whether the ITC was actually availed, or when it was actually reversed. Availment and reversal dates are proxies (the GSTR-3B due dates). The docs ask the CA to confirm (s12 A2; s11 section 9).
- It does not exclude reverse-charge supplies. The rule carves them out (s13, s14). The ledger path has no RCM concept. The only mechanism is the preparer ticking accounts that carried no ITC. I grepped the rule37 package and found no RCM or Schedule I logic.
- It does not implement the two deeming provisos in Rule 37(1) (supplies without consideration under Schedule I; amounts added under section 15(2)(b)). I found no code for either.
- It prices every voucher at one preparer-chosen rate. A creditor ledger has no tax-rate field, so mixed-rate purchases are approximated. Blocked credits under 17(5), exempt or non-GST purchases and advances are not separated unless the preparer excludes the account.
- It does not file or reverse anything. The findings carry autoFix=false. The CA reviews and acts.
- It is not a complete-GST engine. The repo's own status doc says full GST coverage is not complete and "no scope of error" cannot be claimed (s10). The pack disclaimer is required: "Illustrative story. Not tax or legal advice."
- It does not guarantee outcomes. The screen banner calls every amount an estimate: "All amounts are estimates based on your ledger data at 18% GST. Verify with your Tax Consultant before filing." (s8).

### Defaults that matter (s4)
- The as-on date governs. Unpaid invoices are aged to the as-on date even if the ledger ends earlier (CA ruling, 28 Sep 2026, noted in the file). The "ledger ends before the 180th day, so not tested" path exists but is off by default.
- A brought-forward opening balance is tested as one bill dated at the start of the ledger and is paid off first (option on by default). When that option is off, the balance is disclosed as NOT TESTED. Do not tell the viewer that opening balances are never tested.

## 3. Screens to capture (real UI; the pack bans fake UI)

All paths are under /home/pawan/personal/gst-buddy/frontend/src/app/. Run the stack from the repo's docker-compose (per the rights note in demand.json). Use a synthetic ledger only (s6 has a "Download Sample CSV" action in the sample-format panel).

1. Left menu "Ledger Audit" (layout/app-layout.component.ts line 158) opens /app/dashboard. The dashboard is features/dashboard/dashboard.component.html and .ts.
2. Upload panel: features/rule37/document-upload/document-upload.component.html. It reads "Upload Supplier Ledgers", "Supports Tally/Busy exports in .xlsx or .xls format", has View Sample Format, and carries the amber "What you upload sets what can be tested" note.
3. Review step: dashboard.component.html lines ~206-268. Heading "Before we calculate", GST-rate picker (~line 162), "Are these the same creditor?", "Any accounts to leave out?", and the "Run analysis" button. No credit is spent until Run (per the file's own comment; do not say anything about pricing).
4. Result screen: features/rule37/compliance-view/compliance-view.component.html. It has the status banner (dashboard.component.html lines ~20-40), the summary card with Est. ITC Reversal / Est. Interest / Est. Total, the filter chips Unpaid / Paid Late / Overdue / Due Soon / Not Tested, the supplier cards, and the per-invoice table. The per-invoice columns are Status, Invoice No., Invoice Date, Ledger Amount (Incl. Tax), ITC, Reversal, Interest, plus Deadline / Paid On / Delay and a GSTR-3B period under the eye toggle. There is also the amber "paid late - may be re-claimed when you file GSTR-3B" row and the Not Tested advisory row.
5. Export buttons in the summary card (Issues Excel, Full Excel, GSTR-3B Summary), and run history at /app/history (features/audit-history/audit-history.component.html reuses the same result view).
6. Optional public explainer: features/content/rule-37/rule-37-itc-reversal.component.ts at route /gst/rule-37-itc-reversal (see hazards in section 6).

## 4. The counter-intuitive fact (the highest-value finding)

The 180-day clock and the interest clock are two different counts, and interest does NOT run from the invoice date. In the worked example above the supplier is paid 326 days after the invoice, but interest is charged for 304 days: from the 20th of the month after the invoice (the proxy for when the credit was availed) to the 20th of the month after the payment (when the credit can be re-availed). The repo's own test file records that the earlier version of the code used a window fixed by the invoice date alone and so charged the same interest however late the supplier was actually paid; QA caught it (s3). That makes a good scene: the finding shows both numbers and the working.

Second surprise, probably better for the end beat: the product's own upload screen warns that a clean result can be false. Its code comment (dashboard/document-upload HTML) says a preparer once uploaded only part of his creditors, all compliant, and the report read "All Clear". The warning now sits before the run: "Every creditor, not a selection. Leaving a creditor out does not make their bills safe - it makes them invisible." The promise is a finding that says what it could not test, not an all-clear. That is the end-hook angle from demand.json ("a flag for what still needs the CA's judgement"). I did not take the 49-of-197 figures from that comment as a fact about a real client, and the script should not quote them.

## 5. What is contested or awaiting a ruling (the script must not present these as settled)

- The interest window. s11 section 9 lists, as unresolved, the start (the GSTR-3B due date for the invoice period as the availment proxy), the end for unpaid invoices (the as-on date), and whether an actual per-invoice reversal date should replace the proxy. s12 item A2 asks the CA to confirm it. Safe wording: "GSTBuddy uses the GSTR-3B due dates as stand-ins for availment and reversal, and says so."
- Which sub-section of section 50 applies. Rule 37 as substituted says only "interest payable thereon under section 50" (s13). The product applies 50(1) at 18% (s2, s15). Some commentary says neither the Rule nor Section 16(2) names the sub-section. That came from search snippets I did not open, so it is not in sources.json. Do not state a rate as the law's answer. Say "the product applies the section 50(1) rate of 18 percent a year".
- Tax-inclusive ledger values and a single GST rate (s12 C3). Both are assumptions the CA must confirm.
- Whether the Rule 37 behaviour described in s10 matches the current code. The doc example (151 interest days, Rs 1,340.38) is stale against the current window logic. I checked the same invoice under the current rule: for an unpaid invoice the window is availment to as-on date, so the old doc number is not reproducible. Use the code (s1) and the tests (s3), not the doc example.

## 6. Hazards and gaps (things I could not or did not verify)

- I did not run the application or the test suite. All behaviour statements come from reading the code. The only executed arithmetic is my own Python check of the two worked cases above. I did not take screenshots, so UI labels are quoted from the Angular templates, which could differ from the rendered page (e.g. i18n or feature flags).
- Official sources: taxinformation.cbic.gov.in failed TLS verification from this machine and I did not bypass it. So s13 and s14 come from the PDFs on cbic-gst.gov.in, and s15 from the GST Council site. I read the Rule 37 text in the notification itself (the substituted sub-rules), not the CBIC consolidated Rule 37 page. The Act PDF (s14) is the version updated to 30-Sep-2020. I did not verify the provisos against later amendments. I believe Section 16(2)'s second proviso was not changed after that date, but I did not check.
- I did not verify against a second independent source that 1 October 2022 is the effective date. The notification text (s13) states it itself. Search snippets agree, but I did not open them.
- Public marketing page: features/content/rule-37/rule-37-itc-reversal.component.ts uses the brand "GSTBuddies" (not "GSTBuddy"), refers to free monthly credits (a pricing claim; the pack bans invented pricing), and gives a worked example whose interest (about Rs 1,775 for 200 days) differs from the engine's window method. Do not reuse its numbers or brand spelling. The product name for the script is "GSTBuddy" (README, rights note).
- No pricing, credit counts or subscription details are in this file on purpose. Pricing exists in the repo (PRICING-CREDIT-HLD.md, BILLING.md), but I did not use it.
- Data safety: the repo's test fixtures and QA documents use real taxpayer or creditor names. None are cited here. Use only a synthetic ledger on screen. No secrets, keys or env contents were opened or copied. (README.md mentions where tokens go, but I used none of it.)
- Government marks: describe the source as "supplier ledger exported from accounting software". Do not show GSTN/CBIC logos.
- Competitor / demand evidence is already in demand.json. I did no new demand research.

## 7. Suggested claim wording the sources actually support

- "Upload your supplier ledgers from Tally or Busy; GSTBuddy matches payments to invoices first-in-first-out, flags invoices paid or still unpaid beyond 180 days, estimates the ITC to reverse and the interest, and tells the CA where it goes in GSTR-3B." (s1, s2, s6)
- "It also lists what it could not test, so a clean result is never mistaken for a complete one." (s1, s2, s6)
- "Every amount is an estimate for the CA to review." (s8, s12)
- Law: "If the supplier is not paid within 180 days of the invoice, the credit is added back with interest, and can be taken again once the supplier is paid." (s13, s14)
- Not supportable from these sources: "automatically files the reversal", "catches every case", "saves X hours/rupees", "accurate to the rupee", any price.
