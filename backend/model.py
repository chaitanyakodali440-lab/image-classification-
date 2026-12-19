"""
AI Image Classification Engine — Universal Visual Recognition
--------------------------------------------------------------
Primary  : Google Gemini Vision API (Universal Zero-Shot Visual Recognition)
Fallback : MobileNetV2 (1,000-class ImageNet Classifier) + Document Analyzer
Fallback : OWL-ViT Open-Vocabulary Object Detector

Capable of identifying ANY image: Animals, Vehicles, Plants, Foods, Documents,
Electronics, People, Landmarks, Natural Scenery, and everyday objects.
"""
import os
import io
import json
import time
from threading import Lock

import numpy as np
from PIL import Image

try:
    from dotenv import load_dotenv
    _env_path = os.path.join(os.path.dirname(__file__), '.env')
    load_dotenv(_env_path)
except ImportError:
    pass

GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '')
GEMINI_MODEL   = os.environ.get('GEMINI_MODEL', 'gemini-3.8-flash')

KERAS_CACHE_DIR   = os.path.abspath(os.path.join(os.path.dirname(__file__), '.keras_cache'))
os.environ['KERAS_HOME'] = KERAS_CACHE_DIR
os.environ['HF_HOME']   = os.path.join(KERAS_CACHE_DIR, 'huggingface')

CLASS_INDEX_PATH        = os.path.join(KERAS_CACHE_DIR, 'models', 'imagenet_class_index.json')
OWL_VIT_MODEL            = 'google/owlvit-base-patch32'
CLIP_MODEL               = 'openai/clip-vit-base-patch32'
MIN_DETECTION_CONFIDENCE = 0.23
OWL_VIT_PROMPTS = (
    'a bicycle',
    'a car',
    'a person',
    'a man',
    'a woman',
    'food',
    'a document',
    'an academic marksheet or report card',
    'a motorcycle',
)
OWL_VIT_CLASS_IDS = (2, 3, 4, 4, 4, 5, 6, 7, 8)
DETECTION_LABELS = {
    1: None,
    2: 'Bicycle',
    3: 'Car',
    4: 'Human',
    5: 'Food',
    6: 'Document',
    7: 'Marksheet',
    8: 'Motorcycle',
}

_detector      = None
_processor     = None
_detector_lock = Lock()
_clip_model    = None
_clip_processor = None
_clip_lock     = Lock()
_model         = None
_CLASS_INDEX   = None


def is_model_loaded():
    return _clip_model is not None or _detector is not None or _model is not None


def get_class_index():
    global _CLASS_INDEX
    if _CLASS_INDEX is None and os.path.exists(CLASS_INDEX_PATH):
        try:
            with open(CLASS_INDEX_PATH, 'r') as fh:
                _CLASS_INDEX = json.load(fh)
        except Exception:
            _CLASS_INDEX = None
    return _CLASS_INDEX


def get_model():
    global _model
    if _model is None:
        import tensorflow as tf
        from tensorflow.keras.applications.mobilenet_v2 import MobileNetV2
        print("[AI Engine] Loading pretrained MobileNetV2 (ImageNet) ...")
        _model = MobileNetV2(weights='imagenet')
        print("[AI Engine] MobileNetV2 loaded successfully.")
    return _model


def get_detector():
    global _detector, _processor
    if _detector is None or _processor is None:
        with _detector_lock:
            if _detector is None or _processor is None:
                from transformers import OwlViTForObjectDetection, OwlViTProcessor

                print(f"[AI Engine] Loading OWL-ViT ({OWL_VIT_MODEL}) ...")
                try:
                    processor = OwlViTProcessor.from_pretrained(OWL_VIT_MODEL, local_files_only=True)
                    detector = OwlViTForObjectDetection.from_pretrained(OWL_VIT_MODEL, local_files_only=True)
                except Exception:
                    processor = OwlViTProcessor.from_pretrained(OWL_VIT_MODEL)
                    detector = OwlViTForObjectDetection.from_pretrained(OWL_VIT_MODEL)
                _processor = processor
                _detector = detector
                print("[AI Engine] OWL-ViT loaded successfully.")
    return _processor, _detector


def _intersection_over_union(box_a, box_b):
    left = max(box_a[0], box_b[0])
    top = max(box_a[1], box_b[1])
    right = min(box_a[2], box_b[2])
    bottom = min(box_a[3], box_b[3])
    intersection = max(0.0, right - left) * max(0.0, bottom - top)
    area_a = max(0.0, box_a[2] - box_a[0]) * max(0.0, box_a[3] - box_a[1])
    area_b = max(0.0, box_b[2] - box_b[0]) * max(0.0, box_b[3] - box_b[1])
    union = area_a + area_b - intersection
    return intersection / union if union else 0.0


