# 25 Patent and IP intelligence

Find and organise patent information.

| | |
|---|---|
| You give | A description of the invention, exports from Google Patents, Lens, PATENTSCOPE or Espacenet, or claim texts. |
| You get | Search strings for each database, a landscape by applicant, class, country and year, families, claim structure, a table of invention features beside claim elements, a disclosure draft, and records for the knowledge graph. |
| Built-in checks | Numbers get one spelling, and families are joined by shared priority. The disclosure asks for every earlier talk, poster or paper. |
| Limits | No statement on novelty, patentability or freedom to operate. Word comparison is not claim interpretation. Applications of the last 18 months are not public. Live search covers US applications and needs a free USPTO key. |

## Commands

| Command | Does |
|---|---|
| `phd.py patent plan` | Search strings for patent databases |
| `phd.py patent search` | Search US applications at the USPTO (needs USPTO_API_KEY) |
| `phd.py patent landscape` | Applicants, classes, countries and years in search exports |
| `phd.py patent records` | Patents as records for graph build |
| `phd.py patent families` | Group documents of one family |
| `phd.py patent claims` | Split a claim set into independent and dependent claims |
| `phd.py patent compare` | Put invention features beside claim elements |
| `phd.py patent disclosure` | Draft an invention disclosure |

Options: `python scripts/phd.py patent COMMAND --help`. Server tool: `search_patent_prior_art`.

## Files

- [Instructions](../../skills/25-patent-ip-intelligence/SKILL.md)
- [Reading claims](../../skills/25-patent-ip-intelligence/references/reading-claims.md)
- [Searching](../../skills/25-patent-ip-intelligence/references/searching.md)
- Template: [invention.json](../../skills/25-patent-ip-intelligence/templates/invention.json)
- Template: [questions-for-the-attorney.md](../../skills/25-patent-ip-intelligence/templates/questions-for-the-attorney.md)
- [Worked example](../../skills/25-patent-ip-intelligence/examples/worked-example.md)

## Tests

[patents.yaml](../../tests/benchmarks/patents.yaml), [test_patents_software_simulation.py](../../tests/test_patents_software_simulation.py), [test_cross_skill.py](../../tests/test_cross_skill.py).
