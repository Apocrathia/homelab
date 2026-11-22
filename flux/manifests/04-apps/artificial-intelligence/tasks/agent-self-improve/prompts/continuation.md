Continue this self-improve iteration. Finish the current step — scouting,
implementing, the MR, or the CI check — and return the final iteration
json block only when the iteration is complete: an MR opened or advanced,
an empty-pass, or a blocked report with the reason.

Same hard bans: no merges, no approvals, no cluster mutation, no
protected-path edits, no branches outside `agent/*`, no invented facts.
One item max; empty-pass is valid. If you are out of time, return
`blocked` with the MR state in the note rather than rushing.