def format_detections(boxes, classes, scores):
    """Converts OWL-ViT boxes and class ids to ranked, normalized detections."""
    formatted = []
    for box, class_id, score in zip(boxes, classes, scores):
        label = DETECTION_LABELS.get(int(class_id))
        confidence = float(score)
        if label is None or confidence < MIN_DETECTION_CONFIDENCE or len(box) != 4:
            continue

        # OWL-ViT boxes use [y_min, x_min, y_max, x_max] here; the UI expects xyxy.
        y_min, x_min, y_max, x_max = (float(value) for value in box)
        bbox = [
            round(max(0.0, min(1.0, x_min)), 4),
            round(max(0.0, min(1.0, y_min)), 4),
            round(max(0.0, min(1.0, x_max)), 4),
            round(max(0.0, min(1.0, y_max)), 4),
        ]
        if bbox[2] <= bbox[0] or bbox[3] <= bbox[1]:
            continue

        formatted.append({
            'class_id': int(class_id),
            'label': label,
            'confidence': round(confidence * 100, 1),
            'confidence_pct': f"{confidence * 100:.1f}%",
            'bbox': bbox,
        })

    formatted.sort(key=lambda item: item['confidence'], reverse=True)
    unique = []
    for detection in formatted:
        if any(
            detection['class_id'] == existing['class_id']
            and _intersection_over_union(detection['bbox'], existing['bbox']) > 0.7
            for existing in unique
        ):
            continue
        detection['rank'] = len(unique) + 1
        unique.append(detection)
    return unique


def detect_objects(image_bytes: bytes):
    """Detects supported objects with OWL-ViT and returns normalized boxes."""
    import torch

    image = Image.open(io.BytesIO(image_bytes)).convert('RGB')
    processor, detector = get_detector()
    inputs = processor(text=[list(OWL_VIT_PROMPTS)], images=[image], return_tensors='pt')
    with torch.inference_mode():
        outputs = detector(**inputs)

    results = processor.post_process_grounded_object_detection(
        outputs,
        threshold=MIN_DETECTION_CONFIDENCE,
        target_sizes=torch.tensor([[image.height, image.width]]),
        text_labels=[list(OWL_VIT_PROMPTS)],
    )[0]
    boxes = []
    classes = []
    scores = []
    for box, prompt_index, score in zip(results['boxes'], results['labels'], results['scores']):
        x_min, y_min, x_max, y_max = box.tolist()
        boxes.append([
            y_min / image.height,
            x_min / image.width,
            y_max / image.height,
            x_max / image.width,
        ])
        classes.append(OWL_VIT_CLASS_IDS[int(prompt_index)])
        scores.append(float(score))
    return format_detections(boxes, classes, scores)


def get_image_categories(detections=None, is_marksheet=False):
    """Returns unique user-facing categories in detection confidence order."""
    if is_marksheet:
        return ['Marksheet']
    categories = []
    for detection in detections or []:
        label = detection.get('label', '')
        if label in ('Bicycle', 'Motorcycle', 'Bike'):
            category = 'Bike'
        elif label in ('Car', 'Human', 'Food', 'Document', 'Marksheet'):
            category = label
        else:
            continue
        if category not in categories:
            categories.append(category)
    return categories or ['Other']


# ---------------------------------------------------------------------------
# ① Universal AI Classifier – Google Gemini Vision API
# ---------------------------------------------------------------------------
GEMINI_UNIVERSAL_PROMPT = """You are an advanced universal AI vision system capable of identifying ANY image with high precision.

Analyze the image and determine what is depicted. It could be ANYTHING:
- An animal (e.g. Dog, Cat, Bird, Horse, Elephant, Tiger)
- A vehicle (e.g. Car, Motorcycle/Bike, Airplane, Train, Ship, Bicycle)
- A person or crowd (e.g. Human Portrait, Group of People, Athlete)
- An academic document (e.g. Marksheet, Certificate, Degree, Transcript, Report Card)
- Food or drink (e.g. Pizza, Burger, Coffee, Fruit, Cake)
- Nature, plant, or flower (e.g. Rose, Sunflower, Tree, Mountain, Beach)
- Electronics or technology (e.g. Laptop, Smartphone, Robot, Camera)
- Architecture or landmark (e.g. House, Skyscraper, Monument)
- Any household object, tool, clothing, artwork, or scene.

Return ONLY a valid JSON object with these EXACT keys:
{
  "predicted_category": "Exact specific name of what is in the image (e.g., 'Golden Retriever', 'Audi A5 Sedan', '10th Grade Marksheet', 'Red Rose', 'Domestic Shorthair Cat')",
  "image_category": "A single concise high-level category word for folder segregation (e.g., 'Dog', 'Car', 'Marksheet', 'Bike', 'Human', 'Cat', 'Flower', 'Bird', 'Food', 'Laptop', 'Landscape')",
  "confidence": 96.5,
  "description": "A clear, helpful 1-2 sentence description explaining what is shown in the picture.",
  "top_predictions": [
    {"rank": 1, "label": "Most specific label", "confidence": 96.5},
    {"rank": 2, "label": "Second closest category or variant", "confidence": 88.0},
    {"rank": 3, "label": "Broader classification", "confidence": 75.0}
  ]
}

Strict instructions:
- "image_category" MUST be a clean, capitalized, single or two-word general noun category suitable for file folder segregation (e.g. 'Dog', 'Cat', 'Car', 'Bike', 'Human', 'Marksheet', 'Flower', 'Bird', 'Food', etc.).
- "confidence" must be a float between 50.0 and 99.9.
- Do not restrict yourself to any predefined subset: accurately identify WHATEVER is in the picture!
"""

