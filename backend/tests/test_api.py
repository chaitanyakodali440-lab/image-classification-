import io
import os
import sys
import tempfile
import pytest
from PIL import Image, ImageDraw

# Ensure backend directory is in python path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app import create_app
from database import init_db
import model
from model import analyze_document_attributes, format_detections, get_image_categories

def create_test_image(format='JPEG', size=(224, 224), color=(255, 0, 0)):
    """Generates an in-memory test image bytes."""
    file_bytes = io.BytesIO()
    image = Image.new('RGB', size, color=color)
    image.save(file_bytes, format=format)
    file_bytes.seek(0)
    return file_bytes

@pytest.fixture
def client(tmp_path):
    # Use temporary SQLite database for testing
    db_path = str(tmp_path / "test_classification.db")
    app = create_app({
        'TESTING': True,
        'DATABASE_PATH': db_path
    })

    with app.test_client() as client:
        with app.app_context():
            init_db(db_path)
        yield client


@pytest.fixture
def mock_classification(monkeypatch):
    predictions = [
        {'rank': rank, 'class_id': f'test_{rank}', 'label': f'Test {rank}',
         'confidence': 90.0 - rank, 'confidence_pct': f'{90.0 - rank:.1f}%'}
        for rank in range(1, 4)
    ]

    def classify_image(_image_bytes):
        return {
            'predicted_category': 'Test 1',
            'image_category': 'Other',
            'image_categories': ['Other'],
            'confidence_score': 89.0,
            'top_predictions': predictions,
            'detected_objects': [],
            'detection_mode': 'image_classification',
            'processing_time': 0.01
        }

    monkeypatch.setattr('app.classify_image', classify_image)

def test_health_endpoint(client):
    """Test /api/health endpoint returns 200 and healthy status."""
    response = client.get('/api/health')
    assert response.status_code == 200
    data = response.get_json()
    assert data['status'] == 'healthy'
    assert 'ai_model' in data
    assert 'MobileNetV2' in data['ai_model']
    assert data['database'] == 'SQLite active'

def test_classify_no_file(client):
    """Test /api/classify returns 400 when no file is uploaded."""
    response = client.post('/api/classify', data={})
    assert response.status_code == 400
    data = response.get_json()
    assert 'error' in data
    assert 'No file uploaded' in data['error']

def test_classify_invalid_file_extension(client):
    """Test /api/classify returns 400 when an unsupported file type is provided."""
    data = {
        'image': (io.BytesIO(b"Hello world"), 'document.txt')
    }
    response = client.post('/api/classify', data=data, content_type='multipart/form-data')
    assert response.status_code == 400
    res_data = response.get_json()
    assert 'error' in res_data
    assert 'Unsupported file type' in res_data['error']

def test_classify_corrupted_image(client):
    """Test /api/classify returns 400 when an image file is corrupted or unreadable."""
    data = {
        'image': (io.BytesIO(b"Not an actual image"), 'broken.jpg')
    }
    response = client.post('/api/classify', data=data, content_type='multipart/form-data')
    assert response.status_code == 400
    res_data = response.get_json()
    assert 'error' in res_data

def test_classify_valid_image(client, mock_classification):
    """Test /api/classify returns predictions and saves the result."""
    img_bytes = create_test_image('JPEG')
    data = {
        'image': (img_bytes, 'sample_red_square.jpg')
    }
    response = client.post('/api/classify', data=data, content_type='multipart/form-data')
    assert response.status_code == 200
    res_data = response.get_json()
    assert res_data['success'] is True
    assert 'predicted_category' in res_data
    assert res_data['image_category'] == 'Other'
    assert res_data['image_categories'] == ['Other']
    assert len(res_data['predicted_category']) > 0
    assert 'confidence_score' in res_data
    assert 0 <= res_data['confidence_score'] <= 100
    assert 'top_predictions' in res_data
    assert len(res_data['top_predictions']) == 3
    assert 'detected_objects' in res_data
    assert res_data['detection_mode'] in {'object_detection', 'image_classification'}
    assert 'processing_time' in res_data
    assert res_data['processing_time'] >= 0
    assert 'id' in res_data


