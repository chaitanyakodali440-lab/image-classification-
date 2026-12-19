import os
import io
import csv
import uuid
import shutil
import zipfile
import tempfile
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from werkzeug.utils import secure_filename

from database import (
    init_db,
    insert_classification,
    get_history,
    get_history_by_id,
    get_bulk_session,
    delete_history,
    clear_all_history,
    get_stats
)
from model import classify_image, is_model_loaded, GEMINI_API_KEY, get_detector, get_clip_classifier

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}
MAX_FILE_SIZE_MB = 15
MAX_CONTENT_LENGTH = MAX_FILE_SIZE_MB * 1024 * 1024
DEFAULT_CONFIDENCE_THRESHOLD = 30.0

# In-memory/filesystem registry for bulk session downloads
BULK_SESSIONS = {}

def create_app(test_config=None):
    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024 # accommodate 10 images batch
    
    CORS(app, resources={r"/api/*": {"origins": "*"}})
    
    if test_config:
        app.config.update(test_config)
        
    with app.app_context():
        init_db(app.config.get('DATABASE_PATH'))

    def allowed_file(filename):
        return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

    @app.route('/api/health', methods=['GET'])
    def health_check():
        model_ready = is_model_loaded()
        return jsonify({
            'status': 'healthy',
            'service': 'AI-Image-Classification-DevOps',
            'version': '2.0.0',
            'ai_model': 'Gemini Vision (Primary) + CLIP Zero-Shot & OWL-ViT + MobileNetV2 (Fallbacks)',
            'ai_engine': 'Gemini Vision (Primary) + CLIP Zero-Shot & OWL-ViT + MobileNetV2 (Fallbacks)',
            'gemini_configured': bool(GEMINI_API_KEY and len(GEMINI_API_KEY.strip()) > 5),
            'ai_model_loaded': model_ready,
            'database': 'SQLite active'
        }), 200

    @app.route('/api/classify', methods=['POST'])
    def classify():
        """Single image classification."""
        if 'image' not in request.files and 'file' not in request.files:
            return jsonify({
                'error': 'No file uploaded',
                'message': 'Please provide an image file under form field "image" or "file".'
            }), 400
            
        file = request.files.get('image') or request.files.get('file')
        if not file or file.filename == '':
            return jsonify({
                'error': 'Empty filename',
                'message': 'No file was selected for upload.'
            }), 400
            
        filename = secure_filename(file.filename) or "uploaded_image.jpg"
        if not allowed_file(filename):
            return jsonify({
                'error': 'Unsupported file type',
                'message': f"Supported image formats: {', '.join(sorted(ALLOWED_EXTENSIONS)).upper()}."
            }), 400

        confidence_threshold = request.form.get('confidence_threshold', default=DEFAULT_CONFIDENCE_THRESHOLD, type=float)
            
        try:
            image_bytes = file.read()
            if not image_bytes:
                return jsonify({'error': 'Empty file', 'message': 'Uploaded image file contains zero bytes.'}), 400

            prediction_result = classify_image(image_bytes)
            conf = float(prediction_result.get('confidence_score', 0.0))
            
            # Determine status - always show what was detected, never override with "Other"
            image_category = prediction_result.get('image_category') or prediction_result.get('predicted_category') or 'General'
            predicted_cat = prediction_result.get('predicted_category') or image_category or 'Identified Object'
            
            if conf < confidence_threshold:
                status = 'uncertain'
                # Still show the actual prediction, just mark it as uncertain
            else:
                status = 'success'

            db_path = app.config.get('DATABASE_PATH')
            record_id = insert_classification(
                filename=filename,
                predicted_category=predicted_cat,
                confidence_score=conf,
                top_predictions=prediction_result.get('top_predictions', []),
                processing_time=prediction_result.get('processing_time', 0.0),
                mode='single',
                status=status,
                image_category=image_category,
                db_path=db_path
            )
            
            return jsonify({
                'success': True,
                'id': record_id,
                'filename': filename,
                'predicted_category': predicted_cat,
                'image_category': image_category,
                'image_categories': prediction_result.get('image_categories', [image_category]),
                'confidence_score': conf,
                'status': status,
                'top_predictions': prediction_result.get('top_predictions', []),
                'detected_objects': prediction_result.get('detected_objects', []),
                'detection_mode': prediction_result.get('detection_mode', 'standard'),
                'description': prediction_result.get('description', ''),
                'processing_time': prediction_result.get('processing_time', 0.0)
            }), 200

        except ValueError as ve:
            return jsonify({'error': 'Invalid image format', 'message': str(ve)}), 400
        except Exception as e:
            return jsonify({'error': 'Classification failed', 'message': f"Inference error: {str(e)}"}), 500

    @app.route('/api/classify/bulk', methods=['POST'])
    def classify_bulk():
        """
        Bulk image classification (max 10 images).
        Processes every image individually, segregates by category, and creates session download artifacts.
        """
        uploaded_files = []
        for key in request.files:
            file_list = request.files.getlist(key)
            for f in file_list:
                if f and f.filename:
                    uploaded_files.append(f)

        if not uploaded_files:
            return jsonify({
                'error': 'No images provided',
                'message': 'Please upload at least one image file.'
            }), 400

        if len(uploaded_files) > 10:
            return jsonify({
                'error': 'Limit exceeded',
                'message': f"Maximum allowed images is 10. Received {len(uploaded_files)}."
            }), 400

        confidence_threshold = request.form.get('confidence_threshold', default=DEFAULT_CONFIDENCE_THRESHOLD, type=float)
        session_id = str(uuid.uuid4())
        session_dir = tempfile.mkdtemp(prefix=f"classify_bulk_{session_id}_")
        BULK_SESSIONS[session_id] = session_dir

        db_path = app.config.get('DATABASE_PATH')
        results = []
        segregated_categories = {}
        successful_count = 0
        uncertain_count = 0
        failed_count = 0

        for idx, file in enumerate(uploaded_files):
            orig_filename = secure_filename(file.filename) or f"image_{idx+1}.jpg"
            # Ensure unique filename to prevent collisions in the same batch
            base_name, ext = os.path.splitext(orig_filename)
            unique_filename = f"{idx+1}_{orig_filename}"

            if not allowed_file(orig_filename):
                failed_count += 1
                res_item = {
                    'filename': orig_filename,
                    'status': 'failed',
                    'predicted_category': 'Unsupported Format',
                    'image_category': 'Failed',
                    'confidence_score': 0.0,
                    'top_predictions': [],
                    'processing_time': 0.0,
                    'error': f"Format not supported. Use {', '.join(ALLOWED_EXTENSIONS).upper()}."
                }
                results.append(res_item)
                insert_classification(
                    filename=orig_filename,
                    predicted_category='Unsupported Format',
                    confidence_score=0.0,
                    top_predictions=[],
                    processing_time=0.0,
                    mode='bulk',
                    status='failed',
                    bulk_session_id=session_id,
                    image_category='Failed',
                    db_path=db_path
                )
                continue

            try:
                image_bytes = file.read()
                if not image_bytes or len(image_bytes) == 0:
                    raise ValueError("Empty image file (0 bytes)")

                # Execute AI classification
                prediction = classify_image(image_bytes)
                conf = float(prediction.get('confidence_score', 0.0))
                raw_cat = prediction.get('image_category') or prediction.get('predicted_category') or 'General'
                
                # Clean up category name for clean folder naming
                clean_category = raw_cat.strip().title()
                if ',' in clean_category:
                    clean_category = clean_category.split(',')[0].strip()

                folder_category = clean_category
                pred_label = prediction.get('predicted_category', clean_category)
                if conf < confidence_threshold:
                    status = 'uncertain'
                    uncertain_count += 1
                else:
                    status = 'success'
                    successful_count += 1

                # Save file into segregated folder for ZIP packaging
                cat_folder = os.path.join(session_dir, folder_category)
                os.makedirs(cat_folder, exist_ok=True)
                dest_path = os.path.join(cat_folder, unique_filename)
                with open(dest_path, 'wb') as df:
                    df.write(image_bytes)

                # Group in response dict
                if folder_category not in segregated_categories:
                    segregated_categories[folder_category] = []
                segregated_categories[folder_category].append({
                    'filename': orig_filename,
                    'stored_filename': unique_filename,
                    'confidence': conf,
                    'status': status
                })

                res_item = {
                    'filename': orig_filename,
                    'status': status,
                    'predicted_category': pred_label,
                    'image_category': folder_category,
                    'confidence_score': conf,
                    'top_predictions': prediction.get('top_predictions', []),
                    'processing_time': prediction.get('processing_time', 0.0),
                    'description': prediction.get('description', '')
                }
                results.append(res_item)

                insert_classification(
                    filename=orig_filename,
                    predicted_category=pred_label,
                    confidence_score=conf,
                    top_predictions=prediction.get('top_predictions', []),
                    processing_time=prediction.get('processing_time', 0.0),
                    mode='bulk',
                    status=status,
                    bulk_session_id=session_id,
                    image_category=folder_category,
                    db_path=db_path
                )

            except Exception as item_err:
                failed_count += 1
                res_item = {
                    'filename': orig_filename,
                    'status': 'failed',
                    'predicted_category': 'Processing Error',
                    'image_category': 'Failed',
                    'confidence_score': 0.0,
                    'top_predictions': [],
                    'processing_time': 0.0,
                    'error': str(item_err)
                }
                results.append(res_item)
                insert_classification(
                    filename=orig_filename,
                    predicted_category='Processing Error',
                    confidence_score=0.0,
                    top_predictions=[],
                    processing_time=0.0,
                    mode='bulk',
                    status='failed',
                    bulk_session_id=session_id,
                    image_category='Failed',
                    db_path=db_path
                )

        return jsonify({
            'success': True,
            'session_id': session_id,
            'total': len(uploaded_files),
            'processed': len(results),
            'successful': successful_count,
            'uncertain': uncertain_count,
            'failed': failed_count,
            'categories': segregated_categories,
            'results': results
        }), 200

    @app.route('/api/download/zip/<session_id>', methods=['GET'])
    def download_zip(session_id):
        """Downloads category-segregated images inside a ZIP archive."""
        session_dir = BULK_SESSIONS.get(session_id)
        if not session_dir or not os.path.exists(session_dir):
            return jsonify({'error': 'Session expired or not found'}), 404

        memory_file = io.BytesIO()
        with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:
            for root, dirs, files in os.walk(session_dir):
                for file in files:
                    full_path = os.path.join(root, file)
                    rel_path = os.path.relpath(full_path, session_dir)
                    zf.write(full_path, rel_path)

        memory_file.seek(0)
        return send_file(
            memory_file,
            mimetype='application/zip',
            as_attachment=True,
            download_name=f"segregated_images_{session_id[:8]}.zip"
        )

    @app.route('/api/download/report/<session_id>', methods=['GET'])
    def download_report(session_id):
        """Downloads CSV classification report for a given bulk session."""
        db_path = app.config.get('DATABASE_PATH')
        records = get_bulk_session(session_id, db_path=db_path)
        
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['ID', 'Filename', 'Predicted Category', 'Category Folder', 'Confidence (%)', 'Status', 'Latency (s)', 'Timestamp'])
        
        for r in records:
            writer.writerow([
                r['id'],
                r['filename'],
                r['predicted_category'],
                r['image_category'],
                f"{r['confidence_score']:.2f}",
                r['status'],
                r['processing_time'],
                r['created_at']
            ])

        output.seek(0)
        return send_file(
            io.BytesIO(output.getvalue().encode('utf-8')),
            mimetype='text/csv',
            as_attachment=True,
            download_name=f"classification_report_{session_id[:8]}.csv"
        )

    @app.route('/api/history', methods=['GET'])
    def get_classification_history():
        limit = request.args.get('limit', default=50, type=int)
        offset = request.args.get('offset', default=0, type=int)
        db_path = app.config.get('DATABASE_PATH')
        history = get_history(limit=limit, offset=offset, db_path=db_path)
        return jsonify({'success': True, 'count': len(history), 'history': history}), 200

    @app.route('/api/history/<int:record_id>', methods=['DELETE'])
    def delete_classification_record(record_id):
        db_path = app.config.get('DATABASE_PATH')
        record = get_history_by_id(record_id, db_path=db_path)
        if not record:
            return jsonify({'error': 'Not found', 'message': f"Record with ID {record_id} does not exist."}), 404
        deleted = delete_history(record_id, db_path=db_path)
        return jsonify({'success': deleted, 'message': f"Record {record_id} deleted successfully."}), 200

    @app.route('/api/history', methods=['DELETE'])
    def clear_history():
        db_path = app.config.get('DATABASE_PATH')
        count = clear_all_history(db_path=db_path)
        return jsonify({'success': True, 'deleted_count': count, 'message': f"All {count} records cleared from history."}), 200

    @app.route('/api/stats', methods=['GET'])
    def get_dashboard_stats():
        db_path = app.config.get('DATABASE_PATH')
        stats = get_stats(db_path=db_path)
        return jsonify({'success': True, 'stats': stats}), 200

    @app.errorhandler(413)
    def file_too_large(error):
        return jsonify({'error': 'File too large', 'message': 'Upload exceeds maximum size.'}), 413

    return app

app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    host = os.environ.get('HOST', '0.0.0.0')
    print(f"AI Classification Backend starting on http://{host}:{port}")
    if not GEMINI_API_KEY:
        print("Loading OWL-ViT before accepting classification requests...")
        try:
            get_detector()
        except Exception as exc:
            print(f"[AI Engine] OWL-ViT could not be loaded; other fallback engines remain available: {exc}")
        # CLIP is loaded lazily only when its classification fallback is needed.
    app.run(host=host, port=port, debug=False)
