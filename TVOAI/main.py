from datetime import datetime
import os
import random
from configuration import setup_logs
from scripts import load_json, save_json, get_posts_for_trends, get_trends, clean_posts, video_moderator, watermark_detector, SafeVideo
from scripts.ffmpeg import download_video, generate_vertical_credit, generate_title_banner, compose_vertical_video



MAX_TRENDS = int(os.getenv("MAX_TRENDS", 20))
MAX_RESULTS = int(os.getenv("MAX_RESULTS", 20))
MIN_DURATION = float(os.getenv("MIN_DURATION", 10.0))
MAX_DURATION = float(os.getenv("MAX_DURATION", 15.0))


def run():
    data = get_trends(woe_id="116545", max_trends=MAX_TRENDS)

    save_json(data=data, file_path=r"/media/trends.json")

    trends = data.get('data')

    trend_names = [t['trend_name'] for t in trends]

    posts = get_posts_for_trends(trends=trend_names, max_results=MAX_RESULTS)

    save_json(data=posts, file_path=r"/media/posts.json")

    return clean_posts(posts=posts, min_duration=MIN_DURATION, max_duration=MAX_DURATION), trend_names

def process_files():

    data = load_json(file_path=r"/media/trends.json")

    trends = data.get('data')

    trend = random.choice(trends)['trend_name']

    posts = load_json(file_path=r"/media/posts.json")

    return clean_posts(posts=posts, min_duration=MIN_DURATION, max_duration=MAX_DURATION)


if __name__ == "__main__":
    os.makedirs("/media/assets", exist_ok=True)
    os.makedirs("/media/videos", exist_ok=True)
    os.makedirs("/media/videos/output", exist_ok=True)
    os.makedirs("/media/videos/flagged", exist_ok=True)
    os.makedirs("/media/videos/flagged/watermark", exist_ok=True)
    os.makedirs("/media/videos/flagged/unsafe", exist_ok=True)
    
    selected_posts, trend_names = run()

    print(f"Number of selected posts: {len(selected_posts)}, trends: {trend_names}")

    # Shuffle posts to avoid selecting the same ones in consecutive runs
    random.shuffle(selected_posts)
    
    safe_videos = []

    for post in selected_posts:
        selected = None
        video_path = None
        matched_trend = None
        media_url = post.get("media", {}).get("url")
        if not media_url:
            continue
            
        print(f"Downloading video from post {post['id']}...")
        temp_video_path = download_video(media_url, r"/media/videos")
        if not temp_video_path:
            continue
        # Perform watermark & credit detection
        print(f"Performing watermark & credit detection check on video: {temp_video_path}")
        watermark_status = watermark_detector.check_watermark(temp_video_path)
        if watermark_status["detected"]:
            print(f"Watermark/credit detected ({watermark_status['reason']}) for post {post['id']}. Moving video to flagged/watermark folder and trying next post...")
            if os.path.exists(temp_video_path):
                post["reasons"] = "Watermark detected"
                os.rename(temp_video_path, rf"/media/videos/flagged/watermark/{os.path.basename(temp_video_path)}")
                save_json(data=post, file_path=rf"/media/videos/flagged/watermark/{os.path.basename(temp_video_path)}.json")
            continue

        # Perform content moderation (NSFW + Violence)
        print(f"Performing visual moderation check on video: {temp_video_path}")
        safety_status = video_moderator.check_safety(temp_video_path)
        
        if not safety_status["safe"]:
            reasons = []
            if safety_status["nsfw"]:
                reasons.append("NSFW")
            if safety_status["violent"]:
                reasons.append("Violence/Gore")
            print(f"Unsafe content ({', '.join(reasons)}) detected for post {post['id']}. Moving video to flagged/unsafe folder and trying next post...")
            if os.path.exists(temp_video_path):
                post["reasons"] = reasons
                os.rename(temp_video_path, rf"/media/videos/flagged/unsafe/{os.path.basename(temp_video_path)}")
                save_json(data=post, file_path=rf"/media/videos/flagged/unsafe/{os.path.basename(temp_video_path)}.json")
            continue

        # Found a safe video!
        selected = post
        video_path = temp_video_path
        

        # Detect which trend was matched
        post_text = post.get("text", "").lower()
        for t in trend_names:
            if t.lower() in post_text or t.lower().replace("#", "") in post_text:
                matched_trend = t
                break
        if not matched_trend:
            matched_trend = random.choice(trend_names)
            
        safe_video = SafeVideo(
            trend=matched_trend,
            local_file=video_path,
            post_id=post.get("id"),
            author_id=post.get("author_id"),
            created_at=post.get("created_at"),
            text=post.get("text"),
            name=post.get("name"),
            username=post.get("username"),
            media_url=post.get("media", {}).get("url") if post.get("media") else None,
            duration_ms=post.get("duration_ms"),
            preview_image_url=post.get("preview_image_url")
        )
        safe_videos.append(safe_video)
        print(safe_video)

        if video_path:
            filename = os.path.basename(video_path)
            generate_vertical_credit(text="Fuente: Redes Sociales", output_path="/media/assets/credit.png")


            generate_title_banner(
                title=matched_trend,
                subtitle="TVOAI",
                color="#820081", 
                output_path="/media/assets/banner.png",
            )

            compose_vertical_video(
                video_path=video_path,
                credit_png_path="/media/assets/credit.png",
                logo_png_path="/media/assets/logo.png",
                banner_png_path="/media/assets/banner.png",
                output_path=rf"/media/videos/output/{filename}",
                banner_x=30,
            )
            save_json(data=safe_video, file_path=rf"/media/videos/output/{filename}.json")
    if(len (safe_videos) > 0):
        print(f"Found {len(safe_videos)} safe videos")
    else:
        print("No safe videos found")
