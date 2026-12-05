# gstbuddies-toons-hi-EP01 - research (stage A2)

Topic: the unpaid supplier bill that turns into a Rule 37 ITC reversal with interest, from the shop owner's side, and how GSTBuddies finds it in his Tally/Busy party ledger.
Format: ~45-60 s vertical cartoon, 3-5 claims. Pack `product`, strategy repo_first. Source ids s1-s13 are in sources.json.

Basis: the sibling channel's research (channels/gstbuddy/episodes/EP01/research.md) was re-verified against the repo at HEAD e5e0aad (2026-11-06), the same commit the sibling read. The Rule 37 engine, audit rule and upload and results screens show no uncommitted change. I also re-opened the three regulation PDFs and the live site (fetched 2026-12-03). Not re-opened this session: the sibling's s4/s5/s11/s12 files (options defaults, filing context, ledger-merge doc, CA-review doc). I dropped them as unneeded for a 55-second owner-side story.

What changed against the sibling: (1) new product-source claims for the free-credit allowance and "no portal login" (s5, s7); (2) the site's own Rule 37 example now matters, because the short may be paired with the site, and it conflicts with the code (section 4); (3) litigation context added (s13), with a case-number discrepancy (section 5).

## 1. The numbers that matter

- 180 days. Rule 37(1) and the section 16(2) second proviso: no payment to the supplier within 180 days of the invoice date means the ITC claimed is paid back, with interest under section 50, in the GSTR-3B for the period right after those 180 days (s10, s11). A statutory figure, not an estimate.
- Re-availing. Pay the supplier later and the credit can be taken again (Rule 37(2), s10; third proviso, s11). The product's finding text says the same (s2).
- 18 percent a year. The section 50(1) rate as notified from 1 July 2017 (s12); the engine uses 0.18 (s1). The statute only says "not exceeding eighteen per cent as notified" (s11), so say "18 percent a year" and not "the law says 18".
- 150 days. The engine's early-warning band ("Due Soon") is more than 150 and up to 180 days (s1). This is a product behaviour, not law.
- ITC arithmetic. ITC = ledger value x rate / (100 + rate), so the ledger value is treated as tax-inclusive, and the GST rate is chosen by the preparer, default 18 percent (s1; sibling s5, not re-opened).
- Free allowance. The live site says "50 free credits every month" and "No credit card required" (site, 2026-12-03). The code agrees: the free plan row is seeded at 50 a month (s7) and the landing page reads the live allowance from the plans API (s5). Quote it only at render time, as demand.json condition 9 says.

No figure here comes from a real client. No worked rupee example is recommended for the script, because the engine's interest window is a proxy (section 3) and I have not run it on a demo invoice.

## 2. How the product actually works, as far as this short may say

- Input: a creditor/party ledger exported from Tally or Busy, as Excel (.xlsx/.xls). The upload screen says it handles Tally "Multi-Ledger" exports and Busy "Account Ledger" group exports (s3).
- No GST portal login. The site says "No portal login required" (s5). That line sits in the generic step text that also covers GSTR PDF uploads. For the ledger route it is true in code: the Rule 37 engine only reads the ledger. Do not imply the product has no login of its own; it has accounts and credits.
- The engine matches each payment to the oldest unpaid invoice of that supplier (first in, first out). It tests every invoice against 180 days, whether still unpaid at the as-on date or paid late (s1). It lists the ITC to reverse and the interest per invoice. It also lists invoices it could not test, and says so (s1, s3).
- Output: a per-supplier and per-invoice list with estimated ITC reversal and estimated interest, exportable to Excel (s4). The recommended action names GSTR-3B Table 4(B)(2) for the reversal and Table 4(A)(5) to reclaim (s2).
- Each result screen carries the line "All amounts are estimates... Verify with your Tax Consultant before filing" (s4).

## 3. The counter-intuitive fact

Nothing in the GST returns records when you paid your supplier. Rule 37 is a payment-date rule, but GSTR-1, 2B and 3B carry invoice and tax data and no payment dates. So the only record of "did I pay this bill, and when?" is the owner's own party ledger. The portal cannot see the breach, and a reconciliation against 2B cannot either. This is grounded in the product's own copy (s5 line 302, s9) and is consistent with the statute: the rule keys on payment to the supplier (s10, s11), a fact the returns do not carry. I did not find a primary document saying "no return contains payment dates"; it is the product's claim plus my reading of the return forms, which I did not open. Treat it as the product's claim, wording it "the portal does not see your payments" rather than quoting a source for "no GST return".

A second surprise, from the code and not suited to a 55-second cartoon: the 180-day test and the interest count are different counts. The 180 days run from the invoice date, but the engine counts interest from the GSTR-3B due date of the invoice's month (s1). For an unpaid bill it counts to the as-on date, not "200 days from the invoice". The code comment records that an earlier version counted from the invoice date and was fixed after QA found it (s1).

## 4. Site claims checked against the code

