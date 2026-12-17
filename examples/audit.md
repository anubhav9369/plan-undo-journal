# Undo journal audit — refund-batch-42

**Verdict: RECOVERABLE**

Every executed step has a verified undo path.

## Undo order (reverse of execution)
1. `s4`
2. `s3`
3. `s2`
4. `s1`

## Not executed (no journal entry)
- `s5`

