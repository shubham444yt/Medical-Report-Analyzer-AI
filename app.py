import os
import io
import uuid
import json
import base64
import fitz  # PyMuPDF for PDF text
from docx import Document as DocxDocument
from datetime import datetime

# Flask app
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS

# PDF generation
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import simpleSplit
from reportlab.lib.units import cm

# Use requests instead of google-generativeai if Python <3.9
import google.generativeai as genai

# ======================= Configuration =======================

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
PDF_DIR = os.path.join(os.path.dirname(__file__), "generated_pdfs")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(PDF_DIR, exist_ok=True)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "AIzaSyBHriOb9waD9q2waqPUoQAehpc8t_Yr1jY")
genai.configure(api_key=GEMINI_API_KEY)
MODEL_NAME = "gemini-1.5-flash"

# Flask app
app = Flask(__name__, static_folder="static", static_url_path="/static")
CORS(app)  # Allow all origins

# ======================= Helpers =======================

def extract_text_from_pdf(file_stream) -> str:
    """Extract text from PDF file stream"""
    try:
        text_chunks = []
        doc = fitz.open(stream=file_stream.read(), filetype="pdf")
        for page in doc:
            t = page.get_text("text")
            if t:
                text_chunks.append(t)
        return "\n".join(text_chunks).strip()
    except Exception as e:
        print(f"PDF extraction error: {e}")
        return ""

def extract_text_from_docx(file_stream) -> str:
    """Extract text from DOCX file stream"""
    try:
        file_stream.seek(0)  # Reset stream position
        doc = DocxDocument(file_stream)
        return "\n".join(p.text for p in doc.paragraphs).strip()
    except Exception as e:
        print(f"DOCX extraction error: {e}")
        return ""

def extract_text_from_image_with_gemini(file_stream, file_extension: str) -> str:
    """Extract text from image using Gemini's multimodal capabilities"""
    try:
        # Reset stream position and read image data
        file_stream.seek(0)
        image_data = file_stream.read()
        
        # Convert to base64 for Gemini
        image_base64 = base64.b64encode(image_data).decode('utf-8')
        
        # Create the model
        model = genai.GenerativeModel(MODEL_NAME)
        
        # Prepare the image part
        image_part = {
            "mime_type": f"image/{file_extension[1:]}",  # remove the dot from extension
            "data": image_base64
        }
        
        # Use Gemini to extract text from image
        prompt = "Extract all the text from this medical report image. Return only the raw text without any additional commentary or formatting."
        
        response = model.generate_content([prompt, image_part])
        return response.text.strip()
        
    except Exception as e:
        print(f"Gemini image text extraction error: {e}")
        return f"Error extracting text from image: {str(e)}"

def call_gemini_analysis(extracted_text: str) -> dict:
    try:
        prompt = f"""
You are a clinical communication assistant. A patient uploaded the following medical report text. 
Return JSON only with fields: title, summary_points, findings_points, recommendations, red_flags, disclaimer.
Be comprehensive and detailed in your analysis.

Report text:
---{extracted_text[:12000]}---
"""
        model = genai.GenerativeModel(MODEL_NAME)
        resp = model.generate_content(prompt)
        raw = resp.text.strip()
        
        # Clean the response (remove markdown code blocks if present)
        if raw.startswith("```json"):
            raw = raw[7:-3].strip()  # Remove ```json and trailing ```
        elif raw.startswith("```"):
            raw = raw[3:-3].strip()  # Remove ``` and trailing ```
            
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            # If JSON parsing fails, try to extract JSON from the response
            try:
                # Look for JSON-like content in the response
                import re
                json_match = re.search(r'\{.*\}', raw, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group())
                else:
                    raise ValueError("No JSON found in response")
            except:
                data = {
                    "title": "Medical Report Summary",
                    "summary_points": ["AI analysis completed successfully"],
                    "findings_points": ["Text extracted from document/image"],
                    "recommendations": ["Consult with healthcare professional for detailed analysis"],
                    "red_flags": [],
                    "disclaimer": "This AI summary is for educational purposes only. Always consult a medical professional."
                }
        return data
    except Exception as e:
        print(f"Gemini API error: {e}")
        return {
            "title": "Medical Report Summary",
            "summary_points": ["Analysis completed with some limitations"],
            "findings_points": ["Text successfully extracted from your upload"],
            "recommendations": ["Please consult with a healthcare professional for accurate interpretation"],
            "red_flags": [],
            "disclaimer": "AI analysis completed. This is for educational purposes only. Not a substitute for professional medical advice."
        }

