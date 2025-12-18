"""
Serializers for FER Confidence Analysis
"""
from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Analysis


class UserSerializer(serializers.ModelSerializer):
    """Serializer for User model"""
    password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'password', 'first_name', 'last_name']
        extra_kwargs = {
            'password': {'write_only': True}
        }
    
    def create(self, validated_data):
        """Create a new user with encrypted password"""
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data.get('email', ''),
            password=validated_data['password'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', '')
        )
        return user


class AnalysisSerializer(serializers.ModelSerializer):
    """Serializer for Analysis model"""
    
    class Meta:
        model = Analysis
        fields = [
            'id',
            'candidate_name',
            'analysis_type',
            'file_path',
            'timestamp',
            'emotion',
            'emotion_probability',
            'confidence_score',
            'confidence_level',
            'description',
            'emotion_distribution',
            'face_count'
        ]
        read_only_fields = ['id', 'timestamp']


class AnalysisCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating Analysis"""
    
    class Meta:
        model = Analysis
        fields = [
            'candidate_name',
            'analysis_type',
            'file_path',
            'emotion',
            'emotion_probability',
            'confidence_score',
            'confidence_level',
            'description',
            'emotion_distribution',
            'face_count'
        ]


class AnalysisListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing analyses"""
    
    class Meta:
        model = Analysis
        fields = [
            'id',
            'candidate_name',
            'analysis_type',
            'timestamp',
            'emotion',
            'confidence_level',
            'confidence_score'
        ]
