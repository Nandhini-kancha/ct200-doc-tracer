import pytest
from pdf_parser.models import Section, ContentItem
from api.main import build_logical_path, save_section_recursive
from api.database import SessionLocal, engine
from api import models

@pytest.fixture(scope="module")
def db_session():
    models.Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    yield db
    db.close()
    models.Base.metadata.drop_all(bind=engine)

def test_duplicate_headings_logical_path(db_session):
    # Simulate doc with duplicate headings
    doc = models.Document(name="test_dup.pdf")
    db_session.add(doc)
    db_session.commit()
    
    version = models.DocumentVersion(document_id=doc.id, version_number=1)
    db_session.add(version)
    db_session.commit()
    
    section1 = Section(level=1, heading="Introduction", page=1, content=[])
    section2 = Section(level=1, heading="Introduction", page=2, content=[])
    
    path_counts = {}
    save_section_recursive(db_session, section1, version.id, path_counts=path_counts)
    save_section_recursive(db_session, section2, version.id, path_counts=path_counts)
    
    nodes = db_session.query(models.SectionNode).filter(models.SectionNode.version_id == version.id).all()
    assert len(nodes) == 2
    paths = [n.logical_path for n in nodes]
    assert "Introduction" in paths
    assert "Introduction (1)" in paths

def test_content_hash_consistency():
    sec = Section(level=1, heading="Test", page=1, content=[
        ContentItem("paragraph", "Hello World"),
        ContentItem("list", ["Item 1", "Item 2"])
    ])
    hash1 = sec.content_hash
    hash2 = sec.content_hash
    assert hash1 == hash2
    
    sec.content.append(ContentItem("paragraph", "More text"))
    hash3 = sec.content_hash
    assert hash1 != hash3

def test_table_hash():
    sec = Section(level=1, heading="Data", page=1, content=[
        ContentItem("table", [["A", "B"], ["1", "2"]])
    ])
    # Ensure it doesn't crash and generates a hash
    h = sec.content_hash
    assert isinstance(h, str)
    assert len(h) == 64 # SHA256 length
