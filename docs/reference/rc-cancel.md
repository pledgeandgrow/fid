# Counts removed where ownership is known (LF15)

Under proposal 0004 ([memory-model.md](memory-model.md)) a variable owns its
value and drops it at the end of its scope; keeping a value (`var t = s`)
counts it again (`Str_dup`, `Vec_share`, `HashMap_share`) so each owner can
drop its own count. Many such counts are undone by a later drop with
nothing in between that needs them. After lowering, `lw_rc_cancel_pairs`
(compiler/lower.fd) removes them in three steps.

## In one block, and along straight chains of blocks

A `Str_dup`/`Str_drop` or `Box_dup_t`/`Box_drop_t` pair on the same pointer
with nothing between that could free or keep it goes, and so does a Vec or
map share for a temporary that is only read before its drop
(`lw_rc_cancel_share`, `LOWER_CANCEL_SHARES`). With `LOWER_CANCEL_ACROSS`
the scan follows a block into the block it jumps to when nothing else jumps
there (`lw_rc_chain_next`, at most `LW_CHAIN_MAX` = 4 blocks). Test:
`test_rc_cancel_across.fd`.

## Across joins and branches: copies that only read

`lw_rc_cancel_param_slots` handles a count made in one block whose drops are
on every path out of the copy's scope (both arms of an `if`, the join, each
`return`, each loop round):

```fid
fn pick_len(s: str, c: bool) -> i64 {
    var t: str = s;       // Str_dup(s) ... removed
    var n: i64 = 0;
    if c {
        n = show(t);
    } else {
        n = 2;
    }
    return n;             // Str_drop(t) ... removed
}
```

`t` then borrows its source instead of owning a count. That is safe when:

- **The copy only reads.** `t`'s slot is only loaded and stored (its
  address is never taken); besides the copy it is only stored literals
  (its first value, or clearing it right after a drop). Every load is
  dropped or only read (`lw_ps_use_ok`): a string by any call except a free
  or `p_str_append`, by a comparison or a print; a Vec or map by core's
  read-only calls (`lw_rc_read_only_call`), by a share for a keeper, or as a
  by-value parameter of the program's own functions (which copy a parameter
  before changing it).
- **The source outlives every read of the copy.** Either a by-value
  parameter the function never drops, frees, grows in place or stores
  through (`LOWER_CANCEL_PARAM_SLOTS`, `lw_ps_param_untouched`), or a local
  that owns its values and is not *killed* (dropped, stored into, or used
  by more than a read) on a path to a read of `t` before `t` gets a new
  value (`LOWER_CANCEL_LOCAL_SLOTS`, `lw_ps_local_src_ok`, `lw_ps_reaches`).
- **No borrower is borrowed from**, in either direction.
- **No region** is opened in the function (`lw_rg_has_region`).

Then the count and every drop of `t`'s slot go, and a Vec or map slot is
stored the source itself instead of the share. The copy keeps the lifetime
its count had (store to drops); the one difference is a path on which it is
never dropped (a loop that never ends after a kill of a local source), where
a task that borrows the argument and is never awaited could see a freed
value.

Copies that keep their count: one moved out (`return t`, a last-use push),
reassigned or appended to, changed (`w.push(9)`), or readable after its
source is dropped or reassigned.

## Checking it

- `FID_RC_SLOTS_OFF=1` turns the joins-and-branches step off.
- `tests/rc_cancel/check.sh $FID`: the C of `test_rc_cancel_diamond.fd`
  (parameters) and `test_rc_cancel_local.fd` (locals) with the step on and
  off; read-only copies lose their count and drop calls, the others keep
  them; both programs run with `--leaks`, every block freed.
- `scripts/leak-check.sh $FID` and the suite must not change.