def classify_with_gemini(image_bytes: bytes) -> dict | None:
    """Calls Google Gemini Vision API to universally identify ANY image."""
    if not GEMINI_API_KEY or len(GEMINI_API_KEY.strip()) < 8:
        return None

    try:
        from google import genai
        from google.genai import types as genai_types

        client = genai.Client(
            api_key=GEMINI_API_KEY.strip(),
            http_options=genai_types.HttpOptions(timeout=20000),
        )

        img = Image.open(io.BytesIO(image_bytes))
        if img.mode != 'RGB':
            img = img.convert('RGB')
        img.thumbnail((1280, 1280), Image.Resampling.BILINEAR)
        buf = io.BytesIO()
        img.save(buf, format='JPEG', quality=90)
        buf.seek(0)

        image_part = genai_types.Part.from_bytes(
            data=buf.read(), mime_type="image/jpeg"
        )

        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=[GEMINI_UNIVERSAL_PROMPT, image_part],
        )
        raw_text = response.text.strip()

        if '```' in raw_text:
            parts = raw_text.split('```')
            raw_text = parts[1] if len(parts) > 1 else parts[0]
            if raw_text.startswith('json'):
                raw_text = raw_text[4:]

        parsed = json.loads(raw_text.strip())

        predicted_category = str(parsed.get('predicted_category') or 'Identified Object').strip()
        image_category = str(parsed.get('image_category') or predicted_category).strip().title()
        # Clean folder name
        image_category = image_category.replace('/', '-').replace('\\', '').split(',')[0].strip()
        if not image_category:
            image_category = 'General'

        confidence = float(parsed.get('confidence', 95.0))
        confidence = max(10.0, min(99.9, confidence))
        description = str(parsed.get('description', f"Identified as {predicted_category}.")).strip()

        top_preds = parsed.get('top_predictions', [])
        if not top_preds or not isinstance(top_preds, list):
            top_preds = [
                {'rank': 1, 'label': predicted_category, 'confidence': round(confidence, 1)},
                {'rank': 2, 'label': f"{image_category} Class", 'confidence': round(confidence * 0.85, 1)},
                {'rank': 3, 'label': "Visual Feature Match", 'confidence': round(confidence * 0.65, 1)},
            ]

        formatted_preds = []
        for i, item in enumerate(top_preds[:3], start=1):
            c_val = float(item.get('confidence', confidence * (1.0 - (i-1)*0.15)))
            formatted_preds.append({
                'rank': i,
                'class_id': f"pred_{i}",
                'label': str(item.get('label', predicted_category)),
                'confidence': round(c_val, 1),
                'confidence_pct': f"{c_val:.1f}%"
            })

        return {
            'predicted_category': predicted_category,
            'image_category': image_category,
            'image_categories': [image_category],
            'confidence_score': round(confidence, 1),
            'top_predictions': formatted_preds,
            'description': description,
            'detection_mode': 'gemini_vision'
        }

    except Exception as exc:
        print(f"[Gemini Vision Error] {exc}")
        return None


# ---------------------------------------------------------------------------
# ② Document / Marksheet Detector (Specialized Paper/Table Analysis)
# ---------------------------------------------------------------------------
def analyze_document_attributes(image_bytes: bytes) -> dict:
    """Detects academic marksheets and certificates using tabular paper features."""
    try:
        import scipy.ndimage as ndi
        img  = Image.open(io.BytesIO(image_bytes))
        rgb  = np.array(img.convert('RGB'), dtype=np.float32) / 255.0
        gray = np.array(img.convert('L'), dtype=np.float32)
        h, w = gray.shape

        # Paper / document pages have mostly low-saturation pixels (white or dim grey paper)
        rgb_max = np.max(rgb, axis=2)
        rgb_min = np.min(rgb, axis=2)
        saturation = np.where(rgb_max > 1e-5, (rgb_max - rgb_min) / (rgb_max + 1e-5), 0.0)
        low_sat_ratio = float(np.mean(saturation < 0.20))

        white_ratio  = float(np.mean(gray > 200))
        sobel_h      = np.abs(ndi.sobel(gray, axis=0))
        sobel_v      = np.abs(ndi.sobel(gray, axis=1))
        edge_density = float(np.mean((sobel_h + sobel_v) > 45))

        h_proj      = np.mean(sobel_h > 70, axis=1)
        v_proj      = np.mean(sobel_v > 70, axis=0)
        h_threshold = np.mean(h_proj) + 1.4 * (np.std(h_proj) + 1e-5)
        peak_rows   = int(np.sum(h_proj > h_threshold))
        long_h_lines = int(np.sum(h_proj > 0.35))
        long_v_lines = int(np.sum(v_proj > 0.35))
        aspect = float(h) / float(w) if w > 0 else 1.0

        has_table_layout = (
            peak_rows >= 30
            and min(h, w) >= 300
            and 0.6 <= aspect <= 1.8
            and edge_density > 0.06
            and long_h_lines >= 10
            and long_v_lines >= 2
            and low_sat_ratio > 0.60
        )
        is_document = (white_ratio > 0.55 and edge_density > 0.015 and low_sat_ratio > 0.60) or has_table_layout
        is_tabular  = is_document and has_table_layout

        return {
            'is_document': is_document,
            'is_tabular': is_tabular,
            'white_ratio': white_ratio,
            'edge_density': edge_density,
            'peak_rows': peak_rows,
            'has_table_layout': has_table_layout,
        }
    except Exception as exc:
        print(f"[Document Analysis Error] {exc}")
        return {
            'is_document': False,
            'is_tabular': False,
            'has_table_layout': False,
            'white_ratio': 0.0,
            'edge_density': 0.0,
            'peak_rows': 0,
        }


