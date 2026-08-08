import json
from fastapi import FastAPI, UploadFile, File, HTTPException, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from sqlalchemy import or_

from . import models, schemas, database
from .database import engine, get_db, nosql_db, test_cases_table
from pdf_parser.pipeline import PDFParsingPipeline

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="CT-200 Technical Document API")

@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/docs")

def build_logical_path(section, parent_path=""):
    path = f"{parent_path}/{section.heading}" if parent_path else section.heading
    return path

def save_section_recursive(db: Session, section, version_id: int, parent_id: int = None, parent_path: str = "", path_counts=None):
    if path_counts is None:
        path_counts = {}
        
    base_path = build_logical_path(section, parent_path)
    # Handle duplicate headings by appending a suffix
    count = path_counts.get(base_path, 0)
    path_counts[base_path] = count + 1
    logical_path = base_path if count == 0 else f"{base_path} ({count})"

    node = models.SectionNode(
        version_id=version_id,
        parent_id=parent_id,
        logical_path=logical_path,
        heading=section.heading,
        level=section.level,
        content_text=section.content_text,
        content_hash=section.content_hash
    )
    db.add(node)
    db.commit()
    db.refresh(node)
    
    for sub in section.subsections:
        save_section_recursive(db, sub, version_id, node.id, logical_path, path_counts)

@app.post("/ingest")
def ingest_pdf(file: UploadFile = File(...), db: Session = Depends(get_db)):
    # Save uploaded file
    file_path = f"./input/{file.filename}"
    with open(file_path, "wb") as f:
        f.write(file.file.read())
        
    pipeline = PDFParsingPipeline(use_ocr=False)
    try:
        parsed_doc = pipeline.parse(file_path)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
        
    # Check if doc exists
    doc = db.query(models.Document).filter(models.Document.name == file.filename).first()
    if not doc:
        doc = models.Document(name=file.filename)
        db.add(doc)
        db.commit()
        db.refresh(doc)
        
    # Get max version
    last_v = db.query(models.DocumentVersion).filter(models.DocumentVersion.document_id == doc.id).order_by(models.DocumentVersion.version_number.desc()).first()
    v_num = (last_v.version_number + 1) if last_v else 1
    
    version = models.DocumentVersion(document_id=doc.id, version_number=v_num)
    db.add(version)
    db.commit()
    db.refresh(version)
    
    path_counts = {}
    for section in parsed_doc.sections:
        save_section_recursive(db, section, version.id, parent_id=None, parent_path="", path_counts=path_counts)
        
    return {"message": "Ingested successfully", "document_id": doc.id, "version_id": version.id}

