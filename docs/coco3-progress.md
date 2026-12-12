# Historical CoCo 3 checkpoint: 412a2fd

This records the work-in-progress state at commit `412a2fd`; see [current support](support.md) for subsequent fixes and verification. It is separate from the verified Level 1 baseline in
commit `c3c1e24`. New profile availability means the adapter can attempt it;
it does not mean the complete execution suite has passed.

- A pinned NitrOS-9 Level 2 disk builds for the original 6809 on a 512 KiB
  CoCo 3. A real Rust argument function runs, returns the expected result,
  exits successfully, and produces the completion marker.
- Tandy OS-9 Level II 02.00.01 and the archived unreleased windowing
  distribution also execute the argument probe. The latter is labelled
  “Level 3” by the archive; this does not establish a Level III kernel ABI.
- Level 2 location snapshots allow virtual data address zero and record
  the eight physical MMU task-one mappings. A permanent unit regression
  checks that unchanged virtual addresses can have different physical
  mappings. The relocation probe currently moves code but not the child
  data block, and correctly reports RUNNER_ERROR rather than passing.
- The 03.00.02 beta image has a DMK header despite its `.dsk` filename.
  Current startup attempts fail with BASIC I/O ERROR; selecting the proper
  image format remains pending. Its CC3Go startup path also needs the
  recorded `/H0/Cmds` to `/DD/Cmds` configuration change for floppy use.
- The archived NitrOS-9 Level III disk is an upgrade kit requiring a
  compatible v1.22 base. The pinned modern source tree explicitly has no
  supported Level 3 boot recipe. No Level III runtime support is claimed.
- CoCo 3 firmware and archived media are downloaded into ignored local
  directories, with source URLs and checksums in the lock file. No ROMs or
  operating-system images are committed.

At this checkpoint, all 18 pipeline unit tests pass. Full later-level
execution suites remain pending. Bring-up evidence is retained under
`build/coco3-debug` and the profile-specific `build/results` directories.
