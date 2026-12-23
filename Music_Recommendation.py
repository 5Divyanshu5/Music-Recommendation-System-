
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import pickle
import os
import requests

# --------------------------------------------------
# Flask application setup
# --------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")

app = Flask(
    __name__,
    static_folder=FRONTEND_DIR,
    static_url_path=""
)

CORS(app)


# --------------------------------------------------
# Load DataFrame
# --------------------------------------------------

DF_PATH = os.path.join(BASE_DIR, "df.pkl")

with open(DF_PATH, "rb") as f:
    df = pickle.load(f)


# --------------------------------------------------
# Download similarity.pkl from Hugging Face if needed
# --------------------------------------------------

SIMILARITY_URL = os.environ.get("SIMILARITY_URL")

if SIMILARITY_URL:
    SIM_PATH = "/tmp/similarity.pkl"

    if not os.path.exists(SIM_PATH):
        print("Downloading similarity model...")

        response = requests.get(
            SIMILARITY_URL,
            stream=True,
            timeout=(30, 600)
        )
        response.raise_for_status()

        with open(SIM_PATH, "wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)

        print("Similarity model downloaded successfully.")

else:
    # Local development
    SIM_PATH = os.path.join(BASE_DIR, "similarity.pkl")


# --------------------------------------------------
# Load similarity matrix
# --------------------------------------------------

if not os.path.exists(SIM_PATH):
    raise FileNotFoundError(
        "similarity.pkl not found. Set SIMILARITY_URL "
        "or place similarity.pkl in the project folder."
    )

print("Loading similarity matrix...")

with open(SIM_PATH, "rb") as f:
    similarity = pickle.load(f)

print("Similarity matrix loaded successfully.")


# --------------------------------------------------
# Validate model dimensions
# --------------------------------------------------

if len(similarity) != len(df):
    raise ValueError(
        f"Model mismatch: DataFrame has {len(df)} songs, "
        f"but similarity matrix has {len(similarity)} rows."
    )


# --------------------------------------------------
# Build song-to-index mapping
# --------------------------------------------------

song_to_index = {}

for idx, name in df["song"].items():
    key = str(name).strip().lower()

    if key not in song_to_index:
        song_to_index[key] = idx


# --------------------------------------------------
# Home route
# --------------------------------------------------

@app.route("/")
def index():
    return send_from_directory(FRONTEND_DIR, "index.html")


# --------------------------------------------------
# Get all songs
# --------------------------------------------------

@app.route("/api/songs", methods=["GET"])
def get_songs():

    songs = [
        {
            "song": str(row["song"]),
            "artist": str(row["artist"])
        }
        for _, row in df[["song", "artist"]].iterrows()
    ]

    return jsonify({
        "count": len(songs),
        "items": songs
    })


# --------------------------------------------------
# Song recommendation API
# --------------------------------------------------

@app.route("/api/recommend", methods=["GET"])
def recommend():

    song_query = (
        request.args.get("song") or ""
    ).strip().lower()

    if not song_query:
        return jsonify({
            "error": "Missing 'song' query parameter"
        }), 400

    idx = song_to_index.get(song_query)

    if idx is None:
        return jsonify({
            "error": "Song not found in sample list"
        }), 404

    # Get similarity scores
    distances = list(enumerate(similarity[idx]))

    # Sort by similarity score
    distances.sort(
        key=lambda x: x[1],
        reverse=True
    )

    recommendations = []

    for song_id, score in distances[1:6]:

        row = df.iloc[song_id]

        recommendations.append({
            "song": str(row["song"]),
            "artist": str(row["artist"]),
            "score": float(score)
        })

    return jsonify({
        "base": {
            "song": str(df.iloc[idx]["song"]),
            "artist": str(df.iloc[idx]["artist"])
        },
        "recommendations": recommendations
    })


# --------------------------------------------------
# Album artwork API (iTunes Search API)
# --------------------------------------------------

@app.route("/api/artwork", methods=["GET"])
def artwork():

    song = (
        request.args.get("song") or ""
    ).strip()

    artist = (
        request.args.get("artist") or ""
    ).strip()

    if not song:
        return jsonify({
            "error": "Missing 'song' query parameter"
        }), 400

    term = f"{song} {artist}".strip()

    try:

        response = requests.get(
            "https://itunes.apple.com/search",
            params={
                "term": term,
                "entity": "song",
                "limit": 1
            },
            timeout=8
        )

        response.raise_for_status()

        data = response.json()

        results = data.get("results", [])

        if not results:
            return jsonify({
                "image": None
            })

        artwork_url = (
            results[0].get("artworkUrl100")
            or results[0].get("artworkUrl60")
        )

        if artwork_url:
            artwork_url = (
                artwork_url
                .replace("100x100bb", "512x512bb")
                .replace("60x60bb", "512x512bb")
            )

        return jsonify({
            "image": artwork_url
        })

    except Exception as e:

        print("Artwork API error:", e)

        return jsonify({
            "image": None
        })


# --------------------------------------------------
# Run application
# --------------------------------------------------

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
