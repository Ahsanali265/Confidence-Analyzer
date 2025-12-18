"""
API Views for FER Confidence Analysis using Django REST Framework
"""
from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from django.contrib.auth.models import User
from django.db.models import Q, Count
from django.core.exceptions import ValidationError
import cv2
import numpy as np
import os
import json
from datetime import datetime
import logging
from django.conf import settings
from django.apps import apps

from .models import Analysis
from .serializers import (
    UserSerializer, 
    AnalysisSerializer, 
    AnalysisCreateSerializer,
    AnalysisListSerializer
)
from .ml.confidence_analyzer import ConfidenceAnalyzer
from .utils import validate_image_file, validate_video_file, validate_sample_rate

logger = logging.getLogger(__name__)


def get_fer_model():
    """Get the FER model from app config (lazy loaded)"""
    fer_config = apps.get_app_config('fer_app')
    return fer_config.get_fer_model()


analyzer = ConfidenceAnalyzer()


def convert_to_serializable(obj):
    """Convert numpy types to Python native types for JSON serialization"""
    import numpy as np
    if isinstance(obj, dict):
        return {key: convert_to_serializable(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [convert_to_serializable(item) for item in obj]
    elif isinstance(obj, (np.integer, np.floating)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj


class UserViewSet(viewsets.ModelViewSet):
    """
    API endpoint for user management
    
    list: Get all users (admin only)
    retrieve: Get a specific user
    create: Register a new user (public)
    update: Update user details
    destroy: Delete user
    """
    queryset = User.objects.all()
    serializer_class = UserSerializer
    
    def get_permissions(self):
        """Allow registration without authentication"""
        if self.action == 'create':
            return [AllowAny()]
        return [IsAuthenticated()]


class AnalysisViewSet(viewsets.ModelViewSet):
    """
    API endpoint for analysis CRUD operations
    
    list: Get all analyses (paginated)
    retrieve: Get a specific analysis
    create: Create a new analysis
    update: Update an analysis
    partial_update: Partially update an analysis
    destroy: Delete an analysis
    """
    queryset = Analysis.objects.all()
    serializer_class = AnalysisSerializer
    permission_classes = [IsAuthenticated]
    
    def get_serializer_class(self):
        """Use different serializers for different actions"""
        if self.action == 'list':
            return AnalysisListSerializer
        elif self.action == 'create':
            return AnalysisCreateSerializer
        return AnalysisSerializer
    
    def get_queryset(self):
        """Filter queryset based on query parameters and current user"""
        # Only show analyses created by the current user
        queryset = Analysis.objects.filter(user=self.request.user).order_by('-timestamp')
        
        # Filter by candidate name
        candidate = self.request.query_params.get('candidate', None)
        if candidate:
            queryset = queryset.filter(candidate_name__icontains=candidate)
        
        # Filter by analysis type
        analysis_type = self.request.query_params.get('type', None)
        if analysis_type:
            queryset = queryset.filter(analysis_type=analysis_type)
        
        # Filter by confidence level
        confidence = self.request.query_params.get('confidence', None)
        if confidence:
            queryset = queryset.filter(confidence_level=confidence)
        
        # Filter by emotion
        emotion = self.request.query_params.get('emotion', None)
        if emotion:
            queryset = queryset.filter(emotion=emotion)
        
        # Search across multiple fields
        search = self.request.query_params.get('search', None)
        if search:
            queryset = queryset.filter(
                Q(candidate_name__icontains=search) |
                Q(emotion__icontains=search) |
                Q(description__icontains=search)
            )
        
        return queryset
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """Get statistics about analyses"""
        total = Analysis.objects.count()
        by_type = Analysis.objects.values('analysis_type').annotate(
            count=Count('id')
        )
        by_emotion = Analysis.objects.values('emotion').annotate(
            count=Count('id')
        )
        by_confidence = Analysis.objects.values('confidence_level').annotate(
            count=Count('id')
        )
        
        return Response({
            'total_analyses': total,
            'by_type': list(by_type),
            'by_emotion': list(by_emotion),
            'by_confidence': list(by_confidence)
        })
    
    @action(detail=False, methods=['get'])
    def candidate_history(self, request):
        """Get analysis history for a specific candidate"""
        candidate_name = request.query_params.get('name', None)
        if not candidate_name:
            return Response(
                {'error': 'Candidate name is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        analyses = Analysis.objects.filter(
            candidate_name__iexact=candidate_name
        ).order_by('-timestamp')
        
        serializer = AnalysisListSerializer(analyses, many=True)
        return Response({
            'candidate_name': candidate_name,
            'count': analyses.count(),
            'analyses': serializer.data
        })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def analyze_image_api(request):
    """
    Analyze an uploaded image (API endpoint)
    
    POST /api/v1/analyze/image
    Headers: Authorization: Bearer <token>
    Form data:
        - file: Image file
        - candidate_name: Optional candidate name
    """
    fer_model = get_fer_model()
    
    if fer_model.model is None:
        return Response({
            'error': 'DeepFace model not initialized. Please check server logs.'
        }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    
    if 'file' not in request.FILES:
        return Response({'error': 'No file provided'}, status=status.HTTP_400_BAD_REQUEST)
    
    file = request.FILES['file']
    candidate_name = request.data.get('candidate_name', 'Unknown')
    
    # Validate file
    try:
        validate_image_file(file)
    except ValidationError as e:
        return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    
    # Save uploaded file
    from django.utils import timezone
    timestamp = timezone.now().timestamp()
    filename = f"{timestamp}_{file.name}"
    file_path = os.path.join(settings.MEDIA_ROOT, filename)
    
    os.makedirs(settings.MEDIA_ROOT, exist_ok=True)
    
    with open(file_path, 'wb+') as destination:
        for chunk in file.chunks():
            destination.write(chunk)
    
    try:
        # Read and analyze image
        image = cv2.imread(file_path)
        if image is None:
            return Response({'error': 'Invalid image file'}, status=status.HTTP_400_BAD_REQUEST)
        
        predictions = fer_model.predict(image)
        
        if len(predictions) == 0:
            return Response({
                'success': False,
                'message': 'No faces detected in the image',
                'face_count': 0
            })
        
        # Analyze confidence for each face
        results = []
        for pred in predictions:
            confidence_result = analyzer.get_confidence_level(
                pred['emotion_index'],
                pred['emotion_probabilities'][pred['emotion_index']]
            )
            confidence_result['face_location'] = pred['face_location']
            results.append(confidence_result)
        
        # Use first face as primary result
        primary_result = results[0]
        
        # Save to database (convert numpy types to Python native types)
        analysis = Analysis.objects.create(
            user=request.user if request.user.is_authenticated else None,
            candidate_name=candidate_name,
            analysis_type='image',
            file_path=file_path,
            emotion=primary_result['emotion'],
            emotion_probability=float(primary_result['emotion_probability']),
            confidence_score=float(primary_result['confidence_score']),
            confidence_level=primary_result['confidence_level'],
            description=primary_result['description'],
            emotion_distribution=json.dumps(convert_to_serializable(predictions[0]['emotion_probabilities'])),
            face_count=len(predictions)
        )
        
        serializer = AnalysisSerializer(analysis)
        
        return Response({
            'success': True,
            'analysis': serializer.data,
            'face_count': len(predictions),
            'primary_result': convert_to_serializable(primary_result),
            'all_faces': convert_to_serializable(results) if len(results) > 1 else None,
        })
        
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def analyze_video_api(request):
    """
    Analyze an uploaded video (API endpoint)
    
    POST /api/v1/analyze/video
    Headers: Authorization: Bearer <token>
    Form data:
        - file: Video file
        - candidate_name: Optional candidate name
        - sample_rate: Analyze every N frames (default: 30)
    """
    fer_model = get_fer_model()
    
    if fer_model.model is None:
        return Response({
            'error': 'DeepFace model not initialized. Please check server logs.'
        }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    
    if 'file' not in request.FILES:
        return Response({'error': 'No file provided'}, status=status.HTTP_400_BAD_REQUEST)
    
    file = request.FILES['file']
    candidate_name = request.data.get('candidate_name', 'Unknown')
    
    # Validate file
    try:
        validate_video_file(file)
    except ValidationError as e:
        return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    
    # Validate sample rate
    sample_rate = validate_sample_rate(request.data.get('sample_rate', 30))
    
    # Save uploaded file
    from django.utils import timezone
    timestamp = timezone.now().timestamp()
    filename = f"{timestamp}_{file.name}"
    file_path = os.path.join(settings.MEDIA_ROOT, filename)
    
    os.makedirs(settings.MEDIA_ROOT, exist_ok=True)
    
    with open(file_path, 'wb+') as destination:
        for chunk in file.chunks():
            destination.write(chunk)
    
    try:
        # Open video
        cap = cv2.VideoCapture(file_path)
        if not cap.isOpened():
            return Response({'error': 'Invalid video file'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            frame_count = 0
            analyzed_frames = 0
            all_predictions = []
            
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                # Sample frames
                if frame_count % sample_rate == 0:
                    predictions = fer_model.predict(frame)
                    if len(predictions) > 0:
                        all_predictions.append(predictions[0]['emotion_probabilities'])
                        analyzed_frames += 1
                
                frame_count += 1
            
            if len(all_predictions) == 0:
                return Response({
                    'success': False,
                    'message': 'No faces detected in the video',
                    'frames_analyzed': analyzed_frames
                })
            
            # Calculate average emotion distribution
            avg_probs = np.mean(all_predictions, axis=0)
            dominant_emotion_idx = np.argmax(avg_probs)
            
            # Analyze overall confidence
            confidence_result = analyzer.get_confidence_level(
                dominant_emotion_idx,
                avg_probs[dominant_emotion_idx]
            )
            
            overall_analysis = analyzer.analyze_emotion_distribution(avg_probs)
            
            # Save to database (convert numpy types to Python native types)
            analysis = Analysis.objects.create(
                user=request.user if request.user.is_authenticated else None,
                candidate_name=candidate_name,
                analysis_type='video',
                file_path=file_path,
                emotion=confidence_result['emotion'],
                emotion_probability=float(confidence_result['emotion_probability']),
                confidence_score=float(overall_analysis['overall_confidence_score']),
                confidence_level=overall_analysis['confidence_level'],
                description=confidence_result['description'],
                emotion_distribution=json.dumps(convert_to_serializable(overall_analysis['emotion_distribution'])),
                face_count=1
            )
            
            serializer = AnalysisSerializer(analysis)
            
            return Response({
                'success': True,
                'analysis': serializer.data,
                'total_frames': frame_count,
                'analyzed_frames': analyzed_frames,
                'dominant_emotion': confidence_result['emotion'],
                'confidence_analysis': convert_to_serializable(overall_analysis),
                'detailed_result': convert_to_serializable(confidence_result),
            })
        finally:
            cap.release()
        
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
