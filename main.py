"""
Main Entry Point for Bimanual Hand Tracking Pipeline
Production-ready CLI for Walrus Haulout Hackathon
"""
import argparse
import sys
import os
from pathlib import Path

from config.config import config
from pipeline import BimanualTrackingPipeline
from utils.video_utils import download_video_from_url, validate_video, get_video_info
from storage.walrus_client import WalrusStorageClient


# Task taxonomy
TASK_TAXONOMY = {
    'Household Chores': [
        'Opening a bottle', 'Closing a bottle', 'Pouring liquid', 'Stirring',
        'Cutting vegetables', 'Opening a jar', 'Using microwave', 'Loading dishwasher',
        'Wiping countertop', 'Folding clothes', 'Hanging clothes', 'Making bed',
        'Picking up object', 'Placing object', 'Stacking objects',
        'Opening drawer', 'Closing drawer', 'Opening door', 'Closing door'
    ],
    'Warehouse Operations': [
        'Picking item from shelf', 'Placing item in bin', 'Scanning barcode',
        'Sorting packages', 'Stacking boxes', 'Opening box', 'Placing item in box',
        'Sealing box', 'Applying tape', 'Labeling package'
    ],
    'Assembly Operations': [
        'Screwing bolt', 'Unscrewing bolt', 'Hammering nail', 'Using screwdriver',
        'Tightening clamp', 'Inserting part', 'Removing part', 'Aligning components',
        'Using wrench', 'Using pliers', 'Using drill'
    ],
    'Laboratory Tasks': [
        'Pipetting liquid', 'Opening vial', 'Closing vial', 'Mixing solution',
        'Transferring sample', 'Loading centrifuge'
    ],
    'Other': ['Custom task (specify in notes)']
}


def print_banner():
    """Print application banner"""
    print("\n" + "="*70)
    print("  BIMANUAL HAND TRACKING WITH WALRUS STORAGE")
    print("  Walrus Haulout Hackathon - AI x DATA Track")
    print("="*70 + "\n")


def get_task_annotations_interactive() -> dict:
    """Interactive task annotation"""
    print("📋 TASK ANNOTATION")
    print("-" * 70)
    
    # Category selection
    print("\nAvailable categories:")
    categories = list(TASK_TAXONOMY.keys())
    for i, cat in enumerate(categories, 1):
        print(f"  {i}. {cat}")
    
    while True:
        try:
            cat_idx = int(input("\nSelect category (number): ")) - 1
            if 0 <= cat_idx < len(categories):
                category = categories[cat_idx]
                break
            print("Invalid selection. Try again.")
        except ValueError:
            print("Please enter a number.")
    
    # Task selection
    print(f"\nAvailable tasks in '{category}':")
    tasks = TASK_TAXONOMY[category]
    for i, task in enumerate(tasks, 1):
        print(f"  {i}. {task}")
    
    while True:
        try:
            task_idx = int(input("\nSelect task (number): ")) - 1
            if 0 <= task_idx < len(tasks):
                task = tasks[task_idx]
                break
            print("Invalid selection. Try again.")
        except ValueError:
            print("Please enter a number.")
    
    # Custom task handling
    if 'custom' in task.lower():
        task = input("\nEnter custom task name: ").strip()
    
    # Optional notes
    notes = input("\nOptional notes (press Enter to skip): ").strip()
    
    # Generate task ID
    task_id = config.get_task_id(category, task)
    
    annotations = {
        'category': category,
        'task': task,
        'task_id': task_id,
        'notes': notes if notes else ''
    }
    
    print("\n✅ Task annotation complete!")
    print(f"   Category: {category}")
    print(f"   Task: {task}")
    print(f"   Task ID: {task_id}")
    
    return annotations


