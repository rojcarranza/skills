---
type: regex
flags: s
pattern: '## Questions for the team\n.*## Acceptance Criteria\n.*## Design\n.*```mermaid\n.*## Core tasks\n.*## Testing\n.*## Notes\n.*\n-{3}\n.*## For the agent\n'
target: {source: file, path: parcel-job/plans/sb-PROJ-4321.md}
---
