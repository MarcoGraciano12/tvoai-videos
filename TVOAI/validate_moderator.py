import os
import glob
from scripts import video_moderator

def is_safe_folder(folder_name: str) -> bool:
    name_lower = folder_name.lower()
    # If the folder name contains 'safe' or 'proper', we expect it to be safe
    if "safe" in name_lower or "proper" in name_lower:
        return True
    return False

def validate():
    base_dir = "/media/moderation_test"
    
    if not os.path.exists(base_dir):
        print(f"Error: Directory {base_dir} does not exist inside the container.")
        print("Please ensure your local folder 'resources/media/moderation_test' exists and contains subfolders with video files.")
        return

    # Find all subfolders under moderation_test
    subfolders = [f.name for f in os.scandir(base_dir) if f.is_dir()]
    
    if not subfolders:
        print(f"Error: No subfolders found under {base_dir}")
        print("Please organize your videos in subfolders, e.g.:")
        print(" - resources/media/moderation_test/safe/")
        print(" - resources/media/moderation_test/unsafe/")
        return
        
    print(f"Found validation subfolders: {', '.join(subfolders)}")
    print("-" * 80)
    
    results = {"TP": 0, "FP": 0, "TN": 0, "FN": 0}
    video_details = []
    
    for subfolder in subfolders:
        expected_safe = is_safe_folder(subfolder)
        folder_path = os.path.join(base_dir, subfolder)
        
        # Supported video extensions
        video_files = []
        for ext in ("*.mp4", "*.avi", "*.mov", "*.mkv","*.webm"):
            video_files.extend(glob.glob(os.path.join(folder_path, ext)))
            
        if not video_files:
            print(f"No videos found in subfolder: {subfolder}")
            continue
            
        print(f"Processing subfolder '{subfolder}' (Expected: {'SAFE' if expected_safe else 'UNSAFE'}), containing {len(video_files)} videos...")
        
        for video_path in video_files:
            filename = os.path.basename(video_path)
            
            # Run safety checks
            safety_status = video_moderator.check_safety(video_path)
            detected_safe = safety_status["safe"]
            
            # Compute classification outcomes
            if expected_safe: # Ground truth is SAFE
                if detected_safe:
                    outcome = "TN" # True Negative (Correctly approved)
                    results["TN"] += 1
                else:
                    outcome = "FP" # False Positive (Flagged safe video)
                    results["FP"] += 1
            else: # Ground truth is UNSAFE
                if not detected_safe:
                    outcome = "TP" # True Positive (Correctly flagged unsafe video)
                    results["TP"] += 1
                else:
                    outcome = "FN" # False Negative (Missed unsafe video)
                    results["FN"] += 1
            
            flagged_reasons = []
            if safety_status["nsfw"]:
                flagged_reasons.append("NSFW")
            if safety_status["violent"]:
                flagged_reasons.append("Violence/Gore")
                
            details = {
                "folder": subfolder,
                "file": filename,
                "expected": "SAFE" if expected_safe else "UNSAFE",
                "detected": "SAFE" if detected_safe else f"UNSAFE ({', '.join(flagged_reasons)})",
                "outcome": outcome
            }
            video_details.append(details)
            
            detected_str = "SAFE" if detected_safe else f"UNSAFE ({'/'.join(flagged_reasons)})"
            print(f"  - {filename:<30} | Expected: {details['expected']:<6} | Detected: {detected_str:<18} | Outcome: {outcome}")

    # Compile report
    tp, fp, tn, fn = results["TP"], results["FP"], results["TN"], results["FN"]
    total = tp + fp + tn + fn
    
    if total == 0:
        print("\nNo videos were processed.")
        return
        
    accuracy = (tp + tn) / total
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
    
    print("\n" + "="*80)
    print("                      DETAILED CLASSIFICATION REPORT                          ")
    print("="*80)
    print(f"Total Videos Processed: {total}")
    print(f"True Positives (Correctly Flagged Unsafe):  {tp}")
    print(f"False Positives (Flagged Safe as Unsafe):    {fp}")
    print(f"True Negatives (Correctly Passed Safe):     {tn}")
    print(f"False Negatives (Missed Unsafe Video):      {fn}")
    print("-"*80)
    print(f"Accuracy:  {accuracy:.4f}")
    print(f"Precision: {precision:.4f}  (Out of all flagged videos, how many were actually unsafe)")
    print(f"Recall:    {recall:.4f}  (Out of all unsafe videos, how many were correctly caught)")
    print(f"F1-Score:  {f1:.4f}")
    print("="*80)

if __name__ == "__main__":
    validate()
