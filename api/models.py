from sqlalchemy import Column, Integer, String, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship, backref
from .database import Base

class Document(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    versions = relationship("DocumentVersion", back_populates="document")

class DocumentVersion(Base):
    __tablename__ = "document_versions"
    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"))
    version_number = Column(Integer)
    
    document = relationship("Document", back_populates="versions")
    nodes = relationship("SectionNode", back_populates="version")

class SectionNode(Base):
    __tablename__ = "section_nodes"
    id = Column(Integer, primary_key=True, index=True)
    version_id = Column(Integer, ForeignKey("document_versions.id"))
    parent_id = Column(Integer, ForeignKey("section_nodes.id"), nullable=True)
    
    logical_path = Column(String, index=True) # e.g., "1. Device Overview/1.1 Intended Use"
    heading = Column(String)
    level = Column(Integer)
    content_text = Column(Text)
    content_hash = Column(String)
    
    version = relationship("DocumentVersion", back_populates="nodes")
    children = relationship("SectionNode", backref=backref("parent", remote_side=[id]))

class Selection(Base):
    __tablename__ = "selections"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    version_id = Column(Integer, ForeignKey("document_versions.id"))
    node_ids = Column(JSON) # List of integer node IDs

    version = relationship("DocumentVersion")
