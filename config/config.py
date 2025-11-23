"""
Configuration for Bimanual Hand Tracking Pipeline with Walrus Storage
"""
import os
from pathlib import Path


class Config:
    """Pipeline configuration"""
    
    # ============================================================================
    # Walrus Configuration (Testnet)
    # ============================================================================
    WALRUS_PUBLISHER = "https://publisher.walrus-testnet.walrus.space"
    WALRUS_AGGREGATOR = "https://aggregator.walrus-testnet.walrus.space"
    WALRUS_EPOCHS = 5  # Storage duration in epochs (can be adjusted)
    WALRUS_VIDEO_EPOCHS = 10  # Longer storage for videos
    
    # ============================================================================
    # MediaPipe Hand Tracking Settings
    # ============================================================================
    MAX_NUM_HANDS = 2
    MIN_DETECTION_CONFIDENCE = 0.7
    MIN_TRACKING_CONFIDENCE = 0.5
    USE_FALLBACK_DETECTOR = True
    USE_PREDICTION = True
    PREDICTION_MAX_FRAMES = 15


    # ============================================================================
    # SUI BLOCKCHAIN SETTINGS (MARKETPLACE)
    # ============================================================================
    # The Package ID you just deployed
    SUI_PACKAGE_ID = "0x7c61aab6c433914f33dad40b2cd642d429884b9499201c96494c112666d4df2c"
    SUI_MODULE_NAME = "marketplace"
    SUI_FUNCTION_NAME = "list_data"
    
    # ============================================================================
    # Interpolation Settings
    # ============================================================================
    INTERPOLATION_MAX_GAP = 15
    INTERPOLATION_METHOD = 'cubic'
    
    # ============================================================================
    # Egocentric Camera Settings
    # ============================================================================
    CAMERA_HEIGHT_FROM_GROUND = 1.6  # meters
    CAMERA_TILT_ANGLE = 10  # degrees
    
    # ============================================================================
    # Robot Workspace Settings (meters)
    # ============================================================================
    WORKSPACE_WIDTH = 1.2
    WORKSPACE_HEIGHT = 0.8
    WORKSPACE_DEPTH = 0.6
    
    # Workspace origin offset
    WORKSPACE_OFFSET_X = 0.0
    WORKSPACE_OFFSET_Y = 0.3
    WORKSPACE_OFFSET_Z = -0.4
    
    # ============================================================================
    # Gripper Thresholds
    # ============================================================================
    GRIPPER_OPEN_THRESHOLD = 0.08
    GRIPPER_CLOSED_THRESHOLD = 0.04
    
    # ============================================================================
    # Quality Control
    # ============================================================================
    MIN_HAND_CONFIDENCE = 0.6
    MAX_VELOCITY_THRESHOLD = 3.0  # m/s
    MAX_ACCELERATION_THRESHOLD = 10.0  # m/s²
    MIN_TRACKING_DURATION = 5  # frames
    
    # ============================================================================
    # Smoothing
    # ============================================================================
    SMOOTHING_WINDOW = 5
    
    # ============================================================================
    # Hand Identity Tracking
    # ============================================================================
    HAND_IDENTITY_DISTANCE_THRESHOLD = 0.3
    
    # ============================================================================
    # Visualization
    # ============================================================================
    VIZ_WIDTH = 1280
    VIZ_HEIGHT = 720
    
    # ============================================================================
    # Output Settings
    # ============================================================================
    OUTPUT_DIR = "output"
    DATASET_DIR = "dataset"
    
    def __init__(self):
        """Create output directories"""
        self._create_directory_structure()
    
    def _create_directory_structure(self):
        """Create necessary directories"""
        directories = [
            self.OUTPUT_DIR,
            self.DATASET_DIR,
            f"{self.DATASET_DIR}/videos/raw",
            f"{self.DATASET_DIR}/videos/annotated",
            f"{self.DATASET_DIR}/annotations/hand_trajectories",
            f"{self.DATASET_DIR}/annotations/quality_reports",
            f"{self.DATASET_DIR}/metadata",
            f"{self.DATASET_DIR}/walrus_manifests",
        ]
        
        for directory in directories:
            os.makedirs(directory, exist_ok=True)
    
    def get_task_id(self, category: str, task: str) -> str:
        """Generate task ID from category and task name"""
        category_slug = category.lower().replace(' ', '_')
        task_slug = task.lower().replace(' ', '_').replace('(', '').replace(')', '')
        return f"{category_slug}.{task_slug}"


# Global config instance
config = Config()