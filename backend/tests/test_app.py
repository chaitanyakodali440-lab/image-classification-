import io
import pytest
from PIL import Image
from app import create_app
from database import init_db

@pytest.fixture
def client(tmp_path):
    test_db = str(tmp_path / "test_classification.db")
    app = create_app({
        'TESTING': True,
        'DATABASE_PATH': test_db
    })
    with app.app_context():
        init_db(test_db)
    with app.test_client() as client:
        yield client

def create_test_image(color='red', size=(64, 64), fmt='PNG'):
    buf = io.BytesIO()
    img = Image.new('RGB', size, color=color)
    img.save(buf, format=fmt)
    buf.seek(0)
    return buf

def test_health_check(client):
    response = client.get('/api/health')
    assert response.status_code == 200
    data = response.get_json()
    assert data['status'] == 'healthy'
    assert 'gemini_configured' in data

def test_classify_no_file(client):
    response = client.post('/api/classify')
    assert response.status_code == 400
    data = response.get_json()
    assert 'error' in data

def test_classify_valid_image(client):
    img = create_test_image('blue')
    response = client.post(
        '/api/classify',
        data={'image': (img, 'test_car.png')},
        content_type='multipart/form-data'
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data['success'] is True
    assert 'predicted_category' in data
    assert 'confidence_score' in data
    assert 'status' in data

def test_classify_bulk_valid_images(client):
    img1 = create_test_image('red')
    img2 = create_test_image('green')
    response = client.post(
        '/api/classify/bulk',
        data={
            'image_0': (img1, 'sample1.png'),
            'image_1': (img2, 'sample2.png')
        },
        content_type='multipart/form-data'
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data['success'] is True
    assert data['total'] == 2
    assert len(data['results']) == 2
    assert 'session_id' in data
    assert 'categories' in data

def test_classify_bulk_exceeds_limit(client):
    data_dict = {}
    for i in range(11):
        data_dict[f'image_{i}'] = (create_test_image(), f'sample_{i}.png')
    response = client.post(
        '/api/classify/bulk',
        data=data_dict,
        content_type='multipart/form-data'
    )
    assert response.status_code == 400
    data = response.get_json()
    assert 'Limit exceeded' in data.get('error', '')

def test_history_and_stats(client):
    # Fetch empty history
    res_h = client.get('/api/history')
    assert res_h.status_code == 200
    assert res_h.get_json()['success'] is True

    # Fetch stats
    res_s = client.get('/api/stats')
    assert res_s.status_code == 200
    assert res_s.get_json()['success'] is True
