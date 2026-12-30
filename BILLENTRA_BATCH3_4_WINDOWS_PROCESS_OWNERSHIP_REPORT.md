# Batch 3.4 Windows Process Ownership Report

**Final status: PASS (diagnostic evidence obtained).** No process, database, schema, or application file was changed.

## Repository baseline

- Branch: `phase2-design-production`
- HEAD: `fa15a2434c66e06d0ce858ef89fb39a211cdc637`
- `git status --short` count: 2,016 entries at this batch's baseline. All existing modifications and untracked files were preserved.

## Native handle-owner evidence

Windows Restart Manager was used in read-only diagnostic mode for the exact absolute path:

```text
C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\db.sqlite3
```

Results:

| Evidence field | Result |
| --- | --- |
| API operations | `RmStartSession=0`, `RmRegisterResources=0`, `RmGetList(second)=0`, `RmEndSession=0` |
| Lock-owning PID | **17616** |
| Process name reported by Restart Manager | `Python` |
| Application type | `RmConsole` |
| Session | 5 |
| Restartable | `False` |
| Handle/path evidence | Restart Manager returned PID 17616 as an affected application after registering the exact project `db.sqlite3` path. |

This is direct operating-system handle-owner evidence, not an inference from a loaded module.

## Process metadata and association

| PID | Executable | Start time | Project association | Parent / command line |
| --- | --- | --- | --- | --- |
| 17616 | `C:\Users\hp\AppData\Local\Programs\Python\Python311\python.exe` | 2026-11-30 17:36:24 | Direct holder of the project's exact `db.sqlite3` path | Unavailable: `Get-CimInstance Win32_Process -Filter "ProcessId=17616"` returned `HRESULT 0x80041003 Access denied`. |
| 14944 | `...\jaistechkhatabookSystem\.venv\Scripts\python.exe` | 2026-11-30 17:36:24 | Project-local executable, but **not** returned as an owner of `db.sqlite3` by Restart Manager | Unavailable for the same Windows access restriction. |

PID 17616 has `_sqlite3.pyd` and `sqlite3.dll` loaded. It has no observed TCP connection/listener. VS Code processes were enumerated, but Restart Manager did not identify any Code process as holding `db.sqlite3`.

## Activity observation

A 20-second non-invasive sample for PID 17616 was:

| Metric | Before | After |
| --- | ---: | ---: |
| CPU seconds | 105.1875 | 105.1875 |
| Handle count | 1,415 | 1,415 |
| Private memory | 644,694,016 | 644,694,016 |

The owner is currently **idle by this sample**, but its purpose (migration, test bootstrap, IDE child process, or another Python task) is unresolved because Windows denied command-line and parent-process inspection.

## Classification

**OWNED BUT IDLE**. Ownership of the exact database handle is confirmed as PID 17616; the safety of closing it cannot be determined and it was not closed.
