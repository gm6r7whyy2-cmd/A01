---
name: instagram-reel-editor
description: Edit a user-provided local clip for an Instagram Reel or Story and prepare the caption, covers, captions plan, and publish-ready export.
---

# Instagram Reel editor

Inspect the source before choosing the cut. Preserve the opening payoff where it starts quickly. Keep faces and on-screen text away from overlay regions for the intended placement. Choose fit framing to preserve edges or crop framing when the subject can stay centered. A01 can render a trimmed 1080 × 1920 MP4. Review the export before describing it as ready.

```sh
{{A01}} instagram video SOURCE --start START_SECONDS --end END_SECONDS --framing fit
```

Quote the actual file path, use `--framing crop` when appropriate, and add `--mute` only when sound should be removed. Share the resulting file path, cut times and the caption draft. Use the studio’s owner-controlled publish flow. For Instagram Login, Meta reads media from an accessible HTTPS URL. Use a linked Facebook Page token in A01 when uploading a local video directly.
