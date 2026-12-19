from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

NavGroup = Literal["workspace", "data", "agentic"]
ImplementationStatus = Literal["implemented", "planned"]


class ModuleDefinition(BaseModel):
    id: str
    display_name: str
    description: str
    navigation_group: NavGroup
    route: str
    icon: str
    implementation_status: ImplementationStatus
    required_capabilities: list[str] = Field(default_factory=list)
    configurable: bool = True
    always_available: bool = False
    mandatory: bool = False


class ModuleCatalogResponse(BaseModel):
    modules: list[ModuleDefinition]


class WorkspaceModuleState(BaseModel):
    id: str
    display_name: str
    description: str
    navigation_group: NavGroup
    route: str
    icon: str
    implementation_status: ImplementationStatus
    enabled: bool
    configurable: bool
    always_available: bool
    mandatory: bool = False
    availability: Literal["enabled", "disabled", "planned", "unavailable"]
    availability_reason: Optional[str] = None
