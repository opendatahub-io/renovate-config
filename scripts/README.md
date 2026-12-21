# Base image diff check

Run the standalone Python 3 script from a trusted, pinned release of this repository, with the current directory set to the consumer's Git checkout. Supply full commit IDs from the platform, not a PR-controlled branch name. Both commits and their history must be available. The target tip must be an ancestor of the proposed head; rebase stale proposals first.

```sh
python3 -I /trusted/verify_base_image_update.py --base "$BASE_SHA" --head "$HEAD_SHA" --family aipcc --stream 3.5
```

Use `--family rhel --stream 9.6` for RHEL 9.6 ELS application pins. The stream is a trusted policy input, not derived from the proposed tag. The check accepts one image and target tag across one or more existing build-argument files. It reads Git objects without running code from the proposed tree. Any nonzero exit means the change is **not eligible** for unattended merging.

The caller must verify the bot identity, source repository, target branch, intended image family, current head and required builds. This script does not authenticate the author, verify publication or confer merge authority. A non-eligible change must still satisfy normal review requirements. Never treat a skipped check as an eligibility decision.

From this repository run `python3 -B -m unittest discover -s scripts -v`.
