"""CloudConvert provider implementation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx

from pdf_remote_converter.exceptions import (
    AuthenticationError,
    ConversionError,
    ProviderUnavailableError,
    QuotaExceededError,
    RateLimitError,
)
from pdf_remote_converter.http import cache_bypass, create_cached_client, is_from_cache
from pdf_remote_converter.providers.base import AbstractProvider
from pdf_remote_converter.providers.models import ConversionResult, QuotaInfo, QuotaSource


class CloudConvertProvider(AbstractProvider):
    """CloudConvert API implementation."""

    BASE_URL = "https://api.cloudconvert.com"
    SYNC_URL = "https://sync.api.cloudconvert.com"
    monthly_quota = 300
    quota_detail = "Free tier: 10 conversion credits per day, reset daily (about 300 per month)."

    def __init__(self, api_key: str, http_client: httpx.Client | None = None, *, poll_timeout: int = 120) -> None:
        """Initialize CloudConvert provider with API key and HTTP client."""
        self.api_key = api_key
        self.http_client = http_client or create_cached_client()
        self.supported_formats = {"doc", "docx", "xls", "xlsx", "ppt", "pptx"}
        self.quota_remaining = self.monthly_quota
        self.name = "cloudconvert"
        self.poll_timeout = poll_timeout

    def is_healthy(self) -> bool:
        """Return True when the provider is available and configured."""
        return bool(self.api_key) and self.quota_remaining > 0

    def get_quota(self) -> QuotaInfo:
        """Return the remaining conversion credits reported by CloudConvert.

        CloudConvert has no dedicated quota endpoint: the current user's credit
        balance is part of the ``GET /v2/users/me`` response, where ``data.credits``
        is documented as the remaining conversion credits.
        """
        response = self._request_raw("GET", f"{self.BASE_URL}/v2/users/me", extensions=cache_bypass())
        user = self._extract_data(response)
        credits = user.get("credits")
        if not isinstance(credits, int):
            msg = "CloudConvert user response did not contain a credits count."
            raise ConversionError(msg)

        self.quota_remaining = credits
        return QuotaInfo(
            provider=self.name,
            limit=None,
            remaining=credits,
            unit="credits",
            source=QuotaSource.REMOTE,
            detail="Remaining conversion credits.",
        )

    def _perform_convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        """Convert the input Office document to PDF using CloudConvert."""
        job_payload = {
            "tasks": {
                "import-my-file": {"operation": "import/upload"},
                "convert-my-file": {
                    "operation": "convert",
                    "input": "import-my-file",
                    "output_format": "pdf",
                },
                "export-my-file": {
                    "operation": "export/url",
                    "input": "convert-my-file",
                },
            }
        }

        create_response = self._request_json(
            "POST",
            f"{self.BASE_URL}/v2/jobs",
            json=job_payload,
        )
        create_data = self._extract_data(create_response)
        job_id = create_data.get("id")
        if not job_id:
            raise ConversionError("CloudConvert job creation did not return a job id.")

        tasks = self._normalize_tasks(create_data.get("tasks"))
        import_task = self._find_task(tasks, "import/upload")
        if not import_task:
            raise ConversionError("CloudConvert import task not found in job response.")

        upload_form = (import_task.get("result") or {}).get("form")
        if not upload_form or "url" not in upload_form:
            raise ConversionError("CloudConvert upload form missing from response.")

        self._upload_file(upload_form, input_path)

        export_task = self._wait_for_job(job_id)
        download_url = self._extract_download_url(export_task)
        # Download directly using httpx without auth headers (presigned URL contains its own auth)
        download_response = self.http_client.get(download_url)
        download_response.raise_for_status()
        output_path.write_bytes(download_response.content)

        from_cache = is_from_cache(create_response)
        return ConversionResult(
            output_path=output_path,
            provider=self.name,
            from_cache=from_cache,
            credits_used=1,
        )

    def _headers(self) -> dict[str, str]:
        """Return default headers for CloudConvert requests."""
        return {"Authorization": f"Bearer {self.api_key}"}

    def _request_json(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        """Send a JSON request and return the response."""
        response = self._request_raw(method, url, **kwargs)
        return response

    def _request_raw(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        """Send a request and return the raw response."""
        headers = kwargs.pop("headers", {})
        merged_headers = {**self._headers(), **headers}
        response = self.http_client.request(method, url, headers=merged_headers, **kwargs)
        self._raise_for_status(response)
        return response

    def _raise_for_status(self, response: httpx.Response) -> None:
        """Raise provider-specific errors for failed responses."""
        status_code = response.status_code
        if status_code < 400:
            return

        if status_code == 401:
            raise AuthenticationError("CloudConvert authentication failed.")
        if status_code == 402:
            raise QuotaExceededError("CloudConvert quota exceeded.")
        if status_code == 429:
            raise RateLimitError("CloudConvert rate limit exceeded.")
        if status_code == 503:
            raise ProviderUnavailableError("CloudConvert service unavailable.")

        message = self._error_message(response)
        if "quota" in message.lower() or "credit" in message.lower():
            raise QuotaExceededError(message)
        raise ConversionError(message)

    def _upload_file(self, upload_form: dict[str, Any], input_path: Path) -> None:
        """Upload the input file to the CloudConvert import task.

        The upload URL is a pre-signed object storage endpoint. No Authorization
        header must be sent — doing so would leak the API key to the external
        storage system.
        """
        url = upload_form.get("url")
        if not url:
            raise ConversionError("CloudConvert upload URL missing from form.")
        parameters = upload_form.get("parameters") or {}
        file_payload = {"file": (input_path.name, input_path.read_bytes())}
        # Intentionally use http_client directly (no auth header) — the
        # upload endpoint is pre-signed and rejects Authorization headers.
        response = self.http_client.request("POST", url, data=parameters, files=file_payload)
        if response.status_code >= 400:
            raise ConversionError("CloudConvert upload failed.")

    def _wait_for_job(self, job_id: str) -> dict[str, Any]:
        """Wait for the job to complete using the CloudConvert sync endpoint.

        The sync endpoint long-polls and blocks until the job finishes,
        eliminating the need for a busy-loop with sleep intervals.
        """
        sync_url = f"{self.SYNC_URL}/v2/jobs/{job_id}"
        response = self._request_raw("GET", sync_url, timeout=self.poll_timeout)
        job_data = self._extract_data(response)
        status = job_data.get("status")
        tasks = self._normalize_tasks(job_data.get("tasks"))
        if status == "finished":
            export_task = self._find_task(tasks, "export/url")
            if not export_task:
                raise ConversionError("CloudConvert export task missing in job result.")
            return export_task
        if status in {"error", "failed"}:
            raise ConversionError("CloudConvert job failed during processing.")
        raise ConversionError(f"CloudConvert job ended with unexpected status: {status}.")

    @staticmethod
    def _error_message(response: httpx.Response) -> str:
        """Extract an error message from the response."""
        try:
            payload = response.json()
        except ValueError:
            return f"CloudConvert request failed with status {response.status_code}."
        message = payload.get("message") or payload.get("error")
        if message:
            return str(message)
        return f"CloudConvert request failed with status {response.status_code}."

    @staticmethod
    def _extract_data(response: httpx.Response) -> dict[str, Any]:
        """Return the data payload from a CloudConvert response."""
        try:
            payload = response.json()
        except ValueError as exc:
            raise ConversionError("CloudConvert response was not valid JSON.") from exc
        data = payload.get("data")
        if not isinstance(data, dict):
            raise ConversionError("CloudConvert response missing data payload.")
        return data

    @staticmethod
    def _normalize_tasks(tasks: Any) -> list[dict[str, Any]]:
        """Normalize tasks into a list of task dictionaries."""
        if isinstance(tasks, list):
            return [task for task in tasks if isinstance(task, dict)]
        if isinstance(tasks, dict):
            return [task for task in tasks.values() if isinstance(task, dict)]
        return []

    @staticmethod
    def _find_task(tasks: list[dict[str, Any]], operation: str) -> dict[str, Any] | None:
        """Find a task by its operation type."""
        for task in tasks:
            if task.get("operation") == operation:
                return task
        return None

    @staticmethod
    def _extract_download_url(export_task: dict[str, Any]) -> str:
        """Extract the download URL from the export task result."""
        result = export_task.get("result") or {}
        files = result.get("files") or []
        if not files:
            raise ConversionError("CloudConvert export result missing files.")
        first_file = files[0]
        url = first_file.get("url") if isinstance(first_file, dict) else None
        if not url:
            raise ConversionError("CloudConvert export file URL missing.")
        return str(url)
