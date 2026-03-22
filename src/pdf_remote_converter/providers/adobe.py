"""Adobe PDF Services provider implementation."""

from __future__ import annotations

from pathlib import Path

from adobe.pdfservices.operation.auth.service_principal_credentials import (
    ServicePrincipalCredentials,
)
from adobe.pdfservices.operation.exception.exceptions import (
    SdkException,
    ServiceApiException,
    ServiceUsageException,
)
from adobe.pdfservices.operation.io.stream_asset import StreamAsset
from adobe.pdfservices.operation.pdf_services import PDFServices
from adobe.pdfservices.operation.pdf_services_media_type import PDFServicesMediaType
from adobe.pdfservices.operation.pdfjobs.jobs.create_pdf_job import CreatePDFJob
from adobe.pdfservices.operation.pdfjobs.result.create_pdf_result import (
    CreatePDFResult as CreatePDFJobResult,
)
from hishel.httpx import SyncCacheClient

from pdf_remote_converter.exceptions import (
    AuthenticationError,
    ConversionError,
    InvalidFormatError,
    QuotaExceededError,
)
from pdf_remote_converter.http import create_cached_client
from pdf_remote_converter.providers.base import AbstractProvider
from pdf_remote_converter.providers.models import ConversionResult


class AdobeProvider(AbstractProvider):
    """Adobe PDF Services API implementation."""

    BASE_URL = "https://pdf-services.adobe.io"

    def __init__(
        self,
        client_id: str,
        client_secret: str,
        http_client: SyncCacheClient | None = None,
    ) -> None:
        """Initialize Adobe provider with credentials and HTTP client."""
        self.client_id = client_id
        self.client_secret = client_secret
        self.http_client = http_client or create_cached_client()
        self.supported_formats = {"doc", "docx", "xls", "xlsx", "ppt", "pptx"}
        self.monthly_quota = 500
        self.quota_remaining = self.monthly_quota
        self.name = "adobe"

    def is_healthy(self) -> bool:
        """Return True when the provider is available and configured."""
        return bool(self.client_id and self.client_secret) and self.quota_remaining > 0

    def convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        """Convert the input Office document to PDF using Adobe PDF Services."""
        input_format = input_path.suffix.lstrip(".").lower()
        if input_format not in self.supported_formats:
            raise InvalidFormatError(f"Format '{input_format}' is not supported by Adobe.")

        try:
            credentials = ServicePrincipalCredentials(client_id=self.client_id, client_secret=self.client_secret)
            pdf_services = PDFServices(credentials=credentials)
            media_type = self._media_type_for_format(input_format)
            input_stream = StreamAsset(input_path.read_bytes(), mime_type=media_type.value)
            input_asset = pdf_services.upload(input_stream=input_stream)

            job = CreatePDFJob(input_asset=input_asset)
            polling_url = pdf_services.submit(job)
            result = pdf_services.get_job_result(polling_url, CreatePDFJobResult)
            stream_asset = result.resource.stream_asset
            output_path.write_bytes(stream_asset.read())
        except ServiceUsageException as exc:
            raise QuotaExceededError("Adobe quota exceeded.") from exc
        except ServiceApiException as exc:
            raise AuthenticationError("Adobe authentication failed.") from exc
        except SdkException as exc:
            raise ConversionError("Adobe SDK failed during conversion.") from exc
        except OSError as exc:
            raise ConversionError("Adobe conversion failed due to file access error.") from exc

        return ConversionResult(
            output_path=output_path,
            provider=self.name,
            from_cache=False,
            credits_used=1,
        )

    @staticmethod
    def _media_type_for_format(input_format: str) -> PDFServicesMediaType:
        """Return the Adobe media type for the given input format."""
        mapping: dict[str, PDFServicesMediaType] = {
            "doc": PDFServicesMediaType.DOC,
            "docx": PDFServicesMediaType.DOCX,
            "xls": PDFServicesMediaType.XLS,
            "xlsx": PDFServicesMediaType.XLSX,
            "ppt": PDFServicesMediaType.PPT,
            "pptx": PDFServicesMediaType.PPTX,
        }
        try:
            return mapping[input_format]
        except KeyError as exc:
            raise InvalidFormatError(f"Format '{input_format}' is not supported by Adobe.") from exc
