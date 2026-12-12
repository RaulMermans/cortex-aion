from __future__ import annotations

from app.workspaces.errors import WorkspaceError


class DatasetError(WorkspaceError):
    code = "dataset_error"


class DatasetNotFound(DatasetError):
    status_code = 404
    code = "dataset_not_found"


class SourceNotFound(DatasetError):
    status_code = 404
    code = "source_not_found"


class VersionNotFound(DatasetError):
    status_code = 404
    code = "version_not_found"


class DuplicateDatasetSlugError(DatasetError):
    status_code = 409
    code = "duplicate_dataset_slug"


class ArchivedDatasetError(DatasetError):
    status_code = 409
    code = "dataset_archived"


class InvalidDatasetError(DatasetError):
    status_code = 422
    code = "invalid_dataset"


class UnsupportedFormatError(DatasetError):
    status_code = 422
    code = "unsupported_format"


class UploadLimitError(DatasetError):
    status_code = 413
    code = "upload_limit"


class MalformedDatasetError(DatasetError):
    status_code = 422
    code = "malformed_dataset"


class MissingLocalDataError(DatasetError):
    status_code = 409
    code = "missing_local_data"


class ProviderUnavailableError(DatasetError):
    status_code = 409
    code = "provider_unavailable"


class InvalidFilterError(DatasetError):
    status_code = 422
    code = "invalid_filter"


class InvalidContractError(DatasetError):
    status_code = 422
    code = "invalid_contract"


class StorageError(DatasetError):
    status_code = 500
    code = "storage_failure"


class PolicyAcknowledgementError(DatasetError):
    status_code = 422
    code = "policy_acknowledgement_required"
