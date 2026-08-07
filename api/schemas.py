from pydantic import BaseModel, ConfigDict, Field
from typing import List, Optional, Any

class SectionNodeBase(BaseModel):
    logical_path: str
    heading: str
    level: int
    content_text: str
    content_hash: str

class SectionNodeCreate(SectionNodeBase):
    parent_id: Optional[int] = None

class SectionNodeResponse(SectionNodeBase):
    id: int
    version_id: int
    parent_id: Optional[int]
    
    model_config = ConfigDict(from_attributes=True)

class SectionNodeTreeResponse(SectionNodeResponse):
    children: List['SectionNodeTreeResponse'] = Field(default_factory=list)
    
    model_config = ConfigDict(from_attributes=True)

class SelectionCreate(BaseModel):
    name: str
    node_ids: List[int]

class SelectionResponse(BaseModel):
    id: int
    name: str
    version_id: int
    node_ids: List[int]

    model_config = ConfigDict(from_attributes=True)

class DiffResponse(BaseModel):
    stale: bool
    changes: str

class TestCaseGenerateRequest(BaseModel):
    selection_id: int

class TestCaseResponse(BaseModel):
    test_cases: str
    stale: bool
