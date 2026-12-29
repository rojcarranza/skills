# Stage 6: release

A version people can install, words that help them use it, and what was learned.

## Release

- [ ] The end check of stage 5 found nothing missing.
- [ ] Every "release 1 is done when" item is checked.
- [ ] `sh scripts/proofs.sh --fresh` accepts every rule of the design. It runs each proof again, with no saved result. Put its output in the release notes' pull request.
- [ ] The steps only the owner can do are finished.
- [ ] The owner merged the release change, and the tag exists.
- [ ] Somebody installed or updated from the published release.
- [ ] A date is set to look at the vision's success signal.

Number versions with SemVer. Let a generator such as release-please write `CHANGELOG.md` from the commit titles, and never edit it by hand.

## Docs

Start with a README: one line on what it is, a picture, how to install it, the first use, and links to the rest.
Add a tutorial, how-to guides, a reference and an explanation when people ask. A tool only its owner uses needs the README alone.

In the README, say which rules are proved in the words of the check: which rule, with which tool, and up to which size for TLA+.

## Retro

Write `docs/retros/<version>.md` from `assets/retro.md`, with evidence from the pull requests and no blame.
Name at most five actions, each with an owner and a way to tell that it is done.
After an outage, a data loss or a rollback, write the same page about that.

## Close the loop

- Write "Implemented in <version>" at the top of the PRD and the design, on a line of its own under `Status:`.
- Add a decision record for each decision the build made silently. Mark the replaced ones.
- Sharpen `VISION.md` from the merged history, for example with [kunchenguid/vision](https://github.com/kunchenguid/vision).
- Move what the agents got wrong twice into `AGENTS.md`, for example with [kunchenguid/backpass](https://github.com/kunchenguid/backpass).
- The next version starts at stage 2, with the retro and the vision as its input.

## Sources

- [SemVer](https://semver.org/), [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), [release-please](https://github.com/googleapis/release-please).
- The four kinds of docs: [Diátaxis](https://diataxis.fr/).
- Blameless reviews with owned actions: [Google SRE, postmortem culture](https://sre.google/sre-book/postmortem-culture/).
- A retro that cites evidence: [compound-engineering-plugin](https://github.com/EveryInc/compound-engineering-plugin).