| Site claim (gstbuddies.com, 2026-12-03) | Verdict |
|---|---|
| "Rule 37: 180-day ITC reversal, with interest on unpaid supplier invoices"; runs on the Tally/Busy party ledger | Supported (s1, s2, s3, s5) |
| "Works with Tally & Busy" | Supported for the Rule 37 ledger path (s3, s5) |
| "50 free credits every month ... No credit card required" | Supported (s5, s7). The allowance is live config: the repo's own static fallback is 20 and the explainer page text says 8. Quote at render time only. |
| "Upload Documents... drag & drop... No portal login required" | Supported for ledger upload (s5). Generic step text, so do not generalise it to the whole product. |
| "Live Example: Invoice Rs 1,00,000, GST Rs 18,000, 200 days, ITC reversal Rs 18,000, Interest (18% for 200 days) Rs 1,775" | **Contradicted by the code as a description of what the product computes.** (a) Rs 1,775 is 18,000 x 18% x 200/365 = 1,775.34, interest from the invoice date for the full 200 days. The engine counts from the GSTR-3B due date of the invoice's tax period, so the same bill would show fewer interest days and a lower figure (s1). (b) The example treats Rs 1,00,000 as the taxable value. The engine treats the ledger amount as tax-inclusive, so a Rs 1,00,000 ledger line at 18 percent gives ITC of about Rs 15,254, not Rs 18,000 (s1; arithmetic mine, not executed). Do not use these numbers or say "the product will show" them (s6). |
| "Penny-accurate calculations" (landing copy) | Not safe. docs/IMPLEMENTED_ALGORITHMS.md says the system cannot be represented as having "no scope of error" (s8). The engine also uses proxy dates. |
| "37 automated compliance checks" | Not verified; not needed. |
| Brand spelling | The site and explainer page say "GSTBuddies"; demand.json and the briefs say "GSTBuddies". The domain is gstbuddies.com. Pick one and use it consistently. |

Demand.json's angle says interest runs "from the day he took it". The code uses a due-date proxy for that day, which the CA reviewer has not formally closed. Say "interest from when he took the credit" only loosely, or just "with interest".

## 5. What is contested, and what is missing

- Constitutional challenge. The Gujarat High Court issued notice on Priya Blue Industries' petition against the second and third provisos to section 16(2) (Taxscan, 18 Nov 2025, s13). Notice stage; no final ruling found. demand.json cites the case as SCA 14829/2022 "per Grant Thornton Dec 2025". I could not confirm that number. Taxscan gives none, and a search snippet gave SCA 2342 of 2025, which I did not open. Do not name the case or number in the script. If anything is said, say "the rule is being challenged in court but applies today". I also saw mentions of a Gujarat HC Maruti Enterprise judgment and a Tripura HC Sahil Enterprises ruling on section 16(2)(c) (a different limb: supplier-paid tax). I did not open them and they are not cited.
- Interest window. Availment and reversal dates are GSTR-3B due-date proxies and the repo's own docs list the window as awaiting a CA ruling (sibling research, s11 section 9; not re-opened). The script may say "estimated interest", never "exact".
- Which sub-section of section 50 applies. Rule 37 says only "interest payable thereon under section 50" (s10). The product applies 18 percent under 50(1) (s1, s12).
- Not found: a primary-source statement that the returns carry no payment dates (section 3); Rule 37's current text on the CBIC rules page (taxinformation.cbic.gov.in failed TLS from the sibling's machine, so I used the notification PDF and did not retry); a demo invoice run through the live engine. I did not run the app or the tests; behaviour comes from reading the code.
- Caveats on the regulation sources: the CGST Act PDF is the 30 Sep 2020 consolidation (s11), and the Rule 37 text is from the 2022 amendment notification (s10), not a current consolidated rule. The Act text on the 180-day limit is unchanged in what I read, but later amendments are unchecked. The 2017 interest-rate notification may have been amended (s12).
- Reverse-charge supplies are carved out of the rule (s10, s11); the engine has no RCM logic and relies on the preparer excluding accounts (sibling research). Blocked and exempt purchases are likewise not separated. So the product does not "find only what is truly reversible"; it flags candidates for the CA to confirm.
- The "Reclaim" part is not automatic. The product tells you where to reclaim; it does not file anything (findings carry autoFix=false, per the sibling's read).

## 6. Claims safe to say, one breath each

1. "If you haven't paid a supplier within 180 days of his invoice, you have to pay back the input tax credit you took on it, with interest." (s10, s11)
2. "Pay him later and you can claim that credit again." (s10, s11, s2)
3. "Your returns don't show when you paid a supplier. Your own Tally or Busy ledger does." (s9, s5; sentence two is plain fact about what a party ledger holds). Phrase the first half as "the portal doesn't see your payments".
4. "GSTBuddies reads that ledger export and lists the bills past 180 days, with the estimated credit to reverse and the estimated interest." (s1, s3, s4)
5. "Every figure is an estimate for your CA to check." (s4, s8). It doubles as the pack disclaimer: "Illustrative story. Not tax or legal advice."

Optional end-card line, quoted at render time from the live site: "50 free credits every month, no credit card required" (s5, s7).

Do not say: any rupee example from the site; "exact", "penny-accurate" or "no scope of error"; "automatically files or reverses"; "catches every case"; "interest from the invoice date"; "no login needed" for the product as a whole; any price or discount; a court case name or number; "tax officer" endorsement imagery; the GSTN or CBIC marks.
