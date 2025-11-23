"""
Quality Analyzer for Hand Tracking Data
"""
import numpy as np
from typing import Dict, List, Optional


class QualityAnalyzer:
    """Analyzes tracking quality and detects failures"""
    
    def __init__(self, config):
        """
        Initialize quality analyzer
        
        Args:
            config: Configuration object
        """
        self.config = config
    
    def analyze_quality(
        self, 
        actions: List[Dict], 
        tracking_metrics: Dict
    ) -> Dict:
        """
        Comprehensive quality analysis
        
        Args:
            actions: List of robot actions
            tracking_metrics: Tracking metrics from hand tracker
            
        Returns:
            Quality report dictionary
        """
        print("\n" + "="*70)
        print("QUALITY ANALYSIS")
        print("="*70)
        
        quality_report = {
            'overall_metrics': tracking_metrics,
            'physics_validation': {},
            'problematic_segments': [],
            'quality_score': 0.0,
            'recommendations': []
        }
        
        # Validate physics
        physics_issues = self._validate_physics(actions)
        quality_report['physics_validation'] = physics_issues
        
        # Analyze confidence
        confidence_analysis = self._analyze_confidence(actions)
        quality_report['confidence_analysis'] = confidence_analysis
        
        # Detect problematic segments
        problematic = self._detect_problematic_segments(actions)
        quality_report['problematic_segments'] = problematic
        
        # Calculate overall quality score
        quality_score = self._calculate_quality_score(
            tracking_metrics,
            physics_issues,
            confidence_analysis
        )
        quality_report['quality_score'] = quality_score
        
        # Generate recommendations
        recommendations = self._generate_recommendations(quality_report)
        quality_report['recommendations'] = recommendations
        
        # Print summary
        print(f"\n📊 Overall Quality Score: {quality_score:.1f}/100")
        
        if quality_score >= 80:
            print("✅ EXCELLENT - Ready for training")
        elif quality_score >= 60:
            print("⚠️  GOOD - Minor issues, usable with caution")
        elif quality_score >= 40:
            print("⚠️  FAIR - Significant issues, review recommended")
        else:
            print("❌ POOR - Major issues, re-recording recommended")
        
        print(f"\n💡 Recommendations:")
        for i, rec in enumerate(recommendations, 1):
            print(f"  {i}. {rec}")
        
        return quality_report
    
    def _validate_physics(self, actions: List[Dict]) -> Dict:
        """Validate that movements obey physical constraints"""
        issues = {
            'impossible_velocities': [],
            'impossible_accelerations': [],
            'teleportation_events': []
        }
        
        def check_hand_physics(hand_actions: List[Optional[Dict]], hand_label: str):
            """Check physics for one hand"""
            valid_actions = [a for a in hand_actions if a is not None]
            
            if len(valid_actions) < 3:
                return
            
            for i in range(1, len(valid_actions)):
                prev = valid_actions[i-1]
                curr = valid_actions[i]
                
                dt = 1.0 / 30.0  # Assume 30 FPS
                dx = curr['x'] - prev['x']
                dy = curr['y'] - prev['y']
                dz = curr['z'] - prev['z']
                velocity = np.sqrt(dx**2 + dy**2 + dz**2) / dt
                
                if velocity > self.config.MAX_VELOCITY_THRESHOLD:
                    issues['impossible_velocities'].append({
                        'hand': hand_label,
                        'frame': i,
                        'velocity': velocity
                    })
                
                distance = np.sqrt(dx**2 + dy**2 + dz**2)
                if distance > 0.5:  # 50cm jump
                    issues['teleportation_events'].append({
                        'hand': hand_label,
                        'frame': i,
                        'jump_distance': distance
                    })
                
                if i >= 2:
                    prev_prev = valid_actions[i-2]
                    
                    v1_x = (prev['x'] - prev_prev['x']) / dt
                    v1_y = (prev['y'] - prev_prev['y']) / dt
                    v1_z = (prev['z'] - prev_prev['z']) / dt
                    
                    v2_x = (curr['x'] - prev['x']) / dt
                    v2_y = (curr['y'] - prev['y']) / dt
                    v2_z = (curr['z'] - prev['z']) / dt
                    
                    ax = (v2_x - v1_x) / dt
                    ay = (v2_y - v1_y) / dt
                    az = (v2_z - v1_z) / dt
                    acceleration = np.sqrt(ax**2 + ay**2 + az**2)
                    
                    if acceleration > self.config.MAX_ACCELERATION_THRESHOLD:
                        issues['impossible_accelerations'].append({
                            'hand': hand_label,
                            'frame': i,
                            'acceleration': acceleration
                        })
        
        left_actions = [a['left_hand'] for a in actions]
        right_actions = [a['right_hand'] for a in actions]
        
        check_hand_physics(left_actions, 'Left')
        check_hand_physics(right_actions, 'Right')
        
        print(f"\n🔬 Physics Validation:")
        print(f"  Impossible velocities: {len(issues['impossible_velocities'])}")
        print(f"  Impossible accelerations: {len(issues['impossible_accelerations'])}")
        print(f"  Teleportation events: {len(issues['teleportation_events'])}")
        
        return issues
    
    def _analyze_confidence(self, actions: List[Dict]) -> Dict:
        """Analyze tracking confidence across frames"""
        left_confidences = []
        right_confidences = []
        
        for action in actions:
            if action['left_hand'] is not None:
                left_confidences.append(action['left_hand']['confidence'])
            if action['right_hand'] is not None:
                right_confidences.append(action['right_hand']['confidence'])
        
        analysis = {
            'left_hand': {
                'mean_confidence': np.mean(left_confidences) if left_confidences else 0,
                'min_confidence': np.min(left_confidences) if left_confidences else 0,
                'low_confidence_frames': sum(1 for c in left_confidences
                                            if c < self.config.MIN_HAND_CONFIDENCE)
            },
            'right_hand': {
                'mean_confidence': np.mean(right_confidences) if right_confidences else 0,
                'min_confidence': np.min(right_confidences) if right_confidences else 0,
                'low_confidence_frames': sum(1 for c in right_confidences
                                            if c < self.config.MIN_HAND_CONFIDENCE)
            }
        }
        
        print(f"\n🎯 Confidence Analysis:")
        print(f"  Left hand mean confidence: {analysis['left_hand']['mean_confidence']:.2f}")
        print(f"  Right hand mean confidence: {analysis['right_hand']['mean_confidence']:.2f}")
        print(f"  Low confidence frames (left): {analysis['left_hand']['low_confidence_frames']}")
        print(f"  Low confidence frames (right): {analysis['right_hand']['low_confidence_frames']}")
        
        return analysis
    
    def _detect_problematic_segments(self, actions: List[Dict]) -> List[Dict]:
        """Detect continuous segments with tracking problems"""
        problematic = []
        
        def find_gaps(hand_actions: List[Optional[Dict]], hand_label: str):
            """Find gaps in hand tracking"""
            in_gap = False
            gap_start = 0
            
            for i, hand in enumerate(hand_actions):
                if hand is None:
                    if not in_gap:
                        gap_start = i
                        in_gap = True
                else:
                    if in_gap:
                        gap_length = i - gap_start
                        if gap_length > self.config.INTERPOLATION_MAX_GAP:
                            problematic.append({
                                'type': 'long_gap',
                                'hand': hand_label,
                                'start_frame': gap_start,
                                'end_frame': i - 1,
                                'length': gap_length
                            })
                        in_gap = False
            
            if in_gap:
                gap_length = len(hand_actions) - gap_start
                problematic.append({
                    'type': 'gap_to_end',
                    'hand': hand_label,
                    'start_frame': gap_start,
                    'end_frame': len(hand_actions) - 1,
                    'length': gap_length
                })
        
        left_actions = [a['left_hand'] for a in actions]
        right_actions = [a['right_hand'] for a in actions]
        
        find_gaps(left_actions, 'Left')
        find_gaps(right_actions, 'Right')
        
        print(f"\n⚠️  Problematic Segments: {len(problematic)}")
        for seg in problematic[:5]:
            print(f"  {seg['type']}: {seg['hand']} hand, "
                  f"frames {seg['start_frame']}-{seg['end_frame']} ({seg['length']} frames)")
        
        return problematic
    
    def _calculate_quality_score(
        self, 
        tracking_metrics: Dict,
        physics_issues: Dict,
        confidence_analysis: Dict
    ) -> float:
        """Calculate overall quality score (0-100)"""
        score = 100.0
        
        # Detection rate penalty
        avg_detection = (tracking_metrics['left_hand_detection_rate'] +
                        tracking_metrics['right_hand_detection_rate']) / 2
        score -= (1 - avg_detection) * 30
        
        # Physics issues penalty
        total_physics_issues = (len(physics_issues['impossible_velocities']) +
                               len(physics_issues['impossible_accelerations']) +
                               len(physics_issues['teleportation_events']))
        score -= min(total_physics_issues * 2, 30)
        
        # Confidence penalty
        avg_confidence = (confidence_analysis['left_hand']['mean_confidence'] +
                         confidence_analysis['right_hand']['mean_confidence']) / 2
        score -= (1 - avg_confidence) * 20
        
        # Low confidence frames penalty
        total_low_conf = (confidence_analysis['left_hand']['low_confidence_frames'] +
                         confidence_analysis['right_hand']['low_confidence_frames'])
        score -= min(total_low_conf * 0.5, 20)
        
        return max(0, score)
    
    def _generate_recommendations(self, quality_report: Dict) -> List[str]:
        """Generate actionable recommendations"""
        recommendations = []
        
        score = quality_report['quality_score']
        tracking = quality_report['overall_metrics']
        physics = quality_report['physics_validation']
        confidence = quality_report['confidence_analysis']
        
        if tracking['left_hand_detection_rate'] < 0.5:
            recommendations.append(
                "Left hand detection is poor (<50%). Ensure hand is visible and well-lit."
            )
        if tracking['right_hand_detection_rate'] < 0.5:
            recommendations.append(
                "Right hand detection is poor (<50%). Ensure hand is visible and well-lit."
            )
        
        if len(physics['teleportation_events']) > 10:
            recommendations.append(
                "Many teleportation events detected. Consider re-recording with hands more visible."
            )
        
        if len(physics['impossible_velocities']) > 20:
            recommendations.append(
                "Many impossible velocities detected. Slow down movements or increase frame rate."
            )
        
        avg_conf = (confidence['left_hand']['mean_confidence'] +
                   confidence['right_hand']['mean_confidence']) / 2
        if avg_conf < 0.7:
            recommendations.append(
                "Low tracking confidence. Improve lighting or move hands closer to camera."
            )
        
        if score < 60:
            recommendations.append(
                "Overall quality is low. Consider re-recording in better conditions."
            )
        
        if not recommendations:
            recommendations.append("Quality is good! Dataset is ready for use.")
        
        return recommendations