import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from api.main import app, get_db
from api.database import Base
from api import models

# Setup in-memory SQLite DB for testing
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_db.sqlite"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)

@pytest.fixture
def setup_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    
    # Insert mock data
    doc = models.Document(name="test_manual.pdf")
    db.add(doc)
    db.commit()
    
    version = models.DocumentVersion(document_id=doc.id, version_number=1)
    db.add(version)
    db.commit()
    
    node1 = models.SectionNode(
        version_id=version.id,
        logical_path="1. Intro",
        heading="1. Intro",
        level=1,
        content_text="Hello world",
        content_hash="abc"
    )
    db.add(node1)
    db.commit()
    
    yield db
    db.close()

def test_get_versions_not_found(setup_db):
    response = client.get("/documents/999/versions")
    assert response.status_code == 404
    assert response.json() == {"detail": "Document not found"}

def test_get_versions_success(setup_db):
    response = client.get("/documents/1/versions")
    assert response.status_code == 200
    assert len(response.json()) == 1

def test_search_not_found(setup_db):
    response = client.get("/search?version_id=999&q=test")
    assert response.status_code == 404

def test_search_success(setup_db):
    response = client.get("/search?version_id=1&q=Hello")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["heading"] == "1. Intro"

def test_create_selection_invalid_nodes(setup_db):
    response = client.post("/selections", json={"name": "Test", "node_ids": [999]})
    assert response.status_code == 400
    assert response.json() == {"detail": "Invalid node IDs"}

def test_get_node_not_found(setup_db):
    response = client.get("/nodes/999")
    assert response.status_code == 404

def test_get_node_diff_not_found(setup_db):
    response = client.get("/nodes/999/diff")
    assert response.status_code == 404
