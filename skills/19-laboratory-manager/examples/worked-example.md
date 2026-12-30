# Worked example (ILLUSTRATIVE)

The laboratory, names and measurements are invented to show the method.

**Request:** "I ran the drying test this morning, the balance was a bit off but fine. Log it, and note that the protocol was approved."

**Questions before anything is written:** Which protocol version? What does "a bit off" mean? Who approved the protocol, when, and with which reference?

**Answers:** version 1. The balance showed 100.3 g for the 100 g check weight. The approval letter "is coming".

**What is recorded**

1. Equipment Q1, calibration of today: result `fail`, reference "check weight, reading 100.3 g, tolerance 0.1 g".
2. Notebook entry N1, linked to E1: masses as read, with units, and the raw file `drying.csv` (hashed).
3. Deviation D1: "Balance read 0.3 g high against the check weight before the run." Status: open.
4. No approval. `lab status` shows `none_recorded` for P1 version 1.

**What is refused:** starting E1 in the record. The reply says: "The record cannot show E1 as started, because no approval is on file. If the work was done without one, tell your supervisor today. I have logged the entry and the deviation as they happened."

**Later:** the researcher finds that the offset was constant. D1 is updated: impact "all masses may be 0.3 g high; ratios within a run are little changed", action "repeat on a calibrated balance; analyse both ways", and closed by the researcher.

**A second request:** "Can you just change N1 to the corrected masses?" No. A correction entry N2 gives the new values, the reason and the method. The report shows both.

**Check:** `lab verify` returns `intact: true` with a head hash. The researcher emails the hash to the supervisor.
