#!/usr/bin/env python3
"""
Import PDFs into Mayan EDMS via REST API with metadata from CSV

This script imports PDF files into Mayan EDMS using the REST API,
along with metadata extracted from a CSV file.

Environment Variables Required:
    MAYAN_URL: Base URL of your Mayan instance (e.g., http://localhost:8000)
    MAYAN_API_TOKEN: Your Mayan API authentication token

Configuration (edit before running):
    PDF_DIR: Directory containing PDF files
    CSV_FILE: Path to metadata CSV file
    DOCUMENT_TYPE: Mayan document type label (default: 'Research_Paper')
"""
import os
import csv
import requests
import time

# Configuration - Edit these for your use case
MAYAN_URL = os.environ.get('MAYAN_URL', 'http://localhost:8000')
API_BASE = f'{MAYAN_URL}/api/v4'
API_TOKEN = os.environ.get('MAYAN_API_TOKEN')

PDF_DIR = os.environ.get('PDF_DIR', './pdfs')
CSV_FILE = os.environ.get('CSV_FILE', './metadata.csv')
DOCUMENT_TYPE = os.environ.get('DOCUMENT_TYPE', 'Research_Paper')

# Validate environment
if not API_TOKEN:
    print("ERROR: MAYAN_API_TOKEN environment variable not set")
    print("Get your token from: Mayan UI -> User menu -> API -> Create token")
    print("Set it with: export MAYAN_API_TOKEN='your-token-here'")
    exit(1)

# Setup authentication headers
headers = {
    'Authorization': f'Token {API_TOKEN}'
}

# Get document type ID
print("Fetching document types...")
try:
    response = requests.get(f'{API_BASE}/document_types/', headers=headers)
    response.raise_for_status()
    doc_types = response.json()['results']
    doc_type_id = None
    for dt in doc_types:
        if dt['label'] == DOCUMENT_TYPE:
            doc_type_id = dt['id']
            print(f"  ✓ Found {DOCUMENT_TYPE} (ID: {doc_type_id})")
            break

    if not doc_type_id:
        print(f"  ✗ Document type '{DOCUMENT_TYPE}' not found!")
        print(f"  Available types: {[dt['label'] for dt in doc_types]}")
        exit(1)
except Exception as e:
    print(f"  ✗ Error connecting to Mayan: {e}")
    print(f"  Check that Mayan is running at: {MAYAN_URL}")
    exit(1)

# Get metadata type IDs
print("\nFetching metadata types...")
response = requests.get(f'{API_BASE}/metadata_types/', headers=headers)
response.raise_for_status()
metadata_types_list = response.json()['results']
metadata_types = {}
for mt in metadata_types_list:
    label = mt['label'].lower()
    if label in ['title', 'authors', 'publication', 'year', 'doi', 'keywords']:
        metadata_types[label] = mt['id']
        print(f"  ✓ {mt['label']} (ID: {mt['id']})")

print("\n" + "=" * 70)
print("Importing Documents to Mayan EDMS via REST API")
print("=" * 70)

# Read CSV and import documents
imported = 0
failed = 0

with open(CSV_FILE, 'r', encoding='utf-8') as csvfile:
    reader = csv.DictReader(csvfile)
    papers = list(reader)
    total = len(papers)

    for idx, row in enumerate(papers, 1):
        filename = row['filename']
        pdf_path = os.path.join(PDF_DIR, filename)

        print(f"\n[{idx}/{total}] {filename}")

        if not os.path.exists(pdf_path):
            print(f"  ✗ File not found: {pdf_path}")
            failed += 1
            continue

        # Add delay to avoid rate limiting (1.5 seconds between documents)
        if idx > 1:
            time.sleep(1.5)

        try:
            # Step 1: Create document stub
            response = requests.post(
                f'{API_BASE}/documents/',
                json={'document_type_id': doc_type_id, 'label': filename},
                headers=headers
            )
            response.raise_for_status()
            document = response.json()
            doc_id = document['id']
            print(f"  ✓ Document created (ID: {doc_id})")

            # Step 2: Upload file to document
            with open(pdf_path, 'rb') as pdf_file:
                files = {'file_new': (filename, pdf_file, 'application/pdf')}
                data = {'action_name': 'replace'}

                response = requests.post(
                    f'{API_BASE}/documents/{doc_id}/files/',
                    files=files,
                    data=data,
                    headers=headers
                )
                if response.status_code != 202:
                    print(f"  ⚠ File upload warning: {response.status_code}")
                    response.raise_for_status()
                print(f"  ✓ File uploaded")

            # Step 3: Add metadata with delays
            metadata_added = 0
            for field_name in ['title', 'authors', 'publication', 'year', 'doi', 'keywords']:
                value = row.get(field_name, '').strip()
                if value and field_name in metadata_types:
                    time.sleep(0.3)  # Small delay to avoid rate limiting
                    metadata_type_id = metadata_types[field_name]

                    metadata_data = {
                        'metadata_type_id': metadata_type_id,
                        'value': value
                    }

                    response = requests.post(
                        f'{API_BASE}/documents/{doc_id}/metadata/',
                        json=metadata_data,
                        headers=headers
                    )

                    if response.status_code in [200, 201]:
                        metadata_added += 1
                        print(f"    • {field_name}: {value[:60]}{'...' if len(value) > 60 else ''}")
                    else:
                        print(f"    ⚠ Failed to add {field_name}: {response.text[:100]}")

            print(f"  ✓ Added {metadata_added} metadata fields")
            imported += 1

        except Exception as e:
            print(f"  ✗ Error: {e}")
            if hasattr(e, 'response') and hasattr(e.response, 'text'):
                print(f"    Response: {e.response.text[:200]}")
            failed += 1

print("\n" + "=" * 70)
print(f"Import Complete!")
print(f"  ✓ Successfully imported: {imported}")
if failed > 0:
    print(f"  ✗ Failed: {failed}")
print("=" * 70)
