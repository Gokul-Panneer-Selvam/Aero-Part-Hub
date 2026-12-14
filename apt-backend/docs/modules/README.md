# Module notes: how every module is built (14 Dec 2026)

The `M01..M13` notes describe requirements coverage per module. These rules apply to all of them and replace anything older in those notes.

- **Layers.** `modules/<m>/<m>_router.py` (HTTP only) -> `<m>_service.py` (rules) -> `<m>_repo.py` (the only place that talks to the database). Files are named `<module>_<role>.py`; `tests/test_architecture.py` enforces the layering by reading the code.
- **Responses.** Every answer is the envelope `{success, message, data, meta{timestamp, requestId, pagination?}, error}`. Each route declares a response DTO (`<m>_dto.py`) and the answer is checked against it. Examples in the module notes show only the inner `data`.
- **Errors.** Raised as small classes in `<m>_exceptions.py` (fixed UPPER_SNAKE `code`, default message, HTTP status from the base class). Database unique violations map to their own error through `CONSTRAINT_ERRORS`. Details, warning codes and shipping reasons are UPPER_SNAKE too. The traceback goes to the log with the request id; the client sees only code, message and details.
- **Auth.** 15-minute JWT access token plus a rotating refresh token; browsers are checked against `CORS_ORIGINS`; there is no API key or CSRF token.
- **Logging.** JSON lines in every environment with the request id (jobs get a run id).
- **Files.** Downloads answer with a signed link; uploads and images live in object storage (R2) behind a CDN.
- **Contract.** `docs/api/openapi.generated.json` is exact; `docs/api/implementation-status.md` lists where the design docs differ.

## Notes by module

[M01/M02 catalogue](M01-M02.md) · [M03 users](M03.md) · [M04 cart and checkout](M04.md) · [M05 orders](M05.md) · [M06 payments](M06.md) · [M07 shipping](M07.md) · [M08 support](M08.md) · [M09 analytics](M09.md) · [M10 notifications](M10.md) · [M11 B2B](M11.md) · [M12 compliance](M12.md) · [M13 mobile](M13.md)

Added after these notes were written: product reviews with photos or video, category descriptions and multi-product bulk quotes. See [`../REMAINING-WORK.md`](../REMAINING-WORK.md) for what is still open.