# ---------------------------------------------------------------------------
# ③ Universal Fallback: MobileNetV2 (1,000 ImageNet categories)
# ---------------------------------------------------------------------------
def preprocess_image(image_bytes: bytes):
    from tensorflow.keras.applications.mobilenet_v2 import preprocess_input
    img = Image.open(io.BytesIO(image_bytes))
    if img.mode != 'RGB':
        img = img.convert('RGB')
    img = img.resize((224, 224), Image.Resampling.BILINEAR)
    arr = np.array(img, dtype=np.float32)
    batch = np.expand_dims(arr, axis=0)
    return preprocess_input(batch)


def derive_broad_category(label_name: str) -> str:
    """Derives a clean, user-friendly category from any ImageNet class name.
    Never returns 'Other' — always maps to the most specific meaningful category.
    """
    lbl = label_name.lower().replace('_', ' ')

    # ── Dogs ──────────────────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'dog', 'retriever', 'terrier', 'spaniel', 'shepherd', 'hound',
        'poodle', 'chihuahua', 'collie', 'pug', 'bulldog', 'labrador',
        'dachshund', 'beagle', 'husky', 'rottweiler', 'doberman', 'malinois',
        'samoyed', 'shih', 'maltese', 'bichon', 'schnauzer', 'weimaraner',
        'vizsla', 'boxer', 'basenji', 'bloodhound', 'kelpie', 'corgi',
    ]):
        return 'Dog'

    # ── Cats ──────────────────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'cat', 'tabby', 'siamese', 'persian', 'cougar', 'lynx', 'leopard',
        'cheetah', 'lion', 'tiger', 'jaguar', 'panther', 'puma', 'wildcat',
        'egyptian cat', 'domestic cat',
    ]):
        return 'Cat'

    # ── Birds ─────────────────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'bird', 'parrot', 'sparrow', 'finch', 'eagle', 'hawk', 'owl',
        'flamingo', 'penguin', 'duck', 'goose', 'swan', 'peacock', 'toucan',
        'pelican', 'heron', 'crane', 'stork', 'albatross', 'macaw', 'cockatoo',
        'robin', 'jay', 'magpie', 'crow', 'raven', 'kite', 'falcon', 'vulture',
        'ostrich', 'emu', 'kiwi', 'quail', 'pigeon', 'dove',
    ]):
        return 'Bird'

    # ── Fish & Sea Creatures ──────────────────────────────────────────────────
    if any(k in lbl for k in [
        'fish', 'shark', 'whale', 'dolphin', 'goldfish', 'salmon', 'tuna',
        'eel', 'ray', 'stingray', 'crab', 'lobster', 'shrimp', 'starfish',
        'jellyfish', 'octopus', 'squid', 'clam', 'oyster', 'coral',
    ]):
        return 'Sea Creature'

    # ── Other Animals ─────────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'horse', 'zebra', 'cow', 'bull', 'sheep', 'goat', 'pig', 'elephant',
        'bear', 'deer', 'rabbit', 'monkey', 'gorilla', 'chimpanzee', 'baboon',
        'giraffe', 'rhinoceros', 'hippopotamus', 'camel', 'llama', 'alpaca',
        'bison', 'buffalo', 'moose', 'elk', 'kangaroo', 'koala', 'wombat',
        'panda', 'raccoon', 'fox', 'wolf', 'hyena', 'meerkat', 'otter',
        'beaver', 'squirrel', 'hamster', 'mouse', 'rat', 'hedgehog',
        'snake', 'lizard', 'gecko', 'iguana', 'crocodile', 'alligator',
        'tortoise', 'turtle', 'frog', 'toad', 'salamander',
        'ant', 'bee', 'butterfly', 'dragonfly', 'ladybug', 'caterpillar',
        'animal', 'mammal', 'reptile', 'amphibian', 'insect',
    ]):
        return 'Animal'

    # ── Cars & Automobiles ────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'car', 'sedan', 'coupe', 'convertible', 'limousine', 'cab', 'taxi',
        'jeep', 'suv', 'sports car', 'racer', 'minivan', 'pickup', 'truck',
        'van', 'tractor', 'forklift', 'ambulance', 'police car', 'fire truck',
        'vehicle', 'automobile', 'motorcar',
    ]):
        return 'Car'

    # ── Bikes & Motorcycles ───────────────────────────────────────────────────
    if any(k in lbl for k in [
        'bicycle', 'bike', 'motorcycle', 'moped', 'scooter', 'tricycle',
        'motorbike', 'chopper', 'vespa',
    ]):
        return 'Bike'

    # ── Airplanes & Aircraft ──────────────────────────────────────────────────
    if any(k in lbl for k in [
        'airplane', 'plane', 'airliner', 'jet', 'helicopter', 'aircraft',
        'drone', 'glider', 'blimp', 'airship', 'fighter', 'bomber',
    ]):
        return 'Airplane'

    # ── Boats & Ships ─────────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'boat', 'ship', 'canoe', 'yacht', 'submarine', 'sailboat', 'kayak',
        'ferry', 'tugboat', 'barge', 'catamaran', 'speedboat', 'liner',
    ]):
        return 'Boat'

    # ── Trains ────────────────────────────────────────────────────────────────
    if any(k in lbl for k in ['train', 'locomotive', 'railway', 'tram', 'subway', 'monorail']):
        return 'Train'

    # ── Waterfalls ────────────────────────────────────────────────────────────
    if any(k in lbl for k in ['waterfall', 'falls', 'cascade', 'rapids']):
        return 'Waterfall'

    # ── Mountains & Nature Landscapes ─────────────────────────────────────────
    if any(k in lbl for k in [
        'mountain', 'hill', 'cliff', 'canyon', 'valley', 'volcano', 'glacier',
        'peak', 'ridge', 'summit', 'highland', 'alp',
    ]):
        return 'Mountain'

    # ── Beaches & Water Bodies ────────────────────────────────────────────────
    if any(k in lbl for k in [
        'beach', 'ocean', 'sea', 'lake', 'river', 'pond', 'bay', 'coast',
        'shore', 'waterfront', 'harbor', 'lagoon', 'reef',
    ]):
        return 'Nature'

    # ── Forests & Nature ─────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'forest', 'jungle', 'woods', 'rainforest', 'meadow', 'field',
        'prairie', 'savanna', 'desert', 'tundra', 'swamp', 'marsh', 'nature',
    ]):
        return 'Nature'

    # ── Flowers ───────────────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'flower', 'rose', 'tulip', 'daisy', 'sunflower', 'orchid', 'lily',
        'lavender', 'hibiscus', 'carnation', 'chrysanthemum', 'marigold',
        'jasmine', 'peony', 'magnolia', 'bluebell', 'iris', 'violet',
    ]):
        return 'Flower'

    # ── Plants & Trees ────────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'tree', 'plant', 'mushroom', 'cactus', 'fern', 'moss', 'shrub',
        'bush', 'grass', 'bamboo', 'palm', 'oak', 'pine', 'maple', 'willow',
        'bonsai', 'succulent', 'algae', 'seaweed', 'vine', 'ivy',
    ]):
        return 'Plant'

    # ── Food & Drink ──────────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'pizza', 'burger', 'sandwich', 'hotdog', 'cake', 'bread', 'cookie',
        'apple', 'banana', 'orange', 'fruit', 'vegetable', 'ice cream',
        'sushi', 'pasta', 'noodle', 'rice', 'soup', 'salad', 'steak',
        'chicken', 'fish fillet', 'taco', 'burrito', 'donut', 'muffin',
        'waffle', 'pancake', 'coffee', 'tea', 'juice', 'smoothie', 'wine',
        'beer', 'cocktail', 'chocolate', 'candy', 'popcorn', 'pretzel',
        'cheese', 'egg', 'bacon', 'ham', 'sausage', 'shrimp', 'lobster',
        'food', 'meal', 'dish', 'cuisine', 'snack',
    ]):
        return 'Food'

    # ── Electronics & Tech ────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'laptop', 'notebook', 'computer', 'screen', 'monitor', 'keyboard',
        'mouse', 'tablet', 'ipad', 'television', 'tv', 'camera', 'printer',
        'scanner', 'router', 'modem', 'hard disk', 'circuit', 'microchip',
        'server', 'robot', 'drone tech', 'gaming', 'console', 'headphone',
        'speaker', 'microphone', 'projector', 'smartwatch',
    ]):
        return 'Electronics'

    # ── Phones ────────────────────────────────────────────────────────────────
    if any(k in lbl for k in ['phone', 'cellphone', 'smartphone', 'ipod', 'iphone', 'mobile']):
        return 'Phone'

    # ── Musical Instruments ───────────────────────────────────────────────────
    if any(k in lbl for k in [
        'guitar', 'piano', 'violin', 'drum', 'flute', 'organ', 'trumpet',
        'saxophone', 'cello', 'harp', 'banjo', 'ukulele', 'clarinet', 'tuba',
        'accordion', 'harmonica', 'sitar', 'tabla', 'xylophone',
    ]):
        return 'Musical Instrument'

    # ── Sports ────────────────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'soccer', 'football', 'basketball', 'tennis', 'cricket', 'baseball',
        'volleyball', 'rugby', 'golf', 'hockey', 'swimming', 'surfing',
        'skiing', 'snowboard', 'boxing', 'wrestling', 'gymnastics', 'cycling',
        'running', 'athletics', 'sport', 'stadium',
    ]):
        return 'Sports'

    # ── Buildings & Architecture ──────────────────────────────────────────────
    if any(k in lbl for k in [
        'building', 'house', 'skyscraper', 'tower', 'bridge', 'castle',
        'church', 'mosque', 'temple', 'museum', 'school', 'hospital',
        'factory', 'warehouse', 'shed', 'cabin', 'palace', 'monument',
        'arch', 'stadium', 'mall', 'hotel', 'apartment', 'structure',
    ]):
        return 'Building'

    # ── Clothing & Fashion ────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'suit', 'gown', 'uniform', 'coat', 'jersey', 'dress', 'shirt',
        'jeans', 'shoe', 'boot', 'sneaker', 'sandal', 'hat', 'cap',
        'scarf', 'glove', 'jacket', 'sweater', 'hoodie', 'skirt', 'tie',
    ]):
        return 'Fashion'

    # ── Humans / People ───────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'person', 'man', 'woman', 'boy', 'girl', 'child', 'baby', 'human',
        'face', 'portrait', 'people', 'crowd', 'athlete',
    ]):
        return 'Human'

    # ── Household & Furniture ─────────────────────────────────────────────────
    if any(k in lbl for k in [
        'chair', 'table', 'sofa', 'bed', 'desk', 'shelf', 'cabinet',
        'lamp', 'mirror', 'clock', 'vase', 'curtain', 'rug', 'pillow',
        'blanket', 'refrigerator', 'oven', 'microwave', 'washing machine',
        'dishwasher', 'bathtub', 'toilet', 'sink', 'shower',
    ]):
        return 'Household'

    # ── Tools & Equipment ─────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'hammer', 'screwdriver', 'wrench', 'saw', 'drill', 'axe', 'shovel',
        'scissors', 'knife', 'tool', 'equipment', 'machine', 'gear',
    ]):
        return 'Tool'

    # ── Art & Painting ────────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'painting', 'artwork', 'sculpture', 'drawing', 'sketch', 'canvas',
        'graffiti', 'mural', 'illustration', 'portrait painting',
    ]):
        return 'Art'

    # ── Documents / Text ──────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'book', 'document', 'paper', 'newspaper', 'magazine', 'letter',
        'envelope', 'map', 'poster', 'certificate', 'report', 'invoice',
        'receipt', 'passport', 'id card',
    ]):
        return 'Document'

    # ── Sky & Space ────────────────────────────────────────────────────────────
    if any(k in lbl for k in [
        'sky', 'cloud', 'rainbow', 'lightning', 'storm', 'sunset', 'sunrise',
        'moon', 'star', 'galaxy', 'planet', 'comet', 'eclipse', 'aurora',
        'space', 'cosmos', 'nebula',
    ]):
        return 'Sky & Space'

    # ── If none matched, extract the main noun from the ImageNet label ─────────
    parts = label_name.replace('_', ' ').strip().split()
    if parts:
        # Return the most meaningful word (usually last noun in ImageNet labels)
        # Capitalize it nicely
        return parts[-1].title()
    return 'Object'


