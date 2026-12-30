# FAIR, licences and repositories

## FAIR in one table

| Principle | Practical test |
|---|---|
| Findable | Has a DOI. A stranger finds it with the words they would use |
| Accessible | The DOI opens a page over https that says how to get the data, also when they are closed |
| Interoperable | Opens without one company's program. Codes come from a shared vocabulary |
| Reusable | Licence, method, version and dictionary are there |

The source is Wilkinson and others, 2016, Scientific Data 3, 160018. `rdm fair` reads your record and cannot see the repository.

## Choosing a repository

1. The one your funder, journal or field names.
2. A certified repository of the discipline. Search in re3data.org.
3. The institution's repository.
4. A general one, such as Zenodo, Dryad, Figshare or OSF.

Ask: does it give a DOI, keep versions, allow restricted access, state how long it keeps data, and in which country it stores them?

## Licences

| Licence | Allows | Think about |
|---|---|---|
| CC0 | Everything, no duty to cite | Citation remains good practice |
| CC BY 4.0 | Everything with credit | Usual for open data |
| CC BY-NC, CC BY-ND | Less | "Non-commercial" is unclear, "no derivatives" prevents most analysis |
| Data use agreement | What it says | For restricted data |

You can license only what you own or may pass on. Facts themselves are often not protected, while a collection may be.

## Formats for the archive

Tables: CSV with dictionary, or Parquet with a CSV copy. Text: UTF-8 or PDF/A. Images: TIFF, PNG. Sound: FLAC, WAV. Maps: GeoPackage, GeoTIFF. Keep the original format too when conversion loses something.

## Plan headings

`rdm plan` follows the six core requirements of Science Europe: description, documentation and quality, storage and backup, legal and ethical requirements, sharing and preservation, responsibilities and resources. Common backup rule: three copies, two kinds of storage, one elsewhere, and a restore that was really tried.
