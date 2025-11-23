"""
Walrus Storage Client - Single Archive Upload Strategy
"""
import json
import os
import requests
import zipfile
import shutil
from pathlib import Path
from typing import Dict, Optional
import time


class WalrusStorageClient:
    
    def __init__(self, publisher_url: str, aggregator_url: str):
        self.publisher_url = publisher_url.rstrip('/')
        self.aggregator_url = aggregator_url.rstrip('/')
        
    def upload_blob(self, file_path: str, epochs: int = 5, max_retries: int = 3) -> Dict:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")
        
        file_size = os.path.getsize(file_path)
        file_name = Path(file_path).name
        
        print(f"📤 Uploading {file_name} ({file_size / 1024 / 1024:.2f} MB) to Walrus...")
        
        for attempt in range(max_retries):
            try:
                with open(file_path, 'rb') as f:
                    response = requests.put(
                        f"{self.publisher_url}/v1/blobs",
                        data=f,
                        headers={'Content-Type': 'application/octet-stream'},
                        timeout=(30, 900)
                    )
                
                if response.status_code == 200:
                    data = response.json()
                    
                    if 'newlyCreated' in data:
                        blob_info = data['newlyCreated']['blobObject']
                        blob_id = blob_info['blobId']
                        cost = data.get('cost', 0)
                        
                        result = {
                            'blob_id': blob_id,
                            'size': blob_info['size'],
                            'storage_size': blob_info['storage']['storageSize'],
                            'start_epoch': blob_info['storage']['startEpoch'],
                            'end_epoch': blob_info['storage']['endEpoch'],
                            'cost': cost,
                            'status': 'newly_created',
                            'access_url': f"{self.aggregator_url}/v1/blobs/{blob_id}"
                        }
                        
                        print(f"   ✅ Uploaded successfully!")
                        print(f"   📦 Blob ID: {blob_id}")
                        print(f"   💰 Cost: {cost} MIST")
                        print(f"   🌐 URL: {result['access_url']}")
                        
                        return result
                    
                    elif 'alreadyCertified' in data:
                        blob_info = data['alreadyCertified']
                        blob_id = blob_info['blobId']
                        
                        result = {
                            'blob_id': blob_id,
                            'size': blob_info.get('size', file_size),
                            'status': 'already_certified',
                            'access_url': f"{self.aggregator_url}/v1/blobs/{blob_id}"
                        }
                        
                        print(f"   ℹ️  Blob already exists")
                        print(f"   📦 Blob ID: {blob_id}")
                        
                        return result
                    
                    else:
                        raise Exception(f"Unexpected response: {data}")
                
                else:
                    if attempt < max_retries - 1:
                        wait_time = 5 * (attempt + 1)
                        print(f"   ⚠️  Failed (status {response.status_code}). Retrying in {wait_time}s...")
                        time.sleep(wait_time)
                        continue
                    else:
                        raise Exception(f"Upload failed with status {response.status_code}")
            
            except requests.exceptions.Timeout:
                if attempt < max_retries - 1:
                    wait_time = 10 * (attempt + 1)
                    print(f"   ⚠️  Timeout. Retrying in {wait_time}s...")
                    time.sleep(wait_time)
                    continue
                else:
                    raise Exception("Upload timeout")
            
            except requests.exceptions.ConnectionError as e:
                if attempt < max_retries - 1:
                    wait_time = 5 * (attempt + 1)
                    print(f"   ⚠️  Connection error. Retrying in {wait_time}s...")
                    time.sleep(wait_time)
                    continue
                else:
                    raise Exception(f"Connection failed: {e}")
            
            except requests.exceptions.RequestException as e:
                if attempt < max_retries - 1:
                    wait_time = 3 * (attempt + 1)
                    print(f"   ⚠️  Request error. Retrying in {wait_time}s...")
                    time.sleep(wait_time)
                    continue
                else:
                    raise Exception(f"Upload failed: {e}")
        
        raise Exception("Upload failed after all retries")
    
    def download_blob(self, blob_id: str, output_path: str, max_retries: int = 3) -> bool:
        print(f"📥 Downloading blob {blob_id}...")
        
        for attempt in range(max_retries):
            try:
                response = requests.get(
                    f"{self.aggregator_url}/v1/blobs/{blob_id}",
                    stream=True,
                    timeout=(30, 600)
                )
                
                if response.status_code == 200:
                    total_size = int(response.headers.get('content-length', 0))
                    
                    with open(output_path, 'wb') as f:
                        if total_size > 0:
                            downloaded = 0
                            for chunk in response.iter_content(chunk_size=8192):
                                if chunk:
                                    f.write(chunk)
                                    downloaded += len(chunk)
                                    percent = (downloaded / total_size) * 100
                                    print(f"\r   Progress: {percent:.1f}%", end='')
                            print()
                        else:
                            f.write(response.content)
                    
                    file_size = os.path.getsize(output_path)
                    print(f"   ✅ Downloaded ({file_size / 1024 / 1024:.2f} MB)")
                    return True
                
                else:
                    if attempt < max_retries - 1:
                        print(f"   ⚠️  Failed (status {response.status_code}). Retrying...")
                        time.sleep(2 ** attempt)
                        continue
                    else:
                        raise Exception(f"Download failed with status {response.status_code}")
            
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"   ⚠️  Error. Retrying...")
                    time.sleep(2 ** attempt)
                    continue
                else:
                    raise Exception(f"Download failed: {e}")
        
        return False


