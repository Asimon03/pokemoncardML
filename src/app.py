"""Backend for our CSI 4999 Pokemon Card Info App.

Start it with: py app.py
"""

import os
import re
from io import BytesIO
from pathlib import Path

import requests
from pymongo import MongoClient
from flask import Flask, jsonify, request, send_from_directory
from PIL import Image, UnidentifiedImageError
import json
import numpy as np
from embed import embed_images
from match_embed import find_matches

# Set up the website and Pokemon card API
PROJECT_FOLDER = Path(__file__).resolve().parent.parent
app = Flask(__name__, static_folder=str(PROJECT_FOLDER / 'frontend'), static_url_path='')
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024
API_URL = os.getenv('TCGDEX_BASE', 'https://api.tcgdex.net/v2/en').rstrip('/')


@app.get('/')
def homepage():
    # Open the main website
    return send_from_directory(app.static_folder, 'index.html')


@app.get('/api/health')
def health():
    # Check if the backend is running
    return jsonify(status='ok', recognition_configured=bool(os.getenv('MONGODB_URI')), data_provider='MongoDB')


def get_card_data(path, params=None):
    # Get Pokemon card information from TCGdex
    try:
        response = requests.get(f'{API_URL}{path}', params=params, timeout=12)
        if response.status_code == 404:
            return None, 'not_found'
        response.raise_for_status()
        return response.json(), None
    except (requests.RequestException, ValueError):
        return None, 'unavailable'


def format_card(card):
    # Organize the card information for the website
    card_set = card.get('set') or {}
    image_link = card.get('image')

    return {
        'id': card.get('id'),
        'name': card.get('name') or 'Unknown',
        'set': card_set.get('name') or 'Unknown',
        'number': card.get('localId') or 'Unknown',
        'rarity': card.get('rarity') or 'Unknown',
        'image': f'{image_link}/high.webp' if image_link else None,
    }


def find_card_by_id(card_id):
    # Find a card using its ID
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', card_id):
        return jsonify(error='Invalid card ID.'), 400

    card, error = get_card_data('/cards/' + card_id)

    if error == 'not_found':
        return jsonify(error='Card not found in the database.'), 404

    if error:
        return jsonify(error='Card data provider is unavailable.'), 502

    return jsonify(format_card(card)), 200


@app.get('/api/cards/<card_id>')
def get_card(card_id):
    # Get information about one specific card
    return find_card_by_id(card_id)


@app.get('/api/cards/search')
def search_cards():
    # Search for Pokemon cards by name
    name = (request.args.get('name') or '').strip()

    if not (1 <= len(name) <= 60) or not all(c.isalnum() or c in ' -' for c in name):
        return jsonify(error='Provide a valid card name (1–60 characters).'), 400

    cards, error = get_card_data('/cards', params={'name': name})

    if error:
        return jsonify(error='Card data provider is unavailable.'), 502

    # Show up to 30 matching cards
    return jsonify(cards=[{
        'id': card.get('id'),
        'name': card.get('name'),
        'image': card.get('image'),
    } for card in cards[:30]])

def load_db_data():
    client = MongoClient("mongodb+srv://asimon2_db_user:EfHVdjfRcE54pybM@cluster0.bkehau0.mongodb.net/")

    db = client["pokemon_db"]
    collection = db["cards"]

    card_ids = []
    embeddings = []

    for card in collection.find(
        {"embedding": {"$exists": True}},
        {"id": 1, "embedding": 1}
    ):
        card_ids.append(card["id"])
        embeddings.append(card["embedding"])

    db_embs = np.array(embeddings, dtype=np.float32)

    return card_ids, db_embs


def recognize_card(image):
    query_emb = embed_images([image])[0]

    card_ids, db_embs = load_db_data()
    
    # Alex, db_embs is the same as db_embs in match_embed.py
    # you have to read every embedding from the database, and put in a numpy matrix
    # id recommend writing a function that does it, also delete this comment when you fill it in here 
    matches = find_matches(query_emb, db_embs, k=1)

    index, score = matches[0]
    if score < 0.7:
        return None

    # so index will be the index of that card that is the highest match
    # will need to switch from being an index to being the actual card 
    # because identify() (below func) uses this function  
    return card_ids[index]


@app.post('/identify')
@app.post('/api/cards/identify')
def identify():
    # Receive a Pokemon card image from the website
    uploaded = request.files.get('image')

    if uploaded is None or not uploaded.filename:
        return jsonify(error='Please upload a card image using the "image" field.'), 400

    # Make sure the uploaded picture is valid
    try:
        image_bytes = uploaded.read()

        with Image.open(BytesIO(image_bytes)) as test_image:
            test_image.verify()

        with Image.open(BytesIO(image_bytes)) as opened_image:
            if opened_image.width * opened_image.height > 24_000_000:
                return jsonify(error='Image dimensions exceed the allowed limit.'), 400

            image = opened_image.convert('RGB')

    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return jsonify(error='Uploaded file is not a valid image.'), 400

    # Find the closest match using Kyle's code and our team's database
    try:
        card = recognize_card(image)
    except Exception as error:
        app.logger.warning("Recognition could not run: %s", type(error).__name__)
        return jsonify(error="Database recognition is not ready. Check the setup instructions."), 503

    if card is None:
        return jsonify(error="No close enough card match was found."), 422

    # Show the card information from the database
    card_set = card.get("set_name") or card.get("set") or "Unknown"
    if isinstance(card_set, dict):
        card_set = card_set.get("name") or "Unknown"
    card_id = card.get("id")
    number = card.get("number") or card.get("localId")
    if not number and isinstance(card_id, str) and "-" in card_id:
        number = card_id.rsplit("-", 1)[-1]
    return jsonify({
        "id": card_id,
        "name": card.get("name") or "Unknown",
        "set": card_set,
        "number": number or "Unknown",
        "rarity": card.get("rarity") or "Unknown",
        "similarity": card.get("similarity"),
        "note": "Closest match in the team's card database; accuracy is not guaranteed.",
    })


@app.errorhandler(413)
def too_large(error):
    # Show a message if the image is too big
    return jsonify(error='Image is too large. Maximum size is 8 MB.'), 413


if __name__ == '__main__':
    print('Starting Pokemon Card Info App...')
    print('Open http://127.0.0.1:5000 in your browser')
    app.run(host='127.0.0.1', port=5000, debug=False)