# Next std increment

Authorized order: reduce decimal parsing footprint; expand correctness stress;
then consolidate/commit, repair static-stack, prepare physical-hardware validation,
add optional HDB-DOS, and port the std platform layer to OS-9/NitrOS-9.

Baseline: 40 shared std cases pass on the host and XRoar at application O0 and O2
with the compact dependency profile. The f64 parser occupies 54,645 of 55,040
application-region bytes. Preserve these cases, their input and their oracles.

| Work | Status |
|---|---|
| Smaller, correctly rounded decimal parser | Verified: saves 16,480 bytes; exact upstream fallback |
| Heap/filesystem stress, faults and deterministic differential cases | Verified: 45 cases at O0/O2, 192 generated decimal vectors, 115 unit tests |
| Reproducible qualification and commit | Committed as `932cc9d` |
| Remove static-stack O0 workaround | Verified: all 45 cases O0/O2, raw-O0 reproduction and Cargo dev |
| CoCo physical execution | Probe/media protocol verified on host and XRoar; CoCo 1/2 mini-IDE physical run pending |
| Optional HDB-DOS storage profile | Verified on XRoar IDE: 46 cases O0/O2, including units 0/1/3; 121 unit tests |
| OS-9/NitrOS-9 std platform and execution qualification | Pending |

Results are recorded only after execution against explicit expected outcomes.
Excluded process/environment, time, synchronization, unwinding, threads and
networking services remain excluded.