class WalrusDatasetUploader:
    
    def __init__(self, config):
        self.config = config
        self.client = WalrusStorageClient(
            config.WALRUS_PUBLISHER,
            config.WALRUS_AGGREGATOR
        )
    
    def create_dataset_archive(self, task_id: str, base_name: str, task_annotations: Dict) -> str:
        print(f"\n📦 Creating dataset archive...")
        
        temp_dir = f"{self.config.OUTPUT_DIR}/temp_{task_id}_{base_name}"
        os.makedirs(temp_dir, exist_ok=True)
        
        dataset_dir = f"{temp_dir}/dataset"
        os.makedirs(dataset_dir, exist_ok=True)
        
        files_to_add = {
            'annotated_video.mp4': f"{self.config.DATASET_DIR}/videos/annotated/{task_id}_{base_name}_annotated.mp4",
            'trajectory_data.npy': f"{self.config.DATASET_DIR}/annotations/hand_trajectories/{task_id}_{base_name}_actions.npy",
            'trajectory_data.json': f"{self.config.DATASET_DIR}/annotations/hand_trajectories/{task_id}_{base_name}_actions.json",
            'trajectory_data.csv': f"{self.config.DATASET_DIR}/annotations/hand_trajectories/{task_id}_{base_name}_actions.csv",
            'quality_report.json': f"{self.config.DATASET_DIR}/annotations/quality_reports/{task_id}_{base_name}_quality.json",
            'metadata.json': f"{self.config.DATASET_DIR}/metadata/{task_id}_{base_name}_metadata.json",
            'trajectory_visualization.png': f"{self.config.OUTPUT_DIR}/{task_id}_{base_name}_trajectories.png"
        }
        
        readme_content = f"""# Bimanual Hand Tracking Dataset

## Task Information
- **Task**: {task_annotations['task']}
- **Category**: {task_annotations['category']}
- **Task ID**: {task_id}
- **Notes**: {task_annotations.get('notes', 'N/A')}

## Files Included
1. **annotated_video.mp4** - Video with hand tracking overlays
2. **trajectory_data.npy** - NumPy array for ML training (shape: N x 15)
3. **trajectory_data.json** - Complete trajectory data with metadata
4. **trajectory_data.csv** - Human-readable trajectory data
5. **quality_report.json** - Quality analysis and validation
6. **metadata.json** - Complete processing metadata
7. **trajectory_visualization.png** - 3D trajectory plots

## Data Format

### NumPy Array (trajectory_data.npy)
Shape: (num_frames, 15)
```
[timestamp, 
 left_x, left_y, left_z, left_roll, left_pitch, left_yaw, left_gripper,
 right_x, right_y, right_z, right_roll, right_pitch, right_yaw, right_gripper]
```

Units:
- Position (x, y, z): meters
- Orientation (roll, pitch, yaw): radians
- Gripper: 0 (closed) to 1 (open)

## Usage

### Python (NumPy)
```python
import numpy as np
data = np.load('trajectory_data.npy')
left_hand = data[:, 1:8]
right_hand = data[:, 8:15]
```

### Python (Pandas)
```python
import pandas as pd
df = pd.read_csv('trajectory_data.csv')
```

## License
MIT License

Generated by Bimanual Hand Tracking Pipeline
Stored on Walrus Decentralized Storage
"""
        
        with open(f"{dataset_dir}/README.md", 'w') as f:
            f.write(readme_content)
        
        print(f"   ✅ Created README.md")
        
        for dest_name, src_path in files_to_add.items():
            if os.path.exists(src_path):
                dest_path = f"{dataset_dir}/{dest_name}"
                shutil.copy(src_path, dest_path)
                size_mb = os.path.getsize(src_path) / 1024 / 1024
                print(f"   ✅ Added {dest_name} ({size_mb:.2f} MB)")
        
        archive_name = f"{task_id}_{base_name}_dataset"
        archive_path = f"{self.config.OUTPUT_DIR}/{archive_name}.zip"
        
        with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk(dataset_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    arcname = os.path.relpath(file_path, temp_dir)
                    zipf.write(file_path, arcname)
        
        shutil.rmtree(temp_dir)
        
        archive_size = os.path.getsize(archive_path)
        print(f"   ✅ Created ZIP archive ({archive_size / 1024 / 1024:.2f} MB)")
        
        return archive_path
    
    def upload_dataset(self, task_id: str, base_name: str, task_annotations: Dict) -> Dict:
        print("\n" + "="*70)
        print("📤 UPLOADING DATASET TO WALRUS STORAGE")
        print("="*70)
        print(f"\nℹ️  Publisher: {self.config.WALRUS_PUBLISHER}")
        print(f"ℹ️  Aggregator: {self.config.WALRUS_AGGREGATOR}")
        
        archive_path = self.create_dataset_archive(task_id, base_name, task_annotations)
        
        print(f"\n📤 Uploading archive to Walrus...")
        
        try:
            result = self.client.upload_blob(archive_path, epochs=self.config.WALRUS_EPOCHS)
            
            manifest = {
                'version': '1.0',
                'dataset_name': f"{task_id}_{base_name}",
                'task_id': task_id,
                'storage_backend': 'walrus_testnet',
                'storage_type': 'single_archive',
                'archive_format': 'zip',
                'publisher_used': self.config.WALRUS_PUBLISHER,
                'aggregator_used': self.config.WALRUS_AGGREGATOR,
                'task_annotations': task_annotations,
                'upload_timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
                'archive_blob_id': result['blob_id'],
                'archive_access_url': result['access_url'],
                'archive_size_mb': result['size'] / 1024 / 1024,
                'storage_cost_mist': result.get('cost', 0),
                'upload_status': 'complete'
            }
            
            manifest_path = f"{self.config.DATASET_DIR}/walrus_manifests/{task_id}_{base_name}_manifest.json"
            with open(manifest_path, 'w') as f:
                json.dump(manifest, f, indent=2)
            
            print(f"\n   ✅ Manifest saved locally")
            
            self._print_upload_summary(manifest)
            
            return manifest
        
        except Exception as e:
            print(f"\n   ❌ Upload failed: {e}")
            return {'upload_status': 'failed', 'error': str(e)}
    
    def _print_upload_summary(self, manifest: Dict):
        print("\n" + "="*70)
        print("📦 UPLOAD COMPLETE")
        print("="*70)
        
        print(f"\n🎯 Dataset: {manifest['dataset_name']}")
        print(f"📋 Task: {manifest['task_annotations']['task']}")
        print(f"📂 Category: {manifest['task_annotations']['category']}")
        
        print(f"\n📄 ARCHIVE ON WALRUS:")
        print(f"   📦 Blob ID: {manifest['archive_blob_id']}")
        print(f"   🌐 URL: {manifest['archive_access_url']}")
        print(f"   📊 Size: {manifest['archive_size_mb']:.2f} MB")
        print(f"   💰 Cost: {manifest['storage_cost_mist']} MIST")
        
        print(f"\n💡 Download & Extract:")
        print(f"   curl \"{manifest['archive_access_url']}\" -o dataset.zip")
        print(f"   unzip dataset.zip")
        
        print(f"\n💡 Or use Python:")
        print(f"   from storage.walrus_client import WalrusDatasetUploader")
        print(f"   uploader.download_and_extract(\"{manifest['archive_blob_id']}\", \"output_dir\")")
        
        print("="*70)
    
    def download_and_extract(self, blob_id: str, output_dir: str = "downloaded_dataset"):
        print(f"\n📥 Downloading dataset from Walrus...")
        print(f"   Blob ID: {blob_id}")
        
        os.makedirs(output_dir, exist_ok=True)
        
        archive_path = f"{output_dir}/dataset.zip"
        
        if self.client.download_blob(blob_id, archive_path):
            print(f"\n📦 Extracting archive...")
            
            with zipfile.ZipFile(archive_path, 'r') as zipf:
                zipf.extractall(output_dir)
            
            print(f"   ✅ Extracted to: {output_dir}/dataset/")
            
            os.remove(archive_path)
            print(f"   ✅ Removed temporary archive")
            
            print(f"\n📁 Dataset ready at: {output_dir}/dataset/")
            print(f"   - annotated_video.mp4")
            print(f"   - trajectory_data.npy")
            print(f"   - trajectory_data.csv")
            print(f"   - trajectory_data.json")
            print(f"   - quality_report.json")
            print(f"   - metadata.json")
            print(f"   - trajectory_visualization.png")
            print(f"   - README.md")
            
            return True
        
        return False