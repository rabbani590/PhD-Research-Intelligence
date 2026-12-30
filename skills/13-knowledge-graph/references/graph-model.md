# Graph model

## Nodes

| Type | Identity rule |
|---|---|
| paper | DOI, otherwise title and year |
| author | ORCID, otherwise the exact name as written |
| institution, journal | Exact name, ignoring case and accents |
| topic, method, dataset | Exact term, ignoring case and accents |
| finding | One statement in one paper, with its page |
| gap | The wording of the gap |

## Links

| Link | From, to | Usual record field |
|---|---|---|
| `cites` | paper, paper | `cites` (record id or DOI), or OpenAlex |
| `authored_by` | paper, author | `authors` |
| `affiliated_with` | author, institution | `affiliation` inside an author |
| `published_in` | paper, journal | `container` |
| `about` | paper, topic | `topics`, `topic`, `keywords` |
| `uses_method` | paper, method | `method`, `methods`, `design`, `designs` |
| `uses_dataset` | paper, dataset | `dataset`, `datasets`, `data_links` |
| `reports` | paper, finding | `findings` or `results` |
| `addresses` | paper, gap | `gaps` |
| `supports`, `contradicts` | finding or paper, finding or paper | `relations`, or a field of that name in a record |

Several values go in a list, or in one text separated by semicolons.

## Origin of a link

| Origin | Meaning | Use |
|---|---|---|
| `metadata` | Bibliographic record | Check spelling and duplicates |
| `service` | Reply of a scholarly service | Coverage may be partial |
| `reader` | Coded by a person or confirmed by them | Can be cited with its page |
| `draft` | Pattern-based extraction from a file | Check on the page first |

A file saved from `paper batch` is marked `draft`. After checking a record, remove its `status` field, or copy the checked values into your coded file.

## Directions of findings

Write `positive`, `negative` or `none` in `direction` and name the `outcome` with the same words in every record. Direction refers to the relation studied, not to whether the result is good. Without both fields a finding cannot appear among the candidate contradictions.

## Example of a file

```json
{"studies": [
  {"id": "S1", "title": "…", "year": 2021, "doi": "10.…", "authors": [{"family": "…", "given": "…", "orcid": "…"}],
   "topics": ["burnout"], "method": ["survey"], "datasets": ["…"], "cites": ["S4"],
   "findings": [{"id": "F1", "text": "…", "page": 12, "outcome": "burnout", "direction": "negative"}]}],
 "relations": [{"from": "F1", "to": "F7", "type": "contradicts", "page": 14, "basis": "…"}]}
```