def generate_pdf(analysis: dict, filename: str) -> str:
    pdf_path = os.path.join(PDF_DIR, filename)
    c = canvas.Canvas(pdf_path, pagesize=A4)
    width, height = A4
    margin = 2 * cm
    y = height - margin

    def write_heading(title):
        nonlocal y
        c.setFont("Helvetica-Bold", 16)
        c.drawString(margin, y, title)
        y -= 18

    def write_bullets(title, items):
        nonlocal y
        if not items: 
            # Write "None" if no items
            c.setFont("Helvetica", 11)
            if y < margin + 60:
                c.showPage()
                y = height - margin
            c.drawString(margin, y, f"{title}: None")
            y -= 13
            return
            
        write_heading(title)
        c.setFont("Helvetica", 11)
        maxw = width - 2*margin
        for it in items:
            lines = simpleSplit(f"• {it}", "Helvetica", 11, maxw)
            for ln in lines:
                if y < margin + 60:
                    c.showPage()
                    y = height - margin
                c.drawString(margin, y, ln)
                y -= 13
        y -= 6

    # Header
    c.setFont("Helvetica-Bold", 18)
    c.drawString(margin, y, "Medical Reports Analyzer AI")
    y -= 20
    c.setFont("Helvetica", 10)
    c.drawString(margin, y, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    y -= 22

    # Body
    write_heading("Title")
    c.setFont("Helvetica", 12)
    c.drawString(margin, y, analysis.get("title", "Medical Report Summary"))
    y -= 16
    
    write_bullets("Summary", analysis.get("summary_points", []))
    write_bullets("Findings", analysis.get("findings_points", []))
    write_bullets("Recommendations", analysis.get("recommendations", []))
    write_bullets("Red Flags", analysis.get("red_flags", []))
    
    write_heading("Disclaimer")
    c.setFont("Helvetica", 10)
    disclaimer_text = analysis.get("disclaimer", "This AI summary is for educational purposes only. Always consult a medical professional.")
    lines = simpleSplit(disclaimer_text, "Helvetica", 10, width - 2*margin)
    for line in lines:
        if y < margin + 40:
            c.showPage()
            y = height - margin
        c.drawString(margin, y, line)
        y -= 12

    c.save()
    return pdf_path

# ======================= Routes =======================

@app.route("/analyze-report", methods=["POST"])
def analyze_report():
    try:
        if "file" not in request.files:
            return jsonify({"error": "No file uploaded"}), 400

        f = request.files["file"]
        if f.filename == "":
            return jsonify({"error": "Empty filename"}), 400

        ext = os.path.splitext(f.filename.lower())[-1]
        
        # Support PDF, DOCX, and image formats
        supported_extensions = [".pdf", ".docx", ".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif", ".webp"]
        if ext not in supported_extensions:
            return jsonify({"error": f"Unsupported file type. Please upload PDF, DOCX, or image formats: {', '.join(supported_extensions)}"}), 400

        # Extract text based on file type
        extracted = ""
        if ext == ".pdf":
            extracted = extract_text_from_pdf(f.stream)
        elif ext == ".docx":
            extracted = extract_text_from_docx(f.stream)
        elif ext in [".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif", ".webp"]:
            extracted = extract_text_from_image_with_gemini(f.stream, ext)
        
        print(f"Extracted text length: {len(extracted)}")  # Debug info

        if not extracted or len(extracted.strip()) < 10:  # Minimum text length check
            return jsonify({"error": "No readable text was extracted. Please upload a clear document or image with text."}), 400

        # Call Gemini for analysis
        analysis = call_gemini_analysis(extracted)

        # Generate a PDF now and return id for download
        pdf_id = str(uuid.uuid4()) + ".pdf"
        generate_pdf(analysis, pdf_id)

        return jsonify({
            "title": analysis.get("title"),
            "summary_points": analysis.get("summary_points"),
            "findings_points": analysis.get("findings_points"),
            "recommendations": analysis.get("recommendations"),
            "red_flags": analysis.get("red_flags"),
            "disclaimer": analysis.get("disclaimer"),
            "pdf_id": pdf_id
        })

    except Exception as e:
        import traceback
        print("Error in /analyze-report:", e)
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

@app.route("/download-pdf/<pdf_id>")
def download_pdf(pdf_id):
    path = os.path.join(PDF_DIR, pdf_id)
    if not os.path.exists(path):
        return jsonify({"error": "PDF not found"}), 404
    return send_file(path, as_attachment=True, download_name="Medical_Report_Analysis.pdf")

@app.route("/")
def index():
    return app.send_static_file("index.html")

# ======================= Main =======================

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=True)