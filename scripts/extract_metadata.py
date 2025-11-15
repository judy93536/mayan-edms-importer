#!/usr/bin/env python3
"""
Extract metadata from PDF research papers using Claude AI

This script extracts bibliographic metadata from PDF files using Claude's AI.
It processes PDFs from a specified directory and outputs metadata to a CSV file.

Environment Variables Required:
    ANTHROPIC_API_KEY: Your Anthropic API key

Configuration (edit before running):
    PDF_DIR: Directory containing PDF files to process
    OUTPUT_CSV: Path for the output CSV file
"""
import os
import csv
import anthropic
from pathlib import Path
import PyPDF2

# Configuration - Edit these for your use case
PDF_DIR = os.environ.get('PDF_DIR', './pdfs')
OUTPUT_CSV = os.environ.get('OUTPUT_CSV', './metadata.csv')
API_KEY = os.environ.get('ANTHROPIC_API_KEY')

if not API_KEY:
    print("ERROR: ANTHROPIC_API_KEY environment variable not set")
    print("Set it with: export ANTHROPIC_API_KEY='your-key-here'")
    exit(1)

client = anthropic.Anthropic(api_key=API_KEY)

def extract_text_from_pdf(pdf_path, max_chars=8000):
    """Extract text from first few pages of PDF"""
    try:
        with open(pdf_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            text = ""
            for page_num in range(min(3, len(reader.pages))):
                text += reader.pages[page_num].extract_text()
                if len(text) > max_chars:
                    break
            return text[:max_chars]
    except Exception as e:
        print(f"  ✗ Error extracting text: {e}")
        return None

def extract_metadata_with_ai(text):
    """Use Claude to extract metadata from paper text"""
    prompt = f"""Analyze this research paper excerpt and extract the following metadata. Return ONLY a JSON object with these exact keys:

{{
  "title": "full paper title",
  "authors": "author1;author2;author3",
  "publication": "journal or conference name",
  "year": "publication year",
  "doi": "DOI if present",
  "keywords": "keyword1, keyword2, keyword3"
}}

Rules:
- Return ONLY the JSON object, no other text
- Use semicolons to separate multiple authors
- Use commas to separate keywords
- If a field is not found, use empty string ""
- Year should be just the 4-digit number

Paper excerpt:
{text}"""

    try:
        message = client.messages.create(
            model="claude-3-5-haiku-20241022",
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}]
        )

        response_text = message.content[0].text.strip()

        # Parse JSON response
        import json
        metadata = json.loads(response_text)

        return metadata
    except Exception as e:
        print(f"  ✗ AI extraction error: {e}")
        return None

print("=" * 70)
print("Metadata Extraction for Research Papers")
print("=" * 70)
print()

# Find all PDF files
pdf_files = sorted([f for f in os.listdir(PDF_DIR) if f.lower().endswith('.pdf')])
print(f"Processing PDFs from: {PDF_DIR}")
print(f"Found {len(pdf_files)} PDF files")
print()

results = []
successful = 0

for idx, filename in enumerate(pdf_files, 1):
    pdf_path = os.path.join(PDF_DIR, filename)

    print(f"[{idx}/{len(pdf_files)}] {filename}")

    # Extract text
    text = extract_text_from_pdf(pdf_path)
    if not text:
        results.append({
            'filename': filename,
            'title': '',
            'authors': '',
            'publication': '',
            'year': '',
            'doi': '',
            'keywords': ''
        })
        continue

    print(f"  📄 Extracted {len(text)} characters")

    # Extract metadata with AI
    print(f"  🤖 Calling Claude API...")
    metadata = extract_metadata_with_ai(text)

    if metadata:
        # Add filename to metadata
        metadata['filename'] = filename
        results.append(metadata)

        print(f"  ✓ Title: {metadata.get('title', '')[:60]}")
        print(f"  ✓ Year: {metadata.get('year', '')}")
        successful += 1
    else:
        results.append({
            'filename': filename,
            'title': '',
            'authors': '',
            'publication': '',
            'year': '',
            'doi': '',
            'keywords': ''
        })
    print()

# Save to CSV
print("=" * 70)
print(f"✓ Successfully extracted metadata for {successful}/{len(pdf_files)} papers")

with open(OUTPUT_CSV, 'w', newline='', encoding='utf-8') as csvfile:
    fieldnames = ['filename', 'title', 'authors', 'publication', 'year', 'doi', 'keywords']
    writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

    writer.writeheader()
    for result in results:
        writer.writerow(result)

print(f"✓ CSV saved to: {OUTPUT_CSV}")
print("=" * 70)
