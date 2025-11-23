"""
Main Pipeline Orchestrator
Coordinates all pipeline stages including Seal Encryption and Walrus Storage
"""
import os
import subprocess
import uuid
from pathlib import Path
from typing import Dict
import time

# Import core components
from core.tracker import EnhancedBimanualHandTracker
from core.feature_extractor import EgocentricFeatureExtractor
from core.coordinate_transformer import EgocentricCoordinateTransformer
from core.quality_analyzer import QualityAnalyzer
from core.sui_minter import SuiMinter 

# Import visualization and export
from visualization.visualizer import BimanualVisualizer
from export.exporter import DatasetExporter
from storage.walrus_client import WalrusDatasetUploader


class BimanualTrackingPipeline:
    """Orchestrates the complete bimanual tracking pipeline with Privacy features"""
    
    def __init__(self, config):
        self.config = config
        self.tracker = EnhancedBimanualHandTracker(config)
        self.feature_extractor = EgocentricFeatureExtractor(config)
        self.transformer = EgocentricCoordinateTransformer(config)
        self.quality_analyzer = QualityAnalyzer(config)
        self.visualizer = BimanualVisualizer(config)
        self.exporter = DatasetExporter(config)
        self.walrus_uploader = WalrusDatasetUploader(config)
        self.sui_minter = SuiMinter(config)
    
    def run(
        self, 
        video_path: str, 
        task_annotations: Dict,
        upload_to_walrus: bool = True,
        recipient_address: str = None 
    ) -> Dict:
        print("\n" + "="*70)
        print("PERCEPTA: PRIVACY-PRESERVING KINEMATIC PIPELINE")
        print("="*70)
        
        print(f"\n🎯 Task: {task_annotations['task']}")
        print(f"📂 Category: {task_annotations['category']}")
        print(f"🏷️  Task ID: {task_annotations['task_id']}\n")
        
        video_name = Path(video_path).name
        
        # STAGES 1-9 (Perception) - Kept concise for brevity, logic remains same
        print("STAGE 1: Bimanual Hand Tracking")
        tracking_data, tracking_metrics = self.tracker.process_video(video_path)
        
        print("\nSTAGE 2: Feature Extraction")
        features = self.feature_extractor.extract_features(tracking_data)
        
        print("\nSTAGE 3: Coordinate Transformation")
        actions = self.transformer.transform_to_robot_space(features)
        
        print("\nSTAGE 4: Interpolation")
        actions_interpolated = self.transformer.interpolate_missing_frames(actions)
        
        print("\nSTAGE 5: Trajectory Smoothing")
        actions_smoothed = self.transformer.smooth_actions(actions_interpolated)
        
        print("\nSTAGE 6: Quality Analysis")
        quality_report = self.quality_analyzer.analyze_quality(actions_smoothed, tracking_metrics)
        
        print("\nSTAGE 7: Data Export")
        data_array, df = self.exporter.export_bimanual_actions(actions_smoothed, video_name, task_annotations, self.config.DATASET_DIR)
        
        print("\nSTAGE 8: Metadata Export")
        metadata = self.exporter.export_metadata(video_name, task_annotations, tracking_metrics, quality_report, self.config.DATASET_DIR)
        
        print("\nSTAGE 9: Visualization")
        task_id = task_annotations['task_id']
        base_name = Path(video_name).stem
        annotated_video_path = f"{self.config.DATASET_DIR}/videos/annotated/{task_id}_{base_name}_annotated.mp4"
        trajectory_plot_path = f"{self.config.OUTPUT_DIR}/{task_id}_{base_name}_trajectories.png"
        self.visualizer.create_annotated_video(video_path, tracking_data, annotated_video_path)
        self.visualizer.plot_bimanual_trajectories(actions_smoothed, trajectory_plot_path)
        
        # STAGE 10: ENCRYPTION
        walrus_manifest = None
        sui_listing_id = None # Variable to store the real object ID
        
        if upload_to_walrus:
            print("\nSTAGE 10: Seal Encryption (Data Privacy)")
            
            raw_archive_path = self.walrus_uploader.create_dataset_archive(task_id, base_name, task_annotations)
            listing_scope_id = "0x" + uuid.uuid4().hex
            encrypted_archive_path = raw_archive_path + ".enc"
            bridge_script_path = "utils/encrypt_bridge.ts"
            
            print(f"🔐 Generating Encryption Scope: {listing_scope_id}")
            
            try:
                cmd = ["npx", "ts-node", bridge_script_path, self.config.SUI_PACKAGE_ID, listing_scope_id, raw_archive_path, encrypted_archive_path]
                process = subprocess.run(cmd, check=True, capture_output=True, text=True)
                print(process.stdout)
                print(f"✅ Encryption Successful")
            except subprocess.CalledProcessError as e:
                print(f"❌ Encryption Failed: {e.stderr}")
                return {'error': 'Encryption failed'}

            # STAGE 11: WALRUS
            print("\nSTAGE 11: Upload Encrypted Data to Walrus")
            try:
                upload_result = self.walrus_uploader.client.upload_blob(encrypted_archive_path, epochs=self.config.WALRUS_EPOCHS)
                
                walrus_manifest = {
                    'version': '2.0-encrypted',
                    'dataset_name': f"{task_id}_{base_name}",
                    'task_id': task_id,
                    'encryption_scope': listing_scope_id,
                    'storage_backend': 'walrus_testnet',
                    'archive_blob_id': upload_result['blob_id'],
                    'archive_access_url': upload_result['access_url']
                }
                print(f"✅ Encrypted Blob ID: {walrus_manifest['archive_blob_id']}")
            except Exception as e:
                print(f"❌ Upload Failed: {e}")
                return {'error': 'Upload failed'}

            # STAGE 12: SUI MARKETPLACE
            if walrus_manifest and recipient_address:
                print("\nSTAGE 12: Listing on Percepta Marketplace (Sui)")
                try:
                    final_price = 0
                    # FIX: Capture the returned Object ID
                    sui_listing_id = self.sui_minter.list_dataset(
                        name=f"{task_annotations['task']} ({task_id})",
                        blob_id=walrus_manifest['archive_blob_id'],
                        price=final_price,
                        quality_score=int(quality_report['quality_score']),
                        description=f"Category: {task_annotations['category']}",
                        listing_scope_id=listing_scope_id
                    )
                except Exception as e:
                    print(f"❌ Listing Failed: {e}")
        
        print("\n✅ PIPELINE COMPLETE!")
        self.tracker.cleanup()
        
        return {
            'task_annotations': task_annotations,
            'tracking_data': tracking_data,
            'quality_report': quality_report,
            'walrus_manifest': walrus_manifest,
            'sui_listing_id': sui_listing_id, # RETURN THIS
            'actions': actions_smoothed,
            'data_array': data_array
        }