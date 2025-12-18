"""
Confidence Analyzer Module
Maps facial expressions to confidence levels
"""
from ..constants import (
    EMOTION_LABELS,
    EMOTION_TO_CONFIDENCE,
    CONFIDENCE_THRESHOLDS,
    CONFIDENCE_DESCRIPTIONS
)


class ConfidenceAnalyzer:
    """Analyzes confidence levels based on facial expressions"""
    
    @staticmethod
    def get_confidence_level(emotion_index, probability):
        """
        Calculate confidence level based on emotion and its probability
        
        Args:
            emotion_index: Index of the predicted emotion (0-6)
            probability: Probability of the prediction (0-1)
            
        Returns:
            dict: Confidence analysis with score, level, and description
        """
        emotion = EMOTION_LABELS[emotion_index]
        base_confidence = EMOTION_TO_CONFIDENCE[emotion]
        
        # Adjust confidence based on prediction probability
        adjusted_confidence = base_confidence * probability
        
        # Determine confidence level
        if adjusted_confidence >= CONFIDENCE_THRESHOLDS['high']:
            level = "High"
        elif adjusted_confidence >= CONFIDENCE_THRESHOLDS['moderate']:
            level = "Moderate"
        elif adjusted_confidence >= CONFIDENCE_THRESHOLDS['low']:
            level = "Low"
        else:
            level = "Very Low"
        
        description = CONFIDENCE_DESCRIPTIONS[level]
        
        return {
            'emotion': emotion,
            'emotion_probability': float(probability),
            'confidence_score': round(adjusted_confidence, 4),
            'confidence_level': level,
            'description': description
        }
    
    @staticmethod
    def analyze_emotion_distribution(predictions):
        """
        Analyze overall confidence from emotion distribution
        
        Args:
            predictions: Array of emotion probabilities [7 values]
            
        Returns:
            dict: Overall confidence analysis
        """
        weighted_confidence = 0
        emotion_breakdown = {}
        
        for idx, prob in enumerate(predictions):
            emotion = EMOTION_LABELS[idx]
            base_conf = EMOTION_TO_CONFIDENCE[emotion]
            weighted_confidence += base_conf * prob
            emotion_breakdown[emotion] = float(prob)
        
        # Determine overall level
        if weighted_confidence >= CONFIDENCE_THRESHOLDS['high']:
            level = "High"
        elif weighted_confidence >= CONFIDENCE_THRESHOLDS['moderate']:
            level = "Moderate"
        elif weighted_confidence >= CONFIDENCE_THRESHOLDS['low']:
            level = "Low"
        else:
            level = "Very Low"
        
        return {
            'overall_confidence_score': round(weighted_confidence, 4),
            'confidence_level': level,
            'emotion_distribution': emotion_breakdown
        }