def test_classify_returns_all_detected_objects(client, monkeypatch):
    detections = format_detections(
        boxes=[[0.1, 0.1, 0.5, 0.8], [0.2, 0.5, 0.9, 0.95]],
        classes=[3, 2],
        scores=[0.91, 0.84]
    )
    monkeypatch.setattr('app.classify_image', lambda _image_bytes: {
        'predicted_category': 'Car, Bicycle',
        'image_category': 'Car, Bike',
        'image_categories': ['Car', 'Bike'],
        'confidence_score': detections[0]['confidence'],
        'top_predictions': detections,
        'detected_objects': detections,
        'detection_mode': 'object_detection',
        'processing_time': 0.1
    })

    image = create_test_image('JPEG')
    response = client.post(
        '/api/classify',
        data={'image': (image, 'car_and_bicycle.jpg')},
        content_type='multipart/form-data'
    )

    data = response.get_json()
    assert response.status_code == 200
    assert data['detection_mode'] == 'object_detection'
    assert [item['label'] for item in data['detected_objects']] == ['Car', 'Bicycle']
    assert data['image_categories'] == ['Car', 'Bike']


def test_format_detections_returns_all_supported_objects_in_confidence_order():
    detections = format_detections(
        boxes=[
            [0.1, 0.2, 0.6, 0.8],
            [0.3, 0.4, 0.7, 0.9],
            [0.0, 0.0, 1.0, 1.0]
        ],
        classes=[3, 2, 1],
        scores=[0.78, 0.91, 0.12]
    )

    assert [item['label'] for item in detections] == ['Bicycle', 'Car']
    assert [item['rank'] for item in detections] == [1, 2]
    assert detections[0]['bbox'] == [0.4, 0.3, 0.9, 0.7]


def test_format_detections_removes_overlapping_duplicate_objects():
    detections = format_detections(
        boxes=[
            [0.1, 0.1, 0.9, 0.9],
            [0.11, 0.12, 0.88, 0.91]
        ],
        classes=[3, 3],
        scores=[0.92, 0.81]
    )

    assert len(detections) == 1
    assert detections[0]['label'] == 'Car'


def test_image_categories_group_vehicle_and_person_instances():
    detections = format_detections(
        boxes=[
            [0.1, 0.1, 0.5, 0.8],
            [0.2, 0.2, 0.6, 0.8],
            [0.3, 0.3, 0.7, 0.9],
            [0.4, 0.4, 0.8, 0.95]
        ],
        classes=[3, 2, 4, 1],
        scores=[0.95, 0.90, 0.85, 0.80]
    )

    assert get_image_categories(detections=detections) == ['Car', 'Bike', 'Human']
    assert get_image_categories(is_marksheet=True) == ['Marksheet']
    assert get_image_categories() == ['Other']


def test_detection_module_supports_food_documents_and_marksheets():
    detections = format_detections(
        boxes=[
            [0.1, 0.1, 0.5, 0.5],
            [0.2, 0.2, 0.6, 0.6],
            [0.3, 0.3, 0.7, 0.7],
        ],
        classes=[5, 6, 7],
        scores=[0.95, 0.90, 0.85]
    )

    assert [item['label'] for item in detections] == ['Food', 'Document', 'Marksheet']
    assert get_image_categories(detections=detections) == ['Food', 'Document', 'Marksheet']


def test_analyze_document_attributes_recognizes_dim_photographed_marksheet():
    image = Image.new('RGB', (320, 440), color=(75, 75, 75))
    draw = ImageDraw.Draw(image)
    draw.rectangle((18, 18, 302, 422), fill=(155, 145, 135), outline=(30, 30, 30), width=3)
    for y in range(90, 390, 14):
        draw.line((28, y, 292, y), fill=(35, 35, 35), width=2)
    for x in (100, 175, 235):
        draw.line((x, 85, x, 395), fill=(35, 35, 35), width=2)
    for y in range(45, 80, 8):
        draw.line((35, y, 270, y), fill=(55, 55, 55), width=2)
    image_bytes = io.BytesIO()
    image.save(image_bytes, format='JPEG')

    metadata = analyze_document_attributes(image_bytes.getvalue())

    assert metadata['white_ratio'] < 0.35
    assert metadata['has_table_layout'] is True
    assert metadata['is_tabular'] is True


