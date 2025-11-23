"""
Dataset Exporter
Exports tracking data in multiple formats
"""
import json
import numpy as np
import pandas as pd
from pathlib import Path
from typing import Dict, List


class DatasetExporter:
    """Exports data with task annotations in proper dataset structure"""
    
    def __init__(self, config):
        """
        Initialize exporter
        
        Args:
            config: Configuration object
        """
        self.config = config
    
    def export_bimanual_actions(
        self, 
        actions: List[Dict], 
        video_name: str, 
        task_annotations: Dict,
        output_dir: str
    ) -> tuple:
        """
        Export bimanual actions with task metadata
        
        Args:
            actions: List of robot actions
            video_name: Name of source video
            task_annotations: Task annotation metadata
            output_dir: Output directory
            
        Returns:
            Tuple of (numpy_array, dataframe)
        """
        traj_dir = f"{output_dir}/annotations/hand_trajectories"
        
        task_id = task_annotations['task_id']
        base_name = Path(video_name).stem
        
        # 1. Export as NumPy (for ML training)
        numpy_path = f"{traj_dir}/{task_id}_{base_name}_actions.npy"
        data_array = self._create_numpy_array(actions)
        np.save(numpy_path, data_array)
        print(f"✅ NumPy array saved: {numpy_path}")
        print(f"   Shape: {data_array.shape}")
        print(f"   Format: [timestamp, left_hand(7 DOF), right_hand(7 DOF)]")
        
        # 2. Export as CSV (for data analysis)
        csv_path = f"{traj_dir}/{task_id}_{base_name}_actions.csv"
        df = self._create_dataframe(actions, task_annotations)
        df.to_csv(csv_path, index=False)
        print(f"✅ CSV saved: {csv_path}")
        print(f"   Rows: {len(df)}")
        
        # 3. Export as JSON (for full metadata)
        json_path = f"{traj_dir}/{task_id}_{base_name}_actions.json"
        full_data = {
            'task_annotations': task_annotations,
            'trajectory_data': actions
        }
        with open(json_path, 'w') as f:
            json.dump(full_data, f, indent=2)
        print(f"✅ JSON saved: {json_path}")
        
        return data_array, df
    
    def _create_numpy_array(self, actions: List[Dict]) -> np.ndarray:
        """
        Create NumPy array for ML training
        
        Format: [timestamp, left_x, left_y, left_z, left_roll, left_pitch, 
                 left_yaw, left_gripper, right_x, right_y, right_z, right_roll, 
                 right_pitch, right_yaw, right_gripper]
        """
        rows = []
        
        for action in actions:
            # Left hand data
            if action['left_hand']:
                lh = action['left_hand']
                left_data = [
                    lh['x'], lh['y'], lh['z'], 
                    lh['roll'], lh['pitch'], lh['yaw'], 
                    lh['gripper']
                ]
            else:
                left_data = [0.0] * 7
            
            # Right hand data
            if action['right_hand']:
                rh = action['right_hand']
                right_data = [
                    rh['x'], rh['y'], rh['z'], 
                    rh['roll'], rh['pitch'], rh['yaw'], 
                    rh['gripper']
                ]
            else:
                right_data = [0.0] * 7
            
            row = [action['timestamp']] + left_data + right_data
            rows.append(row)
        
        return np.array(rows)
    
    def _create_dataframe(
        self, 
        actions: List[Dict], 
        task_annotations: Dict
    ) -> pd.DataFrame:
        """Create pandas DataFrame with task metadata"""
        data = []
        
        for action in actions:
            row = {
                'timestamp': action['timestamp'],
                'frame': action['frame'],
                'category': task_annotations['category'],
                'task': task_annotations['task'],
                'task_id': task_annotations['task_id']
            }
            
            # Left hand data
            if action['left_hand']:
                lh = action['left_hand']
                row.update({
                    'left_x': lh['x'],
                    'left_y': lh['y'],
                    'left_z': lh['z'],
                    'left_roll': lh['roll'],
                    'left_pitch': lh['pitch'],
                    'left_yaw': lh['yaw'],
                    'left_gripper': lh['gripper'],
                    'left_confidence': lh['confidence']
                })
            else:
                row.update({
                    'left_x': None, 'left_y': None, 'left_z': None,
                    'left_roll': None, 'left_pitch': None, 'left_yaw': None,
                    'left_gripper': None, 'left_confidence': None
                })
            
            # Right hand data
            if action['right_hand']:
                rh = action['right_hand']
                row.update({
                    'right_x': rh['x'],
                    'right_y': rh['y'],
                    'right_z': rh['z'],
                    'right_roll': rh['roll'],
                    'right_pitch': rh['pitch'],
                    'right_yaw': rh['yaw'],
                    'right_gripper': rh['gripper'],
                    'right_confidence': rh['confidence']
                })
            else:
                row.update({
                    'right_x': None, 'right_y': None, 'right_z': None,
                    'right_roll': None, 'right_pitch': None, 'right_yaw': None,
                    'right_gripper': None, 'right_confidence': None
                })
            
            row['tracking_quality'] = action['tracking_quality']
            data.append(row)
        
        return pd.DataFrame(data)
    
    def export_metadata(
        self, 
        video_name: str, 
        task_annotations: Dict,
        tracking_metrics: Dict,
        quality_report: Dict,
        output_dir: str
    ) -> Dict:
        """
        Export comprehensive metadata
        
        Args:
            video_name: Name of source video
            task_annotations: Task annotations
            tracking_metrics: Tracking metrics
            quality_report: Quality analysis report
            output_dir: Output directory
            
        Returns:
            Metadata dictionary
        """
        metadata_dir = f"{output_dir}/metadata"
        
        task_id = task_annotations['task_id']
        base_name = Path(video_name).stem
        
        metadata = {
            'video_name': video_name,
            'processing_date': pd.Timestamp.now().isoformat(),
            'task_annotations': task_annotations,
            'config': {
                'workspace_width': self.config.WORKSPACE_WIDTH,
                'workspace_height': self.config.WORKSPACE_HEIGHT,
                'workspace_depth': self.config.WORKSPACE_DEPTH,
                'camera_height': self.config.CAMERA_HEIGHT_FROM_GROUND,
                'camera_tilt': self.config.CAMERA_TILT_ANGLE
            },
            'tracking_metrics': tracking_metrics,
            'quality_report': {
                'quality_score': quality_report['quality_score'],
                'physics_validation': {
                    'impossible_velocities_count': len(quality_report['physics_validation']['impossible_velocities']),
                    'impossible_accelerations_count': len(quality_report['physics_validation']['impossible_accelerations']),
                    'teleportation_events_count': len(quality_report['physics_validation']['teleportation_events'])
                },
                'confidence_analysis': quality_report['confidence_analysis'],
                'problematic_segments_count': len(quality_report['problematic_segments']),
                'recommendations': quality_report['recommendations']
            }
        }
        
        # Save metadata
        metadata_path = f"{metadata_dir}/{task_id}_{base_name}_metadata.json"
        with open(metadata_path, 'w') as f:
            json.dump(metadata, f, indent=2)
        print(f"✅ Metadata saved: {metadata_path}")
        
        # Save full quality report
        quality_path = f"{output_dir}/annotations/quality_reports/{task_id}_{base_name}_quality.json"
        with open(quality_path, 'w') as f:
            json.dump(quality_report, f, indent=2)
        print(f"✅ Quality report saved: {quality_path}")
        
        return metadata