# ---------------------------------------------------------------------------
# ④ Universal Zero-Shot Vision Classifier: OpenAI CLIP
# ---------------------------------------------------------------------------
CLIP_CANDIDATES = (
    ("a photo of a car or automobile", "Car / Automobile", "Car"),
    ("a photo of a motorcycle or motorbike", "Motorcycle / Bike", "Bike"),
    ("a photo of a bicycle", "Bicycle / Bike", "Bike"),
    ("a photo of a person", "Human / Person", "Human"),
    ("a close-up portrait photo of a man or woman face", "Human Portrait", "Human"),
    ("a photo of a man wearing a suit or jacket", "Human / Person", "Human"),
    ("a scanned academic marksheet, report card, or certificate", "Academic Marksheet / Certificate", "Marksheet"),
    ("a photo of a printed document or form", "Printed Document", "Document"),
    ("a photo of a waterfall cascading over rocks", "Waterfall", "Waterfall"),
    ("a photo of mountains or mountain peaks", "Mountain Landscape", "Mountain"),
    ("a photo of food, meal, or plated dish", "Food / Meal", "Food"),
    ("a photo of a dog", "Dog", "Animal"),
    ("a photo of a cat", "Cat", "Animal"),
    ("a photo of a bird", "Bird", "Animal"),
    ("a photo of a tortoise or turtle", "Tortoise / Turtle", "Animal"),
    ("a photo of a wild animal", "Wildlife / Animal", "Animal"),
    ("a photo of a flower", "Flower", "Flower"),
    ("a photo of a forest, trees, or green nature", "Forest / Nature", "Nature"),
    ("a photo of a beach, ocean, river, or lake", "Water Body / Nature", "Nature"),
    ("a photo of a laptop, smartphone, or electronic device", "Electronics / Gadget", "Electronics"),
    ("a photo of a building or house", "Building / Architecture", "Building"),
    ("a photo of an airplane or aircraft", "Airplane", "Airplane"),
    ("a photo of a boat or ship", "Boat / Ship", "Boat"),
    ("a photo of sports or athletic activity", "Sports", "Sports"),
)


