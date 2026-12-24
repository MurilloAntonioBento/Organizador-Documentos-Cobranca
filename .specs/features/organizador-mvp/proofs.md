# organizador-mvp proofs

**HEAD**: fa2994a
**Tree**: clean
**Shell**: C:/Program Files/Git\bin\bash.exe -o pipefail
**Result**: 12 pass, 28 fail

| Check | Proof | Result |
| --- | --- | --- |
| C1 | `walk` | pass (Walked) |
| ING-01 | `(none)` | **no test names it** - name a test after the requirement |
| ING-02 | `(none)` | **no test names it** - name a test after the requirement |
| ING-03 | `(none)` | **no test names it** - name a test after the requirement |
| ING-04 | `(none)` | **no test names it** - name a test after the requirement |
| ING-05 | `(none)` | **no test names it** - name a test after the requirement |
| ING-06 | `(none)` | **no test names it** - name a test after the requirement |
| PROC-01 | `(none)` | **no test names it** - name a test after the requirement |
| PROC-02 | `(none)` | **no test names it** - name a test after the requirement |
| PROC-03 | `(none)` | **no test names it** - name a test after the requirement |
| PROC-04 | `(none)` | **no test names it** - name a test after the requirement |
| PROC-05 | `(none)` | **no test names it** - name a test after the requirement |
| PROC-06 | `(none)` | **no test names it** - name a test after the requirement |
| PROC-07 | `(none)` | **no test names it** - name a test after the requirement |
| PROC-08 | `(none)` | **no test names it** - name a test after the requirement |
| CHK-01 | `(none)` | **no test names it** - name a test after the requirement |
| CHK-02 | `(none)` | **no test names it** - name a test after the requirement |
| CHK-03 | `(none)` | **no test names it** - name a test after the requirement |
| CHK-04 | `(none)` | **no test names it** - name a test after the requirement |
| AUD-01 | `run frontend` | pass |
| AUD-02 | `(none)` | **no test names it** - name a test after the requirement |
| AUD-03 | `(none)` | **no test names it** - name a test after the requirement |
| AUD-04 | `run frontend` | pass |
| EXP-01 | `(none)` | **no test names it** - name a test after the requirement |
| EXP-02 | `(none)` | **no test names it** - name a test after the requirement |
| EXP-03 | `(none)` | **no test names it** - name a test after the requirement |
| WA-01 | `(none)` | **no test names it** - name a test after the requirement |
| WA-02 | `run frontend` | pass |
| WA-03 | `run frontend` | pass |
| UI-01 | `run frontend` | pass |
| UI-02 | `run frontend` | pass |
| UI-03 | `run frontend` | pass |
| UI-04 | `run frontend` | pass |
| SEC-01 | `(none)` | **no test names it** - name a test after the requirement |
| LIFE-01 | `(none)` | **no test names it** - name a test after the requirement |
| Run backend | `backend/.venv/Scripts/pytest.exe -v backend/tests` | **fail** - exit 3 |
| Build | `backend/.venv/Scripts/pytest.exe -v backend/tests` | **fail** - INTERNALERROR> Traceback (most recent call last): |
| Build | `npm --prefix frontend run build` | pass |
| Build | `npm --prefix frontend run typecheck` | pass |
| Build | `npm --prefix frontend test -- --run` | pass |

## Output

`Run backend` - exit 3

```
INTERNALERROR>     )
INTERNALERROR>     ^
INTERNALERROR>   File "C:\Dev\Projetos\Projetos\Organizador-Documentos-e-Cobranca\backend\.venv\Lib\site-packages\pluggy\_manager.py", line 183, in _hookexec
INTERNALERROR>     return self._inner_hookexec(hook_name, methods, kwargs, firstresult)
INTERNALERROR>            ~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
INTERNALERROR>   File "C:\Dev\Projetos\Projetos\Organizador-Documentos-e-Cobranca\backend\.venv\Lib\site-packages\pluggy\_execution.py", line 195, in _multicall
INTERNALERROR>     raise exception
INTERNALERROR>   File "C:\Dev\Projetos\Projetos\Organizador-Documentos-e-Cobranca\backend\.venv\Lib\site-packages\pluggy\_execution.py", line 147, in _multicall
INTERNALERROR>     res = hook_impl.function(*args)
INTERNALERROR>   File "C:\Dev\Projetos\Projetos\Organizador-Documentos-e-Cobranca\backend\tests\conftest.py", line 15, in pytest_itemcollected
INTERNALERROR>     nodeid = item._nodeid
INTERNALERROR>              ^^^^^^^^^^^^
INTERNALERROR> AttributeError: 'Function' object has no attribute '_nodeid'. Did you mean: 'nodeid'?

============================ no tests ran in 0.26s ============================
```

`Run frontend` - exit 0

```

 ✓ src/__tests__/whatsapp.test.tsx > WhatsAppCard > WA-02 copies selected message and shows Copiado feedback
 ✓ src/__tests__/whatsapp.test.tsx > WhatsAppCard > WA-03 builds encoded wa.me link with and without phone
 ✓ src/__tests__/upload.test.tsx > App 2-screen flow > UI-01 UI-02 UI-03 shows LGPD notice, disables submit without files, transitions to dashboard and resets 301ms
 ✓ src/__tests__/upload.test.tsx > App 2-screen flow > UI-04 preserves selected files and displays error alert on failed upload
 ✓ src/__tests__/audit.test.tsx > AuditTable > AUD-01 highlights low confidence badge in yellow and submits inline edit 747ms
 ✓ src/__tests__/audit.test.tsx > AuditTable > AUD-04 renders error reason and triggers retry only for retryable error

 Test Files  3 passed (3)
      Tests  6 passed (6)
   Start at  15:46:33
   Duration  2.33s (transform 199ms, setup 383ms, collect 987ms, tests 1.47s, environment 2.11s, prepare 353ms)

npm notice run organizador-documentos-frontend@0.1.0 test
npm notice run vitest --run --reporter=verbose
```
