# Worked example (ILLUSTRATIVE)

The study, file and numbers are invented to show the method.

**Request:** "The journal wants my data. I removed the names. Can I put the file on Zenodo?"

**Look first:** 412 rows; columns `id`, `age`, `sex`, `village`, `diagnosis`, `phone`. The class was never written down. The profile flags `phone`.

**Risk:** `rdm risk data.csv --known age,sex,village --sensitive diagnosis` gives k = 1, with 173 people unique. Removing the names did not make the file anonymous: anyone who knows a 47-year-old woman in a small village can read her diagnosis.

**Copy:** drop `phone`, code `id`, band `age` by 15 years, group nine villages into three areas. The second run gives k = 6 and l = 2. No row is in a group below five.

**Release check:**

| Blocked by | What the researcher does |
|---|---|
| Consent to sharing is not confirmed | Reads the form: "Your data will be seen only by the research team." |
| No named person has agreed | Asks the supervisor |

**Decision:** the consent text does not allow open sharing, and no statistic can change that. The record is set to `metadata_only`. The README, dictionary and analysis code are deposited with a DOI. The paper says: "Individual data cannot be shared, because participants were told that only the team would see them. Summary tables are available at [address]."

**For the next study:** `21-research-ethics-compliance` adds a separate choice to the consent form: "I agree that data without my name are shared with other researchers."
