from flask import Flask, request, jsonify
import os
import requests

app = Flask(__name__)

YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY")
YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
YOUTUBE_VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"


@app.post("/youtube_learning_videos")
def youtube_learning_videos():
    if not YOUTUBE_API_KEY:
        return jsonify({"error": "YOUTUBE_API_KEY not set in environment"}), 500

    data = request.get_json(force=True, silent=True) or {}
    query = (data.get("query") or "").strip()
    max_results = int(data.get("max_results") or 3)

    if not query:
        return jsonify({"error": "query is required"}), 400

    # 1️⃣ 先用 search 拿到一批 videoId
    search_params = {
        "key": YOUTUBE_API_KEY,
        "part": "snippet",
        "type": "video",
        "q": query,
        "maxResults": max_results
    }
    search_resp = requests.get(YOUTUBE_SEARCH_URL, params=search_params)
    if not search_resp.ok:
        return jsonify({
            "error": "youtube_search_failed",
            "status_code": search_resp.status_code,
            "detail": search_resp.text
        }), 502

    search_data = search_resp.json()
    items = search_data.get("items", [])
    video_ids = [
        item["id"]["videoId"]
        for item in items
        if item.get("id", {}).get("videoId")
    ]

    if not video_ids:
        return jsonify({
            "query": query,
            "count": 0,
            "videos": []
        })

    # 2️⃣ 再用 videos 接口拿详细信息（包括时长）
    videos_params = {
        "key": YOUTUBE_API_KEY,
        "part": "snippet,contentDetails",
        "id": ",".join(video_ids)
    }
    videos_resp = requests.get(YOUTUBE_VIDEOS_URL, params=videos_params)
    if not videos_resp.ok:
        return jsonify({
            "error": "youtube_videos_failed",
            "status_code": videos_resp.status_code,
            "detail": videos_resp.text
        }), 502

    videos_data = videos_resp.json()
    details_map = {item["id"]: item for item in videos_data.get("items", [])}

    result_videos = []
    for item in items:
        vid = item["id"]["videoId"]
        detail = details_map.get(vid)
        if not detail:
            continue

        snippet = detail["snippet"]
        content = detail["contentDetails"]

        result_videos.append({
            "title": snippet["title"],
            "url": f"https://www.youtube.com/watch?v={vid}",
            "channel": snippet["channelTitle"],
            # ISO8601 格式，例如 PT15M32S，后面你可以再格式化成人类可读
            "duration": content.get("duration", ""),
            "description": snippet.get("description", ""),
            "published_at": snippet.get("publishedAt", "")
        })

    return jsonify({
        "query": query,
        "count": len(result_videos),
        "videos": result_videos
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
