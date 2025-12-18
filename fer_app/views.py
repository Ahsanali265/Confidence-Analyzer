"""
Django views for FER Confidence Analysis
"""
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.conf import settings
from django.apps import apps
from django.core.exceptions import ValidationError
import cv2
import numpy as np
import os
import json
from datetime import datetime
import logging

from .models import Analysis
from .ml.confidence_analyzer import ConfidenceAnalyzer
from .utils import validate_image_file, validate_video_file, validate_sample_rate

logger = logging.getLogger(__name__)


def get_fer_model():
    """Get the FER model from app config (lazy loaded)"""
    fer_config = apps.get_app_config('fer_app')
    return fer_config.get_fer_model()


# Initialize analyzer
analyzer = ConfidenceAnalyzer()


def index(request):
    """Redirect to main application"""
    from django.shortcuts import redirect
    return redirect('/app/')


def app_view(request):
    """Main application with authentication and full features"""
    return render(request, 'app.html')


def health_check(request):
    """Health check endpoint"""
    fer_model = get_fer_model()
    model_loaded = fer_model.model is not None
    
    return JsonResponse({
        'status': 'healthy' if model_loaded else 'starting',
        'model_loaded': model_loaded,
        'timestamp': datetime.utcnow().isoformat()
    })


@csrf_exempt
@require_http_methods(["POST"])
def analyze_image(request):
    """
    Analyze confidence from an uploaded image
    
    POST /api/analyze/image
    Form data:
        - file: Image file
        - candidate_name: Optional candidate name
    """
    fer_model = get_fer_model()
    
    if fer_model.model is None:
        return JsonResponse({
            'error': 'DeepFace model not initialized. Please check server logs.'
        }, status=503)
    
    if 'file' not in request.FILES:
        return JsonResponse({'error': 'No file provided'}, status=400)
    
    file = request.FILES['file']
    candidate_name = request.POST.get('candidate_name', 'Unknown')
    
    # Validate file
    try:
        validate_image_file(file)
    except ValidationError as e:
        return JsonResponse({'error': str(e)}, status=400)
    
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
            return JsonResponse({'error': 'Invalid image file'}, status=400)
        
        predictions = fer_model.predict(image)
        
        if len(predictions) == 0:
            return JsonResponse({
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
        
        # Save to database
        analysis = Analysis.objects.create(
            candidate_name=candidate_name,
            analysis_type='image',
            file_path=file_path,
            emotion=primary_result['emotion'],
            emotion_probability=primary_result['emotion_probability'],
            confidence_score=primary_result['confidence_score'],
            confidence_level=primary_result['confidence_level'],
            description=primary_result['description'],
            emotion_distribution=json.dumps(predictions[0]['emotion_probabilities']),
            face_count=len(predictions)
        )
        
        return JsonResponse({
            'success': True,
            'analysis_id': analysis.id,
            'face_count': len(predictions),
            'primary_result': primary_result,
            'all_faces': results if len(results) > 1 else None,
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def analyze_video(request):
    """
    Analyze confidence from an uploaded video
    
    POST /api/analyze/video
    Form data:
        - file: Video file
        - candidate_name: Optional candidate name
        - sample_rate: Analyze every N frames (default: 30)
    """
    fer_model = get_fer_model()
    
    if fer_model.model is None:
        return JsonResponse({
            'error': 'DeepFace model not initialized. Please check server logs.'
        }, status=503)
    
    if 'file' not in request.FILES:
        return JsonResponse({'error': 'No file provided'}, status=400)
    
    file = request.FILES['file']
    candidate_name = request.POST.get('candidate_name', 'Unknown')
    
    # Validate file
    try:
        validate_video_file(file)
    except ValidationError as e:
        return JsonResponse({'error': str(e)}, status=400)
    
    # Validate sample rate
    sample_rate = validate_sample_rate(request.POST.get('sample_rate', 30))
    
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
            return JsonResponse({'error': 'Invalid video file'}, status=400)
        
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
                return JsonResponse({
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
            
            # Save to database
            analysis = Analysis.objects.create(
                candidate_name=candidate_name,
                analysis_type='video',
                file_path=file_path,
                emotion=confidence_result['emotion'],
                emotion_probability=confidence_result['emotion_probability'],
                confidence_score=overall_analysis['overall_confidence_score'],
                confidence_level=overall_analysis['confidence_level'],
                description=confidence_result['description'],
                emotion_distribution=json.dumps(overall_analysis['emotion_distribution']),
                face_count=1
            )
            
            return JsonResponse({
                'success': True,
                'analysis_id': analysis.id,
                'total_frames': frame_count,
                'analyzed_frames': analyzed_frames,
                'dominant_emotion': confidence_result['emotion'],
                'confidence_analysis': overall_analysis,
                'detailed_result': confidence_result,
                'timestamp': datetime.utcnow().isoformat()
            })
        finally:
            cap.release()
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


def get_analysis(request, analysis_id):
    """Get analysis result by ID"""
    analysis = get_object_or_404(Analysis, id=analysis_id)
    
    return JsonResponse({
        'id': analysis.id,
        'candidate_name': analysis.candidate_name,
        'analysis_type': analysis.analysis_type,
        'timestamp': analysis.timestamp.isoformat(),
        'emotion': analysis.emotion,
        'emotion_probability': analysis.emotion_probability,
        'confidence_score': analysis.confidence_score,
        'confidence_level': analysis.confidence_level,
        'description': analysis.description,
        'face_count': analysis.face_count
    })


def list_analyses(request):
    """List recent analyses"""
    limit = int(request.GET.get('limit', 50))
    analyses = Analysis.objects.all()[:limit]
    
    return JsonResponse({
        'count': analyses.count(),
        'analyses': [
            {
                'id': a.id,
                'candidate_name': a.candidate_name,
                'analysis_type': a.analysis_type,
                'timestamp': a.timestamp.isoformat(),
                'emotion': a.emotion,
                'confidence_level': a.confidence_level,
                'confidence_score': a.confidence_score
            }
            for a in analyses
        ]
    })


def get_candidate_analyses(request, candidate_name):
    """Get all analyses for a specific candidate"""
    analyses = Analysis.objects.filter(candidate_name=candidate_name)
    
    return JsonResponse({
        'candidate_name': candidate_name,
        'count': analyses.count(),
        'analyses': [
            {
                'id': a.id,
                'analysis_type': a.analysis_type,
                'timestamp': a.timestamp.isoformat(),
                'emotion': a.emotion,
                'confidence_level': a.confidence_level,
                'confidence_score': a.confidence_score,
                'description': a.description
            }
            for a in analyses
        ]
    })