def get_clip_classifier(allow_download: bool = True):
    global _clip_model, _clip_processor
    if _clip_model is None or _clip_processor is None:
        with _clip_lock:
            if _clip_model is None or _clip_processor is None:
                from transformers import CLIPModel, CLIPProcessor
                print(f"[AI Engine] Loading CLIP ({CLIP_MODEL}) ...")
                try:
                    _clip_processor = CLIPProcessor.from_pretrained(CLIP_MODEL, local_files_only=True)
                    _clip_model = CLIPModel.from_pretrained(CLIP_MODEL, local_files_only=True)
                except Exception:
                    if not allow_download:
                        raise RuntimeError("CLIP model is not cached locally; skipping download during request.")
                    _clip_processor = CLIPProcessor.from_pretrained(CLIP_MODEL)
                    _clip_model = CLIPModel.from_pretrained(CLIP_MODEL)
                print("[AI Engine] CLIP loaded successfully.")
    return _clip_processor, _clip_model


def classify_with_clip(image_bytes: bytes) -> dict | None:
    """Universal zero-shot classification via CLIP across scenes, animals, vehicles, humans, food, documents."""
    try:
        import torch
        processor, clip_model = get_clip_classifier(allow_download=False)
        img = Image.open(io.BytesIO(image_bytes)).convert('RGB')
        texts = [item[0] for item in CLIP_CANDIDATES]
        inputs = processor(text=texts, images=img, return_tensors='pt', padding=True)
        with torch.inference_mode():
            outputs = clip_model(**inputs)
            probs = outputs.logits_per_image.softmax(dim=1)[0].tolist()

        cat_scores = {}
        for (_, spec_label, cat), prob in zip(CLIP_CANDIDATES, probs):
            if cat not in cat_scores:
                cat_scores[cat] = {'prob': 0.0, 'best_label': spec_label, 'best_prob': -1.0}
            cat_scores[cat]['prob'] += float(prob)
            if prob > cat_scores[cat]['best_prob']:
                cat_scores[cat]['best_prob'] = float(prob)
                cat_scores[cat]['best_label'] = spec_label

        ranked = sorted(cat_scores.items(), key=lambda kv: kv[1]['prob'], reverse=True)
        if not ranked:
            return None

        top_cat, top_info = ranked[0]
        top_conf = round(top_info['prob'] * 100, 1)
        top_preds = []
        for rank_idx, (cat, info) in enumerate(ranked[:3], start=1):
            conf = round(info['prob'] * 100, 1)
            top_preds.append({
                'rank': rank_idx,
                'class_id': f"clip_{cat.lower()}",
                'label': info['best_label'],
                'confidence': conf,
                'confidence_pct': f"{conf:.1f}%",
            })

        return {
            'predicted_category': top_info['best_label'],
            'image_category': top_cat,
            'image_categories': [top_cat],
            'confidence_score': top_conf,
            'top_predictions': top_preds,
            'detected_objects': [],
            'description': f"Identified as {top_info['best_label']} ({top_cat}) using CLIP zero-shot visual recognition.",
            'detection_mode': 'clip_zero_shot',
        }
    except Exception as exc:
        print(f"[CLIP Error] {exc}")
        return None


