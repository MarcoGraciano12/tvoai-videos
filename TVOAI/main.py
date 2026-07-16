import os
import random
from configuration import setup_logs
from scripts import load_json, save_json, get_posts, get_trends, clean_posts, video_moderator, watermark_detector
from scripts.ffmpeg import download_video, generate_vertical_credit, generate_title_banner, compose_vertical_video



MAX_TRENDS = int(os.getenv("MAX_TRENDS", 20))
MAX_RESULTS = int(os.getenv("MAX_RESULTS", 20))
MIN_DURATION = float(os.getenv("MIN_DURATION", 10.0))
MAX_DURATION = float(os.getenv("MAX_DURATION", 15.0))


def run():
    data = get_trends(woe_id="116545", max_trends=MAX_TRENDS)

    save_json(data=data, file_path=r"/media/trends.json")

    trends = data.get('data')

    trend = random.choice(trends)['trend_name']

    posts = get_posts(trend=trend, max_results=MAX_RESULTS)

    save_json(data=posts, file_path=r"/media/posts.json")

    return clean_posts(posts=posts, min_duration=MIN_DURATION, max_duration=MAX_DURATION), trend

def process_files():

    data = load_json(file_path=r"/media/trends.json")

    trends = data.get('data')

    trend = random.choice(trends)['trend_name']

    posts = load_json(file_path=r"/media/posts.json")

    return clean_posts(posts=posts, min_duration=MIN_DURATION, max_duration=MAX_DURATION)


if __name__ == "__main__":
    
    selected_posts, trend = run()

    print(f"Number of selected posts: {len(selected_posts)}, trend: {trend}")

    # Shuffle posts to avoid selecting the same ones in consecutive runs
    random.shuffle(selected_posts)
    
    selected = None
    video_path = None

    for post in selected_posts:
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
            print(f"Watermark/credit detected ({watermark_status['reason']}) for post {post['id']}. Deleting video and trying next post...")
            if os.path.exists(temp_video_path):
                os.remove(temp_video_path)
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
            print(f"Unsafe content ({', '.join(reasons)}) detected for post {post['id']}. Deleting video and trying next post...")
            if os.path.exists(temp_video_path):
                os.remove(temp_video_path)
            continue

        # Found a safe video!
        selected = post
        video_path = temp_video_path
        break

    if not video_path:
        raise ValueError("No safe vertical video found among the selected posts.")

    filename = os.path.basename(video_path)
    os.makedirs("/media/assets", exist_ok=True)
    generate_vertical_credit(text="Fuente: Redes Sociales", output_path="/media/assets/credit.png")


    generate_title_banner(
        title=trend,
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
