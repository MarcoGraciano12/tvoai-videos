import os
import sys
import argparse
from scripts import video_moderator

def main():
    parser = argparse.ArgumentParser(description="Test VideoModerator on a custom video to validate NSFW and Violence detection.")
    parser.add_argument("video_file", nargs="?", default="test_video.mp4",
                        help="Filename of the video located in resources/media/ (e.g. test_video.mp4)")
    parser.add_argument("--nsfw-threshold", type=float, default=None,
                        help="NSFW score threshold. Defaults to NSFW_THRESHOLD env var or 0.6.")
    parser.add_argument("--violence-threshold", type=float, default=None,
                        help="Violence score threshold. Defaults to VIOLENCE_THRESHOLD env var or 0.6.")
    
    args = parser.parse_args()
    
    # Locate video inside container's /media directory (corresponds to resources/media/ on the host)
    video_path = os.path.join("/media", args.video_file)
    
    if not os.path.exists(video_path):
        print(f"Error: Video file not found at {video_path}")
        print("Please place the video in your local resources/media/ folder and try again.")
        sys.exit(1)
        
    nsfw_threshold = args.nsfw_threshold
    if nsfw_threshold is None:
        nsfw_threshold = float(os.getenv("NSFW_THRESHOLD", "0.6"))
        
    violence_threshold = args.violence_threshold
    if violence_threshold is None:
        violence_threshold = float(os.getenv("VIOLENCE_THRESHOLD", "0.6"))
        
    print(f"Loading video: {video_path}")
    print(f"Using NSFW threshold: {nsfw_threshold}")
    print(f"Using Violence threshold: {violence_threshold}")
    
    # Extract frames using the exact logic
    frames = video_moderator.extract_frames(video_path)
    if not frames:
        print("Error: No frames could be extracted from the video.")
        sys.exit(1)
        
    print(f"Extracted {len(frames)} frames. Starting classification...")
    print("-" * 80)
    print(f"{'Frame':<8} | {'NSFW Score':<12} | {'NSFW Status':<12} | {'Violence Score':<15} | {'Violence Status':<15}")
    print("-" * 80)
    
    any_nsfw = False
    any_violence = False
    
    for i, frame in enumerate(frames):
        # Run NSFW classification
        nsfw_results = video_moderator.nsfw_classifier(frame)
        nsfw_score = 0.0
        for res in nsfw_results:
            if res["label"].lower() == "nsfw":
                nsfw_score = res["score"]
                break
        
        # Run Violence classification
        violence_results = video_moderator.violence_classifier(frame)
        violence_score = 0.0
        for res in violence_results:
            if res["label"].lower() == "unsafe":
                violence_score = res["score"]
                break

                
        nsfw_status = "FLAGGED" if nsfw_score > nsfw_threshold else "SAFE"
        violence_status = "FLAGGED" if violence_score > violence_threshold else "SAFE"
        
        if nsfw_score > nsfw_threshold:
            any_nsfw = True
        if violence_score > violence_threshold:
            any_violence = True
            
        print(f"{i:03d}      | {nsfw_score:.4f}       | {nsfw_status:<12} | {violence_score:.4f}         | {violence_status:<15}")
        
    print("-" * 80)
    print("SUMMARY RESULTS:")
    print(f"- NSFW/Nudity detected: {any_nsfw}")
    print(f"- Violence/Gore detected: {any_violence}")
    
    if any_nsfw or any_violence:
        print("RESULT: Video is UNSAFE and will be discarded.")
    else:
        print("RESULT: Video is SAFE and approved for composition.")

if __name__ == "__main__":
    main()