def get_video_path(args) -> str:
    """
    Get video path from various sources
    """
    if args.video:
        # Local file
        if not os.path.exists(args.video):
            print(f"❌ Error: Video file not found: {args.video}")
            sys.exit(1)
        
        if not validate_video(args.video):
            print(f"❌ Error: Invalid video file: {args.video}")
            sys.exit(1)
        
        # Copy to dataset
        video_name = Path(args.video).name
        dest_path = f"{config.DATASET_DIR}/videos/raw/{video_name}"
        
        if args.video != dest_path:
            import shutil
            shutil.copy(args.video, dest_path)
            print(f"📁 Copied video to: {dest_path}")
        
        return dest_path
    
    elif args.url:
        # Download from URL
        video_name = f"downloaded_{Path(args.url).name}"
        if not video_name.endswith(('.mp4', '.avi', '.mov', '.mkv')):
            video_name += '.mp4'
        
        dest_path = f"{config.DATASET_DIR}/videos/raw/{video_name}"
        
        if download_video_from_url(args.url, dest_path):
            return dest_path
        else:
            print(f"❌ Error: Failed to download video from URL")
            sys.exit(1)
    
    elif args.walrus_blob:
        # Download from Walrus
        print(f"📥 Downloading from Walrus...")
        print(f"   Blob ID: {args.walrus_blob}")
        
        client = WalrusStorageClient(config.WALRUS_PUBLISHER, config.WALRUS_AGGREGATOR)
        
        video_name = f"walrus_{args.walrus_blob[:8]}.mp4"
        dest_path = f"{config.DATASET_DIR}/videos/raw/{video_name}"
        
        if client.download_blob(args.walrus_blob, dest_path):
            if validate_video(dest_path):
                return dest_path
            else:
                print(f"❌ Error: Downloaded file is not a valid video")
                os.remove(dest_path)
                sys.exit(1)
        else:
            print(f"❌ Error: Failed to download from Walrus")
            sys.exit(1)
    
    else:
        print("❌ Error: No video source specified")
        print("   Use --video, --url, or --walrus-blob")
        sys.exit(1)


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='Bimanual Hand Tracking Pipeline')
    
    # Video source options (mutually exclusive)
    video_group = parser.add_mutually_exclusive_group()
    video_group.add_argument('--video', type=str, help='Path to local video file')
    video_group.add_argument('--url', type=str, help='URL to download video from')
    video_group.add_argument('--walrus-blob', type=str, help='Walrus blob ID')
    
    # Task annotation options
    parser.add_argument('--category', type=str, help='Task category')
    parser.add_argument('--task', type=str, help='Specific task name')
    parser.add_argument('--notes', type=str, default='', help='Optional notes')
    parser.add_argument('--interactive', action='store_true', help='Interactive mode')
    
    # Pipeline options
    parser.add_argument('--no-walrus', action='store_true', help='Skip Walrus upload')
    parser.add_argument('--recipient', type=str, help='Sui wallet address for Marketplace listing') # <--- ADDED THIS
    
    args = parser.parse_args()
    
    # Check if any video source specified
    if not (args.video or args.url or args.walrus_blob):
        if args.interactive:
            print("\n📹 VIDEO INPUT")
            print("-" * 70)
            print("1. Local file")
            print("2. URL")
            print("3. Walrus blob ID")
            
            choice = input("\nSelect input method (1-3): ").strip()
            
            if choice == '1':
                args.video = input("Enter video file path: ").strip()
            elif choice == '2':
                args.url = input("Enter video URL: ").strip()
            elif choice == '3':
                args.walrus_blob = input("Enter Walrus blob ID: ").strip()
            else:
                print("❌ Invalid choice")
                sys.exit(1)
        else:
            parser.print_help()
            sys.exit(1)
    
    # Print banner
    print_banner()
    
    # Get video path
    print("📹 VIDEO INPUT")
    print("-" * 70)
    video_path = get_video_path(args)
    
    # Get task annotations
    print("\n")
    if args.interactive or not (args.category and args.task):
        task_annotations = get_task_annotations_interactive()
    else:
        task_annotations = {
            'category': args.category,
            'task': args.task,
            'task_id': config.get_task_id(args.category, args.task),
            'notes': args.notes
        }
    
    # --- NEW: GET WALLET ADDRESS ---
    recipient_address = args.recipient
    if not recipient_address and args.interactive:
        print("\n💰 MARKETPLACE LISTING")
        print("-" * 70)
        print("Enter your Sui Wallet Address to list this dataset on the Marketplace.")
        print("This address will receive payments when others buy your data.")
        recipient_address = input("\nSui Address (0x...): ").strip()
    
    if not recipient_address and not args.no_walrus:
        print("\n⚠️  WARNING: No wallet address provided. Stage 12 (Marketplace Listing) will be skipped.")
    # -------------------------------

    # Initialize pipeline
    print("\n")
    pipeline = BimanualTrackingPipeline(config)
    
    # Run pipeline
    upload_to_walrus = not args.no_walrus
    results = pipeline.run(
        video_path, 
        task_annotations, 
        upload_to_walrus, 
        recipient_address # <--- PASS IT HERE
    )
    
    # Print final results
    print("\n" + "="*70)
    print("📊 FINAL RESULTS")
    print("="*70)
    
    print(f"\n🎯 Task: {task_annotations['task']}")
    print(f"📦 Quality Score: {results['quality_report']['quality_score']:.1f}/100")
    
    if results.get('walrus_manifest'):
        print(f"\n🌐 Walrus Storage:")
        print(f"   Blob ID: {results['walrus_manifest'].get('archive_blob_id', 'N/A')}")
    
    print("\n✅ Processing complete!")
    print("="*70 + "\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Pipeline interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)