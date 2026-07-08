import os
import random
from configuration import setup_logs
from scripts import load_json, save_json, get_posts, get_trends, clean_posts
from scripts.ffmpeg import download_video, generate_vertical_credit, generate_title_banner, compose_vertical_video

def run():
    data = get_trends(woe_id="116545", max_trends=20)

    save_json(data=data, file_path=r"/media/trends.json")

    trends = data.get('data')

    trend = random.choice(trends)['trend_name']

    posts = get_posts(trend=trend, max_results=20)

    save_json(data=posts, file_path=r"/media/posts.json")

    return clean_posts(posts=posts, min_duration=10, max_duration=25), trend

def process_files():

    data = load_json(file_path=r"/media/trends.json")

    trends = data.get('data')

    trend = random.choice(trends)['trend_name']

    posts = load_json(file_path=r"/media/posts.json")

    return clean_posts(posts=posts, min_duration=10, max_duration=15)


if __name__ == "__main__":
    
    
    selected_posts, trend = run()

    print(f"Number of selected posts: {len(selected_posts)}, trend: {trend}")

    selected = random.choice(selected_posts)

    


    video_path = download_video(selected["media"]["url"], r"/media/videos")
    filename = os.path.basename(video_path)
    # generate_vertical_credit(text="Fuente: Redes Sociales", output_path="/media/assets/credit.png")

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