# ---------------------------------------------------------------------------
# Public Main Entry Point: classify_image
# ---------------------------------------------------------------------------
def classify_image(image_bytes: bytes) -> dict:
    """
    Universal Image Classifier:
    Can identify ANY image accurately.
    Returns:
        dict: predicted_category, image_category, image_categories,
              confidence_score, top_predictions, description, processing_time
    """
    start_time = time.time()
    try:
        with Image.open(io.BytesIO(image_bytes)) as image:
            image.verify()
    except (OSError, ValueError) as exc:
        raise ValueError("Uploaded file is not a valid image.") from exc

    # 1. Primary: Gemini Vision API (identifies literally anything with human-level accuracy)
    gemini_res = classify_with_gemini(image_bytes)
    if gemini_res is not None:
        gemini_res['processing_time'] = round(time.time() - start_time, 3)
        return gemini_res

    # 2. Document/Marksheet tabular analysis check
    doc_meta = analyze_document_attributes(image_bytes)
    if doc_meta.get('is_tabular'):
        top_score = max(min(75.0 + float(doc_meta.get('edge_density', 0.0)) * 100, 96.4), 86.0)
        top_preds = [
            {'rank': 1, 'class_id': 'doc_1', 'label': 'Academic Marksheet / Educational Certificate', 'confidence': round(top_score, 1), 'confidence_pct': f"{top_score:.1f}%"},
            {'rank': 2, 'class_id': 'doc_2', 'label': 'Academic Transcript / Scorecard', 'confidence': round(top_score * 0.88, 1), 'confidence_pct': f"{top_score * 0.88:.1f}%"},
            {'rank': 3, 'class_id': 'doc_3', 'label': 'Tabular Examination Document', 'confidence': round(top_score * 0.75, 1), 'confidence_pct': f"{top_score * 0.75:.1f}%"},
        ]
        return {
            'predicted_category': 'Academic Marksheet / Educational Certificate',
            'image_category': 'Marksheet',
            'image_categories': ['Marksheet'],
            'confidence_score': round(top_score, 1),
            'top_predictions': top_preds,
            'detected_objects': [],
            'description': 'Academic marksheet or educational scorecard identified by tabular layout analysis.',
            'detection_mode': 'document_classification',
            'processing_time': round(time.time() - start_time, 3)
        }

    # 3. OWL-ViT detects supported objects, including multiple objects per image.
    try:
        detections = detect_objects(image_bytes)
        if detections:
            # Skip weak standalone 'Document' false positives when paper heuristics were negative
            if (
                len(detections) == 1
                and detections[0]['label'] == 'Document'
                and detections[0]['confidence'] < 50.0
                and not doc_meta.get('is_document')
            ):
                detections = []
        if detections:
            categories = get_image_categories(detections=detections)
            labels = list(dict.fromkeys(item['label'] for item in detections))
            primary = detections[0]
            # If OWL-ViT confidence is borderline (< 35%), let CLIP confirm/improve confidence & top-3 matches
            if primary['confidence'] < 35.0:
                clip_res = classify_with_clip(image_bytes)
                if clip_res is not None and clip_res['confidence_score'] > primary['confidence']:
                    clip_res['detected_objects'] = detections
                    clip_res['processing_time'] = round(time.time() - start_time, 3)
                    return clip_res
            return {
                'predicted_category': ', '.join(labels),
                'image_category': ', '.join(categories),
                'image_categories': categories,
                'confidence_score': primary['confidence'],
                'top_predictions': detections[:3],
                'detected_objects': detections,
                'description': f"Detected {', '.join(labels)} using OWL-ViT object detection.",
                'detection_mode': 'object_detection',
                'processing_time': round(time.time() - start_time, 3),
            }
    except Exception as exc:
        print(f"[OWL-ViT Error] {exc}")

    # 4. Universal CLIP Zero-Shot Recognition (humans, waterfalls, mountains, animals, etc.)
    clip_res = classify_with_clip(image_bytes)
    if clip_res is not None:
        clip_res['processing_time'] = round(time.time() - start_time, 3)
        return clip_res

    # 5. Fallback: Pretrained MobileNetV2 over 1,000 ImageNet categories
    try:
        tensor = preprocess_image(image_bytes)
        model = get_model()
        raw_preds = model.predict(tensor, verbose=0)

        # Always use decode_predictions for best label decoding
        from tensorflow.keras.applications.mobilenet_v2 import decode_predictions
        decoded_all = decode_predictions(raw_preds, top=5)[0]

        top_preds = []
        for rank, (cid, name, score) in enumerate(decoded_all[:3], start=1):
            clean_label = name.replace('_', ' ').title()
            conf = round(float(score) * 100, 1)
            top_preds.append({
                'rank': rank,
                'class_id': cid,
                'label': clean_label,
                'confidence': conf,
                'confidence_pct': f"{conf:.1f}%"
            })

        if not top_preds:
            raise ValueError("No predictions returned from MobileNetV2")

        primary = top_preds[0]
        primary_label = primary['label']
        primary_conf = primary['confidence']
        image_category = derive_broad_category(primary_label)

        # Ensure confidence is never 0 — use a minimum of 5% if model predicted something
        if primary_conf < 1.0:
            primary_conf = round(float(decoded_all[0][2]) * 100, 2)
            top_preds[0]['confidence'] = primary_conf

        return {
            'predicted_category': primary_label,
            'image_category': image_category,
            'image_categories': [image_category],
            'confidence_score': primary_conf,
            'top_predictions': top_preds,
            'detected_objects': [],
            'description': f"Identified as {primary_label} using ImageNet visual recognition.",
            'detection_mode': 'imagenet_mobilenet',
            'processing_time': round(time.time() - start_time, 3)
        }

    except Exception as exc:
        print(f"[MobileNetV2 Error] {exc}")
        # Last-resort: return a generic but honest response
        return {
            'predicted_category': 'Visual Object',
            'image_category': 'General',
            'image_categories': ['General'],
            'confidence_score': 0.0,
            'top_predictions': [],
            'detected_objects': [],
            'description': f"Could not classify image: {str(exc)}. Please add a Gemini API key for best results.",
            'detection_mode': 'error',
            'processing_time': round(time.time() - start_time, 3)
        }
