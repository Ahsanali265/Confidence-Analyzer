"""
Django models for FER Confidence Analysis
"""
from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User
from .constants import ANALYSIS_TYPES, CONFIDENCE_LEVELS, EMOTION_CHOICES


class Analysis(models.Model):
    """Store analysis results"""
    
    # User who created this analysis
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='analyses', null=True, blank=True)
    
    # Basic information
    candidate_name = models.CharField(max_length=100, db_index=True)
    analysis_type = models.CharField(max_length=20, choices=ANALYSIS_TYPES, db_index=True)
    file_path = models.CharField(max_length=255, null=True, blank=True)
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)
    
    # Results
    emotion = models.CharField(max_length=20, choices=EMOTION_CHOICES, db_index=True)
    emotion_probability = models.FloatField()
    confidence_score = models.FloatField()
    confidence_level = models.CharField(max_length=20, choices=CONFIDENCE_LEVELS, db_index=True)
    description = models.TextField()
    
    # Additional data
    emotion_distribution = models.TextField(null=True, blank=True)  # JSON string
    face_count = models.IntegerField(default=1)
    
    class Meta:
        db_table = 'analyses'
        ordering = ['-timestamp']
        verbose_name = 'Analysis'
        verbose_name_plural = 'Analyses'
    
    def __str__(self):
        return f"{self.candidate_name} - {self.analysis_type} - {self.timestamp}"
