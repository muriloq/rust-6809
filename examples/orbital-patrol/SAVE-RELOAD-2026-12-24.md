# Score-save delay after RUN ORBIT — 2026-12-24

The reported PM3 symptom was a screen stuck on **Saving high score** after
launching with `RUN "ORBIT"`. Native XRoar completed that path, but its
save/return took **50.39 seconds of normal-speed emulated time**. A permanent
hang in the user's emulator has not been reproduced. The measured delay
was long enough to appear stalled.

The old loader reloaded the complete 175-page game after every score write.
The score program runs with ROM mapped and can only overwrite the lower
part of game RAM. The revised loader restores `$4D00..$7FFF` with one native
`LOADM "RESTORE.BIN"`, then executes the game entry. Initial startup still
loads the complete program through the existing banked loader.

`RESTORE.BIN` contains exactly the first 13,056 bytes of `PROGRAM.DAT` in
one DECB block. This includes the lower game code/data, score-overlay
overlap, and mailbox area. The overlay's load/BSS bounds are already
validated below `$7F80`; the exchange packet at `$7F80` is copied to `$4C80`
before the restore. ROM-mapped score I/O does not overwrite upper game RAM.

## Timing

Measured from `orbital_saving` to the returned Game Over screen, at a CPU
rate of 14,318,180/16 Hz:

| Build / path | CPU cycles | Normal-speed emulated seconds |
|---|---:|---:|
| Previous PM3, ORBIT | 45,093,258 | 50.39 |
| Final PM3, ORBIT | 13,597,472 | 15.19 |
| Final PM4, ORBIT | 13,642,309 | 15.24 |
| Final PM3, TITLE | 13,477,997 | 15.06 |

PM3's measured save/return cost falls **69.85%**. This is elapsed emulated
time, including disk activity and BASIC, not host wall time with unlimited
emulator speed. Other emulators and disk timing settings may differ.

An intermediate prefix-only BASIC GET loop took about 24 seconds; it is
archived separately and is not the delivered implementation.

## Validation

The full gameplay regression now accepts `--opening` to test the complete
`ORBIT` opening → gameplay → initials → save → returned menu path. It also
handles resumed title music without assuming the soundtrack restarted.

Both exact final PM3/PM4 disks pass:

- Score write, returned menu and preserved saving screen through ROM I/O.
- Byte-exact preservation of `$8000..$FDFF` between overlay entry and the
  reloaded game entry; the debugger restores SAM mapping after inspection.
- Starting and stepping a new game after the prefix restore.
- Quit/reopen and restoration of the saved score through `ORBIT` again.
- Recovery from a deliberately damaged copy of the redundant record.

PM4 also passes warm reset. PM3 passes the direct `TITLE` path and a
write-protected-disk run, where the score remains in RAM and the program
returns instead of waiting indefinitely.

The game, score overlay, graphics and audio payloads are byte-identical to
the qualified dirty-region release. Only the BASIC loaders and the new
restore file change. The 30-byte dirty-region saving and paired gameplay
benchmarks therefore remain applicable. The game payloads remain 44,737
bytes for PM3 and 44,785 for PM4. No extra game RAM is reserved; the restore
file uses six additional disk granules within the existing disk capacity.

## Delivery and evidence

Final disks are in `build/orbit-release-savefix-20261224/`:
`orbitp3.dsk` and `orbitp4.dsk`, launched with `RUN "ORBIT"`. Earlier release
directories are preserved. `release.json` records final disk hashes and
the qualified gameplay payload hashes.

Regression evidence is in `verify-pmode3-orbit/`, `verify-pmode4-orbit/`,
`verify-pmode3-title/`, `verify-pmode3-restart/`, `verify-pmode4-restart/`
and `verify-pmode3-protected/` within the final release directory.
The previous timing is recorded in
`build/orbital-dirty-20261224/save-repro-dirty-pmode3-complete/summary.json`.

```sh
python3 tools/build_orbital_patrol.py --mode pmode3 --output build/new-save-pm3
python3 tools/test_orbital_patrol.py --build build/new-save-pm3 --opening --output build/new-save-test
```
