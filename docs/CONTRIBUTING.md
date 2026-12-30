# Contributing

Corrections from people who know a field are especially welcome.

1. Open an issue for anything larger than a small fix.
2. Follow the [Developer guide](DEVELOPER_GUIDE.md), and add a test that fails without your change.
3. Run `python -m pytest -n auto` and `claude plugin validate . --strict`.
4. A new or changed skill needs commands that run, a benchmark with a known answer, a page in `docs/skills/`, and settings in all eight discipline packs.
5. Say in the pull request what you ran and what you did not.

**Research content:** cite an authority for any new methodological claim. Name a reporting guideline only if you have checked it. Mark invented examples as illustrative, and never include a reference you have not verified.

**Not accepted:** features that hide AI use, defeat similarity checks, fabricate data or sources, or label journals without evidence. Real participant data or copyrighted papers must not be added, even as test files.

**Security or privacy problems:** report them privately through the repository's Security tab, not in a public issue.