@app.get("/documents/{doc_id}/versions", response_model=list[dict])
def get_versions(doc_id: int, db: Session = Depends(get_db)):
    doc = db.query(models.Document).filter(models.Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    versions = db.query(models.DocumentVersion).filter(models.DocumentVersion.document_id == doc_id).all()
    return [{"id": v.id, "version_number": v.version_number} for v in versions]

@app.get("/versions/{version_id}/sections", response_model=list[schemas.SectionNodeResponse])
def get_top_sections(version_id: int, db: Session = Depends(get_db)):
    nodes = db.query(models.SectionNode).filter(
        models.SectionNode.version_id == version_id,
        models.SectionNode.parent_id == None
    ).all()
    return nodes

@app.get("/nodes/{node_id}", response_model=schemas.SectionNodeTreeResponse)
def get_node(node_id: int, db: Session = Depends(get_db)):
    node = db.query(models.SectionNode).filter(models.SectionNode.id == node_id).first()
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    return node

@app.get("/nodes/{node_id}/diff", response_model=schemas.DiffResponse)
def get_node_diff(node_id: int, db: Session = Depends(get_db)):
    node = db.query(models.SectionNode).filter(models.SectionNode.id == node_id).first()
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    
    # Get latest version of the same document
    doc_id = node.version.document_id
    latest_version = db.query(models.DocumentVersion).filter(models.DocumentVersion.document_id == doc_id).order_by(models.DocumentVersion.version_number.desc()).first()
    
    if latest_version.id == node.version_id:
        return {"stale": False, "changes": "Current version is the latest."}
        
    latest_node = db.query(models.SectionNode).filter(
        models.SectionNode.version_id == latest_version.id,
        models.SectionNode.logical_path == node.logical_path
    ).first()
    
    if not latest_node:
        return {"stale": True, "changes": "Node was removed or renamed in the latest version."}
        
    if latest_node.content_hash != node.content_hash:
        return {"stale": True, "changes": "Content has changed."}
        
    return {"stale": False, "changes": "No changes."}

@app.get("/search", response_model=list[schemas.SectionNodeResponse])
def search_nodes(version_id: int, q: str, db: Session = Depends(get_db)):
    version = db.query(models.DocumentVersion).filter(models.DocumentVersion.id == version_id).first()
    if not version:
        raise HTTPException(status_code=404, detail="Version not found")
        
    nodes = db.query(models.SectionNode).filter(
        models.SectionNode.version_id == version_id,
        or_(
            models.SectionNode.heading.ilike(f"%{q}%"),
            models.SectionNode.content_text.ilike(f"%{q}%")
        )
    ).all()
    return nodes

@app.post("/selections", response_model=schemas.SelectionResponse)
def create_selection(sel: schemas.SelectionCreate, db: Session = Depends(get_db)):
    # Verify nodes exist and belong to the same version
    nodes = db.query(models.SectionNode).filter(models.SectionNode.id.in_(sel.node_ids)).all()
    if not nodes:
        raise HTTPException(status_code=400, detail="Invalid node IDs")
        
    version_id = nodes[0].version_id
    if any(n.version_id != version_id for n in nodes):
        raise HTTPException(status_code=400, detail="Nodes must belong to the same version")
        
    selection = models.Selection(name=sel.name, version_id=version_id, node_ids=sel.node_ids)
    db.add(selection)
    db.commit()
    db.refresh(selection)
    return selection

@app.post("/selections/{selection_id}/generate", response_model=schemas.TestCaseResponse)
def generate_test_cases(selection_id: int, db: Session = Depends(get_db)):
    selection = db.query(models.Selection).filter(models.Selection.id == selection_id).first()
    if not selection:
        raise HTTPException(status_code=404, detail="Selection not found")
        
    nodes = db.query(models.SectionNode).filter(models.SectionNode.id.in_(selection.node_ids)).all()
    combined_content = "\n\n".join([f"--- {n.heading} ---\n{n.content_text}" for n in nodes])
    
    # Store original hashes for staleness detection
    hashes = {n.id: n.content_hash for n in nodes}
    
    # Call OpenAI API (mockable if key not present)
    import os
    from openai import OpenAI
    
    def generate_mock_cases(node_list):
        mock_cases = []
        for idx, node in enumerate(node_list, start=1):
            mock_cases.append(f"MOCK TEST CASE {idx}: Verify functionality for section '{node.heading}'.")
            if node.content_text:
                snippet = node.content_text.strip().replace("\n", " ")[:80]
                mock_cases.append(f"   Details/Check: Ensure compliance with statement: \"{snippet}...\"")
        return "\n".join(mock_cases) if mock_cases else "MOCK TEST CASE 1: General verification."

    api_key = os.getenv("OPENAI_API_KEY", "mock-key")
    if api_key == "mock-key":
        generated_cases = generate_mock_cases(nodes)
    else:
        try:
            client = OpenAI(api_key=api_key)
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are a QA engineer for medical devices. Generate 3-5 QA test cases based on the provided document selection. Format the output clearly."},
                    {"role": "user", "content": f"Document Selection:\n{combined_content}"}
                ]
            )
            generated_cases = response.choices[0].message.content
        except Exception as e:
            # Fallback to dynamic mock if OpenAI API call fails (e.g., 429 quota exceeded)
            generated_cases = generate_mock_cases(nodes)
            
    # Save to NoSQL
    from tinydb import Query
    test_cases_table.upsert({
        "selection_id": selection_id,
        "test_cases": generated_cases,
        "original_hashes": hashes
    }, Query().selection_id == selection_id)
    
    return {"test_cases": generated_cases, "stale": False}

@app.get("/selections/{selection_id}/testcases", response_model=schemas.TestCaseResponse)
def get_test_cases(selection_id: int, db: Session = Depends(get_db)):
    from tinydb import Query
    record = test_cases_table.search(Query().selection_id == selection_id)
    if not record:
        raise HTTPException(status_code=404, detail="No test cases generated for this selection")
        
    record = record[0]
    selection = db.query(models.Selection).filter(models.Selection.id == selection_id).first()
    if not selection:
        raise HTTPException(status_code=404, detail="Selection metadata not found in database")
    
    # Check staleness against latest version
    doc_id = selection.version.document_id
    latest_version = db.query(models.DocumentVersion).filter(models.DocumentVersion.document_id == doc_id).order_by(models.DocumentVersion.version_number.desc()).first()
    
    stale = False
    if latest_version.id != selection.version_id:
        original_nodes = db.query(models.SectionNode).filter(models.SectionNode.id.in_(selection.node_ids)).all()
        for node in original_nodes:
            latest_node = db.query(models.SectionNode).filter(
                models.SectionNode.version_id == latest_version.id,
                models.SectionNode.logical_path == node.logical_path
            ).first()
            if not latest_node or latest_node.content_hash != record["original_hashes"].get(str(node.id), record["original_hashes"].get(node.id)):
                stale = True
                break
                
    return {"test_cases": record["test_cases"], "stale": stale}