def test_analyze_document_attributes_does_not_treat_bicycle_drawing_as_marksheet():
    image = Image.new('RGB', (224, 224), color='white')
    draw = ImageDraw.Draw(image)
    draw.ellipse((25, 115, 95, 185), outline='#1769aa', width=5)
    draw.ellipse((130, 115, 200, 185), outline='#1769aa', width=5)
    draw.line([(60, 150), (100, 105), (165, 150), (60, 150)], fill='#1769aa', width=5)
    draw.line([(100, 105), (115, 150), (165, 150)], fill='#1769aa', width=5)
    image_bytes = io.BytesIO()
    image.save(image_bytes, format='PNG')

    metadata = analyze_document_attributes(image_bytes.getvalue())

    assert metadata['is_tabular'] is False


def test_classify_image_prioritizes_marksheet_over_detected_portrait(monkeypatch):
    monkeypatch.setattr(model, 'analyze_document_attributes', lambda _image: {
        'is_document': True,
        'is_tabular': True,
        'has_table_layout': True,
        'edge_density': 0.3
    })
    monkeypatch.setattr(model, 'detect_objects', lambda _image: pytest.fail(
        'Document images must be classified before object detection.'
    ))

    result = model.classify_image(create_test_image().getvalue())

    assert result['detection_mode'] == 'document_classification'
    assert 'Marksheet' in result['predicted_category']
    assert result['image_category'] == 'Marksheet'
    assert result['image_categories'] == ['Marksheet']
    assert result['detected_objects'] == []


def test_classify_image_returns_all_detected_objects(monkeypatch):
    detections = format_detections(
        boxes=[[0.1, 0.2, 0.6, 0.8], [0.3, 0.4, 0.7, 0.9]],
        classes=[3, 2],
        scores=[0.91, 0.83]
    )
    monkeypatch.setattr(model, 'detect_objects', lambda _image_bytes: detections)

    result = model.classify_image(create_test_image().getvalue())

    assert result['detection_mode'] == 'object_detection'
    assert result['predicted_category'] == 'Car, Bicycle'
    assert result['image_category'] == 'Car, Bike'
    assert result['image_categories'] == ['Car', 'Bike']
    assert result['detected_objects'] == detections

def test_history_api(client, mock_classification):
    """Test classification history retrieval and deletion."""
    # First, classify an image to generate history
    img_bytes = create_test_image('PNG', color=(0, 255, 0))
    upload_res = client.post('/api/classify', data={'image': (img_bytes, 'green_box.png')}, content_type='multipart/form-data')
    assert upload_res.status_code == 200
    record_id = upload_res.get_json()['id']

    # Retrieve history
    history_res = client.get('/api/history')
    assert history_res.status_code == 200
    history_data = history_res.get_json()
    assert history_data['success'] is True
    assert history_data['count'] >= 1
    
    # Check that our created record exists
    ids = [item['id'] for item in history_data['history']]
    assert record_id in ids

    # Delete the record
    del_res = client.delete(f'/api/history/{record_id}')
    assert del_res.status_code == 200
    assert del_res.get_json()['success'] is True

    # Attempting to delete non-existent ID should return 404
    del_again = client.delete(f'/api/history/{record_id}')
    assert del_again.status_code == 404

def test_stats_api(client, mock_classification):
    """Test /api/stats calculation."""
    # Initial stats
    stats_res = client.get('/api/stats')
    assert stats_res.status_code == 200
    initial_stats = stats_res.get_json()['stats']
    assert 'total_classifications' in initial_stats
    assert 'average_processing_time' in initial_stats

    # Insert a classification
    img_bytes = create_test_image('JPEG', color=(0, 0, 255))
    client.post('/api/classify', data={'image': (img_bytes, 'blue_box.jpg')}, content_type='multipart/form-data')

    # Verify updated stats
    updated_res = client.get('/api/stats')
    assert updated_res.status_code == 200
    updated_stats = updated_res.get_json()['stats']
    assert updated_stats['total_classifications'] == initial_stats['total_classifications'] + 1
