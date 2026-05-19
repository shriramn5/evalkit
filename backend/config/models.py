from typing import Literal, Optional, Union

from pydantic import BaseModel, Field, model_validator


class BearerAuth(BaseModel):
    type: Literal["bearer"]
    token: str


class ApiKeyAuth(BaseModel):
    type: Literal["api_key"]
    header_name: str
    value: str


class BasicPlatformAuth(BaseModel):
    type: Literal["basic"]
    username: str
    password: str


class CookieAuth(BaseModel):
    type: Literal["cookie"]
    name: str
    value: str


PlatformAuth = Union[BearerAuth, ApiKeyAuth, BasicPlatformAuth, CookieAuth]


class OffsetPagination(BaseModel):
    type: Literal["offset"]
    offset_param: str = "offset"
    limit_param: str = "limit"
    page_size: int = 25
    total_count_path: Optional[str] = None


class PagePagination(BaseModel):
    type: Literal["page"]
    page_param: str = "page"
    page_size_param: str = "page_size"
    page_size: int = 25
    total_count_path: Optional[str] = None


class CursorPagination(BaseModel):
    type: Literal["cursor"]
    cursor_param: str = "cursor"
    next_cursor_path: str = "next_cursor"
    page_size_param: Optional[str] = None
    page_size: int = 25


class NextUrlPagination(BaseModel):
    type: Literal["next_url"]
    next_url_path: str
    page_size_param: Optional[str] = None
    page_size: int = 25


Pagination = Union[OffsetPagination, PagePagination, CursorPagination, NextUrlPagination]


class OutputTypeLiteral(BaseModel):
    literal: Literal["text", "image_2d", "model_3d"]


class OutputTypeInfer(BaseModel):
    infer_from: str
    mapping: dict[str, Literal["text", "image_2d", "model_3d"]]


OutputTypeMap = Union[str, OutputTypeLiteral, OutputTypeInfer]


class SchemaMap(BaseModel):
    """Message field mapping.

    From 002: only `message_id`, `user_input`, `agent_output` are required.
    Legacy 001 fields (id/session_id/user_id/agent_name/timestamp) are accepted
    as aliases (001: `id` → 002: `message_id`). Extra fields that appear
    useful at the row level should live in `PlatformConfig.columns` instead.
    """

    # 002 required fields
    message_id: Optional[str] = None
    user_input: str
    agent_output: str

    # 001 legacy — still honoured if present
    id: Optional[str] = None  # aliases message_id
    session_id: Optional[str] = None
    user_id: Optional[str] = None
    agent_name: Optional[str] = None
    timestamp: Optional[str] = None
    output_type: Optional[OutputTypeMap] = None
    attachments: Optional[str] = None
    metadata_passthrough: bool = True

    @model_validator(mode="after")
    def resolve_message_id_alias(self) -> "SchemaMap":
        if self.message_id is None and self.id is not None:
            self.message_id = self.id
        if self.message_id is None:
            raise ValueError(
                "schema_map.message_id is required (or legacy schema_map.id)"
            )
        return self


ColumnType = Literal["string", "enum", "number", "datetime", "json", "boolean"]
ColumnFilter = Literal["substring", "equality", "range", "daterange", "none"]


class ColumnConfig(BaseModel):
    id: str
    label: str
    path: str
    type: ColumnType = "string"
    filter: ColumnFilter = "substring"


class EnrichmentJoin(BaseModel):
    """Per-row secondary API join. 004 extends this with auth, fields, cache_ttl."""

    name: str
    endpoint: str
    # 002-era simple shape: {key_field, join_on}. 004-era richer shape: {auth, fields, cache_ttl, on_failure: warn|skip|hard_fail}.
    key_field: Optional[str] = None
    join_on: str = "message_id"
    auth: Literal["inherit", "none"] = "inherit"
    fields: dict[str, str] = Field(default_factory=dict)
    on_failure: Literal["warn", "skip", "hard_fail"] = "warn"
    cache_ttl: int = 3600


class RatingScale(BaseModel):
    min: int = 1
    max: int = 5
    positive_threshold: int = 4
    negative_threshold: int = 2


class FeedbackMapping(BaseModel):
    """Declares which fields encode user feedback. See specs/004 contracts/enrichment.md.

    Paths resolve against `row.declared` (post-enrichment merge), so they may
    reference enrichment-merged fields like "feedback.user_rating".
    """

    rating_field: Optional[str] = None
    rating_scale: Optional[RatingScale] = None
    comment_field: Optional[str] = None
    thumbs_field: Optional[str] = None

    @model_validator(mode="after")
    def at_least_one_signal(self) -> "FeedbackMapping":
        if not (self.rating_field or self.thumbs_field):
            raise ValueError(
                "feedback_mapping requires at least rating_field or thumbs_field"
            )
        if self.rating_field and self.rating_scale is None:
            # default scale 1..5
            self.rating_scale = RatingScale()
        return self


class PlatformEndpoints(BaseModel):
    messages: str
    session_by_id: Optional[str] = None
    attachments_allowlist: list[str] = Field(default_factory=list)


class CheckConfig(BaseModel):
    id: str
    type: str
    params: dict = Field(default_factory=dict)
    applies_to: Optional[list[str]] = None  # restrict to these agent_name values


class ToolCallFilterBy(BaseModel):
    field: str
    equals: str


