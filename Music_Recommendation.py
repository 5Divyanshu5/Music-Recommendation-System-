from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import pickle
import os
import requests


app = Flask(
    __name__,
    static_folder="frontend",
    static_url_path=""
)
CORS(app)


# Load precomputed data once at startup
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DF_PATH = os.path.join(BASE_DIR, "df.pkl")
SIM_PATH = os.path.join(BASE_DIR, "similarity.pkl")

with open(DF_PATH, "rb") as f:
    df = pickle.load(f)

with open(SIM_PATH, "rb") as f:
    similarity = pickle.load(f)


# Build song -> index mapping (first occurrence)
song_to_index = {}
for idx, name in df["song"].items():
    key = str(name).strip().lower()
    if key not in song_to_index:
        song_to_index[key] = idx


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/api/songs", methods=["GET"])
def get_songs():
    # Return all 5000 sample songs (song + artist)
    songs = [
        {"song": str(row["song"]), "artist": str(row["artist"]) }
        for _, row in df[["song", "artist"]].iterrows()
    ]
    return jsonify({"count": len(songs), "items": songs})


@app.route("/api/recommend", methods=["GET"])
def recommend():
    song_query = (request.args.get("song") or "").strip().lower()
    if not song_query:
        return jsonify({"error": "Missing 'song' query parameter"}), 400

    idx = song_to_index.get(song_query)
    if idx is None:
        # attempt exact case-sensitive match as fallback
        try:
            idx = df[df["song"] == request.args.get("song")].index[0]
        except Exception:
            return jsonify({"error": "Song not found in sample list"}), 404

    distances = list(enumerate(similarity[idx]))
    distances.sort(key=lambda x: x[1], reverse=True)

    top = []
    for s_id, score in distances[1:6]:  # skip self
        row = df.iloc[s_id]
        top.append({
            "song": str(row["song"]),
            "artist": str(row["artist"]),
            "score": float(score)
        })

    return jsonify({
        "base": {
            "song": str(df.iloc[idx]["song"]),
            "artist": str(df.iloc[idx]["artist"])
        },
        "recommendations": top
    })


@app.route("/api/artwork", methods=["GET"])
def artwork():
    """Return a best-effort album/track artwork URL using iTunes Search API.

    Query params:
      - song: song title
      - artist: artist name (optional but improves accuracy)
    """
    song = (request.args.get("song") or "").strip()
    artist = (request.args.get("artist") or "").strip()
    if not song:
        return jsonify({"error": "Missing 'song' query parameter"}), 400

    term = f"{song} {artist}".strip()
    try:
        resp = requests.get(
            "https://itunes.apple.com/search",
            params={"term": term, "entity": "song", "limit": 1},
            timeout=8
        )
        data = resp.json()
        results = data.get("results", [])
        if not results:
            return jsonify({"image": None})
        art = results[0].get("artworkUrl100") or results[0].get("artworkUrl60")
        if art:
            # upscale to higher resolution when possible
            art = art.replace("100x100bb", "512x512bb").replace("60x60bb", "512x512bb")
        return jsonify({"image": art})
    except Exception:
        return jsonify({"image": None})


if __name__ == "__main__":
    # Serve on http://127.0.0.1:5000/
    app.run(host="127.0.0.1", port=5000, debug=False)