class ToolCallConfig(BaseModel):
    """Extracts an ordered list of tool calls from each raw row."""

    path: str
    filter_by: Optional[ToolCallFilterBy] = None
    name_field: str = "name"
    input_field: Optional[str] = None
    output_field: Optional[str] = None
    status_field: Optional[str] = None
    started_at_field: Optional[str] = None
    ended_at_field: Optional[str] = None
    order: Literal["chronological", "explicit"] = "chronological"
    order_field: Optional[str] = None  # required when order=explicit

    @model_validator(mode="after")
    def check_order(self) -> "ToolCallConfig":
        if self.order == "explicit" and not self.order_field:
            raise ValueError("tool_calls.order_field is required when order='explicit'")
        return self


AgentTypeLiteral = Literal[
    "text",
    "rag",
    "multimodal_image",
    "multimodal_3d",
    "multimodal_audio",
    "tool_using",
]


class AgentTypeMapping(BaseModel):
    """Per-agent type declaration.

    `agent_name` is the value that appears on a row's `agent_name` field after
    schema mapping. Reviewers can override the type per-row in the eval card
    (the override is stored on the eval entry itself, not here).
    """

    agent_name: str
    type: AgentTypeLiteral
    notes: str = ""


class AgentTypesConfig(BaseModel):
    """Spec 005: declared agent types so judge prompts and pillar weighting
    can be tailored per agent without per-row reviewer toil."""

    default: AgentTypeLiteral = "text"
    mappings: list[AgentTypeMapping] = Field(default_factory=list)

    def lookup(self, agent_name: Optional[str]) -> AgentTypeLiteral:
        if not agent_name:
            return self.default
        for m in self.mappings:
            if m.agent_name == agent_name:
                return m.type
        return self.default


class PlatformConfig(BaseModel):
    name: str
    base_url: str
    auth: PlatformAuth = Field(discriminator="type")
    pagination: Pagination = Field(discriminator="type")
    endpoints: PlatformEndpoints
    schema_map: SchemaMap
    columns: list[ColumnConfig] = Field(default_factory=list)
    checks: list[CheckConfig] = Field(default_factory=list)
    tool_calls: Optional[ToolCallConfig] = None
    enrichment: list[EnrichmentJoin] = Field(default_factory=list)
    feedback_mapping: Optional[FeedbackMapping] = None
    agent_types: AgentTypesConfig = Field(default_factory=AgentTypesConfig)


class SqliteStorage(BaseModel):
    path: str = "/app/data/evalkit.db"


class PostgresStorage(BaseModel):
    dsn: str


class StorageConfig(BaseModel):
    provider: Literal["sqlite", "postgres"] = "sqlite"
    sqlite: SqliteStorage = Field(default_factory=SqliteStorage)
    postgres: Optional[PostgresStorage] = None

    @model_validator(mode="after")
    def check_provider(self) -> "StorageConfig":
        if self.provider == "postgres" and self.postgres is None:
            raise ValueError("storage.postgres must be set when storage.provider is 'postgres'")
        return self


class AzureAnthropicLLM(BaseModel):
    endpoint: str
    api_key: str
    model: str
    anthropic_version: str = "2023-06-01"
    timeout_seconds: int = 60


class OpenAILLM(BaseModel):
    api_key: str
    model: str = "gpt-4o-mini"
    timeout_seconds: int = 60


class OllamaLLM(BaseModel):
    endpoint: str = "http://localhost:11434"
    model: str = "llama3.1"
    timeout_seconds: int = 120


class LLMConfig(BaseModel):
    enabled: bool = False
    provider: Literal["azure_anthropic", "openai", "ollama"] = "openai"
    system_prompt: str = "You are reviewing an AI agent conversation."
    azure_anthropic: Optional[AzureAnthropicLLM] = None
    openai: Optional[OpenAILLM] = None
    ollama: Optional[OllamaLLM] = None

    @model_validator(mode="after")
    def check_provider_block(self) -> "LLMConfig":
        if not self.enabled:
            return self
        block = getattr(self, self.provider, None)
        if block is None:
            raise ValueError(
                f"llm.enabled=true but llm.{self.provider} configuration block is missing"
            )
        return self


class AuthUser(BaseModel):
    username: str
    password_hash: str


class AuthConfig(BaseModel):
    enabled: bool = True
    users: list[AuthUser] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_users(self) -> "AuthConfig":
        if self.enabled and not self.users:
            raise ValueError("auth.enabled=true requires at least one entry in auth.users")
        return self


class UIConfig(BaseModel):
    platform_display_name: Optional[str] = None


class DatasetExportConfig(BaseModel):
    """Optional JSONL sidecar export of dataset entries.

    When enabled, every successful POST /api/datasets/entries also appends
    one JSON line to `<directory>/<dataset_name>.jsonl` for each dataset_name
    the entry was added to. SQLite remains the source of truth — these files
    are convenience artifacts for git/Studio handoff.
    """

    enabled: bool = True
    directory: str = "/app/data/datasets"


class Config(BaseModel):
    platform: PlatformConfig
    storage: StorageConfig = Field(default_factory=StorageConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    auth: AuthConfig = Field(default_factory=lambda: AuthConfig(enabled=True, users=[]))
    ui: UIConfig = Field(default_factory=UIConfig)
    dataset_export: DatasetExportConfig = Field(default_factory=DatasetExportConfig)
